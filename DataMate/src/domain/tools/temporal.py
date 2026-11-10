"""Standalone period and as-of-date tools."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from src.data.as_of import lot_inventory_as_of, phone_debt_as_of
from src.data.data_store import BusinessStore
from src.domain.period_tools import resolve_period
from src.domain.tools.errors import ToolPlanError
from src.domain.tools.serialization import plain


def resolve_period_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    return {"tool": "resolve_period", "value": resolve_period(args)}


def lot_inventory_as_of_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    catalog = store.catalog()
    if "LoHang_ChiTiet" not in catalog:
        raise ToolPlanError("lot_inventory_as_of requires normalized lot data")
    pos = "chi_tiet_don_lo" in catalog
    cutoff = date.fromisoformat(args["as_of_date"])
    lots = lot_inventory_as_of(lambda name: store.read_table(name, catalog), cutoff.isoformat(), pos=pos)
    if args.get("sku") is not None:
        lots = lots.loc[lots["MaHangHoa" if pos else "Mã SKU"].eq(str(args["sku"]))]
    if args.get("expiry_days") is not None:
        end = cutoff + timedelta(days=int(args["expiry_days"]))
        lots = lots.loc[lots["Hạn dùng chuẩn"].astype("string").between(cutoff.isoformat(), end.isoformat())]
    if lots["Số lượng tồn quy đổi"].isna().any():
        return {"tool": "lot_inventory_as_of", "value": None, "suggested_type": "unanswerable",
                "evidence": {"reason": "Thiếu ngày trả hàng để xác định tồn tại mốc hỏi"}}
    lots = lots.loc[lots["Số lượng tồn quy đổi"].gt(0)]
    return {"tool": "lot_inventory_as_of", "value": plain({
        "lots": len(lots), "quantity": lots["Số lượng tồn quy đổi"].sum(),
        "cost": lots["Tiền vốn lô tồn"].sum() if pos and lots["Tiền vốn lô tồn"].notna().all() else None,
    })}


def phone_debt_as_of_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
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
