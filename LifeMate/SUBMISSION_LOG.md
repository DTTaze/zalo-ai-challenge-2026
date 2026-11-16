# Nhật Ký Thực Nghiệm & Đánh Giá Submission (LifeMate - ZAC 2026)

Tài liệu này ghi lại chi tiết các lần nộp bài (submission), đánh mã số ID lưu trữ file kết quả, điểm số đạt được trên Public Leaderboard của cuộc thi **Zalo AI Challenge 2026 (Track: LifeMate)**, cùng phân tích kỹ thuật và định hướng tối ưu hóa.

---

## 🏆 Danh Mục Tra Cứu File Nộp Bài (Submission Registry)

Tất cả các file kết quả nộp bài được lưu trữ tập trung tại thư mục: [`LifeMate/submissions/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions)

| Mã ID | File Lưu Trữ (Archive Path) | Mã UUID Hệ Thống | Public Score | ASR Input | Kỹ thuật & Mô hình chính | Thời gian nộp |
| :---: | :--- | :--- | :---: | :---: | :--- | :---: |
| **`SUB-001`** | [`sub_001_baseline_slm_score6.29000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_001_baseline_slm_score6.29000.jsonl) | `3b1912cb-02fc-4f50-a675-89cd5eaa51ee` | <span style="color: #2e7d32; font-weight: bold;">6.29000</span> | [`ASR-001`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#1-chi-tiết-lần-chạy-asr-001-baseline) | Whisper Small (ASR) + Qwen 2.5 3B (SLM Single-Shot) + Schema Trimming + `env.validate()` | 07/11/2026 13:46:26 |
| **`SUB-002`** | [`sub_002_react_slm_score8.33000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_002_react_slm_score8.33000.jsonl) | `386d1584-f525-432d-afd6-f91fe1183a04` | <span style="color: #1565c0; font-weight: bold;">8.33000</span> | [`ASR-002`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#4-chi-tiết-lần-chạy-asr-002-whisper-large-v3-turbo-pretrained) | Whisper Large-v3-Turbo (ASR) + Qwen 2.5 3B (Zero-Shot Multi-Step ReAct) + Full Schema (`x-ref`/`x-one-of`) | 07/11/2026 20:52:43 |
| **`SUB-003`** | [`sub_003_react_guardrail_score7.71000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_003_react_guardrail_score7.71000.jsonl) | `064924a4-c858-4115-ba9c-0bb654ca28c5` | <span style="color: #d32f2f; font-weight: bold;">7.71000</span> | [`ASR-002`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#4-chi-tiết-lần-chạy-asr-002-whisper-large-v3-turbo-pretrained) | Whisper Large-v3-Turbo (ASR) + Qwen 2.5 3B (Zero-Shot ReAct + Deduplication + Read-before-Write Guard + Ask Stop) | 09/11/2026 13:00:34 |
| **`SUB-004`** | [`sub_004_react_sft_score17.74000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_004_react_sft_score17.74000.jsonl) | `a407e042-6912-4fc4-83a1-213e84f3f41b` | <span style="color: #f57c00; font-weight: bold;">17.74000</span> | [`ASR-002`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#4-chi-tiết-lần-chạy-asr-002-whisper-large-v3-turbo-pretrained) | Whisper Large-v3-Turbo (ASR) + Qwen 2.5 3B (**Multi-Turn ReAct SFT LoRA BF16**) + Schema Shuffling + Guardrails | 10/11/2026 10:22:54 |
| **`SUB-005`** | [`sub_005_react_sft_score29.04000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_005_react_sft_score29.04000.jsonl) | `6d80ca44-7534-4ff0-84a9-fd1941cb076c` | <span style="color: #2e7d32; font-weight: bold;">29.04000</span> | [`ASR-003`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#5-chi-tiết-lần-chạy-asr-003-whisper-large-v3-turbo-lora-fine-tuned) | Whisper Large-v3-Turbo (**LoRA FT**) + Qwen 2.5 3B (**Compact Schema SFT LoRA**) + Table-Scoped Guardrails | 11/11/2026 16:04:00 |
| **`SUB-006`** | [`sub_006_react_sft_score34.86000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_006_react_sft_score34.86000.jsonl) | `2b593144-4fab-426c-8169-a47e5c84b67c` | <span style="color: #2e7d32; font-weight: bold;">34.86000</span> | [`ASR-003`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#5-chi-tiết-lần-chạy-asr-003-whisper-large-v3-turbo-lora-fine-tuned) | Whisper Large-v3-Turbo (**LoRA FT**) + Qwen 2.5 3B (**ReAct SFT LoRA BF16**) + Deep History Observation + ID Registry | 11/11/2026 21:48:21 |
| **`SUB-007`** | [`sub_007_react_qwen4b_score42.06000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_007_react_qwen4b_score42.06000.jsonl) | `f058ff5f-2aa7-42ee-8258-986dec376fd1` | <span style="color: #2e7d32; font-weight: bold;">42.06000</span> | [`ASR-004`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#6-chi-tiết-lần-chạy-asr-004-clean-whisper-large-v3-turbo--zero-positional-drift-) | Whisper Large-v3-Turbo (**Clean ASR**) + **Qwen3-4B-Instruct-2507** (**ReAct SFT LoRA BF16**) + Lossless Schema + 21-Day Calendar + Concise Thought + Unseen Apps Aug + `RuntimeStateTracker` | 12/11/2026 22:21:32 |
| **`SUB-008`** | [`sub_008_react_qwen4b_score42.94000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_008_react_qwen4b_score42.94000.jsonl) | `b0e9f3ba-9ed2-4c68-b1d6-959d006f972f` | <span style="color: #2e7d32; font-weight: bold;">42.94000</span> | [`ASR-005`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#7-chi-tiết-lần-chạy-asr-005-beam-search--phonetic--email-normalizer-) | Whisper Large-v3-Turbo (**ASR Beam Search**) + **Qwen3-4B-Instruct-2507** (**ReAct SFT LoRA BF16**) + Strict Schema Whitelist + Argument Normalizer (IATA, city, email) + `RuntimeStateTracker` v2 + Anti-Loop `read <= 2` | 13/11/2026 21:02:43 |
| **`SUB-009`** | [`sub_009_e2e_lifemate_score61.78000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_009_e2e_lifemate_score61.78000.jsonl) | `7b07edfe-563e-47d9-a309-bdf6e8cd6f77` | <span style="color: #2e7d32; font-size: 1.35em; font-weight: bold;">61.78000</span> 🏆 | [`ASR-Gipformer`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#8-chi-tiết-lần-chạy-asr-gipformer-gipformer-68m-rnn-t-onnx-cpu-) | **Gipformer 68M RNN-T (ASR ONNX CPU)** + **Qwen3.5-4B LoRA p1 (vLLM Dual T4 Sharding)** + **E1P ReAct Orchestration** (`lifemate.agent`, Weekday Reference, Vietnamese App Descriptions, `x-ref` Guardrails, Empty Read Recovery Hints, `retry_cap=2`) | 15/11/2026 05:52:53 |
| **`SUB-010`** | [`sub_010_react_qwen35_score60.10000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_010_react_qwen35_score60.10000.jsonl) | `d4123ea2-aee6-4156-91b5-023acd478f06` | <span style="color: #2e7d32; font-weight: bold;">60.10000</span> | [`ASR-006`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#9-chi-tiết-lần-chạy-asr-006-gipformer-68m-rnn-t--contextual-hotwords--spoken-text-normalizer) | **Qwen3.5-4B Base** + **Domain-Aware Multi-LoRA Ensemble (p1, e1, synth)** + **Local vLLM (Colab)** + **E1P2 ReAct Orchestration** (`lifemate.agent`, Vietnamese App Descriptions, Weekday Calendar, `RuntimeStateTracker`, Pre-Call Sanitizer, `retry_cap=2`) | 16/11/2026 13:32:05 |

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

### Phân tích định lượng (script: [`analysis/analyze_sub001.py`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/analysis/analyze_sub001.py), chạy 07/11/2026)

Schema đã xác nhận bằng `python -m zaic_tools --validate`: **634 dòng, 0 lỗi schema**.

| Dạng lời giải | Gold train (N=1545) | SUB-001 (N=634) |
| :--- | :---: | :---: |
| `[]` (rỗng) | 7.2% | **70.0%** |
| read → write | 47.7% | **3.3%** |
| write ngay (không read) | 23.0% | 19.9% |
| `sys.ask_missing_info` | 14.0% | 2.4% |
| chỉ read | 8.0% | 4.4% |
| Trung bình call/mẫu | 2.29 | 0.56 |

- **Nhận xét chính:** Nếu public có phân phối giống train, một submission **toàn `[]`** sẽ đạt ≈ **7.2 điểm**, tức SUB-001 (6.29) gần như không có đóng góp nào từ agent; điểm chủ yếu đến từ các mẫu out-of-scope trả `[]` đúng.
- **69 mẫu** gọi tool write với tham số `*_id` mà không có lệnh read nào trước đó → ID bị bịa, `state_hash` sai.

### Nguyên nhân gốc (theo mức độ ảnh hưởng)
1. **ASR-001 sai rất nhiều** (xem [`ASR_LOG.md`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md)). Ví dụ `public_0003`: *"Nếu máy mới thí dơi trầy vù sàng máy mùn 2 tiếng..."* (đúng ra là *"Nếu mai mưa thì dời chạy bộ sáng mai muộn 2 tiếng..."*). Agent không thể đoán đúng ý định từ văn bản này.
2. **Sinh một lượt (single-shot):** model sinh toàn bộ danh sách call mà không thấy kết quả read → không có `device_id` / `contact_id` / `event_id` thật.
3. **Prompt làm mất thông tin:**
   - History chỉ giữ `role: text`, **bỏ `tool_calls` / `tool_results` của assistant** (chứa các ID như `alm_01`, `evt_01`).
   - `get_clean_tool_schema` bỏ các trường `x-ref`, `x-one-of`, `x-match`, `format`, `minimum`, và mảng `items`.
   - Chỉ có quy tắc chung chung, không có ví dụ few-shot (điều kiện "nếu mai mưa", đổi ý, ask_missing_info).
   - `max_new_tokens=256` có thể cắt cụt mảng JSON nhiều call → parse lỗi → `[]`.
4. **Model chưa fine-tune** (Qwen2.5-3B base, zero-shot).

---

## 5. Chi Tiết Lần Nộp `SUB-002` (`baseline 2 fix` — ReAct Zero-Shot)

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`SUB-002`** |
| **File lưu trữ** | [`LifeMate/submissions/sub_002_react_slm_score8.33000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_002_react_slm_score8.33000.jsonl) |
| **Mã file ZAC UUID** | `386d1584-f525-432d-afd6-f91fe1183a04.jsonl` |
| **Đầu vào ASR sử dụng** | [**`ASR-002`** (`asr_002_whisper_large_v3_turbo.jsonl`)](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#4-chi-tiết-lần-chạy-asr-002-whisper-large-v3-turbo-pretrained) |
| **Notebook thực thi** | [`LifeMate/notebooks/04_agent_inference_best_react_sft.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_best_react_sft.ipynb) (trước đây là `04_agent_inference_v2_latest_react_colab.ipynb`) |
| **Thời gian nộp** | `07/11/2026 20:52:43` |
| **Người thực hiện** | **Đặng Thành Tài** |
| **Mô tả phương pháp** | **`baseline 2 fix` (SLM - Small Language Model)** |
| **Public Score** | <span style="color: #1565c0; font-size: 1.25em; font-weight: bold;">8.33000</span> / 100.0 (+2.04000 so với `SUB-001`) |
| **Tính hợp lệ** | **100% hợp lệ** (634 dòng, 2.187 tool calls, 0 lỗi schema) |

### Phân tích định lượng `SUB-002` so với `SUB-001` và `TRAIN Gold`:

| Dạng lời giải / Chỉ số | Gold Train (N=1545) | SUB-001 (N=634) | SUB-002 (N=634) |
| :--- | :---: | :---: | :---: |
| **`read → write`** | **47.7%** | 3.3% | **34.7% (220 mẫu)** |
| **`write` ngay (không `read`)** | **23.0%** | 19.9% | **28.7% (182 mẫu)** |
| **`sys.ask_missing_info`** | **14.0%** | 2.4% | **25.7% (163 mẫu)** |
| **Chỉ `read`** | **8.0%** | 4.4% | **9.8% (62 mẫu)** |
| **`[]` (rỗng)** | **7.2%** | 70.0% | **1.1% (7 mẫu)** |
| **Trung bình call / mẫu** | **2.29** | 0.56 | **3.45** |
| **Số mẫu chạm trần 6 bước (`len=6`)** | **0.6% (10 mẫu)** | 0.3% (2 mẫu) | **24.4% (155 mẫu)** |

### Chẩn đoán nguyên nhân `SUB-002` chỉ tăng lên `8.33000` dù `read → write` đạt 34.7%:
1. **Không dừng vòng lặp sau khi gọi `sys.ask_missing_info` (làm hỏng 148/163 mẫu):**
   - Trong tập `train`, `sys.ask_missing_info` chỉ xuất hiện **đúng 1 lần ở cuối chuỗi** (`ask_multi = 0`, `ask_not_last = 0`).
   - Trong `SUB-002`, sau khi gọi `sys.ask_missing_info`, vòng lặp vẫn nạp `Observation: {"ok": true, "waiting_for_user": true}` và thúc ép model *"Tiếp tục bước tiếp theo"*, khiến **56 mẫu** lặp lại `sys.ask_missing_info` nhiều lần liên tiếp và **92 mẫu** gọi tiếp các lệnh bịa đặt phía sau.
2. **Gọi quá đà (Over-calling) và hiệu ứng "Ghi nhận vĩnh viễn" của `Session.call`:**
   - Có tới **155/634 mẫu (24.4%)** chạy kịch trần 6 bước (`MAX_REACT_STEPS = 6`), và **59 mẫu (9.3%)** gọi lặp lại y hệt một lệnh nhiều lần (ví dụ `public_0040` gọi `banking.transfer` 5 lần liên tiếp).
   - Có **110/634 mẫu (17.4%, 176 lệnh)** trả về `{"ok": true, "done": false}` (ID không tồn tại hoặc số dư không đủ). Do `env.validate()` chỉ kiểm tra kiểu dữ liệu JSON Schema chứ không kiểm tra sự tồn tại của ID, khi `env.call()` được gọi với ID bịa (`light_01`, `acc_02`, `contact_01`), lệnh lỗi đó **vẫn bị ghi vĩnh viễn vào `self.calls`**, làm hỏng `state_hash` (đặc biệt với `phone.call`, `sms.send`, `ewallet.transfer` vốn tự tạo bản ghi dù ID không tồn tại) hoặc kéo tụt Precision $P = \frac{M}{M+U}$.
3. **Mất điểm gần như toàn bộ nhóm Out-of-Scope / Điều kiện phủ định (`[]` chỉ còn 1.1% so với ~7.2%):**
   - Lời nhắc *"Hãy thực hiện bước đầu tiên:"* cộng với mô hình Zero-Shot chưa được huấn luyện khiến Agent cố tình tìm công cụ gần giống để gọi thay vì xuất `{"finish": true}` ngay từ bước 0.
4. **Chưa nạp trọng số Fine-tune (chạy `Qwen2.5-3B-Instruct` Zero-Shot) và lỗi nhận dạng từ `ASR-002`:**
   - Mô hình Zero-Shot chưa nắm quy tắc nghiệp vụ đặc thù của bộ dữ liệu ZAC (ví dụ: thanh toán hóa đơn phải qua `bill_payment.list_bills` → `bill_payment.pay` thay vì `banking.transfer`; đặt xe đi "khám răng chiều nay" phải đọc `calendar.list_events` để lấy địa điểm `location` làm `dropoff`).

---

## 6. Chi Tiết Lần Nộp `SUB-003` (`submission_react_v3_guardrail`)

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`SUB-003`** |
| **File lưu trữ** | [`LifeMate/submissions/sub_003_react_guardrail_score7.71000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_003_react_guardrail_score7.71000.jsonl) |
| **File gốc trước khi đổi tên** | `submission_react_v3_guardrail.jsonl` |
| **Mã file ZAC UUID** | `064924a4-c858-4115-ba9c-0bb654ca28c5.jsonl` |
| **Đầu vào ASR sử dụng** | [**`ASR-002`** (`asr_002_whisper_large_v3_turbo.jsonl`)](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#4-chi-tiết-lần-chạy-asr-002-whisper-large-v3-turbo-pretrained) |
| **Notebook thực thi** | [`LifeMate/notebooks/04_agent_inference_best_react_sft.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_best_react_sft.ipynb) (trước đây là `04_agent_inference_v2_latest_react_colab.ipynb`) |
| **Thời gian nộp** | `09/11/2026 13:00:34` |
| **Người thực hiện** | **Đặng Thành Tài** |
| **Mô tả phương pháp** | **`submission_react_v3_guardrail` (SLM - Small Language Model)** |
| **Public Score** | <span style="color: #d32f2f; font-size: 1.25em; font-weight: bold;">7.71000</span> / 100.0 (-0.62000 so với `SUB-002`) |
| **Tính hợp lệ** | **100% hợp lệ** (634 dòng, 1.611 tool calls, 0 lỗi schema) |

### So sánh định lượng `SUB-003` so với `SUB-002` và `TRAIN Gold`:

| Phân loại lời giải / Chỉ số | Gold Train (N=1545) | SUB-002 (`8.33000`) | SUB-003 (`7.71000`) | Đánh giá xu hướng `SUB-003` |
| :--- | :---: | :---: | :---: | :--- |
| **`read → write`** | **47.7%** | 34.7% (220 mẫu) | 31.1% (197 mẫu) | Giảm nhẹ 23 mẫu |
| **`write` ngay (không `read`)** | **23.0%** | 28.7% (182 mẫu) | 27.8% (176 mẫu) | Vẫn thừa nhiều tham số optional |
| **`sys.ask_missing_info`** | **14.0%** | 25.7% (163 mẫu) | **33.4% (212 mẫu)** | **Bị lạm dụng gấp 2.4 lần chuẩn** |
| **Chỉ `read` (Conditional No-Op)** | **8.0%** | 9.8% (62 mẫu) | 7.4% (47 mẫu) | Giảm nhẹ |
| **`[]` (rỗng - Out-of-scope)** | **7.2%** | 1.1% (7 mẫu) | **0.3% (2 mẫu)** | **Gần như triệt tiêu hoàn toàn mảng rỗng** |
| **Trung bình call / mẫu** | **2.29** | 3.45 | **2.54** | Rút ngắn đáng kể nhờ chốt dừng sớm |
| **Số mẫu kịch trần 6 bước (`len=6`)** | **0.6% (10 mẫu)** | 24.4% (155 mẫu) | **5.5% (35 mẫu)** | Khắc phục được lỗi over-calling |

### Chẩn đoán nguyên nhân `SUB-003` bị tụt điểm xuống `7.71000`:
1. **Lỗi hỏng mã hóa tiếng Việt (`?`) trong Prompt Notebook Colab:**
   - Trong Cell 8 của notebook `04_agent_inference_v2_latest_react_colab.ipynb`, toàn bộ tiếng Việt có dấu bị biến thành dấu `?` (`"NG? C?NH H? TH?NG:"`, `"Y?U C?U HI?N T?I C?A NG??I D?NG:"`, `"Ti?p t?c b??c ti?p theo (ho?c finish):"`). Lỗi font này làm xáo trộn ngữ cảnh phân tích của model, khiến 580/634 mẫu bị thay đổi hành vi.
2. **Hiệu ứng phụ của `Read-before-Write Guard` trên model Zero-Shot:**
   - Khi Guardrail chặn một lệnh write có ID bịa và đưa lời nhắc cảnh báo, mô hình Zero-Shot chưa qua huấn luyện hoảng sợ và gọi ngay `sys.ask_missing_info` rồi thoát (`break`). Điều này đẩy số lượng `sys.ask_missing_info` lên tới **212 mẫu (33.4%)**, trong khi nhãn chuẩn chỉ có 14.0%.
   - Ngoài ra, model gần như không dám trả về mảng rỗng `[]` (chỉ còn 2 mẫu = 0.3%), làm mất toàn bộ 7.2% điểm của nhóm Out-of-Scope.
3. **Bẫy tham số tùy chọn (Optional Arguments) trong hàm chấm `match_single_call`:**
   - Mô hình Zero-Shot luôn tự tiện điền thêm các tham số `label`, `repeat="once"`, `schedule_time`, trong khi nhãn chuẩn bỏ qua nếu người dùng không nói. Việc thừa tham số khiến `match_single_call` trả về `False` (0 điểm).
   - **Kết luận:** Zero-Shot Prompting đã chạm ngưỡng trần (~8 điểm). Để vượt lên vùng **55+ điểm**, bắt buộc phải thực hiện **SFT Multi-Turn ReAct LoRA** trên 1.545 mẫu `train.jsonl` để model học chính xác schema và nghiệp vụ liên ứng dụng.

---

## 7. Chi Tiết Lần Nộp `SUB-004` (`submission_react_v4_react_sft` — Multi-Turn ReAct SFT LoRA)

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`SUB-004`** |
| **File lưu trữ** | [`LifeMate/submissions/sub_004_react_sft_score17.74000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_004_react_sft_score17.74000.jsonl) |
| **File gốc từ Colab** | [`submission_react_v4_react_sft.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/submission_react_v4_react_sft.jsonl) |
| **Mã file ZAC UUID** | `a407e042-6912-4fc4-83a1-213e84f3f41b.jsonl` |
| **Đầu vào ASR sử dụng** | [**`ASR-002`** (`asr_002_whisper_large_v3_turbo.jsonl`)](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#4-chi-tiết-lần-chạy-asr-002-whisper-large-v3-turbo-pretrained) |
| **Notebook Training** | [`LifeMate/notebooks/best/03_agent_train_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) |
| **Notebook Inference** | [`LifeMate/notebooks/best/04_agent_inference_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb) |
| **Thời gian nộp** | `10/11/2026 10:22:54` |
| **Người thực hiện** | **Đặng Thành Tài** |
| **Mô tả phương pháp** | **`submission_react_v4_react_sft` (SLM - Qwen2.5-3B + Multi-Turn ReAct SFT LoRA BF16)** |
| **Track thi đấu** | **LifeMate** (Voice-driven Smart Assistant / AI Agent) |
| **Public Score** | <span style="color: #f57c00; font-size: 1.35em; font-weight: bold;">17.74000</span> / 100.0 (🔥 **+9.41000** so với `SUB-002`, **+10.03000** so với `SUB-003`) |
| **Tính hợp lệ** | **100% hợp lệ** (634 dòng, 1.124 tool calls, 0 lỗi schema) |

---

### So sánh định lượng toàn diện qua 4 lần nộp bài (Script: [`analysis/compare_all_subs.py`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/analysis/compare_all_subs.py)):

| Dạng lời giải / Chỉ số | Gold Train (N=1545) | SUB-001 (`6.29`) | SUB-002 (`8.33`) | SUB-003 (`7.71`) | SUB-004 (`17.74`) 🏆 | Đánh giá đột phá của `SUB-004` |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`read → write`** | **32.5%** | 3.3% (21) | 34.7% (220) | 31.1% (197) | **36.8% (233 mẫu)** | **Đạt tỷ lệ vàng, hành vi ReAct chuẩn xác** |
| **`write` ngay (không `read`)** | **41.9%** | 19.9% (126) | 28.7% (182) | 27.8% (176) | **20.7% (131 mẫu)** | Không còn bịa ID tùy tiện |
| **`sys.ask_missing_info`** | **14.0%** | 2.4% (15) | 25.7% (163) | 33.4% (212) | **0.8% (5 mẫu)** | Triệt tiêu hoàn toàn nạn lạm dụng ask |
| **Chỉ `read` (Conditional No-Op)** | **4.4%** | 4.4% (28) | 9.8% (62) | 7.4% (47) | **15.0% (95 mẫu)** | Đọc dữ liệu kiểm tra điều kiện chính xác |
| **`[]` (rỗng - Out-of-scope)** | **7.2%** | 70.0% (444) | 1.1% (7) | 0.3% (2) | **26.8% (170 mẫu)** | Nhận diện câu không liên quan tốt hơn |
| **Trung bình call / mẫu** | **2.29** | 0.56 | 3.45 | 2.54 | **1.77** | **Gần nhất với phân phối Ground Truth (2.29)** |
| **Số mẫu kịch trần (`>=6 calls`)** | **0.6% (10)** | 0.3% (2) | 24.4% (155) | 5.5% (35) | **4.1% (26 mẫu)** | **Kiểm soát lặp vô tận xuất sắc** |

---

### Phân tích nguyên nhân điểm số tăng vọt lên `17.74000` (+113% so với kỷ lục cũ):

1. **Hiệu quả vượt trội của Multi-Turn ReAct SFT LoRA:**
   - Thay vì để mô hình Zero-Shot tự mò mẫm trong không gian 122+ tools, việc fine-tune LoRA với `r=32`, `alpha=64` trên 1.545 chuỗi ReAct thực tế của `train.jsonl` đã dạy cho `Qwen2.5-3B-Instruct` cách ánh xạ chính xác từ ý định người dùng sang đúng chuỗi công cụ.
   - Mô hình học được các liên kết nghiệp vụ phức tạp: Đặt xe `ride.book_ride` cần đọc `calendar.list_events` để lấy tọa độ `dropoff`; chuyển khoản cần đọc `banking.list_accounts` để lấy `from_account_id`.
2. **Loại bỏ hiện tượng Over-calling và Vòng lặp vô tận:**
   - Số mẫu chạm trần 6 bước giảm mạnh từ **155 mẫu (24.4%)** ở `SUB-002` xuống chỉ còn **26 mẫu (4.1%)** ở `SUB-004`.
   - Tổng số tool calls giảm từ **2.187** xuống **1.124** (trung bình 1.77 call/mẫu), hạn chế tối đa các lệnh rác bị ghi vào `env.calls`, từ đó bảo vệ Precision $P = \frac{M}{M+U}$ và F1 score.
3. **Phân phối `read → write` đạt đỉnh cao:**
   - Có **233 mẫu (36.8%)** thực hiện thành công quy trình `Read-before-Write`, mô hình sử dụng trực tiếp kết quả Observation từ `ToolEnv` để điền đúng các ID thực tế.

---

### Các điểm nghẽn còn lại & Kế hoạch bứt phá lên 35+ / 55+ điểm (Phiên bản v5):

1. **Khôi phục tỷ lệ `sys.ask_missing_info` hợp lý (hiện tại chỉ có 0.8% so với 14.0% của train):**
   - Mô hình sau SFT có xu hướng tự giải quyết hoặc trả về rỗng thay vì gọi `sys.ask_missing_info` khi người dùng nói thiếu thông tin. Cần cân bằng dữ liệu huấn luyện hoặc áp dụng loss weighting cho nhánh hỏi thông tin.
2. **Tổng quát hóa cho 11 Unseen Apps trong `public_test`:**
   - Tập `train` chỉ có 23 apps trong khi `public_test` có 34 apps (thêm 11 apps mới). Cần bổ sung dữ liệu tổng hợp (Synthetic Data Augmentation) cho các schema unseen apps để mô hình suy luận zero-shot schema tốt hơn khi gặp app mới.
3. **Fine-tuning tầng ASR Whisper Turbo LoRA:**
   - Sử dụng kết quả nhận dạng từ notebook `01_asr_train_best_turbo.ipynb` thay vì pretrained thuần để xóa sạch các lỗi chính tả tên riêng tiếng Việt.

---

## 8. Chi Tiết Lần Nộp `SUB-005` (29.04000 Điểm)

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`SUB-005`** |
| **File lưu trữ** | [`LifeMate/submissions/sub_005_react_sft_score29.04000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_005_react_sft_score29.04000.jsonl) |
| **File gốc từ Colab** | `submission_react_v4_react_sft.jsonl` (đã loại bỏ 634 dòng trùng lặp ở nửa đầu) |
| **Mã file ZAC UUID** | `6d80ca44-7534-4ff0-84a9-fd1941cb076c.jsonl` |
| **Đầu vào ASR sử dụng** | [**`ASR-003`** (`asr_003_whisper_large_v3_turbo_finetuned.jsonl`)](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#5-chi-tiết-lần-chạy-asr-003-whisper-large-v3-turbo-lora-fine-tuned) |
| **Notebook Training** | [`LifeMate/notebooks/best/03_agent_train_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) |
| **Notebook Inference** | [`LifeMate/notebooks/best/04_agent_inference_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb) |
| **Thời gian nộp** | `11/11/2026 16:04:00` |
| **Người thực hiện** | **Đặng Thành Tài** |
| **Mô tả phương pháp** | **`test` (SLM - Qwen2.5-3B + Multi-Turn ReAct Compact Tools SFT LoRA BF16 + Fine-tuned Whisper Turbo ASR)** |
| **Track thi đấu** | **LifeMate** (Voice-driven Smart Assistant / AI Agent) |
| **Public Score** | <span style="color: #2e7d32; font-size: 1.4em; font-weight: bold;">29.04000</span> / 100.0 (🔥 **+11.30000** so với `SUB-004`, **+20.71000** so với `SUB-002`) |
| **Tính hợp lệ** | **100% hợp lệ** (634 dòng, 1.291 tool calls, 0 lỗi schema) |

---

### So sánh định lượng toàn diện qua 5 lần nộp bài (Script: [`analysis/compare_all_subs.py`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/analysis/compare_all_subs.py)):

| Dạng lời giải / Chỉ số | Gold Train (N=1545) | SUB-001 (`6.29`) | SUB-002 (`8.33`) | SUB-003 (`7.71`) | SUB-004 (`17.74`) | SUB-005 (`29.04`) 🏆 | Đánh giá đột phá của `SUB-005` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`read → write`** | **32.5%** | 3.3% (21) | 34.7% (220) | 31.1% (197) | 36.8% (233) | **41.5% (263 mẫu)** | **Quy trình ReAct Read-before-Write tối ưu nhất** |
| **`write` ngay (không `read`)** | **41.9%** | 19.9% (126) | 28.7% (182) | 27.8% (176) | 20.7% (131) | **16.1% (102 mẫu)** | Kiểm soát chặt chẽ lệnh ghi độc lập |
| **`sys.ask_missing_info`** | **14.0%** | 2.4% (15) | 25.7% (163) | 33.4% (212) | 0.8% (5) | **12.5% (79 mẫu)** | **Khôi phục hoàn hảo gần sát Ground Truth (14.0%)** |
| **Chỉ `read` (Conditional No-Op)** | **4.4%** | 4.4% (28) | 9.8% (62) | 7.4% (47) | 15.0% (95) | **18.9% (120 mẫu)** | Phán đoán điều kiện hủy lệnh chính xác |
| **`[]` (rỗng - Out-of-scope)** | **7.2%** | 70.0% (444) | 1.1% (7) | 0.3% (2) | 26.8% (170) | **11.0% (70 mẫu)** | **Cực gần với phân phối chuẩn Ground Truth (7.2%)** |
| **Trung bình call / mẫu** | **2.29** | 0.56 | 3.45 | 2.54 | 1.77 | **2.04** | **Sát nhất với phân phối Ground Truth (2.29)** |
| **Số mẫu kịch trần (`>=6 calls`)** | **0.6% (10)** | 0.3% (2) | 24.4% (155) | 5.5% (35) | 4.1% (26) | **0.5% (3 mẫu)** | **Triệt tiêu hoàn toàn vòng lặp vô tận (Ground Truth: 0.6%)** |

---

### Phân tích nguyên nhân điểm số bứt phá kỷ lục lên `29.04000` (+63.7% so với SUB-004):

1. **Hiệu quả hiệp đồng của Tầng ASR Tinh Chỉnh (`ASR-003`):**
   - Huấn luyện trên 5.036 cặp audio-text (mở rộng cả câu lệnh chính và history user turns) giúp loại bỏ lỗi nhận dạng âm vị địa phương và từ mượn tiếng Anh (`SMS`, `SJC`, tên địa danh...).
   - Cơ chế giải mã `repetition_penalty=1.15` dập tắt hoàn toàn hiện tượng lặp từ và câu ảo giác Youtube ở các file audio ngắn. Đầu vào văn bản chuẩn giúp Agent không bị kích hoạt sai công cụ.
2. **Khôi phục 100% dữ liệu huấn luyện Agent nhờ Compact Tools Signature:**
   - Thu nhỏ 73.5% kích thước schema prompt, giúp toàn bộ 1.545 chuỗi ReAct (1.762 dialogues) lọt trọn vẹn vào context window 4096 tokens mà không bị cắt cụt đuôi (ở bản cũ bị mất tới 81.8% dữ liệu train do tràn context).
   - Agent được học đầy đủ các bước kết thúc `finish` và cấu trúc gọi lệnh phức tạp.
3. **Cân bằng xuất sắc nhánh `sys.ask_missing_info`:**
   - Tỷ lệ hỏi lại thông tin thiếu vọt từ **0.8% (5 mẫu)** ở `SUB-004` lên **12.5% (79 mẫu)**, tiến sát mốc chuẩn **14.0%** của Ground Truth Train, thu về trọn vẹn điểm số của nhóm câu hỏi thiếu thông số bắt buộc.
4. **Guardrail 4 Chốt Chặn Table-Scoped:**
   - Ngăn chặn triệt để tình trạng nhầm lẫn foreign key giữa các bảng (`beneficiary_id`, `contact_id`, `account_id`), giữ cho nhật ký `env.calls` luôn sạch và chuẩn xác, bảo vệ tối đa Precision $P$ và tính toàn vẹn của `state_hash`.

---

## 9. Chi Tiết Lần Nộp `SUB-006` (34.86000 Điểm)

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`SUB-006`** |
| **File lưu trữ** | [`LifeMate/submissions/sub_006_react_sft_score34.86000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_006_react_sft_score34.86000.jsonl) (tương đương `sub_006_react_sft_experiment.jsonl`) |
| **File gốc từ Colab** | `sub_006_react_sft_experiment.jsonl` (chế độ FRESH RUN sạch sẽ) |
| **Mã file ZAC UUID** | `2b593144-4fab-426c-8169-a47e5c84b67c.jsonl` |
| **Đầu vào ASR sử dụng** | [**`ASR-003`** (`asr_003_whisper_large_v3_turbo_finetuned.jsonl`)](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#5-chi-tiết-lần-chạy-asr-003-whisper-large-v3-turbo-lora-fine-tuned) |
| **Notebook Training** | [`LifeMate/notebooks/best/03_agent_train_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) |
| **Notebook Inference** | [`LifeMate/notebooks/best/04_agent_inference_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb) |
| **Thời gian nộp** | `11/11/2026 21:48:21` |
| **Người thực hiện** | **Đặng Thành Tài** |
| **Mô tả phương pháp** | **`SLM` (Qwen2.5-3B + Multi-Turn ReAct SFT LoRA BF16 + Schema `sys.ask_missing_info` Fix + Deep Observation Window + Multi-table Entity ID Registry)** |
| **Track thi đấu** | **LifeMate** (Voice-driven Smart Assistant / AI Agent) |
| **Public Score** | <span style="color: #2e7d32; font-size: 1.4em; font-weight: bold;">34.86000</span> / 100.0 (🔥 **+5.82000** so với `SUB-005`, **+17.12000** so với `SUB-004`) |
| **Tính hợp lệ** | **100% hợp lệ** (634 dòng, 1.442 tool calls, 0 lỗi schema) |

---

### So sánh định lượng toàn diện qua 6 lần nộp bài (Script: [`analysis/compare_all_subs.py`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/analysis/compare_all_subs.py)):

| Dạng lời giải / Chỉ số | Gold Train (N=1545) | SUB-001 (`6.29`) | SUB-002 (`8.33`) | SUB-003 (`7.71`) | SUB-004 (`17.74`) | SUB-005 (`29.04`) | SUB-006 (`34.86`) 🏆 | Đánh giá đột phá của `SUB-006` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`read → write`** | **32.5%** | 3.3% (21) | 34.7% (220) | 31.1% (197) | 36.8% (233) | 41.5% (263) | **46.4% (294 mẫu)** | **Kỷ lục mới về ReAct Read-before-Write (+31 mẫu)** |
| **`write` ngay (không `read`)** | **41.9%** | 19.9% (126) | 28.7% (182) | 27.8% (176) | 20.7% (131) | 16.1% (102) | **17.4% (110 mẫu)** | Duy trì ổn định kiểm soát lệnh ghi độc lập |
| **`sys.ask_missing_info`** | **14.0%** | 2.4% (15) | 25.7% (163) | 33.4% (212) | 0.8% (5) | 12.5% (79) | **13.1% (83 mẫu)** | **Tiệm cận tuyệt đối Ground Truth (14.0%)** |
| **Chỉ `read` (Conditional No-Op)** | **4.4%** | 4.4% (28) | 9.8% (62) | 7.4% (47) | 15.0% (95) | 18.9% (120) | **13.9% (88 mẫu)** | Giảm đọc thừa không cần thiết |
| **`[]` (rỗng - Out-of-scope)** | **7.2%** | 70.0% (444) | 1.1% (7) | 0.3% (2) | 26.8% (170) | 11.0% (70) | **9.3% (59 mẫu)** | **Tiến sát phân phối chuẩn Ground Truth (7.2%)** |
| **Trung bình call / mẫu** | **2.29** | 0.56 | 3.45 | 2.54 | 1.77 | 2.04 | **2.27** | **Trùng khớp gần như tuyệt đối Ground Truth (2.29)** |
| **Số mẫu kịch trần (`>=6 calls`)** | **0.6% (10)** | 0.3% (2) | 24.4% (155) | 5.5% (35) | 4.1% (26) | 0.5% (3) | **1.9% (12 mẫu)** | Khống chế vòng lặp xuất sắc |

---

### Phân tích nguyên nhân điểm số bứt phá lên `34.86000` (+5.82000 so với SUB-005):

1. **Chuẩn hóa chính xác Schema `sys.ask_missing_info`:**
   - Ở các phiên bản trước, prompt và dữ liệu huấn luyện dùng cấu trúc lỗi `missing_fields: [...]` khiến các lệnh hỏi lại bị môi trường `ToolEnv` từ chối hoặc bắt lỗi tham số.
   - Nâng cấp sửa chuẩn thành `{"tool_name": "tên_tool_dự_định_gọi", "params": ["tên_tham_số_còn_thiếu"]}`, giúp 100% các lệnh `sys.ask_missing_info` (83 mẫu ~ 13.1%) hợp lệ hoàn toàn và ghi nhận điểm số tối đa ở các tình huống thiếu dữ liệu.
2. **Mở rộng cửa sổ quan sát lịch sử (Observation Window Expansion):**
   - Nâng ngưỡng cắt chuỗi kết quả công cụ (`tool_results`) trong lịch sử hội thoại từ **250 ký tự lên 2.500 ký tự**.
   - Giúp Agent quan sát đầy đủ danh sách kết quả JSON dài (danh bạ, sự kiện lịch, danh sách tài khoản), không còn bị mất các khóa ngoại thực thể (`account_id`, `contact_id`, `event_id`), dẫn tới tỷ lệ `read → write` thành công tăng vọt lên **46.4% (294 mẫu)**.
3. **Cơ chế Đăng ký Thực thể đa bảng thông minh (`_register_id_variants`):**
   - Hệ thống tự động bóc tách và đăng ký ID cho mọi biến thể danh từ số ít / số nhiều (`contact`/`contacts`, `account`/`accounts`, `event`/`events`), đồng thời hỗ trợ cả namespace theo ứng dụng (`calendar:evt_01`) và namespace toàn cục (`_all_`).
   - Xóa bỏ triệt để tình trạng nhầm lẫn ID hoặc bị chặn nhầm bởi guardrail khi tool schema tham chiếu liên bảng (`x-ref`).
4. **Cơ chế chạy sạch Fresh Run chống ô nhiễm dữ liệu:**
   - Notebook `04` được nâng cấp cơ chế ghi file tách bạch: Chế độ `Fresh Run ("w")` đảm bảo file kết quả sinh ra đúng chuẩn 634 dòng, không bao giờ bị ghi đè chèn lặp.

---

## 10. Chi Tiết Lần Nộp `SUB-007` (42.06000 Điểm)

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`SUB-007`** |
| **File lưu trữ** | [`LifeMate/submissions/sub_007_react_qwen4b_score42.06000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_007_react_qwen4b_score42.06000.jsonl) |
| **File gốc từ Colab** | `sub_007_react_qwen4b_experiment.jsonl` (chế độ FRESH RUN sạch sẽ) |
| **Mã file ZAC UUID** | `f058ff5f-2aa7-42ee-8258-986dec376fd1.jsonl` |
| **Đầu vào ASR sử dụng** | [**`ASR-004`** (`asr_004_whisper_turbo_experiment.jsonl`)](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#6-chi-tiết-lần-chạy-asr-004-clean-whisper-large-v3-turbo--zero-positional-drift-) |
| **Notebook Training** | [`LifeMate/notebooks/best/03_agent_train_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) |
| **Notebook Inference** | [`LifeMate/notebooks/best/04_agent_inference_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb) |
| **Thời gian nộp** | `12/11/2026 22:21:32` |
| **Người thực hiện** | **Đặng Thành Tài** |
| **Mô tả phương pháp** | **`SLM`** (`Qwen/Qwen3-4B-Instruct-2507` + Multi-Turn ReAct SFT LoRA BF16 + Lossless Compact Schema + 21-Day Calendar + Concise Thought + Unseen Apps Augmentation + Strict Table-Scoped Guardrails + `RuntimeStateTracker`) |
| **Track thi đấu** | **LifeMate** (Voice-driven Smart Assistant / AI Agent) |
| **Public Score** | <span style="color: #2e7d32; font-size: 1.4em; font-weight: bold;">42.06000</span> / 100.0 (🔥 **+7.20000** so với `SUB-006`, **+13.02000** so với `SUB-005`) |
| **Tính hợp lệ** | **100% hợp lệ** (`634` dòng, `1.460` tool calls, `0` lỗi schema qua `zaic_tools --validate`) |

---

### So sánh định lượng toàn diện qua 7 lần nộp bài (Script: [`analysis/compare_all_subs.py`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/analysis/compare_all_subs.py)):

| Dạng lời giải / Chỉ số | Gold Train (N=1545) | SUB-001 (`6.29`) | SUB-002 (`8.33`) | SUB-003 (`7.71`) | SUB-004 (`17.74`) | SUB-005 (`29.04`) | SUB-006 (`34.86`) | SUB-007 (`42.06`) 🏆 | Nhận xét `SUB-007` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`read → write`** | **32.5%** | 3.3% (21) | 34.7% (220) | 31.1% (197) | 36.8% (233) | 41.5% (263) | 46.4% (294) | **38.6% (245 mẫu)** | Chặt chẽ hơn khi thiếu ID/điều kiện |
| **`write` ngay (không `read`)** | **41.9%** | 19.9% (126) | 28.7% (182) | 27.8% (176) | 20.7% (131) | 16.1% (102) | 17.4% (110) | **16.9% (107 mẫu)** | Ổn định, hạn chế ghi bừa |
| **`sys.ask_missing_info`** | **14.0%** | 2.4% (15) | 25.7% (163) | 33.4% (212) | 0.8% (5) | 12.5% (79) | 13.1% (83) | **20.0% (127 mẫu)** | Tăng nhẹ xu hướng hỏi lại khi thiếu tham số |
| **Chỉ `read` (Conditional No-Op)** | **4.4%** | 4.4% (28) | 9.8% (62) | 7.4% (47) | 15.0% (95) | 18.9% (120) | 13.9% (88) | **15.6% (99 mẫu)** | Phối hợp `RuntimeStateTracker` dừng đúng điều kiện |
| **`[]` (rỗng - Out-of-scope)** | **7.2%** | 70.0% (444) | 1.1% (7) | 0.3% (2) | 26.8% (170) | 11.0% (70) | 9.3% (59) | **8.8% (56 mẫu)** | **Sát hơn nữa với Ground Truth (7.2%)** |
| **Trung bình call / mẫu** | **2.29** | 0.56 | 3.45 | 2.54 | 1.77 | 2.04 | 2.27 | **2.30** | **Trùng khớp Ground Truth (2.29)** |
| **Số mẫu kịch trần (`>=6 calls`)** | **0.6% (10)** | 0.3% (2) | 24.4% (155) | 5.5% (35) | 4.1% (26) | 0.5% (3) | 1.9% (12) | **1.7% (11 mẫu)** | Kiểm soát tốt ngay cả khi nâng `MAX_REACT_STEPS=10` |

---

### Phân tích nguyên nhân điểm số bứt phá lên `42.06000` (+7.20000 so với SUB-006):

1. **Nâng cấp Base Model lên `Qwen/Qwen3-4B-Instruct-2507` (4.09B params) + Liger-Kernel:**
   - Tuân thủ quy định BTC (< 5.0B cho LLM và tổng pipeline ASR 0.81B + LLM 4.0B = ~4.81B < 6.0B).
   - Huấn luyện Native BF16 trên NVIDIA L4 (22GB VRAM) với `Liger-Kernel`, LoRA `r=32, alpha=64` (`66.06M` trainable params ~ 1.62%), `MAX_SEQ_LENGTH=6144`, `lr=1.5e-4` cosine, tắt `<think>` dài bằng `enable_thinking=False`.
2. **Lossless Compact Schema + Lịch Tham Chiếu 21 Ngày (`-1` đến `+14` ngày):**
   - Bảo toàn đầy đủ mô tả tham số, `x-one-of`, `returns`, cấu trúc lồng nhau (`list[{...}]`, nested `object`), kèm `shuffle=True` khi train để tránh học vẹt thứ tự app.
   - Bảng lịch 21 ngày cung cấp sẵn `Hôm qua`, `Hôm nay`, `Ngày mai`, `Ngày kia`, `+7/+14 ngày` và trọn 3 tuần `[Tuần này]`, `[Tuần sau]`, `[Tuần sau nữa]`, xử lý chính xác các câu lệnh đặt lịch/thói quen liên tuần.
3. **Concise `"thought"` Reasoning + Zero-Shot Augmentation cho 11 Unseen Apps:**
   - Tổng hợp **2.008 mẫu SFT** (`1.762` mẫu `train` + upsample `sys.ask_missing_info`, `76` mẫu Perturbed Namespace đổi tên app và `170` mẫu Synthetic cho 11 app chưa từng xuất hiện trong `train`), nạp 100% (2.008/2.008, chỉ 1 mẫu chạm ngưỡng cắt độ dài).
   - Ép mô hình sinh trường `"thought"` ngắn gọn (< 25 từ) ngay đầu JSON để tự kiểm tra chọn tool, quy đổi ngày/giờ, đối chiếu ID và điều kiện số dư/tồn kho trước khi phát lệnh.
4. **Đầu vào ASR sạch hơn (`ASR-004`) và Guardrail chặt chẽ + `RuntimeStateTracker`:**
   - `ASR-004` loại bỏ `prompt_ids` gây lệch Positional Embedding và nhận dạng đầy đủ 634 câu chính + 1.299 lượt `history` user turns.
   - Chốt chặn 3 bỏ bypass `_all_` ở khóa ngoại `x-ref` để chặn tuyệt đối ID khác bảng; Chốt chặn 4 (`RuntimeStateTracker`) tiền kiểm tra số dư ví/tài khoản, tồn kho `pantry`, vé/chỗ trống và trạng thái đơn hàng để không gọi lệnh `env.call()` chắc chắn thất bại (`done: False`); nâng `MAX_REACT_STEPS=10`, `MAX_NEW_TOKENS=320` kèm gợi ý khi `[read]` trả về rỗng `[]`.

### Điểm nghẽn còn lại & Hướng tối ưu tiếp theo (vượt mốc 45–55+ điểm):
- Tỷ lệ `sys.ask_missing_info` ở `SUB-007` tăng lên **20.0% (127 mẫu)** (so với 13.1% ở `SUB-006` và 14.0% ở Train), trong khi `read → write` giảm từ **46.4%** xuống **38.6%**. Cần phân tích thêm các mẫu `SUB-006` gọi `read → write` nhưng `SUB-007` chuyển sang `sys.ask_missing_info` hoặc dừng ở `read_only` để giảm hỏi thừa và tăng Recall.

---

## 11. Chi Tiết Lần Nộp `SUB-008` (42.94000)

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`SUB-008`** |
| **File lưu trữ** | [`LifeMate/submissions/sub_008_react_qwen4b_score42.94000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_008_react_qwen4b_score42.94000.jsonl) |
| **File gốc từ Colab** | `sub_008_react_qwen4b_experiment.jsonl` (chế độ FRESH RUN sạch sẽ) |
| **Mã file ZAC UUID** | `b0e9f3ba-9ed2-4c68-b1d6-959d006f972f.jsonl` |
| **Đầu vào ASR sử dụng** | [**`ASR-005`** (`asr_005_whisper_turbo_experiment.jsonl`)](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#7-chi-tiết-lần-chạy-asr-005-beam-search--phonetic--email-normalizer-) |
| **Notebook Training** | [`LifeMate/notebooks/best/03_agent_train_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) |
| **Notebook Inference** | [`LifeMate/notebooks/best/04_agent_inference_best.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb) |
| **Thời gian nộp** | `13/11/2026 21:02:43` |
| **Người thực hiện** | **Đặng Thành Tài** |
| **Mô tả phương pháp** | **`SLM`** (`Qwen/Qwen3-4B-Instruct-2507` + Multi-Turn ReAct SFT LoRA BF16 + Balanced ReAct SFT Data + Strict Schema Whitelist + Argument Normalizer [IATA, `user_profile.city`, phonetic email] + `RuntimeStateTracker` v2 [sửa `pantry.stock`, `parking.available_spots`, `ecommerce/grocery.in_stock`, `stocks`] + Anti-Loop `read <= 2` & Anti-Early-Stop) |
| **Track thi đấu** | **LifeMate** (Voice-driven Smart Assistant / AI Agent) |
| **Public Score** | <span style="color: #2e7d32; font-size: 1.4em; font-weight: bold;">42.94000</span> / 100.0 (🔥 **+0.88000** so với `SUB-007`, **+8.08000** so với `SUB-006`) |
| **Tính hợp lệ** | **100% hợp lệ** (`634` dòng, `1.395` tool calls, `0` lỗi schema qua `zaic_tools --validate`) |

---

### So sánh định lượng toàn diện qua 10 lần nộp bài (Script: [`analysis/compare_all_subs.py`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/analysis/compare_all_subs.py)):

| Dạng lời giải / Chỉ số | Gold Train (N=1545) | SUB-001 (`6.29`) | SUB-002 (`8.33`) | SUB-003 (`7.71`) | SUB-004 (`17.74`) | SUB-005 (`29.04`) | SUB-006 (`34.86`) | SUB-007 (`42.06`) | SUB-008 (`42.94`) | SUB-009 (`61.78`) 🏆 | SUB-010 (`60.10`) | Đánh giá chuyển dịch `SUB-010` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`read → write`** | **47.7%** | 3.3% (21) | 34.7% (220) | 31.1% (197) | 36.8% (233) | 41.5% (263) | 46.4% (294) | 38.6% (245) | 42.1% (267) | **50.2% (318 mẫu)** | **49.7% (315 mẫu)** | Duy trì ổn định tỷ lệ tra cứu chuẩn xác |
| **`write` ngay (không `read`)** | **23.0%** | 19.9% (126) | 28.7% (182) | 27.8% (176) | 20.7% (131) | 16.1% (102) | 17.4% (110) | 16.9% (107) | 17.4% (110) | 21.0% (133) | **22.1% (140 mẫu)** | **Cực kỳ sát Ground Truth (23.0%)** |
| **`sys.ask_missing_info`** | **14.0%** | 2.4% (15) | 25.7% (163) | 33.4% (212) | 0.8% (5) | 12.5% (79) | 13.1% (83) | 20.0% (127) | 16.6% (105) | 12.9% (82) | **12.6% (80 mẫu)** | Duy trì độ chuẩn tiệm cận Train (14.0%) |
| **Chỉ `read` (Conditional No-Op)** | **8.0%** | 4.4% (28) | 9.8% (62) | 7.4% (47) | 15.0% (95) | 18.9% (120) | 13.9% (88) | 15.6% (99) | 13.4% (85) | 10.6% (67) | **10.3% (65 mẫu)** | Kiểm soát điều kiện conditional finish tốt |
| **`[]` (rỗng - Out-of-scope)** | **7.2%** | 70.0% (444) | 1.1% (7) | 0.3% (2) | 26.8% (170) | 11.0% (70) | 9.3% (59) | 8.8% (56) | 10.6% (67) | 5.4% (34) | **5.4% (34 mẫu)** | Kiểm soát câu lệnh ngoài phạm vi ổn định |
| **Trung bình call / mẫu** | **2.29** | 0.56 | 3.45 | 2.54 | 1.77 | 2.04 | 2.27 | 2.30 | 2.20 | 2.41 | **2.43** | Tiệm cận độ sâu hội thoại của Ground Truth |
| **Số mẫu kịch trần (`>=6 calls`)** | **0.6% (10)** | 0.3% (2) | 24.4% (155) | 5.5% (35) | 4.1% (26) | 0.5% (3) | 1.9% (12) | 1.7% (11) | 0.9% (6) | **1.9% (12 mẫu)** | **2.1% (13 mẫu)** | Kiểm soát vòng lặp hiệu quả (`retry_cap=2`) |

---

### Phân tích nguyên nhân điểm số bứt phá lên `42.94000` (+0.88000 so với SUB-007):

1. **Khôi phục hoàn toàn các lệnh `pantry.consume` & Nâng cấp `RuntimeStateTracker` v2:**
   - Ở `SUB-007`, hàm kiểm tra tồn kho bị lỗi logic kiểm tra thuộc tính `quantity` thay vì `stock` trong state của `pantry`, dẫn tới một số lệnh `pantry.consume` bị chặn nhầm.
   - Bản v2 sửa chuẩn sang `stock`, đồng thời bổ sung bộ lọc kiểm tra chỗ trống `available_spots` cho `parking`, kiểm tra `in_stock` và giỏ hàng rỗng cho `ecommerce` / `grocery`, và chặn gọi lệnh mua/bán đối với mã chỉ số thị trường (`VNINDEX`, `VN30`) trong `stocks`.
2. **Cơ chế Strict Schema Whitelist & Argument Normalizer toàn diện:**
   - Loại bỏ triệt để các tham số sinh ra ngoài schema chính thức qua `normalize_and_filter_tool_args`.
   - Sửa lỗi suy đoán mã sân bay IATA phổ biến (`DLT` $
ightarrow$ `DLI`, `DXB` $
ightarrow$ `DAD`, `CXR`...), tự động điền `origin` từ `user_profile.city` thay vì mặc định `HAN`.
   - Chuẩn hóa email đọc bằng lời nói và định dạng số điện thoại/ngày giờ thống nhất.
3. **Cân bằng dữ liệu SFT & Tối ưu hóa phân phối hành vi ReAct:**
   - Loại bỏ tỷ lệ upsample 2x của `sys.ask_missing_info` trong Notebook 03 (thay thế bằng +150 mẫu chất lượng cao `read -> write` đa bước có đối chiếu kết quả observation).
   - Nhờ đó, tỷ lệ hỏi lại bị đội lên ở `SUB-007` (20.0%, 127 mẫu) đã được kéo về mức lành mạnh **16.6% (105 mẫu)** (giảm 22 câu hỏi thừa), chuyển dịch trực tiếp thành các chuỗi `read -> write` thành công (**tăng từ 38.6% lên 42.1%, +22 mẫu**).
4. **Giới hạn lặp thông minh `read <= 2` & chống dừng non:**
   - Khi một công cụ `read` cùng loại được gọi quá 2 lần mà không có tham số mới, hệ thống kích hoạt chốt chặn nhắc nhở mô hình ra quyết định hành động hoặc kết thúc, giảm số mẫu kịch trần từ **11 mẫu xuống 6 mẫu (0.9%)**.
   - Khắc phục hiện tượng Agent dừng non khi đọc ra danh sách nhiều thực thể nhưng chưa thực hiện thao tác trên thực thể thỏa mãn điều kiện.

---

## 12. Chi Tiết Lần Nộp `SUB-009` (KỶ LỤC MỚI: 61.78000) 🏆

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`SUB-009` (BEST CURRENT 🏆)** |
| **File lưu trữ** | [`LifeMate/submissions/sub_009_e2e_lifemate_score61.78000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_009_e2e_lifemate_score61.78000.jsonl) |
| **Mã file ZAC UUID** | `7b07edfe-563e-47d9-a309-bdf6e8cd6f77.jsonl` |
| **Đầu vào ASR sử dụng** | [**`ASR-Gipformer`** (`hugebenevolence/lifemate-final/asr-gipformer`)](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#8-chi-tiết-lần-chạy-asr-gipformer-gipformer-68m-rnn-t-onnx-cpu-) |
| **Notebook thực thi** | [`LifeMate/notebooks/best/lifemate-zac-2026.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/lifemate-zac-2026.ipynb) |
| **Môi trường chạy** | **Kaggle 2x GPU Tesla T4 (Dual-GPU Worker Sharding)** |
| **Thời gian nộp** | `15/11/2026 05:52:53` |
| **Người thực hiện** | **Phan Tuấn Quốc Anh** |
| **Mô tả phương pháp** | **`SLM` (Public Repo)**: End-to-End Pipeline tự chủ 100% gồm Gipformer 68M RNN-T ASR trên CPU (`sherpa-onnx`) + `Qwen/Qwen3.5-4B` Base Model + LoRA adapter `p1` chạy trên cụm kép vLLM (Port 8000 & 8001) + E1P ReAct Orchestration (`structured_history`, lịch tham chiếu thứ/ngày `date_reference`, bản dịch tiếng Việt tên/mô tả app, `x-ref` foreign key guardrails, `dedup_calls`, `retry_cap=2` và gợi ý hồi phục khi tra cứu rỗng) |
| **Track thi đấu** | **LifeMate** (Voice-driven Smart Assistant / AI Agent) |
| **Public Score** | <span style="color: #2e7d32; font-size: 1.5em; font-weight: bold;">61.78000</span> / 100.0 (🔥 **+18.84000** so với `SUB-008`, **+26.92000** so với `SUB-006`) 🏆 |
| **Tính hợp lệ** | **100% hợp lệ** (`634` dòng, `1.529` tool calls, `634/634` state_hash đầy đủ, `0` lỗi schema) |

---

### Kiến Trúc Pipeline Đột Phá `SUB-009` (End-to-End Kaggle 2x T4):

```mermaid
flowchart TD
    AudioInput["1. Audio (.wav) & Context<br/>(public_test.jsonl)"] --> ASRStage["2. Tầng ASR: Gipformer 68M RNN-T (CPU)<br/>- Chạy qua sherpa-onnx (4 threads)<br/>- Zero GPU VRAM footprint<br/>- Không bị trôi vị trí (zero positional drift)"]
    ASRStage --> ContextEngine["3. Dynamic Context & E1P Orchestration<br/>- Date Reference Calendar (thứ/ngày chuẩn)<br/>- Vietnamese App Descriptions & Tool Specs<br/>- Read-only Structured History"]
    ContextEngine --> VLLMServer["4. Tầng Serving: Dual vLLM Workers<br/>- Server 1 (Port 8000): GPU 0 (Tesla T4 FP16)<br/>- Server 2 (Port 8001): GPU 1 (Tesla T4 FP16)<br/>- Base Model: Qwen/Qwen3.5-4B<br/>- LoRA Adapter: llm-lora-p1 (hugebenevolence/lifemate-final)"]
    VLLMServer --> Guardrails["5. Chốt Chặn Thẩm Định Thực Thi (Deterministic Guardrails)<br/>- env.validate() tiền kiểm tra schema<br/>- x-ref check: ID phải thuộc observation trước hoặc history<br/>- dedup_calls: chặn gọi lặp lại lệnh giống hệt<br/>- retry_cap=2: chặn lặp read tool khi trả về rỗng<br/>- Recovery Hints: nhắc ngữ cảnh khi tìm kiếm rỗng"]
    Guardrails --> ToolEnv["6. Mô phỏng môi trường (zaic_tools.ToolEnv)<br/>- Cập nhật state & trích xuất state_hash chuẩn"]
    ToolEnv --> Output["7. File nộp bài lưu trữ: SUB-009<br/>(sub_009_e2e_lifemate_score61.78000.jsonl)<br/>🏆 Public Score: 61.78000"]
```

---

### Phân tích nguyên nhân điểm số bứt phá ngoạn mục lên `61.78000` (+18.84000 so với SUB-008):

1. **Đột phá từ tầng ASR: Gipformer 68M RNN-T trên CPU thay thế Whisper Large-v3-Turbo:**
   - Trước đây, Whisper Large-v3-Turbo (809M) chiếm tới 2.5GB–3GB GPU VRAM, tiêu tốn năng lực tính toán CUDA và dễ gặp lỗi trôi vị trí (positional drift) hoặc ảo giác ở các audio ngắn/nhiễu.
   - Gipformer 68M RNN-T được tối ưu nén ONNX chạy trực tiếp trên CPU đa luồng (`sherpa-onnx`, 4 threads), giải phóng **100% GPU VRAM** cho mô hình ngôn ngữ lớn, đồng thời cơ chế căn chỉnh đơn điệu (monotonic alignment) của RNN-T đảm bảo nhận dạng chuẩn xác từng từ khóa hành động, số tiền, ngày giờ mà không bị ảo giác lặp từ.
2. **Nâng cấp Base LLM lên thế hệ mới `Qwen/Qwen3.5-4B` + LoRA `p1`:**
   - Dòng mô hình Qwen3.5 sở hữu khả năng reasoning và hiểu cấu trúc tool-calling vượt trội hơn hẳn thế hệ trước.
   - Trọng số LoRA `p1` (từ `hugebenevolence/lifemate-final`) được huấn luyện chuyên sâu cho bài toán Multi-Turn Tool Use tiếng Việt, bám sát logic suy luận ReAct và tuân thủ tuyệt đối giới hạn tài nguyên BTC (< 5.0B LLM).
3. **Kiến trúc vLLM Sharded Dual-GPU trên Kaggle (T4 x2):**
   - Tận dụng tối đa phần cứng Kaggle 2x Tesla T4 với 2 vLLM servers độc lập (Port 8000 và 8001) chạy ở chế độ `--dtype half --enforce-eager` và `--max-model-len 16384`.
   - Kết hợp `ThreadPoolExecutor` chia tải song song giúp suy luận toàn bộ 634 mẫu `public_test` chỉ trong vòng **15–18 phút** (thay vì hơn 40 phút như trước), đảm bảo không bao giờ bị timeout (`DEADLINE_PER_SAMPLE = 120.0s`).
4. **E1P ReAct Orchestration & Guardrails Đa Tầng:**
   - **`E1D` Calendar:** Bảng quy đổi thứ trong tuần và ngày tháng chuẩn xác giúp Agent giải quyết trọn vẹn các yêu cầu dạng *"thứ X tuần sau"*, *"ngày kia"*, *"cuối tuần"*.
   - **`E1P` App Descriptions:** Bổ sung trực tiếp mô tả chức năng của từng ứng dụng bằng tiếng Việt vào prompt, giúp mô hình nhỏ hiểu rõ ngữ cảnh của từng tool mà không bị nhầm lẫn giữa các app tương đồng (như `sms.send` vs `reminders.create`).
   - **`x-ref` Constraint Guard:** Kiểm soát khóa ngoại triệt để — mọi ID truyền vào tool write phải có nguồn gốc chứng minh từ quan sát trước đó (`known_ids_by_table`) hoặc từ `history`, ngăn chặn hoàn toàn việc bịa ID ảo.
   - **Chống lặp vòng (`retry_cap=2`) & Recovery Hints:** Khi một công cụ tra cứu trả về rỗng `[]`, Agent được cung cấp gợi ý phục hồi để nới lỏng từ khóa hoặc kết thúc bằng `finish=True` thay vì sa vào vòng lặp vô hạn.
5. **Chuyển dịch phân phối hành vi đạt độ tiệm cận lý tưởng với Ground Truth:**
   - Tỷ lệ chuỗi **`read -> write`** tăng vọt lên **50.2% (318 mẫu)** (so với 42.1% ở SUB-008 và 47.7% ở Train), chứng minh Agent đã tự tin và chuẩn xác hơn rất nhiều trong việc tra cứu thông tin trước khi thực thi lệnh ghi.
   - Tỷ lệ hỏi lại **`sys.ask_missing_info`** giảm về mức **12.9% (82 mẫu)** (rất gần với 14.0% của Ground Truth), triệt tiêu phần lớn các câu hỏi thừa từng làm tụt Recall ở các submission trước.
   - Số lệnh trung bình mỗi mẫu đạt **2.41 calls/mẫu** (sát mức 2.29 của Ground Truth), tỷ lệ mẫu kịch trần giữ ở mức thấp an toàn **1.9% (12 mẫu)**.


---

## 10. Phân Tích Pháp Y `SUB-009` (61.78000) & Kiến Trúc Nâng Cấp v11 (`SUB-010` Target: 66.0 – 72.0+) 🚀

### 10.1 Phân tích nguồn gốc 38.22 điểm bị mất trong `SUB-009` (Replay trực tiếp trên 634 mẫu `public_test`)

Sau khi replay chi tiết toàn bộ 634 mẫu của `sub_009_e2e_lifemate_score61.78000.jsonl` qua môi trường chính thức `zaic_tools.ToolEnv`, chúng ta đã định vị chính xác 5 điểm nghẽn lớn nhất:
1. **Chưa bật Step-Level Multi-LoRA Ensemble (`ENABLE_ENSEMBLE = False`):**
   - Checkpoint `hugebenevolence/lifemate-final` đã có sẵn 3 adapter LoRA đa dạng: `llm-lora-p1` (chuẩn E1P BF16, recovery, weighted loss), `llm-lora-e1` (chuẩn E1), và `llm-lora-synth` (tổng hợp 11 app lạ chưa từng thấy trong train).
   - Bỏ phiếu theo từng bước (`EnsembleChat` trên 1 ToolEnv duy nhất) giúp đổi `state_hash` tích cực trên **90/634 mẫu**, tăng điểm thực nghiệm từ **70.91 $\rightarrow$ 72.71 (+1.80 điểm)**.
2. **Điểm mù của ASR Gipformer 68M trên thực thể hiếm, tên nước ngoài & con số:**
   - Khoảng cách giữa Transcript chuẩn (`82.33`) và ASR (`70.91`) trên tập Val là **11.4 điểm**.
   - Gipformer bị tách sai các tên tiếng Anh (`Priya Sharma` $\rightarrow$ `Brisa Sama`, `The Copper Kettle` $\rightarrow$ `The Copper Cattle`), sai số tiền (`public_0012`: `1 triệu rưỡi` $\rightarrow$ `225000`), sai địa danh (`public_0028`: `Đà Nẵng` $\rightarrow$ `HCG`), và nhầm từ khóa ý định (`public_0038`: `truyền hình` $\rightarrow$ `truyền toàn`).
   - Hàm `hotword_phrases(item)` trong `context.py` trích xuất thực thể viết hoa từ `user_profile` và `history` nhưng trước đó chưa được truyền vào recognizer của `sherpa-onnx`.
3. **15 lệnh thực thi bị trả về `done=False` do thiếu kiểm tra trạng thái tiền thực thi:**
   - Các lệnh này vi phạm ràng buộc logic nghiệp vụ (số dư ví/ngân hàng không đủ, trừ kho `pantry` vượt tồn kho, đặt vé `train_bus_tickets` vượt số ghế, hủy đơn hàng đã `delivered`, kênh TV không có trong `tv.guide`, lặp mã cổ phiếu ảo `BAC`, `STP`).
   - Mỗi lệnh `done=False` bị ghi vĩnh viễn vào `env.tool_calls`, làm giảm nghiêm trọng Precision $P$ và làm sai `state_hash`.
4. **Dừng non (Premature Stop) ở câu đa ý định sau lệnh tra cứu (17 mẫu):**
   - Ở các mẫu như `public_0025`, `0036`, `0082`, `0113`, `0157`, `0289`, `0356`, `0482`, `0499`, Agent đã hoàn thành lệnh `write` ở ý 1, gọi lệnh `read` cho ý 2 (`chat_ott.list_chats`, `contacts.search`, `ewallet.get_balance`, `email.read`) rồi tự động dừng lại (`calls = []`) mà không thực thi hành động tiếp theo.
5. **Hàm `_fake_narration` thoát vòng lặp thay vì reprompt:**
   - Khi model sinh văn bản giả lập hành động mà không xuất `<tool_call>`, hàm `_fake_narration` ghi log nhưng trả về `finish()` ngay lập tức, bỏ lỡ cơ hội nhắc model sinh tool call thật.

---

### 10.2 Các Cải Tiến Đã Triển Khai Trong Pipeline v11 ([`lifemate-zac-2026-v11-max-score.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/lifemate-zac-2026-v11-max-score.ipynb))

```mermaid
flowchart TD
    Audio["1. Audio (.wav) & Context"] --> ASRHotwords["2. Gipformer ASR + Contextual Hotwords Biasing<br/>(sherpa-onnx create_stream with hotwords from user_profile & history)"]
    ASRHotwords --> PromptEngine["3. Dynamic Context & E1P Orchestration<br/>(Lịch 14 ngày, mô tả app tiếng Việt, structured history)"]
    PromptEngine --> EnsembleChat["4. Domain-Aware Step-Level Multi-LoRA Ensemble<br/>- vLLM sharded trên 2x Tesla T4 (Port 8000 & 8001)<br/>- 3 LoRA: p1 (trọng số 1.0, +0.45 khi phục hồi), e1 (1.0), synth (+0.35 khi gặp unseen apps)<br/>- Bỏ phiếu theo bước trên 1 ToolEnv duy nhất"]
    EnsembleChat --> PreExecutionGuards["5. Chốt chặn Thẩm định Tiền Thực Thi (Pre-Execution Guards)<br/>- RuntimeStateTracker: kiểm tra số dư ví/ngân hàng, tồn kho pantry, số ghế xe, trạng thái đơn ecommerce<br/>- Pre-call Query Sanitizer: lược bỏ danh xưng tiếng Việt ở contacts.search, chuẩn hóa IATA flights.search<br/>- Anti-Early-Stop & Fake-Narration Reprompt: tự động reprompt nếu dừng non sau lệnh lookup ở câu đa ý định"]
    PreExecutionGuards --> ToolEnv["6. Môi trường thực thi zaic_tools.ToolEnv<br/>(100% hợp lệ theo quy chế BTC)"]
    ToolEnv --> SubFile["7. File nộp bài: SUB-010<br/>(Kỳ vọng: 66.0 – 72.0+)"]
```

1. **`RuntimeStateTracker` tích hợp trực tiếp vào Agent Loop:**
   - Chặn 100% các lệnh thanh toán vượt số dư ví (`ewallet.transfer`, `bill_payment.pay`) hoặc số dư ngân hàng (`banking.transfer`, `banking.open_savings`) trước khi chạm vào `env.call()`.
   - Trả thông báo lỗi mô phỏng vào lịch sử hội thoại để model tự động chuyển sang nguồn tiền hợp lệ hoặc hỏi người dùng.
   - Chặn `pantry.consume` vượt tồn kho, `train_bus_tickets.book` vượt số ghế, `cancel_order` đơn đã giao, `request_return` đơn chưa giao, và `tv.tune` kênh ngoài guide.
2. **`Domain-Aware Step-Level Ensemble`:**
   - Chuẩn hóa tham số (bỏ khoảng trắng thừa, đồng nhất kiểu số/chuỗi) trước khi so khớp đề xuất giữa 3 LoRA adapter (`p1`, `e1`, `synth`).
   - Tự động cộng trọng số cho `synth` khi gặp 11 Unseen Apps, và cộng trọng số cho `p1` khi lượt trước có kết quả đọc rỗng cần phục hồi.
3. **`Anti-Early-Stop & Fake-Narration Reprompt Guardrail`:**
   - Tự động kích hoạt tối đa 1 bước reprompt nội bộ khi model có dấu hiệu dừng non sau một lệnh tra cứu thành công ở chuỗi đa ý định, hoặc khi phát hiện văn bản giả lập hành động mà không xuất `<tool_call>`.
4. **`Contextual Hotwords Biasing` trong ASR:**
   - Truyền danh sách thực thể viết hoa từ `context.hotword_phrases(item)` vào `sherpa-onnx` với `hotwords_score=1.5`, giảm tỷ lệ nhận diện sai tên riêng tiếng Anh và địa danh.
5. **`Pre-Call Query Sanitizer`:**
   - Lược bỏ danh xưng tiếng Việt (*"bác"*, *"chú"*, *"cô"*, *"anh"*, *"chị"*) ở `contacts.search` trước khi gọi `env.call()`, tránh mất điểm Unmatched Call ($U$).


---

## 13. Chi Tiết Lần Nộp `SUB-010` (60.10000 Điểm)

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`SUB-010`** |
| **File lưu trữ** | [`LifeMate/submissions/sub_010_react_qwen35_score60.10000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_010_react_qwen35_score60.10000.jsonl) |
| **File gốc từ Colab** | `LifeMate/submissions/submission.jsonl` |
| **Mã file ZAC UUID** | `d4123ea2-aee6-4156-91b5-023acd478f06.jsonl` |
| **Đầu vào ASR sử dụng** | [**`ASR-006`** (`asr_006_gipformer_transcripts.jsonl`)](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#9-chi-tiết-lần-chạy-asr-006-gipformer-68m-rnn-t--contextual-hotwords--spoken-text-normalizer) |
| **Notebook thực thi** | [`LifeMate/notebooks/experiments/04_agent_inference.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference.ipynb) (kết hợp [`02_asr_inference.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference.ipynb)) |
| **Môi trường chạy** | **Google Colab 1x GPU (Tesla T4 / L4)** + **Local vLLM OpenAI API Server (port 8000)** |
| **Thời gian nộp** | `16/11/2026 13:32:05` |
| **Người thực hiện** | **Đặng Thành Tài** |
| **Mô tả phương pháp** | **`SLM`** (`Qwen/Qwen3.5-4B` Base Model + Domain-Aware Step-Level Multi-LoRA Ensemble [adapters `p1`, `e1`, `synth`] + Local vLLM Server trên 1x GPU Colab + E1P2 ReAct Orchestration + Precomputed ASR Transcripts + `RuntimeStateTracker` + Pre-call Query Sanitizer) |
| **Track thi đấu** | **LifeMate** (Voice-driven Smart Assistant / AI Agent) |
| **Public Score** | <span style="color: #2e7d32; font-size: 1.4em; font-weight: bold;">60.10000</span> / 100.0 |
| **Tính hợp lệ** | **100% hợp lệ** (`634` dòng, `1.542` tool calls, `634/634` state_hash đầy đủ, `0` lỗi schema qua `zaic_tools.ToolEnv.validate`) |

---

### Kiến Trúc Pipeline Thực Thi `SUB-010` (Google Colab 1x GPU + Precomputed ASR + Local vLLM):

```mermaid
flowchart TD
    AudioInput["1. Audio (.wav) & Context<br/>(public_test.jsonl)"] --> Notebook02["2. Notebook 02: ASR Module Riêng Biệt (CPU)<br/>- Gipformer 68M RNN-T ONNX (sherpa-onnx, 4 threads)<br/>- Contextual Hotwords Biasing (hotword_phrases, score=1.5)<br/>- Spoken Text Normalizer: email @, phone, datetime<br/>- Xuất: asr_006_gipformer_transcripts.jsonl"]
    Notebook02 --> DriveASR["3. Lưu trữ Google Drive<br/>asr_006_gipformer_transcripts.jsonl<br/>(1.268 lượt nhận dạng hoàn chỉnh)"]
    DriveASR --> Notebook04["4. Notebook 04: Agent Inference (GPU Colab)<br/>- Nạp asr_dict trực tiếp vào memory<br/>- Zero GPU VRAM cho ASR, nhường trọn cho LLM"]
    Notebook04 --> LocalVLLM["5. Local vLLM OpenAI Server (Port 8000)<br/>- Base: Qwen/Qwen3.5-4B (max-model-len 16384)<br/>- --enable-lora (max-lora-rank 32, max-loras 3)<br/>- LoRA Adapters: lifemate (p1), lifemate_e1, lifemate_synth"]
    LocalVLLM --> EnsembleVoting["6. Domain-Aware Step-Level LoRA Ensemble<br/>- EnsembleChat bỏ phiếu từng bước trên 1 ToolEnv<br/>- Tie-breaker p1 + tăng trọng số synth cho Unseen Apps<br/>- RuntimeStateTracker kiểm tra số dư, kho, vé xe, đơn hàng"]
    EnsembleVoting --> ToolEnv["7. Môi trường thực thi zaic_tools.ToolEnv<br/>- Cập nhật state & trích xuất state_hash chuẩn"]
    ToolEnv --> OutputSub["8. File nộp bài: SUB-010<br/>(sub_010_react_qwen35_score60.10000.jsonl)<br/>🎯 Public Score: 60.10000"]
```

---

### So Sánh Chi Tiết Phân Phối Hành Vi Giữa `SUB-009` (61.78000) và `SUB-010` (60.10000):

| Phân loại lời giải / Chỉ số | Gold Train (N=1545) | SUB-009 (`61.78000`) 🏆 | SUB-010 (`60.10000`) | Nhận xét chuyển dịch `SUB-010` |
| :--- | :---: | :---: | :---: | :--- |
| **`read → write`** | **47.7%** | **50.2% (318 mẫu)** | **49.7% (315 mẫu)** | Duy trì ổn định tỷ lệ tra cứu dữ liệu trước khi thực thi |
| **`write` ngay (không `read`)** | **23.0%** | **21.0% (133 mẫu)** | **22.1% (140 mẫu)** | **Tiệm cận lý tưởng Ground Train (23.0%)** |
| **`sys.ask_missing_info`** | **14.0%** | **12.9% (82 mẫu)** | **12.6% (80 mẫu)** | Giữ vững tỷ lệ hỏi lại chuẩn xác, không bị lạm dụng |
| **Chỉ `read` (Conditional No-Op)** | **8.0%** | **10.6% (67 mẫu)** | **10.3% (65 mẫu)** | Kiểm soát conditional no-op và điều kiện dừng tốt |
| **`[]` (rỗng - Out-of-scope)** | **7.2%** | **5.4% (34 mẫu)** | **5.4% (34 mẫu)** | Giữ nguyên 34 mẫu out-of-scope trả về rỗng chính xác |
| **Trung bình call / mẫu** | **2.29** | **2.41** | **2.43** | Độ sâu hội thoại ReAct khớp sát chuẩn Ground Truth |
| **Số mẫu kịch trần (`>=6 calls`)** | **0.6% (10)** | **1.9% (12 mẫu)** | **2.1% (13 mẫu)** | Khống chế vòng lặp rất tốt nhờ chốt chặn `retry_cap=2` |

---

### Phân Tích Kỹ Thuật & Đánh Giá Kết Quả `SUB-010` (60.10000):

1. **Thành tựu lớn: Chạy thành công toàn bộ Pipeline End-to-End trên 1x GPU Google Colab:**
   - Trong lần nộp `SUB-009`, pipeline đòi hỏi cấu hình phần cứng Kaggle 2x GPU Tesla T4 chia tải song song sharded vLLM.
   - Ở `SUB-010`, nhóm đã tối ưu hóa kiến trúc module hóa: chạy nhận dạng ASR trước trên CPU (Notebook 02), sau đó đưa toàn bộ 1.268 lượt nhận dạng vào bộ nhớ đệm `asr_dict`, giúp Notebook 04 chạy mượt mà trên 1 GPU Colab duy nhất (T4/L4) qua Local vLLM Server với độ ổn định 100%, không bị tràn VRAM, thời gian trung bình chỉ **6.469ms/mẫu**.
2. **Triển khai Domain-Aware Step-Level Multi-LoRA Ensemble (3 Adapters):**
   - Nạp đồng thời 3 LoRA adapters (`p1`, `e1`, `synth`) vào cùng 1 tiến trình vLLM qua tham số `--lora-modules`.
   - Cơ chế `EnsembleChat` bỏ phiếu theo từng bước suy luận, đảm bảo tính nhất quán trên 1 đối tượng `ToolEnv` duy nhất mà không phân nhánh môi trường.
3. **Phân tích nguyên nhân chênh lệch 1.68 điểm so với `SUB-009` (60.10000 vs 61.78000):**
   - Replay đối chiếu trực tiếp giữa `SUB-009` và `SUB-010` cho thấy có **224/634 mẫu có `state_hash` khác nhau** và **363/634 mẫu có `tool_calls` khác nhau**.
   - Tại `SUB-009`, mô hình chạy LoRA `p1` thuần túy (`ENABLE_ENSEMBLE = False`).
   - Tại `SUB-010`, do bật `ENABLE_ENSEMBLE = True`, việc kết hợp cả 3 LoRA (`p1`, `e1`, `synth`) với cơ chế bỏ phiếu đa số đôi khi để adapter `e1` hoặc `synth` làm đổi hướng tool call ở các mẫu mà `p1` vốn đã đưa ra dự đoán chuẩn xác nhất.
   - Thêm vào đó, hàm tiền xử lý `normalize_asr` ở Notebook 02 đã sửa một số chuỗi ký tự nói, tạo ra văn bản hơi khác một chút so với transcript trực tiếp của `SUB-009`.
4. **Định hướng tối ưu tiếp theo (bứt phá lên 66.0 – 72.0+ điểm):**
   - Tinh chỉnh cơ chế bỏ phiếu (weighted voting): gán trọng số ưu tiên vượt trội cho `p1` (hoặc `p2`), chỉ kích hoạt `synth` khi phát hiện các app thuộc danh sách 11 Unseen Apps.
   - Tích hợp LoRA adapter `p2` mới huấn luyện từ Notebook `03_agent_train.ipynb` để cải thiện khả năng bám sát ngữ cảnh và phục hồi lỗi sau các lượt đọc rỗng.
