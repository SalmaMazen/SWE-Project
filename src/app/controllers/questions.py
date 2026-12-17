"""
CONTROLLER: question bank
Owner: Nancy
Every route in this file starts with /questions
Its views go in src/app/templates/questions/
"""
from flask import (Blueprint, render_template, request, redirect,
                   url_for, flash, abort)

from flask_login import current_user
from app.extensions import db, role_required
from app.models.question import Question, QuestionOption, DIFFICULTIES

from sqlalchemy import func
from app.models.quiz import QuizQuestion
from app.services.grading_service import GradingService



questions_bp = Blueprint("questions", __name__, url_prefix="/questions")

TYPES = ("mcq", "multi_select", "true_false", "matching")
MAX_PAIRS, MIN_PAIRS, MAX_EXTRA = 6, 3, 2


# ---------- form helpers (plain functions, easy to unit test) ----------

def blank_form():
    return {"question_text": "", "type": "mcq", "topic": "",
            "difficulty": "easy", "explanation": "",
            "opts": [""] * 4, "correct": [], "tf": "",
            "left": [""] * MAX_PAIRS, "right": [""] * MAX_PAIRS,
            "extra": [""] * MAX_EXTRA}


def form_from_request(rf):
    """Read the submitted HTML form into a plain dict."""
    f = blank_form()
    f["question_text"] = rf.get("question_text", "").strip()
    f["topic"] = rf.get("topic", "").strip()
    f["explanation"] = rf.get("explanation", "").strip()
    f["type"] = rf.get("type", "")
    f["difficulty"] = rf.get("difficulty", "")
    f["opts"] = [rf.get(f"opt{i}", "").strip() for i in range(4)]
    f["correct"] = rf.getlist("correct")
    f["tf"] = rf.get("tf", "")
    f["left"] = [rf.get(f"left{i}", "").strip() for i in range(MAX_PAIRS)]
    f["right"] = [rf.get(f"right{i}", "").strip() for i in range(MAX_PAIRS)]
    f["extra"] = [rf.get(f"extra{i}", "").strip() for i in range(MAX_EXTRA)]
    return f


def form_from_question(q):
    """Fill the form dict from a saved question (for editing)."""
    f = blank_form()
    f.update(question_text=q.question_text, type=q.type, topic=q.topic,
             difficulty=q.difficulty, explanation=q.explanation or "")
    if q.type in ("mcq", "multi_select"):
        f["opts"] = [o.option_text for o in q.options]
        f["correct"] = [str(i) for i, o in enumerate(q.options) if o.is_correct]
    elif q.type == "true_false":
        f["tf"] = "true" if any(o.option_text == "True" and o.is_correct
                                for o in q.options) else "false"
    else:
        pairs = [o for o in q.options if o.is_correct]
        extras = [o for o in q.options if not o.is_correct]
        for i, o in enumerate(pairs):
            f["left"][i], f["right"][i] = o.option_text, o.match_text
        for i, o in enumerate(extras):
            f["extra"][i] = o.match_text
    return f


def validate(f):
    """Return a dict {field: error message}. Empty dict = valid (FR-07)."""
    errors = {}
    if not f["question_text"]:
        errors["question_text"] = "Question text is required."
    if not f["topic"]:
        errors["topic"] = "Topic is required."
    if f["difficulty"] not in DIFFICULTIES:
        errors["difficulty"] = "Choose easy, medium or hard."
    if f["type"] not in TYPES:
        errors["type"] = "Choose a question type."
        return errors

    if f["type"] in ("mcq", "multi_select"):
        if not all(f["opts"]):
            errors["options"] = "All 4 options are required."
        valid = [c for c in f["correct"] if c in ("0", "1", "2", "3")]
        if f["type"] == "mcq" and len(valid) != 1:
            errors["correct"] = "Choose exactly one correct option."
        if f["type"] == "multi_select" and len(valid) < 1:
            errors["correct"] = "Choose at least one correct option."
    elif f["type"] == "true_false":
        if f["tf"] not in ("true", "false"):
            errors["correct"] = "Choose the correct value (True or False)."
    else:  # matching
        used = [i for i in range(MAX_PAIRS) if f["left"][i] or f["right"][i]]
        if any(not (f["left"][i] and f["right"][i]) for i in used):
            errors["pairs"] = "Every pair needs both a left and a right item."
        elif not (MIN_PAIRS <= len(used) <= MAX_PAIRS):
            errors["pairs"] = f"Matching needs {MIN_PAIRS} to {MAX_PAIRS} pairs."
    return errors


def apply_form(q, f):
    """Copy a validated form dict into a Question (replaces its options)."""
    q.question_text, q.type, q.topic = f["question_text"], f["type"], f["topic"]
    q.difficulty, q.explanation = f["difficulty"], f["explanation"] or None
    q.options.clear()
    if f["type"] in ("mcq", "multi_select"):
        for i, text in enumerate(f["opts"]):
            q.options.append(QuestionOption(option_text=text,
                                            is_correct=str(i) in f["correct"]))
    elif f["type"] == "true_false":
        for text in ("True", "False"):
            q.options.append(QuestionOption(
                option_text=text, is_correct=(text.lower() == f["tf"])))
    else:
        for l, r in zip(f["left"], f["right"]):
            if l and r:
                q.options.append(QuestionOption(option_text=l, match_text=r,
                                                is_correct=True))
        for extra in f["extra"]:
            if extra:   # wrong answer on the right side, no left item
                q.options.append(QuestionOption(option_text="", match_text=extra,
                                                is_correct=False))
    q.marks = q.calculate_marks()


def get_own_question(question_id):
    q = db.session.get(Question, question_id)
    if q is None or q.instructor_id != current_user.id:
        abort(404)
    return q


# ---------- routes ----------

@questions_bp.route("/")
@role_required("instructor")
def question_bank():
    q = request.args.get("q", "").strip()
    topic = request.args.get("topic", "").strip()
    qtype = request.args.get("type", "").strip()
    difficulty = request.args.get("difficulty", "").strip()

    query = Question.query.filter_by(instructor_id=current_user.id)
    if q:
        query = query.filter(Question.question_text.ilike(f"%{q}%"))
    if topic:
        query = query.filter(Question.topic.ilike(f"%{topic}%"))
    if qtype in TYPES:
        query = query.filter_by(type=qtype)
    if difficulty in DIFFICULTIES:
        query = query.filter_by(difficulty=difficulty)
    questions = query.order_by(Question.id.desc()).all()

    usage = dict(
        db.session.query(QuizQuestion.question_id,
                         func.count(func.distinct(QuizQuestion.quiz_id)))
        .filter(QuizQuestion.question_id.in_([x.id for x in questions]))
        .group_by(QuizQuestion.question_id).all()
    ) if questions else {}

    return render_template(
        "questions/question_bank.html", questions=questions, usage=usage,
        filters={"q": q, "topic": topic, "type": qtype,
                 "difficulty": difficulty})

@questions_bp.route("/new", methods=["GET", "POST"])
@role_required("instructor")
def create_question():
    if request.method == "POST":
        f = form_from_request(request.form)
        errors = validate(f)
        if not errors:
            q = Question(instructor_id=current_user.id)
            apply_form(q, f)
            db.session.add(q)
            db.session.commit()
            flash("Question saved.", "success")
            return redirect(url_for("questions.question_bank"))
        return render_template("questions/question_form.html", f=f,
                               errors=errors, editing=False)
    return render_template("questions/question_form.html", f=blank_form(),
                           errors={}, editing=False)


@questions_bp.route("/<int:question_id>/edit", methods=["GET", "POST"])
@role_required("instructor")
def edit_question(question_id):
    q = get_own_question(question_id)
    if not q.is_editable():
        return redirect(url_for("questions.locked_question", question_id=q.id))
    
    if request.method == "POST":
        f = form_from_request(request.form)
        errors = validate(f)
        if not errors:
            apply_form(q, f)
            db.session.commit()
            flash("Question updated.", "success")
            return redirect(url_for("questions.question_bank"))
        return render_template("questions/question_form.html", f=f,
                               errors=errors, editing=True, q=q)
    return render_template("questions/question_form.html",
                           f=form_from_question(q), errors={},
                           editing=True, q=q)


@questions_bp.route("/<int:question_id>/delete", methods=["POST"])
@role_required("instructor")
def delete_question(question_id):
    q = get_own_question(question_id)
    if not q.is_editable():
        flash("This question is locked and can't be deleted.", "error")
    else:
        db.session.delete(q)
        db.session.commit()
        flash("Question deleted.", "success")
    return redirect(url_for("questions.question_bank"))

@questions_bp.route("/<int:question_id>/locked")
@role_required("instructor")
def locked_question(question_id):
    q = get_own_question(question_id)
    if q.is_editable():
        return redirect(url_for("questions.edit_question", question_id=q.id))
    affected = GradingService.affected_attempts(q)
    students = len({a.student_id for a in affected})
    return render_template("questions/locked_question.html", q=q,
                           students=students)


@questions_bp.route("/<int:question_id>/duplicate", methods=["POST"])
@role_required("instructor")
def duplicate_question(question_id):
    q = get_own_question(question_id)
    copy = q.duplicate()
    db.session.add(copy)
    db.session.commit()
    flash("Copy created. You can edit it now.", "success")
    return redirect(url_for("questions.edit_question", question_id=copy.id))


@questions_bp.route("/<int:question_id>/correct-key", methods=["GET", "POST"])
@role_required("instructor")
def correct_answer_key(question_id):
    q = get_own_question(question_id)
    if q.type == "matching":
        flash("Answer-key correction is not available for matching questions.",
              "error")
        return redirect(url_for("questions.locked_question", question_id=q.id))
    affected = GradingService.affected_attempts(q)
    students = len({a.student_id for a in affected})

    if request.method == "POST":
        correct = request.form.getlist("correct")
        valid = [c for c in correct if c.isdigit() and int(c) < len(q.options)]
        if q.type in ("mcq", "true_false") and len(valid) != 1:
            flash("Choose exactly one correct option.", "error")
        elif q.type == "multi_select" and len(valid) < 1:
            flash("Choose at least one correct option.", "error")
        else:
            for i, o in enumerate(q.options):
                o.is_correct = str(i) in valid
            db.session.commit()
            n = GradingService.regrade_question(q)
            flash(f"Answer key corrected. {n} attempt(s) regraded.", "success")
            return redirect(url_for("questions.question_bank"))
    return render_template("questions/correct_key.html", q=q,
                           students=students)