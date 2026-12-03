"""
Shared tools (extensions) the whole app uses.

They are created here WITHOUT an app, and connected to the app later
inside create_app(). This avoids "circular imports" (two files that
import each other and crash).
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

# db is how every Model talks to the database (db.Model, db.Column, db.session ...)
db = SQLAlchemy()

# login_manager handles logging in/out and gives us current_user
login_manager = LoginManager()

# If someone who isn't logged in opens a protected page, send them here.
# "auth.login" = the login() function in the auth controller (Noureen's area).
login_manager.login_view = "auth.login"


@login_manager.user_loader
def load_user(user_id):
    """
    Flask-Login calls this on every request to turn the user id saved in
    the login cookie back into a user object.

    PLACEHOLDER: Noureen replaces this once the Admin / Instructor / Student
    models exist. Returning None means "nobody is logged in".
    """
    return None