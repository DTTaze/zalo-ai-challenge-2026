import pandas as pd

from src.data.table_profile import profile_table


def test_profile_reports_repeated_order_key_without_promoting_it_to_primary_key() -> None:
    frame = pd.DataFrame({
        "Mã đơn hàng": ["001", "001", "002", None],
        "Số lượng": [1, 2, 1, 1],
    })

    profile = profile_table("BanHang_T01", frame)

    assert profile["table_role_candidates"] == ["sales"]
    assert profile["grain_candidate"] == "order_lines_or_events_candidate"
    assert profile["order_key_candidates"] == [{
        "column": "Mã đơn hàng", "observed_rows": 3, "distinct_values": 2,
        "repeated_rows": 1, "null_rows": 1,
    }]


def test_profile_keeps_unkeyed_and_ambiguous_tables_unresolved() -> None:
    unkeyed = profile_table("SoBanHang", pd.DataFrame({"Tên hàng": ["A", "B"]}))
    ambiguous = profile_table("orders", pd.DataFrame({"Mã đơn": ["1"], "Bill": ["2"]}))

    assert unkeyed["grain_candidate"] == "unknown"
    assert ambiguous["grain_candidate"] == "ambiguous_order_keys"
