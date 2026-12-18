
"""
CONTROLLER: register, login, logout, profile
Owner: Noureen
Every route in this file starts with /auth
Its views go in src/app/templates/auth/
"""

import re
from datetime import timedelta

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
)

from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user,
)

from app.extensions import db
from app.models.users import Admin, Instructor, Student


# Create the authentication Blueprint
auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _find_user(email):
    """Look for the email in the three user tables."""

    for model in (Student, Instructor, Admin):
        user = model.query.filter_by(email=email).first()

        if user:
            return user

    return None


def _email_exists(email):
    """Check if an email is already registered by any user."""

    return (
        Admin.query.filter_by(email=email).first()
        or Instructor.query.filter_by(email=email).first()
        or Student.query.filter_by(email=email).first()
    )


def _home_for(user):
    if isinstance(user, Student):
        return url_for("dashboard.show_dashboard")
    if isinstance(user, Admin):
        return url_for("admin.list_courses")
    return url_for("courses.my_courses")


# FR-01: Student Registration

@auth_bp.route("/register", methods=["GET", "POST"])
def register():

    # If the user is already logged in, redirect them
    if current_user.is_authenticated:
        return redirect(_home_for(current_user))

    # Display the registration form
    if request.method == "GET":
        return render_template("auth/register.html", errors={})

    # Get data from the form
    name = request.form.get("full_name", "").strip()
    university_id = request.form.get("university_id", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    errors = {}

    # Validate full name
    if not name:
        errors["full_name"] = "Please enter your full name."

    # Validate university ID
    if not university_id:
        errors["university_id"] = "Please enter your university ID."

    elif Student.query.filter_by(university_id=university_id).first():
        errors["university_id"] = "This university ID is already registered."

    # Validate email
    if not email:
        errors["email"] = "Please enter your university email."

    elif not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        errors["email"] = "Please enter a valid email address."

    elif _email_exists(email):
        errors["email"] = "This email is already registered."

    # Validate password
    if not password:
        errors["password"] = "Please enter a password."

    elif (
        len(password) < 8
        or not re.search(r"[A-Za-z]", password)
        or not re.search(r"[0-9]", password)
    ):
        errors["password"] = (
            "Password must be at least 8 characters "
            "and contain both letters and numbers."
        )

    # Validate confirm password
    if not confirm_password:
        errors["confirm_password"] = "Please confirm your password."

    elif password != confirm_password:
        errors["confirm_password"] = "Passwords do not match."

    # If there are errors, show them beside their fields
    if errors:
        return render_template(
            "auth/register.html",
            errors=errors,
            name=name,
            university_id=university_id,
            email=email,
        )

    # Create the new student
    new_student = Student(
        name=name,
        university_id=university_id,
        email=email,
    )

    # Store the hashed password, not the original password
    new_student.set_password(password)

    db.session.add(new_student)
    db.session.commit()

    flash(
        "Your account has been created successfully. Please log in.",
        "success",
    )

    return redirect(url_for("auth.login"))


# FR-02: Login

@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    # If the user is already logged in, redirect them
    if current_user.is_authenticated:
        return redirect(_home_for(current_user))

    error = None

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"

        # Find the user
        user = _find_user(email)

        # Check credentials
        if user is None or not user.check_password(password):
            error = "Invalid email or password."

        # Check whether the account is active
        elif not user.is_active:
            error = "Your account is deactivated. Please contact the admin."

        else:
            # Log in the user and optionally remember them for 14 days
            login_user(
                user,
                remember=remember,
                duration=timedelta(days=14),
            )

            # An instructor created by the admin still has the temporary
            # password, so the first thing they see is the change page (FR-04)
            if getattr(user, "must_change_password", False):
                flash(
                    "Your account was created with a temporary password. "
                    "Please choose a new password to continue.",
                    "error",
                )
                return redirect(url_for("auth.change_password"))

            return redirect(_home_for(user))

    return render_template("auth/login.html", error=error)


# FR-02: Logout

@auth_bp.route("/logout")
@login_required
def logout():

    # End the login session and clear the remember cookie
    logout_user()

    flash("You have been logged out successfully.", "success")

    return redirect(url_for("auth.login"))


# FR-04: The temporary password must be changed before anything else

@auth_bp.before_app_request
def force_password_change():

    # Only instructors have this flag; students and admins don't
    if not current_user.is_authenticated:
        return None

    if not getattr(current_user, "must_change_password", False):
        return None

    # The change page itself, logging out and the CSS/JS files stay open,
    # otherwise the user would be stuck in a redirect loop
    open_pages = {
        "auth.change_password",
        "auth.logout",
        "static",
    }

    if request.endpoint in open_pages:
        return None

    flash("Please change your temporary password before continuing.", "error")
    return redirect(url_for("auth.change_password"))


# FR-03: View the profile

@auth_bp.route("/profile")
@login_required
def profile():

    return render_template(
        "auth/profile.html",
        errors={},
        name=current_user.name,
        email=current_user.email,
    )


# FR-03: Edit the name and the email

@auth_bp.route("/profile/edit", methods=["POST"])
@login_required
def edit_profile():

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()

    errors = {}

    if not name:
        errors["name"] = "Please enter your name."

    if not email:
        errors["email"] = "Please enter your email."

    elif not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        errors["email"] = "Please enter a valid email address."

    else:
        # The new email must not belong to anybody else (FR-03)
        other = _email_exists(email)

        if other is not None and other.get_id() != current_user.get_id():
            errors["email"] = "This email is already registered."

    # Show the same page again with the errors beside their fields
    if errors:
        return render_template(
            "auth/profile.html",
            errors=errors,
            name=name,
            email=email,
        )

    current_user.name = name
    current_user.email = email
    db.session.commit()

    flash("Your profile was updated.", "success")

    return redirect(url_for("auth.profile"))


# FR-03: Change the password (the current password is required)

@auth_bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():

    errors = {}

    if request.method == "POST":

        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not current_password:
            errors["current_password"] = "Please enter your current password."

        elif not current_user.check_password(current_password):
            errors["current_password"] = "Your current password is incorrect."

        if not new_password:
            errors["new_password"] = "Please enter a new password."

        elif (
            len(new_password) < 8
            or not re.search(r"[A-Za-z]", new_password)
            or not re.search(r"[0-9]", new_password)
        ):
            errors["new_password"] = (
                "Password must be at least 8 characters "
                "and contain both letters and numbers."
            )

        if not confirm_password:
            errors["confirm_password"] = "Please confirm your new password."

        elif new_password != confirm_password:
            errors["confirm_password"] = "Passwords do not match."

        if not errors:
            current_user.set_password(new_password)

            # A temporary password is no longer temporary once it is changed
            if hasattr(current_user, "must_change_password"):
                current_user.must_change_password = False

            db.session.commit()

            flash("Your password was changed successfully.", "success")

            return redirect(_home_for(current_user))

    return render_template("auth/change_password.html", errors=errors)


# FR-02: Prevent cached pages after logout

@auth_bp.after_app_request
def no_cache_for_logged_in_pages(response):

    # Prevent the browser from showing old protected pages
    # when the user presses the back button after logout.
    if current_user.is_authenticated:
        response.headers["Cache-Control"] = "no-store"

    return response