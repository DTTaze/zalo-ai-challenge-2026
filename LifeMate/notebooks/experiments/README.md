# 🧪 Flow Thực Nghiệm Đang Thực Hiện (Active Experiment Flow - 1 Flow Duy Nhất)

Thư mục này chứa **duy nhất 1 flow thực nghiệm đang được tiến hành tại thời điểm hiện tại**. 

> **Quy tắc làm việc:**
> - Tại bất kỳ thời điểm nào, thư mục này chỉ duy trì **đúng 1 flow thử nghiệm hoàn chỉnh** gồm 5 notebook (`00` đến `04`).
> - Khi một vòng thực nghiệm hoàn tất và nộp lên cổng thi ZAC đạt **Public Score cao hơn mốc kỷ lục hiện tại (17.74000)**, toàn bộ flow này sẽ được thăng cấp (promote) sang thư mục [`LifeMate/notebooks/best/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best) để thay thế cho flow cũ.

---

## 📌 Danh Mục 5 Notebooks Trong Flow Thực Nghiệm Hiện Tại (v6 Combined Iteration)

| STT | File Notebook | Vai trò trong Flow | Nội dung nâng cấp phiên bản v6 (Kết hợp Hướng 1 + 2) |
| :---: | :--- | :--- :---: | :--- |
| **00** | [**`00_evaluator_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/00_evaluator_experiment.ipynb) | **Offline Evaluator** | Đo đạc Precision/Recall/F1 và State Hash trên holdout, bổ sung báo cáo phân tích theo từng ứng dụng (per-app breakdown). |
| **01** | [**`01_asr_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/01_asr_train_experiment.ipynb) | **ASR Fine-Tuning** | Khôi phục trích xuất audio user từ history (`audio_text`), **mở rộng dữ liệu gấp 3.25x (từ 1.545 lên 5.036 audio pairs)** để fine-tune LoRA Whisper Large-v3-Turbo. |
| **02** | [**`02_asr_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference_experiment.ipynb) | **ASR Inference** | Bổ sung cơ chế giải mã chống lặp từ (`repetition_penalty=1.15`, `no_repeat_ngram_size=4`), bộ lọc ảo giác lặp câu và auto-fallback retry nhiệt độ nhẹ khi phát hiện token loop. |
| **03** | [**`03_agent_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/03_agent_train_experiment.ipynb) | **Agent SFT Training** | **Khắc phục triệt để lỗi mất 81.8% dữ liệu train**: Chuẩn hóa Compact Tools Signature (giảm 73.5% kích thước schema), smart left-truncation, sửa lỗi history `audio_text`, dừng chuẩn `sys.ask_missing_info` và upsample 2x (đạt **100% 1.545 mẫu nạp trọn vẹn**, 1.762 dialogues). |
| **04** | [**`04_agent_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference_experiment.ipynb) | **Agent ReAct Inference** | **Guardrail 4 Chốt Chặn Table-Scoped**: Kiểm tra tham số theo đúng bảng `x-ref` (chặn nhầm `acc_02` sang `beneficiary_id`, kiểm tra mảng lồng `items[].item_id`) trước khi gọi `env.call()`, kèm gợi ý tool đọc dữ liệu tự động để giữ sạch tuyệt đối `Session.calls`. |

---

## 🎯 Giả Thuyết & Mục Tiêu Kỹ Thuật Của Vòng Thực Nghiệm Này

1. **Khôi phục 100% dữ liệu Huấn luyện Agent (từ 281 lên 1.545 mẫu):**
   - Trước đây 1.264 mẫu bị cắt cụt đuôi làm mất toàn bộ nhãn assistant. Nay 100% mẫu được huấn luyện đầy đủ các bước `read` $\rightarrow$ `write` $\rightarrow$ `finish`.
2. **Loại bỏ hoàn toàn lỗi truyền nhầm ID thực thể khác bảng:**
   - Chặn đứng hiện tượng `banking.transfer` với `beneficiary_id="acc_02"` hay `"c_01"`, bảo vệ `state_hash` và tối đa hóa điểm Precision $P = \frac{M}{M+U}$.
3. **Mở rộng gấp 3.25x dữ liệu ASR và triệt tiêu vòng lặp từ:**
   - 5.036 cặp âm thanh - văn bản giúp mô hình học phát âm chuẩn tiếng Việt và không bị lặp từ từ `INITIAL_PROMPT` dài.
4. **Mục tiêu điểm số:** Bứt phá từ mốc **17.74000** lên **40.0+** và hướng tới mốc **55.0+** điểm.
