
from datetime import datetime, timezone
import secrets
import string

from app.extensions import db
from app.models.users import Instructor


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    course_code = db.Column(db.String(30), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    semester = db.Column(db.String(30), nullable=False)
    tag = db.Column(db.String(50), nullable=True)

    instructor_id = db.Column(
        db.Integer,
        db.ForeignKey("instructors.id"),
        nullable=False
    )

    join_code = db.Column(db.String(20), unique=True, nullable=False)
    is_archived = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(
        db.DateTime,
        default=utc_now,
        nullable=False
    )

    instructor = db.relationship("Instructor", backref="courses")

    @staticmethod
    def new_join_code():
        """Generate a unique 8-character join code."""
        characters = string.ascii_uppercase + string.digits

        while True:
            code = "".join(
                secrets.choice(characters) for _ in range(8)
            )

            exists = Course.query.filter_by(join_code=code).first()
            if not exists:
                return code

    def generate_join_code(self):
        """Generate and assign a new join code to this course."""
        self.join_code = Course.new_join_code()
        return self.join_code

    def assign_instructor(self, instructor):
        """Assign an existing instructor to this course."""
        if isinstance(instructor, int):
            instructor = db.session.get(Instructor, instructor)

        if instructor is None:
            raise ValueError("Instructor does not exist.")

        if not isinstance(instructor, Instructor):
            raise TypeError("Expected an Instructor object or instructor ID.")

        self.instructor = instructor
        return self

    def archive(self):
        """Archive the course instead of deleting it."""
        self.is_archived = True
        return self

    def __repr__(self):
        return f"<Course {self.course_code}>"
