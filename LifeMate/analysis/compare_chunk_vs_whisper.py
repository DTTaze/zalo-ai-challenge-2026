import json
import re

with open('LifeMate/asr_predictions/asr_chunkformer_rnnt_large_vie_finetuned.jsonl', 'r', encoding='utf-8') as f:
    chunk_lines = [json.loads(l) for l in f]

with open('LifeMate/asr_predictions/asr_004_whisper_turbo_experiment.jsonl', 'r', encoding='utf-8') as f:
    whisper_lines = [json.loads(l) for l in f]

chunk_shorter = []
whisper_shorter = []

for cd, wd in zip(chunk_lines, whisper_lines):
    cid = cd['id']
    ct = cd['audio_text']
    wt = wd['audio_text']
    cw = len(ct.split())
    ww = len(wt.split())
    if cw < ww * 0.7 and ww > 5:
        chunk_shorter.append((cid, ct, wt))
    elif ww < cw * 0.7 and cw > 5:
        whisper_shorter.append((cid, ct, wt))

print("Total samples where Chunkformer is significantly shorter (>30% shorter):", len(chunk_shorter))
for cid, ct, wt in chunk_shorter[:15]:
    print(f"[{cid}]")
    print("  CHUNK  :", ct)
    print("  WHISPER:", wt)

print("\n" + "="*50 + "\n")
print("Total samples where Whisper is significantly shorter (>30% shorter):", len(whisper_shorter))
for cid, ct, wt in whisper_shorter[:15]:
    print(f"[{cid}]")
    print("  CHUNK  :", ct)
    print("  WHISPER:", wt)
