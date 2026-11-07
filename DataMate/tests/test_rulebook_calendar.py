"""Unit tests for dynamic Rulebook slicing and Solar-Lunar Calendar resolution."""

from __future__ import annotations

from pathlib import Path

from src.domain.rulebook import CalendarResolver, ParsedRulebook

DATASETS = Path(__file__).resolve().parent.parent / "datasets"


def test_calendar_tet_and_prev_month_leap_clamp():
    cal = CalendarResolver(DATASETS / "train" / "calendar.csv")
    # 2026-03-31 -> prev_month_same_days should clamp to 2026-02-28!
    ctx = cal.resolve_as_of("2026-03-31")
    assert ctx["prev_month_same_days_for_comparison"] == "2026-02-01 .. 2026-02-28"
    assert ctx["this_week"] == "2026-03-30 .. 2026-03-31"
    assert ctx["last_week"] == "2026-03-23 .. 2026-03-29"
    assert ctx["tet_windows"][2026]["tet_start"] == "2026-02-10"
    assert ctx["tet_windows"][2026]["tet_end"] == "2026-02-26"


def test_dynamic_rulebook_industry_filtering():
    rb = ParsedRulebook.from_file(DATASETS / "public_test" / "rulebook.md")
    rendered = rb.render_for_context("tiệm sửa xe máy, biển số, nhớt", "thợ làm nhiều nhất")
    assert "### Sửa xe" in rendered
    assert "## 1. Đơn hàng và doanh thu" in rendered
    assert "## 9. Đáp án và chấm điểm" in rendered
    # Unrelated industries are pruned to save prompt tokens
    assert "### Mẹ và bé" not in rendered

