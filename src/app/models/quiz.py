from app.extensions import db
from app.models.question import Question


class Quiz(db.Model):
    __tablename__ = "quizzes"
    __table_args__ = (db.CheckConstraint("time_limit_minutes > 0",
                                         name="ck_quizzes_time_limit"),)

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"),
                          nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    instructions = db.Column(db.Text, nullable=True)
    time_limit_minutes = db.Column(db.Integer, nullable=False, default=60)
    opening_time = db.Column(db.DateTime, nullable=False)
    closing_time = db.Column(db.DateTime, nullable=False)
    passing_percentage = db.Column(db.Float, nullable=False, default=50.0)
    # 'immediate' or 'after_close'
    feedback_timing = db.Column(db.String(30), nullable=False, default="immediate")
    # 'score_only', 'correct_incorrect' or 'full'
    feedback_mode = db.Column(db.String(30), nullable=False, default="score_only")
    shuffle_questions = db.Column(db.Boolean, nullable=False, default=False)
    shuffle_options = db.Column(db.Boolean, nullable=False, default=False)
    status = db.Column(db.String(20), nullable=False, default="draft")  # draft / published

    quiz_questions = db.relationship("QuizQuestion", backref="quiz",
                                     cascade="all, delete-orphan",
                                     order_by="QuizQuestion.position")

    def total_marks(self):
        total = 0
        for qq in self.quiz_questions:
            q = qq.question or db.session.get(Question, qq.question_id)
            if q:
                total += q.marks
        return total

    def can_publish(self):
        """FR-13: at least one question and valid dates."""
        return bool(self.quiz_questions) and self.closing_time > self.opening_time

    def is_open(self, now):
        return (self.status == "published"
                and self.opening_time <= now <= self.closing_time)


class QuizQuestion(db.Model):
    __tablename__ = "quiz_questions"
    __table_args__ = (db.UniqueConstraint("quiz_id", "question_id",
                                          name="uq_quiz_question"),)

    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.id"),
                        nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"),
                            nullable=False, index=True)
    position = db.Column(db.Integer, nullable=False)

    question = db.relationship("Question")