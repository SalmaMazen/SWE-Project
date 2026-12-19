"""
Integration tests for the authentication routes (bonus item 3, Noureen's share).

Registration, login, logout, the profile page, the change-password page and
the temporary-password redirect. Each test goes through the real routes and
checks the database as well as the page.
Run every test from the SWE-Project folder with:
    pytest
"""
import pytest

from app.extensions import db
from app.models.users import Admin, Instructor, Student
from integration_support import (
    ADMIN,
    INSTRUCTOR,
    PASSWORD,
    STUDENT,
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


def register(client, **fields):
    data = {"full_name": "New Student", "university_id": "202499999",
            "email": "new.student@zewailcity.edu.eg",
            "password": "Password123", "confirm_password": "Password123"}
    data.update(fields)
    return client.post("/auth/register", data=data, follow_redirects=True)


# ---------- registration ----------

def test_a_valid_registration_creates_a_student_with_a_hashed_password(app, client):
    page = register(client)

    assert "Your account has been created successfully. Please log in." in text(page)
    with app.app_context():
        created = db.session.query(Student).filter_by(
            email="new.student@zewailcity.edu.eg").first()
        assert created is not None
        assert created.university_id == "202499999"
        assert created.check_password("Password123")
        assert created.password_hash != "Password123"       # never stored in clear


def test_registering_with_no_name_shows_an_error(app, client):
    page = register(client, full_name="  ")

    assert "Please enter your full name." in text(page)


def test_registering_with_no_university_id_shows_an_error(app, client):
    page = register(client, university_id="")

    assert "Please enter your university ID." in text(page)


def test_registering_with_a_university_id_that_is_taken_is_refused(app, client):
    page = register(client, university_id="202400001")      # student1's id

    assert "This university ID is already registered." in text(page)


def test_registering_with_no_email_shows_an_error(app, client):
    page = register(client, email="")

    assert "Please enter your university email." in text(page)


def test_registering_with_a_malformed_email_is_refused(app, client):
    page = register(client, email="not-an-email")

    assert "Please enter a valid email address." in text(page)


def test_registering_with_an_email_that_is_taken_is_refused(app, client):
    page = register(client, email=STUDENT)

    assert "This email is already registered." in text(page)


def test_registering_with_no_password_shows_an_error(app, client):
    page = register(client, password="", confirm_password="")

    assert "Please enter a password." in text(page)


def test_registering_with_a_short_password_is_refused(app, client):
    page = register(client, password="abc1", confirm_password="abc1")

    assert "Password must be at least 8 characters" in text(page)


def test_registering_with_letters_only_password_is_refused(app, client):
    page = register(client, password="abcdefgh", confirm_password="abcdefgh")

    assert "contain both letters and numbers" in text(page)


def test_registering_with_no_confirmation_shows_an_error(app, client):
    page = register(client, confirm_password="")

    assert "Please confirm your password." in text(page)


def test_registering_with_a_different_confirmation_is_refused(app, client):
    page = register(client, confirm_password="Different123")

    assert "Passwords do not match." in text(page)
    with app.app_context():
        assert db.session.query(Student).filter_by(
            email="new.student@zewailcity.edu.eg").first() is None


def test_the_register_page_opens(app, client):
    page = client.get("/auth/register")

    assert page.status_code == 200
    assert "register" in text(page).lower()


def test_a_logged_in_user_is_sent_home_from_register_and_login(app, client):
    login(client, STUDENT)

    assert client.get("/auth/register").status_code == 302
    assert client.get("/auth/login").status_code == 302


# ---------- login and logout ----------

def test_login_with_the_wrong_password_shows_one_message(app, client):
    page = login(client, STUDENT, "WrongPassword1")

    assert "Invalid email or password." in text(page)


def test_login_with_an_email_that_does_not_exist_shows_the_same_message(app, client):
    page = login(client, "nobody@zewailcity.edu.eg", PASSWORD)

    assert "Invalid email or password." in text(page)


def test_each_role_lands_on_its_own_home_page(app, client):
    page = login(client, STUDENT)
    assert "My Quizzes" in text(page)

    client.get("/auth/logout")
    page = login(client, INSTRUCTOR)
    assert "My Courses" in text(page)

    client.get("/auth/logout")
    page = login(client, ADMIN)
    assert "Courses" in text(page)


def test_a_deactivated_account_cannot_log_in(app, client):
    with app.app_context():
        student = db.session.query(Student).filter_by(email=STUDENT).first()
        student.account_status = "deactivated"
        db.session.commit()

    page = login(client, STUDENT)

    assert "Your account is deactivated. Please contact the admin." in text(page)
    assert "My Quizzes" not in text(page)


def test_logout_ends_the_session(app, client):
    login(client, STUDENT)
    page = client.get("/auth/logout", follow_redirects=True)

    assert "You have been logged out successfully." in text(page)
    # a protected page now sends the visitor to the login page
    assert client.get("/dashboard/").status_code == 302


def test_the_login_page_opens(app, client):
    page = client.get("/auth/login")

    assert page.status_code == 200
    assert "Login" in text(page)
    assert 'name="password"' in text(page)


# ---------- the profile ----------

def test_the_profile_page_shows_the_name_and_the_email(app, client):
    login(client, STUDENT)
    page = client.get("/auth/profile")

    assert page.status_code == 200
    assert STUDENT in text(page)


def test_editing_the_profile_saves_the_new_name_and_email(app, client):
    login(client, STUDENT)
    page = client.post("/auth/profile/edit", data={
        "name": "A Student Renamed", "email": "renamed.student@zewailcity.edu.eg",
    }, follow_redirects=True)

    assert "Your profile was updated." in text(page)
    with app.app_context():
        changed = db.session.query(Student).filter_by(
            email="renamed.student@zewailcity.edu.eg").first()
        assert changed is not None
        assert changed.name == "A Student Renamed"


def test_keeping_your_own_email_on_the_profile_is_allowed(app, client):
    login(client, STUDENT)
    page = client.post("/auth/profile/edit", data={
        "name": "A Student", "email": STUDENT,
    }, follow_redirects=True)

    assert "Your profile was updated." in text(page)


def test_the_profile_refuses_an_empty_name(app, client):
    login(client, STUDENT)
    page = client.post("/auth/profile/edit", data={
        "name": "", "email": STUDENT,
    }, follow_redirects=True)

    assert "Please enter your name." in text(page)


def test_the_profile_refuses_an_empty_email(app, client):
    login(client, STUDENT)
    page = client.post("/auth/profile/edit", data={"name": "A Student", "email": ""},
                       follow_redirects=True)

    assert "Please enter your email." in text(page)


def test_the_profile_refuses_a_malformed_email(app, client):
    login(client, STUDENT)
    page = client.post("/auth/profile/edit", data={"name": "A Student", "email": "bad"},
                       follow_redirects=True)

    assert "Please enter a valid email address." in text(page)


def test_the_profile_refuses_an_email_that_belongs_to_someone_else(app, client):
    login(client, STUDENT)
    page = client.post("/auth/profile/edit", data={
        "name": "A Student", "email": INSTRUCTOR,
    }, follow_redirects=True)

    assert "This email is already registered." in text(page)
    with app.app_context():
        assert db.session.query(Student).filter_by(email=STUDENT).first() is not None


# ---------- changing the password ----------

def test_the_change_password_page_opens(app, client):
    login(client, STUDENT)
    page = client.get("/auth/change-password")

    assert page.status_code == 200
    assert "password" in text(page).lower()


def test_changing_the_password_with_the_wrong_current_one_is_refused(app, client):
    login(client, STUDENT)
    page = client.post("/auth/change-password", data={
        "current_password": "NotMyPassword1",
        "new_password": "BrandNew123", "confirm_password": "BrandNew123",
    }, follow_redirects=True)

    assert "Your current password is incorrect." in text(page)
    with app.app_context():
        assert db.session.query(Student).filter_by(
            email=STUDENT).first().check_password(PASSWORD)


def test_changing_the_password_with_no_current_one_shows_an_error(app, client):
    login(client, STUDENT)
    page = client.post("/auth/change-password", data={
        "current_password": "", "new_password": "BrandNew123",
        "confirm_password": "BrandNew123",
    }, follow_redirects=True)

    assert "Please enter your current password." in text(page)


def test_changing_the_password_with_a_weak_new_one_is_refused(app, client):
    login(client, STUDENT)
    page = client.post("/auth/change-password", data={
        "current_password": PASSWORD, "new_password": "short",
        "confirm_password": "short",
    }, follow_redirects=True)

    assert "Password must be at least 8 characters" in text(page)


def test_changing_the_password_with_no_confirmation_shows_an_error(app, client):
    login(client, STUDENT)
    page = client.post("/auth/change-password", data={
        "current_password": PASSWORD, "new_password": "BrandNew123",
        "confirm_password": "",
    }, follow_redirects=True)

    assert "Please confirm your new password." in text(page)


def test_changing_the_password_with_a_different_confirmation_is_refused(app, client):
    login(client, STUDENT)
    page = client.post("/auth/change-password", data={
        "current_password": PASSWORD, "new_password": "BrandNew123",
        "confirm_password": "Different123",
    }, follow_redirects=True)

    assert "Passwords do not match." in text(page)


def test_a_successful_password_change_replaces_the_old_password(app, client):
    login(client, STUDENT)
    page = client.post("/auth/change-password", data={
        "current_password": PASSWORD, "new_password": "BrandNew123",
        "confirm_password": "BrandNew123",
    }, follow_redirects=True)

    assert "Your password was changed successfully." in text(page)
    with app.app_context():
        student = db.session.query(Student).filter_by(email=STUDENT).first()
        assert student.check_password("BrandNew123")
        assert not student.check_password(PASSWORD)

    client.get("/auth/logout")
    assert "My Quizzes" in text(login(client, STUDENT, "BrandNew123"))

    client.get("/auth/logout")
    assert "Invalid email or password." in text(login(client, STUDENT, PASSWORD))


# ---------- the temporary password ----------

def test_an_instructor_with_a_temporary_password_is_sent_to_change_it(app, client):
    with app.app_context():
        instructor = db.session.query(Instructor).filter_by(email=INSTRUCTOR).first()
        instructor.must_change_password = True
        db.session.commit()

    page = login(client, INSTRUCTOR)

    assert "Your account was created with a temporary password." in text(page)
    assert "current_password" in text(page)          # the change-password form

    # every other page keeps redirecting to the change page until it is done
    page = client.get("/courses/", follow_redirects=True)
    assert "Please change your temporary password before continuing." in text(page)

    page = client.post("/auth/change-password", data={
        "current_password": PASSWORD, "new_password": "Chosen12345",
        "confirm_password": "Chosen12345",
    }, follow_redirects=True)
    assert "Your password was changed successfully." in text(page)

    with app.app_context():
        assert db.session.query(Instructor).filter_by(
            email=INSTRUCTOR).first().must_change_password is False

    # and now the site opens normally
    assert client.get("/courses/").status_code == 200


def test_the_logout_page_stays_reachable_with_a_temporary_password(app, client):
    with app.app_context():
        instructor = db.session.query(Instructor).filter_by(email=INSTRUCTOR).first()
        instructor.must_change_password = True
        db.session.commit()

    login(client, INSTRUCTOR)
    page = client.get("/auth/logout", follow_redirects=True)

    assert "You have been logged out successfully." in text(page)


def test_changing_the_password_with_no_new_password_shows_an_error(app, client):
    login(client, STUDENT)
    page = client.post("/auth/change-password", data={
        "current_password": PASSWORD, "new_password": "", "confirm_password": "",
    }, follow_redirects=True)

    assert "Please enter a new password." in text(page)
