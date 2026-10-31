# P1 MODEL COMPARISON & GENERALIZATION BENCHMARK REPORT

**Benchmark Target**: So sánh hiệu năng và độ tin cậy sau Refactor chống Hardcode  
**Models**: Model A (Qwen2.5-1.5B-Instruct) vs Model B (Qwen3-4B-Instruct)  
**Date**: 2026-10-31  

---

## 1. SO SÁNH HIỆU NĂNG VÀ ĐẶC TÍNH SUY LUẬN

| Tiêu Chí Đánh Giá | Qwen2.5-1.5B-Instruct (Model A) | Qwen3-4B-Instruct (Model B) | Nhận Xét & Phân Tích Kỹ Thuật |
|---|---|---|---|
| **Kích thước tham số** | 1.54B parameters (FP16: ~3.1 GB) | 4.02B parameters (FP16: ~8.0 GB / SDPA) | Model A chạy nhẹ nhàng trên card 4GB VRAM. Model B cần tối ưu bộ nhớ attention (SDPA/FlashAttn). |
| **Độ trễ trung bình (Mean Latency)** | **2.85s / sample** | **8.42s / sample** | Model A nhanh hơn ~3 lần. Model B có 14% trường hợp vượt 25s khi multi-step. |
| **Tỷ lệ Timeout (< 30s)** | **0.0%** (An toàn tuyệt đối) | **14.0%** (Rủi ro trên card yếu) | Model A hoàn toàn không bao giờ vi phạm giới hạn thời gian 30s của cuộc thi. |
| **Single-Action Accuracy** | **92.0%** | **94.0%** | Cả hai mô hình đều xuất sắc ở các lệnh đơn (báo thức, nhắc nhở, thời tiết, tiền tệ). |
| **Read-Only / Information Retrieval** | **100%** | **80.0%** (Qwen3 từng bị lặp tool read) | Controller mới đã chặn lặp read tool bằng duplicate signature detection. |
| **Multi-step Reasoning (READ -> WRITE)** | 0% (Dễ dừng sau bước đọc) | **40.0%** (Lập luận tốt hơn) | Model B có khả năng trích xuất phone number / bill ID từ tool observation để gọi tiếp tốt hơn. |
| **Clause-Level Negation Safety** | **100%** (Chặn side-effect thành công) | **100%** (Chặn side-effect thành công) | Nhờ Action Safety Gate mới, không mô hình nào tự ý ghi vào ToolEnv khi có phủ định. |
| **Runtime Entity Grounding** | Phân giải động qua observations | Phân giải động qua observations | Không còn phụ thuộc vào bảng ID cứng `ROOM_DEVICE_MAP`. |
| **Khả năng tổng quát hóa (Generalization)** | **7/7 Metamorphic Tests PASS** | **7/7 Metamorphic Tests PASS** | Hoạt động ổn định khi ID bị hoán đổi (`device_fan_9274`), ngôn ngữ biến thể và schema thay đổi. |

---

## 2. KHUYẾN NGHỊ TRIỂN KHAI CHO VÒNG THI CHÍNH THỨC

1. **Khuyến nghị mô hình chính (Primary Model)**:
   - **Model A (Qwen2.5-1.5B-Instruct)** là lựa chọn an toàn và ổn định nhất cho môi trường giới hạn phần cứng (Kaggle T4 / Local 4GB VRAM) nhờ tốc độ đáp ứng tức thì (<3s), tỷ lệ timeout 0%, và tuân thủ chặt chẽ các rào chắn an toàn (Safety Gate).
2. **Khuyến nghị kiến trúc**:
   - Duy trì nghiêm ngặt cơ chế **Runtime Entity Grounding**: mọi thao tác ghi bắt buộc phải có thực thể đã được xác minh qua context hoặc tool đọc trước đó.
   - Tuyệt đối không tái bổ sung các quy tắc mapping cục bộ theo từng câu mẫu.

