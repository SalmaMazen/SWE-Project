import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from app import create_app
from app.extensions import db
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.quiz import Quiz
from app.models.users import Student

app = create_app()
with app.app_context():
    course = Course.query.filter_by(join_code="CSAI203A").first()
    for i in range(1, 31):
        email = f"loadtest{i:02d}@zewailcity.edu.eg"       
        if Student.query.filter_by(email=email).first():
            continue                                  
        student = Student(name=f"Load Test {i:02d}",
                          university_id=f"2099{i:05d}", email=email)
        student.set_password("Password123")
        db.session.add(student)
        db.session.flush()                                
        db.session.add(Enrollment(student_id=student.id, course_id=course.id))
    db.session.commit()

    quiz = Quiz.query.filter(Quiz.title.like("Quiz 1%")).first()
    print(f"30 load-test students ready. Quiz 1 has id {quiz.id}")