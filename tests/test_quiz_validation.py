from app.controllers.quizzes import blank_quiz_form, validate_quiz


def make(**changes):
    f = blank_quiz_form()
    f.update(title="Quiz 1", opening_time="2026-12-10T09:00",
             closing_time="2026-12-10T11:00")
    f.update(changes)
    return f


def test_valid_quiz_has_no_errors():
    assert validate_quiz(make()) == {}


def test_title_is_required():
    assert "title" in validate_quiz(make(title=""))


def test_time_limit_must_be_more_than_zero():
    assert "time_limit" in validate_quiz(make(time_limit="0"))
    assert "time_limit" in validate_quiz(make(time_limit="abc"))


def test_closing_must_be_after_opening():
    errors = validate_quiz(make(closing_time="2026-12-10T08:00"))
    assert "closing_time" in errors