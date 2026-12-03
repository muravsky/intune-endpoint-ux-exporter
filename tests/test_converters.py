from app.collectors.base import (
    health_status_to_numeric,
    int_value,
    minutes_to_seconds,
    ms_to_seconds,
    percent_to_ratio,
    score_value,
)


def test_score_value_treats_minus_one_as_missing():
    assert score_value(-1) is None
    assert score_value(85.0) == 85.0


def test_percent_to_ratio():
    assert percent_to_ratio(25) == 0.25
    assert percent_to_ratio(-1) is None


def test_ms_to_seconds():
    assert ms_to_seconds(1500) == 1.5


def test_minutes_to_seconds():
    assert minutes_to_seconds(90) == 5400


def test_int_value_negative_is_missing():
    assert int_value(-1) is None
    assert int_value(5) == 5


def test_health_status_mapping():
    assert health_status_to_numeric("meetingGoals") == 1.0
    assert health_status_to_numeric("needsAttention") == 2.0
    assert health_status_to_numeric("unknown") == 0.0