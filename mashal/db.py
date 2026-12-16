"""One SQLite file holds everything, so a backup is one file copy."""

import asyncio
import collections
import threading
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

from fastapi import HTTPException, Request
from sqlalchemy import Engine, create_engine, event, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# How long a request waits for another one's write to finish before giving up.
BUSY_TIMEOUT_S = 30
WRITE_OPTION = "mashal_write"
WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class Base(DeclarativeBase):
    pass


def make_engine(database_url: str) -> Engine:
    if database_url.startswith("sqlite:///") and ":memory:" not in database_url:
        Path(database_url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    sqlite = database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False, "timeout": BUSY_TIMEOUT_S} if sqlite else {}
    # One connection per worker thread (the server runs up to 40), so a request waits for
    # SQLite's write lock, not for a free connection.
    in_memory = sqlite and make_url(database_url).database in (None, "", ":memory:")
    pool = {"pool_size": 10, "max_overflow": 40, "pool_timeout": BUSY_TIMEOUT_S}
    if not sqlite or in_memory:
        pool = {}
    engine = create_engine(database_url, connect_args=connect_args, **pool)

    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # type: ignore[no-untyped-def]
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_S * 1000}")
            cur.close()

        @event.listens_for(engine, "begin")
        def _begin(conn):  # type: ignore[no-untyped-def]
            # A request that changes data takes the write lock with its first statement.
            # Otherwise SQLite starts it as a reader and, if another tablet writes meanwhile,
            # refuses its later write at once with "database is locked" (no wait helps).
            # Readers are never blocked: in WAL mode they read beside the one writer.
            # Other transactions keep the sqlite3 module's own handling.
            if conn.get_execution_options().get(WRITE_OPTION):
                conn.exec_driver_sql("BEGIN IMMEDIATE")

    return engine


def make_sessionmaker(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    with factory() as session:
        yield session


def _write_engine(engine: Engine) -> Engine:
    """The same engine and pool, but transactions start with BEGIN IMMEDIATE."""
    cached = getattr(engine, "_mashal_write_engine", None)
    if cached is None:
        cached = engine.execution_options(**{WRITE_OPTION: True})
        engine._mashal_write_engine = cached  # type: ignore[attr-defined]
    return cached


class WriteGate:
    """One write request at a time, in turn, waited for without holding a worker thread.

    Waiters queue first come, first served, except that background work (tablets sending their
    outbox) waits behind people pressing buttons. It works across event loops (the test client
    runs one per thread): a waiter is woken through its own loop."""

    def __init__(self) -> None:
        self._mutex = threading.Lock()
        self._busy = False
        self._waiting: dict[bool, collections.deque] = {
            False: collections.deque(),
            True: collections.deque(),
        }

    async def acquire(self, timeout: float, background: bool = False) -> bool:
        loop = asyncio.get_running_loop()
        with self._mutex:
            if not self._busy:
                self._busy = True
                return True
            fut = loop.create_future()
            entry = (loop, fut)
            self._waiting[background].append(entry)
        try:
            await asyncio.wait_for(asyncio.shield(fut), timeout)
            return True
        except TimeoutError:
            with self._mutex:
                try:
                    self._waiting[background].remove(entry)
                    return False
                except ValueError:
                    pass  # handed the gate just as the wait ran out: keep it
            await fut
            return True

    def release(self) -> None:
        with self._mutex:
            for queue in (self._waiting[False], self._waiting[True]):
                if queue:
                    loop, fut = queue.popleft()
                    loop.call_soon_threadsafe(_wake, fut)
                    return  # the gate passes straight to the next waiter
            self._busy = False


def _wake(fut: asyncio.Future) -> None:
    if not fut.done():
        fut.set_result(True)


def _write_gate(app) -> WriteGate:  # type: ignore[no-untyped-def]
    gate = getattr(app.state, "write_gate", None)
    if gate is None:
        gate = app.state.write_gate = WriteGate()
    return gate


async def get_db(request: Request) -> AsyncIterator[Session]:
    """FastAPI dependency: one database session per request.

    Requests that change data (POST, PUT, PATCH, DELETE) go one at a time. They wait for their
    turn here, in the event loop, after FastAPI has read the request body (so a slow upload
    never holds anyone up) and before any worker thread is used. Without this, forty tablets
    syncing at once filled every worker thread with requests waiting for SQLite's single write
    lock, and the request that held it could not get a thread to finish (load test, 16 Dec
    2026). Their transactions start with BEGIN IMMEDIATE, so a write never fails half-way
    because another tablet wrote first. Reads are never held up."""
    factory = request.app.state.sessionmaker
    writing = request.method in WRITE_METHODS and request.app.state.engine.dialect.name == "sqlite"
    if not writing:
        session = factory()
        try:
            yield session
        finally:
            session.close()
        return
    gate = _write_gate(request.app)
    background = request.url.path.endswith("/api/sync")
    if not await gate.acquire(timeout=BUSY_TIMEOUT_S, background=background):
        raise HTTPException(503, "The hub is busy.", headers={"Retry-After": "5"})
    try:
        session = factory(bind=_write_engine(request.app.state.engine))
        try:
            yield session
        finally:
            session.close()
    finally:
        gate.release()
