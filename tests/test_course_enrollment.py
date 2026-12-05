
import pytest
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models.users import Instructor, Student
from app.models.course import Course
from app.models.enrollment import Enrollment
from config import TestConfig


@pytest.fixture
def app():
    app = create_app(TestConfig)

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def sample_data(app):
    with app.app_context():
        instructor = Instructor(
            name="Test Instructor",
            email="instructor@test.com",
            password_hash="test_hash"
        )

        student = Student(
            university_id="20240001",
            name="Test Student",
            email="student@test.com",
            password_hash="test_hash"
        )

        db.session.add_all([instructor, student])
        db.session.commit()

        course = Course(
            course_code="CS101",
            title="Introduction to Computer Science",
            semester="Fall 2026",
            tag="Computer Science",
            instructor_id=instructor.id,
            join_code="CS101TEST"
        )

        db.session.add(course)
        db.session.commit()

        return {
            "instructor_id": instructor.id,
            "student_id": student.id,
            "course_id": course.id
        }


def test_course_creation(app, sample_data):
    with app.app_context():
        course = db.session.get(Course, sample_data["course_id"])

        assert course is not None
        assert course.course_code == "CS101"
        assert course.title == "Introduction to Computer Science"
        assert course.is_archived is False
        assert course.instructor_id == sample_data["instructor_id"]
        assert course.created_at is not None


def test_course_instructor_relationship(app, sample_data):
    with app.app_context():
        course = db.session.get(Course, sample_data["course_id"])

        assert course.instructor is not None
        assert course.instructor.name == "Test Instructor"


def test_student_enrollment(app, sample_data):
    with app.app_context():
        enrollment = Enrollment(
            student_id=sample_data["student_id"],
            course_id=sample_data["course_id"]
        )

        db.session.add(enrollment)
        db.session.commit()

        assert enrollment.id is not None
        assert enrollment.enrolled_at is not None

        student = db.session.get(Student, sample_data["student_id"])
        course = db.session.get(Course, sample_data["course_id"])

        assert len(student.enrollments) == 1
        assert len(course.enrollments) == 1


def test_duplicate_enrollment_is_rejected(app, sample_data):
    with app.app_context():
        first = Enrollment(
            student_id=sample_data["student_id"],
            course_id=sample_data["course_id"]
        )

        second = Enrollment(
            student_id=sample_data["student_id"],
            course_id=sample_data["course_id"]
        )

        db.session.add(first)
        db.session.commit()

        db.session.add(second)

        with pytest.raises(IntegrityError):
            db.session.commit()

        db.session.rollback()