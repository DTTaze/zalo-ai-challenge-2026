"""Standalone period and as-of-date tools."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pandas as pd

from src.data.as_of import lot_inventory_as_of, phone_debt_as_of
from src.data.data_store import BusinessStore
from src.data.dm_helpers import to_datetime
from src.data.order_status import order_status
from src.domain.period_tools import resolve_period
from src.domain.tools.errors import ToolPlanError
from src.domain.tools.phone_debt import mapped_phone_debt_as_of
from src.domain.tools.query_engine import _numeric, _require_column
from src.domain.tools.serialization import plain


def resolve_period_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    return {"tool": "resolve_period", "value": resolve_period(args)}


def _generic_lot_inventory(store: BusinessStore, catalog: dict[str, Any], args: dict[str, Any], cutoff: date) -> dict[str, Any]:
    """Reconstruct a lot balance from explicitly mapped receipt and movement fields."""
    def source_values(frame: pd.DataFrame, direct: Any, lookup: Any, field: str) -> pd.Series:
        if direct:
            if lookup:
                raise ToolPlanError(f"{field}: choose a source column or lookup")
            return frame[_require_column(frame, direct)]
        if not isinstance(lookup, dict):
            raise ToolPlanError(f"{field} requires a source column or lookup")
        if any(not isinstance(lookup.get(key), str) for key in ("table", "left_on", "right_on", "column")):
            raise ToolPlanError(f"{field} lookup requires table, left_on, right_on, column")
        other = store.read_table(lookup["table"], catalog)
        left = _require_column(frame, lookup["left_on"])
        right = _require_column(other, lookup["right_on"])
        value = _require_column(other, lookup["column"])
        known = other.loc[other[right].notna(), [right, value]].drop_duplicates()
        if known[right].duplicated().any():
            raise ToolPlanError(f"{field} lookup has multiple values for one key")
        return frame[left].map(known.set_index(right)[value])

    required = (
        "lots_table", "movements_table", "lot_id_col", "received_quantity_col",
        "movement_lot_id_col", "sold_quantity_col",
    )
    missing = [key for key in required if not isinstance(args.get(key), str) or not args[key].strip()]
    if missing:
        raise ToolPlanError(f"lot_inventory_as_of requires mapped fields: {missing}")
    lots = store.read_table(args["lots_table"], catalog)
    moves = store.read_table(args["movements_table"], catalog)
    lot_id = _require_column(lots, args["lot_id_col"])
    received_qty = _require_column(lots, args["received_quantity_col"])
    move_lot_id = _require_column(moves, args["movement_lot_id_col"])
    sold_qty = _require_column(moves, args["sold_quantity_col"])
    sku_col = _require_column(lots, args["sku_col"]) if args.get("sku_col") else None
    expiry_col = _require_column(lots, args["expiry_date_col"]) if args.get("expiry_date_col") else None
    cost_col = _require_column(lots, args["unit_cost_col"]) if args.get("unit_cost_col") else None
    return_qty_col = _require_column(moves, args["return_quantity_col"]) if args.get("return_quantity_col") else None
    received_dates = source_values(lots, args.get("received_date_col"), args.get("receipt_date_lookup"), "receipt date")
    sale_dates = source_values(moves, args.get("sale_date_col"), args.get("sale_date_lookup"), "sale date")
    return_dates = source_values(moves, args.get("return_date_col"), args.get("return_date_lookup"), "return date") if args.get("return_date_col") or args.get("return_date_lookup") else None
    statuses = source_values(moves, args.get("status_col"), args.get("status_lookup"), "order status") if args.get("status_col") or args.get("status_lookup") else None
    if args.get("sku") is not None and not sku_col:
        raise ToolPlanError("sku filter requires sku_col")
    if args.get("expiry_days") is not None and not expiry_col:
        raise ToolPlanError("expiry_days filter requires expiry_date_col")
    if return_dates is not None and not return_qty_col:
        raise ToolPlanError("return_date_col requires return_quantity_col")
    if lots[lot_id].isna().any() or lots[lot_id].astype("string").str.strip().eq("").any():
        raise ToolPlanError("lot_id_col contains blank lot keys")
    if lots[lot_id].duplicated().any():
        raise ToolPlanError("lot_id_col must be unique in lots_table")
    lots = lots.copy()
    if args.get("sku") is not None:
        lots = lots.loc[lots[sku_col].astype("string").eq(str(args["sku"]))].copy()
    if args.get("expiry_days") is not None:
        days = int(args["expiry_days"])
        if days < 0:
            raise ToolPlanError("expiry_days must be nonnegative")
        expiry = to_datetime(lots[expiry_col]).dt.normalize()
        lots = lots.loc[expiry.between(pd.Timestamp(cutoff), pd.Timestamp(cutoff + timedelta(days=days)))].copy()
    if args.get("sku") is None and args.get("expiry_days") is None:
        unlinked = moves.loc[moves[move_lot_id].notna() & ~moves[move_lot_id].isin(lots[lot_id])]
        unlinked_on = to_datetime(sale_dates.loc[unlinked.index]).dt.normalize()
        unlinked = unlinked.loc[unlinked_on.le(pd.Timestamp(cutoff)) | unlinked_on.isna()]
        if not unlinked.empty:
            return {"tool": "lot_inventory_as_of", "value": None, "suggested_type": "unanswerable",
                    "evidence": {"unanswerable_reason": "unlinked_lot_movements",
                                 "affected_rows": len(unlinked)}}
    moves = moves.loc[moves[move_lot_id].isin(lots[lot_id])].copy()
    received_on = to_datetime(received_dates.loc[lots.index]).dt.normalize()
    received_amount = _numeric(lots[received_qty], "qty")
    sold_on = to_datetime(sale_dates.loc[moves.index]).dt.normalize()
    sold_amount = _numeric(moves[sold_qty], "qty")
    returned_amount = _numeric(moves[return_qty_col], "qty") if return_qty_col else pd.Series(0.0, index=moves.index)
    return_on = to_datetime(return_dates.loc[moves.index]).dt.normalize() if return_dates is not None else pd.Series(pd.NaT, index=moves.index)
    if statuses is not None:
        raw_status = statuses.loc[moves.index]
        classified = raw_status.map(order_status)
        cancelled = classified.eq("huỷ")
        status_unknown = classified.isna()
    else:
        cancelled = pd.Series(False, index=moves.index)
        status_unknown = pd.Series(False, index=moves.index)
    cutoff_ts = pd.Timestamp(cutoff)
    relevant_sale = ~cancelled & sold_on.le(cutoff_ts)
    relevant_return = ~cancelled & returned_amount.gt(0) & return_on.le(cutoff_ts)
    issues = {
        "missing_receipt_date": int(received_on.isna().sum()),
        "missing_receipt_quantity": int((received_on.le(cutoff_ts) & received_amount.isna()).sum()),
        "missing_sale_date": int((~cancelled & sold_on.isna() & sold_amount.gt(0)).sum()),
        "missing_sale_quantity": int((relevant_sale & sold_amount.isna()).sum()),
        "missing_return_date": int((~cancelled & returned_amount.gt(0) & return_on.isna() & sold_on.le(cutoff_ts)).sum()),
        "missing_return_quantity": int((relevant_sale & returned_amount.isna()).sum()) if return_qty_col else 0,
        "unknown_order_status": int((status_unknown & (sold_on.le(cutoff_ts) | sold_on.isna())).sum()),
    }
    issues = {key: count for key, count in issues.items() if count}
    if issues:
        return {"tool": "lot_inventory_as_of", "value": None, "suggested_type": "unanswerable",
                "evidence": {"unanswerable_reason": next(iter(issues)), "issues": issues}}
    eligible = lots.loc[received_on.le(cutoff_ts)].copy()
    sold_by_lot = sold_amount.loc[relevant_sale].groupby(moves.loc[relevant_sale, move_lot_id]).sum()
    returned_by_lot = returned_amount.loc[relevant_return].groupby(moves.loc[relevant_return, move_lot_id]).sum()
    balance = received_amount.loc[eligible.index] - eligible[lot_id].map(sold_by_lot).fillna(0)
    balance += eligible[lot_id].map(returned_by_lot).fillna(0)
    if balance.lt(0).any():
        return {"tool": "lot_inventory_as_of", "value": None, "suggested_type": "unanswerable",
                "evidence": {"unanswerable_reason": "negative_lot_balance",
                             "sample_lot_codes": eligible.loc[balance.lt(0), lot_id].astype(str).head(5).tolist()}}
    positive = balance.gt(0)
    cost = None
    if cost_col:
        unit_cost = _numeric(eligible.loc[positive, cost_col], "money")
        if unit_cost.isna().any():
            return {"tool": "lot_inventory_as_of", "value": None, "suggested_type": "unanswerable",
                    "evidence": {"unanswerable_reason": "missing_unit_cost"}}
        cost = float((balance.loc[positive] * unit_cost).sum())
    return {"tool": "lot_inventory_as_of", "value": plain({
        "lots": int(positive.sum()), "quantity": float(balance.loc[positive].sum()), "cost": cost,
    })}


def lot_inventory_as_of_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    catalog = store.catalog()
    cutoff = date.fromisoformat(args["as_of_date"])
    if args.get("lots_table") or args.get("movements_table"):
        return _generic_lot_inventory(store, catalog, args, cutoff)
    if "LoHang_ChiTiet" not in catalog:
        raise ToolPlanError("lot_inventory_as_of requires normalized lot data")
    pos = "chi_tiet_don_lo" in catalog
    lots = lot_inventory_as_of(lambda name: store.read_table(name, catalog), cutoff.isoformat(), pos=pos)
    if args.get("sku") is not None:
        lots = lots.loc[lots["MaHangHoa" if pos else "Mã SKU"].eq(str(args["sku"]))]
    if args.get("expiry_days") is not None:
        end = cutoff + timedelta(days=int(args["expiry_days"]))
        lots = lots.loc[lots["Hạn dùng chuẩn"].astype("string").between(cutoff.isoformat(), end.isoformat())]
    unknown_lots = lots.loc[lots["Số lượng tồn quy đổi"].isna()]
    if not unknown_lots.empty:
        lot_col = "MaLo" if pos else "Mã lô"
        return {"tool": "lot_inventory_as_of", "value": None, "suggested_type": "unanswerable",
                "evidence": {
                    "unanswerable_reason": "missing_return_date",
                    "reason": "Thiếu ngày trả hàng để xác định tồn tại mốc hỏi",
                    "affected_lots": len(unknown_lots),
                    "sample_lot_codes": unknown_lots[lot_col].astype(str).head(5).tolist(),
                }}
    lots = lots.loc[lots["Số lượng tồn quy đổi"].gt(0)]
    return {"tool": "lot_inventory_as_of", "value": plain({
        "lots": len(lots), "quantity": lots["Số lượng tồn quy đổi"].sum(),
        "cost": lots["Tiền vốn lô tồn"].sum() if pos and lots["Tiền vốn lô tồn"].notna().all() else None,
    })}


def phone_debt_as_of_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    if args.get("contracts_table") or args.get("payments_table"):
        return mapped_phone_debt_as_of(store, args)
    balances, schedule = phone_debt_as_of(store.read_table, args["as_of_date"])
    if args.get("order_id") is not None:
        key = str(args["order_id"])
        balances = balances.loc[balances["Khóa đơn"].eq(key)]
        schedule = schedule.loc[schedule["Khóa đơn"].eq(key)]
    overdue = schedule.loc[schedule["Quá hạn"]]
    return {"tool": "phone_debt_as_of", "value": plain({
        "outstanding": balances["Tiền còn nợ"].sum(),
        "outstanding_orders": len(balances),
        "overdue_periods": len(overdue),
        "overdue_amount": overdue["Tiền kỳ còn thiếu"].sum(),
    })}
