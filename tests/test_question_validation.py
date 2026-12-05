

from app.controllers.questions import blank_form, validate


def make(**changes):
    f = blank_form()
    f.update(question_text="What is 1+1?", topic="Math", difficulty="easy")
    f.update(changes)
    return f


def test_mcq_needs_exactly_one_correct_option():
    f = make(type="mcq", opts=["1", "2", "3", "4"], correct=["0", "1"])
    assert "correct" in validate(f)
    f["correct"] = ["1"]
    assert validate(f) == {}


def test_multi_select_needs_at_least_one_correct():
    f = make(type="multi_select", opts=["a", "b", "c", "d"], correct=[])
    assert "correct" in validate(f)


def test_true_false_needs_a_value():
    assert "correct" in validate(make(type="true_false"))
    assert validate(make(type="true_false", tf="true")) == {}


def test_matching_needs_three_to_six_pairs():
    f = make(type="matching")
    f["left"][:2], f["right"][:2] = ["a", "b"], ["1", "2"]
    assert "pairs" in validate(f)
    f["left"][2], f["right"][2] = "c", "3"
    assert validate(f) == {}


def test_missing_text_gives_error():
    assert "question_text" in validate(make(type="true_false", tf="true",
                                            question_text=""))