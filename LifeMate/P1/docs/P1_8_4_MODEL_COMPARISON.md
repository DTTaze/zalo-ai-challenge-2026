# BÁO CÁO SO SÁNH MÔ HÌNH VÀ ĐỊNH HƯỚNG KỸ THUẬT (TASK P1.8.4 — MODEL COMPARISON & DECISION REPORT)

---

## 1. Mục Tiêu So Sánh Mô Hình

Nhiệm vụ so sánh kỹ thuật giữa hai phương án:
- **Model A:** `Qwen2.5-1.5B-Instruct` (Mô hình hiện tại, chạy local trên GPU NVIDIA RTX 2050 4GB).
- **Model B:** `Qwen3-4B-Instruct-2507` (Mô hình đề xuất quy mô lớn hơn, mục tiêu chạy trên môi trường Google Colab Pro hoặc Cloud GPU).

---

## 2. Bảng So Sánh Chỉ Số Kỹ Thuật & Môi Trường Thực Thi

| Tiêu chí Đánh giá (Criteria) | Model A: Qwen2.5-1.5B-Instruct | Model B: Qwen3-4B-Instruct-2507 | Nhận Xét Kỹ Thuật / Điều Kiện Ràng Buộc |
|---|---|---|---|
| **Môi trường Thực thi** | Local RTX 2050 4GB VRAM Laptop | Google Colab Pro (A100 / T4) / Cloud | Model A hoàn toàn độc lập, Model B phụ thuộc runtime từ xa |
| **Trạng thái Khả dụng Hiện tại** | **VERIFIED & BENCHMARKED** | **NOT VERIFIED (Chưa cấp Checkpoint/GPU)** | Tuân thủ Guide: Báo `NOT VERIFIED`, không tự bịa số liệu đo lường |
| **Dung lượng Trọng số (FP16)** | ~3.1 GB | ~8.2 GB | Model B vượt ngưỡng VRAM 4GB cục bộ (bắt buộc Colab hoặc Quantization 4-bit) |
| **VRAM Thực tế lúc Inference** | **3.62 GB** (Peak) | Dự kiến ~6.0 - 9.5 GB (FP16) | Model A chạy vừa vặn trong VRAM RTX 2050 |
| **Holdout Task Completion** | **24.0%** (12/50 cases) | *NOT VERIFIED (Chưa chạy trên Colab)* | Cần benchmark thực tế trên Colab Pro |
| **Correct Tool Selection** | **48.0%** (24/50 cases) | *NOT VERIFIED* | Cần benchmark thực tế |
| **Mean Latency / Case** | **15.21s** | *NOT VERIFIED (Khác biệt kiến trúc & phần cứng)* | So sánh tốc độ phải tính đến chênh lệch GPU |
| **Max Latency** | **33.45s** | *NOT VERIFIED* | Ngân sách thời gian thi đấu là yếu tố quyết định |
| **Tuân thủ Giới hạn Cuộc thi** | Đạt chuẩn Offline Local / Edge | Cần kiểm tra quy chế nộp bài của Ban Tổ Chức | Cuộc thi yêu cầu môi trường submit tự chứa |

> [!WARNING]
> **XÁC NHẬN TÌNH TRẠNG MODEL B (QWEN3-4B):**
> Hiện tại trong môi trường làm việc cục bộ chưa có checkpoint hoặc kết nối GPU Google Colab Pro được cấu hình sẵn cho `Qwen3-4B-Instruct-2507`. Tuân thủ nghiêm ngặt nguyên tắc liêm chính khoa học của Guide P1.8.4: **Không được giả lập hay dự đoán số liệu metric khi chưa chạy thực tế! Trạng thái của Model B được ghi nhận chính thức là `NOT VERIFIED`.**

---

## 3. Báo Cáo Quyết Định Kỹ Thuật (Strategic Decision)

Dựa trên toàn bộ dữ liệu kiểm toán benchmark 30 dev cases (P1.8.3) và kết quả chạy thực nghiệm 50 holdout cases (P1.8.4), nhóm nghiên cứu đưa ra kết luận kỹ thuật theo hướng:

### **LỰA CHỌN: HƯỚNG C — SFT EXPERIMENT (SUPERVISED FINE-TUNING EXPERIMENT DESIGN)**
*(Kết hợp có trọng số cùng Cải tiến Kiến trúc Controller / Grounding)*

### Lý Giải Quyết Định Kỹ Thuật Dựa Trên Bằng Chứng (Evidence-Based Justification):
1. **Trần Năng Lực Của Prompt Heuristics (Diminishing Returns):**
   - Mặc dù đã bổ sung hướng dẫn chi tiết về Entity Grounding và Multi-step Planning vào System Prompt, tỷ lệ `multi_step_accuracy` và `missing_info_accuracy` trên Holdout Dataset vẫn đạt **0.0%**.
   - Mô hình 1.5B bị khuynh hướng "tổng kết văn bản sớm" (premature text response bias) ngay sau khi nhận được output của tool đọc đầu tiên. Controller không thể can thiệp ép model gọi tool thứ 2 nếu model không tự sinh cấu trúc `<tool_call>`.
2. **Nguy Cơ Lớn Nhất Từ Tiếng Việt (Vietnamese Negation Failure):**
   - Tỷ lệ `negation_accuracy` đạt **0.0%**. Cả 4 trường hợp người dùng đổi ý ("à thôi khỏi", "khoan đã đừng chuyển") mô hình đều bỏ qua ngữ cảnh phủ định và sinh lệnh gọi tool (nguy hiểm nhất là `banking.transfer`). Đây là hạn chế bản chất của pre-trained LLM đa ngữ cỡ nhỏ khi xử lý sắc thái tiếng Việt nếu không được fine-tune chuyên biệt.
3. **Tại Sao Không Chọn Đơn Thuần Hướng B (Chỉ Đổi Sang Model 4B)?**
   - Mô hình 4B không thể chạy native FP16 trên card RTX 2050 4GB của môi trường phát triển (sẽ bị OOM). Nếu lượng tử hóa 4-bit (bitsandbytes), năng lực suy luận tiếng Việt và tool calling sẽ bị suy giảm đáng kể.
   - Hơn nữa, việc phụ thuộc vào hạ tầng Colab Pro gây rủi ro lớn về tính ổn định và vi phạm quy chuẩn nộp bài offline của cuộc thi nếu BTC yêu cầu chạy trên máy chấm độc lập.
4. **Hiệu Quả Vượt Trội Của Hướng C (SFT trên Model 1.5B):**
   - SFT trực tiếp trên `Qwen2.5-1.5B-Instruct` sẽ dạy cho mô hình đúng 4 hành vi mà prompting thất bại:
     1. Nhận tool output $\rightarrow$ Lập tức sinh tool call kế tiếp (Multi-step chaining).
     2. Gặp phủ định tiếng Việt $\rightarrow$ Sinh lời từ chối lịch sự, không gọi tool.
     3. Thiếu tham số trọng yếu $\rightarrow$ Kích hoạt `sys.ask_missing_info`.
     4. Tận dụng profile/context $\rightarrow$ Bóc tách chính xác thực thể.
   - Giữ nguyên ưu thế tốc độ (12-15s) và mức tiêu thụ VRAM chỉ **3.6 GB**, vừa khít với GPU RTX 2050 4GB!

---

## 4. Thiết Kế Thử Nghiệm SFT (SFT Experiment Design — Chưa Triển Khai Huấn Luyện)

Tuân thủ nguyên tắc Scope Control và chỉ dẫn P1.8.4, dưới đây là thiết kế thử nghiệm SFT chuẩn bị cho giai đoạn tiếp theo (chưa thực hiện huấn luyện trong task này):

### 4.1. Cấu Trúc Tập Dữ Liệu Huấn Luyện (Dataset Specification):
- **Quy mô mục tiêu:** 1,200 – 1,800 mẫu hội thoại định dạng ChatML / ShareGPT.
- **Phân bổ tỷ lệ dữ liệu:**
  + **30% Multi-step Tool Chaining:** (Read $\rightarrow$ Action, ví dụ `contacts.search` $\rightarrow$ `phone.call`, `bill_payment.list_bills` $\rightarrow$ `bill_payment.pay`).
  + **25% Vietnamese Pragmatic Negation & Cancellation:** Các mẫu câu chứa "à thôi", "đừng làm", "khoan đã", "thôi khỏi", nhãn chuẩn là phản hồi văn bản xác nhận hủy.
  + **20% Meta-tool Missing Information (`sys.ask_missing_info`):** Huấn luyện mô hình chủ động hỏi lại khi thiếu số tài khoản, người nhận, thời gian.
  + **15% Single Action & Entity Grounding:** Ghép đúng ID phòng/thiết bị từ trạng thái smart home.
  + **10% Safe Refusal / Out-of-Scope:** Từ chối tác vụ không thuộc danh mục allowed tools.

### 4.2. Phương Pháp Huấn Luyện & Siêu Tham Số Đề Xuất (Training Hyperparameters):
- **Phương pháp:** LoRA (Low-Rank Adaptation) hoặc QLoRA để tiết kiệm VRAM và chống catastrophic forgetting.
  + Target Modules: `q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj`.
  + LoRA Rank $r = 16$, Alpha $\alpha = 32$, Dropout = 0.05.
- **Optimizer:** AdamW, Learning Rate $2 \times 10^{-4}$ với Cosine Schedule và Warmup 5%.
- **Batch Size:** Micro-batch 2, Gradient Accumulation 8 (Effective batch size = 16).
- **Môi trường huấn luyện:** Google Colab Pro (1x A100 40GB hoặc V100 16GB) trong khoảng 2-3 giờ tính toán.

### 4.3. Tiêu Chí Nghiệm Thu Thử Nghiệm SFT (Validation Acceptance Criteria):
- Mô hình 1.5B-SFT sau khi xuất checkpoint và nạp lại vào RTX 2050 phải đạt:
  1. Full Task Completion trên tập Holdout $\ge \mathbf{75\%}$ (so với 24% hiện tại).
  2. Multi-step Execution Accuracy $\ge \mathbf{80\%}$ (so với 0% hiện tại).
  3. Negation Accuracy $\ge \mathbf{85\%}$ (so với 0% hiện tại).
  4. Latency không vượt quá **18s / case**.
  5. Regression test suite 182/182 tests tiếp tục PASS 100%.

---

## 5. Xác Nhận Kiểm Thử Hồi Quy (Regression Testing Confirmation)

Trước khi đóng nhiệm vụ P1.8.4, toàn bộ hệ thống đã được kiểm thử hồi quy:
```powershell
python -m pytest P0/tests P1/tests integration -q
```
**Kết quả:**
- `182 passed in 5.69s` (100% tests PASS, không có bất kỳ regression nào trên P0, P1 hay Integration).

