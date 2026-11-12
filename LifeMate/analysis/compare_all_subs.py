import json
from collections import Counter
from pathlib import Path

LM = Path("LifeMate")
DS = LM / "datasets" / "train+public_test"
TRAIN = DS / "train" / "train.jsonl"
PUB_CATALOG = DS / "public_test" / "public_test_tools_catalog.json"

cat = json.load(open(PUB_CATALOG, encoding="utf-8"))
kind_map = {}
for app in cat["apps"]:
    for t in app["tools"]:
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
sub001_stat = analyze_file(LM / "submissions" / "sub_001_baseline_slm_score6.29000.jsonl")
sub002_stat = analyze_file(LM / "submissions" / "sub_002_react_slm_score8.33000.jsonl")
sub003_stat = analyze_file(LM / "submissions" / "sub_003_react_guardrail_score7.71000.jsonl")
sub004_stat = analyze_file(LM / "submissions" / "sub_004_react_sft_score17.74000.jsonl")
sub005_stat = analyze_file(LM / "submissions" / "sub_005_react_sft_score29.04000.jsonl")
sub006_stat = analyze_file(LM / "submissions" / "sub_006_react_sft_score34.86000.jsonl")
sub007_path = LM / "submissions" / "sub_007_react_qwen4b_score42.06000.jsonl"
if not sub007_path.exists():
    sub007_path = LM / "submissions" / "sub_007_react_qwen4b_experiment.jsonl"
sub007_stat = analyze_file(sub007_path)

print("=" * 170)
print(f"{'Dạng lời giải / Chỉ số':<28} | {'Train':<10} | {'SUB-001 (6.29)':<15} | {'SUB-002 (8.33)':<15} | {'SUB-003 (7.71)':<15} | {'SUB-004 (17.74)':<15} | {'SUB-005 (29.04)':<15} | {'SUB-006 (34.86)':<15} | {'SUB-007 (42.06)':<15}")
print("=" * 170)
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
    s1 = f"{sub001_stat['profiles'].get(k, (0,0))[1]:.1f}% ({sub001_stat['profiles'].get(k, (0,0))[0]})"
    s2 = f"{sub002_stat['profiles'].get(k, (0,0))[1]:.1f}% ({sub002_stat['profiles'].get(k, (0,0))[0]})"
    s3 = f"{sub003_stat['profiles'].get(k, (0,0))[1]:.1f}% ({sub003_stat['profiles'].get(k, (0,0))[0]})"
    s4 = f"{sub004_stat['profiles'].get(k, (0,0))[1]:.1f}% ({sub004_stat['profiles'].get(k, (0,0))[0]})"
    s5 = f"{sub005_stat['profiles'].get(k, (0,0))[1]:.1f}% ({sub005_stat['profiles'].get(k, (0,0))[0]})"
    s6 = f"{sub006_stat['profiles'].get(k, (0,0))[1]:.1f}% ({sub006_stat['profiles'].get(k, (0,0))[0]})"
    s7 = f"{sub007_stat['profiles'].get(k, (0,0))[1]:.1f}% ({sub007_stat['profiles'].get(k, (0,0))[0]})"
    print(f"{lbl:<28} | {t:<10} | {s1:<15} | {s2:<15} | {s3:<15} | {s4:<15} | {s5:<15} | {s6:<15} | {s7:<15}")

print("-" * 170)
print(f"{'Trung bình call / mẫu':<28} | {train_stat['avg_calls']:<10.2f} | {sub001_stat['avg_calls']:<15.2f} | {sub002_stat['avg_calls']:<15.2f} | {sub003_stat['avg_calls']:<15.2f} | {sub004_stat['avg_calls']:<15.2f} | {sub005_stat['avg_calls']:<15.2f} | {sub006_stat['avg_calls']:<15.2f} | {sub007_stat['avg_calls']:<15.2f}")
print(f"{'Số mẫu kịch trần (>=6 calls)':<28} | {train_stat['len6_pct']:<9.1f}% | {sub001_stat['len6_pct']:<9.1f}% ({sub001_stat['len6']}) | {sub002_stat['len6_pct']:<9.1f}% ({sub002_stat['len6']}) | {sub003_stat['len6_pct']:<9.1f}% ({sub003_stat['len6']}) | {sub004_stat['len6_pct']:<9.1f}% ({sub004_stat['len6']}) | {sub005_stat['len6_pct']:<9.1f}% ({sub005_stat['len6']}) | {sub006_stat['len6_pct']:<9.1f}% ({sub006_stat['len6']}) | {sub007_stat['len6_pct']:<9.1f}% ({sub007_stat['len6']})")
print("=" * 170)
