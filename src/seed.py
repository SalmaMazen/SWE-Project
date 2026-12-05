"""
Seed script: resets the database and fills it with sample data for testing.

Run it from the SWE-Project folder:
    python src/seed.py

It DELETES everything in the database first (drop_all), then
recreates the tables and adds the sample rows below.

Logins it creates (password for all of them: Password123):
    admin@zewailcity.edu.eg       (admin)
    instructor@zewailcity.edu.eg  (instructor)
    student1@zewailcity.edu.eg    (student, enrolled)
    student2@zewailcity.edu.eg    (student, enrolled)

Everyone can add rows for their own tables at the end of seed().
"""
from datetime import timedelta
from app import create_app
from app.extensions import db
from app.models.users import Admin, Instructor, Student
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.question import Question, QuestionOption
from app.models.quiz import Quiz, QuizQuestion
from app.models.attempt import utc_now

PASSWORD = "Password123"


def make_user(model, **fields):
    user = model(**fields)
    user.set_password(PASSWORD)  
    db.session.add(user)
    return user


def make_question(instructor, text, qtype, options, topic="Software Engineering"):
    q = Question(instructor_id=instructor.id, question_text=text, type=qtype,
                 topic=topic, difficulty="easy")
    for option_text, match_text, is_correct in options:
        q.options.append(QuestionOption(option_text=option_text,
                                        match_text=match_text,
                                        is_correct=is_correct))
    q.marks = q.calculate_marks()  
    db.session.add(q)
    return q


def make_quiz(course, title, questions, opens, closes, minutes):
    quiz = Quiz(course_id=course.id, title=title, time_limit_minutes=minutes,
                opening_time=opens, closing_time=closes,
                instructions="Answer all questions. You have one attempt.",
                status="published", feedback_timing="immediate",
                feedback_mode="full", shuffle_questions=False, shuffle_options=False)
    db.session.add(quiz)
    db.session.flush()   
    for position, q in enumerate(questions, start=1):
        db.session.add(QuizQuestion(quiz_id=quiz.id, question_id=q.id, position=position))
    return quiz


def seed():
    db.drop_all()
    db.create_all()

    make_user(Admin, name="System Admin", email="admin@zewailcity.edu.eg")
    instructor = make_user(Instructor, name="Dr. Instructor",
                           email="instructor@zewailcity.edu.eg",
                           must_change_password=False)
    student1 = make_user(Student, name="Student One", university_id="202400001",
                         email="student1@zewailcity.edu.eg")
    student2 = make_user(Student, name="Student Two", university_id="202400002",
                         email="student2@zewailcity.edu.eg")
    db.session.flush()   

    course = Course(course_code="CSAI 203", title="Introduction to Software Engineering",
                    semester="Fall 2026", instructor_id=instructor.id, join_code="CSAI203A")
    db.session.add(course)
    db.session.flush()
    db.session.add_all([Enrollment(student_id=student1.id, course_id=course.id),
                        Enrollment(student_id=student2.id, course_id=course.id)])

    mcq = make_question(instructor, "Which HTTP status code means 'Not Found'?", "mcq", [
        ("200", None, False), ("301", None, False), ("404", None, True), ("500", None, False)])
    multi = make_question(instructor, "Which of these HTTP methods are idempotent?", "multi_select", [
        ("GET", None, True), ("PUT", None, True), ("POST", None, False), ("PATCH", None, False)])
    tf = make_question(instructor, "A primary key column can contain NULL values.", "true_false", [
        ("True", None, False), ("False", None, True)])
    matching = make_question(instructor, "Match each SQL JOIN with what it returns.", "matching", [
        ("INNER JOIN", "Only rows that match in both tables", True),
        ("LEFT JOIN", "All rows from the left table", True),
        ("FULL JOIN", "All rows from both tables", True),
        ("", "Only rows that don't match", False),   
    ])
    db.session.flush()
    questions = [mcq, multi, tf, matching]

    now = utc_now()
    make_quiz(course, "Quiz 1 (open now)", questions,
              opens=now - timedelta(hours=1), closes=now + timedelta(days=2), minutes=10)
    make_quiz(course, "Quiz 2 (short timer, test auto-submit)", questions,
              opens=now - timedelta(hours=1), closes=now + timedelta(days=2), minutes=2)
    make_quiz(course, "Quiz 3 (upcoming)", questions,
              opens=now + timedelta(days=1), closes=now + timedelta(days=3), minutes=10)
    make_quiz(course, "Quiz 4 (missed)", questions,
              opens=now - timedelta(days=3), closes=now - timedelta(days=1), minutes=10)

    db.session.commit()
    print("Database seeded. Log in as student1@zewailcity.edu.eg / " + PASSWORD)


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        seed()