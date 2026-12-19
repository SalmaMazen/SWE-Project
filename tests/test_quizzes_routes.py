
from datetime import timedelta

import pytest

from app import create_app
from app.extensions import db
from app.models.attempt import Attempt, utc_now
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.question import Question, QuestionOption
from app.models.quiz import Quiz, QuizQuestion
from app.models.users import Instructor, Student
from config import TestConfig

PASSWORD = "Password123"
FUTURE = "2030-01-01T09:00"
FUTURE_END = "2030-01-01T11:00"


def make_question(instructor_id, text, topic="Math", difficulty="easy"):
    q = Question(instructor_id=instructor_id, question_text=text, type="mcq",
                 topic=topic, difficulty=difficulty)
    q.options = [QuestionOption(option_text="a"),
                 QuestionOption(option_text="b", is_correct=True)]
    return q


def quiz_form(**changes):
    f = {"title": "New quiz", "instructions": "", "time_limit": "30",
         "passing": "50", "opening_time": FUTURE, "closing_time": FUTURE_END,
         "feedback_timing": "immediate", "feedback_mode": "score_only",
         "tz_offset": "0"}
    f.update(changes)
    return f


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        inst = Instructor(name="Inst", email="inst@test.com",
                          must_change_password=False)
        inst.set_password(PASSWORD)
        other = Instructor(name="Other", email="other@test.com",
                           must_change_password=False)
        other.set_password(PASSWORD)
        stu = Student(university_id="1", name="Stu", email="stu@test.com")
        stu.set_password(PASSWORD)
        db.session.add_all([inst, other, stu])
        db.session.flush()

        course = Course(course_code="CS1", title="C", semester="Fall 2026",
                        instructor_id=inst.id, join_code="CODE1")
        other_course = Course(course_code="CS2", title="O", semester="Fall 2026",
                              instructor_id=other.id, join_code="CODE2")
        db.session.add_all([course, other_course])
        db.session.flush()
        db.session.add(Enrollment(student_id=stu.id, course_id=course.id))

        qs = [make_question(inst.id, "Easy math", "Math", "easy"),
              make_question(inst.id, "Hard math", "Math", "hard"),
              make_question(inst.id, "Easy sql", "SQL", "easy")]
        db.session.add_all(qs)
        db.session.flush()

        now = utc_now()
        draft = Quiz(course_id=course.id, title="Draft quiz", status="draft",
                     time_limit_minutes=10, opening_time=now,
                     closing_time=now + timedelta(hours=2))
        pub = Quiz(course_id=course.id, title="Published quiz",
                   status="published", time_limit_minutes=10,
                   opening_time=now - timedelta(hours=1),
                   closing_time=now + timedelta(hours=1))
        other_quiz = Quiz(course_id=other_course.id, title="Other quiz",
                          status="draft", time_limit_minutes=10,
                          opening_time=now,
                          closing_time=now + timedelta(hours=2))
        db.session.add_all([draft, pub, other_quiz])
        db.session.flush()
        db.session.add(QuizQuestion(quiz_id=pub.id, question_id=qs[0].id,
                                    position=1))
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    c = app.test_client()
    c.post("/auth/login", data={"email": "inst@test.com", "password": PASSWORD})
    return c


def ids(app):
    with app.app_context():
        return {
            "course": Course.query.filter_by(course_code="CS1").first().id,
            "other_course": Course.query.filter_by(course_code="CS2").first().id,
            "draft": Quiz.query.filter_by(title="Draft quiz").first().id,
            "pub": Quiz.query.filter_by(title="Published quiz").first().id,
            "other_quiz": Quiz.query.filter_by(title="Other quiz").first().id,
            "easy": Question.query.filter_by(question_text="Easy math").first().id,
            "hard": Question.query.filter_by(question_text="Hard math").first().id,
            "sql": Question.query.filter_by(question_text="Easy sql").first().id,
        }


def question_ids(app, quiz_id):
    with app.app_context():
        return [qq.question_id for qq in
                db.session.get(Quiz, quiz_id).quiz_questions]


# ---------- list / ownership ----------

def test_quiz_list_for_own_course(app, client):
    i = ids(app)
    page = client.get(f"/quizzes/course/{i['course']}").get_data(as_text=True)
    assert "Draft quiz" in page and "Published quiz" in page
    assert "Other quiz" not in page


def test_another_instructors_course_is_404(app, client):
    i = ids(app)
    assert client.get(f"/quizzes/course/{i['other_course']}").status_code == 404
    assert client.get(f"/quizzes/course/{i['other_course']}/new").status_code == 404


def test_another_instructors_quiz_is_404(app, client):
    i = ids(app)
    assert client.get(f"/quizzes/{i['other_quiz']}").status_code == 404


# ---------- create ----------

def test_create_valid_quiz_is_a_draft(app, client):
    i = ids(app)
    assert client.get(f"/quizzes/course/{i['course']}/new").status_code == 200
    r = client.post(f"/quizzes/course/{i['course']}/new", data=quiz_form())
    assert r.status_code == 302
    with app.app_context():
        quiz = Quiz.query.filter_by(title="New quiz").first()
        assert quiz.status == "draft"


def test_create_quiz_without_title_shows_error(app, client):
    i = ids(app)
    r = client.post(f"/quizzes/course/{i['course']}/new",
                    data=quiz_form(title=""))
    assert r.status_code == 200
    assert "Title is required" in r.get_data(as_text=True)


def test_create_quiz_closing_before_opening_shows_error(app, client):
    i = ids(app)
    r = client.post(f"/quizzes/course/{i['course']}/new",
                    data=quiz_form(closing_time="2029-01-01T09:00"))
    assert "Closing time must be after the opening time" in r.get_data(as_text=True)
    with app.app_context():
        assert Quiz.query.filter_by(title="New quiz").count() == 0


# ---------- builder / add / remove / move ----------

def test_builder_loads_and_filters(app, client):
    i = ids(app)
    page = client.get(f"/quizzes/{i['draft']}").get_data(as_text=True)
    assert "Easy math" in page and "Hard math" in page
    page = client.get(f"/quizzes/{i['draft']}?difficulty=hard&topic=Math"
                      "&type=mcq&q=Hard").get_data(as_text=True)
    assert "Hard math" in page and "Easy sql" not in page


def test_add_questions_and_duplicates_are_ignored(app, client):
    i = ids(app)
    client.post(f"/quizzes/{i['draft']}/add",
                data={"question_id": [str(i["easy"]), str(i["hard"])]})
    assert question_ids(app, i["draft"]) == [i["easy"], i["hard"]]
    client.post(f"/quizzes/{i['draft']}/add",
                data={"question_id": [str(i["easy"]), "abc", "99999"]})
    assert question_ids(app, i["draft"]) == [i["easy"], i["hard"]]


def test_add_nothing_shows_message(app, client):
    i = ids(app)
    r = client.post(f"/quizzes/{i['draft']}/add", data={}, follow_redirects=True)
    assert "No questions selected" in r.get_data(as_text=True)


def test_cannot_add_to_a_published_quiz(app, client):
    i = ids(app)
    client.post(f"/quizzes/{i['pub']}/add", data={"question_id": [str(i["hard"])]})
    assert question_ids(app, i["pub"]) == [i["easy"]]


def test_remove_question(app, client):
    i = ids(app)
    client.post(f"/quizzes/{i['draft']}/add",
                data={"question_id": [str(i["easy"]), str(i["hard"])]})
    with app.app_context():
        qq = QuizQuestion.query.filter_by(quiz_id=i["draft"],
                                          question_id=i["easy"]).first().id
    client.post(f"/quizzes/{i['draft']}/remove/{qq}")
    assert question_ids(app, i["draft"]) == [i["hard"]]


def test_move_question_up_and_down(app, client):
    i = ids(app)
    client.post(f"/quizzes/{i['draft']}/add",
                data={"question_id": [str(i["easy"]), str(i["hard"])]})
    with app.app_context():
        first = QuizQuestion.query.filter_by(quiz_id=i["draft"],
                                             question_id=i["easy"]).first().id
        second = QuizQuestion.query.filter_by(quiz_id=i["draft"],
                                              question_id=i["hard"]).first().id
    client.post(f"/quizzes/{i['draft']}/move/{first}/down")
    assert question_ids(app, i["draft"]) == [i["hard"], i["easy"]]
    client.post(f"/quizzes/{i['draft']}/move/{first}/up")
    assert question_ids(app, i["draft"]) == [i["easy"], i["hard"]]
    client.post(f"/quizzes/{i['draft']}/move/{second}/down")   # last: no change
    assert question_ids(app, i["draft"]) == [i["easy"], i["hard"]]


# ---------- random selection ----------

def test_random_valid_count_adds_questions(app, client):
    i = ids(app)
    r = client.post(f"/quizzes/{i['draft']}/random",
                    data={"count": "2", "topic": "Math", "difficulty": ""})
    assert r.status_code == 302
    assert len(question_ids(app, i["draft"])) == 2


def test_random_difficulty_filter(app, client):
    i = ids(app)
    client.post(f"/quizzes/{i['draft']}/random",
                data={"count": "1", "difficulty": "hard"})
    assert question_ids(app, i["draft"]) == [i["hard"]]


def test_random_more_than_available_shows_available_number(app, client):
    i = ids(app)
    r = client.post(f"/quizzes/{i['draft']}/random", data={"count": "50"},
                    follow_redirects=True)
    assert "Only 3 matching question(s) available" in r.get_data(as_text=True)
    assert question_ids(app, i["draft"]) == []


@pytest.mark.parametrize("count", ["0", "abc", ""])
def test_random_invalid_count_is_an_error(app, client, count):
    i = ids(app)
    r = client.post(f"/quizzes/{i['draft']}/random", data={"count": count},
                    follow_redirects=True)
    assert "greater than 0" in r.get_data(as_text=True)


def test_random_refused_on_published_quiz(app, client):
    i = ids(app)
    client.post(f"/quizzes/{i['pub']}/random", data={"count": "1"})
    assert question_ids(app, i["pub"]) == [i["easy"]]


# ---------- edit ----------

def test_edit_draft_is_saved(app, client):
    i = ids(app)
    assert client.get(f"/quizzes/{i['draft']}/edit").status_code == 200
    r = client.post(f"/quizzes/{i['draft']}/edit",
                    data=quiz_form(title="Renamed"))
    assert r.status_code == 302
    with app.app_context():
        assert db.session.get(Quiz, i["draft"]).title == "Renamed"

def test_edit_draft_with_errors(app, client):
    i = ids(app)
    r = client.post(f"/quizzes/{i['draft']}/edit", data=quiz_form(title=""))
    assert r.status_code == 200
    assert "Title is required" in r.get_data(as_text=True)


def test_edit_published_quiz_is_refused(app, client):
    i = ids(app)
    r = client.get(f"/quizzes/{i['pub']}/edit")
    assert r.status_code == 302
    assert f"/quizzes/{i['pub']}" in r.headers["Location"]


# ---------- publish / unpublish / preview ----------

def test_publish_without_questions_is_refused(app, client):
    i = ids(app)
    client.post(f"/quizzes/{i['draft']}/publish")
    with app.app_context():
         assert db.session.get(Quiz,i["draft"]).status == "draft"


def test_valid_publish_works(app, client):
    i = ids(app)
    client.post(f"/quizzes/{i['draft']}/add",
                data={"question_id": [str(i["easy"])]})
    client.post(f"/quizzes/{i['draft']}/publish")
    with app.app_context():
       assert db.session.get(Quiz,i["draft"]).status == "published"


def test_publish_already_published_quiz(app, client):
    i = ids(app)
    r = client.post(f"/quizzes/{i['pub']}/publish", follow_redirects=True)
    assert "already published" in r.get_data(as_text=True)


def test_unpublish_before_any_attempt_works(app, client):
    i = ids(app)
    client.post(f"/quizzes/{i['pub']}/unpublish")
    with app.app_context():
         assert db.session.get(Quiz,i["pub"]).status == "draft"


def test_unpublish_after_a_student_started_is_refused(app, client):
    i = ids(app)
    with app.app_context():
        stu = Student.query.first()
        now = utc_now()
        db.session.add(Attempt(student_id=stu.id, quiz_id=i["pub"],
                               started_at=now, deadline=now + timedelta(hours=1),
                               question_order=[i["easy"]]))
        db.session.commit()
    r = client.post(f"/quizzes/{i['pub']}/unpublish", follow_redirects=True)
    assert "already started" in r.get_data(as_text=True)
    with app.app_context():
         assert db.session.get(Quiz,i["pub"]).status == "published"


def test_unpublish_a_draft_is_refused(app, client):
    i = ids(app)
    r = client.post(f"/quizzes/{i['draft']}/unpublish", follow_redirects=True)
    assert "Only published quizzes" in r.get_data(as_text=True)


def test_preview_page_loads(app, client):
    i = ids(app)
    r = client.get(f"/quizzes/{i['pub']}/preview")
    assert r.status_code == 200
    assert "Easy math" in r.get_data(as_text=True)