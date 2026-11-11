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
