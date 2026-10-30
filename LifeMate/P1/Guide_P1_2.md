# TASK P1.2 — Implement MockLLM + LocalLLM Backend

## ROLE
Bạn là Senior Python / LLM Engineer, chuyên xây dựng Offline AI Agent bằng Python, Hugging Face Transformers và PyTorch.

## CONTEXT
Project LifeMate đã hoàn thành:

- P0: 21/21 regression tests PASS.
- P1.0: Audit và skeleton PASS.
- P1.1: 12/12 gateway unit tests PASS, 1/1 integration test PASS và 14/14 P1 tests PASS.
- Gateway Adapter đã kết nối được P1 với P0.

## OBJECTIVE
Xây dựng module LLM Backend độc lập để AgentController có thể sử dụng MockLLM hoặc LocalLLM thông qua cùng một interface.

**Chỉ thực hiện P1.2. Không triển khai P1.3 hoặc các bước tiếp theo.**

## 1. Audit trước khi code

Đọc các tài liệu và source hiện tại:

- `LifeMate_Competition_Guide(1).md`
- `LifeMate_P1_AI_Coding_Checklist.md`
- `P1_P0_INTERFACE.md` (tìm đúng đường dẫn hiện tại)
- `P1/config/settings.py`
- `shared/contracts/tool_gateway.py`
- `shared/adapters/zaic_tool_gateway.py`

Kiểm tra các interface sẵn có, không tự tạo lại những thành phần đã tồn tại.

## 2. Tạo LLMBackendProtocol

File: `P1/llm/protocol.py`

Yêu cầu:

- Nhận conversation messages và danh sách tool schemas.
- Trả về phản hồi LLM theo một kiểu dữ liệu thống nhất.
- Hỗ trợ lấy raw output, token usage và thông tin thực thi khi backend cung cấp được.
- Không gọi ToolGateway hoặc ToolEnv.
- Không thực thi tool.
- Không phụ thuộc trực tiếp vào framework LLM cụ thể.

Thiết kế interface để P1.3–P1.5 sử dụng mà không cần sửa backend.

Không triển khai đầy đủ ActionParser ở bước này.

## 3. Tạo MockLLMBackend

File: `P1/llm/mock_backend.py`

Yêu cầu:

- Nhận danh sách phản hồi giả lập được cấu hình trước.
- Mỗi lần gọi trả đúng một phản hồi tiếp theo.
- Hỗ trợ nhiều lượt hội thoại.
- Ghi nhận input messages phục vụ unit test.
- Có xử lý rõ ràng khi hết phản hồi.
- Deterministic, không cần tải model.

Mock phải có thể giả lập phản hồi như:

`{"type":"CALL","name":"smart_home.get_status","arguments":{}}`

và:

`{"type":"FINISH"}`

Đây chỉ là ví dụ định dạng trung gian, không phải schema bắt buộc của ban tổ chức. Nếu đã có contract thống nhất, ưu tiên contract đó.

## 4. Tạo LocalLLMBackend

File: `P1/llm/local_backend.py`

Sử dụng PyTorch và Hugging Face Transformers.

Yêu cầu:

1. Load model và tokenizer từ `model_path` cục bộ.
2. Không tự download checkpoint khi inference.
3. Load model đúng một lần cho mỗi backend instance, không reload ở mỗi lượt sinh.
4. Hỗ trợ CPU và CUDA nếu có.
5. Chọn device bằng cấu hình, không hardcode GPU.
6. Có cấu hình `max_new_tokens`, `max_context_tokens`, `device`, `dtype`.
7. Sử dụng `do_sample=False` để sinh deterministic.
8. Thiết lập random seed cho Python, NumPy, PyTorch.
9. Kiểm tra tổng token đầu vào và token sinh để không vượt context limit 16.384.
10. Trả lỗi rõ ràng nếu thiếu model, thiếu dependency hoặc không đủ tài nguyên.
11. Không tự fallback sang API cloud.
12. Không tự gọi tools từ trong backend.

Ưu tiên đánh giá Qwen3-4B-Instruct-2507 theo checklist, nhưng phải kiểm tra checkpoint, giấy phép và ngày phát hành phù hợp với quy định cuộc thi.

Nếu chưa có model trên máy, vẫn hoàn thiện code backend; đánh dấu inference thật là `NOT VERIFIED`.

## 5. Configuration

Cập nhật `P1/config/settings.py` và `P1/requirements.txt` khi cần.

Cho phép chọn:

- `backend = mock`
- `backend = local`

Cấu hình bằng biến môi trường hoặc config, không hardcode đường dẫn trên máy người phát triển.

Không yêu cầu cài dependency nặng chỉ để chạy MockLLM unit tests.

## 6. Smoke Test

Tạo `P1/scripts/smoke_local_model.py`.

Khi có checkpoint local, chạy một input tiếng Việt và xuất:

- Model ID/path.
- Device và dtype.
- Raw model output.
- Input tokens và output tokens.
- Load time và generation time.
- Peak GPU memory nếu đo được.
- Trạng thái PASS/FAIL.

Không gọi ToolEnv trong smoke test này.

## 7. Unit Tests bắt buộc

Tạo `P1/tests/test_llm.py`.

| ID | Test | Expected |
|---|---|---|
| T01 | Mock tuân thủ protocol | PASS |
| T02 | Mock trả đúng response | PASS |
| T03 | Mock nhiều lượt | Đúng thứ tự |
| T04 | Mock hết response | Lỗi rõ ràng |
| T05 | Mock nhận messages/schemas | Không mất dữ liệu |
| T06 | Mock deterministic | Kết quả lặp lại giống nhau |
| T07 | Local backend config | Validate đúng |
| T08 | Thiếu checkpoint | Không tự download |
| T09 | Offline enforcement | Không truy cập network |
| T10 | Model loader | Không reload mỗi lượt |
| T11 | Giới hạn token | Không vượt context limit |
| T12 | Generation settings | `do_sample=False` |
| T13 | Exception handling | Không nuốt exception |
| T14 | Backend independence | Không import/gọi ToolEnv để suy luận |

Dùng stub hoặc monkeypatch cho các test LocalLLM không cần model thật. Phân biệt rõ mocked test và real-model inference.

## 8. Commands bắt buộc

Chạy từ `D:\Zalo_Code`:

```powershell
python -m pytest P1/tests/test_llm.py -v
python -m pytest P1/tests -v
python -m pytest integration/test_p0_p1.py -v
python -m pytest P0/tests -v
```

Nếu có checkpoint local, chạy thêm:

```powershell
python -m P1.scripts.smoke_local_model
```

Nếu chưa có checkpoint thì đánh dấu `NOT VERIFIED`, không tính là test thực tế đã PASS.

## 9. Acceptance Criteria

- MockLLM và LocalLLM dùng cùng một contract.
- MockLLM unit tests PASS.
- LocalLLM implementation có kiểm thử bằng stub/mock PASS.
- Không cần kết nối Internet khi inference.
- Không thay đổi P0 hoặc Gateway Adapter.
- Toàn bộ 21 regression tests P0 vẫn PASS.
- Toàn bộ tests cũ của P1 vẫn PASS.
- Có tài liệu giải thích cách đổi Mock sang Local.
- Model thật và latency chỉ được báo PASS khi có chứng cứ thực thi.

## 10. Báo cáo cuối

Xuất bảng tổng hợp:

1. Files created/modified.
2. Design decisions.
3. Tests PASS/FAIL/SKIPPED/BLOCKED.
4. Commands và pytest logs thực tế.
5. Model thực đã chạy hay chưa.
6. Rủi ro và giới hạn còn lại.
7. Kết luận `READY FOR P1.3` hoặc `NOT READY`.

**STOP:** Sau P1.2 không tự chuyển sang P1.3. Không triển khai AgentController, PromptBuilder hoặc ActionParser hoàn chỉnh trong bước này.