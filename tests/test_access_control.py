import pytest

from app import create_app
from app.extensions import db
from app.models.users import Admin, Instructor, Student
from config import TestConfig

PASSWORD = "Password123"

INSTRUCTOR_PAGES = ["/questions/", "/stats/quiz/1"]
ADMIN_PAGES = ["/admin/courses", "/admin/users", "/admin/users/new"]

PROTECTED_PAGES = ["/dashboard/", "/courses/", "/auth/profile",
                   "/auth/change-password", "/admin/courses", "/admin/users",
                   "/questions/", "/stats/quiz/1"]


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

        student = Student(university_id="202400001", name="A Student",
                          email="student1@zewailcity.edu.eg")
        student.set_password(PASSWORD)

        db.session.add_all([admin, instructor, student])
        db.session.commit()

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


def login(client, email, password=PASSWORD):
    return client.post("/auth/login", data={"email": email, "password": password},
                       follow_redirects=True)


def test_passwords_are_stored_as_salted_hashes(app):
    client = app.test_client()


    for university_id, email in (("202400011", "one@zewailcity.edu.eg"),
                                 ("202400012", "two@zewailcity.edu.eg")):
        client.post("/auth/register",
                    data={"full_name": "Student " + university_id,
                          "university_id": university_id,
                          "email": email,
                          "password": PASSWORD,
                          "confirm_password": PASSWORD})

    with app.app_context():
        first = Student.query.filter_by(university_id="202400011").first()
        second = Student.query.filter_by(university_id="202400012").first()

        assert first is not None and second is not None

        for student in (first, second):
            stored = student.password_hash
            assert PASSWORD not in stored
            assert stored.startswith("scrypt:") or stored.startswith("pbkdf2:")

        assert first.password_hash != second.password_hash

        assert first.check_password(PASSWORD)
        assert not first.check_password("SomethingElse123")



def test_student_gets_403_on_instructor_and_admin_pages(app):
    client = app.test_client()
    login(client, "student1@zewailcity.edu.eg")

    for page in INSTRUCTOR_PAGES + ADMIN_PAGES:
        assert client.get(page).status_code == 403, page

    assert client.get("/courses/").status_code == 200
    assert client.get("/dashboard/").status_code == 200


def test_instructor_gets_403_on_admin_pages(app):
    client = app.test_client()
    login(client, "instructor@zewailcity.edu.eg")

    for page in ADMIN_PAGES:
        assert client.get(page).status_code == 403, page

    assert client.get("/questions/").status_code == 200


def test_admin_gets_403_on_student_and_instructor_pages(app):
    client = app.test_client()
    login(client, "admin@zewailcity.edu.eg")

    for page in ["/dashboard/", "/questions/", "/courses/"]:
        assert client.get(page).status_code == 403, page

    assert client.get("/admin/users").status_code == 200


def test_logged_out_visitor_is_sent_to_the_login_page(app):
    client = app.test_client()

    for page in PROTECTED_PAGES:
        response = client.get(page)
        assert response.status_code == 302, page
        assert "/auth/login" in response.headers["Location"], page
