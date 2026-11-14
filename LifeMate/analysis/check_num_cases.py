import json

with open('LifeMate/asr_predictions/asr_chunkformer_rnnt_large_vie_finetuned.jsonl', 'r', encoding='utf-8') as f:
    chunk_lines = [json.loads(l) for l in f]

with open('LifeMate/asr_predictions/asr_004_whisper_turbo_experiment.jsonl', 'r', encoding='utf-8') as f:
    whisper_lines = [json.loads(l) for l in f]

print("=== Main cases where Chunkformer dropped numbers ===")
for cd, wd in zip(chunk_lines, whisper_lines):
    ct = cd['audio_text']
    wt = wd['audio_text']
    if 'độ' in ct and ('phòng khách độ' in ct.lower() or 'phòng ngủ độ' in ct.lower()):
        print(f"[{cd['id']}]")
        print(f"  Chunk:   {ct}")
        print(f"  Whisper: {wt}")

print("\n=== Cases where Whisper dropped numbers or distorted numbers ===")
for cd, wd in zip(chunk_lines, whisper_lines):
    ct = cd['audio_text']
    wt = wd['audio_text']
    if 'mươi mồm' in wt.lower() or 'nửa triệu na' in wt.lower() or 'bấy báo' in wt.lower():
        print(f"[{cd['id']}]")
        print(f"  Chunk:   {ct}")
        print(f"  Whisper: {wt}")
