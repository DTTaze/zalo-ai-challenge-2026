"""Rulebook date-window edge cases used by symbolic tool plans."""

from src.domain.period_tools import resolve_period


def test_previous_month_same_days_caps_at_february_end():
    assert resolve_period({"kind": "previous_month_same_days", "as_of_date": "2026-03-31"}) == {
        "from": "2026-02-01", "to": "2026-02-28",
    }


def test_last_week_uses_monday_sunday():
    assert resolve_period({"kind": "last_week", "as_of_date": "2026-09-07"}) == {
        "from": "2026-08-31", "to": "2026-09-06",
    }


def test_unnamed_year_month_after_today_means_last_year():
    assert resolve_period({"kind": "month", "month": 11, "as_of_date": "2026-09-07"}) == {
        "from": "2025-11-01", "to": "2025-11-30",
    }
