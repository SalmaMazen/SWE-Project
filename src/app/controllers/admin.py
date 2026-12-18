"""
CONTROLLER: admin pages (FR-05 courses, FR-04 users)
Owner: Noureen
Every route in this file starts with /admin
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
from sqlalchemy import or_

from app.extensions import db, role_required
from app.models.course import Course
from app.models.users import Admin, Instructor, Student

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

# The three user tables, so one page can list and search all of them (FR-04)
USER_MODELS = {
    "student": Student,
    "instructor": Instructor,
    "admin": Admin,
}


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


# FR-04: helpers

def _get_user(user_key):
    """Find one user from a key like "instructor-3".

    The key is the same id Flask-Login uses (see get_id() in models/users.py),
    so the links in the users table point straight at the right table and row.
    """

    try:
        user_type, actual_id = user_key.split("-", 1)
        model = USER_MODELS[user_type]
        user = db.session.get(model, int(actual_id))
    except (ValueError, KeyError):
        user = None

    if user is None:
        abort(404)

    return user


def _all_users(role="", search=""):
    """Every user, filtered by role and searched by name or email."""

    models = [USER_MODELS[role]] if role in USER_MODELS else list(USER_MODELS.values())
    users = []

    for model in models:
        query = model.query

        if search:
            pattern = f"%{search}%"
            query = query.filter(
                or_(model.name.ilike(pattern), model.email.ilike(pattern))
            )

        users.extend(query.all())

    users.sort(key=lambda u: (u.name.lower(), u.role))
    return users


def _email_taken(email, user=None):
    """True when another account already uses this email."""

    for model in USER_MODELS.values():
        found = model.query.filter_by(email=email).first()

        if found is not None and found.get_id() != (user.get_id() if user else None):
            return True

    return False


# FR-04: The users page, with the role filter and the search box

@admin_bp.route("/users")
@role_required("admin")
def list_users():
    role = request.args.get("role", "").strip()
    search = request.args.get("q", "").strip()

    return render_template(
        "admin/users.html",
        users=_all_users(role, search),
        role=role,
        search=search,
    )


# FR-04: Create an instructor with a temporary password

@admin_bp.route("/users/new", methods=["GET", "POST"])
@role_required("admin")
def create_instructor():
    errors = {}
    f = {"name": "", "email": ""}

    if request.method == "POST":
        f["name"] = request.form.get("name", "").strip()
        f["email"] = request.form.get("email", "").strip().lower()
        temporary_password = request.form.get("temporary_password", "")

        if not f["name"]:
            errors["name"] = "Please enter the instructor's name."

        if not f["email"]:
            errors["email"] = "Please enter the instructor's email."

        elif _email_taken(f["email"]):
            errors["email"] = "This email is already registered."

        if not temporary_password:
            errors["temporary_password"] = "Please give a temporary password."

        elif len(temporary_password) < 8:
            errors["temporary_password"] = (
                "The temporary password must be at least 8 characters."
            )

        if not errors:
            # must_change_password stays True, so the first login sends the
            # instructor to the change-password page (FR-04)
            instructor = Instructor(
                name=f["name"],
                email=f["email"],
                must_change_password=True,
            )
            instructor.set_password(temporary_password)

            db.session.add(instructor)
            db.session.commit()

            flash(
                f"Instructor account created for {instructor.name}. "
                "They must change the temporary password at first login.",
                "success",
            )

            return redirect(url_for("admin.list_users"))

    return render_template("admin/user_form.html", errors=errors, f=f, editing=False)


# FR-04: Edit a user's name, email or reset their password

@admin_bp.route("/users/<user_key>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_user(user_key):
    user = _get_user(user_key)
    errors = {}
    f = {"name": user.name, "email": user.email}

    if request.method == "POST":
        f["name"] = request.form.get("name", "").strip()
        f["email"] = request.form.get("email", "").strip().lower()
        temporary_password = request.form.get("temporary_password", "")

        if not f["name"]:
            errors["name"] = "Please enter the name."

        if not f["email"]:
            errors["email"] = "Please enter the email."

        elif _email_taken(f["email"], user):
            errors["email"] = "This email is already registered."

        if temporary_password and len(temporary_password) < 8:
            errors["temporary_password"] = (
                "The temporary password must be at least 8 characters."
            )

        if not errors:
            user.name = f["name"]
            user.email = f["email"]

            # Optional: give the account a new temporary password
            if temporary_password:
                user.set_password(temporary_password)

                if hasattr(user, "must_change_password"):
                    user.must_change_password = True

            db.session.commit()

            flash(f"{user.name}'s account was updated.", "success")

            return redirect(url_for("admin.list_users"))

    return render_template(
        "admin/user_form.html",
        errors=errors,
        f=f,
        editing=True,
        user=user,
    )


# FR-04: Deactivate an account (the data is kept, the user just can't log in)

@admin_bp.route("/users/<user_key>/deactivate", methods=["POST"])
@role_required("admin")
def deactivate_user(user_key):
    user = _get_user(user_key)

    if user.get_id() == current_user.get_id():
        flash("You can't deactivate your own account.", "error")

    elif not hasattr(user, "account_status"):
        flash("An admin account can't be deactivated.", "error")

    elif user.account_status != "active":
        flash(f"{user.name}'s account is already deactivated.", "info")

    else:
        user.account_status = "deactivated"
        db.session.commit()
        flash(f"{user.name}'s account was deactivated.", "success")

    return redirect(url_for("admin.list_users"))


# FR-04: Reactivate an account

@admin_bp.route("/users/<user_key>/reactivate", methods=["POST"])
@role_required("admin")
def reactivate_user(user_key):
    user = _get_user(user_key)

    if not hasattr(user, "account_status"):
        flash("This account can't be reactivated.", "error")

    elif user.account_status == "active":
        flash(f"{user.name}'s account is already active.", "info")

    else:
        user.account_status = "active"
        db.session.commit()
        flash(f"{user.name}'s account was reactivated.", "success")

    return redirect(url_for("admin.list_users"))