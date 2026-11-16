import json
from collections import Counter
from pathlib import Path

LM = Path("LifeMate")
DS = LM / "datasets" / "train+public_test"
TRAIN = DS / "train" / "train.jsonl"
TRAIN_CATALOG = DS / "train" / "train_tools_catalog.json"
PUB_CATALOG = DS / "public_test" / "public_test_tools_catalog.json"

kind_map = {}
for cat_path in (TRAIN_CATALOG, PUB_CATALOG):
    if cat_path.exists():
        cat = json.load(open(cat_path, encoding="utf-8"))
        for app in cat.get("apps", []):
            for t in app.get("tools", []):
                kind_map[t["name"]] = t.get("kind", "?")

def profile(calls):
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

def analyze_file(path, is_train=False):
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    c = Counter()
    total_calls = 0
    len6 = 0
    for r in rows:
        calls = r.get("label", {}).get("tool_calls", []) if is_train else r.get("tool_calls", [])
        total_calls += len(calls)
        if len(calls) >= 6:
            len6 += 1
        c[profile(calls)] += 1
    n = len(rows)
    return {
        "n": n,
        "total_calls": total_calls,
        "avg_calls": total_calls / n,
        "len6": len6,
        "len6_pct": (len6 / n) * 100,
        "profiles": {k: (v, v / n * 100) for k, v in c.items()}
    }

train_stat = analyze_file(TRAIN, is_train=True)
cols = [
    ("SUB-001 (6.29)", LM / "submissions" / "sub_001_baseline_slm_score6.29000.jsonl"),
    ("SUB-002 (8.33)", LM / "submissions" / "sub_002_react_slm_score8.33000.jsonl"),
    ("SUB-003 (7.71)", LM / "submissions" / "sub_003_react_guardrail_score7.71000.jsonl"),
    ("SUB-004 (17.74)", LM / "submissions" / "sub_004_react_sft_score17.74000.jsonl"),
    ("SUB-005 (29.04)", LM / "submissions" / "sub_005_react_sft_score29.04000.jsonl"),
    ("SUB-006 (34.86)", LM / "submissions" / "sub_006_react_sft_score34.86000.jsonl"),
]
sub007_path = LM / "submissions" / "sub_007_react_qwen4b_score42.06000.jsonl"
if not sub007_path.exists():
    sub007_path = LM / "submissions" / "sub_007_react_qwen4b_experiment.jsonl"
if sub007_path.exists():
    cols.append(("SUB-007 (42.06)", sub007_path))

sub008_path = LM / "submissions" / "sub_008_react_qwen4b_score42.94000.jsonl"
if not sub008_path.exists():
    sub008_path = LM / "submissions" / "sub_008_react_qwen4b_experiment.jsonl"
if sub008_path.exists():
    cols.append(("SUB-008 (42.94)", sub008_path))

sub009_path = LM / "submissions" / "sub_009_e2e_lifemate_score61.78000.jsonl"
if not sub009_path.exists():
    sub009_path = LM / "submissions" / "sub_009_e2e_lifemate_experiment.jsonl"
if sub009_path.exists():
    cols.append(("SUB-009 (61.78)", sub009_path))

sub010_path = LM / "submissions" / "sub_010_react_qwen35_score60.10000.jsonl"
if not sub010_path.exists():
    sub010_path = LM / "submissions" / "submission.jsonl"
if sub010_path.exists():
    cols.append(("SUB-010 (60.10)", sub010_path))

col_stats = [(lbl, analyze_file(p)) for lbl, p in cols if p.exists()]

width = 43 + 18 * len(col_stats)
print("=" * width)
header = f"{'Dạng lời giải / Chỉ số':<28} | {'Train':<10}" + "".join(f" | {lbl:<15}" for lbl, _ in col_stats)
print(header)
print("=" * width)
keys = ["read_then_write", "write_first", "ask_missing_info", "read_only", "empty"]
labels = {
    "read_then_write": "read -> write",
    "write_first": "write ngay (không read)",
    "ask_missing_info": "sys.ask_missing_info",
    "read_only": "chỉ read (conditional)",
    "empty": "[] (rỗng / out-of-scope)"
}

for k in keys:
    lbl = labels[k]
    t = f"{train_stat['profiles'].get(k, (0,0))[1]:.1f}%"
    row = f"{lbl:<28} | {t:<10}"
    for _, st in col_stats:
        cnt, pct = st["profiles"].get(k, (0, 0))
        val = f"{pct:.1f}% ({cnt})"
        row += f" | {val:<15}"
    print(row)

print("-" * width)
row_avg = f"{'Trung bình call / mẫu':<28} | {train_stat['avg_calls']:<10.2f}"
for _, st in col_stats:
    row_avg += f" | {st['avg_calls']:<15.2f}"
print(row_avg)

row_len6 = f"{'Số mẫu kịch trần (>=6 calls)':<28} | {train_stat['len6_pct']:<9.1f}%"
for _, st in col_stats:
    val = f"{st['len6_pct']:.1f}% ({st['len6']})"
    row_len6 += f" | {val:<15}"
print(row_len6)
print("=" * width)
