from sqlalchemy import select

from mashal.core.models import Teacher
from mashal.subjects.health import pack


def test_sources_page_needs_a_teacher(client):
    response = client.get("/subjects/health/teacher/sources")
    assert response.status_code in (302, 303, 307)


def test_sources_page_lists_facts_and_sources(client, db, demo):
    teacher = db.scalars(select(Teacher).filter_by(name="Teacher A")).one()
    client.post("/teacher/signin", data={"teacher_id": teacher.id, "pin": "1234"})
    response = client.get("/subjects/health/teacher/sources")
    assert response.status_code == 200
    html = response.text
    for lesson in pack.lessons():
        assert lesson.data["title_en"] in html
    for source in pack.sources().values():
        assert source.url in html
    assert "not loaded on this hub yet" in html
