"""Strict Rulebook §9 answer sanitizer & format validator."""

from __future__ import annotations

import math
import re
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

VALID_TYPES = frozenset({
    "number",
    "percent",
    "string",
    "date",
    "boolean",
    "list",
    "table",
    "unanswerable",
    "abstain",
})

_DMY_RE = re.compile(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$")
_MY_RE = re.compile(r"^(\d{1,2})[/-](\d{4})$")
_YMD_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_YM_RE = re.compile(r"^(\d{4})-(\d{1,2})$")

# Self-inflicted script error phrases that must become abstain (0) rather than bogus unanswerable (-1)
_BOGUS_UNANSWERABLE_PHRASES = (
    "without accessing the actual data",
    "not identifiable from the provided",
    "không thể xác định tên cột",
    "không đọc được file",
    "keyerror",
    "traceback",
    "syntaxerror",
    "attributeerror",
)

_DUMMY_PLACEHOLDER_RE = re.compile(
    r"^(?:tên\s*(?:mặt\s*hàng|sản\s*phẩm|khách|đối\s*tượng|nhân\s*viên)|item|product|customer|employee)\s*\d+$",
    re.IGNORECASE,
)


def round_half_up(value: float | int | Decimal, decimals: int = 0) -> int | float:
    d = Decimal(str(value))
    if decimals <= 0:
        return int(d.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    quant = Decimal("1." + ("0" * decimals))
    out = float(d.quantize(quant, rounding=ROUND_HALF_UP))
    return int(out) if out.is_integer() and decimals == 0 else out


def _clean_text(val: Any) -> str:
    return unicodedata.normalize("NFC", str(val)).strip()


def _coerce_number(val: Any) -> int | float | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return None
        if abs(val - round(val)) < 1e-9:
            return int(round(val))
        return round(val, 6)
    if isinstance(val, Decimal):
        f = float(val)
        return int(round(f)) if abs(f - round(f)) < 1e-9 else f
    if isinstance(val, str):
        s = val.strip().replace("%", "").strip()
        try:
            d = Decimal(s)
            f = float(d)
            if math.isnan(f) or math.isinf(f):
                return None
            return int(round(f)) if abs(f - round(f)) < 1e-9 else f
        except InvalidOperation:
            return None
    return None


def _coerce_date(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    if " " in s:
        s = s.split(" ")[0]
    if "T" in s:
        s = s.split("T")[0]
    m = _YMD_RE.match(s)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = _YM_RE.match(s)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}"
    m = _DMY_RE.match(s)
    if m:
        return f"{int(m.group(3)):04d}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    m = _MY_RE.match(s)
    if m:
        return f"{int(m.group(2)):04d}-{int(m.group(1)):02d}"
    return None


def _sanitize_scalar(val: Any) -> Any:
    if isinstance(val, bool):
        return val
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return None
        return int(round(val)) if abs(val - round(val)) < 1e-9 else round(val, 4)
    if isinstance(val, str):
        return _clean_text(val)
    return None


def _convert_dict_list_to_table(items: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Convert [{'khach_hang': 'An', 'no': 100}, ...] -> {'columns': [...], 'rows': [[...]]}."""
    if not items or not all(isinstance(x, dict) and len(x) >= 2 for x in items):
        return None
    cols = list(items[0].keys())
    if not all(list(x.keys()) == cols for x in items):
        return None
    rows = [[x[c] for c in cols] for x in items]
    return {"columns": cols, "rows": rows}


def sanitize_submission_record(question_id: str, raw: dict[str, Any] | None, question_text: str = "") -> dict[str, Any]:
    """Validate & normalize an agent output dict into a guaranteed-valid submission.jsonl line.

    Any invalid/corrupted/NaN output safely degrades to `abstain` (0 points) rather than risking -1!
    """
    if not isinstance(raw, dict):
        return {"id": question_id, "type": "abstain"}

    ans_type = str(raw.get("type") or "").strip().lower()
    if ans_type not in VALID_TYPES or ans_type == "abstain":
        return {"id": question_id, "type": "abstain"}

    # Question-aware type harmonization (e.g. model returned 'number' for a % question)
    q_low = question_text.lower() if question_text else ""
    if q_low:
        if ans_type == "number" and any(k in q_low for k in ("%", "phần trăm", "tỉ lệ", "tỷ lệ")):
            ans_type = "percent"
        elif ans_type == "percent" and any(k in q_low for k in ("bao nhiêu tiền", "bao nhiêu đơn", "mấy giờ", "bao nhiêu ly", "bao nhiêu cái", "tổng cộng bao nhiêu")):
            if not any(k in q_low for k in ("%", "phần trăm", "tỉ lệ", "tỷ lệ")):
                ans_type = "number"

    if ans_type == "unanswerable":
        reason = raw.get("reason")
        if isinstance(reason, str):
            r_low = reason.lower()
            if any(p in r_low for p in _BOGUS_UNANSWERABLE_PHRASES):
                return {"id": question_id, "type": "abstain"}
        out: dict[str, Any] = {"id": question_id, "type": "unanswerable"}
        if isinstance(reason, str) and reason.strip():
            out["reason"] = _clean_text(reason)
        return out

    ans = raw.get("answer")
    if ans is None:
        return {"id": question_id, "type": "abstain"}

    # Auto-promote list of uniform multi-key dicts -> Rulebook §9 table!
    if ans_type == "list" and isinstance(ans, list) and ans and isinstance(ans[0], dict):
        promoted = _convert_dict_list_to_table(ans)
        if promoted is not None:
            ans_type = "table"
            ans = promoted
        elif all(isinstance(x, dict) and len(x) == 1 for x in ans):
            ans = [next(iter(x.values())) for x in ans]

    if ans_type == "number":
        num = _coerce_number(ans)
        if num is None:
            return {"id": question_id, "type": "abstain"}
        return {"id": question_id, "type": "number", "answer": num}

    if ans_type == "percent":
        num = _coerce_number(ans)
        if num is None:
            return {"id": question_id, "type": "abstain"}
        pct = round_half_up(num, 2)
        return {"id": question_id, "type": "percent", "answer": pct}

    if ans_type == "date":
        dt_str = _coerce_date(ans)
        if not dt_str:
            return {"id": question_id, "type": "abstain"}
        return {"id": question_id, "type": "date", "answer": dt_str}

    if ans_type == "boolean":
        if isinstance(ans, bool):
            return {"id": question_id, "type": "boolean", "answer": ans}
        if isinstance(ans, str) and ans.strip().lower() in ("true", "false"):
            return {"id": question_id, "type": "boolean", "answer": ans.strip().lower() == "true"}
        return {"id": question_id, "type": "abstain"}

    if ans_type == "string":
        if isinstance(ans, (list, dict, bool)):
            return {"id": question_id, "type": "abstain"}
        s = _clean_text(ans)
        if not s or _DUMMY_PLACEHOLDER_RE.match(s):
            return {"id": question_id, "type": "abstain"}
        return {"id": question_id, "type": "string", "answer": s}

    if ans_type == "list":
        if not isinstance(ans, list):
            return {"id": question_id, "type": "abstain"}
        cleaned_list = [_sanitize_scalar(x) for x in ans]
        if any(x is None for x in cleaned_list) or any(isinstance(x, str) and _DUMMY_PLACEHOLDER_RE.match(x) for x in cleaned_list):
            return {"id": question_id, "type": "abstain"}
        return {"id": question_id, "type": "list", "answer": cleaned_list}

    if ans_type == "table":
        if isinstance(ans, list) and ans and isinstance(ans[0], dict):
            ans = _convert_dict_list_to_table(ans) or {}
        if not isinstance(ans, dict):
            return {"id": question_id, "type": "abstain"}
        cols = ans.get("columns")
        rows = ans.get("rows")
        if not isinstance(cols, list) or not isinstance(rows, list) or not cols:
            return {"id": question_id, "type": "abstain"}
        clean_cols = [_clean_text(c) for c in cols]
        clean_rows: list[list[Any]] = []
        for r in rows:
            if isinstance(r, dict):
                r = [r.get(c) for c in cols]
            if not isinstance(r, (list, tuple)) or len(r) != len(clean_cols):
                return {"id": question_id, "type": "abstain"}
            cr = [_sanitize_scalar(cell) for cell in r]
            if any(c is None for c in cr):
                return {"id": question_id, "type": "abstain"}
            clean_rows.append(cr)
        return {
            "id": question_id,
            "type": "table",
            "answer": {"columns": clean_cols, "rows": clean_rows},
        }

    return {"id": question_id, "type": "abstain"}
