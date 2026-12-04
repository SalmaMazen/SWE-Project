
"""
MODEL layer: one file per group of tables.

Each person adds their model file AND imports it here, so that
db.create_all() in create_app() creates every table.

Noureen: users.py    -> Admin, Instructor, Student
         course.py   -> Course, Enrollment
Nancy:   question.py -> Question, QuestionOption
         quiz.py     -> Quiz, QuizQuestion
Salma:   attempt.py  -> Attempt, Answer
"""

from app.models.question import Question, QuestionOption
from app.models.quiz import Quiz, QuizQuestion
from app.models.users import Admin, Instructor, Student
from app.models.attempt import Attempt, Answer