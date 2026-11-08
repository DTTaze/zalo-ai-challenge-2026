"""Finish the already-running experiment once every business has exited."""
import pathlib,time,subprocess,sys,json
p=pathlib.Path(__file__).resolve().parent
while len(list((p/'runs').glob('*/run_status.json')))<30:
 if (p/'STOP.json').exists():raise SystemExit('Pilot stopped by user; automatic evaluation cancelled')
 time.sleep(10)
r=subprocess.run([sys.executable,str(p/'evaluate.py')],cwd=p,check=True,capture_output=True,text=True,encoding='utf-8')
s=json.loads((p/'summary.json').read_text(encoding='utf-8'))
rows=[json.loads(x) for x in (p/'evaluation.jsonl').read_text(encoding='utf-8').splitlines()]
report=['# Codex train pilot: first-pass evaluation','',f"Questions: {s['n']}; correct: {s['correct']}; wrong: {s['wrong']}; abstain: {s['abstain']}; PA: {s['PA']:.4f}.",'',f"Traces: {s['traces']}; candidates matching gold: {s['verified_candidates']}.",'','Local strict comparator, not the official server scorer. Candidate traces still require process/evidence review before training. No answer repair was performed after revealing gold.','', '## Errors','', '| ID | Business | Result | Predicted type | Reference type |','|---|---|---|---|---|']
for x in rows:
 if x['status']!='correct':report.append(f"| {x['id']} | {x['business_id']} | {x['status']} | {x['prediction'].get('type')} | {x['reference']['type']} |")
(p/'report.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
print(r.stdout,flush=True)
