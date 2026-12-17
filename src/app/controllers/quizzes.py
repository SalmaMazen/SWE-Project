"""
CONTROLLER: quiz builder and publishing
Owner: Nancy
Every route in this file starts with /quizzes
Its views go in src/app/templates/quizzes/
"""
from app.models.course import Course
from app.models.question import Question
from app.models.quiz import Quiz, QuizQuestion
from datetime import datetime, timedelta
import random

from flask import (Blueprint, render_template, request, redirect,
                   url_for, flash, abort)

from flask_login import current_user
from app.extensions import db, role_required
from app.models.attempt import Attempt

quizzes_bp = Blueprint("quizzes", __name__, url_prefix="/quizzes")

DT_FORMAT = "%Y-%m-%dT%H:%M"          # format of datetime-local
FEEDBACK_TIMINGS = ("immediate", "after_close")
FEEDBACK_MODES = ("score_only", "correct_incorrect", "full")


def blank_quiz_form():
    return {"title": "", "instructions": "", "time_limit": "60",
            "opening_time": "", "closing_time": "", "passing": "50",
            "feedback_timing": "immediate", "feedback_mode": "score_only",
            "shuffle_questions": False, "shuffle_options": False,
            "tz_offset": "0"}


def quiz_form_from_request(rf):
    f = blank_quiz_form()
    f["title"] = rf.get("title", "").strip()
    f["instructions"] = rf.get("instructions", "").strip()
    f["time_limit"] = rf.get("time_limit", "").strip()
    f["opening_time"] = rf.get("opening_time", "").strip()
    f["closing_time"] = rf.get("closing_time", "").strip()
    f["passing"] = rf.get("passing", "").strip()
    f["feedback_timing"] = rf.get("feedback_timing", "")
    f["feedback_mode"] = rf.get("feedback_mode", "")
    f["shuffle_questions"] = "shuffle_questions" in rf
    f["shuffle_options"] = "shuffle_options" in rf
    f["tz_offset"] = rf.get("tz_offset", "0")
    return f


def parse_dt(text, tz_offset=0):
    """Parse a datetime-local value and convert it to naive UTC."""
    try:
        local = datetime.strptime(text, DT_FORMAT)
        return local + timedelta(minutes=int(tz_offset))
    except (ValueError, TypeError):
        return None


def validate_quiz(f):
    errors = {}
    if not f["title"]:
        errors["title"] = "Title is required."

    try:
        if int(f["time_limit"]) <= 0:
            errors["time_limit"] = "Time limit must be more than 0 minutes."
    except ValueError:
        errors["time_limit"] = "Time limit must be a whole number of minutes."

    try:
        if not 0 <= float(f["passing"]) <= 100:
            errors["passing"] = "Passing percentage must be between 0 and 100."
    except ValueError:
        errors["passing"] = "Passing percentage must be a number."

    opening = parse_dt(f["opening_time"], f["tz_offset"])
    closing = parse_dt(f["closing_time"], f["tz_offset"])

    if opening is None:
        errors["opening_time"] = "Opening date and time is required."
    if closing is None:
        errors["closing_time"] = "Closing date and time is required."
    if opening and closing and closing <= opening:
        errors["closing_time"] = "Closing time must be after the opening time."

    if f["feedback_timing"] not in FEEDBACK_TIMINGS:
        errors["feedback_timing"] = "Choose when feedback is shown."
    if f["feedback_mode"] not in FEEDBACK_MODES:
        errors["feedback_mode"] = "Choose a feedback mode."
    return errors


def apply_quiz_form(quiz, f):
    quiz.title = f["title"]
    quiz.instructions = f["instructions"] or None
    quiz.time_limit_minutes = int(f["time_limit"])
    quiz.opening_time = parse_dt(f["opening_time"], f["tz_offset"])
    quiz.closing_time = parse_dt(f["closing_time"], f["tz_offset"])
    quiz.passing_percentage = float(f["passing"])
    quiz.feedback_timing = f["feedback_timing"]
    quiz.feedback_mode = f["feedback_mode"]
    quiz.shuffle_questions = f["shuffle_questions"]
    quiz.shuffle_options = f["shuffle_options"]

def get_own_course(course_id):
    """NFR-03: an instructor only sees their own courses."""
    course = db.session.get(Course, course_id)
    if course is None or course.instructor_id != current_user.id:
        abort(404)
    return course


def get_own_quiz(quiz_id):
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        abort(404)
    get_own_course(quiz.course_id)
    return quiz


def renumber(quiz):
    """Keep positions 1..n with no gaps."""
    for i, qq in enumerate(quiz.quiz_questions, start=1):
        qq.position = i

def quiz_form_from_quiz(quiz):
    """Fill form dict from an existing Quiz (for editing draft settings)."""
    f = blank_quiz_form()
    f.update(
        title=quiz.title,
        instructions=quiz.instructions or "",
        time_limit=str(quiz.time_limit_minutes),
        opening_time=quiz.opening_time.strftime(DT_FORMAT),
        closing_time=quiz.closing_time.strftime(DT_FORMAT),
        passing=str(quiz.passing_percentage),
        feedback_timing=quiz.feedback_timing,
        feedback_mode=quiz.feedback_mode,
        shuffle_questions=quiz.shuffle_questions,
        shuffle_options=quiz.shuffle_options,
    )
    return f

@quizzes_bp.route("/course/<int:course_id>")
@role_required("instructor")
def course_quizzes(course_id):
    course= get_own_course(course_id)
    quizzes = (Quiz.query.filter_by(course_id=course_id)
               .order_by(Quiz.id.desc()).all())
    return render_template("quizzes/quiz_list.html", quizzes=quizzes,
                           course_id=course_id)


@quizzes_bp.route("/course/<int:course_id>/new", methods=["GET", "POST"])
@role_required("instructor")
def create_quiz(course_id):
    course = get_own_course(course_id)
    if request.method == "POST":
        f = quiz_form_from_request(request.form)
        errors = validate_quiz(f)
        if not errors:
            quiz = Quiz(course_id=course_id, status="draft") 
            apply_quiz_form(quiz, f)
            db.session.add(quiz)
            db.session.commit()
            flash("Quiz saved as a draft. Now add questions.", "success")
            return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))
        return render_template("quizzes/quiz_form.html", f=f, errors=errors,
                               course_id=course_id)
    return render_template("quizzes/quiz_form.html", f=blank_quiz_form(),
                           errors={}, course_id=course_id)

@quizzes_bp.route("/<int:quiz_id>")
@role_required("instructor")
def quiz_builder(quiz_id):
    quiz = get_own_quiz(quiz_id)
    q = request.args.get("q", "").strip()
    topic = request.args.get("topic", "").strip()
    qtype = request.args.get("type", "").strip()
    difficulty = request.args.get("difficulty", "").strip()

    query = Question.query.filter_by(instructor_id=current_user.id)
    if q:
        query = query.filter(Question.question_text.ilike(f"%{q}%"))
    if topic:
        query = query.filter(Question.topic.ilike(f"%{topic}%"))
    if qtype:
        query = query.filter_by(type=qtype)
    if difficulty:
        query = query.filter_by(difficulty=difficulty)

    in_quiz = {qq.question_id for qq in quiz.quiz_questions}
    bank = [x for x in query.order_by(Question.id.desc()).all()
            if x.id not in in_quiz]
    return render_template("quizzes/quiz_builder.html", quiz=quiz, bank=bank,
                           filters={"q": q, "topic": topic, "type": qtype,
                                    "difficulty": difficulty})


@quizzes_bp.route("/<int:quiz_id>/add", methods=["POST"])
@role_required("instructor")
def add_questions(quiz_id):
    quiz = get_own_quiz(quiz_id)
    if quiz.status != "draft":
        flash("Unpublish the quiz before changing its questions.", "error")
        return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))
    existing = {qq.question_id for qq in quiz.quiz_questions}
    added = 0
    for raw in request.form.getlist("question_id"):
        if not raw.isdigit() or int(raw) in existing:
            continue                      # same question can't be added twice
        question = db.session.get(Question, int(raw))
        if question is None or question.instructor_id != current_user.id:
            continue
        db.session.add(QuizQuestion(quiz_id=quiz.id, question_id=question.id,
                                    position=len(quiz.quiz_questions) + added + 1))
        existing.add(question.id)
        added += 1
    db.session.commit()
    flash(f"{added} question(s) added." if added else "No questions selected.",
          "success" if added else "error")
    return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))


@quizzes_bp.route("/<int:quiz_id>/remove/<int:qq_id>", methods=["POST"])
@role_required("instructor")
def remove_question(quiz_id, qq_id):
    quiz = get_own_quiz(quiz_id)
    qq = db.session.get(QuizQuestion, qq_id)
    if qq is not None and qq.quiz_id == quiz.id and quiz.status == "draft":
        db.session.delete(qq)
        db.session.flush()
        db.session.refresh(quiz)
        renumber(quiz)
        db.session.commit()
        flash("Question removed.", "success")
    return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))


@quizzes_bp.route("/<int:quiz_id>/move/<int:qq_id>/<direction>", methods=["POST"])
@role_required("instructor")
def move_question(quiz_id, qq_id, direction):
    quiz = get_own_quiz(quiz_id)
    items = list(quiz.quiz_questions)
    idx = next((i for i, qq in enumerate(items) if qq.id == qq_id), None)
    if idx is not None and quiz.status == "draft":
        j = idx - 1 if direction == "up" else idx + 1
        if 0 <= j < len(items):
            items[idx], items[j] = items[j], items[idx]
            for i, qq in enumerate(items, start=1):
                qq.position = i
            db.session.commit()
    return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))

@quizzes_bp.route("/<int:quiz_id>/edit", methods=["GET", "POST"])
@role_required("instructor")
def edit_quiz(quiz_id):
    quiz = get_own_quiz(quiz_id)
    if quiz.status != "draft":
        flash("Published quizzes cannot be edited.", "error")
        return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))

    if request.method == "POST":
        f = quiz_form_from_request(request.form)
        errors = validate_quiz(f)
        if not errors:
            apply_quiz_form(quiz, f)
            db.session.commit()
            flash("Quiz settings updated.", "success")
            return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))
        return render_template("quizzes/quiz_form.html", f=f, errors=errors,
                               course_id=quiz.course_id, editing=True, quiz=quiz)

    return render_template("quizzes/quiz_form.html",
                           f=quiz_form_from_quiz(quiz), errors={},
                           course_id=quiz.course_id, editing=True, quiz=quiz)


@quizzes_bp.route("/<int:quiz_id>/publish", methods=["POST"])
@role_required("instructor")
def publish_quiz(quiz_id):
    quiz = get_own_quiz(quiz_id)
    if quiz.status == "published":
        flash("Quiz is already published.", "info")
        return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))

    if not quiz.can_publish():
        flash("Cannot publish: quiz must have at least 1 question and closing time after opening time.",
              "error")
        return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))

    quiz.status = "published"
    db.session.commit()
    flash("Quiz published! Students can now see it.", "success")
    return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))

@quizzes_bp.route("/<int:quiz_id>/random", methods=["POST"])
@role_required("instructor")
def add_random_questions(quiz_id):
    quiz = get_own_quiz(quiz_id)
    if quiz.status != "draft":
        flash("Unpublish the quiz before changing its questions.", "error")
        return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))

    topic = request.form.get("topic", "").strip()
    difficulty = request.form.get("difficulty", "").strip()
    raw_count = request.form.get("count", "").strip()

    if not raw_count.isdigit() or int(raw_count) < 1:
        flash("Enter a number of questions greater than 0.", "error")
        return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))
    count = int(raw_count)

    in_quiz = {qq.question_id for qq in quiz.quiz_questions}
    query = Question.query.filter_by(instructor_id=current_user.id)
    if topic:
        query = query.filter(Question.topic.ilike(f"%{topic}%"))
    if difficulty in ("easy", "medium", "hard"):
        query = query.filter_by(difficulty=difficulty)
    available = [x for x in query.all() if x.id not in in_quiz]

    if count > len(available):
        flash(f"Only {len(available)} matching question(s) available, "
              f"but you asked for {count}.", "error")
        return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))

    chosen = random.sample(available, count)
    start = len(quiz.quiz_questions)
    for i, question in enumerate(chosen, start=1):
        db.session.add(QuizQuestion(quiz_id=quiz.id, question_id=question.id,
                                    position=start + i))
    db.session.commit()
    flash(f"{count} random question(s) added.", "success")
    return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))

  
@quizzes_bp.route("/<int:quiz_id>/preview")
@role_required("instructor")
def preview_quiz(quiz_id):
    quiz = get_own_quiz(quiz_id)
    questions = [qq.question for qq in quiz.quiz_questions]
    options = {q.id: list(q.options) for q in questions}
    return render_template("quizzes/quiz_preview.html", quiz=quiz,
                           questions=questions, options=options)


@quizzes_bp.route("/<int:quiz_id>/unpublish", methods=["POST"])
@role_required("instructor")
def unpublish_quiz(quiz_id):
    quiz = get_own_quiz(quiz_id)
    if quiz.status != "published":
        flash("Only published quizzes can be unpublished.", "error")
    elif Attempt.query.filter_by(quiz_id=quiz.id).count() > 0:
        flash("Cannot unpublish: a student has already started this quiz.",
              "error")
    else:
        quiz.status = "draft"
        db.session.commit()
        flash("Quiz unpublished. It is a draft again.", "success")
    return redirect(url_for("quizzes.quiz_builder", quiz_id=quiz.id))