from app.services.statistics_service import StatisticsService

def test_histogram_puts_scores_in_10_percent_ranges():
    bars = StatisticsService.histogram([0, 9.9, 10, 55, 100])
    assert bars[0] == 2      
    assert bars[1] == 1      
    assert bars[5] == 1      
    assert bars[9] == 1      
    assert sum(bars) == 5


def test_describe_gives_mean_median_min_max():
    stats = StatisticsService.describe([40, 60, 80, 100])
    assert stats == {"mean": 70, "median": 70, "min": 40, "max": 100}
    assert StatisticsService.describe([]) is None     


def test_pass_rate_counts_missed_students_as_fail():
    assert StatisticsService.pass_rate(3, 6) == 50.0
    assert StatisticsService.pass_rate(0, 0) is None