import csv
import io
import re
from flask import Blueprint, render_template, request, Response, abort
from app.extensions import db, role_required
from app.controllers.quizzes import get_own_quiz
from app.controllers.results import build_rows
from app.models.attempt import Attempt
from app.models.course import Course
from app.services.statistics_service import StatisticsService
stats_bp = Blueprint("stats", __name__, url_prefix="/stats")

@stats_bp.route("/quiz/<int:quiz_id>")
@role_required("instructor")
def quiz_stats(quiz_id):
    quiz = get_own_quiz(quiz_id)          
    sort = request.args.get("sort", "score")
    rows = StatisticsService.results_table(quiz)
    if sort == "name":
        rows.sort(key=lambda r: r["student"].name.lower())
    else:
        rows.sort(key=lambda r: r["percentage"], reverse=True)   

    return render_template(
        "stats/quiz_stats.html",
        quiz=quiz,
        summary=StatisticsService.summary(quiz),
        rows=rows,
        questions=StatisticsService.per_question(quiz),
        sort=sort,
    )


@stats_bp.route("/attempt/<int:attempt_id>")
@role_required("instructor")
def attempt_detail(attempt_id):
    """FR-20: clicking a student in the results table opens their attempt."""
    attempt = db.session.get(Attempt, attempt_id)
    if attempt is None or attempt.status == "in_progress":
        abort(404)
    get_own_quiz(attempt.quiz_id)          
    return render_template("stats/attempt_detail.html", attempt=attempt,
                           quiz=attempt.quiz, rows=build_rows(attempt))


@stats_bp.route("/quiz/<int:quiz_id>/export")
@role_required("instructor")
def export_csv(quiz_id):
    quiz = get_own_quiz(quiz_id)
    rows = StatisticsService.results_table(quiz)
    rows.sort(key=lambda r: r["student"].name.lower())

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Name", "University ID", "Email", "Score", "Total", "Percentage",
                     "Result", "Submitted at (UTC)", "Status"])
    for r in rows:
        s = r["student"]
        writer.writerow([
            s.name, s.university_id, s.email,
            f"{r['score']:g}", r["total"], f"{r['percentage']:g}",
            "Pass" if r["passed"] else "Fail",
            r["submitted_at"].strftime("%Y-%m-%d %H:%M") if r["submitted_at"] else "",
            r["status"],
        ])

    course = db.session.get(Course, quiz.course_id)
    name = re.sub(r"[^A-Za-z0-9]+", "_", f"{course.course_code}_{quiz.title}").strip("_")

    return Response(
        out.getvalue().encode("utf-8-sig"),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}_grades.csv"'},
    )