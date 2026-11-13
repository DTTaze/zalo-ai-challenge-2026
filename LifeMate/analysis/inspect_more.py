import json
import re

with open('LifeMate/asr_predictions/asr_chunkformer_rnnt_large_vie_finetuned.jsonl', 'r', encoding='utf-8') as f:
    chunk_lines = [json.loads(l) for l in f]

with open('LifeMate/asr_predictions/asr_004_whisper_turbo_experiment.jsonl', 'r', encoding='utf-8') as f:
    whisper_lines = [json.loads(l) for l in f]

# Let's inspect samples 41 to 100
for i in range(40, 70):
    cd = chunk_lines[i]
    wd = whisper_lines[i]
    cid = cd['id']
    ct = cd['audio_text']
    wt = wd['audio_text']
    
    # check if they differ
    c_clean = re.sub(r'[^\w\s]', '', ct).lower().strip()
    w_clean = re.sub(r'[^\w\s]', '', wt).lower().strip()
    if c_clean != w_clean:
        print(f"[{cid}]")
        print(f"  CHUNK  : {ct}")
        print(f"  WHISPER: {wt}")
