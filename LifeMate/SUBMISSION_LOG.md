# Nhật Ký Thực Nghiệm & Đánh Giá Submission (LifeMate - ZAC 2026)

Tài liệu này ghi lại chi tiết các lần nộp bài (submission), đánh mã số ID lưu trữ file kết quả, điểm số đạt được trên Public Leaderboard của cuộc thi **Zalo AI Challenge 2026 (Track: LifeMate)**, cùng phân tích kỹ thuật và định hướng tối ưu hóa.

---

## 🏆 Danh Mục Tra Cứu File Nộp Bài (Submission Registry)

Tất cả các file kết quả nộp bài được lưu trữ tập trung tại thư mục: [`LifeMate/submissions/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions)

| Mã ID | File Lưu Trữ (Archive Path) | Mã UUID Hệ Thống | Public Score | ASR Input | Kỹ thuật & Mô hình chính | Thời gian nộp |
| :---: | :--- | :--- | :---: | :---: | :--- | :---: |
| **`SUB-001`** | [`sub_001_baseline_slm_score6.29000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_001_baseline_slm_score6.29000.jsonl) | `3b1912cb-02fc-4f50-a675-89cd5eaa51ee` | <span style="color: #2e7d32; font-weight: bold;">6.29000</span> | [`ASR-001`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#1-chi-tiết-lần-chạy-asr-001-baseline) | Whisper Small (ASR) + Qwen 2.5 3B (SLM) + Schema Trimming + `env.validate()` | 07/11/2026 13:46:26 |

---

## 1. Chi Tiết Lần Nộp `SUB-001`

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`SUB-001`** |
| **File lưu trữ** | [`LifeMate/submissions/sub_001_baseline_slm_score6.29000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_001_baseline_slm_score6.29000.jsonl) |
| **Mã file ZAC UUID** | `3b1912cb-02fc-4f50-a675-89cd5eaa51ee.jsonl` |
| **Đầu vào ASR sử dụng** | [**`ASR-001`** (`asr_001_whisper_small_baseline.jsonl`)](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md) |
| **Thời gian nộp** | `07/11/2026 13:46:26` |
| **Người thực hiện** | **Đặng Thành Tài** |
| **Mô tả phương pháp** | **`baseline` (SLM - Small Language Model)** |
| **Track thi đấu** | **LifeMate** (Voice-driven Smart Assistant / AI Agent) |
| **Public Score** | <span style="color: #2e7d32; font-size: 1.25em; font-weight: bold;">6.29000</span> / 100.0 |
| **Tính hợp lệ** | **100% hợp lệ** (Không có lỗi schema, không bị loại mẫu nào) |

---

## 2. Kiến Trúc Pipeline Đã Sử Dụng (SUB-001 Baseline Architecture)

Pipeline chạy theo mô hình **Cascaded 2-Stage (ASR + SLM Agent)** với các cơ chế tiền xử lý và hậu xử lý bảo vệ điểm số:

```mermaid
flowchart TD
    AudioInput["1. Audio (.wav) & Context<br/>(public_test.jsonl)"] --> ASRStage["2. Tầng ASR (Whisper Small)<br/>Chuyển giọng nói sang văn bản tiếng Việt"]
    ASRStage --> ContextEngine["3. Dynamic Context & Temporal Engine<br/>- Cắt tỉa Tool Schema theo context.installed_apps<br/>- Tra cứu ngày/thứ từ current_time"]
    ContextEngine --> AgentSLM["4. Small Language Model (SLM Agent)<br/>Qwen2.5-3B-Instruct (BF16 / Greedy Decoding)"]
    AgentSLM --> Guardrail["5. Deterministic Guardrail<br/>- Sanitize Datetime (+07:00)<br/>- Zero-Cost env.validate() trước khi gọi"]
    Guardrail --> ToolEnvExec["6. Mô phỏng môi trường (zaic_tools.ToolEnv)<br/>- Thực thi các lệnh hợp lệ<br/>- Trích xuất state_hash chuẩn"]
    ToolEnvExec --> SubmissionOutput["7. File nộp bài lưu trữ: SUB-001<br/>(sub_001_baseline_slm_score6.29000.jsonl)"]
```

---

## 3. Chi Tiết Các Kỹ Thuật Đã Áp Dụng Cho `SUB-001`

### A. Tầng Nhận Dạng Giọng Nói (ASR - Automatic Speech Recognition)
- **Mô hình sử dụng:** `openai/whisper-small` (~240M tham số).
- **Cơ chế suy luận:**
  - Chạy ở định dạng `FP16` trên GPU (Google Colab / Kaggle).
  - Chuẩn hóa âm thanh đầu vào về định dạng 16,000 Hz, mono.
  - Xử lý theo batch (`batch_size = 16`) để tối ưu hóa thời gian chạy.
  - Nhận dạng toàn bộ file âm thanh của yêu cầu cuối trong `public_test` và lưu kết quả trung gian ra `asr_predictions.jsonl`.

### B. Tầng Tối Ưu Hóa Ngữ Cảnh (Dynamic Context & Temporal Pre-computation)
- **Dynamic Tool Schema Trimming:**
  - Thay vì đưa toàn bộ 122+ công cụ của tập `public_test` vào prompt, hệ thống chỉ lọc ra các công cụ thuộc danh sách `context.installed_apps` của từng mẫu (trung bình ~32 công cụ/mẫu).
  - Tiết kiệm hơn **45% lượng token đầu vào**, giảm mạnh chi phí VRAM và tăng tốc độ suy luận của SLM.
- **Lược bỏ siêu dữ liệu dư thừa của Schema:**
  - Loại bỏ các trường không cần thiết cho suy luận như `kind`, `app`, `returns`.
  - Chỉ giữ lại: `name`, `description`, và khối `parameters` (`type`, `properties`, `required`, `enum`).
- **Pre-computed Temporal Calendar (Bảng tính sẵn thời gian):**
  - Tự động phân giải chuỗi `current_time` thành thứ trong tuần (Thứ Hai, Thứ Ba,...), ngày hôm nay (`YYYY-MM-DD`).
  - Cung cấp trực tiếp mốc thời gian rõ ràng vào prompt, giúp mô hình nhỏ không bị suy luận sai lệch ngày tháng.

### C. Tầng Mô Hình Ngôn Ngữ Nhỏ (SLM Agent)
- **Mô hình nền tảng:** `Qwen/Qwen2.5-3B-Instruct` (~3.09B tham số).
  - Tuân thủ tuyệt đối quy định BTC: Tổng tham số pipeline < 6.0B (ASR 0.24B + SLM 3.09B = ~3.33B < 6.0B) và LLM < 5.0B.
- **Cấu hình suy luận:**
  - Định dạng tính toán: **Native BF16** trên GPU NVIDIA L4 (hoặc FP16 trên T4) giúp đảm bảo độ chính xác nguyên bản.
  - Suy luận tất định: `do_sample = False`, `temperature = 0` (Greedy decoding) theo đúng quy định BTC.
  - Ngưỡng giới hạn sinh token: `max_new_tokens = 256` (đủ cho danh sách lệnh JSON).
- **Cấu trúc Prompt:**
  - System prompt định nghĩa vai trò rõ ràng, yêu cầu xuất đầu ra duy nhất dưới dạng JSON array `[{"name": ..., "arguments": {...}}]`.
  - Kết hợp lịch sử hội thoại (`history`) và câu lệnh người dùng (`user_text`).

### D. Tầng Kiểm Soát & Thẩm Định Tiền Thực Thi (Deterministic Guardrails)
- **Chuẩn hóa đối số (Argument Sanitization):**
  - Tự động bổ sung giây `:00` và múi giờ `+07:00` cho các chuỗi ngày giờ định dạng ISO (ví dụ: `2026-11-07T14:00` $\rightarrow$ `2026-11-07T14:00:00+07:00`).
  - Loại bỏ các giá trị `None` hoặc tham số rỗng.
- **Tiền kiểm tra Schema Zero-Cost (`env.validate`):**
  - Trước khi thực hiện lệnh, gọi `env.validate(name, args)` để thẩm tra schema.
  - Nếu `res["ok"] == False`: **Không thực thi `env.call()`**, loại bỏ lệnh lỗi để tránh bị lưu vào nhật ký `self.calls` (vì theo công thức của BTC, mỗi lệnh sai/thừa sẽ làm tăng $U$, kéo tụt Precision $P$ và F1).
  - Chỉ gọi `env.call(name, args)` đối với các lệnh hợp lệ 100%.
- **Trích xuất trạng thái môi trường chuẩn:**
  - Lấy danh sách lệnh thực thi thực tế qua `env.get_tool_calls()`.
  - Sinh mã băm trạng thái chính thức qua `env.get_state_hash()`.

---

## 4. Phân Tích & Đánh Giá Kết Quả SUB-001 (6.29000 Điểm)

### Thành tựu đạt được:
1. **Pipeline hoàn chỉnh và hoạt động trơn tru (End-to-End Viability):**
   - File nộp bài `sub_001_baseline_slm_score6.29000.jsonl` được hệ thống chấm điểm tự động của BTC ghi nhận hợp lệ 100%, không bị lỗi cấu trúc hay schema vi phạm.
2. **Khẳng định tính ổn định của môi trường thực thi:**
   - Cơ chế Guardrail `env.validate()` hoạt động hiệu quả, ngăn chặn toàn bộ các lệnh sinh rác hoặc sai cú pháp cơ bản.
   - Thời gian suy luận trung bình nằm sâu dưới ngưỡng 30 giây/mẫu.

### Hạn chế cần khắc phục để bứt phá điểm số:
1. **Mô hình SLM chạy ở chế độ Zero-shot / Chưa Fine-tune sâu:**
   - `Qwen2.5-3B-Instruct` phiên bản gốc chưa được huấn luyện thích nghi (Supervised Fine-Tuning) trên bộ dữ liệu 1.545 mẫu của ZAC 2026, nên khả năng suy luận logic nghiệp vụ Việt Nam (chuyển tiền, đặt xe, tìm kiếm thiết bị nhà thông minh) còn hạn chế.
2. **Chưa có cơ chế ReAct Loop đa bước (Multi-turn Interaction):**
   - Pipeline hiện tại sinh toàn bộ danh sách lệnh gọi trong 1 lượt (Single-shot generation). Trong khi đó, nhiều bài toán đòi hỏi cơ chế **Read-before-Write**: phải gọi lệnh `read`/`search` trước (ví dụ: tìm device_id, contact_id), nhận kết quả từ môi trường rồi mới ra quyết định gọi lệnh `action` tiếp theo.
3. **Mô hình ASR Whisper Small nguyên bản:**
   - Chưa fine-tune trên phương ngữ tiếng Việt 3 miền của ZAC 2026, dễ dẫn đến nhận dạng sai tên riêng, số tiền, địa chỉ đường phố.
4. **Xử lý các trường hợp đặc biệt:**
   - **Out-of-Scope (~15-20% mẫu):** Yêu cầu nằm ngoài các app đã cài đặt, cần trả về `[]`.
   - **Thiếu thông tin (`sys.ask_missing_info` ~14% mẫu):** Chưa có bộ phân loại chuyên biệt để gọi công cụ hỏi lại người dùng khi thiếu tham số bắt buộc.

---

## 5. Kế Hoạch Tối Ưu Nâng Điểm (Next Steps)

| Hạng mục | Kỹ thuật nâng cấp | Mục tiêu điểm số kỳ vọng |
| :--- | :--- | :---: |
| **ASR Upgrade** | Fine-tune Whisper trên tập `train.jsonl` (`01_asr_train.ipynb`) hoặc chuyển sang `whisper-large-v3-turbo` / `vinai/PhoWhisper`. | Giảm WER, tăng độ chính xác thực thể. |
| **Agent Fine-Tuning** | Huấn luyện PEFT LoRA cho Qwen 2.5 3B (`03_agent_train.ipynb`) trên tập `train` với cơ chế Schema Shuffling. | **15.0 - 25.0+** |
| **Interactive ReAct** | Triển khai vòng lặp ReAct đa bước: Call Read $\rightarrow$ Parse Observation $\rightarrow$ Call Write. | **30.0 - 45.0+** |
| **Guardrails & Out-of-Scope** | Thêm chốt chặn phát hiện đổi ý, phủ định và Out-of-Scope Classifier. | **50.0+** |
