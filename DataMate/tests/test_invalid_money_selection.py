"""A filtered money query must not silently omit failed source values."""

from __future__ import annotations

import openpyxl

from src.data.data_store import BusinessStore
from src.data.profiler import compile_business_bundle
from src.data.query_tools import execute_tool


def test_aggregate_scopes_failed_money_parse_to_selected_rows(tmp_path) -> None:
    split = tmp_path / "private_test"
    business = split / "data" / "new_shop"
    business.mkdir(parents=True)
    (business / "sales.csv").write_text(
        "Mã,Tổng tiền\nA,50k\nB,không rõ\nC,25k\n",
        encoding="utf-8",
    )
    store = BusinessStore(compile_business_bundle(split, "new_shop", tmp_path / "cache"))
    base = {"tool": "aggregate", "args": {
        "tables": ["sales"],
        "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money"},
    }}

    all_rows = execute_tool(store, base)
    assert all_rows["value"] is None
    assert all_rows["suggested_type"] == "unanswerable"
    assert all_rows["evidence"]["unanswerable_reason"] == "invalid_money_values"
    assert all_rows["evidence"]["invalid_money_examples"][0]["row"] == 3

    clean = execute_tool(store, {"tool": "aggregate", "args": {
        **base["args"], "filters": [{"column": "Mã", "op": "in", "value": ["A", "C"]}],
    }})
    assert clean["value"] == 75_000

    bad_variant = execute_tool(store, {"tool": "aggregate", "args": {
        **base["args"],
        "variants": [
            {"filters": [{"column": "Mã", "op": "eq", "value": "A"}]},
            {"filters": [{"column": "Mã", "op": "eq", "value": "B"}]},
        ],
    }})
    assert bad_variant["suggested_type"] == "unanswerable"
    assert bad_variant["parts"][0]["value"] == 50_000
    assert bad_variant["parts"][1]["evidence"]["unanswerable_reason"] == "invalid_money_values"

    variants = [
        {"filters": [{"column": "Mã", "op": "eq", "value": "A"}]},
        {"filters": [{"column": "Mã", "op": "eq", "value": "B"}]},
    ]
    for tool in ("compare", "ratio"):
        result = execute_tool(store, {"tool": tool, "args": {**base["args"], "variants": variants}})
        assert result["suggested_type"] == "unanswerable"
        assert result["parts"][0]["value"] == 50_000
        assert result["parts"][1]["evidence"]["invalid_money_examples"][0]["row"] == 3

    balance = execute_tool(store, {"tool": "balance", "args": {"terms": [
        {"sign": 1, "query": {**base["args"], "filters": variants[0]["filters"]}},
        {"sign": -1, "query": {**base["args"], "filters": variants[1]["filters"]}},
    ]}})
    assert balance["suggested_type"] == "unanswerable"
    assert balance["parts"][1]["evidence"]["invalid_money_examples"][0]["row"] == 3

    rank_args = {**base["args"], "entity_col": "Mã", "entity_type": "general"}
    rank = execute_tool(store, {"tool": "rank", "args": rank_args})
    assert rank["suggested_type"] == "unanswerable"
    assert rank["evidence"]["invalid_money_examples"][0]["row"] == 3
    clean_rank = execute_tool(store, {"tool": "rank", "args": {
        **rank_args, "filters": [{"column": "Mã", "op": "in", "value": ["A", "C"]}],
    }})
    assert clean_rank["value"][0] == "A"


def test_revenue_uses_invalid_money_guard_only_for_amount_modes(tmp_path) -> None:
    split = tmp_path / "private_test"
    business = split / "data" / "new_shop"
    business.mkdir(parents=True)
    (business / "orders.csv").write_text(
        "Mã đơn,Ngày,Tổng tiền,Trạng thái\n"
        "A,2026-01-02,50k,hoàn thành\n"
        "B,2026-01-03,không rõ,hoàn thành\n",
        encoding="utf-8",
    )
    store = BusinessStore(compile_business_bundle(split, "new_shop", tmp_path / "cache"))
    args = {
        "tables": ["orders"], "order_id_col": "Mã đơn", "date_col": "Ngày",
        "amount_col": "Tổng tiền", "status_col": "Trạng thái",
        "period": {"from": "2026-01-01", "to": "2026-01-31"},
    }

    revenue = execute_tool(store, {"tool": "revenue_clean", "args": args})
    assert revenue["suggested_type"] == "unanswerable"
    assert revenue["evidence"]["unanswerable_reason"] == "invalid_money_values"

    peak = execute_tool(store, {"tool": "revenue_clean", "args": {**args, "mode": "peak_day"}})
    assert peak["suggested_type"] == "unanswerable"

    count = execute_tool(store, {"tool": "revenue_clean", "args": {**args, "mode": "order_count"}})
    assert count["value"] == 2

    clean = execute_tool(store, {"tool": "revenue_clean", "args": {
        **args, "filters": [{"column": "Mã đơn", "op": "eq", "value": "A"}],
    }})
    assert clean["value"] == 50_000


def test_debt_scopes_invalid_payment_to_cutoff(tmp_path) -> None:
    split = tmp_path / "private_test"
    business = split / "data" / "new_shop"
    business.mkdir(parents=True)
    (business / "orders.csv").write_text(
        "Mã đơn,Ngày,Tổng tiền\nA,2026-01-01,100k\n", encoding="utf-8",
    )
    (business / "payments.csv").write_text(
        "Mã đơn,Ngày thu,Tiền thu\nA,2026-01-10,không rõ\n", encoding="utf-8",
    )
    store = BusinessStore(compile_business_bundle(split, "new_shop", tmp_path / "cache"))
    args = {
        "order_table": "orders", "payment_table": "payments",
        "order_id_col": "Mã đơn", "payment_order_id_col": "Mã đơn",
        "order_date_col": "Ngày", "payment_date_col": "Ngày thu",
        "order_total_col": "Tổng tiền", "payment_amount_col": "Tiền thu",
        "mode": "total_outstanding",
    }

    historical = execute_tool(store, {"tool": "debt_flow", "args": {**args, "cutoff_date": "2026-01-05"}})
    assert historical["value"] == 100_000

    current = execute_tool(store, {"tool": "debt_flow", "args": {**args, "cutoff_date": "2026-01-31"}})
    assert current["suggested_type"] == "unanswerable"
    assert current["evidence"]["unanswerable_reason"] == "invalid_money_values"


def test_combined_sheets_keep_failed_money_provenance(tmp_path) -> None:
    split = tmp_path / "private_test"
    business = split / "data" / "new_shop"
    business.mkdir(parents=True)
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    for sheet_name, code, amount in (
        ("T01_2026", "A", "50k"), ("T02_2026", "B", "không rõ"),
    ):
        sheet = workbook.create_sheet(sheet_name)
        sheet.append(["Mã", "Tổng tiền"])
        sheet.append([code, amount])
    workbook.save(business / "orders.xlsx")
    meta = compile_business_bundle(split, "new_shop", tmp_path / "cache")
    assert meta["combined_keys"] == ["orders__ALL"]
    store = BusinessStore(meta)
    args = {"tables": ["orders__ALL"], "metric": {
        "op": "sum", "column": "Tổng tiền", "number_kind": "money",
    }}

    all_rows = execute_tool(store, {"tool": "aggregate", "args": args})
    assert all_rows["suggested_type"] == "unanswerable"

    first_sheet = execute_tool(store, {"tool": "aggregate", "args": {
        **args, "filters": [{"column": "Mã", "op": "eq", "value": "A"}],
    }})
    assert first_sheet["value"] == 50_000


def test_joined_money_uses_lookup_source_rows(tmp_path) -> None:
    split = tmp_path / "private_test"
    business = split / "data" / "new_shop"
    business.mkdir(parents=True)
    (business / "sales.csv").write_text(
        "Mã,Số lượng\nA,2\nB,3\n", encoding="utf-8",
    )
    (business / "prices.csv").write_text(
        "Mã,Đơn giá\nA,10k\nB,không rõ\nC,20k\n", encoding="utf-8",
    )
    store = BusinessStore(compile_business_bundle(split, "new_shop", tmp_path / "cache"))
    args = {
        "tables": ["sales"],
        "join": {"table": "prices", "left_on": "Mã", "right_on": "Mã", "columns": ["Đơn giá"]},
        "metric": {
            "op": "sum_product", "columns": ["Số lượng", "dim__Đơn giá"],
            "number_kind": "qty", "second_number_kind": "money",
        },
    }

    all_rows = execute_tool(store, {"tool": "aggregate", "args": args})
    assert all_rows["suggested_type"] == "unanswerable"
    example = all_rows["evidence"]["invalid_money_examples"][0]
    assert (example["table"], example["row"], example["value"]) == ("prices", 3, "không rõ")

    clean = execute_tool(store, {"tool": "aggregate", "args": {
        **args, "filters": [{"column": "Mã", "op": "eq", "value": "A"}],
    }})
    assert clean["value"] == 20_000


def test_composite_join_scopes_invalid_lookup_money_by_all_keys(tmp_path) -> None:
    split = tmp_path / "private_test"
    business = split / "data" / "new_shop"
    business.mkdir(parents=True)
    (business / "sales.csv").write_text(
        "Tên sản phẩm,Đơn vị,Số lượng\nSữa A,lốc,2\nSữa A,hộp,3\n", encoding="utf-8",
    )
    (business / "prices.csv").write_text(
        "Tên sản phẩm,Đơn vị,Đơn giá\nSữa A,lốc,10k\nSữa A,hộp,không rõ\n", encoding="utf-8",
    )
    store = BusinessStore(compile_business_bundle(split, "new_shop", tmp_path / "cache"))
    args = {
        "tables": ["sales"],
        "join": {"table": "prices", "left_on": ["Tên sản phẩm", "Đơn vị"],
                 "right_on": ["Tên sản phẩm", "Đơn vị"], "columns": ["Đơn giá"]},
        "metric": {"op": "sum_product", "columns": ["Số lượng", "dim__Đơn giá"],
                   "number_kind": "qty", "second_number_kind": "money"},
    }
    all_rows = execute_tool(store, {"tool": "aggregate", "args": args})
    assert all_rows["suggested_type"] == "unanswerable"
    assert all_rows["evidence"]["invalid_money_examples"][0]["row"] == 3

    clean = execute_tool(store, {"tool": "aggregate", "args": {
        **args, "filters": [{"column": "Đơn vị", "op": "eq", "value": "lốc"}],
    }})
    assert clean["value"] == 20_000
