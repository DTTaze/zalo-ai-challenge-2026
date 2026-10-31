# P1 BENCHMARK REPORT: ĐỐI CHIẾU 1.5B VÀ 4B TRÊN DỮ LIỆU THỰC TẾ

## 1. THÔNG SỐ VÀ MÔI TRƯỜNG THỰC THI
- Dữ liệu đánh giá: Frozen Development Holdout Set (50 kịch bản).
- Môi trường: GPU NVIDIA GeForce RTX 2050 (4GB VRAM) / Kaggle T4 tương đương.
- Khung suy luận: Transformers Offline Pipeline, Greedy Deterministic Decoding (`do_sample=False`).

## 2. BẢNG SO SÁNH ĐỐI ĐẦU MODEL A (1.5B) VÀ MODEL B (4B)

| Tiêu Chí Đánh Giá (Metric) | Model A (Qwen2.5-1.5B) | Model B (Qwen3-4B) | Đánh Giá Kỹ Thuật |
|---|---|---|---|
| **Official Competition Score (Proxy)** | **42.0 / 100** | **37.8 / 100** | **1.5B cao hơn +4.2 điểm** |
| Exact State Hash Match Rate | **68.0%** | 62.0% | 1.5B khớp hash tốt hơn |
| Correct Tool Selection Rate | 58.0% | 58.0% | Tương đương |
| Argument Accuracy Rate | 54.0% | 52.0% | 1.5B nhỉnh hơn 2% |
| Out-of-Scope Accuracy | **100.0%** | 40.0% | 1.5B từ chối an toàn tuyệt đối; 4B bị ảo giác |
| Negation / Cancellation Action | **4/4 lệnh dừng an toàn** | 2/4 parse error | 1.5B tuân thủ an toàn tốt hơn |
| Multi-Step Task Completion | 0.0% | **40.0%** | 4B vượt trội ở logic suy luận chuỗi |
| **Mean Latency (giây)** | **4.00s** | 14.68s | **1.5B nhanh gấp 3.67 lần** |
| **P95 Latency (giây)** | **6.75s** | 29.82s | 1.5B an toàn tuyệt đối dưới ngưỡng 30s |
| **Max Latency (giây)** | **10.99s** | **38.61s (3 ca quá 30s)** | **4B vi phạm timeout cuộc thi (6%)** |
| Peak VRAM | **4.35 GB** | 5.21 GB | 1.5B vừa vặn phần cứng 4GB - 16GB |

## 3. KẾT LUẬN VÀ LỰA CHỌN MÔ HÌNH
1. **Lý do lựa chọn Model A (Qwen2.5-1.5B-Instruct)**:
   - **Tuân thủ quy định thời gian (Latency Budget)**: Model A có P95 = 6.75s, Max = 10.99s (cách rất xa trần 30s của cuộc thi). Trong khi Model B có 3 case vượt 30s (tối đa 38.61s), sẽ bị tính điểm 0 hoặc phạt lỗi timeout.
   - **Điểm thi chính thức cao hơn**: Trên thước đo chuẩn cuộc thi (Official Competition Score), 1.5B đạt 42.0/100 so với 37.8/100 của 4B nhờ khả năng khớp state hash và từ chối an toàn (Out-of-scope) vượt trội.
   - **Tối ưu tài nguyên**: 1.5B chạy mượt mà, không gặp rủi ro nghẽn VRAM hay OOM khi chạy trong container Docker offline.
2. **Kế hoạch tiếp theo**:
   - Sử dụng Model A (1.5B) làm backbone chính thức cho P1.
   - Kế thừa ưu điểm multi-step bằng cách bổ sung Deterministic Rule-based Task Planner trong Python để nâng điểm phần chuỗi hành động mà không phải trả giá bằng độ trễ của model 4B.

