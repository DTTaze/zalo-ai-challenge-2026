# LifeMate P1.7 — Reliability, Robustness & Determinism Report

## 1. Audit Findings P1.6
- **Git Baseline Status**: `NOT VERIFIED` qua git diff (thư mục gốc không khởi tạo git repository).
- **Phân loại FINISH sớm**: Trong phiên bản P1.6, `controller.py` gán cứng: nếu `tool_calls == 0` khi nhận `FINISH` thì mặc định trả về `OUT_OF_SCOPE`. Điều này làm sai lệch khi tác vụ thuộc phạm vi hỗ trợ (ví dụ "Tắt đèn phòng khách") nhưng model kết thúc sớm mà không hành động.
- **Tình trạng nới lỏng assertion**: Trong `test_agent_loop.py`, `test_T01` đã chấp nhận cả `(SUCCESS, OUT_OF_SCOPE)`. Tại P1.7, chúng tôi đã tách bạch rõ ràng giữa:
  - `SUCCESS`: Hoàn thành tác vụ có bằng chứng.
  - `OUT_OF_SCOPE`: Yêu cầu thực sự không có tool/app hỗ trợ hoặc ngoài thẩm quyền được cấp.
  - `PREMATURE_FINISH`: Model kết thúc sớm khi tác vụ có thể thực hiện.
  - `NEED_INFO`: Gọi `sys.ask_missing_info` hợp lệ.
  - `STOPPED`: Phát hiện lặp hành động không có tiến triển.
- **Context Grounding**: Cải thiện `MissingInfoPolicy.can_ground_from_context` để trích xuất `from_account_id` trong banking từ `user_profile` hoặc `context`, không hỏi thừa những gì đã biết.

## 2. Files Created / Modified
- **Created**:
  - `P1/tests/test_robustness.py`: Bộ kiểm thử 25 test cases bắt buộc (T01 - T25).
  - `integration/test_reliability.py`: Kiểm thử độ tin cậy, determinism và tính toàn vẹn trạng thái với ToolEnv thật của P0.
  - `P1/docs/reliability_report.md`: Báo cáo chi tiết P1.7.
- **Modified**:
  - `P1/config/settings.py`: Bổ sung `safety_margin_seconds` (1.0s), `max_consecutive_duplicates` (2).
  - `P1/agent/controller.py`: Chuyển sang dùng `time.monotonic()`, thêm `safety_margin`, bảo vệ chống lặp vô hạn hành động không đổi (`AgentStatus.STOPPED`), tích hợp `OutOfScopePolicy` để phân biệt `PREMATURE_FINISH` vs `OUT_OF_SCOPE`.
  - `P1/agent/missing_info_policy.py`: Hỗ trợ grounding tài khoản ngân hàng và email từ context/history.
  - `P1/agent/out_of_scope_policy.py`: Mở rộng nhận diện out-of-scope theo domain và danh sách active tools.

## 3. Test Cases Summary (T01 - T25)
Tất cả 25 test cases trong `test_robustness.py` đều **PASS 100%**:
- T01: Dừng khi model lặp cùng CALL vô hạn -> PASS
- T02: Dừng sau retry budget khi validator FAIL liên tiếp -> PASS
- T03: Không retry side effect sau mutation exception -> PASS
- T04: Tool trả `ok=False` không báo SUCCESS giả -> PASS
- T05: FINISH sớm không tự gán `OUT_OF_SCOPE` -> PASS
- T06: Yêu cầu thực sự unsupported trả `OUT_OF_SCOPE` -> PASS
- T07: Missing info đã có trong context không hỏi thừa -> PASS
- T08: Context thiếu thông tin không bịa dữ liệu -> PASS
- T09: Invalid tool name không gửi tới Gateway -> PASS
- T10: Tool result rỗng không crash -> PASS
- T11: Tool result chứa prompt injection không bị nâng cấp thành lệnh -> PASS
- T12: Input vượt context limit được xử lý an toàn -> PASS
- T13: Hết time budget dừng có kiểm soát -> PASS
- T14: LLM backend ném exception báo `INFRA_ERROR` -> PASS
- T15: Hai write actions hợp lệ giống nhau không bị chặn nhầm -> PASS
- T16: Side-effect call lặp ngoài ý muốn bị chặn -> PASS
- T17: Cùng input + initial state chạy 3 lần ra cùng trace/hash -> PASS
- T18: Partial success bảo toàn trace thực tế -> PASS
- T19: Tool schema thay đổi được tuân thủ -> PASS
- T20: Tool ngoài allowed_tools không bao giờ được gọi -> PASS
- T21: Parser error không bị gán thành `OUT_OF_SCOPE` -> PASS
- T22: Timeout lấy state hash trực thực từ Gateway -> PASS
- T23: Infrastructure error dừng ngay, không retry side effect -> PASS
- T24: Response không hợp lệ liên tục không gây treo hệ thống -> PASS
- T25: Bằng chứng audit regression phân định rõ ràng -> PASS

## 4. Repeated-Run Trace & State Hash Comparison
- Chạy kiểm thử repeated-run trên cả Fake Gateway lẫn ZAICToolGateway với ToolEnv thật của P0 (`train_0001`):
  - 3 lần chạy lặp lại độc lập từ cùng snapshot ban đầu.
  - Trạng thái kết thúc: `SUCCESS` đồng nhất.
  - Trace `tool_calls`: Trùng khớp 100% về thứ tự, tên tool và tham số.
  - `state_hash`: Khớp tuyệt đối qua cả 3 lần chạy.

## 5. Timeout & Real LLM Status
- **Timeout Mechanism**: Đã chuyển toàn bộ việc đo lường thời gian sang `time.monotonic()` với safety margin 1.0 giây, đảm bảo luôn ngắt phiên an toàn trước khi vi phạm hard timeout 30s của ban tổ chức.
- **Real LLM Inference Status**: Kiến trúc phân tầng tách rời giữa `LLMBackendProtocol` và `AgentController` cho phép plug-and-play với local LLM (vLLM / Transformers) hoặc MockLLM.

## 6. Regression Testing Summary
- `P1/tests`: **116/116 PASS** (bao gồm 25 unit tests P1.7, 91 tests P1.0-P1.6).
- `integration`: **9/9 PASS** (bao gồm 3 integration tests P1.7, 6 tests P1.0-P1.6).
- `P0/tests`: **21/21 PASS** (100% giữ nguyên vẹn).

## 7. Kết luận
**READY FOR P1.8.**
Toàn bộ tiêu chí nghiệm thu của Task P1.7 đã hoàn tất.

