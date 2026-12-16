from datetime import timedelta
import pytest
from app import create_app
from app.extensions import db
from app.models.attempt import Attempt, utc_now
from app.models.course import Course
from app.models.question import Question, QuestionOption
from app.models.quiz import Quiz, QuizQuestion
from app.models.users import Instructor, Student
from app.services.grading_service import GradingService
from config import TestConfig


@pytest.fixture
def app():
    app = create_app(TestConfig)
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


def make_quiz_with_one_mcq():
    instructor = Instructor(name="Inst", email="i@test.com", password_hash="x")
    student = Student(university_id="1", name="Stu", email="s@test.com", password_hash="x")
    db.session.add_all([instructor, student])
    db.session.flush()   

    course = Course(course_code="CS1", title="Course", semester="Fall 2026",
                    instructor_id=instructor.id, join_code="CODE1")
    question = Question(instructor_id=instructor.id, question_text="2 + 2 = ?",
                        type="mcq", topic="Math", difficulty="easy")
    wrong_key = QuestionOption(option_text="3", is_correct=True)   
    right = QuestionOption(option_text="4", is_correct=False)
    question.options = [wrong_key, right]
    db.session.add_all([course, question])
    db.session.flush()

    now = utc_now()
    quiz = Quiz(course_id=course.id, title="Quiz", status="published",
                opening_time=now - timedelta(hours=1), closing_time=now + timedelta(hours=1))
    db.session.add(quiz)
    db.session.flush()
    db.session.add(QuizQuestion(quiz_id=quiz.id, question_id=question.id, position=1))
    db.session.commit()
    return student, quiz, question, wrong_key, right


def start_attempt(student, quiz, question):
    now = utc_now()
    attempt = Attempt(student_id=student.id, quiz_id=quiz.id, started_at=now,
                      deadline=now + timedelta(minutes=10), question_order=[question.id])
    db.session.add(attempt)
    db.session.flush()
    return attempt


def test_regrade_after_answer_key_is_corrected(app):
    with app.app_context():
        student, quiz, question, wrong_key, right = make_quiz_with_one_mcq()
        attempt = start_attempt(student, quiz, question)
        attempt.save_answer(question.id, right.id)  
        attempt.submit()
        GradingService.grade_attempt(attempt)
        assert attempt.score == 0                     

        wrong_key.is_correct = False
        right.is_correct = True

        assert GradingService.regrade_question(question) == 1
        assert attempt.answers[0].marks_earned == 1
        assert attempt.answers[0].regraded is True
        assert attempt.score == 1
        assert attempt.percentage == 100
        assert attempt.passed is True


def test_attempts_in_progress_are_not_regraded(app):
    with app.app_context():
        student, quiz, question, wrong_key, right = make_quiz_with_one_mcq()
        start_attempt(student, quiz, question)      
        db.session.commit()
        assert GradingService.affected_attempts(question) == []