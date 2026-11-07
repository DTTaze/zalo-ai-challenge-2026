# Đề Xuất Giải Pháp Tối Ưu Cho Bài Toán LifeMate — ZAC 2026

Tài liệu này tổng hợp phân tích kỹ thuật, kiến trúc giải pháp duy nhất tốt nhất, danh sách mô hình cần benchmark và lộ trình thực thi chi tiết cho bài toán **LifeMate (Zalo AI Challenge 2026)**, đảm bảo tuân thủ tuyệt đối các quy định kỹ thuật từ Ban Tổ Chức (BTC).

---

## I. Phân Tích Kỹ Thuật & Thách Thức Từ Dữ Liệu Thực Tế

Dựa trên phân tích 1.545 mẫu tập `train`, 634 mẫu tập `public_test` và thư viện mô phỏng môi trường `zaic_tools`:

1. **Thách thức tổng quát hóa sang App mới (Unseen Apps Generalization):**
   - Tập `train` có 46 apps (147 tools), tập `public_test` có 36 apps (122 tools), nhưng chỉ có **25 apps chung**.
   - Có tới **11 apps trong `public_test` hoàn toàn mới chưa từng xuất hiện trong `train`** (`ecommerce`, `event_tickets`, `grocery`, `habit_tracker`, `pantry`, `parking`, `public_transit`, `recipes`, `stocks`, `train_bus_tickets`, `translator`), và `private_test` chắc chắn sẽ có thêm các apps mới.
   - **Hệ quả:** Mô hình không thể học thuộc lòng (memorize) danh sách tool, mà bắt buộc phải có năng lực **In-Context Zero-shot Tool Calling**, đọc hiểu cấu trúc JSON Schema (`x-ref`, `x-one-of`, `x-match: fuzzy`, `enum`) của các app được cài đặt trong `context.installed_apps`.

2. **Cơ chế tính điểm & Điểm yếu chí mạng khi gọi thừa Tool:**
   - Điểm số của từng mẫu bằng 0 nếu `state_hash` sau khi chạy lệch với nhãn gốc. Nếu khớp, điểm được tính theo $F_1 = \frac{2PR}{P+R}$ với $P = \frac{M}{M+U}$.
   - Trong `Session.call` của `zaic_tools`, **mọi lệnh gọi `env.call()` đều bị ghi vĩnh viễn vào `self.calls`** (kể cả lệnh sai schema hay lệnh `read` thừa). Gọi thừa bất kỳ tool nào đều làm tăng $U$, giảm mạnh Precision $P$ hoặc làm điểm về 0 nếu mẫu đó vốn là Out-of-Scope (nhãn `[]`).
   - Ngược lại, hàm `env.validate(name, arguments)` chỉ kiểm tra tính hợp lệ của schema qua `schema_error` mà **không lưu vào nhật ký `self.calls`**. Đây là cơ chế guardrail hợp lệ cần tận dụng tối đa.

3. **Hội thoại nhiều lượt (History lên tới 24 lượt) & Tự đổi ý (Self-Correction):**
   - Các lượt `assistant` trong `history` đã có sẵn văn bản, tool calls và kết quả trả về; các lượt `user` trong `history` là audio (`_u1.wav`, `_u2.wav`...).
   - Nhiều mẫu có điều kiện phụ thuộc trạng thái quá khứ: nếu `history` đã có thông tin thời tiết/lịch trình cho thấy điều kiện không thỏa mãn, đáp án đúng là `[]` (không gọi lại tool).
   - Nhiều câu có dạng người dùng đổi ý ở cuối câu (*"Nếu mai mưa thì huỷ lịch... à mà thôi cứ để đó, chỉ xem thời tiết thôi"*).

4. **Xử lý `sys.ask_missing_info` (~14% tập train):**
   - Cần gọi khi:
     - Câu lệnh thiếu tham số bắt buộc không thể suy luận.
     - Sau khi gọi tool `read` (ví dụ `contacts.search`), kết quả trả về có $\ge 2$ thực thể trùng tên/nhập nhằng mà người dùng chưa chỉ định rõ.
     - Các tác vụ độc lập khác trong cùng yêu cầu vẫn phải được thực thi bình thường trước/cùng lúc với câu hỏi bổ sung thông tin.

---

## II. Hướng Giải Quyết Tốt Nhất: Cascaded Neuro-Symbolic ReAct Agent

Kiến trúc gồm 4 tầng xử lý tuần tự, kết hợp học sâu (ASR & LLM) với các chốt chặn tiền thực thi dạng luật (Symbolic Guardrails):

```
Audio (.wav) + History
         │
         ▼
┌────────────────────────────────────────────────────────┐
│  Tầng 1: Domain-Finetuned Vietnamese ASR (< 0.8B)      │
│  - Xử lý audio cuối + 2 lượt user gần nhất             │
│  - Fine-tune trên transcript của tập train             │
└──────────────────────────┬─────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│  Tầng 2: Dynamic Context & Temporal/Schema Builder     │
│  - Lọc chỉ nạp Schema của context.installed_apps       │
│  - Pre-computed Temporal Table (bảng tra cứu ngày/thứ) │
└──────────────────────────┬─────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│  Tầng 3: Schema-Aware ReAct LLM Agent (3B - 4B)        │
│  - Vòng lặp ReAct có cấu trúc suy luận <think>         │
│  - Kiểm tra 5 cổng: Đổi ý -> History -> App có sẵn     │
│    -> Read-before-Write (x-ref) -> Thiếu/Nhập nhằng    │
└──────────────────────────┬─────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│  Tầng 4: Deterministic Guardrail & env.validate()      │
│  - Chuẩn hóa format date-time (+07:00), ép kiểu int    │
│  - Chặn duplicate call; Test trước với env.validate()  │
│  - Chỉ gọi env.call() khi pass schema                  │
└──────────────────────────┬─────────────────────────────┘
                           │
                           ▼
              Output: tool_calls + state_hash
```

### Chi tiết các tầng:

### 1. Tầng 1: ASR thích nghi miền Tiếng Việt (< 0.8B params)
- **Audio chính:** Nhận dạng file `<id>.wav` của yêu cầu cuối (thời lượng trung bình ~7.6 giây).
- **Audio lịch sử:** Chỉ chạy ASR cho tối đa 2 lượt `user` gần nhất trong `history` (hoặc các lượt mà `assistant` không có `tool_calls`). Các lượt cũ hơn đã có ngữ cảnh tóm tắt trong phản hồi của `assistant`.
- **Huấn luyện:** Fine-tune ASR trên toàn bộ cặp `(audio, audio_text)` từ tập `train` để nắm bắt phương ngữ 3 miền, tên riêng, thuật ngữ số và từ mượn tiếng Anh (`SMS`, `SJC`, `RON95`, `VTV6`, `AC`, `book`).

### 2. Tầng 2: Dynamic Context & Temporal Builder (0 params — Rule-based)
- **Dynamic Schema Trimming:** Chỉ truyền vào context các tools thuộc `context.installed_apps` của mẫu đó (trung bình 32 tools thay vì toàn bộ 147 tools), giúp giảm context token xuống còn ~2.800 tokens, tăng tốc độ và độ tập trung của LLM.
- **Pre-computed Temporal Calendar:** Dùng script Python tính sẵn từ `context.current_time`: thứ trong tuần, ngày hôm nay, ngày mai, ngày mốt và ngày tháng cụ thể (`YYYY-MM-DD`) của 14 ngày kế tiếp đưa vào prompt, loại bỏ hoàn toàn lỗi tính lệch ngày của LLM nhỏ.

### 3. Tầng 3: Schema-Aware ReAct LLM Agent (3B – 4B params, context <= 16K)
- **Cơ chế suy luận theo lượt (Constrained ReAct Loop):**
  - Trong mỗi bước, mô hình sinh khối `<think>...</think>` trước khi đưa ra tool call.
  - Kiểm tra tuần tự:
    1. *Người dùng có đổi ý / huỷ bỏ yêu cầu ở vế sau không?*
    2. *Thông tin đã có trong history chưa?* (Nếu điều kiện phủ định đã rõ, trả về `[]`).
    3. *App có được cài đặt không?* (Nếu không, trả về `[]`).
    4. *Read-before-Write:* Bắt buộc gọi `read`/`search` để lấy ID nếu tham số có đánh dấu `x-ref` và chưa có sẵn ID trong ngữ cảnh.
    5. *Ambiguity / Missing:* Nếu thiếu tham số bắt buộc hoặc tìm kiếm trả về $\ge 2$ kết quả nhập nhằng, gọi `sys.ask_missing_info`.
- **Huấn luyện:**
  - **Synthetic Data Generation (Offline):** Tạo thêm ~8.000 mẫu đa bước trên các schema app mới giả lập để rèn luyện năng lực zero-shot tool calling (tuân thủ quy định không gán nhãn `public_test`).
  - **Supervised Fine-Tuning (SFT):** Huấn luyện trên `train` kết hợp tập synthetic, áp dụng Schema Shuffling để tránh phụ thuộc thứ tự app.
  - **DPO / GRPO Reinforcement Learning:** Tối ưu hóa chính sách với môi trường `zaic_tools` đóng vai trò reward simulator.

### 4. Tầng 4: Deterministic Guardrail & env.validate() Wrapper
- **Argument Sanitization:** Loại bỏ tham số rỗng; tự động thêm múi giờ `+07:00` và giây `:00` cho chuỗi ISO date-time; ép kiểu số nguyên cho các trường số.
- **Zero-Cost Schema Validation:**
  - Chạy `res = env.validate(name, args)`.
  - Nếu `res["ok"] == False`: **Không gọi `env.call`** (tránh bị ghi vào bài nộp), phản hồi lỗi schema về cho LLM sửa lại tham số.
  - Chỉ khi `res["ok"] == True` mới thực hiện `env.call(name, args)`.

---

## III. Danh Sách Mô Hình Cần Kiểm Thử (Benchmark Matrix)

Tất cả các mô hình được chọn đều phát hành trước 26/10/2026, có giấy phép mở/thương mại cho phép sử dụng.

### 1. Mô hình ASR (Chỉ tiêu: WER thấp, Recall tên riêng/số tốt, tốc độ nhanh)

| Mô hình ASR | Số tham số | Ưu điểm & Vai trò | Đánh giá / Khuyến nghị |
| :--- | :---: | :--- | :--- |
| **`openai/whisper-large-v3-turbo`** | ~0.81B | Tốc độ suy luận cực nhanh (4 decoder layers), xử lý code-switching tốt, tiết kiệm tham số. | **Khuyến nghị số 1:** Dễ ghép nối với LLM 4B mà vẫn nằm dưới giới hạn 5B/6B. |
| **`vinai/PhoWhisper-large`** | ~1.55B | Pre-train sâu trên phương ngữ tiếng Việt 3 miền, độ chính xác tiếng Việt rất cao. | **Khuyến nghị số 2:** Cần ghép với LLM $\le 4\text{B}$ để tổng tham số $\approx 5.55\text{B} < 6\text{B}$. |
| **`vinai/PhoWhisper-medium`** | ~0.77B | Nhẹ, tối ưu cho tiếng Việt, độ trễ thấp. | Dùng làm phương án dự phòng khi cần tối ưu thời gian chạy dưới 30s. |

### 2. Mô hình LLM Agent (Chỉ tiêu: Tuân thủ JSON Schema, suy luận logic, hỗ trợ tiếng Việt)

| Mô hình LLM | Số tham số | Ưu điểm & Vai trò | Đánh giá / Khuyến nghị |
| :--- | :---: | :--- | :--- |
| **`Qwen/Qwen3-4B-Instruct`** *(hoặc `Qwen3-4B`)* | ~4.0B | Năng lực function calling xuất sắc, reasoning mạnh mẽ, hiểu tiếng Việt rất tốt trong phân khúc 4B. | **Khuyến nghị số 1:** Đặt `max_model_len = 16384` để tuân thủ quy định context length. |
| **`Qwen/Qwen2.5-Coder-3B-Instruct`** | ~3.09B | Cực kỳ chặt chẽ trong việc tuân thủ JSON Schema, types, syntax; tốc độ cao; tốn ít VRAM. | **Khuyến nghị số 2:** Rất phù hợp nếu ưu tiên độ chính xác về định dạng tham số. |
| **`google/gemma-3-4b-it`** | ~4.0B | Đa ngôn ngữ mạnh, tuân thủ hướng dẫn hệ thống tốt. | Ứng viên cần benchmark năng lực Zero-shot trên Unseen Apps. |
| **`meta-llama/Llama-3.2-3B-Instruct`** | ~3.21B | Nhẹ, tương thích cao với vLLM. | Cần đánh giá kỹ khả năng tiếng Việt sau SFT so với dòng Qwen. |

---

## IV. Bảng Kiểm Tra Tuân Thủ Toàn Diện Quy Định BTC

| Tiêu chí quy định | Quy định BTC | Cấu hình Đề xuất (`whisper-large-v3-turbo` + `Qwen3-4B`) | Trạng thái |
| :--- | :--- | :--- | :---: |
| **Tổng tham số pipeline** | `< 6.0B` | ~0.81B + ~4.0B = **~4.81B** | **ĐẠT** |
| **Tham số riêng LLM** | `< 5.0B` | **~4.0B** | **ĐẠT** |
| **Ngữ cảnh tối đa LLM** | `≤ 16,384 tokens` | Cấu hình cứng `max_model_len = 16,384` | **ĐẠT** |
| **Môi trường & Dữ liệu** | Không đọc `state.json` trực tiếp | Chỉ thao tác qua 1 instance `ToolEnv` duy nhất | **ĐẠT** |
| **Thời gian chạy / mẫu** | `≤ 30 giây` | ~1.5s – 2.5s / mẫu (với CTranslate2 + vLLM FP16) | **ĐẠT** |
| **Phần cứng suy luận** | 1 × A30 (24GB VRAM), 64GB RAM | Bộ nhớ chiếm dụng ~11GB VRAM (dư > 12GB cho KV Cache) | **ĐẠT** |
| **Tính tất định** | Kết quả tái lập 100% | Greedy decoding (`temperature = 0`), cố định random seeds | **ĐẠT** |
| **Kết nối mạng** | Chạy offline hoàn toàn | Toàn bộ model weights đóng gói trong Docker, không gọi API ngoài | **ĐẠT** |

---

## V. Lộ Trình Triển Khai Thực Tế

1. **Giai đoạn 1: Thiết lập Local Evaluator & Baseline:**
   - Xây dựng file `evaluate.py` nội bộ tính điểm theo đúng chuẩn BTC (so khớp `state_hash` và tính $F_1$ với token-F1 threshold 0.6 cho free-text fields).
   - Chia 1.545 mẫu train thành 5-fold Stratified split (giữ riêng một số app làm Unseen validation).
   - Dựng pipeline baseline chạy zero-shot để đo benchmark ban đầu giữa các mô hình.

2. **Giai đoạn 2: Tối ưu dữ liệu & Fine-tuning:**
   - Fine-tune ASR (`whisper-large-v3-turbo` / `PhoWhisper`) trên transcript tập train.
   - Tạo bộ dữ liệu synthetic ~8.000 mẫu cho các app chưa thấy (unseen domains) theo đúng format `zaic_tools`.
   - Tiến hành SFT cho LLM được chọn với dynamic schema trimming và format ReAct `<think>`.

3. **Giai đoạn 3: Tối ưu hóa chính sách & Guardrail:**
   - Áp dụng DPO/GRPO trực tiếp với môi trường mô phỏng `ToolEnv` để triệt tiêu việc gọi thừa tool.
   - Hoàn thiện tầng Guardrail với `env.validate()` tiền kiểm tra schema.

4. **Giai đoạn 4: Đóng gói Docker & Kiểm thử thời gian thực:**
   - Đóng gói Docker container chạy offline hoàn chỉnh, kiểm tra tự động chạy trên `public_test` đo thời gian trên mẫu (< 30s) và chuẩn bị nộp bài.
