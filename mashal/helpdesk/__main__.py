"""`python -m mashal.helpdesk`: guides, ratings and feedback for the community help desk.

    python -m mashal.helpdesk status
    python -m mashal.helpdesk load-guides pack.json [--school-id N]
    python -m mashal.helpdesk ratings
    python -m mashal.helpdesk export [--out DIR]

`load-guides` adds guides as drafts: teachers approve and publish them in the content pages.
`ratings` prints helpers' ratings per model, the numbers to record with
`python -m mashal.ai gate community_questions ...` and `... gate translation ...`.
`export` writes rated answers and helpers' corrected Pashto to a file on the hub, for improving
the models elsewhere. Nothing is ever sent from the hub.
"""

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from mashal.ai.config import AIConfig, AIConfigError
from mashal.config import load_settings
from mashal.db import make_engine, make_sessionmaker
from mashal.helpdesk import desk, guides
from mashal.helpdesk.config import HelpdeskConfig


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m mashal.helpdesk")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    lg = sub.add_parser("load-guides", help="add a guide pack as drafts for teachers to approve")
    lg.add_argument("pack")
    lg.add_argument("--school-id", type=int, default=None, help="default: district-wide")
    sub.add_parser("ratings")
    ex = sub.add_parser("export", help="write rated answers and corrections to a file")
    ex.add_argument("--out", default=None)
    a = ap.parse_args(argv)

    settings = load_settings()
    if a.cmd == "status":
        try:
            cfg = replace(AIConfig.from_env(), enabled=settings.ai_enabled)
        except AIConfigError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        on, reason = desk.ai_state(cfg, HelpdeskConfig.from_env(), settings.data_dir)
        print(json.dumps({"ai_answers": on, "reason": reason}, indent=2))
        return 0

    import mashal.models  # noqa: F401 - registers every table
    from mashal.db import Base

    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    with make_sessionmaker(engine)() as db:
        if a.cmd == "load-guides":
            try:
                made = guides.load_pack(db, Path(a.pack), a.school_id)
            except (OSError, ValueError) as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 2
            db.commit()
            print(f"Added {len(made)} guide(s) as drafts. Teachers approve them in Content.")
            return 0
        if a.cmd == "ratings":
            print(json.dumps(desk.ratings(db), indent=2, ensure_ascii=False))
            return 0
        out = Path(a.out) if a.out else settings.data_dir / "helpdesk" / "exports"
        path, n = desk.export_feedback(db, out)
        print(f"Wrote {n} rated answer(s) to {path}. Share it only with the council's agreement.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
