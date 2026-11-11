# 🏆 Flow Notebook Tốt Nhất Hiện Tại (Best Submission Flow - Score: 34.86000)

Thư mục này lưu trữ **duy nhất 1 flow hoàn chỉnh** của các notebook đã tạo ra kết quả nộp bài có điểm số cao nhất hiện tại trên Public Leaderboard (**Public Score: 34.86000 - Submission `SUB-006`**).

> **Nguyên tắc bảo vệ:** Thư mục này là phiên bản ổn định (Stable Snapshot). Không thực hiện sửa đổi thử nghiệm trực tiếp tại đây. Mọi thử nghiệm mới phải được tiến hành tại thư mục [`LifeMate/notebooks/experiments/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments).

---

## 📌 Danh Mục 5 Notebooks Trong Best Flow (v7 Upgrade)

| STT | File Notebook | Vai trò trong Flow | Mô hình & Cấu hình cốt lõi |
| :---: | :--- | :---: | :--- |
| **00** | [**`00_evaluator_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/00_evaluator_best.ipynb) | **Offline Evaluator** | Đo đạc chính xác 100% theo metric BTC (F1, Precision, Recall, State Hash) trên tập holdout, kèm phân tích theo từng ứng dụng (per-app breakdown). |
| **01** | [**`01_asr_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/01_asr_train_best.ipynb) | **ASR Fine-Tuning** | Tinh chỉnh LoRA cho `openai/whisper-large-v3-turbo` mở rộng modules (`q,k,v,out,fc1,fc2`), `r=32`, `alpha=64` trên 5.036 cặp audio. |
| **02** | [**`02_asr_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/02_asr_inference_best.ipynb) | **ASR Inference** | Chạy suy luận Whisper Large-v3-Turbo LoRA với bộ giải mã chống lặp từ (`repetition_penalty=1.15`), xuất `asr_003_whisper_large_v3_turbo_finetuned.jsonl`. |
| **03** | [**`03_agent_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) | **Agent SFT Training** | **Multi-Turn ReAct SFT LoRA (Full BF16)**: `Qwen/Qwen2.5-3B-Instruct`, Compact Tools Signature kèm `format` & data types, chuẩn hóa schema dừng `sys.ask_missing_info` (`tool_name`, `params`), mở rộng history observation 2.500 ký tự. Xuất `checkpoint_best`. |
| **04** | [**`04_agent_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb) | **Agent ReAct Inference** | Nạp LoRA `checkpoint_best` + `asr_003`, tương tác từng bước qua `ToolEnv` kèm Guardrail Table-Scoped nâng cao (`_register_id_variants` đa bảng/đa biến thể) và kiểm soát Fresh Run mode. **Sinh file nộp bài đạt 34.86000 điểm** (`sub_006_react_sft_score34.86000.jsonl`). |

---

## 🚀 Quy Trình Tái Hiện Submission 34.86000 Điểm Trên Colab (GPU L4 / A100)

```mermaid
flowchart TD
    A["01_asr_train_best.ipynb<br/>(Train Whisper LoRA mở rộng trên 5.036 audio pairs)"] --> B["02_asr_inference_best.ipynb<br/>(Xuất asr_003_whisper_large_v3_turbo_finetuned.jsonl)"]
    C["03_agent_train_best.ipynb<br/>(Train ReAct SFT LoRA 1.545 mẫu chuẩn schema ask)"] --> D["Lưu checkpoint_best<br/>vào Google Drive"]
    B --> E["04_agent_inference_best.ipynb<br/>(Nạp ASR-003 + Checkpoint + ToolEnv ReAct & ID Registry)"]
    D --> E
    E --> F["Xuất file nộp bài:<br/>sub_006_react_sft_score34.86000.jsonl<br/>🏆 Score: 34.86000"]
```

1. **Bước 1 (ASR Pipeline):**
   - Chạy [**`01_asr_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/01_asr_train_best.ipynb) để tinh chỉnh LoRA Whisper Large-v3-Turbo trên 5.036 audio pairs.
   - Chạy [**`02_asr_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/02_asr_inference_best.ipynb) sinh `asr_003_whisper_large_v3_turbo_finetuned.jsonl`.
2. **Bước 2 (Agent Training):**
   - Chạy [**`03_agent_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) trên Google Colab GPU L4 / A100. Trọng số LoRA sẽ được lưu tại `/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best`.
3. **Bước 3 (Suy luận ReAct):**
   - Mở notebook [**`04_agent_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb), chạy toàn bộ cell. File kết quả nộp bài được tạo trực tiếp tại Drive (`sub_006_react_sft_score34.86000.jsonl`).
