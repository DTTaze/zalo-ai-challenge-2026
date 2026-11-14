import json
import re

with open('LifeMate/asr_predictions/asr_chunkformer_rnnt_large_vie_finetuned.jsonl', 'r', encoding='utf-8') as f:
    chunk_lines = [json.loads(l) for l in f]

with open('LifeMate/asr_predictions/asr_004_whisper_turbo_experiment.jsonl', 'r', encoding='utf-8') as f:
    whisper_lines = [json.loads(l) for l in f]

# Let's inspect downstream impact on LifeMate:
# How many samples have tools?
# Let's count potential fatal errors in both files:
# 1. Chunkformer fatal: missing temperature number, missing seat number, missing hour number, missing percent
fatal_chunk = []
for cd in chunk_lines:
    t = cd['audio_text'].lower()
    cid = cd['id']
    issues = []
    if re.search(r'\b(phòng khách|phòng ngủ|phòng làm việc|điều hoà)\s+độ\b', t):
        issues.append("missing_temp_number")
    if 'ô tô chỗ' in t or 'xe chỗ' in t:
        issues.append("missing_car_seats")
    if re.search(r'\bbáo thức\s+giờ\b', t) or re.search(r'\blúc\s+giờ\b', t):
        issues.append("missing_alarm_hour")
    if re.search(r'\bđể\s+phần trăm\b', t) or re.search(r'\bgiảm còn\s+phần trăm\b', t):
        issues.append("missing_brightness_pct")
    if issues:
        fatal_chunk.append((cid, issues, t))

print(f"Chunkformer samples with fatal dropped parameters: {len(fatal_chunk)} ({len(fatal_chunk)/634*100:.1f}%)")
for cid, issues, t in fatal_chunk[:10]:
    print(f"  {cid}: {issues} -> {t}")

# 2. Whisper fatal: severe phonetic garble or distorted entities/actions
# Let's check obvious phonetic distortions in Whisper
whisper_distortion_keywords = [
    'trừng điện', 'bấy báo', 'chiến rễ', 'máy mới', 'mấy mưa', 'từ hứa', 'cần hạ',
    'hạ canh', 'truyền đỉnh', 'truyền thuyền', 'nửa triệu na', 'khoái đi', 'phần hai',
    'mươi mồm', 'đặt phản', 'chuyển cả', 'đóng hồ', 'chú nhà', 'rèo sớm', 'không rám',
    'xảm rồi', 'đáng dạng', 'đổi chói', 'nối cơm', 'lay ví', 'khiển cho', 'phạm mùng',
    'đọc hồ', 'trên nguyễn', 'uống bò', 'quý cho tuấn', 'dự hoà', 'cách tránh', 'hai tim'
]

fatal_whisper = []
for wd in whisper_lines:
    t = wd['audio_text'].lower()
    cid = wd['id']
    found = [k for k in whisper_distortion_keywords if k in t]
    if found:
        fatal_whisper.append((cid, found, wd['audio_text']))

print(f"\nWhisper samples with known phonetic distortions (from list): {len(fatal_whisper)} ({len(fatal_whisper)/634*100:.1f}%)")
for cid, found, t in fatal_whisper[:10]:
    print(f"  {cid}: {found} -> {t}")
