"""Compatibility facade for validated, deterministic DataMate query tools."""

from __future__ import annotations

from typing import Any

from src.data.data_store import BusinessStore
from src.domain.tools.debt import (
    _PAYMENT_METHOD_COL_CANDIDATES,
    _CHANNEL_COL_CANDIDATES,
    _CUST_CODE_COL_CANDIDATES,
    _CUST_NAME_COL_CANDIDATES,
    debt_flow_tool as _debt_flow,
)
from src.domain.tools.errors import ToolDataError, ToolPlanError
# Keep the old helper imports available while callers migrate to query_engine.
from src.domain.tools.query_engine import (
    _METRICS,
    _FILTERS,
    _norm_ws_scalar,
    _fold_text_scalar,
    _require_column,
    _numeric,
    _norm_ws_series,
    _fold_series,
    _pick_canonical_label,
    _SUBTOTAL_PREFIXES,
    _SUBTOTAL_EXACT,
    _INTERNAL_META_COLS,
    _QTY_COL_CANDIDATES,
    _ORDER_ID_COL_CANDIDATES,
    _STATUS_COL_CANDIDATES,
    _TIME_COL_CANDIDATES,
    _WALKIN_CUSTOMER_FOLDED,
    _SERVICE_FEE_FOLDED,
    _CANCEL_PATTERNS,
    _RETURN_PATTERNS,
    _strip_subtotal_rows,
    _filters_request_negative_qty,
    _global_negative_return_orders,
    _strip_negative_return_log_rows,
    _load_tables,
    _extract_hour_scalar,
    _extract_hour_series,
    _resolve_shift_bounds,
    _apply_shift,
    _apply_filters,
    _apply_period,
    _metric_series,
    _aggregate,
    _base_query,
    _unsupported_metric,
)
from src.domain.tools.ranking import rank_tool as _rank
from src.domain.tools.registry import TOOL_REGISTRY
from src.domain.tools.revenue import _REVENUE_CLEAN_MODES, revenue_clean_tool as _revenue_clean
from src.domain.tools.serialization import plain as _plain




def execute_tool(store: BusinessStore, plan: dict[str, Any]) -> dict[str, Any]:
    """Execute one whitelisted plan and return a compact result with provenance."""
    if not isinstance(plan, dict) or not isinstance(plan.get("args"), dict):
        raise ToolPlanError("Plan must contain an args object")
    tool = plan.get("tool")
    args = plan["args"]
    spec = TOOL_REGISTRY.get(tool) if isinstance(tool, str) else None
    if spec is None:
        raise ToolPlanError(f"Unsupported tool {tool!r}")
    try:
        return spec.handler(store, args)
    except ToolDataError as error:
        return {"tool": tool, "value": None, "suggested_type": "unanswerable", "evidence": error.evidence}
