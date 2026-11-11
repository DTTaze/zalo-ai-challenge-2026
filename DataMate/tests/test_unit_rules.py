"""README unit rules feed the same query path for unfamiliar shops."""

from __future__ import annotations

import pickle

import pandas as pd
import pytest

from src.data.data_store import BusinessStore
from src.data.profiler import compile_business_bundle
from src.data.query_tools import execute_tool
from src.data.query_tools import ToolPlanError
from src.data.unit_rules import parse_readme_unit_rules


def test_private_shop_readme_chain_converts_to_one_base_unit(tmp_path) -> None:
    split = tmp_path / "private_test"
    business = split / "data" / "new_shop"
    business.mkdir(parents=True)
    (business / "README.md").write_text(
        "# Quy đổi\n- Sữa A: 1 thùng = 6 lốc\n- Sữa A: 1 lốc = 4 hộp\n",
        encoding="utf-8",
    )
    (business / "sales.csv").write_text(
        "Tên sản phẩm,Số lượng,Đơn vị\nSữa A,2,thùng\nSữa A,1,hộp\n",
        encoding="utf-8",
    )

    meta = compile_business_bundle(split, "new_shop", tmp_path / "cache")
    result = execute_tool(BusinessStore(meta), {"tool": "convert_units", "args": {
        "tables": ["sales"], "quantity_column": "Số lượng",
        "product_column": "Tên sản phẩm", "unit_column": "Đơn vị",
    }})

    assert result["value"] == 49
    assert result["evidence"]["base_unit"] == "hộp"
    assert result["evidence"]["readme_lines"] == [2, 3]
    assert meta["schema_manifest"]["unit_rules"]["conflicts"] == []


def test_rank_uses_readme_unit_rules_for_raw_quantities(tmp_path) -> None:
    rules = parse_readme_unit_rules(
        "- Sữa A: 1 thùng = 6 lốc\n- Sữa A: 1 lốc = 4 hộp\n"
    )
    sales = pd.DataFrame({
        "Mã đơn": ["A", "B", "C"], "Tên sản phẩm": ["Sữa A", "Sữa A", "Nước B"],
        "Đơn vị": ["thùng", "hộp", "chai"], "Số lượng": [2, 1, 3],
        "Trạng thái": ["Đã giao"] * 3,
        "__source_file__": ["sales.csv"] * 3, "__sheet__": ["csv"] * 3,
        "__source_row__": [2, 3, 4],
    })
    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales}, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(bundle), "schema_manifest": {"unit_rules": rules}})
    args = {
        "tables": ["sales"], "order_id_col": "Mã đơn", "status_col": "Trạng thái",
        "entity_col": "Tên sản phẩm", "entity_type": "item", "mode": "rank",
        "metric": {"op": "sum", "column": "Số lượng", "number_kind": "qty",
                   "unit_conversion": {"source": "readme", "product_column": "Tên sản phẩm",
                                       "unit_column": "Đơn vị"}},
        "output_format": "table",
    }
    selected = execute_tool(store, {"tool": "revenue_clean", "args": {
        **args, "filters": [{"column": "Tên sản phẩm", "op": "eq", "value": "Sữa A"}],
    }})
    assert selected["value"]["rows"] == [["Sữa A", 49]]
    assert selected["evidence"]["unit_rule_table"] == "README.md"
    assert selected["evidence"]["matched_rule_rows"] == 2

    missing = execute_tool(store, {"tool": "revenue_clean", "args": args})
    assert missing["suggested_type"] == "unanswerable"
    assert missing["evidence"]["unresolved_unit_examples"][0]["product"] == "Nước B"


def test_readme_bad_factor_cannot_be_treated_as_unlisted_base_unit(tmp_path) -> None:
    readme = "Bảng quy đổi chỉ có mặt hàng có đơn vị lớn.\n- Sữa A: 1 thùng = 1.000 hộp\n"
    sales = pd.DataFrame({
        "Mã đơn": ["A"], "Tên sản phẩm": ["Sữa A"], "Đơn vị": ["thùng"],
        "Số lượng": [2], "Trạng thái": ["Đã giao"],
    })
    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales}, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(bundle), "readme_text": readme,
                           "schema_manifest": {"unit_rules": parse_readme_unit_rules(readme)}})
    result = execute_tool(store, {"tool": "revenue_clean", "args": {
        "tables": ["sales"], "order_id_col": "Mã đơn", "status_col": "Trạng thái",
        "entity_col": "Tên sản phẩm", "entity_type": "item", "mode": "rank",
        "metric": {"op": "sum", "column": "Số lượng", "number_kind": "qty",
                   "unit_conversion": {"source": "readme", "product_column": "Tên sản phẩm",
                                       "unit_column": "Đơn vị"}},
    }})
    assert result["suggested_type"] == "unanswerable"
    assert result["evidence"]["unresolved_unit_rows"] == 1


def test_conflicting_or_ambiguous_readme_rules_cannot_be_selected(tmp_path) -> None:
    report = parse_readme_unit_rules(
        "- Sữa A: 1 thùng = 6 lốc\n"
        "- Sữa A: 1 thùng = 8 lốc\n"
        "- Sữa A: 1 lốc = 1.000 hộp\n"
    )

    assert report["rules"] == []
    assert report["conflicts"][0]["source_lines"] == [1, 2]
    assert report["rejected"][0]["reason"] == "ambiguous_or_invalid_factor"

    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": pd.DataFrame({
            "Tên sản phẩm": ["Sữa A"], "Số lượng": [1], "Đơn vị": ["thùng"],
        })}, "combined_tables": {}}, stream)
    result = execute_tool(BusinessStore({"bundle_pkl": str(bundle), "schema_manifest": {
        "unit_rules": report,
    }}), {"tool": "convert_units", "args": {
        "tables": ["sales"], "quantity_column": "Số lượng",
        "product_column": "Tên sản phẩm", "unit_column": "Đơn vị",
    }})
    assert result["suggested_type"] == "unanswerable"
    assert result["evidence"]["unanswerable_reason"] == "missing_or_conflicting_unit_rule"


def test_readme_unit_conversion_rejects_mixed_base_units(tmp_path) -> None:
    split = tmp_path / "private_test"
    business = split / "data" / "new_shop"
    business.mkdir(parents=True)
    (business / "README.md").write_text(
        "- Sữa A: 1 thùng = 6 hộp\n- Nước B: 1 thùng = 12 chai\n",
        encoding="utf-8",
    )
    (business / "sales.csv").write_text(
        "Tên sản phẩm,Số lượng,Đơn vị\nSữa A,1,thùng\nNước B,1,thùng\n",
        encoding="utf-8",
    )

    meta = compile_business_bundle(split, "new_shop", tmp_path / "cache")
    result = execute_tool(BusinessStore(meta), {"tool": "convert_units", "args": {
        "tables": ["sales"], "quantity_column": "Số lượng",
        "product_column": "Tên sản phẩm", "unit_column": "Đơn vị",
    }})

    assert result["value"] is None
    assert result["suggested_type"] == "unanswerable"
    assert result["evidence"]["unanswerable_reason"] == "incompatible_base_units"


@pytest.mark.parametrize("quantity_column", [
    "Số lượng quy đổi", "Số lượng lẻ", "SL lẻ", "SL (ĐV cơ bản)",
    "Quy ra ĐV lẻ", "Quy ra đơn vị lẻ",
])
def test_convert_units_refuses_already_converted_quantity(tmp_path, quantity_column) -> None:
    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": pd.DataFrame({
            quantity_column: [24], "Hệ số": [24],
        })}, "combined_tables": {}}, stream)

    with pytest.raises(ToolPlanError, match="already converted"):
        execute_tool(BusinessStore({"bundle_pkl": str(bundle)}), {"tool": "convert_units", "args": {
            "tables": ["sales"], "quantity_column": quantity_column, "factor_column": "Hệ số",
        }})


def test_convert_units_reports_bad_source_rows_and_respects_filter(tmp_path) -> None:
    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": pd.DataFrame({
            "Mã": ["A", "B", "C"], "Số lượng": [2, "không rõ", 3],
            "Hệ số": [5, 5, -1], "__source_file__": ["sales.csv"] * 3,
            "__sheet__": ["csv"] * 3, "__source_row__": [2, 3, 4],
        })}, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(bundle)})
    base = {"tables": ["sales"], "quantity_column": "Số lượng", "factor_column": "Hệ số"}

    unresolved = execute_tool(store, {"tool": "convert_units", "args": base})
    assert unresolved["suggested_type"] == "unanswerable"
    assert unresolved["evidence"]["unanswerable_reason"] == "invalid_unit_conversion_input"
    assert unresolved["evidence"]["invalid_unit_rows"] == 2
    assert unresolved["evidence"]["invalid_unit_examples"] == [
        {"file": "sales.csv", "sheet": "csv", "row": 3, "quantity": "không rõ", "factor": 5},
        {"file": "sales.csv", "sheet": "csv", "row": 4, "quantity": "3", "factor": -1},
    ]

    valid = execute_tool(store, {"tool": "convert_units", "args": {
        **base, "filters": [{"column": "Mã", "op": "eq", "value": "A"}],
    }})
    assert valid["value"] == 10


def test_rank_uses_table_rules_and_verified_base_unit_fallback(tmp_path) -> None:
    sales = pd.DataFrame({
        "Mã đơn": ["A", "B", "C"], "Tên sản phẩm": ["Sữa A", "Sữa A", "Nước B"],
        "Đơn vị tính": ["lốc", "hộp", "chai"], "Số lượng": [2, 3, 1],
        "Trạng thái": ["Đã giao"] * 3,
        "__source_file__": ["sales.csv"] * 3, "__sheet__": ["csv"] * 3,
        "__source_row__": [2, 3, 4],
    })
    rules = pd.DataFrame({
        "Tên sản phẩm": ["Sữa A", "Hàng khác", "Hàng khác"],
        "Đơn vị quy đổi": ["lốc", "thùng", "thùng"],
        "Tỉ lệ quy đổi": [6, 10, 12], "Đơn vị cơ bản": ["hộp", "cái", "cái"],
    })
    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales, "rules": rules}, "combined_tables": {}}, stream)
    meta = {"bundle_pkl": str(bundle), "readme_text": "Bảng quy đổi chỉ có mặt hàng có đơn vị lớn."}
    args = {
        "tables": ["sales"], "order_id_col": "Mã đơn", "status_col": "Trạng thái",
        "entity_col": "Tên sản phẩm", "entity_type": "item", "mode": "rank",
        "metric": {"op": "sum", "column": "Số lượng", "number_kind": "qty", "unit_conversion": {
            "rules_table": "rules", "product_column": "Tên sản phẩm", "unit_column": "Đơn vị tính",
            "rule_product_column": "Tên sản phẩm", "rule_unit_column": "Đơn vị quy đổi",
            "factor_column": "Tỉ lệ quy đổi", "base_unit_column": "Đơn vị cơ bản",
        }},
        "output_format": "table", "k": 10,
    }
    ranked = execute_tool(BusinessStore(meta), {"tool": "revenue_clean", "args": args})
    assert ranked["value"]["rows"] == [["Sữa A", 15], ["Nước B", 1]]
    assert ranked["evidence"]["matched_rule_rows"] == 1
    assert ranked["evidence"]["known_base_unit_rows"] == 1
    assert ranked["evidence"]["unlisted_base_unit_rows"] == 1

    direct_args = {"tables": ["sales"], "quantity_column": "Số lượng",
                   "unit_conversion": args["metric"]["unit_conversion"]}
    direct = execute_tool(BusinessStore(meta), {"tool": "convert_units", "args": {
        **direct_args, "filters": [{"column": "Tên sản phẩm", "op": "eq", "value": "Sữa A"}],
    }})
    assert direct["value"] == 15
    assert direct["evidence"]["base_unit"] == "hộp"
    mixed = execute_tool(BusinessStore(meta), {"tool": "convert_units", "args": direct_args})
    assert mixed["suggested_type"] == "unanswerable"
    assert mixed["evidence"]["unanswerable_reason"] == "incompatible_base_units"

    no_readme = execute_tool(BusinessStore({"bundle_pkl": str(bundle)}), {
        "tool": "revenue_clean", "args": args,
    })
    assert no_readme["suggested_type"] == "unanswerable"
    assert no_readme["evidence"]["unanswerable_reason"] == "missing_or_conflicting_unit_rule"
    assert no_readme["evidence"]["unresolved_unit_examples"][0]["product"] == "Nước B"


def test_rank_rejects_unverified_unit_and_ambiguous_table_factor(tmp_path) -> None:
    sales = pd.DataFrame({
        "Mã đơn": ["A"], "Tên sản phẩm": ["Sữa A"], "Đơn vị tính": ["thùng"],
        "Số lượng": [2], "Trạng thái": ["Đã giao"],
        "__source_file__": ["sales.csv"], "__sheet__": ["csv"], "__source_row__": [2],
    })
    rules = pd.DataFrame({
        "Tên sản phẩm": ["Sữa A"], "Đơn vị quy đổi": ["lốc"],
        "Tỉ lệ quy đổi": [6], "Đơn vị cơ bản": ["hộp"],
    })
    bundle = tmp_path / "bundle.pkl"
    args = {
        "tables": ["sales"], "order_id_col": "Mã đơn", "status_col": "Trạng thái",
        "entity_col": "Tên sản phẩm", "entity_type": "item", "mode": "rank",
        "metric": {"op": "sum", "column": "Số lượng", "number_kind": "qty", "unit_conversion": {
            "rules_table": "rules", "product_column": "Tên sản phẩm", "unit_column": "Đơn vị tính",
            "rule_product_column": "Tên sản phẩm", "rule_unit_column": "Đơn vị quy đổi",
            "factor_column": "Tỉ lệ quy đổi", "base_unit_column": "Đơn vị cơ bản",
        }},
    }
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales, "rules": rules}, "combined_tables": {}}, stream)
    missing = execute_tool(BusinessStore({"bundle_pkl": str(bundle)}), {
        "tool": "revenue_clean", "args": args,
    })
    assert missing["suggested_type"] == "unanswerable"
    assert missing["evidence"]["unresolved_unit_examples"][0]["row"] == 2

    sales.loc[0, "Đơn vị tính"] = "lốc"
    rules["Tỉ lệ quy đổi"] = rules["Tỉ lệ quy đổi"].astype(object)
    rules.loc[0, "Tỉ lệ quy đổi"] = "1.000"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales, "rules": rules}, "combined_tables": {}}, stream)
    ambiguous = execute_tool(BusinessStore({"bundle_pkl": str(bundle)}), {
        "tool": "revenue_clean", "args": args,
    })
    assert ambiguous["suggested_type"] == "unanswerable"
    assert ambiguous["evidence"]["unanswerable_reason"] == "missing_or_conflicting_unit_rule"

    already_base = sales.rename(columns={"Số lượng": "Quy ra ĐV lẻ"})
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": already_base, "rules": rules}, "combined_tables": {}}, stream)
    base_args = {**args, "metric": {**args["metric"], "column": "Quy ra ĐV lẻ"}}
    with pytest.raises(ToolPlanError, match="already converted"):
        execute_tool(BusinessStore({"bundle_pkl": str(bundle)}), {
            "tool": "revenue_clean", "args": base_args,
        })
