"""Verifier / Abstention Gatekeeper for DataMate.

Acts as an independent functional agent at the end of the inference pipeline:
- Validates consistency between question intent, rulebook constraints, and tool evidence.
- Calculates an empirical risk score.
- Enforces safe abstention (0 points) whenever high risk of penalty (-1 point) is detected.
"""
from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger("datamate.verifier")

# Keywords indicating active business performance where an answer of 0 is highly suspicious
_SUSPICIOUS_ZERO_TERMS = (
    "hôm nay", "hôm qua", "bữa nay", "bữa qua", "hom ni", "bua ni",
    "doanh thu", "số đơn", "mấy đơn", "bao nhiêu đơn", "bao nhiêu khách",
    "còn nợ", "công nợ", "bán được", "thu về"
)


class VerificationResult:
    def __init__(self, is_safe: bool, final_pred: dict[str, Any], reason: str = "") -> None:
        self.is_safe = is_safe
        self.final_pred = final_pred
        self.reason = reason


def verify_decision(
    question_id: str,
    raw_pred: dict[str, Any],
    question: str,
    normalized_q: str,
    last_result: dict[str, Any] | None,
    attempts: list[dict[str, Any]],
) -> VerificationResult:
    """Evaluate whether the predicted answer is grounded, consistent with rules, or should abstain."""
    pred = dict(raw_pred)
    pred_type = pred.get("type")
    answer = pred.get("answer")
    q_lower = f"{question} {normalized_q}".lower()

    # Rule 0: Already abstained or unanswerable
    if pred_type in {"abstain", "unanswerable"}:
        return VerificationResult(True, pred, "Explicit safe answer")

    # Gate 1: Check Suspicious Zero on Active Operating Queries
    # In batch evaluation, 0 was predicted ~10 times due to date filter mismatch (YYYY-MM-DD vs DD/MM/YYYY)
    if pred_type == "number" and answer == 0:
        is_active_query = any(term in q_lower for term in _SUSPICIOUS_ZERO_TERMS)
        ev = (last_result or {}).get("evidence") or {}
        # If evidence shows 0 rows matched in the period on an active business day
        if is_active_query and not ev.get("outside_data_range"):
            matched_days = ev.get("days_with_valid_sales")
            matched_rows = ev.get("matched_rows")
            if matched_days == 0 or matched_rows == 0:
                logger.warning(
                    "%s: Verifier detected suspicious zero on active query (%r). Enforcing safe abstain.",
                    question_id, question
                )
                pred["type"] = "abstain"
                pred.pop("answer", None)
                return VerificationResult(False, pred, "Suspicious zero due to empty filter match; abstained to prevent -1 penalty")

    # Gate 2: Percent Out of Bounds Check
    if pred_type == "percent" and isinstance(answer, (int, float)):
        # Percentages > 10000% or < -100% (unless specific multi-year surge) are almost always formula errors
        if float(answer) > 10000.0 or float(answer) < -100.0:
            logger.warning("%s: Verifier detected out-of-bounds percentage (%s). Forcing abstain.", question_id, answer)
            pred["type"] = "abstain"
            pred.pop("answer", None)
            return VerificationResult(False, pred, f"Percentage {answer}% out of sane bounds")

    # Gate 3: Best Seller Metric Guardrail (Rulebook §3)
    # Bán chạy nhất = Số lượng (Quy ra ĐV lẻ), tuyệt đối không dùng Doanh thu
    is_best_seller_q = any(k in q_lower for k in ("bán chạy nhất", "bán nhiều nhất", "top hàng bán chạy", "món bán chạy"))
    if is_best_seller_q and attempts:
        for att in attempts:
            dec = att.get("decision") or {}
            args = dec.get("args") or {}
            metric = args.get("metric") or {}
            metric_col = str(metric.get("column", "")).lower()
            if any(m in metric_col for m in ("thành tiền", "thanh tien", "tổng tiền", "tong tien", "doanh thu")):
                logger.warning(
                    "%s: Verifier caught best seller ranked by revenue instead of quantity (%s).",
                    question_id, metric_col
                )
                # If model used revenue for best seller, this is a confirmed error under Rulebook §3.
                # Safe abstain prevents -1 penalty!
                pred["type"] = "abstain"
                pred.pop("answer", None)
                return VerificationResult(False, pred, "Best seller ranked by revenue violates Rulebook §3; abstained")

    # Gate 4: Table Format & Column Sanity (Rulebook §4)
    if pred_type == "table":
        table_data = answer if isinstance(answer, dict) else {}
        rows = table_data.get("rows")
        if not rows or not isinstance(rows, list) or len(rows) == 0:
            logger.warning("%s: Table answer has empty rows. Forcing abstain.", question_id)
            pred["type"] = "abstain"
            pred.pop("answer", None)
            return VerificationResult(False, pred, "Empty table rows")

    # Gate 5: List Format Sanity
    if pred_type == "list":
        if not isinstance(answer, list) or len(answer) == 0:
            pred["type"] = "abstain"
            pred.pop("answer", None)
            return VerificationResult(False, pred, "Empty list answer")

    return VerificationResult(True, pred, "Verified OK")

