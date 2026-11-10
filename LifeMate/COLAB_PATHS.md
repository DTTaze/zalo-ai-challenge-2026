# Bảng Quy Chuẩn Đường Dẫn Google Drive Cho Pipeline Colab (LifeMate ZAC 2026)

Tài liệu này ghi chú chi tiết và chuẩn hóa toàn bộ các đường dẫn lưu trữ trên **Google Drive** khi thực thi pipeline suy luận của bài thi **LifeMate (Zalo AI Challenge 2026)** trên môi trường **Google Colab**.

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
| **8** | **File Output ASR** | `/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_002_whisper_large_v3_turbo.jsonl` | File JSONL lưu văn bản nhận dạng từ audio (đầu vào cho Agent LLM). |
| **9** | **ASR Checkpoint** | `/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best/` (hoặc `asr_checkpoint/`) | Trọng số mô hình Whisper ASR (nếu đã fine-tune). Fallback: `whisper-large-v3-turbo`. |
| **10**| **Agent LoRA Checkpoint** | `/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best/` | Thư mục chứa adapter LoRA (`adapter_config.json`, `adapter_model.safetensors`). |
| **11**| **File Nộp Bài (Drive)** | `/content/drive/MyDrive/zaic-2026/lifemate/submissions/submission_react_v4_react_sft.jsonl` | File kết quả nộp bài cuối cùng tự động đồng bộ về Drive sau khi Agent chạy xong. |
| **12**| **File Nộp Bài (Local Colab)** | `/content/submission_react_v4_react_sft.jsonl` | File kết quả nộp bài lưu tạm trên ổ cứng máy ảo Colab. |

---

## 2. Luồng Thực Thi Giữa Các Notebook Chuẩn (Best Pipeline)

```mermaid
flowchart TD
    DriveMount["Mount Google Drive<br/>/content/drive/MyDrive/zaic-2026/lifemate/"]
    
    subgraph GiaiĐoan1 ["Giai đoạn 1: ASR Inference (02_asr_inference_best_turbo.ipynb)"]
        AudioInput["Audio Dataset:<br/>.../train+public_test/public_test/audio/"]
        ASRModel["Mô hình Whisper Large-v3-Turbo<br/>(Pretrained hoặc LoRA Checkpoint)"]
        ASROutput["Xuất kết quả ASR:<br/>.../asr_inference/asr_002_whisper_large_v3_turbo.jsonl"]
        AudioInput --> ASRModel --> ASROutput
    end

    subgraph GiaiĐoan2 ["Giai đoạn 2: Agent Inference (04_agent_inference_best_react_sft.ipynb)"]
        AgentInputData["Dataset & zaic_tools:<br/>.../train+public_test/public_test/"]
        AgentInputASR["Nạp văn bản ASR từ:<br/>.../asr_inference/asr_002_whisper_large_v3_turbo.jsonl"]
        AgentCheckpoint["Nạp checkpoint LoRA:<br/>.../lifemate/checkpoint_best/"]
        AgentLLM["Mô hình Qwen 2.5 3B (ReAct SFT LoRA BF16)<br/>VRAM ~6-8GB + ToolEnv Interaction"]
        SubmissionFile["File nộp bài chuẩn 17.74 điểm:<br/>.../submissions/submission_react_v4_react_sft.jsonl"]
        
        AgentInputData --> AgentLLM
        AgentInputASR --> AgentLLM
        AgentCheckpoint --> AgentLLM
        AgentLLM --> SubmissionFile
    end

    DriveMount --> AudioInput
    ASROutput -. Tự động liên kết .-> AgentInputASR
```

### Chi tiết các Notebooks Colab Tốt Nhất (Best Pipeline):
1. **00 - Offline Holdout Evaluator:**
   - [`00_evaluator_best_cloud.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/00_evaluator_best_cloud.ipynb): Đánh giá chính xác 100% theo metric BTC (F1, Precision, Recall, State Hash).
2. **01 - ASR Training (LoRA Whisper Turbo):**
   - [`01_asr_train_best_turbo.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/01_asr_train_best_turbo.ipynb): Tinh chỉnh LoRA trên 1.545 file audio tiếng Việt.
3. **02 - ASR Inference:**
   - [`02_asr_inference_best_turbo.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_best_turbo.ipynb): Nhận dạng toàn bộ 634 audio của `public_test` với mô hình Whisper Large-v3-Turbo.
4. **03 - Agent ReAct SFT Training (Tạo Trọng Số Best Score 17.74000):**
   - [`03_agent_train_best_react_sft.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/03_agent_train_best_react_sft.ipynb): Huấn luyện Native BF16 LoRA (r=32, alpha=64), Schema Shuffling, lưu `checkpoint_best`.
5. **04 - Agent ReAct Inference (Tạo Submission Best Score 17.74000):**
   - [`04_agent_inference_best_react_sft.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_best_react_sft.ipynb): Nạp LoRA SFT, chạy vòng lặp ReAct từng bước với `ToolEnv`, xuất `submission_react_v4_react_sft.jsonl`.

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
