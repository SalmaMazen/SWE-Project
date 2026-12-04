"""
Shared tools (extensions) the whole app uses.

They are created here WITHOUT an app, and connected to the app later
inside create_app(). This avoids "circular imports" (two files that
import each other and crash).
"""
from functools import wraps

from flask import abort, redirect, url_for
from flask_login import LoginManager, current_user
from flask_sqlalchemy import SQLAlchemy

# db is how every Model talks to the database (db.Model, db.Column, db.session ...)
db = SQLAlchemy()

# login_manager handles logging in/out and gives us current_user
login_manager = LoginManager()

# If someone who isn't logged in opens a protected page, send them here.
# "auth.login" = the login() function in the auth controller (Noureen's area).
login_manager.login_view = "auth.login"


@login_manager.user_loader
def load_user(user_id):
    from app.models.users import Admin, Instructor, Student

    models = {
        "admin": Admin,
        "instructor": Instructor,
        "student": Student,
    }

    try:
        user_type, actual_id = user_id.split("-", 1)
        model = models[user_type]
        user = db.session.get(model, int(actual_id))
    except (ValueError, KeyError):
        return None

    # A deactivated account is logged out on its next request (FR-04)
    if user is None or not user.is_active:
        return None
    return user


def role_required(*roles):
    """Only the given roles may open the page (NFR-03).

    Logged out            -> redirect to the login page.
    Logged in, wrong role -> 403 Forbidden.
    """
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("auth.login"))
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator