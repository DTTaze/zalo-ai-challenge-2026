"""
Official Competition Metric Evaluator for LifeMate Challenge.
Tuân thủ đầy đủ đặc tả chính thức tại docs/evaluation.md:
1. State match:
   - Nếu hash_sys != hash_gold hoặc M == 0 -> Score = 0
2. Tool-call match:
   - Tool name phải trùng khớp hoàn toàn.
   - Non-fuzzy args phải khớp exact (hoặc float/int equivalence).
   - Fuzzy args (free-text: content, title, label, message, query, note) phải có token-F1 > 0.6 sau khi lowercasing + Unicode NFC.
   - Mỗi predicted call chỉ khớp tối đa 1 gold call (bipartite matching greedy/optimal, không phụ thuộc thứ tự).
3. Out-of-scope / Empty gold:
   - Nếu gold list rỗng, score = 1 chỉ khi predicted list cũng rỗng ([]), ngược lại = 0.
4. Final Official Score:
   - P = M / (M + U), R = M / |G|
   - Score = 2 * P * R / (P + R)
   - Final Score = (100 / N) * sum(Score_i)
"""
import re
import unicodedata
from typing import Any, Dict, List, Optional, Set, Tuple

FUZZY_ARG_KEYS = {
    "content", "title", "label", "message", "query", "note", "description",
    "prompt", "text", "summary", "reason", "keyword", "comment"
}


def normalize_fuzzy_text(text: Any) -> str:
    if text is None:
        return ""
    s = str(text).strip().lower()
    return unicodedata.normalize("NFC", s)


def compute_token_f1(pred_str: str, gold_str: str) -> float:
    p_norm = normalize_fuzzy_text(pred_str)
    g_norm = normalize_fuzzy_text(gold_str)
    p_tokens = re.findall(r"\w+", p_norm)
    g_tokens = re.findall(r"\w+", g_norm)

    if not p_tokens and not g_tokens:
        return 1.0
    if not p_tokens or not g_tokens:
        return 0.0

    g_copy = list(g_tokens)
    common = 0
    for t in p_tokens:
        if t in g_copy:
            common += 1
            g_copy.remove(t)

    precision = common / len(p_tokens)
    recall = common / len(g_tokens)
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def args_match(pred_args: Dict[str, Any], gold_args: Dict[str, Any]) -> bool:
    """Kiểm tra hai arguments dict có match theo luật LifeMate hay không."""
    all_keys = set(pred_args.keys()).union(set(gold_args.keys()))

    for k in all_keys:
        val_p = pred_args.get(k)
        val_g = gold_args.get(k)

        # Nếu một bên có key nhưng bên kia không có hoặc None/empty
        if val_p is None and val_g is None:
            continue
        if val_p is None or val_g is None:
            return False

        if k in FUZZY_ARG_KEYS and (isinstance(val_p, str) or isinstance(val_g, str)):
            f1 = compute_token_f1(str(val_p), str(val_g))
            if f1 < 0.6:
                return False
        else:
            # Non-fuzzy argument: Phải exact match (hỗ trợ ép kiểu số int/float tương đương 3 == 3.0)
            if isinstance(val_p, (int, float)) and isinstance(val_g, (int, float)):
                if val_p != val_g:
                    return False
            elif isinstance(val_p, str) and isinstance(val_g, str):
                if normalize_fuzzy_text(val_p) != normalize_fuzzy_text(val_g):
                    return False
            elif val_p != val_g:
                return False

    return True


def evaluate_sample_official(
    pred_calls: List[Dict[str, Any]],
    gold_calls: List[Dict[str, Any]],
    pred_hash: Optional[str],
    gold_hash: Optional[str]
) -> Tuple[float, int, int, int]:
    """
    Tính điểm cho một sample theo công thức chính thức của LifeMate.
    Returns:
        (score, matched_count, unmatched_pred_count, gold_count)
    """
    # 1. Trường hợp Gold rỗng (Out of scope, cancellation không có action)
    if not gold_calls:
        if not pred_calls:
            # Score = 1 chỉ khi predicted calls cũng rỗng
            return 1.0, 0, 0, 0
        else:
            return 0.0, 0, len(pred_calls), 0

    # 2. Trường hợp Gold không rỗng: Phải khớp state hash
    if pred_hash is None or gold_hash is None or pred_hash != gold_hash:
        return 0.0, 0, len(pred_calls), len(gold_calls)

    # 3. Ghép cặp tool calls (Order-independent, tối đa 1 match mỗi gold)
    matched_gold_indices: Set[int] = set()
    matched_pred_indices: Set[int] = set()

    for p_idx, p_call in enumerate(pred_calls):
        p_name = p_call.get("name")
        p_args = p_call.get("arguments", {})

        for g_idx, g_call in enumerate(gold_calls):
            if g_idx in matched_gold_indices:
                continue

            g_name = g_call.get("name")
            g_args = g_call.get("arguments", {})

            if p_name == g_name and args_match(p_args, g_args):
                matched_gold_indices.add(g_idx)
                matched_pred_indices.add(p_idx)
                break

    M = len(matched_gold_indices)
    U = len(pred_calls) - len(matched_pred_indices)
    G = len(gold_calls)

    if M == 0:
        return 0.0, 0, U, G

    precision = M / (M + U)
    recall = M / G
    if precision + recall == 0:
        return 0.0, M, U, G

    sample_f1 = 2 * precision * recall / (precision + recall)
    return sample_f1, M, U, G

