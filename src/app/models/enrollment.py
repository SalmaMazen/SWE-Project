from datetime import datetime, timezone

from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Enrollment(db.Model):
    __tablename__ = "enrollments"
    __table_args__ = (
        db.UniqueConstraint("student_id", "course_id", name="unique_student_course"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    status = db.Column(db.String(10), nullable=False, default="active")  # active / dropped
    enrolled_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    dropped_at = db.Column(db.DateTime, nullable=True)

    student = db.relationship("Student", backref="enrollments")
    course = db.relationship("Course", backref="enrollments")

    def is_active(self):
        return self.status == "active"

    def mark_dropped(self):
        """Drop or removal: the row stays so past results are kept (FR-06)."""
        self.status = "dropped"
        self.dropped_at = utc_now()

    def reactivate(self):
        """A student who dropped joins again."""
        self.status = "active"
        self.dropped_at = None
        self.enrolled_at = utc_now()

    def __repr__(self):
        return f"<Enrollment student={self.student_id} course={self.course_id} {self.status}>"