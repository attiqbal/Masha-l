"""Import the bundled CC BY sample stories, levelled passages, practice words and letter
chart as drafts for teachers to review.

    python -m mashal.library.samples

Each sample becomes a district-wide draft made by the system, never published: a teacher
submits it, another teacher approves it, and only then can pupils read it (the core content
workflow). Running it again skips samples already imported.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core import content as wf
from mashal.core.content_models import ContentItem, ContentVersion
from mashal.library import content
from mashal.library.exercises import import_sets


def imported_source_ids(db: Session) -> set[str]:
    rows = db.scalars(
        select(ContentVersion).join(ContentItem).where(ContentItem.kind.in_(content.SAMPLE_KINDS))
    )
    return {v.data["source_id"] for v in rows if v.data and v.data.get("source_id")}


def import_samples(db: Session) -> list[ContentVersion]:
    have = imported_source_ids(db)
    made = []
    for s in content.samples():
        if s.source_id in have:
            continue
        made.append(
            wf.create_item(
                db,
                wf.Actor.system(),
                kind=s.kind,
                title=s.title,
                body=s.body,
                data=s.data,
                grade=s.grade,
            )
        )
    db.flush()
    return made


def main() -> None:
    from mashal.config import load_settings
    from mashal.db import make_engine, make_sessionmaker
    from mashal.main import create_app

    settings = load_settings()
    create_app(settings)  # creates the tables if this is a new hub
    with make_sessionmaker(make_engine(settings.database_url))() as db:
        made = import_samples(db)
        sets = import_sets(db)
        db.commit()
    print(
        f"Imported {len(made)} sample stories and passages and {len(sets)} practice sets as "
        "drafts. Teachers review them under /teacher/content."
    )


if __name__ == "__main__":
    main()
