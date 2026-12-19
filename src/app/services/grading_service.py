from app.extensions import db
from app.models.attempt import Attempt
from app.models.question import Question
from app.models.quiz import QuizQuestion
from app.services.grading_strategies import (
    McqStrategy, MultiSelectStrategy, TrueFalseStrategy, MatchingStrategy)
class GradingService:

    @staticmethod
    def grade_attempt(attempt):
        questions = Question.query.filter(Question.id.in_(attempt.question_order)).all()
        answers = {a.question_id: a for a in attempt.answers}

        score = 0
        total = 0
        for question in questions:
            total += GradingService.max_marks(question)
            answer = answers.get(question.id)
            if answer is not None:         
                answer.marks_earned = GradingService.grade_answer(answer, question)
                score += answer.marks_earned

        GradingService.calculate_result(
            attempt, score, total, attempt.quiz.passing_percentage
        )
        db.session.commit()

    @staticmethod
    def max_marks(question):
        return GradingService.strategy_for(question).max_marks(question)

    @staticmethod
    def grade_answer(answer, question):
        selected = answer.selected_answer
        if selected in (None, [], {}, ""):
            return 0
        return GradingService.strategy_for(question).grade(selected, question)

    @staticmethod
    def calculate_result(attempt, score, total, passing_percentage):
        attempt.score = score
        attempt.percentage = round(score / total * 100, 2) if total else 0.0
        attempt.passed = attempt.percentage >= passing_percentage

    @staticmethod
    def affected_attempts(question):
        return (Attempt.query
                .join(QuizQuestion, QuizQuestion.quiz_id == Attempt.quiz_id)
                .filter(QuizQuestion.question_id == question.id,
                        Attempt.status != "in_progress")
                .all())

    @staticmethod
    def regrade_question(question):
        attempts = GradingService.affected_attempts(question)
        for attempt in attempts:
            for answer in attempt.answers:
                if answer.question_id == question.id:
                    answer.regraded = True    
            GradingService.grade_attempt(attempt)
        return len(attempts)

    @staticmethod
    def _pairs(question):
        return MatchingStrategy.pairs(question)

    strategies = {
        "mcq": McqStrategy(),
        "multi_select": MultiSelectStrategy(),
        "true_false": TrueFalseStrategy(),
        "matching": MatchingStrategy(),
    }

    @staticmethod
    def strategy_for(question):
        strategy = GradingService.strategies.get(question.type)
        if strategy is None:
            raise ValueError(f"Unknown question type: {question.type}")
        return strategy