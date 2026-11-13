# 🏆 Flow Notebook Tốt Nhất Hiện Tại (Best Submission Flow - Score: 42.94000)

Thư mục này lưu trữ **duy nhất 1 flow hoàn chỉnh** của các notebook đã tạo ra kết quả nộp bài có điểm số cao nhất hiện tại trên Public Leaderboard (**Public Score: 42.94000 - Submission `SUB-008`**).

> **Nguyên tắc bảo vệ:** Thư mục này là phiên bản ổn định (Stable Snapshot). Không thực hiện sửa đổi thử nghiệm trực tiếp tại đây. Mọi thử nghiệm mới phải được tiến hành tại thư mục [`LifeMate/notebooks/experiments/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments).

---

## 📌 Danh Mục 5 Notebooks Trong Best Flow (v9 Qwen3-4B + 6 Điểm Nghẽn Khắc Phục)

| STT | File Notebook | Vai trò trong Flow | Mô hình & Cấu hình cốt lõi |
| :---: | :--- | :---: | :--- |
| **00** | [**`00_evaluator_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/00_evaluator_best.ipynb) | **Offline Evaluator** | Đo đạc chính xác 100% theo metric BTC (F1, Precision, Recall, State Hash) trên tập holdout, nạp đủ 2 catalog (`train` + `public_test`), kèm phân tích hành vi `analyze_behavior_profile` và per-app breakdown. |
| **01** | [**`01_asr_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/01_asr_train_best.ipynb) | **ASR Fine-Tuning** | Tinh chỉnh LoRA cho `openai/whisper-large-v3-turbo` (`r=32`, `alpha=64` trên `q,k,v,out,fc1,fc2`), chuẩn hóa cắt token `50258` trước Loss, bật **SpecAugment** (`mask_time_prob=0.05`, `mask_feature_prob=0.04`), cosine LR + auto BF16/FP16 trên 5.036 cặp audio. |
| **02** | [**`02_asr_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/02_asr_inference_best.ipynb) | **ASR Inference** | Suy luận sạch `openai/whisper-large-v3-turbo` (loại bỏ `prompt_ids` tránh lệch vị trí decoder), Beam Search tất định (`num_beams=3`) + Hậu xử lý ngữ âm & từ điển miền (`'hãy lịch'` $\rightarrow$ `'hủy lịch'`, email `'a còng'`, địa danh) cho 634 câu chính và 1.299 lượt `history` user turns, xuất `asr_005_whisper_turbo_experiment.jsonl`. |
| **03** | [**`03_agent_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) | **Agent SFT Training** | **Multi-Turn ReAct SFT LoRA (Full BF16 + Liger-Kernel)**: `Qwen/Qwen3-4B-Instruct-2507`, `MAX_SEQ_LENGTH=6144`: bỏ 2x upsample `sys.ask_missing_info` (thay bằng +150 `read -> write` đa bước), nâng cấp `"thought"` đối chiếu giá trị Observation, sửa 100% schema giả lập & mở rộng 27 kịch bản Cross-App + Unseen (`216` mẫu). Xuất `checkpoint_best`. |
| **04** | [**`04_agent_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb) | **Agent ReAct Inference** | Nạp `Qwen3-4B-Instruct-2507` + LoRA adapter + `ASR-005`, tương tác `ToolEnv` (`MAX_REACT_STEPS=10`, `MAX_NEW_TOKENS=320`, `enable_thinking=False`) với **Strict Schema Whitelist**, **Argument Normalizer** (IATA, `user_profile.city`, email), **`RuntimeStateTracker` v2** (sửa `pantry.stock`, `parking.available_spots`, `ecommerce/grocery.in_stock`, `stocks`), giới hạn lặp `read <= 2` và chống dừng non. **Sinh file nộp bài đạt 42.94000 điểm** (`sub_008_react_qwen4b_score42.94000.jsonl`). |

---

## 🚀 Quy Trình Tái Hiện Submission 42.94000 Điểm Trên Colab (GPU L4 / A100)

```mermaid
flowchart TD
    A["01_asr_train_best.ipynb<br/>(Train Whisper LoRA SpecAugment chuẩn token 50258)"] --> B["02_asr_inference_best.ipynb<br/>(Xuất ASR-005 Beam Search sạch cho 634 mẫu + 1.299 history)"]
    C["03_agent_train_best.ipynb<br/>(Train Qwen3-4B ReAct SFT LoRA cân bằng hành vi)"] --> D["Lưu checkpoint_best<br/>(kèm adapter_base_info.json)"]
    B --> E["04_agent_inference_best.ipynb<br/>(Nạp ASR-005 + Qwen3-4B + Strict Whitelist & RuntimeStateTracker v2)"]
    D --> E
    E --> F["Xuất file nộp bài:<br/>sub_008_react_qwen4b_best.jsonl<br/>🏆 Score: 42.94000"]
```

1. **Bước 1 (ASR Pipeline):**
   - Chạy [**`01_asr_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/01_asr_train_best.ipynb) (hoặc dùng trực tiếp kết quả `ASR-005` đã tạo sẵn).
   - Chạy [**`02_asr_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/02_asr_inference_best.ipynb) sinh `asr_005_whisper_turbo_experiment.jsonl` (và alias `asr_predictions_best.jsonl`).
2. **Bước 2 (Agent Training):**
   - Chạy [**`03_agent_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) trên Google Colab GPU L4 / A100. Trọng số LoRA và `adapter_base_info.json` được lưu tại `/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best`.
3. **Bước 3 (Suy luận ReAct):**
   - Mở notebook [**`04_agent_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb), chạy toàn bộ cell (mặc định `RESUME = False` - Fresh Run). File kết quả nộp bài được lưu trực tiếp tại `/content/drive/MyDrive/zaic-2026/lifemate/submissions/sub_008_react_qwen4b_best.jsonl`.
