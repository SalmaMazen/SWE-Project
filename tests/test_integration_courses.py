"""
Integration tests for the courses routes (bonus item 3, Noureen's share).

Each test logs in through /auth/login, calls a real route with the test
client, and checks the answer AND the database, so a page that looks right but
saves the wrong row still fails.
Run every test from the SWE-Project folder with:
    pytest
"""
import pytest

from app.extensions import db
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.users import Student
from integration_support import (
    INSTRUCTOR,
    INSTRUCTOR2,
    STUDENT,
    STUDENT2,
    course,
    enrollment_status,
    login,
    make_app,
    text,
)


@pytest.fixture
def app():
    app = make_app()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


# ---------- My Courses ----------

def test_my_courses_lists_the_courses_a_student_is_enrolled_in(app, client):
    login(client, STUDENT)
    page = client.get("/courses/")

    assert page.status_code == 200
    assert "CSAI203" in text(page)
    assert "CSAI204" not in text(page)          # not enrolled in the other course


def test_my_courses_for_an_instructor_lists_only_their_own_courses(app, client):
    login(client, INSTRUCTOR)
    page = client.get("/courses/")

    assert page.status_code == 200
    assert "CSAI203" in text(page)
    assert "CSAI204" not in text(page)


# ---------- joining ----------

def test_join_with_an_invalid_code_shows_an_error_and_enrols_nobody(app, client):
    login(client, STUDENT2)
    page = client.post("/courses/join", data={"join_code": "WRONG123"},
                       follow_redirects=True)

    assert "Invalid join code." in text(page)
    assert enrollment_status(app, STUDENT2) is None


def test_join_with_a_valid_code_creates_an_active_enrollment(app, client):
    login(client, STUDENT2)
    page = client.post("/courses/join", data={"join_code": "csai203a"},
                       follow_redirects=True)      # lower case on purpose

    assert "You joined Software Engineering." in text(page)
    assert enrollment_status(app, STUDENT2) == "active"


def test_joining_a_course_twice_says_you_are_already_enrolled(app, client):
    login(client, STUDENT)
    page = client.post("/courses/join", data={"join_code": "CSAI203A"},
                       follow_redirects=True)

    assert "You are already enrolled in Software Engineering." in text(page)
    assert enrollment_status(app, STUDENT) == "active"


def test_a_student_who_dropped_can_join_again_and_becomes_active(app, client):
    login(client, STUDENT)
    client.post("/courses/1/drop", follow_redirects=True)
    assert enrollment_status(app, STUDENT) == "dropped"

    page = client.post("/courses/join", data={"join_code": "CSAI203A"},
                       follow_redirects=True)

    assert "You joined Software Engineering." in text(page)
    assert enrollment_status(app, STUDENT) == "active"


# ---------- dropping ----------

def test_drop_sets_the_enrollment_to_dropped_and_keeps_the_row(app, client):
    login(client, STUDENT)
    page = client.post("/courses/1/drop", follow_redirects=True)

    assert "You dropped the course. Your past results are kept." in text(page)
    assert enrollment_status(app, STUDENT) == "dropped"

    with app.app_context():
        student = db.session.query(Student).filter_by(email=STUDENT).first()
        # the row is still there, so the results that point at it still work
        assert db.session.query(Enrollment).filter_by(student_id=student.id).count() == 1


def test_dropping_while_a_quiz_attempt_is_in_progress_is_refused(app, client):
    login(client, STUDENT)
    client.post("/attempts/start/1")            # a quiz attempt is now open
    page = client.post("/courses/1/drop", follow_redirects=True)

    assert "cannot drop this course while a quiz attempt is in progress" in text(page)
    assert enrollment_status(app, STUDENT) == "active"


def test_dropping_a_course_you_are_not_in_says_so(app, client):
    login(client, STUDENT2)
    page = client.post("/courses/1/drop", follow_redirects=True)

    assert "You are not enrolled in this course." in text(page)


# ---------- the instructor side ----------

def test_regenerating_the_join_code_makes_the_old_code_stop_working(app, client):
    old_code = course(app).join_code
    login(client, INSTRUCTOR)
    page = client.post("/courses/1/regenerate-code", follow_redirects=True)

    new_code = course(app).join_code
    assert new_code != old_code
    assert new_code in text(page)

    client.get("/auth/logout")
    login(client, STUDENT2)
    page = client.post("/courses/join", data={"join_code": old_code},
                       follow_redirects=True)
    assert "Invalid join code." in text(page)

    client.post("/courses/join", data={"join_code": new_code},
                follow_redirects=True)
    assert enrollment_status(app, STUDENT2) == "active"


def test_the_student_list_shows_who_is_enrolled(app, client):
    login(client, INSTRUCTOR)
    page = client.get("/courses/1/students")

    assert page.status_code == 200
    assert "A Student" in text(page)
    assert "202400001" in text(page)


def test_the_instructor_can_remove_a_student(app, client):
    with app.app_context():
        student = db.session.query(Student).filter_by(email=STUDENT).first()
        student_id = student.id

    login(client, INSTRUCTOR)
    page = client.post(f"/courses/1/students/{student_id}/remove",
                       follow_redirects=True)

    assert "The student was removed from the course." in text(page)
    assert enrollment_status(app, STUDENT) == "dropped"


def test_removing_a_student_who_is_not_enrolled_says_so(app, client):
    with app.app_context():
        student2 = db.session.query(Student).filter_by(email=STUDENT2).first()
        student2_id = student2.id

    login(client, INSTRUCTOR)
    page = client.post(f"/courses/1/students/{student2_id}/remove",
                       follow_redirects=True)

    assert "This student is not enrolled in the course." in text(page)


def test_another_instructors_course_is_forbidden(app, client):
    login(client, INSTRUCTOR2)

    assert client.get("/courses/1/students").status_code == 403
    assert client.post("/courses/1/regenerate-code").status_code == 403


def test_a_course_that_does_not_exist_is_404(app, client):
    login(client, INSTRUCTOR)

    assert client.get("/courses/999/students").status_code == 404


def test_an_archived_course_is_404_for_its_instructor(app, client):
    with app.app_context():
        found = db.session.query(Course).filter_by(course_code="CSAI203").first()
        found.is_archived = True
        db.session.commit()

    login(client, INSTRUCTOR)

    assert client.get("/courses/1/students").status_code == 404
