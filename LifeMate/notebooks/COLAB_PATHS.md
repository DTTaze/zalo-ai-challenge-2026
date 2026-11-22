# Bảng Quy Chuẩn Đường Dẫn Google Drive Cho Pipeline Colab (LifeMate ZAC 2026)

Tài liệu này ghi chú chi tiết và chuẩn hóa toàn bộ các đường dẫn lưu trữ trên **Google Drive** khi thực thi pipeline của bài thi **LifeMate (Zalo AI Challenge 2026)** trên môi trường **Google Colab** (áp dụng cho cả **Public Test** và **Private Test**).

---

## 1. Bảng Tổng Hợp Đường Dẫn Chuẩn Trên Google Drive

Khi đã mount Google Drive tại Colab qua lệnh `drive.mount('/content/drive')`, toàn bộ tài nguyên của dự án được tổ chức tập trung tại:
> **Thư mục gốc:** `/content/drive/MyDrive/zaic-2026/lifemate/`

### A. Dành Cho Private Test (Đợt Thi Cuối Cùng - 625 Mẫu)

| STT | Thành phần | Đường dẫn thực tế trên Google Drive (`dangthanhtai.contact@gmail.com`) | Mô tả & Trạng thái kiểm tra thực tế |
| :--- | :--- | :--- | :--- |
| **1** | **File Zip Chuẩn (Khuyên dùng)** | `/content/drive/MyDrive/zaic-2026/lifemate/private_test.zip` (`396.6 MB`) | **Nguyên vẹn 100%** (11.220 files: đủ 625 `audio/`, 625 `private_test_environment/*/state.json`, 69 `zaic_tools/apps/*.py`). Notebook sẽ tự động giải nén file này ra ổ SSD Colab (`/content/working/data_extracted/private_test`) trong ~5 giây. |
| **2** | **Thư mục `private_test/` trên Drive** | `/content/drive/MyDrive/zaic-2026/lifemate/private_test` | ⚠️ **Lưu ý:** Thư mục giải nén upload qua trình duyệt bị rớt 210 mẫu trong `private_test_environment/` (chỉ có 415/625 mẫu từ `private_0214`) và thiếu thư mục con `zaic_tools/apps/`. Do đó Notebook đã được cấu hình **tự động bỏ qua thư mục bị thiếu này và giải nén trực tiếp từ `private_test.zip`**. |
| **3** | **File Test JSONL (sau giải nén)** | `/content/working/data_extracted/private_test/private_test.jsonl` | Chứa 625 mẫu kiểm thử private (`private_0001` .. `private_0625`). |
| **4** | **Tools Catalog (sau giải nén)** | `/content/working/data_extracted/private_test/private_test_tools_catalog.json` | Danh mục 207 schema công cụ của private test. |
| **5** | **Thư viện zaic_tools (sau giải nén)**| `/content/working/data_extracted/private_test/zaic_tools/` | Module `zaic_tools` kèm đầy đủ 69 file trong `zaic_tools/apps/`. |
| **6** | **Thư mục Audio & Environment** | `/content/working/data_extracted/private_test/audio/` & `private_test_environment/` | Chứa đủ 625 thư mục `.wav` và 625 `state.json` trên SSD cục bộ của Colab (tốc độ đọc nhanh gấp 20 lần đọc qua Drive mount). |
| **7** | **ASR Output Dir** | `/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/` | Thư mục lưu kết quả nhận dạng giọng nói. |
| **8** | **File Output ASR Private** | `/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_private_test_transcripts.jsonl` | File JSONL lưu transcript nhận dạng riêng cho `private_test` (tách biệt với `asr_006_gipformer_transcripts.jsonl` của `public_test`). |
| **9** | **Thư mục Submission**| `/content/drive/MyDrive/zaic-2026/lifemate/submissions/` | Thư mục chứa bài nộp kết quả cuối cùng tự động đồng bộ về Drive. |
| **10**| **File Nộp Bài Chuẩn**| `/content/drive/MyDrive/zaic-2026/lifemate/submissions/submission.jsonl` (và `private_test_submission.jsonl`) | File nộp bài định dạng JSONL (`id`, `tool_calls`, `state_hash`) đủ 625 dòng nộp lên hệ thống ZAC. |
| **11**| **File Nén Dự Phòng** | `/content/drive/MyDrive/zaic-2026/lifemate/submissions/lifemate_private_test_submission.zip` | File ZIP đóng gói bài nộp dự phòng. |

---

### B. Dành Cho Public Test (634 Mẫu - Tham Khảo & Đối Soát)

| STT | Thành phần | Đường dẫn trên Google Drive | Mô tả & Vai trò |
| :--- | :--- | :--- | :--- |
| **1** | **Dataset Root** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test` | Thư mục dataset public_test giải nén. |
| **2** | **File Test JSONL** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/public_test.jsonl` | Chứa 634 mẫu kiểm thử public. |
| **3** | **Tools Catalog** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/public_test_tools_catalog.json` | Danh mục schema công cụ public_test. |
| **4** | **Thư viện zaic_tools** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/zaic_tools/` | Module `zaic_tools` của public_test. |
| **5** | **Thư mục Audio** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/audio/` | Chứa các file `.wav` giọng nói public_test. |
| **6** | **File Output ASR** | `/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_transcripts.jsonl` | File transcript ASR public_test. |
| **7** | **File Nộp Bài** | `/content/drive/MyDrive/zaic-2026/lifemate/submissions/submission.jsonl` | File kết quả public_test. |

---

## 2. Lựa Chọn Luồng Thực Thi Tạo Private Submission

Hệ thống cung cấp **2 phương án thực thi** tối ưu:

### 🌟 PHƯƠNG ÁN 1: Chạy All-in-One Flagship Notebook (KHUYÊN DÙNG - Nhanh & Thuận Tiện Nhất)
- **File Notebook:** [`LifeMate/notebooks/best/lifemate-zac-2026.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/lifemate-zac-2026.ipynb)
- **Điểm số kỷ lục:** **61.78000** (Public Leaderboard).
- **Đặc điểm:** Tích hợp trọn gói End-to-End từ cài đặt, kết nối Google Drive, tải model Hugging Face, khởi chạy local vLLM Server, chạy Gipformer ASR đa luồng trên CPU song song với Agent E1P2 ReAct trên GPU, tự động kiểm tra tính hợp lệ và tự động đồng bộ kết quả về Google Drive.
- **Môi trường chạy:** Chạy mượt mà trên **Google Colab** (1x GPU T4 / L4 / A100) hoặc **Kaggle** (2x GPU T4 sharding ~16 phút).

### 🧩 PHƯƠNG ÁN 2: Chạy Luồng Modular Từng Bước (ASR trước -> Agent sau)
- **Bước 1:** Chạy [`LifeMate/notebooks/best/02_asr_inference_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/02_asr_inference_best.ipynb)
  - Tải Gipformer 68M ONNX, nhận dạng toàn bộ audio của `private_test` kèm Contextual Hotwords Biasing từ `user_profile`.
  - Tự động lưu `asr_private_test_transcripts.jsonl` vào Google Drive.
- **Bước 2:** Chạy [`LifeMate/notebooks/best/04_agent_inference_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb)
  - Tự động nạp transcript từ Bước 1 qua Google Drive (bỏ qua bước xử lý âm thanh, tăng tốc gấp 3).
  - Khởi động local vLLM server nạp `Qwen/Qwen3.5-4B` + LoRA `p1/e1/synth`.
  - Chạy vòng lặp ReAct Agent với `RuntimeStateTracker` chống lỗi done=False và `dedup_calls`.
  - Tự động kiểm tra tính toàn vẹn và lưu `submission.jsonl` về Google Drive.

---

## 3. Các Lệnh Thao Tác Nhanh Trên Colab

### A. Lệnh Mount Google Drive
```python
from google.colab import drive
drive.mount('/content/drive')
```

### B. Lệnh Kiểm Tra Thư Mục Private Test Trên Drive
```bash
!ls -lh "/content/drive/MyDrive/zaic-2026/lifemate/private_test/private_test"
# Hoặc nếu bạn đặt tại:
!ls -lh "/content/drive/MyDrive/zaic-2026/lifemate/private_test"
```

### C. Lệnh Kiểm Tra Kết Quả Submission Sau Khi Chạy Xong
```bash
!ls -lh "/content/drive/MyDrive/zaic-2026/lifemate/submissions"
!head -n 5 "/content/drive/MyDrive/zaic-2026/lifemate/submissions/submission.jsonl"
!wc -l "/content/drive/MyDrive/zaic-2026/lifemate/submissions/submission.jsonl"
# Kết quả phải trả về đúng 625 dòng cho private_test!
```
