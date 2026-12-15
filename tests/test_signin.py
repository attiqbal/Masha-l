from sqlalchemy import select

from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.core.security import MAX_FAILED_PINS


def _teacher(db, name):
    return db.scalars(select(Teacher).where(Teacher.name == name)).one()


def _class(db, name):
    return db.scalars(select(SchoolClass).where(SchoolClass.name == name)).one()


def _teacher_signin(client, teacher, pin="1234"):
    return client.post("/teacher/signin", data={"teacher_id": teacher.id, "pin": pin})


def test_closed_device_shows_ask_your_teacher(client, demo):
    r = client.get("/")
    assert r.status_code == 200
    assert "Ask your teacher" in r.text
    assert client.get("/signin").headers["location"] == "/"


def test_teacher_pin_sign_in(client, db, demo):
    teacher = _teacher(db, "Teacher A")
    assert _teacher_signin(client, teacher, "9999").headers["location"].endswith("error=wrong")
    assert client.get("/teacher").headers["location"] == "/teacher/signin"
    r = _teacher_signin(client, teacher)
    assert r.headers["location"] == "/teacher"
    assert "Teacher A" in client.get("/teacher").text


def test_teacher_locked_after_repeated_wrong_pins(client, db, demo):
    teacher = _teacher(db, "Teacher A")
    for _ in range(MAX_FAILED_PINS):
        _teacher_signin(client, teacher, "0000")
    r = _teacher_signin(client, teacher)  # right PIN, but locked
    assert r.headers["location"].endswith("error=locked")


def test_full_class_list_sign_in(client, db, demo):
    teacher = _teacher(db, "Teacher A")
    grade5 = _class(db, "Grade 5")
    _teacher_signin(client, teacher)
    r = client.post("/teacher/device/open", data={"class_id": grade5.id})
    assert r.headers["location"] == "/signin"
    # The teacher is signed out of the shared device.
    assert client.get("/teacher").status_code == 303

    page = client.get("/signin")
    names = [p.display_name for p in grade5.pupils]
    assert all(n in page.text for n in names)

    pupil = grade5.pupils[0]
    r = client.post("/signin", data={"pupil_id": pupil.id})
    assert r.headers["location"] == "/pupil"
    home = client.get("/pupil")
    assert home.status_code == 200 and pupil.display_name in home.text
    assert client.get("/").headers["location"] == "/pupil"

    client.post("/signout")
    assert client.get("/pupil").headers["location"] == "/"


def test_pupil_cannot_pick_name_from_another_class(client, db, demo):
    teacher = _teacher(db, "Teacher A")
    grade5, grade6 = _class(db, "Grade 5"), _class(db, "Grade 6")
    _teacher_signin(client, teacher)
    client.post("/teacher/device/open", data={"class_id": grade5.id})
    only_in_6 = next(
        p for p in grade6.pupils if p.display_name not in {q.display_name for q in grade5.pupils}
    )
    client.post("/signin", data={"pupil_id": only_in_6.id})
    assert client.get("/pupil").status_code == 303


def test_teacher_cannot_open_device_for_class_they_do_not_teach(client, db, demo):
    _teacher_signin(client, _teacher(db, "Teacher A"))
    grade6 = _class(db, "Grade 6")
    r = client.post("/teacher/device/open", data={"class_id": grade6.id})
    assert r.headers["location"] == "/teacher"
    assert client.get("/signin").headers["location"] == "/"


def test_inactive_pupil_is_hidden(client, db, demo):
    grade5 = _class(db, "Grade 5")
    gone = grade5.pupils[0]
    gone.is_active = False
    db.commit()
    _teacher_signin(client, _teacher(db, "Head Teacher"))
    client.post("/teacher/device/open", data={"class_id": grade5.id})
    assert gone.display_name not in client.get("/signin").text
    client.post("/signin", data={"pupil_id": gone.id})
    assert client.get("/pupil").status_code == 303


def test_pupils_have_no_credentials():
    assert not any(c.name in ("password", "pin_hash", "email") for c in Pupil.__table__.columns)
