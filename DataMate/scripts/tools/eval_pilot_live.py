import json
from pathlib import Path
from collections import Counter

root = Path(__file__).resolve().parent.parent
sub_file = root / 'submissions/pilot_136_vllm.jsonl'
gold_file = root / 'datasets/train/answers.jsonl'
questions_file = root / 'experiments/codex_train_pilot/questions.jsonl'

preds = {x['id']: x for x in [json.loads(line) for line in sub_file.read_text(encoding='utf-8').splitlines() if line]}
golds = {x['id']: x for x in [json.loads(line) for line in gold_file.read_text(encoding='utf-8').splitlines() if line]}
questions = {x['id']: x for x in [json.loads(line) for line in questions_file.read_text(encoding='utf-8').splitlines() if line]}

def equal(a, g):
    if a.get('type') != g['type']:
        return False
    if g['type'] == 'unanswerable':
        return True
    v = a.get('answer')
    expected = g.get('answer')
    if v == expected:
        return True
    if g['type'] == 'string':
        return v in g.get('alias', [])
    return False

results = []
for qid, a in preds.items():
    g = golds.get(qid)
    if not g:
        continue
    status = 'abstain' if a.get('type') == 'abstain' else ('correct' if equal(a, g) else 'wrong')
    q_text = questions.get(qid, {}).get('question', '')
    results.append({
        'id': qid,
        'status': status,
        'pred_type': a.get('type'),
        'gold_type': g.get('type'),
        'pred_ans': a.get('answer'),
        'gold_ans': g.get('answer'),
        'aliases': g.get('alias', []),
        'question': q_text
    })

counts = Counter(r['status'] for r in results)
total = len(results)
pa = (counts['correct'] - counts['wrong']) / total if total > 0 else 0
print(f'Total Evaluated: {total}')
print(f'Correct: {counts["correct"]}, Wrong: {counts["wrong"]}, Abstain: {counts["abstain"]}')
print(f'Accuracy: {counts["correct"]/total:.2%}')
print(f'Penalized Accuracy (PA): {pa:.4f}')

print('\n=== DETAILED WRONG CASES ===')
for r in results:
    if r['status'] == 'wrong':
        print(f"[{r['id']}] Q: {r['question']}")
        print(f"  Pred ({r['pred_type']}): {repr(r['pred_ans'])}")
        print(f"  Gold ({r['gold_type']}): {repr(r['gold_ans'])}")
        if r['aliases']:
            print(f"  Gold Aliases: {r['aliases']}")
        print()

print('\n=== DETAILED ABSTAIN CASES ===')
for r in results:
    if r['status'] == 'abstain':
        print(f"[{r['id']}] Q: {r['question']}")
        print(f"  Gold ({r['gold_type']}): {repr(r['gold_ans'])}")
        print()

