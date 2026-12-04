#the model imports are inside each function because Quiz can't be
#switched on until course.py is merged. Once Quiz and Attempt are switched on in
#models/__init__.py, move all imports to the top and delete the ones inside functions.

import random
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, abort
from flask_login import current_user
from app.extensions import db, role_required

attempts_bp = Blueprint("attempts", __name__, url_prefix="/attempts")



def get_own_attempt(attempt_id):
    from app.models.attempt import Attempt
    attempt = db.session.get(Attempt, attempt_id)
    if attempt is None:
        abort(404)
    if attempt.student_id != current_user.id:
        abort(403)
    return attempt


@attempts_bp.route("/start/<int:quiz_id>", methods=["POST"])
@role_required("student")
def start_attempt(quiz_id):
    from app.models.attempt import Attempt, utc_now
    from app.models.quiz import Quiz, QuizQuestion

    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None or quiz.status != "published":
        abort(404)

    existing = Attempt.query.filter_by(student_id=current_user.id, quiz_id=quiz.id).first()
    if existing:
        if existing.status == "in_progress":
            return redirect(url_for("attempts.show_attempt", attempt_id=existing.id))
        flash("You have already taken this quiz.", "error")
        return redirect(url_for("dashboard.show_dashboard"))

    now = utc_now()
    if not (quiz.opening_time <= now < quiz.closing_time):
        flash("This quiz is not open.", "error")
        return redirect(url_for("dashboard.show_dashboard"))

    # when Noureen's Enrollment model is merged: check the student is
    # enrolled in quiz.course_id with status "active", otherwise abort(403).

    links = QuizQuestion.query.filter_by(quiz_id=quiz.id).order_by(QuizQuestion.position).all()
    question_ids = [link.question_id for link in links]
    if quiz.shuffle_questions:
        random.shuffle(question_ids)

    attempt = Attempt(
        student_id=current_user.id,
        quiz_id=quiz.id,
        started_at=now,
        deadline=Attempt.make_deadline(now, quiz.time_limit_minutes, quiz.closing_time),
        question_order=question_ids,   # saved, so a refresh shows the same order
    )
    db.session.add(attempt)
    db.session.commit()
    return redirect(url_for("attempts.show_attempt", attempt_id=attempt.id))


@attempts_bp.route("/<int:attempt_id>")
@role_required("student")
def show_attempt(attempt_id):
    from app.models.question import Question
    from app.services.grading_service import GradingService

    attempt = get_own_attempt(attempt_id)

    if attempt.status != "in_progress":
        return redirect(url_for("results.show_results", attempt_id=attempt.id))

    if attempt.is_expired():
        attempt.submit(auto=True)
        GradingService.grade_attempt(attempt)
        return redirect(url_for("results.show_results", attempt_id=attempt.id))

    found = Question.query.filter(Question.id.in_(attempt.question_order)).all()
    by_id = {q.id: q for q in found}
    questions = [by_id[qid] for qid in attempt.question_order if qid in by_id]

    options = {}
    for q in questions:
        opts = list(q.options)
        if attempt.quiz.shuffle_options and q.type in ("mcq", "multi_select", "matching"):
            random.Random(f"{attempt.id}-{q.id}").shuffle(opts)
        options[q.id] = opts

    saved = {a.question_id: a.selected_answer for a in attempt.answers}

    return render_template(
        "attempts/take_quiz.html",
        attempt=attempt,
        quiz=attempt.quiz,
        questions=questions,
        options=options,
        saved=saved,
        remaining=attempt.remaining_seconds(),   
    )


@attempts_bp.route("/<int:attempt_id>/autosave", methods=["POST"])
@role_required("student")
def autosave_answer(attempt_id):
    attempt = get_own_attempt(attempt_id)

    if attempt.status != "in_progress":
        return jsonify(saved=False, error="This attempt was already submitted."), 409
    if attempt.is_expired():
        return jsonify(saved=False, error="The deadline has passed."), 403

    data = request.get_json(silent=True) or {}
    question_id = data.get("question_id")
    if question_id not in attempt.question_order:
        return jsonify(saved=False, error="This question isn't in your quiz."), 400

    attempt.save_answer(question_id, data.get("selected"))
    db.session.commit()
    return jsonify(saved=True)


@attempts_bp.route("/<int:attempt_id>/submit", methods=["POST"])
@role_required("student")
def submit_attempt(attempt_id):
    from app.services.grading_service import GradingService

    attempt = get_own_attempt(attempt_id)

    if attempt.status == "in_progress":
        attempt.submit(auto=attempt.is_expired())
        GradingService.grade_attempt(attempt)   

    return redirect(url_for("results.show_results", attempt_id=attempt.id))