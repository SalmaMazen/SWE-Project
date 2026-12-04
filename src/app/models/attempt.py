from datetime import datetime, timedelta, timezone
from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Attempt(db.Model):
    __tablename__ = "attempts"
    __table_args__ = (
        db.UniqueConstraint("student_id", "quiz_id", name="uq_attempt_student_quiz"),
    )
    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.id"), nullable=False)

    started_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    deadline = db.Column(db.DateTime, nullable=False)
    submitted_at = db.Column(db.DateTime, nullable=True)   

    status = db.Column(db.String(20), nullable=False, default="in_progress")

    score = db.Column(db.Float, nullable=True)
    percentage = db.Column(db.Float, nullable=True)
    passed = db.Column(db.Boolean, nullable=True)

    question_order = db.Column(db.JSON, nullable=False, default=list)

    answers = db.relationship(
        "Answer", back_populates="attempt", cascade="all, delete-orphan" #deleting an attempt deletes its answers too (composition)
    )

    quiz = db.relationship("Quiz")        
    student = db.relationship("Student")  

    def remaining_seconds(self):
        left = (self.deadline - utc_now()).total_seconds()
        return max(0, int(left))

    def is_expired(self):
        return utc_now() >= self.deadline

    def save_answer(self, question_id, selected):
        answer = Answer.query.filter_by(attempt_id=self.id, question_id=question_id).first()
        if answer is None:
            answer = Answer(attempt_id=self.id, question_id=question_id)
            db.session.add(answer)
        answer.selected_answer = selected
        answer.saved_at = utc_now()
        return answer

    def submit(self, auto=False):
        self.status = "auto_submitted" if auto else "submitted"
        self.submitted_at = utc_now()

    @staticmethod
    def make_deadline(started_at, time_limit_minutes, closes_at):
        return min(started_at + timedelta(minutes=time_limit_minutes), closes_at)

    def __repr__(self):
        return f"<Attempt {self.id} student={self.student_id} quiz={self.quiz_id} {self.status}>" # eg. <Attempt 3 student=5 quiz=2 in_progress>

    


class Answer(db.Model):
    __tablename__ = "answers"

    __table_args__ = (
        db.UniqueConstraint("attempt_id", "question_id", name="uq_answer_attempt_question"),
    )

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(
        db.Integer, db.ForeignKey("attempts.id", ondelete="CASCADE"), nullable=False
    )
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False)


    selected_answer = db.Column(db.JSON, nullable=True)

    marks_earned = db.Column(db.Float, nullable=False, default=0)   
    regraded = db.Column(db.Boolean, nullable=False, default=False)  
    saved_at = db.Column(db.DateTime, nullable=False, default=utc_now)  

    attempt = db.relationship("Attempt", back_populates="answers")
    question = db.relationship("Question")   # Nancy's Question model

    def is_answered(self):
        return self.selected_answer not in (None, [], {}, "")

    def __repr__(self):
        return f"<Answer attempt={self.attempt_id} question={self.question_id}>"