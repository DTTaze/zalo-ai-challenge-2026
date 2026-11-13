# Bảng Quy Chuẩn Đường Dẫn Google Drive Cho Pipeline Colab (LifeMate ZAC 2026)

Tài liệu này ghi chú chi tiết và chuẩn hóa toàn bộ các đường dẫn lưu trữ trên **Google Drive** khi thực thi pipeline của bài thi **LifeMate (Zalo AI Challenge 2026)** trên môi trường **Google Colab**.

---

## 1. Bảng Tổng Hợp Đường Dẫn Chuẩn Trên Google Drive

Khi đã mount Google Drive tại Colab qua lệnh `drive.mount('/content/drive')`, toàn bộ tài nguyên của dự án được tổ chức tập trung tại:
> **Thư mục gốc:** `/content/drive/MyDrive/zaic-2026/lifemate/`

| STT | Thành phần | Đường dẫn trên Google Drive | Mô tả & Vai trò |
| :--- | :--- | :--- | :--- |
| **1** | **Dataset Root** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test` | Thư mục dataset đã giải nén (chứa cả `train` và `public_test`). |
| **2** | **Test Directory** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test` | Thư mục dữ liệu kiểm thử chính. |
| **3** | **File Test JSONL** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/public_test.jsonl` | Chứa danh sách các mẫu test (id, audio path, history, context,...). |
| **4** | **Tools Catalog** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/public_test_tools_catalog.json` | Danh mục toàn bộ schema công cụ thông minh. |
| **5** | **Thư viện zaic_tools** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/` | Nơi chứa module `zaic_tools` (`ToolEnv`, `schema_validate`, `state_hash`). |
| **6** | **Thư mục Audio** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/audio/` | Chứa các file âm thanh `.wav` phục vụ nhận dạng giọng nói. |
| **7** | **ASR Output Dir** | `/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/` | Thư mục xuất kết quả của bước ASR Inference. |
| **8** | **File Output ASR** | `/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_005_whisper_turbo_experiment.jsonl` | File JSONL lưu văn bản nhận dạng sạch (`ASR-005`, gồm 634 câu chính + 1.299 lượt history, Beam Search num_beams=3 + Normalizer). |
| **9** | **ASR Checkpoint** | `/content/drive/MyDrive/zaic-2026/lifemate/whisper_turbo_lora/` (hoặc `whisper_turbo_lora_exp/`) | Trọng số LoRA Whisper Large-v3-Turbo. |
| **10**| **Agent LoRA Checkpoint** | `/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best/` (hoặc `checkpoint_experiment/`) | Thư mục chứa adapter LoRA Qwen3-4B (`adapter_config.json`, `adapter_model.safetensors`, `adapter_base_info.json`). |
| **11**| **File Nộp Bài (Drive)** | `/content/drive/MyDrive/zaic-2026/lifemate/submissions/sub_008_react_qwen4b_best.jsonl` | File kết quả nộp bài cuối cùng tự động đồng bộ về Drive sau khi Agent chạy xong. |
| **12**| **File Nộp Bài (Local Colab)** | `/content/sub_008_react_qwen4b_best.jsonl` | File kết quả nộp bài lưu tạm trên ổ cứng máy ảo Colab. |

---

## 2. Cấu Trúc 2 Thư Mục Notebooks

Dự án phân tách thành 2 thư mục rõ ràng:

1. **[`LifeMate/notebooks/best/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best)**:
   - Chứa flow notebook tạo ra submission có điểm số cao nhất hiện tại (**42.94000** điểm — `SUB-008`):
     - `00_evaluator_best.ipynb`
     - `01_asr_train_best.ipynb`
     - `02_asr_inference_best.ipynb`
     - `03_agent_train_best.ipynb`
     - `04_agent_inference_best.ipynb`

2. **[`LifeMate/notebooks/experiments/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments)**:
   - Chứa duy nhất 1 flow thực nghiệm đang phát triển tại một thời điểm:
     - `00_evaluator_experiment.ipynb`
     - `01_asr_train_experiment.ipynb`
     - `02_asr_inference_experiment.ipynb`
     - `03_agent_train_experiment.ipynb`
     - `04_agent_inference_experiment.ipynb`

---

## 3. Các Lệnh Thao Tác Nhanh Trên Colab

### A. Lệnh Mount Google Drive
```python
from google.colab import drive
drive.mount('/content/drive')
```

### B. Lệnh Giải Nén File ZIP Vào Đúng Thư Mục Trên Drive
```bash
!unzip -q "/content/drive/MyDrive/zaic-2026/lifemate/train+public_test.zip" -d "/content/drive/MyDrive/zaic-2026/lifemate/"
```

### C. Lệnh Kiểm Tra Cấu Trúc Thư Mục Trên Colab
```bash
!ls -lh "/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test"
!ls -lh "/content/drive/MyDrive/zaic-2026/lifemate/asr_inference"
!ls -lh "/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best"
!ls -lh "/content/drive/MyDrive/zaic-2026/lifemate/submissions"
```
