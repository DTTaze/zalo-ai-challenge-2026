import json
from pathlib import Path
from collections import Counter

log_dir = Path(__file__).resolve().parent.parent / 'logs/pilot_136_vllm'

tool_errors = []
reasons_abstain = []
unsupported_patterns = []

for p in log_dir.glob('*.json'):
    data = json.loads(p.read_text(encoding='utf-8'))
    qid = p.stem
    attempts = data.get('tool_attempts', [])
    for att in attempts:
        dec = att.get('decision') or {}
        if dec.get('mode') == 'python' and dec.get('reason'):
            reasons_abstain.append(dec.get('reason'))
        trace = att.get('tool_trace') or {}
        err = trace.get('error')
        if err:
            tool_errors.append(err)

print('=== TOP TOOL ERRORS ===')
for err, cnt in Counter(tool_errors).most_common(20):
    print(f'({cnt}x) {err}')

print('\n=== TOP ABSTAIN/FALLBACK REASONS ===')
for r, cnt in Counter(reasons_abstain).most_common(20):
    print(f'({cnt}x) {r}')

