"""Send odd input to every page as head teacher, pupil and nobody; print any 5xx.
See tests_stress/README.md."""

import random
import re
import tempfile
from pathlib import Path

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from mashal.config import Settings
from mashal.core.demo import build_demo_hub
from mashal.main import create_app

VALUES = [
    "",
    "0",
    "-1",
    "99999999999999999999",
    "1e309",
    "nan",
    "' OR 1=1--",
    "../../etc/passwd",
    "\x00",
    "ا" * 300,
    "<script>alert(1)</script>",
    "{{7*7}}",
    "2026-13-45",
    "//evil.example",
]
PATH_VALUES = ["1", "2", "0", "-1", "99999999999999999999", "x", "english", "publish", "a" * 300]
FIELDS = [
    "pupil_id",
    "passage_id",
    "last_word",
    "seconds",
    "errors",
    "note",
    "round_id",
    "class_id",
    "name",
    "grade",
    "pin",
    "role",
    "kind",
    "granted",
    "method",
    "guardian_name",
    "title",
    "body",
    "answer",
    "question",
    "teacher_id",
    "active",
    "sex",
    "start",
    "end",
    "level",
    "step",
    "words",
    "choice",
    "count",
    "source_id",
    "lang",
    "next",
    "to",
    "msg",
    "error",
]


def routes(app):
    def walk(rs):
        for r in rs:
            inner = getattr(r, "original_router", None)
            if inner is not None:
                yield from walk(inner.routes)
            elif isinstance(r, APIRoute):
                yield r

    yield from walk(app.routes)


def main(seed: int = 1) -> int:
    random.seed(seed)
    app = create_app(Settings(data_dir=Path(tempfile.mkdtemp()), secret_key="fuzz"))
    with app.state.sessionmaker() as db:
        build_demo_hub(db)
        db.commit()

    def client():
        return TestClient(app, follow_redirects=False, raise_server_exceptions=False)

    head, pupil, nobody = client(), client(), client()
    head.post("/teacher/signin", data={"teacher_id": 1, "pin": "1234"})
    pupil.post("/teacher/signin", data={"teacher_id": 2, "pin": "1234"})
    pupil.post("/teacher/device/open", data={"class_id": 1})
    pupil.post("/signin", data={"pupil_id": 1})
    failures = set()
    for r in routes(app):
        for method in r.methods - {"HEAD"}:
            if r.path.endswith("signout") or r.path.endswith("device/close"):
                continue
            for _ in range(15):
                url = re.sub(r"\{[^}]+\}", lambda m: random.choice(PATH_VALUES), r.path)
                data = {f: random.choice(VALUES) for f in random.sample(FIELDS, 10)}
                for c in (head, pupil, nobody):
                    if method == "GET":
                        res = c.get(url, params=data)
                    else:
                        res = c.request(method, url, data=data)
                    if res.status_code >= 500:
                        failures.add((method, r.path, res.status_code))
    for f in sorted(failures):
        print(*f)
    print(f"{len(failures)} route(s) answered with a server error.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
