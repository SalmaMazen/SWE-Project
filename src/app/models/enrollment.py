
from datetime import datetime, timezone

from app.extensions import db

def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Enrollment(db.Model):
    __tablename__ = "enrollments"

    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id"),
        nullable=False
    )

    course_id = db.Column(
        db.Integer,
        db.ForeignKey("courses.id"),
        nullable=False
    )

    enrolled_at = db.Column(
    db.DateTime,
    default=utc_now,
    nullable=False
)

    __table_args__ = (
        db.UniqueConstraint(
            "student_id",
            "course_id",
            name="unique_student_course"
        ),
    )

    student = db.relationship("Student", backref="enrollments")
    course = db.relationship("Course", backref="enrollments")

    def __repr__(self):
        return f"<Enrollment student={self.student_id} course={self.course_id}>"