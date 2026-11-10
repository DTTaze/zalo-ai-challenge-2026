import pandas as pd

from src.data.relationship_profile import profile_key_relationships, profile_order_relationships
from src.data.table_profile import profile_table


def _profiles(tables):
    return {name: {"profile": profile_table(name, frame)} for name, frame in tables.items()}


def test_order_relationship_requires_overlap_and_unique_lookup() -> None:
    tables = {
        "chi_tiet_don": pd.DataFrame({"Mã đơn": ["001", "001", "002", None, "003"]}),
        "don_hang": pd.DataFrame({"MaHoaDon": ["001", "002", "004"]}),
    }

    candidates = profile_order_relationships(tables, _profiles(tables))
    relation = next(item for item in candidates if item["left_table"] == "chi_tiet_don")

    assert relation["right_table"] == "don_hang"
    assert relation["status"] == "many_to_one_candidate"
    assert relation["matched_non_null_rows"] == 3
    assert relation["unmatched_non_null_rows"] == 1
    assert relation["distinct_matching_keys"] == 2
    assert relation["match_rate"] == 0.75

    tables["don_hang"] = pd.DataFrame({"MaHoaDon": ["001", "001", "002"]})
    duplicate = profile_order_relationships(tables, _profiles(tables))
    relation = next(item for item in duplicate if item["left_table"] == "chi_tiet_don")
    assert relation["status"] == "lookup_not_unique"
    assert relation["right_repeated_keys"] == 1


def test_order_relationship_preserves_leading_zero_identifiers() -> None:
    tables = {
        "sales": pd.DataFrame({"Mã đơn": ["001", "002"]}),
        "orders": pd.DataFrame({"MaHoaDon": ["1", "2"]}),
    }

    assert profile_order_relationships(tables, _profiles(tables)) == []


def test_customer_and_product_keys_match_only_within_their_family() -> None:
    tables = {
        "orders": pd.DataFrame({"Số KH": ["KH1", "KH1", "KH2"], "Mã đơn": ["A1", "A2", "A3"]}),
        "customers": pd.DataFrame({"ma_kh": ["KH1", "KH2"]}),
        "lines": pd.DataFrame({"ID SP": ["SP1", "SP1", "SP2"]}),
        "products": pd.DataFrame({"SKU": ["SP1", "SP2"]}),
        "unrelated_orders": pd.DataFrame({"Mã đơn": ["KH1", "KH2"]}),
    }

    candidates = profile_key_relationships(tables, _profiles(tables))
    customer = next(item for item in candidates if item["left_table"] == "orders" and item["right_table"] == "customers")
    product = next(item for item in candidates if item["left_table"] == "lines" and item["right_table"] == "products")

    assert customer["key_family"] == "customer_id"
    assert product["key_family"] == "product_id"
    assert customer["status"] == product["status"] == "many_to_one_candidate"
    assert not any(item["left_table"] == "orders" and item["right_table"] == "unrelated_orders"
                   for item in candidates)
