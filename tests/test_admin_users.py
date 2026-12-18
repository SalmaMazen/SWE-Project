"""
FR-04: the admin users page.

The admin creates instructor accounts with a temporary password, filters and
searches the users, edits them, and deactivates or reactivates them. A new
instructor has to change the temporary password the first time they log in.
Run every test from the SWE-Project folder with:
    pytest
"""
import pytest

from app import create_app
from app.extensions import db
from app.models.users import Admin, Instructor, Student
from config import TestConfig

PASSWORD = "Password123"


@pytest.fixture
def app():
    app = create_app(TestConfig)

    with app.app_context():
        admin = Admin(name="System Admin", email="admin@zewailcity.edu.eg")
        admin.set_password(PASSWORD)

        instructor = Instructor(name="Dr. Instructor",
                                email="instructor@zewailcity.edu.eg",
                                must_change_password=False)
        instructor.set_password(PASSWORD)

        student = Student(university_id="202400001", name="Other Student",
                          email="student1@zewailcity.edu.eg")
        student.set_password(PASSWORD)

        db.session.add_all([admin, instructor, student])
        db.session.commit()

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


def login(client, email="admin@zewailcity.edu.eg", password=PASSWORD):
    return client.post("/auth/login", data={"email": email, "password": password},
                       follow_redirects=True)


def test_admin_creates_an_instructor_with_a_temporary_password(app):
    client = app.test_client()
    login(client)

    response = client.post(
        "/admin/users/new",
        data={"name": "Dr. New Instructor",
              "email": "new.instructor@zewailcity.edu.eg",
              "temporary_password": "Temp12345"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"new.instructor@zewailcity.edu.eg" in response.data

    with app.app_context():
        created = Instructor.query.filter_by(
            email="new.instructor@zewailcity.edu.eg").first()
        assert created is not None
        assert created.name == "Dr. New Instructor"
        assert created.must_change_password is True
        assert created.check_password("Temp12345")


def test_a_new_instructor_must_change_the_password_at_first_login(app):
    client = app.test_client()
    login(client)
    client.post("/admin/users/new",
                data={"name": "Dr. New Instructor",
                      "email": "new.instructor@zewailcity.edu.eg",
                      "temporary_password": "Temp12345"})
    client.get("/auth/logout")

    # First login: the temporary password is accepted but every other page
    # sends the instructor to the change-password page
    response = login(client, email="new.instructor@zewailcity.edu.eg",
                     password="Temp12345")
    assert b"temporary password" in response.data

    response = client.get("/courses/", follow_redirects=True)
    assert b"Please change your temporary password before continuing." in response.data

    # After the change the rest of the site opens normally
    response = client.post(
        "/auth/change-password",
        data={"current_password": "Temp12345",
              "new_password": "OwnPassword123",
              "confirm_password": "OwnPassword123"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Your password was changed successfully." in response.data

    with app.app_context():
        created = Instructor.query.filter_by(
            email="new.instructor@zewailcity.edu.eg").first()
        assert created.must_change_password is False
        assert created.check_password("OwnPassword123")

    assert client.get("/courses/").status_code == 200


def test_user_list_filters_by_role_and_searches_by_name(app):
    client = app.test_client()
    login(client)

    response = client.get("/admin/users?role=instructor")
    assert response.status_code == 200
    assert b"instructor@zewailcity.edu.eg" in response.data
    assert b"student1@zewailcity.edu.eg" not in response.data

    response = client.get("/admin/users?q=Other")
    assert response.status_code == 200
    assert b"student1@zewailcity.edu.eg" in response.data
    assert b"instructor@zewailcity.edu.eg" not in response.data


def test_admin_deactivates_and_reactivates_a_user(app):
    client = app.test_client()
    login(client)

    response = client.post("/admin/users/student-1/deactivate", follow_redirects=True)
    assert response.status_code == 200
    assert b"was deactivated" in response.data

    with app.app_context():
        student = Student.query.filter_by(university_id="202400001").first()
        assert student.account_status == "deactivated"

    # A deactivated account can't log in, and the data is still there
    client.get("/auth/logout")
    response = login(client, email="student1@zewailcity.edu.eg")
    assert b"Your account is deactivated." in response.data

    login(client)
    response = client.post("/admin/users/student-1/reactivate", follow_redirects=True)
    assert b"was reactivated" in response.data

    client.get("/auth/logout")
    response = login(client, email="student1@zewailcity.edu.eg")
    assert b"Your account is deactivated." not in response.data


def test_admin_cannot_deactivate_their_own_account(app):
    client = app.test_client()
    login(client)

    response = client.post("/admin/users/admin-1/deactivate", follow_redirects=True)

    assert response.status_code == 200
    assert b"You can&#39;t deactivate your own account." in response.data

    with app.app_context():
        admin = Admin.query.first()
        assert admin is not None
