from statistics import mean, median
from app.models.attempt import Answer, Attempt, utc_now
from app.models.enrollment import Enrollment
from app.models.users import Student
from app.services.grading_service import GradingService

LOW_SUCCESS = 30   


def pct(part, whole):
    return round(part / whole * 100, 1) if whole else 0


class StatisticsService:

    @staticmethod
    def histogram(percentages):
        bars = [0] * 10
        for p in percentages:
            bars[min(int(p // 10), 9)] += 1
        return bars

    @staticmethod
    def describe(percentages):
        if not percentages:
            return None
        return {
            "mean": round(mean(percentages), 2),
            "median": round(median(percentages), 2),
            "min": min(percentages),
            "max": max(percentages),
        }

    @staticmethod
    def pass_rate(passed, counted):
        return round(passed / counted * 100, 2) if counted else None

    @staticmethod
    def finished_attempts(quiz):
        return Attempt.query.filter(Attempt.quiz_id == quiz.id,
                                    Attempt.status != "in_progress").all()

    @staticmethod
    def missed_students(quiz):
        if utc_now() < quiz.closing_time:
            return []                      
        attempted = {a.student_id for a in Attempt.query.filter_by(quiz_id=quiz.id)}
        enrolled = [e.student_id for e in
                    Enrollment.query.filter_by(course_id=quiz.course_id, status="active")]
        missing = [sid for sid in enrolled if sid not in attempted]
        return Student.query.filter(Student.id.in_(missing)).all()

    @staticmethod
    def summary(quiz):
        attempts = StatisticsService.finished_attempts(quiz)
        missed = StatisticsService.missed_students(quiz)
        percentages = [a.percentage for a in attempts]
        passed = sum(1 for a in attempts if a.passed)
        return {
            "submissions": len(attempts),
            "enrolled": Enrollment.query.filter_by(course_id=quiz.course_id,
                                                   status="active").count(),
            "missed": len(missed),
            "stats": StatisticsService.describe(percentages),
            "pass_rate": StatisticsService.pass_rate(passed, len(attempts) + len(missed)),
            "histogram": StatisticsService.histogram(percentages),
        }

    @staticmethod
    def results_table(quiz):
        total = sum(GradingService.max_marks(link.question) for link in quiz.quiz_questions)
        rows = []
        for a in StatisticsService.finished_attempts(quiz):
            rows.append({
                "student": a.student, "attempt": a,
                "score": a.score, "total": total, "percentage": a.percentage,
                "passed": a.passed, "submitted_at": a.submitted_at,
                "status": "auto-submitted" if a.status == "auto_submitted" else "submitted",
            })
        for s in StatisticsService.missed_students(quiz):
            rows.append({
                "student": s, "attempt": None,
                "score": 0, "total": total, "percentage": 0,
                "passed": False, "submitted_at": None, "status": "missed",
            })
        return rows

    @staticmethod
    def per_question(quiz):
        attempts = StatisticsService.finished_attempts(quiz)
        n = len(attempts)

        answers_by_question = {}
        if attempts:
            for answer in Answer.query.filter(Answer.attempt_id.in_([a.id for a in attempts])):
                answers_by_question.setdefault(answer.question_id, []).append(answer)

        rows = []
        for link in quiz.quiz_questions:            
            question = link.question
            answers = answers_by_question.get(question.id, [])
            maximum = GradingService.max_marks(question)
            answered = [a for a in answers if a.is_answered()]
            correct = sum(1 for a in answered if a.marks_earned == maximum)

            row = {
                "question": question,
                "correct_pct": pct(correct, n),
                "unanswered_pct": pct(n - len(answered), n),
                "options": [],
                "pairs": [],
            }

            if question.type in ("mcq", "multi_select"):
                for option in question.options:
                    picks = 0
                    for a in answered:
                        chosen = a.selected_answer if isinstance(a.selected_answer, list) \
                            else [a.selected_answer]
                        if option.id in {int(c) for c in chosen}:
                            picks += 1
                    row["options"].append({"text": option.option_text,
                                           "correct": option.is_correct, "count": picks})

            elif question.type == "matching":
                # % of students who got each pair right
                for pair in GradingService._pairs(question):
                    right = sum(1 for a in answered
                                if str(a.selected_answer.get(str(pair.id))) == str(pair.id))
                    row["pairs"].append({"left": pair.option_text, "right": pair.match_text,
                                         "pct": pct(right, n)})

            row["flagged"] = n > 0 and row["correct_pct"] < LOW_SUCCESS
            rows.append(row)
        return rows