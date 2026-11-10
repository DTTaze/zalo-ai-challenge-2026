# 🧪 Thư Mục Thử Nghiệm Tiếp Theo (LifeMate Experiments - v5+)

Thư mục này dành riêng cho việc **nghiên cứu, phát triển và thử nghiệm các kỹ thuật đột phá mới (phiên bản v5+)**, tách biệt hoàn toàn khỏi luồng notebook chuẩn tốt nhất hiện tại (**Best Pipeline - Score 17.74000**) ở thư mục cha.

---

## 📌 Danh Sách Notebooks Thử Nghiệm

| File Notebook | Vai trò | Mục tiêu nghiên cứu v5 |
| :--- | :---: | :--- |
| [**`00_evaluator_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/00_evaluator_experiment.ipynb) | Evaluator | Đo đạc F1, Precision, Recall và State Hash trên tập validation holdout với phân tích lỗi chi tiết từng app. |
| [**`01_asr_train_v5_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/01_asr_train_v5_experiment.ipynb) | ASR Train | Fine-tune LoRA cho `whisper-large-v3-turbo` trên 1.545 file âm thanh để xóa triệt để méo âm phương ngữ và tiếng ồn nền. |
| [**`02_asr_inference_v5_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference_v5_experiment.ipynb) | ASR Inference | Thử nghiệm Beam Search + Dynamic Context Biasing (bơm danh sách installed_apps vào prompt ASR). |
| [**`03_agent_train_v5_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/03_agent_train_v5_experiment.ipynb) | Agent Train | Huấn luyện Agent với các cải tiến đột phá: Selective Loss Masking (chỉ tính loss token JSON tool calls), cân bằng mẫu `sys.ask_missing_info`, Synthetic Data Augmentation cho 11 Unseen Apps. |
| [**`04_agent_inference_v5_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference_v5_experiment.ipynb) | Agent Inference | Tinh chỉnh Guardrail thông minh: Phục hồi cơ chế `sys.ask_missing_info` khi thiếu tham số bắt buộc, xử lý triệt để điều kiện phủ định (Negative Constraints). |

---

## 🎯 Mục Tiêu & Giả Thuyết Kỹ Thuật Cho Phiên Bản v5

### 1. Phục hồi tỷ lệ `sys.ask_missing_info` hợp lý (Từ 0.8% lên ~10-14%):
- **Hiện tượng ở SUB-004:** Sau khi SFT LoRA, mô hình chỉ xuất `sys.ask_missing_info` trong **5/634 mẫu (0.8%)**, trong khi nhãn chuẩn `train.jsonl` có tới **14.0%**. Việc thiếu hụt này làm mất điểm trực tiếp ở các ca người dùng nói thiếu thông tin thiết yếu.
- **Giải pháp v5:** Điều chỉnh trọng số loss (`class weighting`) hoặc thêm dữ liệu tăng cường (data augmentation) cho nhánh hỏi lại thông tin.

### 2. Tinh chỉnh ASR LoRA (`ASR-Turbo-LoRA`):
- Kết hợp nhận dạng giọng nói đã qua tinh chỉnh để giảm Word Error Rate trên tên thực thể (tên danh bạ, địa điểm, STK).

### 3. Selective Loss Masking (Mặt nạ tổn thất chọn lọc):
- Trong quá trình huấn luyện, chỉ tính gradient loss trên các token của chuỗi JSON `{"name": ..., "arguments": ...}`, mask toàn bộ phần prompt và quan sát hệ thống (`Observation`) để mô hình tập trung 100% dung lượng tham số vào việc sinh đúng tên hàm và đối số.

---

## 🔒 Nguyên Tắc Làm Việc
- Không ghi đè trực tiếp lên các notebook ở thư mục ngoài (`LifeMate/notebooks/*_best_*`).
- Mọi ý tưởng mới chỉ triển khai và thử nghiệm trong thư mục này.
- Khi một thử nghiệm đạt điểm số Public Leaderboard cao hơn **17.74000**, phiên bản đó mới được đóng gói và thăng cấp lên thành Best Notebook mới.
