from abc import ABC, abstractmethod


class GradingStrategy(ABC):

    def max_marks(self, question):
        return 1

    @abstractmethod
    def grade(self, selected, question):
        ...

    @staticmethod
    def correct_ids(question):
        return {option.id for option in question.options if option.is_correct}


class McqStrategy(GradingStrategy):

    def grade(self, selected, question):
        return 1 if int(selected) in self.correct_ids(question) else 0


class MultiSelectStrategy(GradingStrategy):

    def grade(self, selected, question):
        chosen = {int(option_id) for option_id in selected}
        return 1 if chosen == self.correct_ids(question) else 0


class TrueFalseStrategy(McqStrategy):

    def grade(self, selected, question):
        if isinstance(selected, bool):
            correct = next(o for o in question.options if o.is_correct)
            return 1 if str(selected).lower() == correct.option_text.strip().lower() else 0
        return super().grade(selected, question)


class MatchingStrategy(GradingStrategy):

    @staticmethod
    def pairs(question):
        return [o for o in question.options if o.option_text and o.match_text]

    def max_marks(self, question):
        return len(self.pairs(question))

    def grade(self, selected, question):
        return sum(1 for option in self.pairs(question)
                   if str(selected.get(str(option.id))) == str(option.id))