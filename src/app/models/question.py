"""Question bank models: Question and QuestionOption."""
from app.extensions import db

QUESTION_TYPES = ("mcq", "multi_select", "true_false", "matching")
DIFFICULTIES = ("easy", "medium", "hard")


class Question(db.Model):
    __tablename__ = "questions"
    __table_args__ = (db.CheckConstraint("marks > 0", name="ck_questions_marks"),)

    id = db.Column(db.Integer, primary_key=True)
    instructor_id = db.Column(db.Integer, db.ForeignKey("instructors.id"),
                              nullable=False, index=True)
    question_text = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(20), nullable=False)
    topic = db.Column(db.String(100), nullable=False)
    explanation = db.Column(db.Text, nullable=True)
    marks = db.Column(db.Integer, nullable=False, default=1)
    difficulty = db.Column(db.String(20), nullable=False)
    locked = db.Column(db.Boolean, nullable=False, default=False)

    options = db.relationship("QuestionOption", backref="question",
                              cascade="all, delete-orphan",
                              order_by="QuestionOption.id")

    def is_editable(self):
        """A question is editable until a student starts a quiz containing it."""
        return not self.locked

    def calculate_marks(self):
        """1 mark per question, except matching: 1 mark per pair (FR-07)."""
        if self.type == "matching":
            return len([o for o in self.options if o.is_correct])
        return 1

    def duplicate(self):
        """Return an unsaved copy (used when a question is locked)."""
        copy = Question(instructor_id=self.instructor_id,
                        question_text=self.question_text, type=self.type,
                        topic=self.topic, explanation=self.explanation,
                        marks=self.marks, difficulty=self.difficulty,
                        locked=False)
        for o in self.options:
            copy.options.append(QuestionOption(option_text=o.option_text,
                                               match_text=o.match_text,
                                               is_correct=o.is_correct))
        return copy


class QuestionOption(db.Model):
    __tablename__ = "question_options"

    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"),
                            nullable=False, index=True)
    option_text = db.Column(db.Text, nullable=False)   # choice, or left item (matching)
    match_text = db.Column(db.Text, nullable=True)     # right item (matching only)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)