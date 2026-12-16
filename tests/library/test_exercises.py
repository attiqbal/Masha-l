"""Practice words and letters are content: drafted, approved by a teacher, published."""

from sqlalchemy import select

from mashal.core import content as wf
from mashal.core.models import Teacher
from mashal.library import content, exercises, language, practice


def _teacher(db, name):
    return db.scalars(select(Teacher).filter_by(name=name)).one()


def _publish(db, v, writer="Teacher A", approver="Teacher B"):
    wf.submit_for_review(db, v, wf.Actor.of(_teacher(db, writer)))
    wf.review(db, v, wf.Actor.of(_teacher(db, approver)), approve=True)
    wf.publish(db, v, wf.Actor.of(_teacher(db, approver)))
    db.flush()


def test_word_lines_parse_and_bad_lines_are_skipped_not_guessed():
    p = exercises.parse(
        "words",
        "مڼه | apple | 🍎\n"
        "پیشو | Cat\n"
        "\n"
        "كتاب | book\n"  # Arabic kaf
        "دوه کلمې | two words\n"
        "just english\n"
        "مڼه | apple\n",
    )
    assert [w.id for w in p.words] == ["apple", "cat"]
    assert p.words[0].picture == "🍎" and p.words[1].picture == ""
    assert p.words[0].letters == ("م", "ڼ", "ه")
    assert [pr.line for pr in p.problems] == [4, 5, 6, 7]
    assert "kaf" in p.problems[0].why


def test_letter_lines_parse_with_joining_from_a_fixed_table():
    p = exercises.parse("letters", "ب | باران | rain\nد | دروازه | door\nس | کور | house\n")
    assert [(x.letter, x.joins_left) for x in p.letters] == [("ب", True), ("د", False)]
    assert p.problems[0].line == 3  # کور has no س


def test_bundled_sets_round_trip_to_the_bundled_words_and_letters():
    words, letters = {}, []
    for s in exercises.bundled_sets():
        p = exercises.parse(s.practice, s.body)
        assert p.problems == (), s.source_id
        words |= {w.id: w for w in p.words}
        letters += p.letters
    assert words == content.words()
    assert tuple(letters) == content.letters()


def test_nothing_published_means_nothing_to_practise(client, db, demo, signin):
    drafts = exercises.import_sets(db)
    db.commit()
    assert exercises.pool(db, demo.id) == exercises.Pool()
    signin("ملالۍ")
    assert client.get("/library/api/deck").json()["items"] == []
    assert exercises.import_sets(db) == [] and len(drafts) == 7  # six word sets and the letters


def test_only_published_sets_reach_pupils(client, db, demo, signin):
    sets = {v.data["source_id"]: v for v in exercises.import_sets(db)}
    _publish(db, sets["words-food"])
    db.commit()
    pool = exercises.pool(db, demo.id)
    assert "apple" in pool.words and "cat" not in pool.words and pool.letters == ()
    signin("ملالۍ")
    ids = [i["id"] for i in client.get("/library/api/deck?limit=40").json()["items"]]
    assert ids and all(i.split(":")[1] in content.words() for i in ids)
    assert all(i.split(":")[1] in exercises.word_sets()[1]["words"] for i in ids)


def test_editing_a_set_makes_a_new_version_and_keeps_word_ids(client, db, pupil):
    school_id = pupil.school_class.school_id
    food = next(v for v in exercises.sets(db, school_id) if v.data["source_id"] == "words-food")
    a = _teacher(db, "Teacher A")
    new = wf.new_version(db, food.item, wf.Actor.of(a))
    wf.edit_draft(db, new, wf.Actor.of(a), body=new.body + "\nانار | pomegranate | 🍎")
    # Until the new version is published, pupils keep the old one.
    assert "pomegranate" not in exercises.pool(db, school_id).words
    _publish(db, new)
    db.commit()
    pool = exercises.pool(db, school_id)
    assert "pomegranate" in pool.words and "apple" in pool.words
    assert practice.item("first:pomegranate", pool=pool).answer == "ا"


def test_a_word_needing_a_fix_comes_back_when_its_set_is_edited(client, db, pupil):
    school_id = pupil.school_class.school_id
    pool = exercises.pool(db, school_id)
    t = language.find_target(db, school_id, "word:apple")
    head = _teacher(db, "Head Teacher")
    language.record(db, head, t, "needs_fix", language.text_hash(t.text), suggestion="مڼې")
    assert "apple" in language.hidden_practice(db, school_id)
    assert practice.item("first:apple", language.hidden_practice(db, school_id), pool) is None

    food = next(v for v in exercises.sets(db, school_id) if v.data["source_id"] == "words-food")
    a = _teacher(db, "Teacher A")
    new = wf.new_version(db, food.item, wf.Actor.of(a))
    wf.edit_draft(db, new, wf.Actor.of(a), body=new.body.replace("مڼه |", "مڼې |"))
    _publish(db, new)
    # The checked text changed, so the word is back (as "changed since checked").
    assert "apple" not in language.hidden_practice(db, school_id)
    assert (
        language.statuses(db, [language.find_target(db, school_id, "word:apple")])[0].state
        == "changed"
    )


def test_letter_chart_shows_the_published_letters(client, db, demo, signin):
    signin("ملالۍ")
    assert "ښ" not in client.get("/library/letters").text.split("<main")[-1]
    letters_set = next(v for v in exercises.import_sets(db) if v.data["practice"] == "letters")
    _publish(db, letters_set)
    db.commit()
    assert "ښ" in client.get("/library/letters").text


def test_teacher_practice_page_lists_sets_and_starts_new_ones(client, db, published):
    a = _teacher(db, "Teacher A")
    client.post("/teacher/signin", data={"teacher_id": a.id, "pin": "1234"})
    r = client.get("/library/teacher/practice")
    assert r.status_code == 200
    assert "66 words and 44 letters" in r.text
    r = client.post(
        "/library/teacher/practice/new",
        data={"practice": "words", "title": "د بازار شیان", "title_en": "Market things"},
        follow_redirects=False,
    )
    assert r.status_code == 303 and r.headers["location"].startswith("/teacher/content/")
    v = exercises.sets(db, a.school_id, status="draft")[-1]
    assert v.data["practice"] == "words" and v.author_teacher_id == a.id
    assert client.get("/library/teacher/practice").text.count("draft") >= 1


def test_ai_drafted_exercises_are_not_practice_sets(db, demo):
    a = _teacher(db, "Teacher A")
    v = wf.create_item(
        db, wf.Actor.ai(a), kind="exercise", title="تمرین", body="", data={"questions": []}
    )
    assert exercises.practice_of(v) is None
    assert v not in exercises.sets(db, demo.id, status=None)
