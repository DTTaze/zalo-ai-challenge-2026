# 🧪 Flow Thực Nghiệm Đang Thực Hiện (Active Experiment Flow - 1 Flow Duy Nhất)

Thư mục này chứa **duy nhất 1 flow thực nghiệm đang được tiến hành tại thời điểm hiện tại**.

> **Quy tắc làm việc:**
> - Tại bất kỳ thời điểm nào, thư mục này chỉ duy trì **đúng 1 flow thử nghiệm hoàn chỉnh** gồm 5 notebook (`00` đến `04`).
> - Khi một vòng thực nghiệm hoàn tất và nộp lên cổng thi ZAC đạt **Public Score cao hơn mốc kỷ lục hiện tại (42.06000)**, toàn bộ flow này sẽ được thăng cấp (promote) sang thư mục [`LifeMate/notebooks/best/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best) để thay thế cho flow cũ.

---

## 📌 Danh Mục 5 Notebooks Trong Flow Thực Nghiệm Hiện Tại (Baseline từ v8 Qwen3-4B - 42.06000)

Flow trong `experiments/` đã hoàn thành vòng thực nghiệm tạo ra **`SUB-007` (42.06000 điểm)** và đã được thăng cấp sang `best/`. Đây là điểm xuất phát để tiếp tục tối ưu hướng tới mốc **50.0+**:

| STT | File Notebook | Vai trò trong Flow | Cấu hình hiện tại (Baseline từ `SUB-007`) |
| :---: | :--- | :---: | :--- |
| **00** | [**`00_evaluator_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/00_evaluator_experiment.ipynb) | **Offline Evaluator** | Đo đạc Precision/Recall/F1 và State Hash trên holdout, bổ sung báo cáo phân tích theo từng ứng dụng (per-app breakdown). |
| **01** | [**`01_asr_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/01_asr_train_experiment.ipynb) | **ASR Fine-Tuning** | Tinh chỉnh LoRA Whisper Large-v3-Turbo trên 5.036 cặp audio, chuẩn hóa cắt token `50258` trước Loss + cosine LR. |
| **02** | [**`02_asr_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference_experiment.ipynb) | **ASR Inference** | Suy luận sạch không `prompt_ids`, greedy decoding + anti-loop fallback cho 634 câu chính và 1.299 lượt `history`, xuất `asr_004_whisper_turbo_experiment.jsonl`. |
| **03** | [**`03_agent_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/03_agent_train_experiment.ipynb) | **Agent SFT Training** | `Qwen/Qwen3-4B-Instruct-2507` LoRA BF16 + Liger-Kernel (`MAX_SEQ_LENGTH=6144`), Lossless Compact Schema, lịch 21 ngày, Concise `"thought"` + Augmentation 11 Unseen Apps (`2.008` mẫu). |
| **04** | [**`04_agent_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference_experiment.ipynb) | **Agent ReAct Inference** | Suy luận `Qwen3-4B-Instruct-2507` (`MAX_REACT_STEPS=10`, `MAX_NEW_TOKENS=320`, `enable_thinking=False`) kèm Strict Table-Scoped x-ref Guardrail & `RuntimeStateTracker`. |

---

## 🎯 Định Hướng Tối Ưu Vòng Thực Nghiệm Tiếp Theo (Vượt 42.06000 -> 50.0+)

1. **Giảm tỷ lệ `sys.ask_missing_info` dư thừa (đang ở 20.0% so với 14.0% Train):**
   - Rà soát các mẫu `SUB-006` thực hiện `read -> write` thành công nhưng `SUB-007` chuyển sang `sys.ask_missing_info` hoặc dừng ở `read_only`; tinh chỉnh tỷ lệ upsampling ask và các gợi ý khi `[read]` trả về rỗng `[]`.
2. **Đánh giá Offline Holdout bằng `00_evaluator_experiment.ipynb`:**
   - Đối chiếu điểm số F1 / State Hash trên tập holdout trước khi nộp để tối ưu Recall & Precision từng nhóm app (đặc biệt 11 unseen apps).
