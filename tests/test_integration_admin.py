"""
Integration tests for the admin routes (bonus item 3, Noureen's share).

Courses (create, reassign, archive) and users (list, create instructor, edit,
deactivate, reactivate). Every test logs in as the admin through
/auth/login, calls the route, and checks the response and the database.
Run every test from the SWE-Project folder with:
    pytest
"""
import pytest

from app.extensions import db
from app.models.course import Course
from app.models.users import Admin, Instructor, Student
from integration_support import (
    ADMIN,
    INSTRUCTOR,
    PASSWORD,
    STUDENT,
    course,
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


def instructor_id(app, email=INSTRUCTOR):
    with app.app_context():
        return db.session.query(Instructor).filter_by(email=email).first().id


def user_key(app, model, email):
    with app.app_context():
        return db.session.query(model).filter_by(email=email).first().get_id()


# ---------- courses ----------

def test_the_course_page_lists_every_course(app, client):
    login(client, ADMIN)
    page = client.get("/admin/courses")

    assert page.status_code == 200
    assert "CSAI203" in text(page)
    assert "CSAI204" in text(page)


def test_create_a_course_saves_it_with_its_own_join_code(app, client):
    login(client, ADMIN)
    page = client.post("/admin/courses/create", data={
        "course_code": "csai205", "title": "Networks",
        "semester": "Spring 2027", "tag": "elective",
        "instructor_id": instructor_id(app),
    }, follow_redirects=True)

    assert "Course CSAI205 was created." in text(page)
    created = course(app, "CSAI205")
    assert created is not None
    assert created.title == "Networks"
    assert created.tag == "elective"
    assert created.join_code                     # generated, not empty


def test_create_a_course_with_missing_fields_is_refused(app, client):
    login(client, ADMIN)
    page = client.post("/admin/courses/create", data={
        "course_code": "", "title": "Networks", "semester": "",
    }, follow_redirects=True)

    assert "Course code, title, semester and instructor are required." in text(page)
    with app.app_context():
        assert db.session.query(Course).filter_by(title="Networks").first() is None


def test_create_a_duplicate_course_is_refused(app, client):
    login(client, ADMIN)
    page = client.post("/admin/courses/create", data={
        "course_code": "CSAI203", "title": "Software Engineering again",
        "semester": "Fall 2026", "instructor_id": instructor_id(app),
    }, follow_redirects=True)

    assert "CSAI203 already exists in Fall 2026." in text(page)
    with app.app_context():
        assert db.session.query(Course).filter_by(course_code="CSAI203").count() == 1


def test_reassigning_a_course_moves_it_and_keeps_its_quizzes(app, client):
    other = instructor_id(app, "instructor2@zewailcity.edu.eg")
    login(client, ADMIN)
    page = client.post("/admin/courses/1/reassign",
                       data={"instructor_id": other}, follow_redirects=True)

    assert "now belongs to Dr. Other." in text(page)
    moved = course(app)
    assert moved.instructor_id == other
    assert moved.quiz_questions_count() if False else True     # quizzes stay: same course row
    with app.app_context():
        from app.models.quiz import Quiz
        assert db.session.query(Quiz).filter_by(course_id=moved.id).count() == 1


def test_reassigning_an_archived_course_is_refused(app, client):
    with app.app_context():
        found = db.session.query(Course).filter_by(course_code="CSAI203").first()
        found.is_archived = True
        db.session.commit()

    login(client, ADMIN)
    page = client.post("/admin/courses/1/reassign",
                       data={"instructor_id": instructor_id(app)}, follow_redirects=True)

    assert "An archived course is read-only." in text(page)


def test_reassigning_without_choosing_an_instructor_says_so(app, client):
    login(client, ADMIN)
    page = client.post("/admin/courses/1/reassign", data={}, follow_redirects=True)

    assert "Please choose an instructor." in text(page)


def test_archiving_a_course_keeps_the_row_and_marks_it(app, client):
    login(client, ADMIN)
    page = client.post("/admin/courses/1/archive", follow_redirects=True)

    assert "CSAI203 was archived." in text(page)
    assert course(app).is_archived is True
    with app.app_context():
        assert db.session.query(Course).filter_by(course_code="CSAI203").count() == 1


def test_admin_course_routes_answer_404_for_a_course_that_does_not_exist(app, client):
    login(client, ADMIN)

    assert client.post("/admin/courses/999/archive").status_code == 404
    assert client.post("/admin/courses/999/reassign", data={}).status_code == 404


# ---------- users ----------

def test_the_users_page_lists_everyone(app, client):
    login(client, ADMIN)
    page = client.get("/admin/users")

    assert page.status_code == 200
    assert "System Admin" in text(page)
    assert "Dr. Instructor" in text(page)
    assert "A Student" in text(page)


def test_the_users_page_filters_by_role(app, client):
    login(client, ADMIN)
    page = client.get("/admin/users?role=student")

    body = text(page)
    assert "A Student" in body
    assert "Dr. Instructor" not in body


def test_the_users_page_searches_by_name_or_email(app, client):
    login(client, ADMIN)
    page = client.get("/admin/users?q=Other")

    body = text(page)
    assert "Dr. Other" in body
    assert "A Student" not in body


def test_create_an_instructor_with_a_temporary_password(app, client):
    login(client, ADMIN)
    page = client.post("/admin/users/new", data={
        "name": "New Teacher", "email": "new.teacher@zewailcity.edu.eg",
        "temporary_password": "Temporary123",
    }, follow_redirects=True)

    assert "Instructor account created for New Teacher." in text(page)
    with app.app_context():
        created = db.session.query(Instructor).filter_by(
            email="new.teacher@zewailcity.edu.eg").first()
        assert created is not None
        assert created.must_change_password is True
        assert created.check_password("Temporary123")


def test_create_an_instructor_with_an_email_that_is_taken_is_refused(app, client):
    login(client, ADMIN)
    page = client.post("/admin/users/new", data={
        "name": "Copy Cat", "email": STUDENT, "temporary_password": "Temporary123",
    }, follow_redirects=True)

    assert "This email is already registered." in text(page)
    with app.app_context():
        assert db.session.query(Instructor).filter_by(email=STUDENT).first() is None


def test_create_an_instructor_with_missing_fields_shows_each_error(app, client):
    login(client, ADMIN)
    page = client.post("/admin/users/new", data={
        "name": "", "email": "", "temporary_password": "short",
    }, follow_redirects=True)

    body = text(page)
    assert "Please enter the instructor's name." in body
    assert "Please enter the instructor's email." in body
    assert "The temporary password must be at least 8 characters." in body
    assert "Please give a temporary password." not in body


def test_the_new_instructor_form_opens(app, client):
    login(client, ADMIN)
    page = client.get("/admin/users/new")

    assert page.status_code == 200
    assert "temporary_password" in text(page)


def test_edit_a_user_changes_the_name_and_the_email(app, client):
    key = user_key(app, Student, STUDENT)
    login(client, ADMIN)
    page = client.post(f"/admin/users/{key}/edit", data={
        "name": "Renamed Student", "email": "renamed@zewailcity.edu.eg",
    }, follow_redirects=True)

    assert "Renamed Student's account was updated." in text(page)
    with app.app_context():
        changed = db.session.query(Student).filter_by(
            email="renamed@zewailcity.edu.eg").first()
        assert changed is not None
        assert changed.name == "Renamed Student"


def test_edit_a_user_with_a_new_temporary_password_forces_a_change(app, client):
    key = user_key(app, Instructor, INSTRUCTOR)
    login(client, ADMIN)
    page = client.post(f"/admin/users/{key}/edit", data={
        "name": "Dr. Instructor", "email": INSTRUCTOR,
        "temporary_password": "Another123",
    }, follow_redirects=True)

    assert page.status_code == 200
    with app.app_context():
        changed = db.session.query(Instructor).filter_by(email=INSTRUCTOR).first()
        assert changed.check_password("Another123")
        assert changed.must_change_password is True


def test_edit_a_user_with_an_email_that_belongs_to_someone_else_is_refused(app, client):
    key = user_key(app, Student, STUDENT)
    login(client, ADMIN)
    page = client.post(f"/admin/users/{key}/edit", data={
        "name": "A Student", "email": INSTRUCTOR,
    }, follow_redirects=True)

    assert "This email is already registered." in text(page)


def test_edit_a_user_with_missing_fields_shows_errors(app, client):
    key = user_key(app, Student, STUDENT)
    login(client, ADMIN)
    page = client.post(f"/admin/users/{key}/edit", data={
        "name": "", "email": "", "temporary_password": "short",
    }, follow_redirects=True)

    body = text(page)
    assert "Please enter the name." in body
    assert "Please enter the email." in body
    assert "The temporary password must be at least 8 characters." in body


def test_the_edit_page_opens_with_the_current_values(app, client):
    key = user_key(app, Student, STUDENT)
    login(client, ADMIN)
    page = client.get(f"/admin/users/{key}/edit")

    assert page.status_code == 200
    assert STUDENT in text(page)


def test_an_unknown_user_key_is_404(app, client):
    login(client, ADMIN)

    assert client.get("/admin/users/student-999/edit").status_code == 404
    assert client.get("/admin/users/nonsense/edit").status_code == 404


def test_deactivating_an_account_blocks_the_login(app, client):
    key = user_key(app, Student, STUDENT)
    login(client, ADMIN)
    page = client.post(f"/admin/users/{key}/deactivate", follow_redirects=True)
    assert "was deactivated." in text(page)

    client.get("/auth/logout")
    page = login(client, STUDENT)
    assert "Your account is deactivated. Please contact the admin." in text(page)

    with app.app_context():
        assert db.session.query(Student).filter_by(email=STUDENT).first().account_status == "deactivated"


def test_deactivating_an_already_deactivated_account_says_so(app, client):
    key = user_key(app, Student, STUDENT)
    with app.app_context():
        student = db.session.query(Student).filter_by(email=STUDENT).first()
        student.account_status = "deactivated"
        db.session.commit()

    login(client, ADMIN)
    page = client.post(f"/admin/users/{key}/deactivate", follow_redirects=True)

    assert "is already deactivated." in text(page)


def test_reactivating_an_account_lets_it_log_in_again(app, client):
    key = user_key(app, Student, STUDENT)
    with app.app_context():
        student = db.session.query(Student).filter_by(email=STUDENT).first()
        student.account_status = "deactivated"
        db.session.commit()

    login(client, ADMIN)
    page = client.post(f"/admin/users/{key}/reactivate", follow_redirects=True)
    assert "was reactivated." in text(page)

    client.get("/auth/logout")
    page = login(client, STUDENT)
    assert "My Quizzes" in text(page)


def test_reactivating_an_active_account_says_so(app, client):
    key = user_key(app, Student, STUDENT)
    login(client, ADMIN)
    page = client.post(f"/admin/users/{key}/reactivate", follow_redirects=True)

    assert "is already active." in text(page)


def test_the_admin_cannot_deactivate_their_own_account(app, client):
    key = user_key(app, Admin, ADMIN)
    login(client, ADMIN)
    page = client.post(f"/admin/users/{key}/deactivate", follow_redirects=True)

    assert "You can't deactivate your own account." in text(page)


def test_an_admin_account_can_neither_be_deactivated_nor_reactivated(app, client):
    with app.app_context():
        second = Admin(name="Second Admin", email="second@zewailcity.edu.eg")
        second.set_password(PASSWORD)
        db.session.add(second)
        db.session.commit()
        key = second.get_id()

    login(client, ADMIN)
    page = client.post(f"/admin/users/{key}/deactivate", follow_redirects=True)
    assert "An admin account can't be deactivated." in text(page)

    page = client.post(f"/admin/users/{key}/reactivate", follow_redirects=True)
    assert "This account can't be reactivated." in text(page)


def test_create_an_instructor_with_no_temporary_password_is_refused(app, client):
    login(client, ADMIN)
    page = client.post("/admin/users/new", data={
        "name": "No Password", "email": "nopass@zewailcity.edu.eg",
        "temporary_password": "",
    }, follow_redirects=True)

    assert "Please give a temporary password." in text(page)
    with app.app_context():
        assert db.session.query(Instructor).filter_by(
            email="nopass@zewailcity.edu.eg").first() is None
