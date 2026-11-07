# -*- coding: utf-8 -*-
"""
Local Evaluator for LifeMate (ZAC 2026).
Computes exact official metrics:
1. State Hash Match (via zaic_tools)
2. Tool-Call Match (exact match on non-fuzzy args, token-F1 > 0.6 on fuzzy args)
3. Precision, Recall, F1 and Final Score (0 - 100).
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

# Add zaic_tools to sys.path
def load_evaluator(dataset_root: Path, split: str = "train"):
    zaic_dir = dataset_root / split
    if str(zaic_dir) not in sys.path:
        sys.path.insert(0, str(zaic_dir))
    from zaic_tools import ToolEnv
    from zaic_tools.utils import state_hash, canon
    return ToolEnv, state_hash, canon

def nfc(text: str) -> str:
    if text is None:
        return ""
    return unicodedata.normalize("NFC", str(text).lower().strip())

def compute_token_f1(pred: str, gold: str) -> float:
    p_tokens = set(re.findall(r"\w+", nfc(pred)))
    g_tokens = set(re.findall(r"\w+", nfc(gold)))
    if not p_tokens and not g_tokens:
        return 1.0
    if not p_tokens or not g_tokens:
        return 0.0
    common = p_tokens & g_tokens
    if not common:
        return 0.0
    prec = len(common) / len(p_tokens)
    rec = len(common) / len(g_tokens)
    return 2 * prec * rec / (prec + rec)

def match_single_call(pred_call: dict, gold_call: dict, fuzzy_keys: set) -> bool:
    if pred_call.get("name") != gold_call.get("name"):
        return False
    pred_args = pred_call.get("arguments", {})
    gold_args = gold_call.get("arguments", {})
    
    # All keys in gold must be evaluated
    all_keys = set(pred_args.keys()) | set(gold_args.keys())
    for k in all_keys:
        p_val = pred_args.get(k)
        g_val = gold_args.get(k)
        if k in fuzzy_keys:
            if compute_token_f1(str(p_val or ""), str(g_val or "")) < 0.6:
                return False
        else:
            if p_val != g_val:
                return False
    return True

def score_sample(pred_calls: list[dict], pred_hash: str, gold_calls: list[dict], gold_hash: str, fuzzy_keys: set = None) -> float:
    if fuzzy_keys is None:
        fuzzy_keys = {"address", "body", "content", "dropoff", "label", "location", "name", "note", "pickup", "subject", "text", "title", "query", "description"}
    
    # Case 1: Gold is empty (out of scope or no action)
    if not gold_calls:
        return 1.0 if not pred_calls else 0.0
    
    # Case 2: State hash mismatch
    if pred_hash != gold_hash:
        return 0.0
        
    # Case 3: Tool-call match
    # Find maximum bipartite matching
    unmatched_gold = list(gold_calls)
    matched_count = 0
    
    for p_call in pred_calls:
        match_idx = -1
        for idx, g_call in enumerate(unmatched_gold):
            if match_single_call(p_call, g_call, fuzzy_keys):
                match_idx = idx
                break
        if match_idx != -1:
            matched_count += 1
            unmatched_gold.pop(match_idx)
            
    m = matched_count
    if m == 0:
        return 0.0
        
    u = len(pred_calls) - m
    precision = m / (m + u)
    recall = m / len(gold_calls)
    return (2 * precision * recall) / (precision + recall)

def evaluate_predictions(predictions: list[dict], gold_samples: list[dict], dataset_root: Path, split: str = "train") -> dict:
    ToolEnv, calc_state_hash, canon = load_evaluator(dataset_root, split)
    
    pred_map = {p["id"]: p for p in predictions}
    total_samples = len(gold_samples)
    scores = []
    hash_matches = 0
    exact_call_matches = 0
    empty_matches = 0
    
    for gold in gold_samples:
        sid = gold["id"]
        gold_calls = gold.get("label", {}).get("tool_calls", [])
        
        # Determine gold state hash by replaying gold calls in ToolEnv
        try:
            genv = ToolEnv(split, sid, root=str(dataset_root))
            for c in gold_calls:
                genv.call(c["name"], c.get("arguments", {}))
            gold_hash = genv.get_state_hash()
        except Exception:
            gold_hash = ""
                
        pred_item = pred_map.get(sid, {"tool_calls": [], "state_hash": ""})
        pred_calls = pred_item.get("tool_calls", [])
        pred_hash = pred_item.get("state_hash", "")
        
        s = score_sample(pred_calls, pred_hash, gold_calls, gold_hash)
        scores.append(s)
        
        if pred_hash == gold_hash:
            hash_matches += 1
        if not gold_calls and not pred_calls:
            empty_matches += 1
        if pred_calls == gold_calls:
            exact_call_matches += 1
            
    final_score = (100.0 / total_samples) * sum(scores)
    return {
        "final_score": round(final_score, 5),
        "total_samples": total_samples,
        "hash_match_rate": round(hash_matches / total_samples, 4),
        "exact_call_match_rate": round(exact_call_matches / total_samples, 4),
        "empty_match_rate": round(empty_matches / max(1, sum(1 for g in gold_samples if not g.get("label", {}).get("tool_calls"))), 4),
        "mean_f1": round(sum(scores) / total_samples, 4)
    }

if __name__ == "__main__":
    print("Local evaluator module loaded successfully.")
