"""Load test for a running hub. See tests_stress/README.md."""

import argparse
import asyncio
import json
import random
import re
import statistics
import time
import uuid
from pathlib import Path

import httpx


def setup(data: Path) -> None:
    from mashal.config import Settings
    from mashal.core import admin
    from mashal.core.demo import build_demo_hub
    from mashal.core.models import School
    from mashal.library import exercises, practice
    from mashal.main import create_app

    app = create_app(Settings(data_dir=data, secret_key="loadtest"))
    with app.state.sessionmaker() as db:
        build_demo_hub(db)
        db.commit()
        school = db.get(School, 1)
        head = next(t for t in school.teachers if t.role == "head")
        classes = []
        for i in range(10):
            c = admin.add_class(db, school, f"Big {i}", 5 if i % 2 == 0 else 6, [head])
            for j in range(80):
                admin.add_pupil(db, c, f"Pupil {i}-{j}", "girl")
            db.flush()
            classes.append(c.id)
        db.commit()
        items = practice.curriculum(pool=exercises.pool(db, school.id))[:200]
    (data / "load.json").write_text(json.dumps({"classes": classes, "items": items}))
    print(f"Hub ready in {data}: 10 classes of 80, {len(items)} practice items.")


async def run(data: Path, base: str, tablets: int) -> None:
    cfg = json.loads((data / "load.json").read_text())
    times: dict[str, list[float]] = {}
    errors: dict[tuple[str, object], int] = {}

    async def timed(name, call):
        t = time.perf_counter()
        try:
            r = await call
        except httpx.HTTPError as exc:
            r, code = None, type(exc).__name__
        else:
            code = r.status_code
        times.setdefault(name, []).append(time.perf_counter() - t)
        if r is None or r.status_code >= 400:
            errors[(name, code)] = errors.get((name, code), 0) + 1
        return r

    async def tablet(i):
        async with httpx.AsyncClient(base_url=base, timeout=120) as c:
            await timed(
                "teacher sign-in", c.post("/teacher/signin", data={"teacher_id": 1, "pin": "1234"})
            )
            cid = cfg["classes"][i % len(cfg["classes"])]
            await timed("open device", c.post("/teacher/device/open", data={"class_id": cid}))
            r = await timed("class list", c.get("/signin"))
            pids = [
                int(x) for x in re.findall(r'name="pupil_id" value="(\d+)"', r.text if r else "")
            ]
            pids = pids or [0]
            await timed("pupil sign-in", c.post("/signin", data={"pupil_id": pids[0]}))
            for _ in range(5):
                body = {
                    "answers": [
                        {
                            "key": uuid.uuid4().hex,
                            "pupil": random.choice(pids),
                            "item": random.choice(cfg["items"]),
                            "answer": "x",
                        }
                        for _ in range(200)
                    ],
                    "events": [
                        {
                            "key": uuid.uuid4().hex,
                            "pupil": random.choice(pids),
                            "kind": "practice",
                            "seconds": 30,
                        }
                        for _ in range(50)
                    ],
                }
                await timed("sync 250 entries", c.post("/library/api/sync", json=body))
                await timed("library shelf", c.get("/library/"))
                await timed("practice page", c.get("/library/practice"))

    async def teacher(_):
        async with httpx.AsyncClient(base_url=base, timeout=120) as c:
            await c.post("/teacher/signin", data={"teacher_id": 1, "pin": "1234"})
            for cid in cfg["classes"][:3]:
                await timed("class progress (80)", c.get(f"/library/teacher/classes/{cid}"))
                await timed("reading-check class", c.get(f"/reading-check/classes/{cid}"))
                await timed(
                    "maths class grid", c.get("/subjects/maths/teacher", params={"class_id": cid})
                )
            await timed("health page", c.get("/ops/health"))

    t = time.perf_counter()
    await asyncio.gather(*[tablet(i) for i in range(tablets)], *[teacher(i) for i in range(5)])
    print(f"{tablets} tablets + 5 teachers in {time.perf_counter() - t:.1f} s")
    for name, v in times.items():
        v.sort()
        p95 = v[max(int(len(v) * 0.95) - 1, 0)]
        print(
            f"{name:22s} n={len(v):4d} median={statistics.median(v) * 1000:6.0f} ms "
            f"p95={p95 * 1000:6.0f} ms worst={v[-1] * 1000:6.0f} ms"
        )
    print("errors:", errors or "none")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["setup", "run"])
    ap.add_argument("data", type=Path)
    ap.add_argument("--base", default="http://127.0.0.1:8077")
    ap.add_argument("--tablets", type=int, default=40)
    a = ap.parse_args()
    if a.step == "setup":
        setup(a.data)
    else:
        asyncio.run(run(a.data, a.base, a.tablets))


if __name__ == "__main__":
    main()
