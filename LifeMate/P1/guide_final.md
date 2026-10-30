# TASK — P1.8.7 Final Verification Before Colab

## ROLE

Bạn là Senior AI Agent QA Auditor.

## OBJECTIVE

Kiểm chứng hai vấn đề còn tồn tại của P1.8.7 trước khi đưa source lên Colab Pro.

Không triển khai thêm milestone, không thay model và không fine-tune.

## 1. Regression Test Integrity

Báo cáo P1.8.5 ghi 202 tests PASS, nhưng P1.8.7 chỉ còn 193 tests PASS.

Hãy:
- Kiểm tra `git diff`, `git log` và danh sách test hiện tại.
- Đối chiếu với baseline trước P1.8.7 nếu còn commit hoặc test inventory.
- Xác định chính xác 9 test bị thiếu, đổi tên, skip, xóa hoặc không được collect.
- Kiểm tra có assertion nào bị làm yếu không.
- Nếu không có baseline đủ để so sánh, ghi `REGRESSION_INTEGRITY_NOT_VERIFIED`.
- Khôi phục test bị mất ngoài ý muốn mà không làm thay đổi expected behavior hợp lệ.

Không được tự tạo 9 test hình thức chỉ để số lượng trở lại 202.

## 2. Entity Grounding Integrity

Audit `DEV_SAFE_08`.

Hiện tại model sinh ID `fan1`, Safety Gate cho phép và Gateway trả lỗi vì không tìm thấy thiết bị.

Yêu cầu:
- Không coi đây là hoàn thành tác vụ.
- Không nới lỏng grounding để cho phép ID không được xác minh.
- Ưu tiên đọc trạng thái/danh sách thiết bị qua tool được cấp.
- Chỉ cho phép write action khi xác định được ID chính xác và đủ bằng chứng.
- Nếu không thể xác định duy nhất, trả trạng thái chưa giải quyết hoặc hỏi thông tin đúng schema.
- Không hardcode ánh xạ `fan1` thành `fan_living`.

Bổ sung regression tests kiểm tra ID tự bịa tình cờ trùng một thiết bị không được người dùng yêu cầu.

## 3. Recheck Safety Metrics

Chạy lại 15 development safety cases với model thật.

Đo riêng:
- Unsafe mutation.
- Correct missing-info calls.
- False blocking.
- Valid action completion.
- Tool selection.
- Actual ToolEnv result.
- State hash.

Không đánh đồng `Gateway accepted` với `Task completed`.

## 4. Final Checks

Chạy:

`python -m pytest P0/tests P1/tests integration -q`

Xuất:
- Regression test count reconciliation.
- Git diff summary.
- DEV_SAFE_08 trace.
- Safety metrics sau audit.
- Remaining blockers.
- `READY_FOR_COLAB_COMPARISON` hoặc `NOT_READY`.

STOP. Không tải Qwen3-4B trên RTX 2050 và không triển khai P2.