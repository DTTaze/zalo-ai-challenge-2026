"""Isolated, label-blind Codex pilot. Only orchestration; no solving logic."""
import concurrent.futures, hashlib, json, pathlib, random, shutil, subprocess, time

ROOT=pathlib.Path(__file__).resolve().parents[2]
OUT=pathlib.Path(__file__).resolve().parent
TRAIN=ROOT/'datasets/train'
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def prepare():
 qs=[json.loads(s) for s in (TRAIN/'questions.jsonl').read_text(encoding='utf-8').splitlines()]
 groups={b:[q for q in qs if q['business_id']==b] for b in sorted({q['business_id'] for q in qs})}
 selected=[]
 for b,rows in groups.items():
  rng=random.Random('codex-pilot-20261107-'+b);chosen=rng.sample(rows,8);selected+=chosen
  w=OUT/'runs'/b;w.mkdir(parents=True,exist_ok=True)
  if not (w/'data').exists():shutil.copytree(TRAIN/'data'/b,w/'data')
  for f in ['rulebook.md','calendar.csv']:shutil.copy2(TRAIN/f,w/f)
  (w/'questions.jsonl').write_text(''.join(json.dumps(q,ensure_ascii=False)+'\n' for q in chosen),encoding='utf-8')
 (OUT/'questions.jsonl').write_text(''.join(json.dumps(q,ensure_ascii=False)+'\n' for q in selected),encoding='utf-8')
 dump(OUT/'manifest.json',{'seed':'codex-pilot-20261107','count':len(selected),'businesses':len(groups),'selection':'8 uniform random questions per business; no labels used','gold_access':'Only evaluator after predictions are frozen','trace':'Executed commands/results plus concise plan and evidence summaries, not private internal reasoning','created':time.time()})
 return list(groups)

PROMPT='''Solve all 8 questions in questions.jsonl using only the raw data in data/, rulebook.md and calendar.csv. This is a label-blind DataMate pilot. Work entirely within this directory. Never read answers.jsonl, parent directories, other runs, existing project tools or previous submissions. Use ordinary shell, Python/pandas/openpyxl/sqlite tools directly. You are the analyst: discover schema, interpret each question, execute calculations and verify. Do not use external web information.
First read the rulebook and data README. You may share raw data loading/schema exploration between these 8 questions, but make each question's computation explicit. Create your own executable solve.py (and helpers if needed), then actually run it. Preserve executed code and evidence. Output predictions.jsonl with exactly one record per question: id,type,answer; unanswerable may use reason instead; abstain if unresolved. Allowed types number,percent,string,date,boolean,list,table,unanswerable,abstain. table answer is {columns:[],rows:[]}. Ranking ties sort by code ascending. Honor whole-order returns, units, as_of_date and exact rulebook. Do not guess missing data.
Also create traces.jsonl, one record per id with: question,as_of_date,plan (concise task-level computation plan),sources (actual file/sheet/table/columns),code_reference,intermediate_values (actual observed computation values),checks,output,limitations. These are concise reproducible evidence summaries, not private internal thought. Do not fabricate tool executions or measurements. Explicitly state shared context. Final response briefly report coverage and limitations. Finish all 8 questions before ending.'''

def run(b):
 if (OUT/'STOP.json').exists():return b,'stopped by user'
 w=OUT/'runs'/b
 if (w/'run_status.json').exists():return b,'already attempted'
 start=time.time();exe=shutil.which('codex')
 cmd=[exe,'exec','--skip-git-repo-check','--ephemeral','--json','-C',str(w),'-s','workspace-write','-c','approval_policy="never"','-o',str(w/'final.txt'),'-']
 with (w/'events.jsonl').open('w',encoding='utf-8') as log,(w/'stderr.txt').open('w',encoding='utf-8') as err:
  p=subprocess.run(cmd,input=PROMPT,text=True,encoding='utf-8',stdout=log,stderr=err,cwd=w)
 status={'business':b,'exit_code':p.returncode,'elapsed_seconds':time.time()-start,'predictions_exist':(w/'predictions.jsonl').exists()}
 if (w/'predictions.jsonl').exists():status['predictions_sha256']=hashlib.sha256((w/'predictions.jsonl').read_bytes()).hexdigest()
 dump(w/'run_status.json',status)
 print(json.dumps(status),flush=True);return b,status

if __name__=='__main__':
 if (OUT/'STOP.json').exists():raise SystemExit('Pilot stopped by user; see STOP.json')
 OUT.mkdir(parents=True,exist_ok=True);businesses=prepare()
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
  for result in pool.map(run,businesses):pass
