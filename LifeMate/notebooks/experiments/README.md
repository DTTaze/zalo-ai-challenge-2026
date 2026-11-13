# 🧪 Flow Thực Nghiệm Đang Thực Hiện (Active Experiment Flow - 1 Flow Duy Nhất)

Thư mục này chứa **duy nhất 1 flow thực nghiệm đang được tiến hành tại thời điểm hiện tại**.

> **Quy tắc làm việc:**
> - Tại bất kỳ thời điểm nào, thư mục này chỉ duy trì **đúng 1 flow thử nghiệm hoàn chỉnh** gồm 5 notebook (`00` đến `04`).
> - Khi một vòng thực nghiệm hoàn tất và nộp lên cổng thi ZAC đạt **Public Score cao hơn mốc kỷ lục hiện tại (42.06000)**, toàn bộ flow này sẽ được thăng cấp (promote) sang thư mục [`LifeMate/notebooks/best/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best) để thay thế cho flow cũ.

---

## 📌 Danh Mục 5 Notebooks Trong Flow Thực Nghiệm Hiện Tại (v9 Upgrade $\rightarrow$ `SUB-008` Target: 55.0+)

Flow trong `experiments/` đã được nâng cấp toàn diện từ nền tảng `SUB-007` (42.06000 điểm) để xử lý triệt để 6 điểm nghẽn phát hiện qua audit mã nguồn `zaic_tools` và dữ liệu `public_test`:

| STT | File Notebook | Vai trò trong Flow | Cấu hình & Cải tiến cốt lõi (`SUB-008` Pipeline) |
| :---: | :--- | :---: | :--- |
| **00** | [**`00_evaluator_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/00_evaluator_experiment.ipynb) | **Offline Evaluator** | Hỗ trợ Colab/Kaggle/Local; nạp đủ cả 2 catalog (`train` + `public_test`), bổ sung `analyze_behavior_profile` và `per_app_breakdown` chuẩn metric BTC. |
| **01** | [**`01_asr_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/01_asr_train_experiment.ipynb) | **ASR Fine-Tuning** | Tinh chỉnh LoRA Whisper Large-v3-Turbo (`r=32, alpha=64`) trên 5.036 cặp audio, cắt token `50258` trước Loss + bật **SpecAugment** (`mask_time_prob=0.05`, `mask_feature_prob=0.04`). |
| **02** | [**`02_asr_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference_experiment.ipynb) | **ASR Inference** | Suy luận Beam Search tất định (`num_beams=3`, không `prompt_ids`) + `normalize_vietnamese_asr_text` (chuẩn hóa email `"a còng"`, `"hãy lịch"` $\rightarrow$ `"hủy lịch"`, địa danh) cho 634 câu chính & 1.299 `history` turns $\rightarrow$ `asr_005_whisper_turbo_experiment.jsonl`. |
| **03** | [**`03_agent_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/03_agent_train_experiment.ipynb) | **Agent SFT Training** | `Qwen/Qwen3-4B-Instruct-2507` LoRA BF16 + Liger-Kernel (`MAX_SEQ_LENGTH=6144`): bỏ 2x upsample `sys.ask_missing_info` (thay bằng +150 `read -> write` đa bước), nâng cấp `"thought"` đối chiếu giá trị Observation, sửa 100% schema giả lập & mở rộng 27 kịch bản Cross-App + Unseen (`216` mẫu). |
| **04** | [**`04_agent_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference_experiment.ipynb) | **Agent ReAct Inference** | Suy luận `Qwen3-4B-Instruct-2507` với **Strict Schema Whitelist**, **Argument Normalizer** (IATA, `user_profile.city`, email), **`RuntimeStateTracker` v2** (sửa `pantry.stock`, `parking.available_spots`, `ecommerce/grocery.in_stock`, `stocks`), giới hạn lặp `read <= 2` và chống dừng non $\rightarrow$ `sub_008_react_qwen4b_experiment.jsonl`. |

---

## 🎯 Các Vấn Đề Đã Khắc Phục Trong Flow Thực Nghiệm v9

1. **Khôi phục 100% lệnh `pantry.consume` & đồng bộ `RuntimeStateTracker`:** Sửa bug kiểm tra nhầm `quantity` thay vì `stock` ở `pantry`, bổ sung kiểm tra `available_spots` (`parking`), `in_stock` / giỏ hàng rỗng (`ecommerce` & `grocery`), và chặn mã chỉ số (`stocks`).
2. **Chống spam `flights.search` & lọc khóa thừa ngoài schema:** Bổ sung `normalize_and_filter_tool_args` lọc khóa thừa không nằm trong catalog, sửa mã IATA đoán sai (`DLT -> DLI`, `DXB -> DAD`...), sửa lỗi mặc định `origin="HAN"` trái với `user_profile.city`.
3. **Cân bằng phân phối hành vi & tối ưu ASR miền trợ lý ảo:** Bỏ upsample 2x `sys.ask_missing_info` ở Notebook 03, chặn lặp `read > 2` và dừng non ở Notebook 04, kết hợp hậu xử lý từ điển âm vị & email đọc bằng lời ở cả Notebook 02 và Notebook 04.
