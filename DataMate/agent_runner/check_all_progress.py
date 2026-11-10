import json
import os

with open('DataMate/datasets/public_test/questions.jsonl', 'r', encoding='utf-8') as f:
    questions = [json.loads(line) for line in f if line.strip()]

log_dir = 'DataMate/logs/agent_inferences'
all_log_files = set()
for root, dirs, files in os.walk(log_dir):
    for f in files:
        if f.endswith('.json'):
            qid = f[:-5]
            all_log_files.add(qid)

# Check per business
biz_stats = {}
for q in questions:
    biz = q['business_id']
    if biz not in biz_stats:
        biz_stats[biz] = {'total': 0, 'has_log': 0, 'has_sub': 0}
    biz_stats[biz]['total'] += 1
    if q['id'] in all_log_files:
        biz_stats[biz]['has_log'] += 1

# Check submissions
sub_dir = 'DataMate/submissions'
sub_files = os.listdir(sub_dir)
for biz in sorted(biz_stats.keys()):
    sub_name1 = f'submission_{biz}.jsonl'
    sub_name2 = f'submission_{biz.replace("_", "")}.jsonl'
    target_sub = sub_name1 if sub_name1 in sub_files else (sub_name2 if sub_name2 in sub_files else None)
    if target_sub:
        with open(os.path.join(sub_dir, target_sub), 'r', encoding='utf-8') as f:
            cnt = sum(1 for line in f if line.strip())
        biz_stats[biz]['has_sub'] = cnt
        biz_stats[biz]['sub_file'] = target_sub
    else:
        biz_stats[biz]['sub_file'] = 'MISSING'

print(f"{'Business':<10} | {'Total Q':<8} | {'Logs':<8} | {'Submissions':<12} | {'File'}")
print("-" * 65)
for biz, s in sorted(biz_stats.items()):
    print(f"{biz:<10} | {s['total']:<8} | {s['has_log']:<8} | {s['has_sub']:<12} | {s['sub_file']}")

