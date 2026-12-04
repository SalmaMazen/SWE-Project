from types import SimpleNamespace as Fake
from app.services.grading_service import GradingService


def option(id, correct=False, text="", match=""):
    return Fake(id=id, is_correct=correct, option_text=text, match_text=match)


def answer(selected):
    return Fake(selected_answer=selected)


MCQ = Fake(type="mcq", options=[option(1), option(2, True), option(3), option(4)])


def test_mcq_correct_gets_1_and_wrong_gets_0():
    assert GradingService.grade_answer(answer(2), MCQ) == 1
    assert GradingService.grade_answer(answer(3), MCQ) == 0


def test_unanswered_gets_0():
    assert GradingService.grade_answer(answer(None), MCQ) == 0
    assert GradingService.grade_answer(answer([]), MCQ) == 0


def test_multi_select_needs_exact_match():
    question = Fake(type="multi_select",
                    options=[option(1, True), option(2, True), option(3), option(4)])
    assert GradingService.grade_answer(answer([2, 1]), question) == 1     # exact, any order
    assert GradingService.grade_answer(answer([1]), question) == 0        # partly correct
    assert GradingService.grade_answer(answer([1, 2, 3]), question) == 0  # one extra wrong


def test_true_false_as_option_id_or_bool():
    question = Fake(type="true_false",
                    options=[option(1, True, text="True"), option(2, text="False")])
    assert GradingService.grade_answer(answer(1), question) == 1
    assert GradingService.grade_answer(answer(True), question) == 1
    assert GradingService.grade_answer(answer(False), question) == 0


def test_matching_gives_1_mark_per_correct_pair():
    question = Fake(type="matching", options=[
        option(1, text="INNER JOIN", match="only matching rows"),
        option(2, text="LEFT JOIN", match="all rows from the left table"),
        option(3, text="FULL JOIN", match="all rows from both tables"),
        option(4, match="extra wrong answer"),   # right side only, not a pair
    ])
    assert GradingService.max_marks(question) == 3
    assert GradingService.grade_answer(answer({"1": 1, "2": 2, "3": 4}), question) == 2


def test_calculate_result_percentage_and_pass():
    attempt = Fake()
    GradingService.calculate_result(attempt, score=3, total=4, passing_percentage=50)
    assert attempt.percentage == 75.0
    assert attempt.passed is True

    GradingService.calculate_result(attempt, score=1, total=4, passing_percentage=50)
    assert attempt.passed is False