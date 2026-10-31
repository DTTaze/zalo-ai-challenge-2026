# Tổng Quan Cấu Trúc & Luồng Hoạt Động Của Module P1 (Text-to-Tool Agent)

Tài liệu này tổng hợp cấu trúc thư mục, chức năng từng file code và mục đích của các bước xử lý trong module `P1` của hệ thống **LifeMate**.

---

## 1. Cấu Trúc Cây Thư Mục (File Structure)

```text
P1/
├── agent/                          # Trục xử lý tác tử (Core Agent Logic & Policies)
│   ├── controller.py               # Vòng lặp điều phối tác tử (Agent Loop: ReAct)
│   ├── context_builder.py          # Lọc schema, ghép thời gian, tạo System & User Prompt
│   ├── prompts.py                  # Mẫu prompt cốt lõi và hướng dẫn chuẩn JSON
│   ├── action_parser.py            # Bóc tách lệnh JSON/tool call từ phản hồi của LLM
│   ├── schema_validator.py         # Kiểm tra tính hợp lệ của tool name và tham số
│   ├── action_safety_policy.py     # Rào chắn an toàn (chặn các hành động rủi ro, nguy hiểm)
│   ├── missing_info_policy.py      # Phát hiện thiếu tham số quan trọng -> hỏi lại người dùng
│   └── out_of_scope_policy.py      # Phát hiện yêu cầu ngoài phạm vi / chém gió -> từ chối lịch sự
│
├── config/                         # Cấu hình chung của P1
│   └── settings.py                 # Đường dẫn model, max_steps, ngưỡng an toàn, tham số sinh
│
├── llm/                            # Tầng trừu tượng kết nối mô hình ngôn ngữ
│   ├── protocol.py                 # Interface trừu tượng (BaseLLMBackend)
│   ├── mock_backend.py             # Mock LLM sinh phản hồi giả lập để test nhanh không cần GPU
│   └── local_backend.py            # Kết nối LLM thực tế (HuggingFace Transformers / vLLM)
│
├── evaluation/                     # Bộ khung đo lường & đánh giá hiệu năng
│   ├── runner.py                   # Bộ chạy benchmark tự động
│   ├── dataset_loader.py           # Đọc dataset từ dữ liệu mẫu của P0 và holdout
│   ├── metrics.py                  # Tính toán các chỉ số: Tool Accuracy, Parameter F1, Pass Rate
│   ├── holdout/                    # Dữ liệu kiểm thử độc lập (Holdout 50, Dev 15) và runner kiểm thử
│   └── reports/                    # Lưu kết quả benchmark JSON qua các phiên kiểm thử
│
├── scripts/                        # Các kịch bản chạy thử nghiệm thực tế & benchmark
│   ├── run_benchmark.py            # Chạy benchmark trên tập dữ liệu lớn
│   ├── eval_real_e2e.py            # Đánh giá E2E trên mô hình thật
│   ├── eval_business_correctness.py# Đo lường tính chính xác về mặt nghiệp vụ
│   ├── smoke_local_model.py        # Kiểm tra nhanh (smoke test) khả năng nạp model local
│   └── eval_p1_3_gpu.py            # Script chạy đánh giá chuyên biệt trên GPU (Kaggle/Colab)
│
├── tests/                          # Bộ kiểm thử hồi quy tự động (Unit & Integration Tests)
│   ├── test_contract.py            # Kiểm thử tính tuân thủ giao thức Tool Gateway
│   ├── test_agent_loop.py          # Kiểm thử vòng lặp ReAct, kết thúc đúng lúc
│   ├── test_parser_validator.py    # Kiểm thử khả năng parse JSON và validate schema
│   ├── test_action_safety.py       # Kiểm thử các ca chặn rủi ro và vi phạm an toàn
│   ├── test_edge_cases.py          # Kiểm thử các trường hợp biên, dữ liệu dị thường
│   ├── test_robustness.py          # Kiểm thử độ bền bỉ khi LLM sinh output lỗi
│   └── test_e2e.py                 # Kiểm thử toàn trình từ input câu nói đến kết quả môi trường
│
└── docs/                           # Các báo cáo audit, sửa lỗi và so sánh mô hình (P1_8_4 -> P1_8_7)
```

---

## 2. Luồng Hoạt Động & Mục Đích Từng Bước

Khi một câu lệnh ngôn ngữ tự nhiên từ người dùng đi vào `P1`, hệ thống thực hiện theo 6 bước khép kín:

```mermaid
flowchart TD
    User([Người dùng gửi yêu cầu]) --> B1[1. Context Builder & Dynamic Schema]
    B1 --> B2[2. Tương tác LLM Backend]
    B2 --> B3[3. Robust Action Parser]
    B3 --> B4[4. Rào chắn Chính sách & An toàn]
    B4 -->|Vi phạm / Thiếu info| Reply1[Trả lời / Hỏi lại User]
    B4 -->|Hợp lệ| B5[5. Schema Validator]
    B5 -->|Sai schema| SelfCorrect[Cảnh báo & Gọi lại LLM]
    B5 -->|Đạt chuẩn| B6[6. Tool Gateway Execution]
    B6 --> StepCheck{Đã xong chưa?}
    StepCheck -->|Còn bước tiếp ReAct| B1
    StepCheck -->|Hoàn thành| Reply2[Phản hồi kết quả cuối cho User]
```

---

### Bước 1: Xây dựng Ngữ cảnh & Lọc Schema Động (`context_builder.py`, `prompts.py`)
- **Mục đích:**
  - Kho công cụ có tới hơn 180 tools. Nếu nhồi toàn bộ vào prompt sẽ làm tràn context, tốn token và làm mô hình bị "nhiễu" dẫn đến chọn nhầm.
  - Lọc và trích xuất chỉ những schema liên quan, kèm thời gian hiện tại (`current_time`) và trạng thái thiết bị để LLM có đầy đủ thông tin ra quyết định.

---

### Bước 2: Sinh Lời Gọi Công Cụ Qua LLM Backend (`llm/`)
- **Mục đích:**
  - Tách biệt logic của agent khỏi thư viện inference cụ thể.
  - Hỗ trợ cả **MockBackend** (phục vụ unit test cực nhanh trên máy dev, CI/CD) lẫn **LocalBackend** (kết nối vLLM, mô hình Qwen/Llama chạy trên GPU).

---

### Bước 3: Bóc Tách Phản Hồi (`action_parser.py`)
- **Mục đích:**
  - Các LLM mã nguồn mở thường không trả về JSON thuần khiết mà hay kèm giải thích, bọc trong thẻ markdown ` ```json ` hoặc sinh lỗi cú pháp nhỏ.
  - Bộ parser làm nhiệm vụ "dọn rác", trích xuất chính xác khối JSON chứa lệnh gọi tool (Tool Name & Parameters), ngăn ngừa crash chương trình.

---

### Bước 4: Kiểm Soát Chính Sách & Rào Chắn An Toàn (Policy Guardrails)
- **Mục đích:** Ngăn chặn các rủi ro hệ thống trước khi lệnh kịp chạm vào môi trường:
  1. **`action_safety_policy.py`:** Chặn các hành vi nguy hiểm (ví dụ: tự ý mở cửa nhà khi vắng mặt, xoá dữ liệu nhạy cảm mà chưa xác nhận).
  2. **`missing_info_policy.py`:** Phát hiện khi câu lệnh bị thiếu thông tin cốt lõi (ví dụ: *"hãy đặt báo thức"* mà không nói mấy giờ) $\rightarrow$ chuyển hướng sang câu hỏi tương tác để người dùng cung cấp thêm, không tự suy diễn bừa.
  3. **`out_of_scope_policy.py`:** Phát hiện các yêu cầu nằm ngoài phạm vi nhà thông minh / không có tool hỗ trợ $\rightarrow$ từ chối lịch sự, tránh ảo giác (hallucination).

---

### Bước 5: Thẩm Định Tham Số Chặt Chẽ (`schema_validator.py`)
- **Mục đích:**
  - So khớp tên tool và kiểu dữ liệu của từng tham số với định nghĩa trong Tool Catalog.
  - Nếu thiếu tham số bắt buộc hoặc sai kiểu giá trị, hệ thống sẽ kích hoạt cơ chế tự sửa (tạo phản hồi lỗi nội bộ để agent suy nghĩ lại ở vòng sau).

---

### Bước 6: Điều Phối Thực Thi Qua Gateway (`controller.py`, `shared/tool_gateway.py`)
- **Mục đích:**
  - Thực thi lệnh thông qua **Tool Gateway Contract** — tuyệt đối không sửa trực tiếp file `state.json` của môi trường thi đấu.
  - Hỗ trợ **Multi-step Reasoning (ReAct Loop)**: Đọc thông tin $\rightarrow$ nhận kết quả trả về $\rightarrow$ quyết định hành động kế tiếp cho đến khi hoàn thành mục tiêu ban đầu.

---

## 3. Ý Nghĩa Của Tầng Đánh Giá (`evaluation/`, `tests/`)

- **Không đoán mò:** Toàn bộ chất lượng của P1 được bảo chứng bằng con số cụ thể qua các vòng benchmark trên tập Holdout và Train.
- **Hạn chế suy thoái (Regression Prevention):** Khi tinh chỉnh prompt hoặc cập nhật policy an toàn, bộ test tự động (`pytest P1/tests`) lập tức cảnh báo nếu bất kỳ tính năng cũ nào bị gãy.

---

## 4. P1 Có Huấn Luyện (Train / Fine-tune) Mô Hình Không?

> [!IMPORTANT]
> **Câu trả lời: HOÀN TOÀN KHÔNG.** Trong module `P1` không có code huấn luyện mô hình (không có SFT, LoRA, PEFT hay can thiệp trọng số model).

### Bản chất kiến trúc của P1
- **Tiếp cận theo hướng Agentic & In-Context Engineering (Zero-shot / Few-shot):** P1 sử dụng trực tiếp các mô hình ngôn ngữ mã nguồn mở đã được huấn luyện sẵn chỉ thị (Instruction-tuned Models như `Qwen-2.5-Coder`, `Qwen-2.5-Instruct`, `Llama-3.1`).
- **Nguồn gốc sức mạnh và độ chính xác:** Hiệu năng của P1 đạt được nhờ kết hợp 3 lớp:
  1. **Tối ưu Prompt & Lọc Schema Động:** Cung cấp thông tin tinh gọn, đúng trọng tâm để model hiểu đúng ngữ cảnh.
  2. **Bộ Rào Chắn Chính Sách Bằng Mã Lệnh (Rule-based Guardrails):** Kiểm tra an toàn, bắt thiếu thông tin và validate schema trực tiếp bằng Python trước khi thực thi.
  3. **Vòng lặp Suy luận ReAct (Controller):** Cho phép agent suy nghĩ, gọi tool kiểm tra trước rồi mới thực hiện hành động ghi.

### Chữ "Train" trong P1 có ý nghĩa gì?
Khi bắt gặp thuật ngữ `train` trong folder P1 (ví dụ `benchmark_train_1793...` hoặc `train_environment`):
- Đây là **tập dữ liệu mẫu / môi trường giả lập ban đầu** do Ban tổ chức cung cấp.
- P1 chỉ dùng tập này cho mục đích **Inference Benchmark & Đo lường độ chính xác (Evaluation)**, tuyệt đối không dùng để gradient update / train trọng số.


