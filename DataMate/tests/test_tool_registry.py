"""Contract checks for the tool dispatcher and model-facing tool list."""

from __future__ import annotations

import ast
import inspect

import pytest
import pandas as pd

from src.agents.prompts.tool_decision import build_tool_guide, decision_json_schema
from src.data.query_tools import ToolPlanError, _base_query as legacy_base_query, execute_tool
from src.domain.tools.query_engine import _base_query
from src.domain.tools.registry import TOOL_REGISTRY, tool_names


class _CatalogStore:
    def catalog(self):
        return {"sales": {"columns": ["amount"], "rows": 2}}


class _TableStore:
    def __init__(self, tables):
        self.tables = tables

    def catalog(self):
        return {name: {"columns": list(frame), "rows": len(frame)} for name, frame in self.tables.items()}

    def read_table(self, name, catalog=None):
        return self.tables[name].copy()


def test_tool_registry_matches_model_contract():
    names = tool_names()
    assert names == decision_json_schema()["properties"]["tool"]["enum"]
    guide = build_tool_guide()
    assert '"mode":"tool","tool":"catalog","args":{}' in guide
    assert "Tên tool hợp lệ: " + ", ".join(names) in guide
    for name, spec in TOOL_REGISTRY.items():
        assert spec.name == name
        assert callable(spec.handler)
        assert spec.handler.__module__.startswith("src.domain.tools.")
        assert spec.description
        assert spec.args_schema["type"] == "object"
        assert set(spec.required) <= set(spec.parameters)
        assert guide.count(f"- `{name}`:") == 1
    assert legacy_base_query is _base_query


def test_registered_parameters_cover_handler_inputs():
    """The model-facing contract must expose every direct handler argument."""
    for name, spec in TOOL_REGISTRY.items():
        tree = ast.parse(inspect.getsource(spec.handler))
        used = set()
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "get" and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "args" and node.args
                    and isinstance(node.args[0], ast.Constant)):
                used.add(node.args[0].value)
            if (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name)
                    and node.value.id == "args" and isinstance(node.slice, ast.Constant)):
                used.add(node.slice.value)
        assert used <= set(spec.parameters), f"{name} hides handler args: {used - set(spec.parameters)}"


def test_dispatch_uses_registered_discovery_and_legacy_handlers():
    store = _CatalogStore()
    catalog_plan = {"tool": "catalog", "args": {"tables": ["sales"]}}
    assert execute_tool(store, catalog_plan) == TOOL_REGISTRY["catalog"].handler(store, catalog_plan["args"])
    assert execute_tool(store, catalog_plan)["value"]["sales"]["rows"] == 2

    period_plan = {"tool": "resolve_period", "args": {"kind": "today", "as_of_date": "2026-11-10"}}
    assert execute_tool(store, period_plan) == TOOL_REGISTRY["resolve_period"].handler(store, period_plan["args"])
    assert execute_tool(store, period_plan)["value"] == {"from": "2026-11-10", "to": "2026-11-10"}

    with pytest.raises(ToolPlanError, match="Unsupported tool"):
        execute_tool(store, {"tool": "unknown", "args": {}})


def test_extracted_as_of_tools_keep_numeric_results_and_filters():
    lots = pd.DataFrame({
        "Mã lô": ["L1"], "Ngày nhập chuẩn": ["2026-01-01"], "Mã SKU": ["SKU1"],
        "Hạn dùng chuẩn": ["2026-12-01"], "Số lượng nhập quy đổi": [10],
        "Giá nhập đơn vị cơ bản": [100],
    })
    moves = pd.DataFrame({
        "Mã lô": ["L1"], "Ngày đặt đơn": ["2026-02-01"], "Trạng thái chuẩn": ["hoàn thành"],
        "Số lượng": [2], "Số lượng trả": [0],
    })
    store = _TableStore({"LoHang_ChiTiet": lots, "DonHang_Lo": moves})
    result = execute_tool(store, {"tool": "lot_inventory_as_of", "args": {"as_of_date": "2026-02-02"}})
    assert result["value"] == {"lots": 1, "quantity": 8, "cost": None}
    filtered = execute_tool(store, {"tool": "lot_inventory_as_of", "args": {
        "as_of_date": "2026-02-02", "sku": "other",
    }})
    assert filtered["value"]["lots"] == 0

    returned_moves = moves.assign(**{"Số lượng trả": [1]})
    returned_store = _TableStore({"LoHang_ChiTiet": lots, "DonHang_Lo": returned_moves})
    unknown = execute_tool(returned_store, {"tool": "lot_inventory_as_of", "args": {
        "as_of_date": "2026-02-02",
    }})
    assert unknown["suggested_type"] == "unanswerable"
    assert unknown["evidence"]["unanswerable_reason"] == "missing_return_date"
    assert unknown["evidence"]["sample_lot_codes"] == ["L1"]
    later = execute_tool(returned_store, {"tool": "lot_inventory_as_of", "args": {
        "as_of_date": "2026-06-01",
    }})
    assert later["evidence"]["unanswerable_reason"] == "missing_return_date"
    unrelated_sku = execute_tool(returned_store, {"tool": "lot_inventory_as_of", "args": {
        "as_of_date": "2026-06-01", "sku": "other",
    }})
    assert unrelated_sku["value"]["lots"] == 0
    before_order = execute_tool(returned_store, {"tool": "lot_inventory_as_of", "args": {
        "as_of_date": "2026-01-31",
    }})
    assert before_order["value"]["quantity"] == 10

    contracts = pd.DataFrame({
        "Ngày mua chuẩn": ["2026-01-01"], "Được tính công nợ": [1],
        "Khóa đơn": ["42"], "Khách": ["Khách A"], "Nợ lúc mua": [300],
    })
    payments = pd.DataFrame({
        "Ngày chuẩn": ["2026-02-01"], "Là trả nợ sau ngày mua": [1],
        "Khóa đơn": ["42"], "Số tiền trả chuẩn": [150],
    })
    schedule = pd.DataFrame({
        "Khóa đơn": ["42", "42"], "Số thứ tự kỳ": [1, 2],
        "Ngày đến hạn": ["2026-02-02", "2026-03-02"], "Tiền đến hạn": [100, 100],
    })
    debt_store = _TableStore({"SoNo": contracts.iloc[:0], "TraNo": payments.iloc[:0],
                              "SoGop": contracts, "TraGop": payments, "LichGop": schedule})
    debt = execute_tool(debt_store, {"tool": "phone_debt_as_of", "args": {"as_of_date": "2026-03-03"}})
    assert debt["value"]["outstanding"] == 150
    assert debt["value"]["overdue_periods"] == 1
