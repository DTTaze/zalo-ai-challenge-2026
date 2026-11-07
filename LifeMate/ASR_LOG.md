# Nhật Ký Thực Nghiệm & Đánh Giá ASR (LifeMate - ZAC 2026)

Tài liệu này ghi lại chi tiết các lần chạy suy luận nhận dạng giọng nói (ASR Inference), đánh mã số ID lưu trữ file kết quả nhận dạng văn bản, cùng phân tích kỹ thuật và mối liên hệ với các lần nộp bài Agent tiếp theo.

---

## 🎙️ Danh Mục Tra Cứu Kết Quả ASR (ASR Predictions Registry)

Tất cả các file kết quả nhận dạng giọng nói được lưu trữ tập trung tại thư mục: [`LifeMate/asr_predictions/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/asr_predictions)

| Mã ID | File Lưu Trữ (Archive Path) | Mô hình ASR | Tập dữ liệu | Số mẫu | Dung lượng | Downstream Submission | Ngày tạo |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`ASR-001`** | [`asr_001_whisper_small_baseline.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/asr_predictions/asr_001_whisper_small_baseline.jsonl) | `openai/whisper-small` (~240M) | `public_test` | 634 / 634 | ~935 KB | [`SUB-001`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/SUBMISSION_LOG.md#1-chi-tiết-lần-nộp-sub-001) (6.29000) | 07/11/2026 |

---

## 1. Chi Tiết Lần Chạy `ASR-001` (Baseline)

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`ASR-001`** |
| **File lưu trữ** | [`LifeMate/asr_predictions/asr_001_whisper_small_baseline.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/asr_predictions/asr_001_whisper_small_baseline.jsonl) |
| **Mô hình ASR** | `openai/whisper-small` (~240M parameters) |
| **Nguồn trọng số** | Pretrained gốc từ HuggingFace Hub |
| **Tập dữ liệu đầu vào** | `public_test` (634 mẫu audio `.wav`) |
| **Độ bao phủ** | 634 / 634 mẫu hoàn thành đầy đủ |
| **Notebook thực thi** | [`LifeMate/notebooks/02_asr_inference_v1_baseline_colab.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_v1_baseline_colab.ipynb) |
| **Cấu hình phần cứng** | GPU Tesla T4 / L4 (Google Colab), FP16 Native |
| **Siêu tham số suy luận**| `batch_size = 16`, `sampling_rate = 16000`, chuỗi audio mono |
| **Submission kết nối** | Đã được sử dụng làm đầu vào trực tiếp cho Agent trong lần nộp **`SUB-001`** (Public Score: **6.29000**) |

---

## 2. Cấu Trúc Bản Ghi Dữ Liệu `ASR-001`

Mỗi dòng trong file `asr_001_whisper_small_baseline.jsonl` có định dạng JSON chuẩn:
```json
{
  "id": "public_0002",
  "predicted_text": "Đặt xe đón cho ... đi khám gần chiều nay. Đặt ngay bây giờ nhé.",
  "history": []
}
```
- `id`: Mã định danh mẫu kiểm thử (tương ứng với `public_test.jsonl`).
- `predicted_text`: Văn bản tiếng Việt nhận dạng được từ audio của yêu cầu cuối cùng.
- `history`: Danh sách văn bản nhận dạng của các lượt audio người dùng trước đó (nếu có).

---

## 3. Đánh Giá Chất Lượng & Phân Tích Kỹ Thuật `ASR-001`

### Điểm mạnh:
1. **Tốc độ xử lý cực nhanh:** `whisper-small` với 240M tham số xử lý trọn vẹn 634 mẫu audio chỉ trong vài phút trên GPU T4/L4.
2. **Tuân thủ giới hạn tài nguyên:** Chiếm dụng < 1.2GB VRAM, hoàn toàn tương thích khi chạy song song hoặc tích hợp với pipeline Agent.
3. **Bắt nhịp tốt câu lệnh mệnh lệnh ngắn:** Nhận diện tốt các từ khóa hành động phổ biến như: *"bật điều hòa"*, *"tắt đèn"*, *"đặt xe"*, *"chuyển tiền"*.

### Hạn chế còn tồn tại:
1. **Chưa qua thích nghi miền (Domain Fine-tuning):**
   - Mô hình `whisper-small` pretrained chưa được tinh chỉnh trên giọng đọc 3 miền (Bắc - Trung - Nam) của tập dữ liệu ZAC 2026.
   - Gặp lỗi ở các từ vựng địa phương, từ mượn tiếng Anh chuyên ngành công nghệ (`ac`, `sms`, `sjc`, `ron95`, `vtv6`) và tên đường phố/thực thể riêng.
2. **Ảnh hưởng trực tiếp đến điểm số downstream (Agent):**
   - Lần nộp bài **`SUB-001`** (đạt 6.29000 điểm) sử dụng chính đầu ra của `ASR-001`. Việc nhận diện sai tên người nhận hoặc số tiền/địa chỉ đã khiến Agent truyền sai tham số vào tool call, dẫn đến lệch `state_hash`.

---

## 4. Kế Hoạch Nâng Cấp ASR Tiếp Theo (`ASR-002`)

1. **Huấn luyện Fine-tune trên tập Train (`01_asr_train_v1_kaggle.ipynb`):**
   - Tinh chỉnh trọng số Whisper trên 1.545 cặp `(audio, audio_text)` từ tập `train.jsonl` để mô hình học chính xác từ vựng và ngữ điệu của cuộc thi.
2. **Benchmark mô hình lớn hơn:**
   - **`openai/whisper-large-v3-turbo`** (~800M tham số): Tốc độ tương đương `small` nhờ giảm số decoder layers nhưng độ chính xác và khả năng nhận diện tiếng Việt vượt trội.
   - **`vinai/PhoWhisper-large`** (~1.5B) hoặc **`vinai/PhoWhisper-medium`** (~770M): Pre-train chuyên sâu cho ngữ âm Việt Nam.
