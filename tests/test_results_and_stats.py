from datetime import timedelta

import pytest

from app import create_app
from app.extensions import db
from app.models.attempt import Answer, Attempt, utc_now
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.question import Question, QuestionOption
from app.models.quiz import Quiz, QuizQuestion
from app.models.users import Instructor, Student
from app.services.grading_service import GradingService
from app.services.statistics_service import StatisticsService


def option(text, correct=False, match=None):
    return QuestionOption(option_text=text, is_correct=correct, match_text=match)


def question(instructor, text, question_type, options):
    q = Question(instructor_id=instructor.id, question_text=text, type=question_type,
                 topic="General", difficulty="easy")
    q.options = options
    return q


def option_id(q, text):
    return next(o.id for o in q.options if o.option_text == text)


def finished_attempt(student, quiz, questions, answers):
    attempt = Attempt(student=student, quiz=quiz, deadline=quiz.closing_time,
                      question_order=[q.id for q in questions],
                      status="submitted", submitted_at=utc_now())
    attempt.answers = [Answer(question_id=qid, selected_answer=selected)
                       for qid, selected in answers.items()]
    db.session.add(attempt)
    db.session.flush()
    GradingService.grade_attempt(attempt)


@pytest.fixture
def app():
    app = create_app("testing")
    with app.app_context():
        instructor = Instructor(name="Inst", email="inst@test.com", must_change_password=False)
        other = Instructor(name="Other", email="other@test.com", must_change_password=False)
        students = [Student(university_id=f"100{i}", name=name, email=f"{name.lower()}@test.com")
                    for i, name in enumerate(["Amr", "Bassel", "Carol", "Dina"], start=1)]
        for user in [instructor, other, *students]:
            user.set_password("Password123")
        db.session.add_all([instructor, other, *students])
        db.session.flush()

        mcq = question(instructor, "Capital of Egypt?", "mcq",
                       [option("Alexandria"), option("Cairo", True)])
        multi = question(instructor, "Which are prime?", "multi_select",
                         [option("2", True), option("3", True), option("4")])
        true_false = question(instructor, "Water boils at 100 C at sea level.", "true_false",
                              [option("True", True), option("False")])
        matching = question(instructor, "Match the formula to the substance.", "matching",
                            [option("H2O", match="Water"), option("NaCl", match="Salt"),
                             option("CO2", match="Carbon dioxide")])
        questions = [mcq, multi, true_false, matching]

        course = Course(course_code="CS1", title="Course", semester="Fall 2026",
                        instructor_id=instructor.id, join_code="CODE1")
        db.session.add_all([course, *questions])
        db.session.flush()
        db.session.add_all([Enrollment(student_id=s.id, course_id=course.id) for s in students])

        now = utc_now()
        quiz = Quiz(course_id=course.id, title="Quiz 1", status="published",
                    time_limit_minutes=30, passing_percentage=50,
                    opening_time=now - timedelta(hours=2),
                    closing_time=now - timedelta(minutes=1),
                    feedback_timing="immediate", feedback_mode="full")
        db.session.add(quiz)
        db.session.flush()
        db.session.add_all([QuizQuestion(quiz_id=quiz.id, question_id=q.id, position=i)
                            for i, q in enumerate(questions, start=1)])

        amr, bassel, carol, dina = students
        finished_attempt(amr, quiz, questions, {
            mcq.id: option_id(mcq, "Cairo"),
            multi.id: [option_id(multi, "2"), option_id(multi, "3")],
            true_false.id: True,
            matching.id: {str(o.id): o.id for o in matching.options},
        })
        finished_attempt(bassel, quiz, questions, {
            mcq.id: option_id(mcq, "Alexandria"),
            multi.id: [option_id(multi, "2")],
            matching.id: {str(option_id(matching, "H2O")): option_id(matching, "H2O"),
                          str(option_id(matching, "NaCl")): option_id(matching, "CO2")},
        })
        db.session.add(Attempt(student=dina, quiz=quiz, deadline=now + timedelta(minutes=10),
                               question_order=[q.id for q in questions]))
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


def login(app, email):
    client = app.test_client()
    client.post("/auth/login", data={"email": email, "password": "Password123"})
    return client


def quiz_id(app):
    with app.app_context():
        return Quiz.query.first().id


def attempt_of(app, name):
    with app.app_context():
        return Attempt.query.filter(Attempt.student.has(name=name)).first().id


def change_quiz(app, **changes):
    with app.app_context():
        quiz = Quiz.query.first()
        for field, value in changes.items():
            setattr(quiz, field, value)
        db.session.commit()


def test_student_sees_full_feedback_after_submitting(app):
    page = login(app, "amr@test.com").get(f"/results/{attempt_of(app, 'Amr')}").get_data(as_text=True)
    assert "6 / 6" in page
    assert "Passed" in page
    assert "Cairo" in page
    assert "H2O → Water" in page


def test_feedback_shows_unanswered_and_partly_correct_questions(app):
    page = login(app, "bassel@test.com").get(f"/results/{attempt_of(app, 'Bassel')}").get_data(as_text=True)
    assert "Failed" in page
    assert "Not answered" in page
    assert "Partly correct" in page
    assert "CO2 → not matched" in page


def test_feedback_is_hidden_until_the_quiz_closes(app):
    change_quiz(app, feedback_timing="after_close", closing_time=utc_now() + timedelta(hours=1))
    page = login(app, "amr@test.com").get(f"/results/{attempt_of(app, 'Amr')}").get_data(as_text=True)
    assert "Results available after" in page
    assert "Cairo" not in page


def test_score_only_mode_hides_the_answers(app):
    change_quiz(app, feedback_mode="score_only")
    page = login(app, "amr@test.com").get(f"/results/{attempt_of(app, 'Amr')}").get_data(as_text=True)
    assert "6 / 6" in page
    assert "Your answers" not in page


def test_student_cannot_open_another_students_results(app):
    response = login(app, "bassel@test.com").get(f"/results/{attempt_of(app, 'Amr')}")
    assert response.status_code == 403


def test_results_of_an_attempt_in_progress_go_back_to_the_quiz(app):
    attempt_id = attempt_of(app, "Dina")
    response = login(app, "dina@test.com").get(f"/results/{attempt_id}")
    assert response.status_code == 302
    assert f"/attempts/{attempt_id}" in response.headers["Location"]


def test_summary_counts_the_missed_student_as_failed(app):
    with app.app_context():
        summary = StatisticsService.summary(Quiz.query.first())
    assert summary["submissions"] == 2
    assert summary["enrolled"] == 4
    assert summary["missed"] == 1
    assert summary["pass_rate"] == 33.33
    assert summary["stats"]["max"] == 100
    assert summary["stats"]["min"] == 16.67
    assert summary["histogram"][9] == 1
    assert summary["histogram"][1] == 1


def test_per_question_statistics(app):
    with app.app_context():
        rows = {r["question"].type: r for r in StatisticsService.per_question(Quiz.query.first())}
        assert rows["mcq"]["correct_pct"] == 50
        assert {o["text"]: o["count"] for o in rows["mcq"]["options"]} == {"Alexandria": 1, "Cairo": 1}
        assert {o["text"]: o["count"] for o in rows["multi_select"]["options"]} == {"2": 2, "3": 1, "4": 0}
        assert rows["true_false"]["unanswered_pct"] == 50
        assert {p["left"]: p["pct"] for p in rows["matching"]["pairs"]} == {"H2O": 100, "NaCl": 50, "CO2": 50}
        assert not any(r["flagged"] for r in rows.values())


def test_statistics_page_lists_every_student(app):
    page = login(app, "inst@test.com").get(f"/stats/quiz/{quiz_id(app)}").get_data(as_text=True)
    for name in ["Amr", "Bassel", "Carol"]:
        assert name in page
    assert "1 enrolled student(s) missed the quiz" in page


@pytest.mark.parametrize("sort", ["score", "name"])
def test_statistics_page_sorts_the_table(app, sort):
    page = login(app, "inst@test.com").get(f"/stats/quiz/{quiz_id(app)}?sort={sort}").get_data(as_text=True)
    assert page.index("Amr") < page.index("Bassel") < page.index("Carol")


def test_instructor_opens_one_students_attempt(app):
    page = login(app, "inst@test.com").get(f"/stats/attempt/{attempt_of(app, 'Bassel')}").get_data(as_text=True)
    assert "Alexandria" in page
    assert "Cairo" in page


def test_attempt_in_progress_has_no_detail_page(app):
    response = login(app, "inst@test.com").get(f"/stats/attempt/{attempt_of(app, 'Dina')}")
    assert response.status_code == 404


def test_export_csv_downloads_every_student_by_name(app):
    response = login(app, "inst@test.com").get(f"/stats/quiz/{quiz_id(app)}/export")
    assert response.mimetype == "text/csv"
    assert 'filename="CS1_Quiz_1_grades.csv"' in response.headers["Content-Disposition"]
    lines = response.data.decode("utf-8-sig").splitlines()
    assert lines[0].startswith("Name,University ID")
    assert [line.split(",")[0] for line in lines[1:]] == ["Amr", "Bassel", "Carol"]
    assert lines[1].split(",")[6] == "Pass"
    assert lines[3].endswith("missed")


@pytest.mark.parametrize("path", ["/stats/quiz/{quiz}", "/stats/quiz/{quiz}/export",
                                  "/stats/attempt/{attempt}"])
def test_another_instructor_gets_404(app, path):
    url = path.format(quiz=quiz_id(app), attempt=attempt_of(app, "Amr"))
    assert login(app, "other@test.com").get(url).status_code == 404


def test_students_cannot_open_statistics(app):
    assert login(app, "amr@test.com").get(f"/stats/quiz/{quiz_id(app)}").status_code == 403