from types import SimpleNamespace
import pytest
from app.services.grading_service import GradingService
from app.services.grading_strategies import (
    GradingStrategy, McqStrategy, MultiSelectStrategy, TrueFalseStrategy, MatchingStrategy)
from app.services.exporters import ResultsExporter, CsvExporter


@pytest.mark.parametrize("question_type, strategy_class", [
    ("mcq", McqStrategy),
    ("multi_select", MultiSelectStrategy),
    ("true_false", TrueFalseStrategy),
    ("matching", MatchingStrategy),
])
def test_each_question_type_uses_its_strategy(question_type, strategy_class):
    question = SimpleNamespace(type=question_type)
    assert isinstance(GradingService.strategy_for(question), strategy_class)


def test_unknown_question_type_is_rejected():
    with pytest.raises(ValueError):
        GradingService.strategy_for(SimpleNamespace(type="essay"))


def test_a_new_strategy_can_be_added_without_changing_the_service(monkeypatch):
    class FullMarksStrategy(GradingStrategy):
        def grade(self, selected, question):
            return 1

    monkeypatch.setitem(GradingService.strategies, "essay", FullMarksStrategy())
    question = SimpleNamespace(type="essay", options=[])
    answer = SimpleNamespace(selected_answer="any text")
    assert GradingService.grade_answer(answer, question) == 1
    assert GradingService.max_marks(question) == 1


def test_interfaces_cannot_be_used_directly():
    with pytest.raises(TypeError):
        GradingStrategy()
    with pytest.raises(TypeError):
        ResultsExporter()


def test_csv_exporter_writes_headers_then_rows():
    data = CsvExporter().export(["Name", "Score"], [["Salma", 9], ["Nour", 7.5]])
    assert data.startswith(b"\xef\xbb\xbf")
    lines = data.decode("utf-8-sig").splitlines()
    assert lines == ["Name,Score", "Salma,9", "Nour,7.5"]


def test_csv_exporter_quotes_values_with_commas():
    text = CsvExporter().export(["Name"], [["Doe, Jane"]]).decode("utf-8-sig")
    assert '"Doe, Jane"' in text