from datetime import timedelta

import pytest

from app import create_app
from app.extensions import db
from app.models.attempt import Attempt, utc_now
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.question import Question, QuestionOption
from app.models.quiz import Quiz, QuizQuestion
from app.models.users import Instructor, Student
from config import TestConfig


def mcq(instructor_id, text, wrong, right):
    question = Question(instructor_id=instructor_id, question_text=text,
                        type="mcq", topic="Math", difficulty="easy")
    question.options = [QuestionOption(option_text=wrong),
                        QuestionOption(option_text=right, is_correct=True)]
    return question


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        instructor = Instructor(name="Inst", email="inst@test.com")
        instructor.set_password("Password123")
        student = Student(university_id="1", name="Stu", email="stu@test.com")
        student.set_password("Password123")
        db.session.add_all([instructor, student])
        db.session.flush()

        course = Course(course_code="CS1", title="Course", semester="Fall 2026",
                        instructor_id=instructor.id, join_code="CODE1")
        q1 = mcq(instructor.id, "2 + 2 = ?", "3", "4")
        q2 = mcq(instructor.id, "3 + 3 = ?", "5", "6")
        db.session.add_all([course, q1, q2])
        db.session.flush()
        db.session.add(Enrollment(student_id=student.id, course_id=course.id))

        now = utc_now()
        quiz = Quiz(course_id=course.id, title="Quiz", status="published",
                    time_limit_minutes=10,
                    opening_time=now - timedelta(hours=1),
                    closing_time=now + timedelta(hours=1))
        db.session.add(quiz)
        db.session.flush()
        db.session.add_all([QuizQuestion(quiz_id=quiz.id, question_id=q1.id, position=1),
                            QuizQuestion(quiz_id=quiz.id, question_id=q2.id, position=2)])
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


def correct_option(text):
    question = Question.query.filter_by(question_text=text).first()
    return question.id, next(o.id for o in question.options if o.is_correct)


def start_quiz_as_student(app):
    client = app.test_client()                    
    client.post("/auth/login", data={"email": "stu@test.com", "password": "Password123"})
    with app.app_context():
        quiz_id = Quiz.query.first().id
        q1 = correct_option("2 + 2 = ?")
        q2 = correct_option("3 + 3 = ?")
    client.post(f"/attempts/start/{quiz_id}")
    with app.app_context():
        attempt_id = Attempt.query.first().id
    return client, attempt_id, q1, q2


def expire(app, attempt_id):
    with app.app_context():
        attempt = db.session.get(Attempt, attempt_id)
        attempt.deadline = utc_now() - timedelta(minutes=1)
        db.session.commit()


def test_answer_sent_after_deadline_is_rejected(app):
    client, attempt_id, (qid, right), _ = start_quiz_as_student(app)
    url = f"/attempts/{attempt_id}/autosave"

    in_time = client.post(url, json={"question_id": qid, "selected": right})
    assert in_time.status_code == 200

    expire(app, attempt_id)
    late = client.post(url, json={"question_id": qid, "selected": right + 999})
    assert late.status_code == 403              

    with app.app_context():
        answer = db.session.get(Attempt, attempt_id).answers[0]
        assert answer.selected_answer == right     


def test_late_submit_counts_only_answers_saved_in_time(app):
    client, attempt_id, (q1, right1), (q2, right2) = start_quiz_as_student(app)

    client.post(f"/attempts/{attempt_id}/autosave", json={"question_id": q1, "selected": right1})
    expire(app, attempt_id)
    client.post(f"/attempts/{attempt_id}/autosave", json={"question_id": q2, "selected": right2})  
    client.post(f"/attempts/{attempt_id}/submit")

    with app.app_context():
        attempt = db.session.get(Attempt, attempt_id)
        assert attempt.status == "auto_submitted"  
        assert attempt.score == 1                  
        assert attempt.percentage == 50


def test_expired_attempt_is_finished_when_dashboard_opens(app):
    client, attempt_id, _, _ = start_quiz_as_student(app)
    expire(app, attempt_id)                       
    
    assert client.get("/dashboard/").status_code == 200

    with app.app_context():
        assert db.session.get(Attempt, attempt_id).status == "auto_submitted"