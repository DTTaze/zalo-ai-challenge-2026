"""Run only after every solver has finished and predictions are frozen."""
import collections,hashlib,json,pathlib
P=pathlib.Path(__file__).resolve().parent
ROOT=P.parents[1]
def read(p):return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
qs=read(P/'questions.jsonl');businesses=sorted({q['business_id'] for q in qs})
assert all((P/'runs'/b/'run_status.json').exists() for b in businesses),'Solvers still running'
pred={};traces={};frozen={}
for b in businesses:
 w=P/'runs'/b
 for name,target in [('predictions.jsonl',pred),('traces.jsonl',traces)]:
  f=w/name
  if f.exists():
   frozen[f'{b}/{name}']=hashlib.sha256(f.read_bytes()).hexdigest()
   for x in read(f):
    assert x['id'] not in target,('duplicate',x['id'])
    target[x['id']]=x
(P/'frozen_hashes.json').write_text(json.dumps(frozen,indent=2),encoding='utf-8')
# Gold access begins here, after all solvers ended and hashes were recorded.
gold={x['id']:x for x in read(ROOT/'datasets/train/answers.jsonl')}
def equal(a,g):
 if a.get('type')!=g['type']:return False
 if g['type']=='unanswerable':return True
 v=a.get('answer');expected=g.get('answer')
 if v==expected:return True
 if g['type']=='string':return v in g.get('alias',[])
 return False
results=[];clean=[]
for q in qs:
 a=pred.get(q['id'],{'id':q['id'],'type':'abstain'});g=gold[q['id']]
 status='abstain' if a.get('type')=='abstain' else 'correct' if equal(a,g) else 'wrong'
 results.append({'id':q['id'],'business_id':q['business_id'],'question':q['question'],'status':status,'prediction':a,'reference':g,'trace_exists':q['id'] in traces})
 if status=='correct' and q['id'] in traces:clean.append({'question':q,'trace':traces[q['id']],'verification':'local exact value/type or top-level string alias; not independent process audit'})
for name,rows in [('evaluation.jsonl',results),('verified_candidates.jsonl',clean),('predictions.jsonl',[pred.get(q['id'],{'id':q['id'],'type':'abstain'}) for q in qs])]:
 (P/name).write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows),encoding='utf-8')
c=collections.Counter(x['status'] for x in results)
summary={'n':len(qs),'correct':c['correct'],'wrong':c['wrong'],'abstain':c['abstain'],'PA':(c['correct']-c['wrong'])/len(qs),'accuracy':c['correct']/len(qs),'traces':len(traces),'verified_candidates':len(clean),'scorer':'strict JSON equality, exact type, top-level string aliases; no undocumented tolerance or table/list normalization'}
(P/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
