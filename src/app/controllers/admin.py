"""
CONTROLLER: admin pages (FR-05 courses, FR-04 users later)
Owner: Noureen
Every route in this file starts with /admin
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash

from app.extensions import db, role_required
from app.models.course import Course
from app.models.users import Instructor

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/courses")
@role_required("admin")
def list_courses():
    courses = Course.query.order_by(Course.is_archived, Course.course_code).all()
    instructors = (
        Instructor.query.filter_by(account_status="active")
        .order_by(Instructor.name)
        .all()
    )
    return render_template(
        "admin/courses.html", courses=courses, instructors=instructors
    )


@admin_bp.route("/courses/create", methods=["POST"])
@role_required("admin")
def create_course():
    code = request.form.get("course_code", "").strip().upper()
    title = request.form.get("title", "").strip()
    semester = request.form.get("semester", "").strip()
    tag = request.form.get("tag", "").strip() or None
    instructor = db.session.get(Instructor, request.form.get("instructor_id", type=int))

    if not code or not title or not semester or instructor is None:
        flash("Course code, title, semester and instructor are required.", "error")
    elif Course.query.filter_by(course_code=code, semester=semester).first():
        flash(f"{code} already exists in {semester}.", "error")
    else:
        db.session.add(
            Course(
                course_code=code,
                title=title,
                semester=semester,
                tag=tag,
                instructor_id=instructor.id,
                join_code=Course.new_join_code(),
            )
        )
        db.session.commit()
        flash(f"Course {code} was created.", "success")

    return redirect(url_for("admin.list_courses"))


@admin_bp.route("/courses/<int:course_id>/reassign", methods=["POST"])
@role_required("admin")
def reassign_course(course_id):
    course = db.get_or_404(Course, course_id)
    instructor = db.session.get(Instructor, request.form.get("instructor_id", type=int))

    if course.is_archived:
        flash("An archived course is read-only.", "error")
    elif instructor is None:
        flash("Please choose an instructor.", "error")
    else:
        course.assign_instructor(instructor)   # quizzes stay with the course
        db.session.commit()
        flash(f"{course.course_code} now belongs to {instructor.name}.", "success")

    return redirect(url_for("admin.list_courses"))


@admin_bp.route("/courses/<int:course_id>/archive", methods=["POST"])
@role_required("admin")
def archive_course(course_id):
    course = db.get_or_404(Course, course_id)
    course.archive()                            # nothing is deleted
    db.session.commit()
    flash(f"{course.course_code} was archived.", "success")
    return redirect(url_for("admin.list_courses"))