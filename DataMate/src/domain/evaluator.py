"""Official Penalized Accuracy (PA) local evaluator matching DataMate Rulebook §9."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path
from typing import Any

_PUNCT_WS_RE = re.compile(r"[\s\W_]+", re.UNICODE)


def normalize_vn_str(text: str) -> str:
    """Case/whitespace/punctuation-insensitive normalization preserving Vietnamese diacritics."""
    nfc = unicodedata.normalize("NFC", text).lower().strip()
    return _PUNCT_WS_RE.sub("", nfc)


def _match_number(pred: Any, ref: Any) -> bool:
    if isinstance(pred, bool) or isinstance(ref, bool):
        return False
    if not isinstance(pred, (int, float)) or not isinstance(ref, (int, float)):
        return False
    if math.isnan(pred) or math.isinf(pred):
        return False
    return abs(float(pred) - float(ref)) <= 1e-6


def _match_string_with_aliases(pred: Any, ref: str, aliases: list[str] | None = None) -> bool:
    if not isinstance(pred, str) or not isinstance(ref, str):
        return False
    norm_pred = normalize_vn_str(pred)
    if not norm_pred:
        return False
    candidates = [ref] + [a for a in (aliases or []) if isinstance(a, str)]
    return any(norm_pred == normalize_vn_str(c) for c in candidates)


def _match_cell(pred: Any, ref: Any, aliases: list[str] | None = None) -> bool:
    if isinstance(ref, bool):
        return isinstance(pred, bool) and pred == ref
    if isinstance(ref, (int, float)):
        return _match_number(pred, ref)
    if isinstance(ref, str):
        return _match_string_with_aliases(pred, ref, aliases)
    return pred == ref


def _match_table(pred_ans: Any, ref_ans: dict[str, Any], row_aliases: list[Any] | None = None) -> bool:
    if not isinstance(pred_ans, dict) or not isinstance(ref_ans, dict):
        return False
    p_cols = pred_ans.get("columns")
    p_rows = pred_ans.get("rows")
    r_cols = ref_ans.get("columns") or []
    r_rows = ref_ans.get("rows") or []
    if not isinstance(p_cols, list) or not isinstance(p_rows, list):
        return False
    if len(p_cols) != len(r_cols) or len(p_rows) != len(r_rows):
        return False

    # Column mapping per Rulebook §9: match by column name first; if not all matched, fallback to positional
    norm_p_cols = [normalize_vn_str(str(c)) for c in p_cols]
    norm_r_cols = [normalize_vn_str(str(c)) for c in r_cols]
    if set(norm_p_cols) == set(norm_r_cols) and len(set(norm_p_cols)) == len(r_cols):
        col_perm = [norm_p_cols.index(rc) for rc in norm_r_cols]
    else:
        col_perm = list(range(len(r_cols)))

    reordered_p_rows: list[list[Any]] = []
    for pr in p_rows:
        if not isinstance(pr, list) or len(pr) != len(r_cols):
            return False
        reordered_p_rows.append([pr[idx] for idx in col_perm])

    # Row order does not affect table scoring per Rulebook §9 (bipartite / greedy matching)
    used = [False] * len(reordered_p_rows)
    for r_idx, r_row in enumerate(r_rows):
        aliases_for_row = (
            row_aliases[r_idx]
            if isinstance(row_aliases, list) and r_idx < len(row_aliases) and isinstance(row_aliases[r_idx], list)
            else []
        )
        matched = False
        for p_idx, p_row in enumerate(reordered_p_rows):
            if used[p_idx]:
                continue
            # First column is object name (supports aliases); subsequent columns are metrics
            ok = True
            for c_idx, r_cell in enumerate(r_row):
                cell_aliases = aliases_for_row if c_idx == 0 else None
                if not _match_cell(p_row[c_idx], r_cell, cell_aliases):
                    ok = False
                    break
            if ok:
                used[p_idx] = True
                matched = True
                break
        if not matched:
            return False
    return True


def score_single_prediction(pred: dict[str, Any] | None, ref: dict[str, Any]) -> tuple[int, str]:
    """Return (score_in_{-1,0,1}, verdict_str) for one question."""
    if pred is None:
        return 0, "abstain"

    p_type = pred.get("type")
    if p_type == "abstain" or p_type is None:
        return 0, "abstain"

    r_type = ref.get("type")
    if p_type != r_type:
        return -1, "wrong_type"

    if r_type == "unanswerable":
        reason = pred.get("reason")
        if reason is not None and not isinstance(reason, str):
            return 0, "abstain"  # Rulebook §7: non-string reason treated as blank/abstain
        return 1, "correct"

    p_ans = pred.get("answer")
    r_ans = ref.get("answer")
    aliases = ref.get("alias") or []

    if r_type in ("number", "percent"):
        return (1, "correct") if _match_number(p_ans, r_ans) else (-1, "wrong_value")

    if r_type == "boolean":
        ok = isinstance(p_ans, bool) and p_ans == r_ans
        return (1, "correct") if ok else (-1, "wrong_value")

    if r_type == "date":
        ok = isinstance(p_ans, str) and p_ans.strip() == str(r_ans).strip()
        return (1, "correct") if ok else (-1, "wrong_value")

    if r_type == "string":
        ok = _match_string_with_aliases(p_ans, r_ans, aliases if isinstance(aliases, list) else [])
        return (1, "correct") if ok else (-1, "wrong_value")

    if r_type == "list":
        if not isinstance(p_ans, list) or not isinstance(r_ans, list) or len(p_ans) != len(r_ans):
            return -1, "wrong_value"
        for idx, r_elem in enumerate(r_ans):
            elem_aliases = (
                aliases[idx]
                if isinstance(aliases, list) and idx < len(aliases) and isinstance(aliases[idx], list)
                else []
            )
            if not _match_cell(p_ans[idx], r_elem, elem_aliases):
                return -1, "wrong_value"
        return 1, "correct"

    if r_type == "table":
        ok = _match_table(p_ans, r_ans, aliases if isinstance(aliases, list) else [])
        return (1, "correct") if ok else (-1, "wrong_value")

    return -1, "unknown_type"


def evaluate_predictions(
    predictions_by_id: dict[str, dict[str, Any]],
    references: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute Penalized Accuracy (PA) and per-type breakdown over `references`."""
    total = len(references)
    correct = 0
    wrong = 0
    abstain = 0
    by_type: dict[str, dict[str, int]] = {}
    details: list[dict[str, Any]] = []

    for ref in references:
        qid = ref["id"]
        rtype = ref["type"]
        pred = predictions_by_id.get(qid)
        pts, verdict = score_single_prediction(pred, ref)
        bucket = by_type.setdefault(rtype, {"total": 0, "correct": 0, "wrong": 0, "abstain": 0, "points": 0})
        bucket["total"] += 1
        bucket["points"] += pts
        if pts == 1:
            correct += 1
            bucket["correct"] += 1
        elif pts == 0:
            abstain += 1
            bucket["abstain"] += 1
        else:
            wrong += 1
            bucket["wrong"] += 1
        details.append({"id": qid, "ref_type": rtype, "score": pts, "verdict": verdict, "pred": pred, "ref": ref})

    pa = (correct - wrong) / total if total else 0.0
    return {
        "total": total,
        "correct": correct,
        "wrong": wrong,
        "abstain": abstain,
        "penalized_accuracy": round(pa, 6),
        "raw_accuracy": round(correct / total, 6) if total else 0.0,
        "by_type": by_type,
        "details": details,
    }


def load_jsonl_map(path: Path) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    if not path.exists():
        return result
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            obj = json.loads(line)
            result[obj["id"]] = obj
    return result

