import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from mashal.core import content as wf
from mashal.core.content_models import ContentEvent, ContentVersion
from mashal.core.models import Teacher


@pytest.fixture
def teachers(db, demo):
    t = {x.name: x for x in db.scalars(select(Teacher))}
    return t["Teacher A"], t["Teacher B"], t["Head Teacher"]


def _draft(db, author, **kw):
    return wf.create_item(
        db, wf.Actor.of(author), kind="story", title="کیسه", body="متن", grade=5, **kw
    )


def test_human_draft_needs_one_other_teacher(db, teachers):
    a, b, _ = teachers
    v = _draft(db, a)
    assert v.status == "draft" and not v.ai_drafted
    wf.submit_for_review(db, v, wf.Actor.of(a))
    with pytest.raises(wf.WorkflowError, match="another teacher"):
        wf.review(db, v, wf.Actor.of(a), approve=True)
    wf.review(db, v, wf.Actor.of(b), approve=True)
    assert v.status == "approved"
    assert wf.published(db) == []  # approved is not yet visible to pupils
    wf.publish(db, v, wf.Actor.of(b))
    assert wf.published(db) == [v]


def test_ai_draft_needs_two_different_teachers(db, teachers):
    a, b, head = teachers
    v = wf.create_item(
        db, wf.Actor.ai(requested_by=a), kind="exercise", title="AI", grade=5, school_id=a.school_id
    )
    assert v.ai_drafted
    wf.submit_for_review(db, v, wf.Actor.of(a))
    wf.review(db, v, wf.Actor.of(a), approve=True)  # asker may approve: they did not write it
    assert v.status == "in_review"
    with pytest.raises(wf.WorkflowError, match="already reviewed"):
        wf.review(db, v, wf.Actor.of(a), approve=True)
    wf.review(db, v, wf.Actor.of(head), approve=True)
    assert v.status == "approved"


@pytest.mark.parametrize("actor", [wf.Actor.ai(), wf.Actor.system()])
def test_no_ai_or_system_ever_approves_or_publishes(db, teachers, actor):
    a, b, _ = teachers
    v = _draft(db, a)
    with pytest.raises(wf.NotATeacher):
        wf.submit_for_review(db, v, actor)
    wf.submit_for_review(db, v, wf.Actor.of(a))
    with pytest.raises(wf.NotATeacher):
        wf.review(db, v, actor, approve=True)
    wf.review(db, v, wf.Actor.of(b), approve=True)
    with pytest.raises(wf.NotATeacher):
        wf.publish(db, v, actor)


def test_ai_with_a_teacher_attached_is_still_not_a_teacher(db, teachers):
    a, b, _ = teachers
    v = _draft(db, a)
    wf.submit_for_review(db, v, wf.Actor.of(a))
    with pytest.raises(wf.NotATeacher):
        wf.review(db, v, wf.Actor.ai(requested_by=b), approve=True)


def test_database_refuses_ai_approval_event(db, teachers):
    v = _draft(db, teachers[0])
    db.add(
        ContentEvent(
            version_id=v.id, from_status="in_review", to_status="approved", actor_kind="ai"
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


def test_database_refuses_approval_without_teacher_reviews(db, teachers):
    v = _draft(db, teachers[0])
    db.commit()
    with pytest.raises(IntegrityError, match="approval needs teacher reviews"):
        db.execute(text("UPDATE content_versions SET status='approved' WHERE id=:i"), {"i": v.id})
    db.rollback()


def test_database_refuses_clearing_the_ai_flag(db, teachers):
    v = wf.create_item(db, wf.Actor.ai(), kind="story", title="x", school_id=teachers[0].school_id)
    db.commit()
    with pytest.raises(IntegrityError, match="ai_drafted cannot change"):
        db.execute(text("UPDATE content_versions SET ai_drafted=0 WHERE id=:i"), {"i": v.id})
    db.rollback()


def test_history_is_append_only(db, teachers):
    _draft(db, teachers[0])
    db.commit()
    with pytest.raises(IntegrityError, match="append-only"):
        db.execute(text("UPDATE content_events SET actor_kind='teacher'"))
    db.rollback()


def test_request_changes_resets_approvals(db, teachers):
    a, b, head = teachers
    v = wf.create_item(
        db, wf.Actor.ai(requested_by=a), kind="story", title="x", school_id=a.school_id
    )
    wf.submit_for_review(db, v, wf.Actor.of(a))
    wf.review(db, v, wf.Actor.of(a), approve=True)
    with pytest.raises(wf.WorkflowError, match="say what"):
        wf.review(db, v, wf.Actor.of(b), approve=False)
    wf.review(db, v, wf.Actor.of(b), approve=False, note="spelling")
    assert v.status == "draft"
    wf.edit_draft(db, v, wf.Actor.of(b), body="fixed")
    wf.submit_for_review(db, v, wf.Actor.of(b))
    wf.review(db, v, wf.Actor.of(head), approve=True)
    assert v.status == "in_review"  # A's approval was for the old round
    wf.review(db, v, wf.Actor.of(a), approve=True)
    assert v.status == "approved"


def test_editing_published_makes_new_version_and_retires_old(db, teachers):
    a, b, _ = teachers
    v1 = _draft(db, a)
    wf.submit_for_review(db, v1, wf.Actor.of(a))
    wf.review(db, v1, wf.Actor.of(b), approve=True)
    wf.publish(db, v1, wf.Actor.of(b))

    v2 = wf.new_version(db, v1.item, wf.Actor.of(a), body="نوی متن")
    assert (v2.version, v2.status) == (2, "draft")
    with pytest.raises(wf.WorkflowError):
        wf.new_version(db, v1.item, wf.Actor.of(a))
    assert wf.published(db) == [v1]  # pupils keep v1 while v2 is reviewed

    wf.submit_for_review(db, v2, wf.Actor.of(a))
    wf.review(db, v2, wf.Actor.of(b), approve=True)
    wf.publish(db, v2, wf.Actor.of(b))
    assert v1.status == "retired"
    assert wf.published(db) == [v2]


def test_published_text_cannot_be_edited_in_place(db, teachers):
    a, b, _ = teachers
    v = _draft(db, a)
    wf.submit_for_review(db, v, wf.Actor.of(a))
    with pytest.raises(wf.WorkflowError):
        wf.edit_draft(db, v, wf.Actor.of(a), body="sneaky")


def test_other_school_cannot_review(db, teachers):
    from mashal.core import admin

    a, _, _ = teachers
    other = admin.add_school(db, "Other")
    outsider = admin.add_teacher(db, other, "Outsider", "1111")
    v = _draft(db, a)
    wf.submit_for_review(db, v, wf.Actor.of(a))
    with pytest.raises(wf.NotATeacher):
        wf.review(db, v, wf.Actor.of(outsider), approve=True)


def test_district_content_is_visible_to_every_school(db, teachers):
    a, b, _ = teachers
    v = wf.create_item(db, wf.Actor.system(), kind="knowledge_page", title="Water")
    assert v.item.school_id is None
    wf.submit_for_review(db, v, wf.Actor.of(a))
    wf.review(db, v, wf.Actor.of(b), approve=True)
    wf.publish(db, v, wf.Actor.of(a))
    assert wf.published(db, school_id=a.school_id, kind="knowledge_page") == [v]
    assert wf.get_published(db, v.id) is v
    assert db.scalars(select(ContentVersion)).all() == [v]
