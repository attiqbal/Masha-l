from datetime import datetime, timedelta

from mashal.library import practice

NOW = datetime(2027, 9, 1, 9, 0)


def test_schedule_moves_up_on_right_and_back_to_one_on_wrong():
    assert practice.next_state(1, True, NOW) == (2, NOW + timedelta(days=1))
    assert practice.next_state(4, True, NOW) == (5, NOW + timedelta(days=21))
    assert practice.next_state(5, True, NOW) == (5, NOW + timedelta(days=21))
    assert practice.next_state(4, False, NOW) == (1, NOW)


def test_every_curriculum_item_builds_and_its_answer_is_a_choice():
    ids = practice.curriculum()
    assert len(ids) == len(set(ids)) > 30
    for i in ids:
        it = practice.item(i)
        assert it is not None
        if it.kind == "build":
            assert "".join(it.choices) != it.answer
            assert sorted(it.choices) == sorted(practice.words()[it.word_id].letters)
        else:
            assert it.answer in it.choices
            assert len(set(it.choices)) == len(it.choices)


def test_items_are_the_same_every_time():
    assert practice.item("first:apple") == practice.item("first:apple")


def test_first_letter_choices_include_lookalikes():
    it = practice.item("first:bread")  # ډوډۍ starts with ډ; د and ذ look alike
    assert it.answer == "ډ"
    assert set(it.choices) & set("دذ")


def test_unknown_items_are_none():
    assert practice.item("first:nope") is None
    assert practice.item("dance:apple") is None
    assert practice.item("picture") is None


def test_marking_is_exact():
    it = practice.item("build:apple")
    assert practice.mark(it, "مڼه")
    assert not practice.mark(it, "مڼه ")
    assert not practice.mark(it, "منه")
