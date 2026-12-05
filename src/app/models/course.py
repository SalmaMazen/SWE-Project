
from datetime import datetime, timezone

from app.extensions import db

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

    def __repr__(self):
        return f"<Course {self.course_code}>"