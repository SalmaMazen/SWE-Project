from app.extensions import db


class GradingService:

    @staticmethod
    def grade_attempt(attempt):
        from app.models.question import Question # Nancy's model. Imported here (not at the top) so this file still works, and can be tested, before her model exists.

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
        if question.type == "matching":
            return len(GradingService._pairs(question))
        return 1

    @staticmethod
    def grade_answer(answer, question):
        selected = answer.selected_answer
        if selected in (None, [], {}, ""):      
            return 0

        if question.type == "mcq":
            return GradingService._grade_mcq(selected, question)
        if question.type == "multi_select":
            return GradingService._grade_multi_select(selected, question)
        if question.type == "true_false":
            return GradingService._grade_true_false(selected, question)
        if question.type == "matching":
            return GradingService._grade_matching(selected, question)
        raise ValueError(f"Unknown question type: {question.type}")

    @staticmethod
    def calculate_result(attempt, score, total, passing_percentage):
        attempt.score = score
        attempt.percentage = round(score / total * 100, 2) if total else 0.0
        attempt.passed = attempt.percentage >= passing_percentage

    @staticmethod
    def _correct_ids(question):
        return {option.id for option in question.options if option.is_correct}

    @staticmethod
    def _grade_mcq(selected, question):
        return 1 if int(selected) in GradingService._correct_ids(question) else 0

    @staticmethod
    def _grade_multi_select(selected, question):
        chosen = {int(option_id) for option_id in selected}
        return 1 if chosen == GradingService._correct_ids(question) else 0

    @staticmethod
    def _grade_true_false(selected, question):
        #  - as True / False -> compare with the text of the correct option
        #  - as an option id -> same as mcq
        if isinstance(selected, bool):
            correct = next(o for o in question.options if o.is_correct)
            return 1 if str(selected).lower() == correct.option_text.strip().lower() else 0
        return GradingService._grade_mcq(selected, question)

    @staticmethod
    def _pairs(question):
        return [o for o in question.options if o.option_text and o.match_text]

    @staticmethod
    def _grade_matching(selected, question):
        marks = 0
        for option in GradingService._pairs(question):
            if str(selected.get(str(option.id))) == str(option.id):
                marks += 1
        return marks