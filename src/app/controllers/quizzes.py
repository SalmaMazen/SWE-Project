"""
CONTROLLER: quiz builder and publishing
Owner: Nancy
Every route in this file starts with /quizzes
Its views go in src/app/templates/quizzes/
"""

from datetime import datetime, timedelta

from flask import (Blueprint, render_template, request, redirect,
                   url_for, flash, abort)

from flask_login import current_user
from app.extensions import db,role_required
from app.models.quiz import Quiz

quizzes_bp = Blueprint("quizzes", __name__, url_prefix="/quizzes")

DT_FORMAT = "%Y-%m-%dT%H:%M"          # format of datetime-local
FEEDBACK_TIMINGS = ("immediate", "after_close")
FEEDBACK_MODES = ("score_only", "correct_incorrect", "full")


# ---------- form helpers (plain functions, easy to unit test) ----------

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
    """Return {field: error message}. Empty dict = valid (FR-10)."""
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
    """Copy a validated form dict into a Quiz."""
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


# ---------- routes ----------

@quizzes_bp.route("/course/<int:course_id>")
@role_required("instructor")
def course_quizzes(course_id):
    quizzes = (Quiz.query.filter_by(course_id=course_id)
               .order_by(Quiz.id.desc()).all())
    return render_template("quizzes/quiz_list.html", quizzes=quizzes,
                           course_id=course_id)


@quizzes_bp.route("/course/<int:course_id>/new", methods=["GET", "POST"])
@role_required("instructor")
def create_quiz(course_id):
    if request.method == "POST":
        f = quiz_form_from_request(request.form)
        errors = validate_quiz(f)
        if not errors:
            quiz = Quiz(course_id=course_id, status="draft")  # drafts are hidden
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
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        abort(404)
    return render_template("quizzes/quiz_builder.html", quiz=quiz)