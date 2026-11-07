"""Phân tích lỗi SUB-001 / ASR-001 so với phân phối nhãn của tập train.

Chạy từ thư mục gốc repo:
    python LifeMate/analysis/analyze_sub001.py
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

LM = Path(__file__).resolve().parents[1]
DS = LM / "datasets" / "train+public_test"
TRAIN = DS / "train" / "train.jsonl"
PUB = DS / "public_test" / "public_test.jsonl"
PUB_CATALOG = DS / "public_test" / "public_test_tools_catalog.json"
TRAIN_CATALOG = DS / "train" / "train_tools_catalog.json"
SUB = LM / "submissions" / "sub_001_baseline_slm_score6.29000.jsonl"
ASR = LM / "asr_predictions" / "asr_001_whisper_small_baseline.jsonl"


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def kinds(catalog_path):
    cat = json.load(open(catalog_path, encoding="utf-8"))
    out = {}
    for app in cat["apps"]:
        for t in app["tools"]:
            out[t["name"]] = t.get("kind", "?")
    return out


def call_profile(calls, kind_map):
    if not calls:
        return "empty"
    names = [c["name"] for c in calls]
    if any(n == "sys.ask_missing_info" for n in names):
        return "ask_missing_info"
    ks = [kind_map.get(n, "?") for n in names]
    if all(k == "read" for k in ks):
        return "read_only"
    if ks[0] == "read":
        return "read_then_write"
    return "write_first"


def summarize(name, rows, kind_map):
    prof = Counter(call_profile(r, kind_map) for r in rows)
    n = len(rows)
    lens = Counter(min(len(r), 6) for r in rows)
    print(f"\n=== {name} (N={n}) ===")
    for k, v in prof.most_common():
        print(f"  {k:18s} {v:5d}  ({100*v/n:5.1f}%)")
    print("  Số call/mẫu:", {(f"{k}+" if k == 6 else k): v for k, v in sorted(lens.items())})
    avg = sum(len(r) for r in rows) / n
    print(f"  Trung bình call/mẫu: {avg:.2f}")


def main():
    train = load(TRAIN)
    pub = load(PUB)
    sub = {r["id"]: r for r in load(SUB)}
    asr = {r["id"]: r for r in load(ASR)}
    tk = kinds(TRAIN_CATALOG)
    pk = kinds(PUB_CATALOG)

    summarize("TRAIN gold labels", [s["label"]["tool_calls"] for s in train], tk)
    summarize("SUB-001 predictions", [sub[s["id"]]["tool_calls"] for s in pub if s["id"] in sub], pk)

    # Upper bound của chiến lược "luôn trả []": = tỉ lệ mẫu rỗng trong gold
    n_empty = sum(1 for s in train if not s["label"]["tool_calls"])
    print(f"\n[Ước lượng] Submission toàn [] trên phân phối train ≈ {100*n_empty/len(train):.2f} điểm")

    # Lỗi Read-before-Write: write có tham số *_id mà không có read nào trước đó
    rbw = 0
    for s in pub:
        calls = sub.get(s["id"], {}).get("tool_calls", [])
        seen_read = False
        for c in calls:
            k = pk.get(c["name"], "?")
            if k == "read":
                seen_read = True
            elif k == "write" and any(a.endswith("_id") for a in c.get("arguments", {})) and not seen_read:
                rbw += 1
                break
    print(f"[SUB-001] Mẫu gọi write với *_id mà chưa có read trước: {rbw}")

    # ASR history: lượt user trong history có được truyền vào prompt không
    hist_user = sum(1 for s in pub for t in s["history"] if t.get("role") == "user")
    hist_user_asr = sum(1 for r in asr.values() for t in r.get("history", []) if t.get("role") == "user" and t.get("text"))
    print(f"[ASR-001] Lượt user trong history public: {hist_user} | có ASR text: {hist_user_asr}")

    # Thống kê history train
    with_hist = sum(1 for s in train if s["history"])
    print(f"[TRAIN] Mẫu có history: {with_hist}/{len(train)} ({100*with_hist/len(train):.1f}%)")
    with_hist_p = sum(1 for s in pub if s["history"])
    print(f"[PUBLIC] Mẫu có history: {with_hist_p}/{len(pub)} ({100*with_hist_p/len(pub):.1f}%)")

    # Mẫu ASR minh họa
    print("\n=== Ví dụ ASR-001 ===")
    for s in pub[:8]:
        print(f"  {s['id']}: {asr.get(s['id'], {}).get('predicted_text', '')}")


if __name__ == "__main__":
    main()
