"""A source mapped lot flow works without the public export schema."""

import pickle

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.query_tools import execute_tool


def _store(tmp_path, lots, moves):
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"receipts": lots, "sales_lots": moves}, "combined_tables": {}}, stream)
    return BusinessStore({"bundle_pkl": str(path)})


def test_generic_lot_balance_uses_dated_movements_and_scoped_return_evidence(tmp_path):
    lots = pd.DataFrame({
        "Lot": ["L1", "L2"], "Received": ["2026-01-01", "2026-01-01"],
        "Qty": [10, 8], "SKU": ["A", "B"], "UnitCost": [5, 7],
    })
    moves = pd.DataFrame({
        "Lot": ["L1", "L1", "L2"],
        "SoldOn": ["2026-01-02", "2026-02-01", "2026-01-02"],
        "SoldQty": [3, 2, 2], "ReturnedQty": [1, 0, 1],
        "ReturnedOn": ["2026-01-05", None, None],
        "Status": ["completed", "completed", "completed"],
    })
    store = _store(tmp_path, lots, moves)
    base = {
        "tool": "lot_inventory_as_of", "args": {
            "lots_table": "receipts", "movements_table": "sales_lots", "lot_id_col": "Lot",
            "received_date_col": "Received", "received_quantity_col": "Qty",
            "movement_lot_id_col": "Lot", "sale_date_col": "SoldOn",
            "sold_quantity_col": "SoldQty", "return_quantity_col": "ReturnedQty",
            "return_date_col": "ReturnedOn", "status_col": "Status",
            "sku_col": "SKU", "unit_cost_col": "UnitCost",
        },
    }
    before_return = execute_tool(store, {**base, "args": {**base["args"], "as_of_date": "2026-01-03", "sku": "A"}})
    assert before_return["value"] == {"lots": 1, "quantity": 7, "cost": 35}
    after_return = execute_tool(store, {**base, "args": {**base["args"], "as_of_date": "2026-01-06", "sku": "A"}})
    assert after_return["value"] == {"lots": 1, "quantity": 8, "cost": 40}
    unknown = execute_tool(store, {**base, "args": {**base["args"], "as_of_date": "2026-01-06"}})
    assert unknown["suggested_type"] == "unanswerable"
    assert unknown["evidence"]["unanswerable_reason"] == "missing_return_date"


def test_generic_lot_balance_rejects_unlinked_and_negative_movements(tmp_path):
    lots = pd.DataFrame({"Lot": ["L1"], "Received": ["2026-01-01"], "Qty": [5]})
    moves = pd.DataFrame({"Lot": ["L1", "L2"], "SoldOn": ["2026-01-02"] * 2, "SoldQty": [6, 1]})
    args = {
        "as_of_date": "2026-01-03", "lots_table": "receipts", "movements_table": "sales_lots",
        "lot_id_col": "Lot", "received_date_col": "Received", "received_quantity_col": "Qty",
        "movement_lot_id_col": "Lot", "sale_date_col": "SoldOn", "sold_quantity_col": "SoldQty",
    }
    unlinked = execute_tool(_store(tmp_path, lots, moves), {"tool": "lot_inventory_as_of", "args": args})
    assert unlinked["evidence"]["unanswerable_reason"] == "unlinked_lot_movements"
    negative = execute_tool(_store(tmp_path, lots, moves.iloc[:1]), {"tool": "lot_inventory_as_of", "args": args})
    assert negative["evidence"]["unanswerable_reason"] == "negative_lot_balance"


def test_generic_lot_dates_resolve_through_unique_reference_tables(tmp_path):
    lots = pd.DataFrame({"Lot": ["L1"], "Receipt": ["R1"], "Qty": [10]})
    moves = pd.DataFrame({"Lot": ["L1"], "Order": ["O1"], "SoldQty": [3], "ReturnedQty": [1]})
    receipts = pd.DataFrame({"Receipt": ["R1"], "Received": ["2026-01-01"]})
    orders = pd.DataFrame({"Order": ["O1"], "SoldOn": ["2026-01-02"], "Status": ["completed"]})
    returns = pd.DataFrame({"Order": ["O1"], "ReturnedOn": ["2026-01-05"]})
    path = tmp_path / "lookup_bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {
            "receipts": lots, "sales_lots": moves, "receipt_headers": receipts,
            "orders": orders, "returns": returns,
        }, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path)})
    args = {
        "as_of_date": "2026-01-06", "lots_table": "receipts", "movements_table": "sales_lots",
        "lot_id_col": "Lot", "received_quantity_col": "Qty", "movement_lot_id_col": "Lot",
        "sold_quantity_col": "SoldQty", "return_quantity_col": "ReturnedQty",
        "receipt_date_lookup": {"table": "receipt_headers", "left_on": "Receipt", "right_on": "Receipt", "column": "Received"},
        "sale_date_lookup": {"table": "orders", "left_on": "Order", "right_on": "Order", "column": "SoldOn"},
        "status_lookup": {"table": "orders", "left_on": "Order", "right_on": "Order", "column": "Status"},
        "return_date_lookup": {"table": "returns", "left_on": "Order", "right_on": "Order", "column": "ReturnedOn"},
    }
    result = execute_tool(store, {"tool": "lot_inventory_as_of", "args": args})
    assert result["value"] == {"lots": 1, "quantity": 8, "cost": None}
