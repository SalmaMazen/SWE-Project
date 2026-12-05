
from datetime import datetime

from config import TestConfig
from app import create_app
from app.extensions import db
from app.models.question import Question
from app.models.quiz import Quiz, QuizQuestion
from app.models.users import Instructor
from app.models.course import Course


def build():
    app = create_app(TestConfig)
    ctx = app.app_context()
    ctx.push()
    ins = Instructor(name="I", email="i@t.com", must_change_password=False)
    ins.set_password("x12345678")
    db.session.add(ins)
    db.session.commit()
    return ctx, ins


def test_total_marks_sums_question_marks():
    ctx, ins = build()
    try:
        q1 = Question(instructor_id=ins.id, question_text="a", type="mcq",
                      topic="t", difficulty="easy", marks=1)
        q2 = Question(instructor_id=ins.id, question_text="b", type="matching",
                      topic="t", difficulty="easy", marks=3)
        db.session.add_all([q1, q2])
        db.session.commit()
        quiz = Quiz(course_id=1, title="Q", opening_time=datetime(2026, 12, 1),
                    closing_time=datetime(2026, 12, 2))
        quiz.quiz_questions.append(QuizQuestion(question_id=q1.id, position=1))
        quiz.quiz_questions.append(QuizQuestion(question_id=q2.id, position=2))
        assert quiz.total_marks() == 4
    finally:
        ctx.pop()