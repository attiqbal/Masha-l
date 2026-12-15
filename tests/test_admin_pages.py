from sqlalchemy import select

from mashal.core.consent import has_consent
from mashal.core.models import Pupil, SchoolClass, Teacher


def _t(db, name):
    return db.scalars(select(Teacher).where(Teacher.name == name)).one()


def _signin(client, db, name, pin="1234"):
    client.post("/teacher/signin", data={"teacher_id": _t(db, name).id, "pin": pin})


def _class(db, name):
    return db.scalars(select(SchoolClass).where(SchoolClass.name == name)).one()


def test_head_adds_class_pastes_list_and_assigns_teacher(client, db, demo):
    _signin(client, db, "Head Teacher")
    assert "Demo Primary School" in client.get("/admin").text
    r = client.post("/admin/classes", data={"name": "Grade 5 B", "grade": 5})
    cid = int(r.headers["location"].rsplit("/", 1)[1])
    client.post(
        f"/admin/classes/{cid}/pupils", data={"names": "گلالۍ\n\nسپوږمۍ\nگلالۍ\n", "sex": "girl"}
    )
    teacher_b = _t(db, "Teacher B")
    client.post(
        f"/admin/classes/{cid}/settings",
        data={"name": "Grade 5 B", "grade": 5, "active": "true", "teacher_ids": [teacher_b.id]},
    )
    db.expire_all()
    cls = db.get(SchoolClass, cid)
    assert sorted(p.display_name for p in cls.pupils) == ["سپوږمۍ", "گلالۍ"]
    assert {p.sex for p in cls.pupils} == {"girl"}
    assert [t.name for t in cls.teachers] == ["Teacher B"]
    assert "Grade 5 B" in client.get("/admin").text


def test_duplicate_class_name_is_refused(client, db, demo):
    _signin(client, db, "Head Teacher")
    r = client.post("/admin/classes", data={"name": "Grade 5", "grade": 5})
    assert "already" in client.get(r.headers["location"]).text


def test_head_edits_and_removes_pupil(client, db, demo):
    _signin(client, db, "Head Teacher")
    pupil = _class(db, "Grade 5").pupils[0]
    client.post(f"/admin/pupils/{pupil.id}", data={"name": "  نوی   نوم ", "sex": "boy"})
    db.expire_all()
    pupil = db.get(Pupil, pupil.id)
    assert (pupil.display_name, pupil.sex, pupil.is_active) == ("نوی نوم", "boy", False)


def test_class_teacher_sees_own_class_but_cannot_edit(client, db, demo):
    _signin(client, db, "Teacher A")
    g5, g6 = _class(db, "Grade 5"), _class(db, "Grade 6")
    assert client.get(f"/admin/classes/{g5.id}").status_code == 200
    assert client.get(f"/admin/classes/{g6.id}").headers["location"] == "/admin"
    r = client.post(f"/admin/classes/{g5.id}/pupils", data={"names": "x"})
    assert r.headers["location"] == "/teacher/signin"  # not a head teacher
    r = client.post("/admin/teachers", data={"name": "x", "pin": "1234"})
    assert r.headers["location"] == "/teacher/signin"


def test_class_teacher_records_and_withdraws_consent(client, db, demo):
    _signin(client, db, "Teacher A")
    pupil = _class(db, "Grade 5").pupils[0]
    url = f"/admin/pupils/{pupil.id}/consent"
    r = client.post(
        url,
        data={
            "kind": "participation",
            "granted": "yes",
            "method": "paper_form",
            "guardian_name": "",
        },
    )
    assert "guardian" in client.get(r.headers["location"]).text
    client.post(
        url,
        data={
            "kind": "participation",
            "granted": "yes",
            "method": "paper_form",
            "guardian_name": "پلار",
            "form_version": "2027-1",
        },
    )
    assert has_consent(db, pupil.id, "participation")
    client.post(url, data={"kind": "participation", "granted": "no", "method": "verbal_witnessed"})
    db.expire_all()
    assert not has_consent(db, pupil.id, "participation")
    page = client.get(url).text
    assert "withdrawn" in page and "پلار" in page and "Teacher A" in page


def test_teacher_cannot_record_consent_for_other_class(client, db, demo):
    _signin(client, db, "Teacher A")
    g5_names = {p.display_name for p in _class(db, "Grade 5").pupils}
    other = next(p for p in _class(db, "Grade 6").pupils if p.display_name not in g5_names)
    r = client.post(
        f"/admin/pupils/{other.id}/consent",
        data={
            "kind": "participation",
            "granted": "yes",
            "method": "paper_form",
            "guardian_name": "x",
        },
    )
    assert r.headers["location"] == "/admin"
    assert not has_consent(db, other.id, "participation")


def test_head_manages_teachers(client, db, demo):
    _signin(client, db, "Head Teacher")
    client.post("/admin/teachers", data={"name": "Teacher C", "pin": "5678"})
    c = _t(db, "Teacher C")
    r = client.post("/admin/teachers", data={"name": "Bad", "pin": "12"})
    assert "PIN must be" in client.get(r.headers["location"]).text

    client.post(f"/admin/teachers/{c.id}", data={"action": "reset-pin", "pin": "1111"})
    client.post(f"/admin/teachers/{c.id}", data={"action": "deactivate"})
    db.expire_all()
    assert not db.get(Teacher, c.id).is_active


def test_school_always_keeps_a_head(client, db, demo):
    head = _t(db, "Head Teacher")
    _signin(client, db, "Head Teacher")
    r = client.post(f"/admin/teachers/{head.id}", data={"action": "deactivate"})
    assert "own account" in client.get(r.headers["location"]).text
    # Promote Teacher A, who then tries to demote the only other head: allowed (two heads).
    a = _t(db, "Teacher A")
    client.post(f"/admin/teachers/{a.id}", data={"action": "make-head"})
    client.post("/teacher/signout")
    _signin(client, db, "Teacher A")
    client.post(f"/admin/teachers/{head.id}", data={"action": "make-teacher"})
    db.expire_all()
    assert db.get(Teacher, head.id).role == "teacher"
    # Now A is the only head and cannot demote themselves.
    r = client.post(f"/admin/teachers/{a.id}", data={"action": "make-teacher"})
    assert "another head" in client.get(r.headers["location"]).text
