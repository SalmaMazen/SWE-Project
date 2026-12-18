"""
FR-03: the profile page.

A logged-in user can see their details, change their name and email, and
change their password by giving the current one.
Run every test from the SWE-Project folder with:
    pytest
"""
import pytest

from app import create_app
from app.extensions import db
from app.models.users import Student
from config import TestConfig

PASSWORD = "Password123"


@pytest.fixture
def app():
    app = create_app(TestConfig)

    with app.app_context():
        student = Student(university_id="202401291", name="Noureen Nabil",
                          email="noureen@zewailcity.edu.eg")
        student.set_password(PASSWORD)

        other = Student(university_id="202400001", name="Other Student",
                        email="other@zewailcity.edu.eg")
        other.set_password(PASSWORD)

        db.session.add_all([student, other])
        db.session.commit()

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


def login(client, email="noureen@zewailcity.edu.eg", password=PASSWORD):
    return client.post("/auth/login", data={"email": email, "password": password},
                       follow_redirects=True)


def test_profile_page_shows_the_users_details(app):
    client = app.test_client()
    login(client)

    response = client.get("/auth/profile")

    assert response.status_code == 200
    assert b"Noureen Nabil" in response.data
    assert b"noureen@zewailcity.edu.eg" in response.data
    assert b"202401291" in response.data


def test_edit_profile_changes_the_name_and_email(app):
    client = app.test_client()
    login(client)

    response = client.post(
        "/auth/profile/edit",
        data={"name": "Noureen Nabil Ibrahim", "email": "n.nabil@zewailcity.edu.eg"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Your profile was updated." in response.data
    assert b"n.nabil@zewailcity.edu.eg" in response.data

    with app.app_context():
        student = Student.query.filter_by(university_id="202401291").first()
        assert student.name == "Noureen Nabil Ibrahim"
        assert student.email == "n.nabil@zewailcity.edu.eg"


def test_edit_profile_rejects_an_email_that_belongs_to_someone_else(app):
    client = app.test_client()
    login(client)

    response = client.post(
        "/auth/profile/edit",
        data={"name": "Noureen Nabil", "email": "other@zewailcity.edu.eg"},
    )

    assert response.status_code == 200
    assert b"This email is already registered." in response.data

    # The old email is still there, nothing was saved
    with app.app_context():
        student = Student.query.filter_by(university_id="202401291").first()
        assert student.email == "noureen@zewailcity.edu.eg"


def test_change_password_needs_the_correct_current_password(app):
    client = app.test_client()
    login(client)

    response = client.post(
        "/auth/change-password",
        data={"current_password": "WrongPassword1",
              "new_password": "NewPassword123",
              "confirm_password": "NewPassword123"},
    )

    assert response.status_code == 200
    assert b"Your current password is incorrect." in response.data

    with app.app_context():
        student = Student.query.filter_by(university_id="202401291").first()
        assert student.check_password(PASSWORD)
        assert not student.check_password("NewPassword123")


def test_change_password_saves_the_new_password(app):
    client = app.test_client()
    login(client)

    response = client.post(
        "/auth/change-password",
        data={"current_password": PASSWORD,
              "new_password": "NewPassword123",
              "confirm_password": "NewPassword123"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Your password was changed successfully." in response.data

    with app.app_context():
        student = Student.query.filter_by(university_id="202401291").first()
        assert student.check_password("NewPassword123")
        assert not student.check_password(PASSWORD)

    # And the new password is the one that works at login now
    client.get("/auth/logout")
    response = login(client, password="NewPassword123")
    assert b"Invalid email or password." not in response.data
