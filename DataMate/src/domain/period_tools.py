"""Deterministic calendar windows used by DataMate query plans."""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from typing import Any


def _month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def _previous_month(today: date) -> tuple[int, int]:
    return (today.year - 1, 12) if today.month == 1 else (today.year, today.month - 1)


def _parse_date(value: str) -> date:
    if "/" in value:
        return datetime.strptime(value, "%d/%m/%Y").date()
    return date.fromisoformat(value)


def resolve_period(spec: dict[str, Any]) -> dict[str, str]:
    """Resolve a symbolic period to inclusive ISO dates under rulebook §2."""
    if not isinstance(spec, dict):
        raise ValueError("period must be an object")
    if "from" in spec and "to" in spec:
        start, end = _parse_date(spec["from"]), _parse_date(spec["to"])
    elif "from" in spec:
        start = _parse_date(spec["from"])
        end = _parse_date(spec["as_of_date"]) if "as_of_date" in spec else date(2099, 12, 31)
    elif "to" in spec:
        start = date(1900, 1, 1)
        end = _parse_date(spec["to"])
    else:
        kind = spec.get("kind")
        if not kind:
            raise ValueError("period needs from/to or a supported kind")
        today = _parse_date(spec["as_of_date"])
        if kind == "today":
            start = end = today
        elif kind == "yesterday":
            start = end = today - timedelta(days=1)
        elif kind == "this_week":
            start, end = today - timedelta(days=today.weekday()), today
        elif kind == "last_week":
            end = today - timedelta(days=today.weekday() + 1)
            start = end - timedelta(days=6)
        elif kind == "this_month":
            start, end = today.replace(day=1), today
        elif kind == "previous_month":
            year, month = _previous_month(today)
            start, end = date(year, month, 1), _month_end(year, month)
        elif kind == "previous_month_same_days":
            year, month = _previous_month(today)
            start = date(year, month, 1)
            end = min(date(year, month, min(today.day, calendar.monthrange(year, month)[1])), _month_end(year, month))
        elif kind == "ytd":
            start, end = date(today.year, 1, 1), today
        elif kind == "as_of":
            start, end = date(1900, 1, 1), today
        elif kind == "last_n_days":
            n = int(spec["n"])
            if not 1 <= n <= 3660:
                raise ValueError("last_n_days.n must be 1..3660")
            start, end = today - timedelta(days=n - 1), today
        elif kind in {"month", "quarter", "year"}:
            if kind == "month":
                month = int(spec["month"])
                if not 1 <= month <= 12:
                    raise ValueError("month must be 1..12")
                year = int(spec.get("year") or (today.year if month <= today.month else today.year - 1))
                start, end = date(year, month, 1), _month_end(year, month)
            elif kind == "quarter":
                quarter = int(spec["quarter"])
                if not 1 <= quarter <= 4:
                    raise ValueError("quarter must be 1..4")
                current_q = (today.month - 1) // 3 + 1
                year = int(spec.get("year") or (today.year if quarter <= current_q else today.year - 1))
                first_month = 3 * (quarter - 1) + 1
                start, end = date(year, first_month, 1), _month_end(year, first_month + 2)
            else:
                year = int(spec.get("year") or today.year)
                start, end = date(year, 1, 1), date(year, 12, 31)
        else:
            raise ValueError(f"Unsupported period kind: {kind!r}")
    if end < start:
        raise ValueError("period end precedes start")
    return {"from": start.isoformat(), "to": end.isoformat()}
