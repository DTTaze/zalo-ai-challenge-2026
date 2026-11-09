"""Unit tests for Vietnamese messy spreadsheet parsers in dm_helpers."""

from __future__ import annotations

import pandas as pd

from src.data.dm_helpers import (
    is_summary_or_note_row,
    parse_datetime_scalar,
    parse_money_scalar,
    parse_qty_scalar,
    round_pct,
    round_vnd,
)


def test_parse_vietnamese_money_notations():
    assert parse_money_scalar("8,000.0000") == 8000.0
    assert parse_money_scalar("1.032.648.800đ") == 1032648800.0
    assert parse_money_scalar("-10.000đ") == -10000.0
    assert parse_money_scalar("84,000") == 84000.0
    assert parse_money_scalar("90k") == 90000.0
    assert parse_money_scalar("11,067tr") == 11067000.0
    assert parse_money_scalar("1,01tr") == 1010000.0
    assert parse_money_scalar("5tr520") == 5520000.0
    assert parse_money_scalar("1tr5") == 1500000.0
    assert parse_money_scalar("(1.250.000 đ)") == -1250000.0
    assert parse_money_scalar("VND 1\u202f234\u202f567") == 1234567.0
    assert parse_money_scalar("−7.000₫") == -7000.0
    assert parse_money_scalar("1.234.567,89 VND") == 1234567.89


def test_parse_vietnamese_dates_and_excel_serials():
    assert parse_datetime_scalar(45778) == pd.Timestamp("2025-05-01")
    assert parse_datetime_scalar("01/05/2025") == pd.Timestamp("2025-05-01")
    assert parse_datetime_scalar("1 thg 5 2025") == pd.Timestamp("2025-05-01")
    assert parse_datetime_scalar("1/5", default_year=2025) == pd.Timestamp("2025-05-01")


def test_parse_qty_and_summary_rows():
    assert parse_qty_scalar("5 viên") == 5.0
    assert parse_qty_scalar("1,5 kg") == 1.5
    assert is_summary_or_note_row([None, None, "10,104,800.0000", None, "Cộng ngày 08/07/2026"]) is True
    assert is_summary_or_note_row(["Tong cong", None, "1.032.648.800đ"]) is True
    assert is_summary_or_note_row([None, None, None, "Tổng ngày 01/04", None, None, None, "5,606,000", None]) is True
    assert is_summary_or_note_row(["ORD000001", "01/01/2025", "Coca Cola 330ml", 2, 20000]) is False


def test_rounding_rules():
    assert round_vnd(174666.6667) == 174667
    assert round_vnd(2.5) == 3
    assert round_pct(2.084) == 2.08
    assert round_pct(2.085) == 2.09


def test_polymorphic_helpers_and_sanitizer_table_promotion():
    from src.data.dm_helpers import to_date_str, to_datetime, to_qty
    from src.runtime.sandbox import _inject_auto_print_last_expr
    from src.domain.sanitizer import sanitize_submission_record

    # Scalar + Series polymorphism
    assert to_datetime("2025-03-01") == pd.Timestamp("2025-03-01")
    assert to_date_str("01/03/2025") == "2025-03-01"
    assert to_qty("3 hộp") == 3.0
    s_money = parse_money_scalar(pd.Series(["10k", "5tr520"]))
    assert list(s_money) == [10000.0, 5520000.0]

    # Notebook last-expression auto-print
    rewritten = _inject_auto_print_last_expr("x = 40 + 2\nx")
    assert "print(_dm_last_)" in rewritten

    # Dict-list -> Rulebook §9 table promotion
    rec = sanitize_submission_record(
        "q_1",
        {"type": "list", "answer": [{"khach_hang": "Đỗ Đức An", "no": 404500.0}]},
    )
    assert rec == {
        "id": "q_1",
        "type": "table",
        "answer": {"columns": ["khach_hang", "no"], "rows": [["Đỗ Đức An", 404500]]},
    }
    # Bogus script-error unanswerable -> safe abstain (0 pts)
    bogus = sanitize_submission_record(
        "q_2",
        {"type": "unanswerable", "reason": "Cannot determine without accessing the actual data contents."},
    )
    assert bogus == {"id": "q_2", "type": "abstain"}


