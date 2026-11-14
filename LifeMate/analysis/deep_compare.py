import json
import re
from collections import Counter

with open('LifeMate/asr_predictions/asr_chunkformer_rnnt_large_vie_finetuned.jsonl', 'r', encoding='utf-8') as f:
    chunk_lines = [json.loads(l) for l in f]

with open('LifeMate/asr_predictions/asr_004_whisper_turbo_experiment.jsonl', 'r', encoding='utf-8') as f:
    whisper_lines = [json.loads(l) for l in f]

def clean_norm(s):
    if not s:
        return ""
    # remove punctuation
    s = re.sub(r'[^\w\s]', ' ', s)
    # collapse whitespace
    s = re.sub(r'\s+', ' ', s).strip().lower()
    return s

# Word-to-digit basic mapping for comparison
word_num_map = {
    'không': '0', 'một': '1', 'hai': '2', 'ba': '3', 'bốn': '4',
    'năm': '5', 'sáu': '6', 'bảy': '7', 'tám': '8', 'chín': '9', 'mười': '10'
}

exact_norm_match = 0
total = len(chunk_lines)

diffs = []

for cd, wd in zip(chunk_lines, whisper_lines):
    cid = cd['id']
    ct = cd['audio_text']
    wt = wd['audio_text']
    
    c_norm = clean_norm(ct)
    w_norm = clean_norm(wt)
    
    if c_norm == w_norm:
        exact_norm_match += 1
    else:
        diffs.append((cid, ct, wt, c_norm, w_norm))

print(f"Total samples: {total}")
print(f"Normalized exact matches: {exact_norm_match} ({exact_norm_match/total*100:.2f}%)")
print(f"Samples with differences: {len(diffs)} ({len(diffs)/total*100:.2f}%)")

# Let's inspect differences in detail
# Look for common patterns of garbled words or obvious errors in Whisper
obvious_whisper_errors = []
obvious_chunk_errors = []

for cid, ct, wt, cn, wn in diffs:
    cw = cn.split()
    ww = wn.split()
    # Check for nonsense/phonetic garble in whisper
    # or missing words
    pass

print("\n--- SAMPLE DIFFERENCES (25 samples) ---")
for cid, ct, wt, cn, wn in diffs[:30]:
    print(f"ID: {cid}")
    print(f"  Chunkformer : {ct}")
    print(f"  Whisper 004 : {wt}")
    print()
