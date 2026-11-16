import json
from pathlib import Path

nb_path = Path("LifeMate/notebooks/experiments/01_train_asr.ipynb")
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Cell 10: Collect audio pairs + Hard Example Oversampling
new_cell_10_code = '''# Thu thập toàn bộ các cặp (audio, text) từ cả câu lệnh chính VÀ các lượt nói user trong history
import re
from collections import Counter

audio_text_pairs = []
seen_audio_paths = set()

with open(cfg.TRAIN_JSONL, "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip(): continue
        item = json.loads(line)
        
        # 1. Câu lệnh chính của sample
        rel_audio = item.get("audio")
        text = item.get("audio_text", "").strip()
        if rel_audio and text:
            full_audio_path = cfg.TRAIN_DIR / rel_audio
            if full_audio_path.exists() and str(full_audio_path) not in seen_audio_paths:
                audio_text_pairs.append({"audio_path": full_audio_path, "text": text})
                seen_audio_paths.add(str(full_audio_path))
                
        # 2. Các lượt nói người dùng trong history (khôi phục từ trường audio_text)
        for h in item.get("history", []):
            if h.get("role") == "user" and h.get("audio"):
                h_text = (h.get("audio_text") or h.get("text", "")).strip()
                if h_text:
                    h_path = cfg.TRAIN_DIR / h["audio"]
                    if h_path.exists() and str(h_path) not in seen_audio_paths:
                        audio_text_pairs.append({"audio_path": h_path, "text": h_text})
                        seen_audio_paths.add(str(h_path))

print(f"Tổng số cặp âm thanh cơ sở: {len(audio_text_pairs)}")

# 3. Hard-Example Oversampling: Nhân đôi trọng số các mẫu chứa số tiền, ngày giờ, tên tiếng Anh, địa danh
hard_patterns = re.compile(r"\\b(?:triệu|trăm|nghìn|tỷ|k|đồng|vnd|sáng|chiều|tối|mai|hôm nay|thứ|chủ nhật|dad|han|sgn|cxr|vov|vtv|htv|grab|zalo|shopee|lazada|sms|ott|pantry|booking|flight)\\b|[0-9]+", re.I)
hard_pairs = [p for p in audio_text_pairs if hard_patterns.search(p["text"])]
print(f"Số mẫu hard examples được nhân đôi (oversample 2x): {len(hard_pairs)}")

# Gộp tập huấn luyện hoàn chỉnh
audio_text_pairs = audio_text_pairs + hard_pairs
print(f"Tổng số mẫu sau oversampling: {len(audio_text_pairs)}")
print(f"Ví dụ: {audio_text_pairs[0]['audio_path'].name} -> '{audio_text_pairs[0]['text']}'")
'''

nb["cells"][10]["source"] = [new_cell_10_code]

# Cell 18: Save Checkpoint + Export Domain Lexicon
new_cell_18_code = '''import shutil
import json

cfg.OUTPUT_LOCAL_DIR.mkdir(parents=True, exist_ok=True)
model.save_pretrained(str(cfg.OUTPUT_LOCAL_DIR))
processor.save_pretrained(str(cfg.OUTPUT_LOCAL_DIR))

# Trích xuất Domain Lexicon (từ vựng chuẩn của 36 ứng dụng, thực thể, mã sân bay, kênh truyền hình)
catalog_path = cfg.TRAIN_DIR / "train_tools_catalog.json"
lexicon = {
    "apps": [],
    "tools": [],
    "iata": ["HAN", "DAD", "SGN", "CXR", "DLI", "HPH", "VII", "HUI", "VCL", "UIH", "BMV", "PQC", "VCS"],
    "channels": ["VTV1", "VTV2", "VTV3", "VTV6", "HTV7", "HTV9", "VOV1", "VOV2", "VOV3"],
    "currencies": ["đồng", "vnd", "triệu", "nghìn", "trăm", "tỷ", "k"]
}
if catalog_path.exists():
    with open(catalog_path, "r", encoding="utf-8") as f:
        cat_data = json.load(f)
        for app in cat_data.get("apps", []):
            lexicon["apps"].append({"id": app["id"], "name_vi": app.get("name_vi", ""), "name": app.get("name", "")})
            for tool in app.get("tools", []):
                lexicon["tools"].append(tool["name"])

# Lưu domain_lexicon.json ra cả local và Drive
lexicon_local = cfg.OUTPUT_LOCAL_DIR / "domain_lexicon.json"
with open(lexicon_local, "w", encoding="utf-8") as f:
    json.dump(lexicon, f, ensure_ascii=False, indent=2)

print(f"Đang đồng bộ LoRA và Domain Lexicon sang Google Drive: {cfg.OUTPUT_DRIVE_DIR}...")
for f in cfg.OUTPUT_LOCAL_DIR.glob("*"):
    dest = cfg.OUTPUT_DRIVE_DIR / f.name
    if f.is_file():
        shutil.copy2(f, dest)
        print(f"  + {f.name} ({f.stat().st_size / 1024:.1f} KB)")

print(f"✓ Đã lưu thành công Whisper LoRA và domain_lexicon.json vào Google Drive: {cfg.OUTPUT_DRIVE_DIR}!")
'''

nb["cells"][18]["source"] = [new_cell_18_code]

with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, indent=1, ensure_ascii=False)

print(f"✓ Đã nâng cấp thành công {nb_path}!")
