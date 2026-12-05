from flask import Blueprint, render_template
from flask_login import current_user
from app.extensions import db, role_required 
from app.models.attempt import Attempt, utc_now
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.quiz import Quiz
from app.services.grading_service import GradingService

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


@dashboard_bp.route("/")
@role_required("student")
def show_dashboard():
    now = utc_now()

    attempts = {a.quiz_id: a for a in
                Attempt.query.filter_by(student_id=current_user.id).all()}

    active_ids = [e.course_id for e in
                  Enrollment.query.filter_by(student_id=current_user.id,
                                             status="active").all()]

    quizzes = (Quiz.query
               .filter(Quiz.status == "published",
                       db.or_(Quiz.course_id.in_(active_ids),    
                              Quiz.id.in_(list(attempts))))      
               .order_by(Quiz.opening_time)
               .all())

    courses = {c.id: c for c in
               Course.query.filter(Course.id.in_({q.course_id for q in quizzes}),
                                   Course.is_archived.is_(False)).all()}
    quizzes = [q for q in quizzes if q.course_id in courses]

    groups = {"upcoming": [], "open": [], "completed": [], "missed": []}
    for quiz in quizzes:
        attempt = attempts.get(quiz.id)

        if attempt and attempt.status == "in_progress" and attempt.is_expired():
            attempt.submit(auto=True)
            GradingService.grade_attempt(attempt)

        item = {"quiz": quiz, "course": courses[quiz.course_id], "attempt": attempt}

        if attempt and attempt.status == "in_progress":
            groups["open"].append(item)        
        elif attempt:
            item["released"] = (quiz.feedback_timing == "immediate"
                                or now >= quiz.closing_time)
            groups["completed"].append(item)
        elif now < quiz.opening_time:
            groups["upcoming"].append(item)
        elif now < quiz.closing_time:
            groups["open"].append(item)        
        else:
            groups["missed"].append(item)    

    return render_template("dashboard/dashboard.html", groups=groups)