from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from app.extensions import db


def _now():
    return datetime.now(timezone.utc)


class PasswordMixin:
    """Shared password hashing (NFR-02): only the salted hash is stored."""

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Admin(PasswordMixin, UserMixin, db.Model):
    __tablename__ = "admins"
    role = "admin"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=_now, nullable=False)

    def get_id(self):
        return f"admin-{self.id}"


class Instructor(PasswordMixin, UserMixin, db.Model):
    __tablename__ = "instructors"
    role = "instructor"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    account_status = db.Column(db.String(15), default="active", nullable=False)
    must_change_password = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=_now, nullable=False)

    @property
    def is_active(self):
        return self.account_status == "active"

    def get_id(self):
        return f"instructor-{self.id}"


class Student(PasswordMixin, UserMixin, db.Model):
    __tablename__ = "students"
    role = "student"

    id = db.Column(db.Integer, primary_key=True)
    university_id = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    account_status = db.Column(db.String(15), default="active", nullable=False)
    created_at = db.Column(db.DateTime, default=_now, nullable=False)

    @property
    def is_active(self):
        return self.account_status == "active"

    def get_id(self):
        return f"student-{self.id}"