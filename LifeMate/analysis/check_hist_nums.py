import json
import re

with open('LifeMate/asr_predictions/asr_chunkformer_rnnt_large_vie_finetuned.jsonl', 'r', encoding='utf-8') as f:
    chunk_lines = [json.loads(l) for l in f]

with open('LifeMate/asr_predictions/asr_004_whisper_turbo_experiment.jsonl', 'r', encoding='utf-8') as f:
    whisper_lines = [json.loads(l) for l in f]

c_hist_dropped_num = 0
w_hist_dropped_num = 0

for cd, wd in zip(chunk_lines, whisper_lines):
    ch = cd.get('history', [])
    wh = wd.get('history', [])
    for c_turn, w_turn in zip(ch, wh):
        if c_turn.get('role') == 'user':
            ct = (c_turn.get('audio_text') or c_turn.get('text', '')).lower()
            wt = (w_turn.get('audio_text') or w_turn.get('text', '')).lower()
            if 'phòng khách độ' in ct or 'phòng ngủ độ' in ct:
                c_hist_dropped_num += 1
            if 'phòng khách độ' in wt or 'phòng ngủ độ' in wt:
                w_hist_dropped_num += 1

print(f"History turns with dropped temp number: Chunkformer = {c_hist_dropped_num}, Whisper = {w_hist_dropped_num}")
