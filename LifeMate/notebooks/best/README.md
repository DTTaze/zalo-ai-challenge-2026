# 🏆 Flow Notebook Tốt Nhất (Best Submission Flow - Score: 61.78000) 🏆
### Hỗ Trợ Tạo Bài Nộp: Private Test (625 mẫu) & Public Test (634 mẫu)

Thư mục này lưu trữ **luồng notebook tốt nhất** đã tạo ra kết quả nộp bài có điểm số kỷ lục cao nhất hiện tại trên Public Leaderboard (**Public Score: 61.78000 - Submission `SUB-009`**), nay đã được tối ưu hóa và cấu hình sẵn để suy luận trên tập dữ liệu **Private Test** (625 mẫu) lưu trên **Google Drive** hoặc **Kaggle**.

---

## 🌟 1. Flagship End-to-End Notebook: [`lifemate-zac-2026.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/lifemate-zac-2026.ipynb) (KHUYÊN DÙNG) 🏆

Notebook độc lập, tự chủ 100%, chạy trực tiếp từ đầu đến cuối trên **Google Colab (1x GPU T4 / L4 / A100)** hoặc **Kaggle (2x GPU Tesla T4)**:
- **Tầng ASR:** `Gipformer 68M RNN-T` ONNX chạy trực tiếp trên **CPU** đa luồng (`sherpa-onnx`), giải mã âm thanh nhanh, không tiêu hao GPU VRAM, zero positional drift.
- **Tầng LLM:** `Qwen/Qwen3.5-4B` Base Model + LoRA Adapter `p1` (hoặc 3-LoRA Ensemble `p1 + e1 + synth` từ `hugebenevolence/lifemate-final`).
- **Tầng Serving:** Máy chủ **vLLM** cục bộ (HTTP Loopback) tương thích cả 1 GPU Colab lẫn Dual-GPU sharding Kaggle.
- **Tầng Agent:** **E1P2 ReAct Orchestration** (`lifemate.agent`):
  - Lịch sử hội thoại có cấu trúc chỉ đọc (`structured_history`).
  - Lịch tham chiếu ngày trong tuần (`date_reference`).
  - Bản dịch và mô tả công cụ tiếng Việt cho toàn bộ app cài đặt.
  - Bộ kiểm soát thực thi chặt chẽ: `env.validate()`, kiểm tra ràng buộc khóa ngoại `x-ref`, chống gọi lệnh lặp lại (`dedup_calls`), giới hạn gọi lệnh đọc rỗng (`retry_cap=2`), và cơ chế phục hồi gợi ý ngữ cảnh khi tìm kiếm rỗng.
- **Tự động hóa Private Test:**
  - Tự động nhận diện `private_test` đã tải lên Google Drive (tại `/content/drive/MyDrive/zaic-2026/lifemate/private_test/private_test` hoặc bất kỳ thư mục con nào).
  - Tự động xác thực đủ 625 mẫu, kiểm tra 100% `state_hash` hợp lệ.
  - Tự động đóng gói và sao lưu file kết quả về Google Drive tại `/content/drive/MyDrive/zaic-2026/lifemate/submissions/submission.jsonl`.

---

## 📌 2. Luồng Modular 2 Bước Trên Google Colab (ASR -> Agent)

Nếu muốn phân tách quá trình chạy thành 2 giai đoạn độc lập:

| STT | File Notebook | Vai trò trong Flow | Đầu vào & Đầu ra |
| :---: | :--- | :---: | :--- |
| **02** | [**`02_asr_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/02_asr_inference_best.ipynb) | **ASR Inference (Gipformer 68M)** | Đọc audio từ Google Drive `private_test`, nhận dạng giọng nói + Contextual Hotwords Biasing, xuất file `asr_private_test_transcripts.jsonl` lên Google Drive. |
| **04** | [**`04_agent_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb) | **Agent ReAct Inference (vLLM)** | Tự động nạp transcript từ Bước 02 qua Google Drive, khởi chạy vLLM + Qwen3.5-4B LoRA, chạy Agent ReAct + RuntimeStateTracker, xuất file nộp bài `submission.jsonl` (625 mẫu) lên Google Drive. |

---

## 🚀 Hướng Dẫn Nhanh: 2 Cách Chạy Để Ra File Private Submission Cuối Cùng

### CÁCH 1: Chạy 1 File Duy Nhất (Flagship All-in-One - Khuyên Dùng)
1. Mở Google Colab, mở notebook [`lifemate-zac-2026.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/lifemate-zac-2026.ipynb).
2. Chọn Runtime: **GPU (T4, L4 hoặc A100)**.
3. Kiểm tra cấu hình tại **Cell 4**:
   - `DRY_RUN = False` (chạy đủ 625 mẫu private test).
4. Bấm **Run All**.
5. Sau khi hoàn tất (~35–45 phút trên Colab 1x T4, hoặc ~16 phút trên Kaggle 2x T4), file kết quả `submission.jsonl` và file nén ZIP sẽ tự động nằm sẵn tại Google Drive:
   `/content/drive/MyDrive/zaic-2026/lifemate/submissions/submission.jsonl`.

### CÁCH 2: Chạy Luồng Modular (Notebook 02 -> Notebook 04)
1. Mở [`02_asr_inference_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/02_asr_inference_best.ipynb) trên Colab (Runtime GPU hoặc CPU đều được). Bấm **Run All** để nhận dạng 625 file audio private test. File transcript sẽ tự lưu về Drive.
2. Mở [`04_agent_inference_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb) trên Colab (Runtime GPU). Bấm **Run All**. Notebook sẽ tự nhận transcript đã tính toán ở Bước 1 và sinh file bài nộp `submission.jsonl` lưu về Drive.
