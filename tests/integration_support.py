"""
Shared set-up for the integration tests (bonus item 3).

These tests are end-to-end HTTP tests: they build the app with the test
configuration, log in through /auth/login with the Flask test client, call a
real route, and then check BOTH the response and the database. That is what
catches a route that answers 200 but saves the wrong row.

The seeded data is small and fixed:

    admin@zewailcity.edu.eg        admin
    instructor@zewailcity.edu.eg   instructor, owns CSAI203 (join code CSAI203A)
    instructor2@zewailcity.edu.eg  instructor, owns CSAI204 (join code CSAI204B)
    student1@zewailcity.edu.eg     student, enrolled in CSAI203
    student2@zewailcity.edu.eg     student, enrolled in nothing

The password for all five is Password123.
"""
import html
from datetime import timedelta

from app import create_app
from app.extensions import db
from app.models.attempt import utc_now
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.question import Question, QuestionOption
from app.models.quiz import Quiz, QuizQuestion
from app.models.users import Admin, Instructor, Student
from config import TestConfig

PASSWORD = "Password123"

ADMIN = "admin@zewailcity.edu.eg"
INSTRUCTOR = "instructor@zewailcity.edu.eg"
INSTRUCTOR2 = "instructor2@zewailcity.edu.eg"
STUDENT = "student1@zewailcity.edu.eg"
STUDENT2 = "student2@zewailcity.edu.eg"


def make_app():
    """A test app with the seeded accounts, two courses and one open quiz."""
    app = create_app(TestConfig)

    with app.app_context():
        admin = Admin(name="System Admin", email=ADMIN)
        admin.set_password(PASSWORD)

        instructor = Instructor(name="Dr. Instructor", email=INSTRUCTOR,
                                must_change_password=False)
        instructor.set_password(PASSWORD)

        instructor2 = Instructor(name="Dr. Other", email=INSTRUCTOR2,
                                 must_change_password=False)
        instructor2.set_password(PASSWORD)

        student = Student(university_id="202400001", name="A Student", email=STUDENT)
        student.set_password(PASSWORD)

        student2 = Student(university_id="202400002", name="B Student", email=STUDENT2)
        student2.set_password(PASSWORD)

        db.session.add_all([admin, instructor, instructor2, student, student2])
        db.session.commit()

        now = utc_now()

        course = Course(course_code="CSAI203", title="Software Engineering",
                        semester="Fall 2026", tag="core",
                        instructor_id=instructor.id, join_code="CSAI203A")
        other = Course(course_code="CSAI204", title="Databases",
                       semester="Fall 2026", instructor_id=instructor2.id,
                       join_code="CSAI204B")
        db.session.add_all([course, other])
        db.session.commit()

        db.session.add(Enrollment(student_id=student.id, course_id=course.id))
        db.session.commit()

        quiz = Quiz(course_id=course.id, title="Quiz 1", time_limit_minutes=10,
                    opening_time=now - timedelta(hours=1),
                    closing_time=now + timedelta(hours=1),
                    passing_percentage=50.0, status="published")
        db.session.add(quiz)
        db.session.commit()

        question = Question(instructor_id=instructor.id,
                            question_text="Which status code means Not Found?",
                            type="mcq", topic="HTTP", difficulty="easy", marks=1)
        question.options = [QuestionOption(option_text="200", is_correct=False),
                            QuestionOption(option_text="404", is_correct=True)]
        db.session.add(question)
        db.session.commit()

        db.session.add(QuizQuestion(quiz_id=quiz.id, question_id=question.id,
                                    position=1))
        db.session.commit()

    return app


def login(client, email, password=PASSWORD):
    """Log in through the real login page."""
    return client.post("/auth/login", data={"email": email, "password": password},
                       follow_redirects=True)


def text(response):
    """The page body as text, so a test can look for a message on it.

    html.unescape() is applied because Flask escapes apostrophes in the
    templates: the message "can't" reaches the browser as "can&#39;t".
    """
    return html.unescape(response.get_data(as_text=True))


def course(app, code="CSAI203"):
    with app.app_context():
        return db.session.query(Course).filter_by(course_code=code).first()


def enrollment_status(app, email, code="CSAI203"):
    with app.app_context():
        student = db.session.query(Student).filter_by(email=email).first()
        found = db.session.query(Course).filter_by(course_code=code).first()
        enrollment = db.session.query(Enrollment).filter_by(
            student_id=student.id, course_id=found.id).first()
        return enrollment.status if enrollment else None
