# 🧪 Flow Thực Nghiệm Đang Thực Hiện (Active Experiment Flow - 1 Flow Duy Nhất)

Thư mục này chứa **duy nhất 1 flow thực nghiệm đang được tiến hành tại thời điểm hiện tại**. 

> **Quy tắc làm việc:**
> - Tại bất kỳ thời điểm nào, thư mục này chỉ duy trì **đúng 1 flow thử nghiệm hoàn chỉnh** gồm 5 notebook (`00` đến `04`).
> - Khi một vòng thực nghiệm hoàn tất và nộp lên cổng thi ZAC đạt **Public Score cao hơn mốc kỷ lục hiện tại (17.74000)**, toàn bộ flow này sẽ được thăng cấp (promote) sang thư mục [`LifeMate/notebooks/best/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best) để thay thế cho flow cũ.

---

## 📌 Danh Mục 5 Notebooks Trong Flow Thực Nghiệm Hiện Tại (v5 Iteration)

| STT | File Notebook | Vai trò trong Flow | Nội dung thử nghiệm phiên bản v5 |
| :---: | :--- | :---: | :--- |
| **00** | [**`00_evaluator_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/00_evaluator_experiment.ipynb) | **Offline Evaluator** | Đo đạc Precision/Recall/F1 và State Hash trên holdout, bổ sung báo cáo phân tích theo từng ứng dụng (per-app breakdown). |
| **01** | [**`01_asr_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/01_asr_train_experiment.ipynb) | **ASR Fine-Tuning** | Fine-tune LoRA cho `whisper-large-v3-turbo` trên 1.545 file âm thanh tiếng Việt để giảm méo âm danh từ riêng và phương ngữ. |
| **02** | [**`02_asr_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference_experiment.ipynb) | **ASR Inference** | Thử nghiệm Beam Search + Dynamic Context Prompting (đưa installed_apps vào prompt ASR để nhận diện đúng tên app). |
| **03** | [**`03_agent_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/03_agent_train_experiment.ipynb) | **Agent SFT Training** | **Selective Loss Masking**: Chỉ tính loss trên các token của chuỗi JSON `{"name": ..., "arguments": ...}`, mask toàn bộ Thought/Observation để tối ưu hóa việc học schema; cân bằng tỷ lệ `sys.ask_missing_info`. |
| **04** | [**`04_agent_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference_experiment.ipynb) | **Agent ReAct Inference** | Tinh chỉnh Guardrail thông minh: Phục hồi cơ chế `sys.ask_missing_info` khi thiếu tham số bắt buộc, xử lý điều kiện phủ định (Negative Constraints). |

---

## 🎯 Giả Thuyết & Mục Tiêu Kỹ Thuật Của Vòng Thực Nghiệm Này

1. **Phục hồi tỷ lệ `sys.ask_missing_info` về vùng ~10-14% (như train):**
   - Ở `SUB-004`, tỷ lệ ask chỉ đạt **0.8%** (5 mẫu), làm mất điểm ở các trường hợp câu lệnh thiếu tham số thiết yếu.
2. **Selective Loss Masking:**
   - Tập trung năng lực gradient của mô hình 3B vào đúng các token hàm và đối số, giảm thiểu hallucination ở các tham số tùy chọn (optional arguments).
3. **Mục tiêu điểm số:** Vượt ngưỡng **35.0+** và hướng tới mốc **55.0+** điểm.
