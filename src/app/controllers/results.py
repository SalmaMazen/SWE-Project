from flask import Blueprint, render_template, redirect, url_for
from app.extensions import role_required
from app.controllers.attempts import get_own_attempt
from app.models.attempt import utc_now
from app.models.question import Question
from app.services.grading_service import GradingService

results_bp = Blueprint("results", __name__, url_prefix="/results")

def is_blank(selected):
    return selected in (None, [], {}, "")


def describe_answer(question, selected):
    if is_blank(selected):
        return "Not answered"
    by_id = {o.id: o for o in question.options}

    if question.type in ("mcq", "true_false"):
        if isinstance(selected, bool):                
            return "True" if selected else "False"
        option = by_id.get(int(selected))
        return option.option_text if option else "?"

    if question.type == "multi_select":
        return ", ".join(by_id[int(i)].option_text for i in selected if int(i) in by_id)

    if question.type == "matching":
        parts = []
        for left in GradingService._pairs(question):
            chosen_id = selected.get(str(left.id))     
            chosen = by_id.get(int(chosen_id)) if chosen_id else None
            parts.append(f"{left.option_text} → {chosen.match_text if chosen else 'not matched'}")
        return "; ".join(parts)

    return "?"


def correct_answer(question):
    if question.type == "matching":
        return "; ".join(f"{o.option_text} → {o.match_text}"
                         for o in GradingService._pairs(question))
    return ", ".join(o.option_text for o in question.options if o.is_correct)


def build_rows(attempt):
    found = Question.query.filter(Question.id.in_(attempt.question_order)).all()
    by_id = {q.id: q for q in found}
    answers = {a.question_id: a for a in attempt.answers}

    rows = []
    for number, qid in enumerate(attempt.question_order, start=1):
        question = by_id.get(qid)
        if question is None:
            continue
        answer = answers.get(qid)
        selected = answer.selected_answer if answer else None
        earned = answer.marks_earned if answer else 0
        maximum = GradingService.max_marks(question)

        if is_blank(selected):
            status = "unanswered"
        elif earned == maximum:
            status = "correct"
        elif earned > 0:
            status = "partial"        
        else:
            status = "incorrect"

        rows.append({
            "number": number,
            "question": question,
            "status": status,
            "earned": earned,
            "maximum": maximum,
            "regraded": bool(answer and answer.regraded),
            "your_answer": describe_answer(question, selected),
            "correct_answer": correct_answer(question),
        })
    return rows


@results_bp.route("/<int:attempt_id>")
@role_required("student")
def show_results(attempt_id):
    attempt = get_own_attempt(attempt_id)

    if attempt.status == "in_progress":
        return redirect(url_for("attempts.show_attempt", attempt_id=attempt.id))

    quiz = attempt.quiz

    released = quiz.feedback_timing == "immediate" or utc_now() >= quiz.closing_time

    rows = build_rows(attempt) if released else []
    total = sum(row["maximum"] for row in rows)

    return render_template(
        "results/results.html",
        attempt=attempt,
        quiz=quiz,
        released=released,
        total=total,
        rows=rows,
        mode=quiz.feedback_mode,
    )