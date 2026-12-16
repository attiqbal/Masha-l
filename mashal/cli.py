"""``mashal`` command: run the hub and set up a school.

mashal serve
mashal school add "Government Primary School" --district Khyber
mashal teacher add --school 1 --name "..." [--head]      (asks for the PIN)
mashal teacher pin --teacher 1                           (resets a PIN)
mashal class add --school 1 --name "5A" --grade 5 --teacher 1
mashal pupils import --class 1 class-5a.csv
mashal demo                                              (sample school, PIN 1234)
mashal subjects list | load [--subject maths]            (subject content packs, as drafts)
"""

import argparse
import getpass
import sys
from pathlib import Path

from mashal.config import load_settings


def _session():
    from mashal.db import Base, make_engine, make_sessionmaker
    from mashal.models import MODEL_MODULES  # noqa: F401  registers every table

    engine = make_engine(load_settings().database_url)
    Base.metadata.create_all(engine)
    from mashal.core.content_models import upgrade_content_tables

    upgrade_content_tables(engine)
    return make_sessionmaker(engine)()


def _ask_pin() -> str:
    pin = getpass.getpass("PIN (4 to 8 digits): ")
    if pin != getpass.getpass("Same PIN again: "):
        sys.exit("The PINs do not match.")
    return pin


def _demo(args: argparse.Namespace) -> None:
    """Build the demo hub in its own data folder (never the school's real data), then serve."""
    import os

    if args.static:
        from mashal.core.static_demo import build_static_demo

        n = build_static_demo(args.static, args.base)
        print(f"Static demo written to {args.static} ({n} files), served under {args.base}")
        return

    data_dir = Path(args.data_dir or os.environ.get("MASHAL_DEMO_DIR", "demo-data")).resolve()
    os.environ["MASHAL_DATA_DIR"] = str(data_dir)
    os.environ.pop("MASHAL_DATABASE_URL", None)

    from mashal.core.demo import build_demo_hub
    from mashal.main import create_app

    app = create_app()  # creates the tables
    with app.state.sessionmaker() as db:
        try:
            counts = build_demo_hub(db)
            print(
                f"Demo hub built in {data_dir}: {counts['pupils']} pupils, "
                f"{counts['stories']} published stories, {counts['checks']} reading checks."
            )
        except RuntimeError:
            print(f"Using the demo hub already in {data_dir}.")
    print("Teachers: Head Teacher, Teacher A, Teacher B. PIN 1234. Walkthrough: docs/DEMO.md")
    if not args.no_serve:
        import uvicorn

        print(f"Open http://localhost:{args.port}")
        uvicorn.run(app, host="0.0.0.0", port=args.port)  # noqa: S104 - school Wi-Fi


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mashal")
    sub = parser.add_subparsers(dest="cmd", required=True)

    serve = sub.add_parser("serve", help="run the hub web server")
    serve.add_argument("--host", default="0.0.0.0")  # noqa: S104 - serves the school Wi-Fi
    serve.add_argument("--port", type=int, default=8000)

    school = sub.add_parser("school").add_subparsers(dest="action", required=True)
    s_add = school.add_parser("add")
    s_add.add_argument("name")
    s_add.add_argument("--district", default="")

    teacher = sub.add_parser("teacher").add_subparsers(dest="action", required=True)
    t_add = teacher.add_parser("add")
    t_add.add_argument("--school", type=int, required=True)
    t_add.add_argument("--name", required=True)
    t_add.add_argument("--head", action="store_true")
    t_pin = teacher.add_parser("pin")
    t_pin.add_argument("--teacher", type=int, required=True)

    cls = sub.add_parser("class").add_subparsers(dest="action", required=True)
    c_add = cls.add_parser("add")
    c_add.add_argument("--school", type=int, required=True)
    c_add.add_argument("--name", required=True)
    c_add.add_argument("--grade", type=int, required=True)
    c_add.add_argument("--teacher", type=int, action="append", default=[])

    pupils = sub.add_parser("pupils").add_subparsers(dest="action", required=True)
    p_imp = pupils.add_parser("import")
    p_imp.add_argument("--class", dest="class_id", type=int, required=True)
    p_imp.add_argument("csv", type=Path)

    kol = sub.add_parser("kolibri", help="Kolibri-compatible export and import")
    kol = kol.add_subparsers(dest="action", required=True)
    k_exp = kol.add_parser("export", help="write published content as a ricecooker CSV channel")
    k_exp.add_argument("out_dir", type=Path)
    k_exp.add_argument("--school", type=int, default=None)
    k_imp = kol.add_parser("import", help="import HTML5 apps from a CSV channel as drafts")
    k_imp.add_argument("in_dir", type=Path)
    k_imp.add_argument("--grade", type=int, default=None)
    k_imp.add_argument("--kind", default="story")

    subj = sub.add_parser("subjects", help="school subjects and their content packs")
    subj_sub = subj.add_subparsers(dest="action", required=True)
    subj_sub.add_parser("list", help="list the subjects this hub knows")
    s_load = subj_sub.add_parser("load", help="import content packs as drafts for teachers")
    s_load.add_argument("--subject", help="one subject's key (default: every subject)")

    demo = sub.add_parser("demo", help="build a demo hub and serve it")
    demo.add_argument(
        "--data-dir", default=None, help="where the demo hub keeps its data (default ./demo-data)"
    )
    demo.add_argument("--no-serve", action="store_true", help="build it, but do not serve")
    demo.add_argument("--port", type=int, default=8000)
    demo.add_argument(
        "--static",
        metavar="OUT_DIR",
        type=Path,
        help="write a static click-through copy (for GitHub Pages) instead",
    )
    demo.add_argument("--base", default="/", help="URL path the static copy is served under")
    return parser


def main(argv: list[str] | None = None) -> None:
    args = _parser().parse_args(argv)

    if args.cmd == "demo":
        _demo(args)
        return

    if args.cmd == "serve":
        import uvicorn

        uvicorn.run("mashal.main:create_app", factory=True, host=args.host, port=args.port)
        return

    from mashal.core import admin
    from mashal.core.models import School, SchoolClass, Teacher

    with _session() as db:
        if args.cmd == "school":
            print(admin.add_school(db, args.name, args.district).id)
        elif args.cmd == "teacher" and args.action == "add":
            school = db.get(School, args.school) or sys.exit("No such school.")
            role = "head" if args.head else "teacher"
            print(admin.add_teacher(db, school, args.name, _ask_pin(), role).id)
        elif args.cmd == "teacher" and args.action == "pin":
            teacher = db.get(Teacher, args.teacher) or sys.exit("No such teacher.")
            admin.set_teacher_pin(db, teacher, _ask_pin())
        elif args.cmd == "class":
            school = db.get(School, args.school) or sys.exit("No such school.")
            teachers = [db.get(Teacher, t) for t in args.teacher]
            if None in teachers:
                sys.exit("No such teacher.")
            print(admin.add_class(db, school, args.name, args.grade, teachers).id)
        elif args.cmd == "kolibri" and args.action == "export":
            from mashal.core.kolibri import export_channel

            n = export_channel(db, args.out_dir, school_id=args.school)
            print(f"Exported {n} published items to {args.out_dir} (Channel.csv, Content.csv).")
        elif args.cmd == "kolibri" and args.action == "import":
            from mashal.core.kolibri import import_channel

            report = import_channel(db, args.in_dir, kind=args.kind, grade=args.grade)
            print(f"Imported {len(report.drafts)} drafts for teachers to review.")
            for line in report.skipped:
                print("Skipped:", line)
        elif args.cmd == "subjects" and args.action == "list":
            from mashal.subjects.registry import subjects

            for spec in subjects().values():
                print(f"{spec.key:12} {spec.icon} {spec.name_en} / {spec.name_ps}")
        elif args.cmd == "subjects" and args.action == "load":
            from mashal.subjects.packs import load

            report = load(db, args.subject)
            print(f"Imported {len(report.drafts)} drafts for teachers to review.")
            for line in report.skipped:
                print("Skipped:", line)
        elif args.cmd == "pupils":
            school_class = db.get(SchoolClass, args.class_id) or sys.exit("No such class.")
            print(len(admin.import_class_list(db, school_class, args.csv)), "pupils added")
        db.commit()


if __name__ == "__main__":
    main()
