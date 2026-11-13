import json
import re

with open('LifeMate/asr_predictions/asr_chunkformer_rnnt_large_vie_finetuned.jsonl', 'r', encoding='utf-8') as f:
    chunk_lines = [json.loads(l) for l in f]

with open('LifeMate/asr_predictions/asr_004_whisper_turbo_experiment.jsonl', 'r', encoding='utf-8') as f:
    whisper_lines = [json.loads(l) for l in f]

print("=== 1. Domain Entities & Acronyms ===")
acronyms = ['sms', 'zalo', 'sjc', 'ron95', 'ron 95', 'evn', 'sawaco', 'vtv', 'tivi', 'tv']

for acr in acronyms:
    c_count = sum(1 for d in chunk_lines if acr in d['audio_text'].lower())
    w_count = sum(1 for d in whisper_lines if acr in d['audio_text'].lower())
    print(f"Term '{acr}': Chunkformer = {c_count}, Whisper = {w_count}")

print("\n=== 2. Missing numbers in Chunkformer (e.g., 'giờ sáng', 'giờ tối', 'độ giúp') ===")
missing_num_patterns = [
    r'\bbáo thức giờ\b',
    r'\blúc giờ\b',
    r'\bmai giờ\b',
    r'\bphòng khách độ\b',
    r'\bđiều hoà độ\b',
    r'\bkhoảng độ\b',
]

for pat in missing_num_patterns:
    c_matches = [d['id'] for d in chunk_lines if re.search(pat, d['audio_text'].lower())]
    w_matches = [d['id'] for d in whisper_lines if re.search(pat, d['audio_text'].lower())]
    print(f"Pattern '{pat}': Chunkformer = {len(c_matches)} {c_matches[:5]}, Whisper = {len(w_matches)} {w_matches[:5]}")

print("\n=== 3. Critical Severe Phonetic Errors in Whisper ===")
# List of known Whisper misrecognitions from ASR_LOG and first inspection
whisper_garbles = [
    ('trừng điện', 'tiền điện'),
    ('bấy báo tiện', 'bay ba tiếng'),
    ('chiến rễ', 'chuyến rẻ'),
    ('máy mới', 'mai mưa'),
    ('từ hứa', 'từ ví'),
    ('cần hạ', 'rồi nạp'),
    ('mấy bay hạ canh', 'máy bay hạ cánh'),
    ('truyền đỉnh', 'truyền hình'),
    ('truyền thuyền', 'truyền hình'),
    ('năm nửa triệu na', 'năm rưỡi chiều nay'),
    ('khoái đi', 'cô ấy đi'),
    ('phần hai', 'tầng hai'),
    ('tháng mươi mồm', 'tháng mười một'),
    ('đặt phản', 'đặt vé'),
    ('chuyển cả', 'chuyển trả'),
    ('đóng hồ', 'đóng hộ'),
    ('chú nhà', 'chủ nhà'),
    ('rèo sớm', 'ra sớm'),
    ('không rám', 'khô ráo'),
]

found_garbles = 0
for cd, wd in zip(chunk_lines, whisper_lines):
    cid = cd['id']
    wt = wd['audio_text'].lower()
    ct = cd['audio_text'].lower()
    for bad, good in whisper_garbles:
        if bad in wt:
            found_garbles += 1
            print(f"[{cid}] Whisper had '{bad}', Chunkformer had '{good}':")
            print(f"  W: {wd['audio_text']}")
            print(f"  C: {cd['audio_text']}")
            break

print(f"\nTotal sample check matches for listed Whisper garbles: {found_garbles}")
