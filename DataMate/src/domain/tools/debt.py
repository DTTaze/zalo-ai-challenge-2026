"""Order and payment debt-flow calculations."""

from __future__ import annotations

import unicodedata
from typing import Any

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.dm_helpers import parse_datetime_scalar, to_datetime
from src.data.order_status import order_status
from src.data.payment_method import payment_method
from src.data.sales_channel import is_marketplace_channel
from src.domain.period_tools import resolve_period
from src.domain.sanitizer import round_half_up
from src.domain.tools.errors import ToolPlanError
from src.domain.tools.query_engine import (
    _STATUS_COL_CANDIDATES, _WALKIN_CUSTOMER_FOLDED, _fold_series,
    _fold_text_scalar, _identity_contains_mask, _identity_series, _identity_value_mask,
    _invalid_money_in_selection, _is_name_label_column, _numeric, _pick_canonical_label, _require_column,
    _strip_subtotal_rows,
)
from src.domain.tools.serialization import plain as _plain


_PAYMENT_METHOD_COL_CANDIDATES = (
    "phương thức thanh toán", "phuong thuc thanh toan",
    "phương thức tt", "phuong thuc tt",
    "hình thức thanh toán", "hinh thuc thanh toan", "pttt",
)
_CHANNEL_COL_CANDIDATES = ("kênh bán", "kenh ban", "bán qua", "ban qua", "kênh", "kenh")
_CUST_CODE_COL_CANDIDATES = ("mã kh", "ma kh", "số kh", "so kh", "mã khách hàng", "ma khach hang", "id kh")
_CUST_NAME_COL_CANDIDATES = ("khách hàng", "khach hang", "tên khách hàng", "ten khach hang", "bên mua", "ben mua")


def _infer_date_column(frame: pd.DataFrame, *, payment: bool) -> str | None:
    priorities = (
        ("Thời gian", "Ngày giờ thu", "Thời gian thu", "Ngày thu", "Ngày trả", "Ngày thanh toán", "Ngày")
        if payment else
        ("Thời gian", "Ngày đặt hàng", "Ngày lập", "Ngày bán", "Ngày", "Thời gian tạo")
    )
    folded = {_fold_text_scalar(column): column for column in frame.columns}
    for candidate in priorities:
        found = folded.get(_fold_text_scalar(candidate))
        if found:
            return found
    possible = [
        column for column in frame.columns
        if any(token in _fold_text_scalar(column) for token in ("ngay", "thoi gian", "date", "time"))
    ]
    return possible[0] if len(possible) == 1 else None


def debt_flow_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    catalog = store.catalog()
    order_table = args.get("order_table")
    payment_table = args.get("payment_table")
    if not order_table or not payment_table:
        raise ToolPlanError("debt_flow requires order_table and payment_table")

    required_columns = (
        "order_id_col", "payment_order_id_col", "order_total_col", "payment_amount_col",
    )
    missing = [name for name in required_columns if not isinstance(args.get(name), str) or not args[name].strip()]
    if missing:
        raise ToolPlanError(
            "debt_flow is missing required column arguments: " + ", ".join(missing)
        )

    mode = args.get("mode", "both")
    valid_modes = {"both", "debt_added", "repayment", "total_outstanding", "debtor_count", "outstanding_top_k"}
    if mode not in valid_modes:
        raise ToolPlanError(f"Unsupported debt_flow mode {mode!r}; expected one of {sorted(valid_modes)}")

    df_orders = _strip_subtotal_rows(store.read_table(order_table, catalog), group_key=args.get("order_id_col"))
    df_payments = _strip_subtotal_rows(store.read_table(payment_table, catalog), group_key=args.get("payment_order_id_col"))

    order_date_name = args.get("order_date_col") or _infer_date_column(df_orders, payment=False)
    payment_date_name = args.get("payment_date_col") or _infer_date_column(df_payments, payment=True)
    missing_dates = [
        name for name, value in (
            ("order_date_col", order_date_name), ("payment_date_col", payment_date_name),
        ) if value is None
    ]
    if missing_dates:
        raise ToolPlanError(
            "debt_flow is missing required column arguments and could not infer them: "
            + ", ".join(missing_dates)
        )

    order_id_col = _require_column(df_orders, args.get("order_id_col"))
    payment_order_id_col = _require_column(df_payments, args.get("payment_order_id_col"))
    order_date_col = _require_column(df_orders, order_date_name)
    payment_date_col = _require_column(df_payments, payment_date_name)
    order_total_col = _require_column(df_orders, args.get("order_total_col"))
    payment_amount_col = _require_column(df_payments, args.get("payment_amount_col"))

    status_col = args.get("status_col")
    if not status_col:
        found_st = [c for c in df_orders.columns if c.strip().lower() in _STATUS_COL_CANDIDATES]
        if found_st:
            status_col = found_st[0]
    if status_col:
        status_col = _require_column(df_orders, status_col)
        raw_status = df_orders[status_col]
        classified = raw_status.map(order_status)
        cancelled = classified.eq("huỷ")
        nonempty_status = raw_status.notna() & raw_status.astype("string").str.strip().ne("").fillna(False)
        unknown_status = nonempty_status & classified.isna()
        order_ids = df_orders[order_id_col]
        has_order_id = order_ids.notna() & order_ids.astype("string").str.strip().ne("").fillna(False)
        cancelled_ids = set(order_ids.loc[cancelled & has_order_id])
        unknown_ids = set(order_ids.loc[unknown_status & has_order_id])
        df_orders = df_orders.copy()
        df_orders["__dm_status_unknown__"] = order_ids.isin(unknown_ids) | (unknown_status & ~has_order_id)
        df_orders = df_orders.loc[~(order_ids.isin(cancelled_ids) | (cancelled & ~has_order_id))]
    else:
        df_orders["__dm_status_unknown__"] = False

    method_col = args.get("payment_method_col")
    if not method_col:
        found_mc = [c for c in df_orders.columns if c.strip().lower() in _PAYMENT_METHOD_COL_CANDIDATES]
        if found_mc:
            method_col = found_mc[0]
    if method_col:
        method_col = _require_column(df_orders, method_col)

    channel_col = args.get("channel_col")
    if not channel_col:
        found_ch = [c for c in df_orders.columns if c.strip().lower() in _CHANNEL_COL_CANDIDATES]
        if found_ch:
            channel_col = found_ch[0]
    if channel_col:
        channel_col = _require_column(df_orders, channel_col)
        df_orders = df_orders.loc[~df_orders[channel_col].map(is_marketplace_channel)]

    decimals = int(args.get("round_decimals", 0))
    df_orders = df_orders.copy()
    df_payments = df_payments.copy()
    df_orders["__dm_order_dt__"] = to_datetime(df_orders[order_date_col]).dt.normalize()
    df_payments["__dm_pay_dt__"] = to_datetime(df_payments[payment_date_col]).dt.normalize()
    df_orders["__dm_order_amount__"] = _numeric(df_orders[order_total_col], "money")
    df_payments["__dm_pay_amount__"] = _numeric(df_payments[payment_amount_col], "money")

    def has_key(rows: pd.DataFrame, column: str) -> pd.Series:
        raw = rows[column]
        return raw.notna() & raw.astype("string").str.strip().ne("").fillna(False)

    # A repeated order-level date may be copied within a proven order/source
    # group. Payment dates are separate events and are never forward-filled.
    dated_order_rows = df_orders.loc[has_key(df_orders, order_id_col)]
    source_scope = [column for column in ("__source_file__", "__sheet__") if column in dated_order_rows]
    group_cols = [*source_scope, order_id_col]
    grouped_dates = dated_order_rows.groupby(group_cols, dropna=False, sort=False)["__dm_order_dt__"]
    unique_dates = grouped_dates.transform("nunique")
    known_date = grouped_dates.transform("first")
    raw_order_dates = dated_order_rows[order_date_col]
    blank_source_date = raw_order_dates.isna() | raw_order_dates.astype("string").str.strip().eq("").fillna(False)
    fillable = dated_order_rows["__dm_order_dt__"].isna() & blank_source_date & unique_dates.eq(1)
    df_orders.loc[dated_order_rows.index[fillable], "__dm_order_dt__"] = known_date.loc[fillable]

    def relevant_amount(rows: pd.DataFrame, amount_col: str, numeric_col: str) -> pd.Series:
        raw = rows[amount_col]
        meaningful = raw.notna() & raw.astype("string").str.strip().ne("").fillna(False)
        return meaningful & (rows[numeric_col].isna() | rows[numeric_col].abs().gt(1e-6))

    def unanswerable_rows(affected: pd.DataFrame, reason: str) -> dict[str, Any] | None:
        if affected.empty:
            return None
        source_cols = [
            column for column in ("__source_file__", "__sheet__", "__source_row__") if column in affected
        ]
        return {
            "tool": "debt_flow", "value": None, "suggested_type": "unanswerable",
            "evidence": {
                "unanswerable_reason": reason,
                "affected_rows": len(affected),
                "sample_source_rows": affected[source_cols].head(5).to_dict("records") if source_cols else [],
            },
        }

    def missing_key(
        rows: pd.DataFrame, key_col: str, amount_col: str, numeric_col: str, reason: str,
    ) -> dict[str, Any] | None:
        affected = rows.loc[~has_key(rows, key_col) & relevant_amount(rows, amount_col, numeric_col)]
        return unanswerable_rows(affected, reason)

    def missing_date(
        rows: pd.DataFrame, date_col: str, amount_col: str, numeric_col: str,
        reason: str, *, require_amount: bool = True,
    ) -> dict[str, Any] | None:
        affected = rows.loc[
            rows[date_col].isna()
            & (relevant_amount(rows, amount_col, numeric_col) if require_amount else True)
        ]
        return unanswerable_rows(affected, reason)

    def missing_amount(rows: pd.DataFrame, numeric_col: str, reason: str) -> dict[str, Any] | None:
        return unanswerable_rows(rows.loc[rows[numeric_col].isna()], reason)

    def conflicting_orders(orders: pd.DataFrame, *, check_amount: bool = True) -> dict[str, Any] | None:
        # Dates must agree for every mode; order totals matter only when the
        # requested calculation uses them.
        groups = orders.groupby(order_id_col, sort=False)
        conflicting = groups["__dm_order_dt__"].nunique(dropna=False).gt(1)
        if check_amount:
            conflicting |= groups["__dm_order_amount__"].nunique(dropna=False).gt(1)
        if not conflicting.any():
            return None
        ids = conflicting.index[conflicting].tolist()
        return {
            "tool": "debt_flow", "value": None, "suggested_type": "unanswerable",
            "evidence": {
                "unanswerable_reason": "conflicting_order_rows",
                "conflicting_order_count": len(ids),
                "conflicting_order_ids": [str(value) for value in ids[:5]],
            },
        }

    def invalid_money(rows: pd.DataFrame, table: str, column: str) -> dict[str, Any] | None:
        invalid = _invalid_money_in_selection(
            store, rows, [table], {"op": "sum", "column": column, "number_kind": "money"},
        )
        if not invalid:
            return None
        return {"tool": "debt_flow", "value": None, "suggested_type": "unanswerable", "evidence": invalid}

    def unresolved_status(orders: pd.DataFrame) -> dict[str, Any] | None:
        unknown = orders["__dm_status_unknown__"]
        if not unknown.any():
            return None
        ids = orders.loc[unknown, order_id_col].dropna().unique()
        return {
            "tool": "debt_flow", "value": None, "suggested_type": "unanswerable",
            "evidence": {
                "unanswerable_reason": "unresolved_order_status",
                "unknown_status_orders": len(ids),
                "unknown_order_ids": [str(value) for value in ids[:5]],
            },
        }

    # Cumulative outstanding debt modes as of a cutoff date (Rulebook §4)
    if mode in {"total_outstanding", "debtor_count", "outstanding_top_k"}:
        cutoff_raw = args.get("cutoff_date")
        period = args.get("period")
        if cutoff_raw:
            cutoff_dt = pd.Timestamp(parse_datetime_scalar(cutoff_raw)).normalize()
        elif isinstance(period, dict):
            window = resolve_period(period)
            cutoff_dt = pd.Timestamp(window["to"]).normalize()
        elif args.get("as_of_date"):
            cutoff_dt = pd.Timestamp(args["as_of_date"]).normalize()
        else:
            raise ToolPlanError(f"debt_flow mode={mode!r} requires period, cutoff_date, or as_of_date")

        # Exclude COD; marketplace orders were removed for all debt modes above.
        if method_col and method_col in df_orders.columns:
            df_orders = df_orders[df_orders[method_col].map(payment_method).ne("COD")]

        unresolved = missing_date(
            df_orders, "__dm_order_dt__", order_total_col, "__dm_order_amount__", "missing_order_date",
        )
        if unresolved:
            return unresolved
        elig_orders = df_orders[df_orders["__dm_order_dt__"] <= cutoff_dt]
        unresolved = missing_key(
            elig_orders, order_id_col, order_total_col, "__dm_order_amount__", "missing_order_id",
        )
        if unresolved:
            return unresolved
        elig_orders = elig_orders.loc[has_key(elig_orders, order_id_col)]
        unresolved = unresolved_status(elig_orders)
        if unresolved:
            return unresolved
        unresolved = conflicting_orders(elig_orders)
        if unresolved:
            return unresolved
        unresolved = invalid_money(elig_orders, order_table, order_total_col)
        if unresolved:
            return unresolved
        unresolved = missing_amount(elig_orders, "__dm_order_amount__", "missing_order_total")
        if unresolved:
            return unresolved
        elig_orders = elig_orders.drop_duplicates(subset=[order_id_col], keep="first").copy()
        elig_pay = df_payments[df_payments["__dm_pay_dt__"] <= cutoff_dt]
        if not elig_orders.empty:
            potentially_related = df_payments.loc[
                df_payments[payment_order_id_col].isin(elig_orders[order_id_col])
                | ~has_key(df_payments, payment_order_id_col)
            ]
            unresolved = missing_date(
                potentially_related, "__dm_pay_dt__", payment_amount_col,
                "__dm_pay_amount__", "missing_payment_date",
            )
            if unresolved:
                return unresolved
            unresolved = missing_key(
                elig_pay, payment_order_id_col, payment_amount_col, "__dm_pay_amount__", "missing_payment_order_id",
            )
            if unresolved:
                return unresolved
        elig_pay = elig_pay.loc[has_key(elig_pay, payment_order_id_col)]
        related_payments = elig_pay[elig_pay[payment_order_id_col].isin(elig_orders[order_id_col])]
        unresolved = invalid_money(related_payments, payment_table, payment_amount_col)
        if unresolved:
            return unresolved
        unresolved = missing_amount(related_payments, "__dm_pay_amount__", "missing_payment_amount")
        if unresolved:
            return unresolved
        paid_by_oid = elig_pay.groupby(payment_order_id_col)["__dm_pay_amount__"].sum()
        elig_orders["__dm_paid__"] = elig_orders[order_id_col].map(paid_by_oid).fillna(0.0)
        elig_orders["__dm_outstanding__"] = elig_orders["__dm_order_amount__"] - elig_orders["__dm_paid__"]
        pos_orders = elig_orders[elig_orders["__dm_outstanding__"] > 1e-6].copy()

        total_out = round_half_up(float(pos_orders["__dm_outstanding__"].sum()) if len(pos_orders) else 0.0, decimals)
        ev = {
            "cutoff_date": cutoff_dt.date().isoformat(),
            "considered_orders": len(elig_orders),
            "positive_outstanding_orders": len(pos_orders),
            "total_outstanding_vnd": total_out,
        }
        if mode == "total_outstanding":
            return {"tool": "debt_flow", "value": total_out, "evidence": ev}

        # Identify customer code and customer name columns
        cust_col = args.get("customer_col")
        code_col = args.get("customer_code_col")
        if not code_col:
            found_cc = [c for c in pos_orders.columns if c.strip().lower() in _CUST_CODE_COL_CANDIDATES]
            if found_cc:
                code_col = found_cc[0]
        name_col = args.get("customer_name_col")
        if not name_col:
            found_nc = [c for c in pos_orders.columns if c.strip().lower() in _CUST_NAME_COL_CANDIDATES]
            if found_nc:
                name_col = found_nc[0]
        if cust_col:
            cust_col = _require_column(pos_orders, cust_col)
            if not code_col and cust_col.strip().lower() in _CUST_CODE_COL_CANDIDATES:
                code_col = cust_col
            elif not name_col:
                name_col = cust_col
        group_col = code_col or cust_col or name_col
        if not group_col or group_col not in pos_orders.columns:
            raise ToolPlanError("debt_flow debtor_count/outstanding_top_k requires customer_col")

        # Filter out walk-in / uncoded customers per Rulebook §3 & §4
        g_raw = pos_orders[group_col]
        g_str = g_raw.astype(str).str.strip()
        g_fold = _fold_series(g_raw)
        valid_cust_mask = (
            g_raw.notna()
            & (g_str != "")
            & ~g_str.str.lower().isin({"nan", "none", "<na>"})
            & ~g_fold.isin(_WALKIN_CUSTOMER_FOLDED)
        )
        if name_col and name_col in pos_orders.columns and name_col != group_col:
            valid_cust_mask = valid_cust_mask & ~_fold_series(pos_orders[name_col]).isin(_WALKIN_CUSTOMER_FOLDED)

        named_orders = pos_orders[valid_cust_mask].copy()
        if named_orders.empty:
            if mode == "debtor_count":
                return {"tool": "debt_flow", "value": 0, "evidence": ev}
            cols = args.get("table_columns") or ["khach_hang", "so_tien_no"]
            return {"tool": "debt_flow", "value": {"columns": cols, "rows": []}, "evidence": ev}

        if code_col and group_col == code_col:
            named_orders["__dm_cust_key__"] = named_orders[code_col].astype(str).str.strip()
        else:
            named_orders["__dm_cust_key__"] = _identity_series(named_orders[group_col])

        cust_sums = named_orders.groupby("__dm_cust_key__", sort=False)["__dm_outstanding__"].sum()
        cust_sums = cust_sums[cust_sums > 1e-6]
        ev["distinct_debtors"] = int(len(cust_sums))

        if mode == "debtor_count":
            return {"tool": "debt_flow", "value": int(len(cust_sums)), "evidence": ev}

        # Map customer codes to display names for outstanding_top_k
        name_lookup_map: dict[str, str] = {}
        cust_lookup = args.get("customer_lookup")
        if isinstance(cust_lookup, dict) and cust_lookup.get("table"):
            ldf = store.read_table(cust_lookup["table"], catalog)
            lid = _require_column(ldf, cust_lookup.get("id_col"))
            lname = _require_column(ldf, cust_lookup.get("name_col"))
            for r_id, part_df in ldf.dropna(subset=[lid, lname]).groupby(lid, sort=False):
                best = _pick_canonical_label(part_df[lname])
                if best:
                    name_lookup_map[str(r_id).strip()] = str(best)
        elif code_col and group_col == code_col:
            # Auto-detect dedicated customer master table in catalog if available
            for tkey, tmeta in catalog.items():
                if tkey.startswith("COMBINED") or tkey == order_table or tkey == payment_table:
                    continue
                tcols = tmeta.get("columns", [])
                found_lid = [c for c in tcols if c.strip().lower() in _CUST_CODE_COL_CANDIDATES]
                found_lname = [c for c in tcols if c.strip().lower() in _CUST_NAME_COL_CANDIDATES]
                if found_lid and found_lname and len(tcols) <= 10:
                    try:
                        ldf = store.read_table(tkey, catalog)
                        for r_id, part_df in ldf.dropna(subset=[found_lid[0], found_lname[0]]).groupby(found_lid[0], sort=False):
                            best = _pick_canonical_label(part_df[found_lname[0]])
                            if best:
                                name_lookup_map[str(r_id).strip()] = str(best)
                        break
                    except Exception:
                        pass

        ranked_debtors = []
        for ckey, amt in cust_sums.items():
            part = named_orders[named_orders["__dm_cust_key__"] == ckey]
            disp_name = name_lookup_map.get(str(ckey))
            if not disp_name and name_col and name_col in part.columns:
                disp_name = _pick_canonical_label(part[name_col])
            if not disp_name:
                disp_name = _pick_canonical_label(part[group_col])
            tie_key = str(ckey) if (code_col and group_col == code_col) else unicodedata.normalize("NFC", str(disp_name)).casefold()
            ranked_debtors.append({
                "name": _plain(disp_name),
                "code": tie_key,
                "amount": round_half_up(float(amt), decimals),
            })

        ranked_debtors.sort(key=lambda r: (-r["amount"], r["code"]))
        k = min(max(int(args.get("k", 3)), 1), 50)
        top_k = ranked_debtors[:k]
        out_fmt = args.get("output_format", "table")
        if out_fmt == "list":
            return {"tool": "debt_flow", "value": [r["name"] for r in top_k], "evidence": ev}
        cols = args.get("table_columns") or ["khach_hang", "so_tien_no"]
        return {
            "tool": "debt_flow",
            "value": {"columns": cols, "rows": [[r["name"], r["amount"]] for r in top_k]},
            "evidence": ev,
        }

    # Period flow modes: both, debt_added, repayment
    customer_filter = args.get("customer_filter")
    if customer_filter:
        cust_col = args.get("customer_col")
        cust_lookup = args.get("customer_lookup")
        if cust_lookup and isinstance(cust_lookup, dict):
            if not cust_col:
                raise ToolPlanError("customer_filter with customer_lookup requires customer_col on the order table")
            lookup_table = cust_lookup.get("table")
            lookup_df = store.read_table(lookup_table, catalog)
            id_col = _require_column(lookup_df, cust_lookup.get("id_col"))
            name_col = _require_column(lookup_df, cust_lookup.get("name_col"))
            matched = _identity_value_mask(lookup_df[name_col], [customer_filter])
            if not matched.any():
                matched = _identity_contains_mask(lookup_df[name_col], customer_filter)
            matched_ids = lookup_df.loc[matched, id_col].dropna().unique()
            if len(matched_ids) > 1:
                raise ToolPlanError(f"Ambiguous customer name {customer_filter!r}; use a customer code")
            cust_col = _require_column(df_orders, cust_col)
            df_orders = df_orders[df_orders[cust_col].isin(matched_ids)]
        elif cust_col:
            cust_col = _require_column(df_orders, cust_col)
            if _is_name_label_column(cust_col):
                matched = _identity_value_mask(df_orders[cust_col], [customer_filter])
                if not matched.any():
                    matched = _identity_contains_mask(df_orders[cust_col], customer_filter)
                identities = _identity_series(df_orders.loc[matched, cust_col]).dropna().unique()
                if len(identities) > 1:
                    raise ToolPlanError(f"Ambiguous customer name {customer_filter!r}; use the full name or customer code")
                df_orders = df_orders.loc[matched]
            else:
                df_orders = df_orders[_fold_series(df_orders[cust_col]).eq(_fold_text_scalar(customer_filter))]
        else:
            raise ToolPlanError("customer_filter requires customer_col on the order table")

    unresolved_methods = df_orders.iloc[0:0]
    if method_col and method_col in df_orders.columns:
        if "debt_method_values" in args:
            debt_vals = [_fold_text_scalar(x) for x in args["debt_method_values"]]
            df_orders = df_orders[_fold_series(df_orders[method_col]).isin(debt_vals)]
        else:
            classified_methods = df_orders[method_col].map(payment_method)
            unresolved_methods = df_orders.loc[classified_methods.isna()]
            df_orders = df_orders.loc[classified_methods.eq("Ghi nợ")]

    period = args.get("period")
    if not period or not isinstance(period, dict):
        raise ToolPlanError("debt_flow requires a period object")
    window = resolve_period(period)
    start_dt = pd.Timestamp(window["from"]).normalize()
    end_dt = pd.Timestamp(window["to"]).normalize()

    if not unresolved_methods.empty:
        paying_ids = set(df_payments.loc[
            df_payments["__dm_pay_dt__"].between(start_dt, end_dt), payment_order_id_col
        ])
        unknown_new = unresolved_methods["__dm_order_dt__"].between(start_dt, end_dt)
        unknown_paid = unresolved_methods[order_id_col].isin(paying_ids)
        unknown_scope = (
            unknown_new if mode == "debt_added" else
            unknown_paid if mode == "repayment" else
            unknown_new | unknown_paid
        )
        relevant_unknown = unresolved_methods.loc[unknown_scope]
        unresolved = unanswerable_rows(relevant_unknown, "unresolved_payment_method")
        if unresolved:
            return unresolved

    undated_orders = df_orders[df_orders["__dm_order_dt__"].isna()]
    if mode == "repayment":
        paying_ids = set(df_payments.loc[
            df_payments["__dm_pay_dt__"].between(start_dt, end_dt), payment_order_id_col
        ])
        undated_orders = undated_orders[undated_orders[order_id_col].isin(paying_ids)]
    unresolved = missing_date(
        undated_orders, "__dm_order_dt__", order_total_col, "__dm_order_amount__",
        "missing_order_date", require_amount=mode != "repayment",
    )
    if unresolved:
        return unresolved
    if not df_orders.empty:
        potentially_related = df_payments.loc[
            df_payments[payment_order_id_col].isin(df_orders[order_id_col])
            | ~has_key(df_payments, payment_order_id_col)
        ]
        unresolved = missing_date(
            potentially_related, "__dm_pay_dt__", payment_amount_col,
            "__dm_pay_amount__", "missing_payment_date",
        )
        if unresolved:
            return unresolved
    df_orders = df_orders.dropna(subset=["__dm_order_dt__"])
    df_payments = df_payments.dropna(subset=["__dm_pay_dt__"])
    if mode in {"both", "debt_added"}:
        unresolved = missing_key(
            df_orders[df_orders["__dm_order_dt__"].between(start_dt, end_dt)],
            order_id_col, order_total_col, "__dm_order_amount__", "missing_order_id",
        )
        if unresolved:
            return unresolved
    if not df_orders.empty:
        unresolved = missing_key(
            df_payments[df_payments["__dm_pay_dt__"].between(start_dt, end_dt)],
            payment_order_id_col, payment_amount_col, "__dm_pay_amount__", "missing_payment_order_id",
        )
        if unresolved:
            return unresolved
    df_orders = df_orders.loc[has_key(df_orders, order_id_col)]
    df_payments = df_payments.loc[has_key(df_payments, payment_order_id_col)]
    order_ids_in_period = set(df_orders.loc[
        df_orders["__dm_order_dt__"].between(start_dt, end_dt), order_id_col
    ])
    payment_ids_in_period = set(df_payments.loc[
        df_payments["__dm_pay_dt__"].between(start_dt, end_dt), payment_order_id_col
    ])
    relevant_ids = (
        order_ids_in_period if mode == "debt_added" else
        payment_ids_in_period if mode == "repayment" else
        order_ids_in_period | payment_ids_in_period
    )
    unresolved = conflicting_orders(
        df_orders[df_orders[order_id_col].isin(relevant_ids)], check_amount=mode != "repayment",
    )
    if unresolved:
        return unresolved
    df_orders = df_orders.drop_duplicates(subset=[order_id_col], keep="first")
    in_period_orders = df_orders[(df_orders["__dm_order_dt__"] >= start_dt) & (df_orders["__dm_order_dt__"] <= end_dt)]
    if mode != "repayment":
        unresolved = invalid_money(in_period_orders, order_table, order_total_col)
        if unresolved:
            return unresolved
        unresolved = missing_amount(in_period_orders, "__dm_order_amount__", "missing_order_total")
        if unresolved:
            return unresolved
    m_pay = df_payments.merge(
        df_orders[[order_id_col, "__dm_order_dt__"]].drop_duplicates(subset=[order_id_col]),
        left_on=payment_order_id_col,
        right_on=order_id_col,
        how="inner",
    )

    m_same_day = m_pay[(m_pay["__dm_pay_dt__"] == m_pay["__dm_order_dt__"]) & (m_pay[order_id_col].isin(in_period_orders[order_id_col]))]
    same_day_paid = None
    total_order_amount = None
    new_debt = None
    if mode != "repayment":
        same_day_paid = float(m_same_day["__dm_pay_amount__"].sum()) if len(m_same_day) else 0.0
        total_order_amount = float(in_period_orders["__dm_order_amount__"].sum()) if len(in_period_orders) else 0.0
        paid_on_purchase = m_same_day.groupby(order_id_col)["__dm_pay_amount__"].sum()
        unpaid_by_order = (
            in_period_orders["__dm_order_amount__"]
            - in_period_orders[order_id_col].map(paid_on_purchase).fillna(0.0)
        )
        new_debt = float(unpaid_by_order.clip(lower=0.0).sum())

    m_after_day = m_pay[
        (m_pay["__dm_pay_dt__"] > m_pay["__dm_order_dt__"])
        & (m_pay["__dm_pay_dt__"] >= start_dt)
        & (m_pay["__dm_pay_dt__"] <= end_dt)
    ]
    contributing_ids = (
        set(in_period_orders[order_id_col]) if mode == "debt_added" else
        set(m_after_day[order_id_col]) if mode == "repayment" else
        set(in_period_orders[order_id_col]) | set(m_after_day[order_id_col])
    )
    unresolved = unresolved_status(df_orders[df_orders[order_id_col].isin(contributing_ids)])
    if unresolved:
        return unresolved
    contributing_payments = (
        m_same_day if mode == "debt_added" else
        m_after_day if mode == "repayment" else
        pd.concat([m_same_day, m_after_day])
    )
    unresolved = invalid_money(contributing_payments, payment_table, payment_amount_col)
    if unresolved:
        return unresolved
    unresolved = missing_amount(contributing_payments, "__dm_pay_amount__", "missing_payment_amount")
    if unresolved:
        return unresolved
    repayment_paid = None
    if mode != "debt_added":
        repayment_paid = float(m_after_day["__dm_pay_amount__"].sum()) if len(m_after_day) else 0.0

    rounded_new = round_half_up(new_debt, decimals) if new_debt is not None else None
    rounded_repay = round_half_up(repayment_paid, decimals) if repayment_paid is not None else None

    if mode == "debt_added":
        val = rounded_new
    elif mode == "repayment":
        val = rounded_repay
    else:
        val = [rounded_new, rounded_repay]

    return {
        "tool": "debt_flow",
        "value": val,
        "evidence": {
            "period": {"from": start_dt.date().isoformat(), "to": end_dt.date().isoformat()},
            "in_period_debt_orders": len(in_period_orders),
            "order_total_sum": total_order_amount,
            "same_day_paid_sum": same_day_paid,
            "new_debt_added": rounded_new,
            "repayment_received": rounded_repay,
        },
    }
