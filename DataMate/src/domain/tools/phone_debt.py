"""Point-in-time debt from explicitly mapped contract and payment ledgers."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.dm_helpers import to_datetime
from src.domain.tools.errors import ToolDataError, ToolPlanError
from src.domain.tools.query_engine import _numeric, _require_column
from src.domain.tools.serialization import plain


def _order_key(value: Any) -> str | None:
    if pd.isna(value):
        return None
    key = str(value).strip()
    if not key:
        return None
    stt = re.fullmatch(r"(?i)STT\s*[:#]?\s*(\d+)", key)
    if stt:
        return stt.group(1)
    return key[:-2] if re.fullmatch(r"\d+\.0", key) else key


def mapped_phone_debt_as_of(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    """Use source contracts, payments and optional installment fields without shop IDs."""
    required = ("contracts_table", "order_id_col", "purchase_date_col", "payment_date_col", "payment_amount_col")
    missing = [key for key in required if not isinstance(args.get(key), str) or not args[key].strip()]
    if missing:
        raise ToolPlanError(f"phone_debt_as_of requires mapped fields: {missing}")
    if not args.get("initial_debt_col") and not (args.get("total_col") and args.get("down_payment_col")):
        raise ToolPlanError("Provide initial_debt_col or total_col and down_payment_col")
    schedule_fields = ("installment_count_col", "installment_amount_col", "due_day_col")
    if any(args.get(name) for name in schedule_fields) and not all(args.get(name) for name in schedule_fields):
        raise ToolPlanError("Installment schedule needs count, amount and due-day columns")

    catalog = store.catalog()
    cutoff = pd.Timestamp(date.fromisoformat(args["as_of_date"]))
    contracts = store.read_table(args["contracts_table"], catalog)
    payments = store.read_table(args.get("payments_table") or args["contracts_table"], catalog)
    contract_id_col = _require_column(contracts, args["order_id_col"])
    payment_id_col = _require_column(payments, args.get("payment_order_id_col") or args["order_id_col"])
    purchase_col = _require_column(contracts, args["purchase_date_col"])
    payment_date_col = _require_column(payments, args["payment_date_col"])
    payment_amount_col = _require_column(payments, args["payment_amount_col"])
    initial_col = _require_column(contracts, args["initial_debt_col"]) if args.get("initial_debt_col") else None
    total_col = _require_column(contracts, args["total_col"]) if args.get("total_col") and not initial_col else None
    down_col = _require_column(contracts, args["down_payment_col"]) if args.get("down_payment_col") and not initial_col else None
    schedule_cols = {name: _require_column(contracts, args[name]) for name in schedule_fields} if all(args.get(name) for name in schedule_fields) else {}

    contract_keys = contracts[contract_id_col].map(_order_key)
    payment_keys = payments[payment_id_col].map(_order_key)
    if args.get("ffill_order_id"):
        contract_keys = contract_keys.ffill()
        payment_keys = payment_keys.ffill()
    selected_key = _order_key(args["order_id"]) if args.get("order_id") is not None else None
    all_contract_keys = set(contract_keys.dropna())
    contract_values = contracts[purchase_col].notna() | (
        contracts[initial_col].notna() if initial_col else contracts[total_col].notna() | contracts[down_col].notna()
    )
    missing_contract_keys = contract_keys.isna() & contract_values
    if missing_contract_keys.any():
        raise ToolDataError("contract_without_order_id", {"affected_rows": int(missing_contract_keys.sum())})
    payment_dates = to_datetime(payments[payment_date_col]).dt.normalize()
    payment_amounts = _numeric(payments[payment_amount_col], "money")
    source_events = payments[payment_date_col].notna() | payments[payment_amount_col].notna()
    in_scope_events = source_events & (payment_dates.le(cutoff) | payment_dates.isna())
    orphan = payment_keys.isna() & in_scope_events
    if orphan.any():
        raise ToolDataError("payment_without_order_id", {"affected_rows": int(orphan.sum())})
    unlinked = payment_keys.notna() & ~payment_keys.isin(all_contract_keys) & in_scope_events
    if selected_key is not None:
        unlinked &= payment_keys.eq(selected_key)
    if unlinked.any():
        raise ToolDataError("payment_without_contract", {
            "affected_rows": int(unlinked.sum()), "sample_order_ids": payment_keys.loc[unlinked].head(5).tolist(),
        })
    if selected_key is not None:
        contract_keys = contract_keys.where(contract_keys.eq(selected_key))
        payment_keys = payment_keys.where(payment_keys.eq(selected_key))
    purchase_dates = to_datetime(contracts[purchase_col]).dt.normalize()
    initial_amounts = _numeric(contracts[initial_col], "money") if initial_col else (
        _numeric(contracts[total_col], "money") - _numeric(contracts[down_col], "money")
    )
    def one_value(series: pd.Series, key: str, field: str) -> Any:
        values = series.dropna().drop_duplicates()
        if len(values) != 1:
            reason = "missing_contract_value" if values.empty else "conflicting_contract_values"
            raise ToolDataError(reason, {"order_id": key, "field": field, "observed_values": plain(values.head(5).tolist())})
        return values.iloc[0]

    eligible: dict[str, tuple[pd.Timestamp, float, pd.DataFrame]] = {}
    for key, group in contracts.loc[contract_keys.notna()].groupby(contract_keys.dropna(), sort=False):
        purchased = one_value(purchase_dates.loc[group.index], key, purchase_col)
        if purchased > cutoff:
            continue
        amount = float(one_value(initial_amounts.loc[group.index], key, initial_col or "initial_debt"))
        if amount < 0:
            raise ToolDataError("negative_initial_debt", {"order_id": key, "amount": amount})
        eligible[key] = (purchased, amount, group)

    paid_by_order: dict[str, float] = {}
    for index, key in payment_keys.items():
        if key not in eligible:
            continue
        paid_on = payment_dates.at[index]
        amount = payment_amounts.at[index]
        has_source_event = pd.notna(payments.at[index, payment_date_col]) or pd.notna(payments.at[index, payment_amount_col])
        if not has_source_event:
            continue
        if pd.isna(paid_on):
            raise ToolDataError("missing_payment_date", {"order_id": key, "payment_row": int(index) if isinstance(index, int) else str(index)})
        if paid_on > cutoff or paid_on <= eligible[key][0]:
            continue
        if pd.isna(amount):
            raise ToolDataError("missing_payment_amount", {"order_id": key, "payment_date": paid_on.date().isoformat()})
        if amount < 0:
            raise ToolDataError("negative_payment_amount", {"order_id": key, "payment_date": paid_on.date().isoformat()})
        paid_by_order[key] = paid_by_order.get(key, 0.0) + float(amount)

    outstanding = 0.0
    outstanding_orders = 0
    overdue_periods = 0
    overdue_amount = 0.0
    for key, (purchased, initial, group) in eligible.items():
        paid = paid_by_order.get(key, 0.0)
        balance = initial - paid
        if balance < -0.01:
            raise ToolDataError("overpaid_contract", {"order_id": key, "initial_debt": initial, "paid_after_purchase": paid})
        if balance > 0.01:
            outstanding += balance
            outstanding_orders += 1
        if not schedule_cols:
            continue
        count = float(one_value(_numeric(group[schedule_cols["installment_count_col"]], "qty"), key, "installment_count"))
        amount = float(one_value(_numeric(group[schedule_cols["installment_amount_col"]], "money"), key, "installment_amount"))
        due_day = float(one_value(_numeric(group[schedule_cols["due_day_col"]], "qty"), key, "due_day"))
        if count <= 0 or not count.is_integer() or amount <= 0 or due_day < 1 or due_day > 31 or not due_day.is_integer():
            raise ToolDataError("invalid_installment_schedule", {"order_id": key})
        preceding = 0.0
        for period in range(1, int(count) + 1):
            month = (purchased + pd.DateOffset(months=period)).replace(day=1)
            due = month.replace(day=min(int(due_day), month.days_in_month))
            remaining = max(0.0, amount - max(0.0, paid - preceding))
            if due < cutoff and remaining > 0.01:
                overdue_periods += 1
                overdue_amount += remaining
            preceding += amount

    return {"tool": "phone_debt_as_of", "value": plain({
        "outstanding": outstanding, "outstanding_orders": outstanding_orders,
        "overdue_periods": overdue_periods, "overdue_amount": overdue_amount,
    }), "evidence": {"contracts_table": args["contracts_table"], "payments_table": args.get("payments_table") or args["contracts_table"],
                    "eligible_contracts": len(eligible)}}
