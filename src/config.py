"""
App settings in one place.
create_app() in app/__init__.py loads the Config class from here.
"""
import os
from dotenv import load_dotenv

# Read the .env file (if there is one) so its values appear in os.environ
load_dotenv()


class Config:
    # Flask uses this to sign the login cookie. Must be secret in real use.
    # os.environ.get("NAME", default) = use the .env value, or the default if missing
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")

    # Where the database is: a SQLite file called quiz.db
    # (Flask keeps it inside an "instance" folder)
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///quiz.db")

    # Turns off a feature we don't use (saves memory, removes a warning)
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # "Remember me" keeps the user logged in for 14 days (from our SRS)
    REMEMBER_COOKIE_DURATION = 60 * 60 * 24 * 14   # in seconds


class TestConfig(Config):
    """Settings used only when the unit tests run."""
    TESTING = True
    # A temporary database in memory, so tests never touch the real data
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"