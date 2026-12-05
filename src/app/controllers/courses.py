"""
CONTROLLER: courses, join/drop, enrolled students (FR-05, FR-06)
Owner: Noureen
Every route in this file starts with /courses
"""

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort,
)
from flask_login import current_user

from app.extensions import db, role_required
from app.models.attempt import Attempt
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.quiz import Quiz

courses_bp = Blueprint("courses", __name__, url_prefix="/courses")


def _in_progress_attempt(student_id, course_id):
    """An attempt the student started but did not submit, in this course."""
    return (
        Attempt.query.join(Quiz, Attempt.quiz_id == Quiz.id)
        .filter(
            Attempt.student_id == student_id,
            Quiz.course_id == course_id,
            Attempt.status == "in_progress",
        )
        .first()
    )


def _own_course(course_id):
    """The course, only if it is assigned to the logged-in instructor."""
    course = db.session.get(Course, course_id)
    if course is None or course.is_archived:
        abort(404)
    if course.instructor_id != current_user.id:
        abort(403)
    return course


@courses_bp.route("/")
@role_required("student", "instructor")
def my_courses():
    if current_user.role == "student":
        courses = (
            Course.query.join(Enrollment, Enrollment.course_id == Course.id)
            .filter(
                Enrollment.student_id == current_user.id,
                Enrollment.status == "active",
                Course.is_archived.is_(False),
            )
            .order_by(Course.course_code)
            .all()
        )
    else:
        courses = (
            Course.query.filter_by(instructor_id=current_user.id, is_archived=False)
            .order_by(Course.course_code)
            .all()
        )
    return render_template("courses/my_courses.html", courses=courses)


# FR-06: join a course with its join code
@courses_bp.route("/join", methods=["POST"])
@role_required("student")
def join_course():
    code = request.form.get("join_code", "").strip().upper()
    course = None
    if code:
        course = Course.query.filter_by(join_code=code, is_archived=False).first()

    if course is None:
        flash("Invalid join code.", "error")
        return redirect(url_for("courses.my_courses"))

    enrollment = Enrollment.query.filter_by(
        student_id=current_user.id, course_id=course.id
    ).first()

    if enrollment and enrollment.is_active():
        flash(f"You are already enrolled in {course.title}.", "error")
    elif enrollment:
        enrollment.reactivate()          # the student dropped before
        db.session.commit()
        flash(f"You joined {course.title}.", "success")
    else:
        db.session.add(Enrollment(student_id=current_user.id, course_id=course.id))
        db.session.commit()
        flash(f"You joined {course.title}.", "success")

    return redirect(url_for("courses.my_courses"))


# FR-06: drop a course (past results are kept)
@courses_bp.route("/<int:course_id>/drop", methods=["POST"])
@role_required("student")
def drop_course(course_id):
    enrollment = Enrollment.query.filter_by(
        student_id=current_user.id, course_id=course_id, status="active"
    ).first()

    if enrollment is None:
        flash("You are not enrolled in this course.", "error")
    elif _in_progress_attempt(current_user.id, course_id):
        flash("You cannot drop this course while a quiz attempt is in progress.", "error")
    else:
        enrollment.mark_dropped()
        db.session.commit()
        flash("You dropped the course. Your past results are kept.", "success")

    return redirect(url_for("courses.my_courses"))


# FR-06: the instructor generates a new join code (the old one stops working)
@courses_bp.route("/<int:course_id>/regenerate-code", methods=["POST"])
@role_required("instructor")
def regenerate_join_code(course_id):
    course = _own_course(course_id)
    course.generate_join_code()
    db.session.commit()
    flash(f"New join code for {course.course_code}: {course.join_code}", "success")
    return redirect(url_for("courses.my_courses"))


# FR-06: the instructor views the enrolled students
@courses_bp.route("/<int:course_id>/students")
@role_required("instructor")
def list_students(course_id):
    course = _own_course(course_id)
    enrollments = (
        Enrollment.query.filter_by(course_id=course.id, status="active")
        .order_by(Enrollment.enrolled_at)
        .all()
    )
    return render_template(
        "courses/students.html", course=course, enrollments=enrollments
    )


# FR-06: the instructor removes a student
@courses_bp.route("/<int:course_id>/students/<int:student_id>/remove", methods=["POST"])
@role_required("instructor")
def remove_student(course_id, student_id):
    course = _own_course(course_id)
    enrollment = Enrollment.query.filter_by(
        course_id=course.id, student_id=student_id, status="active"
    ).first()

    if enrollment is None:
        flash("This student is not enrolled in the course.", "error")
    else:
        enrollment.mark_dropped()
        db.session.commit()
        flash("The student was removed from the course.", "success")

    return redirect(url_for("courses.list_students", course_id=course.id))