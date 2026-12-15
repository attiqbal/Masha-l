"""Made-up sample classes, pupils and passages for trying the reading check.

    MASHAL_DATA_DIR=./demo python -m mashal.reading_check.sample
    MASHAL_DATA_DIR=./demo uv run mashal serve     # then open /reading-check/

Only for a demo database: it refuses to run if any class already exists.
Goes away with the temporary RcStub* tables once the core models land.
"""

from sqlalchemy.orm import Session

from .models import RcStubClass, RcStubPassage, RcStubPupil

PASSAGES = [
    (
        "زموږ کلی",
        5,
        "زه ښوونځي ته ځم . زما نوم احمد دی . زموږ کلی ښکلی دی . ماشومان کتابونه لولي . "
        "زموږ ښوونځی لوی دی . ښوونکی موږ ته کیسې وايي . زه هره ورځ لولم .",
    ),
    (
        "بازار ته تګ",
        6,
        "مور او زه بازار ته ځو . موږ ډوډۍ ، مڼې او وريجې اخلو . "
        "دوکاندار راته بيه وايي . زه پيسې شمېرم او پاتې پيسې بېرته اخلم .",
    ),
]


def seed(db: Session) -> bool:
    if db.query(RcStubClass).first() is not None:
        return False
    db.add_all(
        [RcStubClass(id=1, name="Grade 5 A", grade=5), RcStubClass(id=2, name="Grade 6 A", grade=6)]
    )
    db.add_all(
        RcStubPupil(class_id=c, name=n, sex=s)
        for c, n, s in [
            (1, "Pupil 01", "girl"),
            (1, "Pupil 02", "boy"),
            (1, "Pupil 03", "girl"),
            (2, "Pupil 04", "boy"),
            (2, "Pupil 05", "girl"),
        ]
    )
    db.add_all(RcStubPassage(title=t, grade=g, body=b) for t, g, b in PASSAGES)
    db.commit()
    return True


if __name__ == "__main__":
    import importlib

    from mashal.config import load_settings
    from mashal.db import Base, make_engine, make_sessionmaker

    settings = load_settings()
    engine = make_engine(settings.database_url)
    importlib.import_module("mashal.models")
    Base.metadata.create_all(engine)
    with make_sessionmaker(engine)() as session:
        print("Sample data added." if seed(session) else "Classes already exist; nothing added.")
