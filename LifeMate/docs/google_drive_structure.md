# Cấu Trúc Thư Mục Chuẩn Trên Google Drive & Colab SSD (LifeMate ZAC 2026)

Tài liệu này ghi lại cấu trúc thư mục thực tế trên **Google Drive** (`dangthanhtai.contact@gmail.com`) đã được kiểm tra trực tiếp qua Google Drive API, cùng quy chuẩn ánh xạ đường dẫn sang ổ cứng **Colab Local SSD** khi chạy suy luận tạo file nộp bài **Private Submission** (`625` mẫu).

---

## 1. Sơ Đồ Cây Thư Mục Thực Tế Trên Google Drive

Khi mount Google Drive trên Google Colab (`drive.mount('/content/drive')`), thư mục gốc của dự án nằm tại:
> **Đường dẫn gốc:** `/content/drive/MyDrive/zaic-2026/lifemate/` (Drive Folder ID: `1ohKxNyFU_cWDxoS2cUiGFa6dG3v8EiU8`)

```text
/content/drive/MyDrive/
├── zaic-2026/ (ID: 1Aq-csTbFQgBVe_cxKudbDJ6k3uFjyyo1)
│   └── lifemate/ (ID: 1ohKxNyFU_cWDxoS2cUiGFa6dG3v8EiU8)
│       │
│       ├── 📦 private_test.zip (ID: 1zY89tt5C_zt2-qNJsHDDlwL3SP4nZyUQ | 396.6 MB - 415,899,975 bytes)
│       │   └── [CHUẨN & NGUYÊN VẸN 100% - 11.220 files]
│       │       ├── README.md, VERSION
│       │       └── private_test/
│       │           ├── private_test.jsonl               (625 mẫu test: private_0001 .. private_0625)
│       │           ├── private_test_tools_catalog.json  (207 tool schemas)
│       │           ├── sample_submission.jsonl          (3 mẫu ví dụ định dạng nộp bài)
│       │           ├── audio/                           (Đủ 625 thư mục con private_0001 .. private_0625 chứa file .wav)
│       │           ├── private_test_environment/        (Đủ 625 thư mục con chứa state.json ban đầu của từng mẫu)
│       │           └── zaic_tools/                      (Bộ runtime chấm điểm của BTC, gồm đầy đủ 69 file trong zaic_tools/apps/)
│       │
│       ├── ⚠️ private_test/ (ID: 111A5zyBqaT6MOO0m1631VG9mJmzYWJIm | Thư mục giải nén upload qua trình duyệt)
│       │   ├── audio/                                   (Có 625 thư mục con)
│       │   ├── private_test_environment/                (⚠️ CHỈ CÓ 415/625 thư mục từ private_0214; bị thiếu 210 mẫu private_0001..0213)
│       │   ├── zaic_tools/                              (⚠️ BỊ THIẾU HOÀN TOÀN thư mục con `apps/` gồm 69 file .py)
│       │   ├── private_test.jsonl                       (2.7 MB)
│       │   ├── private_test_tools_catalog.json          (125.6 KB)
│       │   └── sample_submission.jsonl                  (588 B)
│       │
│       ├── 📦 train+public_test.zip (ID: 1GWoquRgHICWyv3bM4LpTpJjKvZCT3F0I | 835.8 MB)
│       ├── 📁 train+public_test/    (ID: 1qIzjuUu_CpMgr94xqaOzpqBAcZO_2Ygu | Chứa train/ và public_test/)
│       │
│       ├── 📁 asr_inference/        (ID: 1EunEknul_LX-prXFfNEsQMXDKmZuGgd0)
│       │   ├── asr_006_gipformer_transcripts.jsonl      (554.9 KB - Transcript của public_test)
│       │   ├── asr_transcripts.jsonl                    (554.9 KB - Transcript của public_test)
│       │   └── asr_private_test_transcripts.jsonl       (Sẽ được tạo nếu chạy Notebook 02 trên private_test)
│       │
│       ├── 📁 submissions/          (ID: 1fMfolcZqmzST32VvYGhfsFxpvh-5e8Z0 | Nơi lưu tự động kết quả nộp bài)
│       │   ├── submission.jsonl                         (File nộp bài chuẩn định dạng BTC)
│       │   ├── private_test_submission.jsonl            (Bản sao định danh rõ split private_test)
│       │   └── lifemate_private_test_submission.zip     (File nén dự phòng chứa submission.jsonl + trace)
│       │
│       ├── 📁 docker_submission/    (ID: 1saebUEghxTH2tOsZGLlkH34jU2ECibWO)
│       │   └── zaic2026_lifemate_makeptitgreatagain.tar.gz (16.84 GB - Docker Image đã nộp cho BTC)
│       │
│       ├── 📦 lifemate_pkg.zip      (ID: 1uDAsDoVrP1wKBljtPzTAR25QofKa94SI | 27.6 KB - Gói mã nguồn build Docker)
│       ├── 📁 checkpoint_best/      (ID: 1NraW0YDnfAu1sUx--hQCSrp6x2rSC3Is | Adapter LoRA Qwen)
│       ├── 📁 llm-lora-p2/          (ID: 1IP8-AtfBbBLCngXpPf96UCY9I8T6hHg6 | Adapter LoRA p2)
│       ├── 📁 whisper_turbo_lora/   (ID: 16lXhYQFo9FuI03V7Ef_aoTmkMfATS7FX)
│       └── 📓 99_colab_docker_build_and_submit.ipynb
│
└── Colab Notebooks/ (ID: 1epjxh-vljiIXl4uSBLhY_r7Y__Vhe2XY)
    └── 📓 lifemate-zac-2026.ipynb   (Notebook chạy End-to-End trên Colab)
```

---

## 2. Lưu Ý Quan Trọng Về Dữ Liệu `private_test` Trên Google Drive

1. **Không đọc trực tiếp từ thư mục giải nén `/content/drive/MyDrive/zaic-2026/lifemate/private_test/`:**
   - Do việc tải thư mục chứa hơn 11.000 file nhỏ qua giao diện web Google Drive bị rớt file, thư mục `private_test/` giải nén sẵn trên Drive **bị thiếu 210 mẫu đầu tiên** (`private_0001` đến `private_0213`) trong `private_test_environment/` và **thiếu toàn bộ thư mục `zaic_tools/apps/`**.
2. **Luôn giải nén từ `/content/drive/MyDrive/zaic-2026/lifemate/private_test.zip` ra SSD cục bộ của Colab (`/content/working/data_extracted`):**
   - File `private_test.zip` (`396.6 MB`, `415,899,975` bytes) trên Drive đầy đủ 100% toàn bộ `11.220` files.
   - Giải nén ra ổ cứng SSD cục bộ của Colab chỉ mất **~5–8 giây** và giúp tốc độ đọc âm thanh + khởi tạo `ToolEnv` nhanh gấp **15–20 lần** so với đọc qua FUSE mount của Google Drive.

---

## 3. Cấu Trúc Thư Mục Làm Việc Chuẩn Trên Máy Ảo Colab (`/content/working`)

Khi chạy notebook [`LifeMate/notebooks/best/lifemate-zac-2026.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/lifemate-zac-2026.ipynb), hệ thống tự động thiết lập cấu trúc chuẩn trên SSD cục bộ của máy ảo:

```text
/content/working/ (hoặc /kaggle/working/ trên Kaggle)
├── data_extracted/
│   └── private_test/                        (Giải nén từ /content/drive/MyDrive/zaic-2026/lifemate/private_test.zip)
│       ├── private_test.jsonl               (625 dòng)
│       ├── private_test_tools_catalog.json  (207 tools)
│       ├── audio/                           (625 thư mục mẫu âm thanh .wav)
│       ├── private_test_environment/        (625 thư mục mẫu state.json)
│       └── zaic_tools/                      (Đầy đủ executor.py, validate.py, utils.py và apps/*.py)
│
├── data_root/
│   └── private_test -> /content/working/data_extracted/private_test (Symlink chuẩn cho Predictor.find_split())
│
├── src/                                     (Được tự động thêm vào sys.path ở Bước 4, Bước 6 và Bước 7)
│   └── lifemate/
│       ├── __init__.py
│       ├── agent.py
│       ├── asr.py
│       ├── context.py
│       ├── data.py
│       ├── docker_predict.py
│       ├── ensemble.py
│       ├── history.py
│       ├── llm.py
│       └── toolenv.py
│
├── models/
│   ├── qwen3.5-4b/                          (Base LLM: Qwen/Qwen3.5-4B)
│   └── lifemate-final/                      (Checkpoint: hugebenevolence/lifemate-final)
│       ├── asr-gipformer/                   (encoder.onnx, decoder.onnx, joiner.onnx, tokens.txt)
│       ├── llm-lora-p1/                     (Adapter chính đạt kỷ lục 61.78000 điểm)
│       ├── llm-lora-e1/
│       └── llm-lora-synth/
│
├── submission.jsonl                         (File kết quả chuẩn nộp lên portal ZAC - 625 dòng)
├── private_test_submission.jsonl            (Bản sao kết quả theo tên split)
├── jupyter_private_test_submission.jsonl    (File kết quả kèm thời gian chạy ms từng mẫu)
└── lifemate_private_test_submission.zip     (Gói ZIP tự động đồng bộ về Google Drive /submissions/)
```

---

## 4. Bảng Kiểm Tra Tính Toàn Vẹn Trước & Sau Khi Chạy

| Hạng mục kiểm tra | Giá trị chuẩn bắt buộc cho `private_test` | Cách notebook tự động xác thực |
| :--- | :--- | :--- |
| **File danh sách mẫu** | `private_test.jsonl` có đúng **625 dòng** | Đếm số dòng khác rỗng khi khởi tạo `setup_data_root()` |
| **Danh mục công cụ** | `private_test_tools_catalog.json` có **207 tools** | Kiểm tra qua `lifemate.data.catalog()` |
| **Môi trường `state.json`** | Đủ **625 file** `private_test_environment/private_*/state.json` | Kiểm tra số lượng file `== 625` và kiểm tra `private_0001/state.json` |
| **Thư viện `zaic_tools`** | Có đủ `zaic_tools/apps/__init__.py` (`69` file `.py`) | Kiểm tra trước khi nạp `new_env()` |
| **File kết quả nộp bài** | `submission.jsonl` có đúng **625 dòng**, `missing_hash == 0` | `assert len(rows) == 625` và `assert missing_hash == 0` ở Bước 8 |
