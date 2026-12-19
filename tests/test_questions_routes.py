
import pytest

from app import create_app
from app.extensions import db
from app.models.attempt import Attempt, Answer, utc_now
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.question import Question, QuestionOption
from app.models.quiz import Quiz, QuizQuestion
from app.models.users import Instructor, Student
from config import TestConfig

PASSWORD = "Password123"


def make_question(instructor_id, text, qtype="mcq", topic="Math",
                  difficulty="easy", locked=False):
    q = Question(instructor_id=instructor_id, question_text=text, type=qtype,
                 topic=topic, difficulty=difficulty, locked=locked)
    if qtype == "true_false":
        q.options = [QuestionOption(option_text="True", is_correct=True),
                     QuestionOption(option_text="False")]
    else:
        q.options = [QuestionOption(option_text="wrong"),
                     QuestionOption(option_text="right", is_correct=True),
                     QuestionOption(option_text="x"),
                     QuestionOption(option_text="y")]
    return q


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
        db.session.add(course)
        db.session.flush()
        db.session.add(Enrollment(student_id=stu.id, course_id=course.id))

        db.session.add_all([
            make_question(inst.id, "Python question", "mcq", "Python", "easy"),
            make_question(inst.id, "SQL statement", "true_false", "SQL", "hard"),
            make_question(other.id, "Secret question", "mcq", "Other", "easy"),
        ])
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


def login(client, email="inst@test.com"):
    return client.post("/auth/login", data={"email": email, "password": PASSWORD})


@pytest.fixture
def client(app):
    c = app.test_client()
    login(c)
    return c


def qid(app, text):
    with app.app_context():
        return Question.query.filter_by(question_text=text).first().id


def count(app, **filters):
    with app.app_context():
        return Question.query.filter_by(**filters).count()


def make_locked_with_attempt(app, text="Python question"):
    """Lock a question and add a finished attempt that contains it."""
    with app.app_context():
        q = Question.query.filter_by(question_text=text).first()
        q.locked = True
        course = Course.query.first()
        stu = Student.query.first()
        now = utc_now()
        quiz = Quiz(course_id=course.id, title="Q", status="published",
                    time_limit_minutes=10, opening_time=now, closing_time=now)
        db.session.add(quiz)
        db.session.flush()
        db.session.add(QuizQuestion(quiz_id=quiz.id, question_id=q.id, position=1))
        right = next(o.id for o in q.options if o.is_correct)
        wrong = next(o.id for o in q.options if not o.is_correct)
        attempt = Attempt(student_id=stu.id, quiz_id=quiz.id, started_at=now,
                          deadline=now, status="submitted",
                          question_order=[q.id], score=0, percentage=0,
                          passed=False)
        db.session.add(attempt)
        db.session.flush()
        db.session.add(Answer(attempt_id=attempt.id, question_id=q.id,
                              selected_answer=wrong, marks_earned=0))
        db.session.commit()
        return q.id, attempt.id, right, wrong


# ---------- question bank ----------

def test_bank_shows_only_own_questions(client):
    page = client.get("/questions/").get_data(as_text=True)
    assert "Python question" in page
    assert "SQL statement" in page
    assert "Secret question" not in page


@pytest.mark.parametrize("query,shown,hidden", [
    ("q=Python", "Python question", "SQL statement"),
    ("topic=SQL", "SQL statement", "Python question"),
    ("type=true_false", "SQL statement", "Python question"),
    ("difficulty=hard", "SQL statement", "Python question"),
])
def test_each_filter_works(client, query, shown, hidden):
    page = client.get(f"/questions/?{query}").get_data(as_text=True)
    assert shown in page
    assert hidden not in page


def test_used_in_n_quizzes_count(app, client):
    make_locked_with_attempt(app)
    page = client.get("/questions/").get_data(as_text=True)
    assert "used in 1 quiz" in page
    assert "used in 0 quizzes" in page


# ---------- create ----------

def test_create_one_question_of_each_type(app, client):
    base = {"question_text": "New", "topic": "T", "difficulty": "easy"}
    forms = [
        dict(base, type="mcq", opt0="a", opt1="b", opt2="c", opt3="d", correct="1"),
        dict(base, type="multi_select", opt0="a", opt1="b", opt2="c", opt3="d",
             correct=["0", "2"]),
        dict(base, type="true_false", tf="true"),
        dict(base, type="matching", left0="a", right0="1", left1="b",
             right1="2", left2="c", right2="3", extra0="9"),
    ]
    for form in forms:
        r = client.post("/questions/new", data=form)
        assert r.status_code == 302, form["type"]
    with app.app_context():
        saved = Question.query.filter_by(question_text="New").all()
        assert sorted(q.type for q in saved) == [
            "matching", "mcq", "multi_select", "true_false"]
        matching = next(q for q in saved if q.type == "matching")
        assert matching.marks == 3


def test_create_form_page_loads(client):
    assert client.get("/questions/new").status_code == 200


@pytest.mark.parametrize("form,field", [
    ({"question_text": "", "topic": "T", "difficulty": "easy", "type": "true_false",
      "tf": "true"}, "Question text is required"),
    ({"question_text": "Q", "topic": "T", "difficulty": "easy", "type": "mcq",
      "opt0": "a", "opt1": "b", "opt2": "c", "opt3": "d"},
     "Choose exactly one correct option"),
    ({"question_text": "Q", "topic": "T", "difficulty": "easy", "type": "matching",
      "left0": "a", "right0": "1", "left1": "b", "right1": "2"},
     "Matching needs 3 to 6 pairs"),
])
def test_invalid_form_shows_errors_and_saves_nothing(app, client, form, field):
    before = count(app)
    r = client.post("/questions/new", data=form)
    assert r.status_code == 200
    assert field in r.get_data(as_text=True)
    assert count(app) == before


# ---------- edit / delete ----------

def test_edit_unlocked_question_is_saved(app, client):
    qid_ = qid(app, "Python question")
    assert client.get(f"/questions/{qid_}/edit").status_code == 200
    r = client.post(f"/questions/{qid_}/edit", data={
        "question_text": "Edited", "topic": "Python", "difficulty": "medium",
        "type": "mcq", "opt0": "a", "opt1": "b", "opt2": "c", "opt3": "d",
        "correct": "2"})
    assert r.status_code == 302
    with app.app_context():
        q = db.session.get(Question, qid_)
        assert q.question_text == "Edited" and q.difficulty == "medium"


def test_edit_with_invalid_data_shows_errors(app, client):
    qid_ = qid(app, "Python question")
    r = client.post(f"/questions/{qid_}/edit", data={
        "question_text": "", "topic": "T", "difficulty": "easy", "type": "mcq"})
    assert r.status_code == 200
    with app.app_context():
        assert db.session.get(Question, qid_).question_text == "Python question"


def test_edit_locked_question_redirects_to_locked_page(app, client):
    qid_, *_ = make_locked_with_attempt(app)
    r = client.get(f"/questions/{qid_}/edit")
    assert r.status_code == 302
    assert f"/questions/{qid_}/locked" in r.headers["Location"]


def test_delete_unlocked_question(app, client):
    qid_ = qid(app, "Python question")
    assert client.post(f"/questions/{qid_}/delete").status_code == 302
    with app.app_context():
        assert db.session.get(Question, qid_) is None


def test_delete_locked_question_is_refused(app, client):
    qid_, *_ = make_locked_with_attempt(app)
    client.post(f"/questions/{qid_}/delete")
    with app.app_context():
        assert db.session.get(Question, qid_) is not None


# ---------- locked page / duplicate ----------

def test_locked_page_shows_affected_count(app, client):
    qid_, *_ = make_locked_with_attempt(app)
    page = client.get(f"/questions/{qid_}/locked").get_data(as_text=True)
    assert "1 student(s) have taken" in page


def test_locked_page_redirects_when_question_is_editable(app, client):
    qid_ = qid(app, "Python question")
    r = client.get(f"/questions/{qid_}/locked")
    assert r.status_code == 302
    assert f"/questions/{qid_}/edit" in r.headers["Location"]


def test_duplicate_creates_an_editable_copy(app, client):
    qid_, *_ = make_locked_with_attempt(app)
    r = client.post(f"/questions/{qid_}/duplicate")
    assert r.status_code == 302
    with app.app_context():
        copies = Question.query.filter_by(question_text="Python question").all()
        assert len(copies) == 2
        assert sorted(q.locked for q in copies) == [False, True]


# ---------- correct answer key ----------

def test_correct_key_page_loads(app, client):
    qid_, *_ = make_locked_with_attempt(app)
    page = client.get(f"/questions/{qid_}/correct-key").get_data(as_text=True)
    assert "1" in page and "regrade" in page.lower()


def test_correct_key_with_no_option_is_an_error(app, client):
    qid_, *_ = make_locked_with_attempt(app)
    r = client.post(f"/questions/{qid_}/correct-key", data={})
    assert r.status_code == 200
    assert "Choose exactly one correct option" in r.get_data(as_text=True)


def test_correct_key_with_two_options_for_mcq_is_an_error(app, client):
    qid_, *_ = make_locked_with_attempt(app)
    r = client.post(f"/questions/{qid_}/correct-key", data={"correct": ["0", "1"]})
    assert "Choose exactly one correct option" in r.get_data(as_text=True)


def test_valid_correction_changes_the_attempt_score(app, client):
    qid_, attempt_id, right, wrong = make_locked_with_attempt(app)
    # the student chose the option that was "wrong"; make it the right one
    with app.app_context():
        q = db.session.get(Question, qid_)
        new_index = [o.id for o in q.options].index(wrong)
    r = client.post(f"/questions/{qid_}/correct-key",
                    data={"correct": str(new_index)})
    assert r.status_code == 302
    with app.app_context():
        attempt = db.session.get(Attempt, attempt_id)
        assert attempt.score == 1
        assert attempt.percentage == 100
        assert attempt.answers[0].regraded is True


def test_multi_select_correction_needs_at_least_one(app, client):
    with app.app_context():
        ins = Instructor.query.filter_by(email="inst@test.com").first()
        q = make_question(ins.id, "Multi", "mcq")
        q.type = "multi_select"
        q.locked = True
        db.session.add(q)
        db.session.commit()
        qid_ = q.id
    r = client.post(f"/questions/{qid_}/correct-key", data={})
    assert "Choose at least one correct option" in r.get_data(as_text=True)


def test_correct_key_refused_for_matching_questions(app, client):
    with app.app_context():
        ins = Instructor.query.filter_by(email="inst@test.com").first()
        q = Question(instructor_id=ins.id, question_text="Match", type="matching",
                     topic="T", difficulty="easy", locked=True, marks=3)
        q.options = [QuestionOption(option_text=c, match_text=str(i),
                                    is_correct=True)
                     for i, c in enumerate("abc")]
        db.session.add(q)
        db.session.commit()
        qid_ = q.id
    r = client.get(f"/questions/{qid_}/correct-key")
    assert r.status_code == 302
    assert f"/questions/{qid_}/locked" in r.headers["Location"]


# ---------- ownership ----------

@pytest.mark.parametrize("method,path", [
    ("get", "/questions/{}/edit"),
    ("post", "/questions/{}/delete"),
    ("get", "/questions/{}/locked"),
    ("post", "/questions/{}/duplicate"),
    ("get", "/questions/{}/correct-key"),
])
def test_another_instructors_question_is_404(app, client, method, path):
    other_id = qid(app, "Secret question")
    r = getattr(client, method)(path.format(other_id))
    assert r.status_code == 404