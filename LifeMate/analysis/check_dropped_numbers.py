import json
import re

with open('LifeMate/asr_predictions/asr_chunkformer_rnnt_large_vie_finetuned.jsonl', 'r', encoding='utf-8') as f:
    chunk_lines = [json.loads(l) for l in f]

with open('LifeMate/asr_predictions/asr_004_whisper_turbo_experiment.jsonl', 'r', encoding='utf-8') as f:
    whisper_lines = [json.loads(l) for l in f]

# Check words for numbers in chunkformer
viet_numbers = ['một', 'hai', 'ba', 'bốn', 'năm', 'sáu', 'bảy', 'tám', 'chín', 'mười', 'mươi', 'trăm', 'nghìn', 'triệu', 'nửa', 'rưỡi']

# Count how many times "độ" has a number before it in chunk vs whisper
def check_temperature(lines, name):
    pattern = re.compile(r'(\w+)\s+độ')
    dropped = 0
    total_do = 0
    for d in lines:
        t = d['audio_text'].lower()
        matches = re.findall(r'(\S+)\s+độ\b', t)
        for m in matches:
            total_do += 1
            # check if m is a number or word like "phòng ngủ", "khách", "ẩm", etc.
            if m in ['khách', 'ngủ', 'ẩm', 'nhiệt', 'chế', 'mấy', 'bật', 'phòng']:
                dropped += 1
    print(f"{name}: Total 'độ' occurrences: {total_do}, without number before it: {dropped}")

check_temperature(chunk_lines, "Chunkformer")
check_temperature(whisper_lines, "Whisper")

# Check brightness / percentage "phần trăm"
def check_percent(lines, name):
    dropped = 0
    total_pct = 0
    for d in lines:
        t = d['audio_text'].lower()
        matches = re.findall(r'(\S+)\s+phần trăm\b', t)
        for m in matches:
            total_pct += 1
            if m in ['để', 'còn', 'lại', 'xuống', 'lên', 'khoảng', 'mức']:
                dropped += 1
    print(f"{name}: Total 'phần trăm' occurrences: {total_pct}, without number before it: {dropped}")

check_percent(chunk_lines, "Chunkformer")
check_percent(whisper_lines, "Whisper")

# Check "ô tô chỗ"
def check_car_seats(lines, name):
    dropped = 0
    total_car = 0
    for d in lines:
        t = d['audio_text'].lower()
        if 'ô tô chỗ' in t or 'xe chỗ' in t:
            dropped += 1
        if 'ô tô' in t or 'xe' in t:
            total_car += 1
    print(f"{name}: 'ô tô chỗ' / 'xe chỗ' (missing seat count 4/7): {dropped}")

check_car_seats(chunk_lines, "Chunkformer")
check_car_seats(whisper_lines, "Whisper")
