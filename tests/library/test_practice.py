from datetime import datetime, timedelta

from mashal.library import content, practice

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
            assert sorted(it.choices) == sorted(content.words()[it.word_id].letters)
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


def test_new_kinds():
    m = practice.item("match:apple")
    assert m.prompt == "مڼه" and m.answer == "🍎" and m.answer in m.choices
    miss = practice.item("missing:apple")
    assert practice.TATWEEL in miss.prompt and miss.answer in miss.choices
    assert miss.prompt.replace(practice.TATWEEL, miss.answer) == "مڼه"
    shape = practice.item("shape:ښ")
    assert shape.prompt == practice.ZWJ + "ښ" + practice.ZWJ and "ښ" in shape.choices
    assert practice.item("shape:x") is None
    assert practice.item("missing:horse") is None  # اس is too short to hide a letter


def test_ye_letters_are_never_offered_where_they_look_the_same():
    for i in practice.curriculum():
        it = practice.item(i)
        if it.kind in ("first", "missing") and it.answer in practice.YE:
            final = it.kind == "missing" and it.prompt.endswith(practice.TATWEEL)
            if not final:
                assert set(it.choices) & set(practice.YE) == {it.answer}, i
    # Ye letters are shown in their end shape, the one that tells them apart.
    assert practice.item("shape:ي").prompt == practice.ZWJ + "ي"


def test_hidden_words_and_letters_leave_practice():
    hidden = frozenset({"apple", "ښ"})
    assert practice.item("picture:apple", hidden) is None
    assert practice.item("shape:ښ", hidden) is None
    assert not any(i.endswith(":apple") or i == "shape:ښ" for i in practice.curriculum(hidden))
