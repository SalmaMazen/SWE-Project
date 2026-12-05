from flask import Blueprint, render_template, redirect, url_for
from app.extensions import role_required
from app.controllers.attempts import get_own_attempt
from app.models.attempt import utc_now
from app.models.question import Question
from app.services.grading_service import GradingService

results_bp = Blueprint("results", __name__, url_prefix="/results")


@results_bp.route("/<int:attempt_id>")
@role_required("student")
def show_results(attempt_id):
    attempt = get_own_attempt(attempt_id)

    if attempt.status == "in_progress":
        return redirect(url_for("attempts.show_attempt", attempt_id=attempt.id))

    quiz = attempt.quiz

    released = quiz.feedback_timing == "immediate" or utc_now() >= quiz.closing_time

    questions = Question.query.filter(Question.id.in_(attempt.question_order)).all()
    total = sum(GradingService.max_marks(q) for q in questions)

    return render_template(
        "results/results.html",
        attempt=attempt,
        quiz=quiz,
        released=released,
        total=total,
    )