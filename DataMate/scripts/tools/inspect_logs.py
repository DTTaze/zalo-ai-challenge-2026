import json
from pathlib import Path

log_dir = Path(__file__).resolve().parent.parent / 'logs/pilot_136_vllm'

for sample_id in ['q_2673cb45d798', 'q_09f475fddfec', 'q_237610c595d7', 'q_2d390a634c19']:
    p = log_dir / f'{sample_id}.json'
    if not p.exists():
        continue
    data = json.loads(p.read_text(encoding='utf-8'))
    print(f'=== {sample_id} ===')
    print(f'Question: {data.get("question")}')
    print(f'As of date: {data.get("as_of_date")}')
    print(f'Final answer: {data.get("final_answer")}')
    attempts = data.get('tool_attempts', [])
    for i, att in enumerate(attempts):
        print(f'  Attempt {i+1}: action={att.get("action")} tool={att.get("tool")}')
        print(f'    decision={att.get("decision")}')
        print(f'    tool_output={repr(att.get("tool_output"))[:200]}')
