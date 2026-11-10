# 🏆 Flow Notebook Tốt Nhất Hiện Tại (Best Submission Flow - Score: 17.74000)

Thư mục này lưu trữ **duy nhất 1 flow hoàn chỉnh** của các notebook đã tạo ra kết quả nộp bài có điểm số cao nhất hiện tại trên Public Leaderboard (**Public Score: 17.74000 - Submission `SUB-004`**).

> **Nguyên tắc bảo vệ:** Thư mục này là phiên bản ổn định (Stable Snapshot). Không thực hiện sửa đổi thử nghiệm trực tiếp tại đây. Mọi thử nghiệm mới phải được tiến hành tại thư mục [`LifeMate/notebooks/experiments/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments).

---

## 📌 Danh Mục 5 Notebooks Trong Best Flow

| STT | File Notebook | Vai trò trong Flow | Mô hình & Cấu hình cốt lõi |
| :---: | :--- | :---: | :--- |
| **00** | [**`00_evaluator_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/00_evaluator_best.ipynb) | **Offline Evaluator** | Đo đạc chính xác 100% theo metric BTC (F1, Precision, Recall, State Hash) trên tập holdout. |
| **01** | [**`01_asr_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/01_asr_train_best.ipynb) | **ASR Fine-Tuning** | Tinh chỉnh LoRA cho `openai/whisper-large-v3-turbo` trên 1.545 file audio tiếng Việt của `train.jsonl`. |
| **02** | [**`02_asr_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/02_asr_inference_best.ipynb) | **ASR Inference** | Chạy suy luận Whisper Large-v3-Turbo trên 634 audio `public_test`, xuất `asr_002_whisper_large_v3_turbo.jsonl`. |
| **03** | [**`03_agent_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) | **Agent SFT Training** | **Multi-Turn ReAct SFT LoRA (Full BF16)**: `Qwen/Qwen2.5-3B-Instruct`, `r=32`, `alpha=64`, Max Seq Length 4096, Schema Shuffling. Xuất `checkpoint_best`. |
| **04** | [**`04_agent_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb) | **Agent ReAct Inference** | Nạp LoRA `checkpoint_best`, tương tác từng bước qua `ToolEnv` (Read-before-Write). **Sinh file nộp bài đạt 17.74000 điểm** (`submission_react_v4_react_sft.jsonl`). |

---

## 🚀 Quy Trình Tái Hiện Submission 17.74000 Điểm Trên Colab (GPU L4 / A100)

```mermaid
flowchart LR
    A["03_agent_train_best.ipynb<br/>(Train ReAct SFT LoRA ~8-15 phút)"] --> B["Lưu checkpoint_best<br/>vào Google Drive"]
    B --> C["04_agent_inference_best.ipynb<br/>(Chạy suy luận ReAct với ToolEnv)"]
    C --> D["Xuất file nộp bài:<br/>submission_react_v4_react_sft.jsonl<br/>🏆 Score: 17.74000"]
```

1. **Bước 1 (Huấn luyện Agent):** Mở notebook [**`03_agent_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) trên Google Colab GPU L4 / A100 và chạy toàn bộ cell. Trọng số LoRA sẽ được lưu tại `/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best`.
2. **Bước 2 (Suy luận ReAct):** Mở notebook [**`04_agent_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb), chạy toàn bộ cell. File kết quả nộp bài `submission_react_v4_react_sft.jsonl` được tạo trực tiếp tại Drive.
