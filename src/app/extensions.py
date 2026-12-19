from functools import wraps

from flask import abort, redirect, url_for
from flask_login import LoginManager, current_user
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

login_manager = LoginManager()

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

    if user is None or not user.is_active:
        return None
    return user


def role_required(*roles):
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