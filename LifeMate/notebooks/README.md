# Hướng Dẫn Sử Dụng Bộ Notebooks Baseline ZAC 2026 (LifeMate)

Bộ 4 notebooks baseline hoàn chỉnh được thiết kế đặc thù cho môi trường **Kaggle (2x GPU Tesla T4 16GB)**, tuân thủ 100% quy chuẩn kỹ thuật của cuộc thi Zalo AI Challenge 2026.

---

## 1. Cấu trúc các Notebooks

| Tên Notebook | Mục đích | Phần cứng & Cơ chế |
| :--- | :--- | :--- |
| [`01_asr_train.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/01_asr_train.ipynb) | Huấn luyện mô hình Whisper ASR tiếng Việt trên tập `train.jsonl` (tách 80/20 train/val). | 2x T4 GPU, FP16, HuggingFace Seq2SeqTrainer, Resume Checkpoint. |
| [`02_asr_inference.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference.ipynb) | Chạy suy luận nhận dạng giọng nói trên tập `public_test` (hoặc `private_test`). | 2x T4 GPU, `device_map="auto"`, FP16, xuất file `asr_predictions.jsonl`. |
| [`03_agent_train.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/03_agent_train.ipynb) | Huấn luyện Agent LLM (< 5B params, ví dụ Qwen 2.5 3B) bằng PEFT LoRA trên `train.jsonl` (tách 80/20). | 2x T4 GPU, FP16, SFTTrainer, ReAct Replay qua `zaic_tools`, Resume Checkpoint. |
| [`04_agent_inference.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference.ipynb) | Pipeline suy luận Agent hoàn chỉnh trên Kaggle, tiền kiểm tra `env.validate()`, thực thi `zaic_tools.ToolEnv`. | 2x T4 GPU, `device_map="auto"`, FP16, xuất file nộp bài chuẩn `submission.jsonl`. |
| [`02_asr_inference_colab.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_colab.ipynb) | Pipeline suy luận ASR Whisper tối ưu cho Google Colab, nạp dữ liệu từ Google Drive, xuất file `asr_predictions.jsonl` trực tiếp về Drive. | Colab T4/L4/A100, FP16, đồng bộ Drive. |
| [`04_agent_inference_colab.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_colab.ipynb) | Pipeline suy luận Agent tối ưu riêng cho Google Colab, kết nối Google Drive, hỗ trợ 4-bit Quantization (~2.5GB VRAM). | Colab T4/L4/A100, 4-bit / FP16, tự động đồng bộ kết quả trực tiếp về Google Drive. |

> [!NOTE]
> Chi tiết toàn bộ các đường dẫn chuẩn hóa trên Google Drive được mô tả tại tài liệu [`COLAB_PATHS.md`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/COLAB_PATHS.md).

---

## 2. Quy Cách Kỹ Thuật

1. **Đường dẫn Cấu hình Tập trung:** Mọi notebook đều có `Cell Config` tại Cell số 3:
   - Input dữ liệu: `/kaggle/input/lifemate-zac2026/`
   - Checkpoint nguồn để Resume: `/kaggle/input/lifemate-*-checkpoint/`
   - Output mô hình tốt nhất & logs: `/kaggle/working/checkpoint_best/`
   - File nộp bài: `/kaggle/working/submission.jsonl`
2. **Cơ chế Checkpoint & Resume:**
   - Tự động kiểm tra file checkpoint có sẵn trong thư mục input trước khi khởi tạo.
   - Nếu có: tự động nạp model weights, optimizer/scheduler state và tiếp tục huấn luyện (không mất công train lại từ đầu khi notebook bị timeout 9h trên Kaggle).
   - Nếu không có: nạp pre-trained weights ban đầu.
3. **Metric Đánh giá:**
   - **ASR:** Chuẩn hóa ký tự tiếng Việt (Unicode NFC, khoảng trắng), đo lường WER (Word Error Rate) và CER (Character Error Rate).
   - **Agent:** Chuẩn hóa theo quy định của BTC (State hash match, Precision, Recall, F1 score).
4. **Guardrail Tiền Thực Thi (Zero-Cost Validation):**
   - Sử dụng `env.validate(name, args)` trước khi quyết định gọi `env.call()`. Nếu không hợp lệ, không thực thi để tránh bị ghi nhận vào $U$ làm giảm Precision $P$.
