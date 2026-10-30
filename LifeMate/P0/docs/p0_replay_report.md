# Báo cáo Kiểm chứng Replay và State Hash (P0.4 Replay Report)

> **Giai đoạn:** P0.4 — State Hash & Replay Verification  
> **Môi trường thực thi:** Windows, Python 3.12.0  
> **Bộ dữ liệu kiểm định:** `Data/train+public_test`  
> **Ngày thực hiện:** 2026-10-30  
> **Trạng thái:** **ALL REPLAY TESTS PASSED (4/4 tests, 13/13 full suite)**  

---

## 1. Cơ chế Replay và State Hash của Ban tổ chức

Qua phân tích và kiểm thử thực tế từ mã nguồn SDK `zaic_tools.executor` và `zaic_tools.utils`:
1. **Quy trình replay của ban tổ chức:**
   - Ban tổ chức khởi tạo lại một đối tượng `Session` mới từ file `state.json` gốc của mẫu kiểm thử.
   - Lần lượt gọi lại `session.call(name, arguments)` theo đúng thứ tự mảng `tool_calls` trong file nộp bài `submission.jsonl`.
   - Kết thúc quá trình replay, ban tổ chức gọi `session.get_state_hash()` để tính toán $\mathrm{hash}_{\mathrm{replay}}$.
   - Nếu $\mathrm{hash}_{\mathrm{replay}} \neq \mathrm{hash}_{\mathrm{submission}}$, mẫu đó bị chấm **0 điểm** theo luật thi.
2. **Cơ chế API cấp thấp `Executor.replay(sample_id, tool_calls)`:**
   - Trả về `(results, changed)` trong đó `changed` là dictionary trạng thái của các ứng dụng có dữ liệu thay đổi thực sự sau chuỗi lời gọi.

---

## 2. Kết quả kiểm thử chi tiết P0.4 (`tests/test_state_replay.py`)

| Test Name | Mục tiêu kiểm chứng | Số lời gọi (Trace) | Kết quả State Hash | Trạng thái Test |
| :--- | :--- | :---: | :--- | :---: |
| `test_01_single_and_multi_call_replay` | Tái lập chuỗi 5 tool calls đa dạng (đọc thời tiết, đọc lịch, sửa lịch, tìm danh bạ, gửi tin nhắn SMS) trên một `ToolEnv` độc lập mới. | 5 calls | **Original:** `2f5c6242...c4bf`<br/>**Replay:** `2f5c6242...c4bf`<br/>(Trùng khớp 100%) | **PASS** |
| `test_02_executor_replay_api` | Xác minh trực tiếp API `Executor.replay()` của SDK; kiểm tra phát hiện đúng app bị thay đổi dữ liệu (`calendar`). | 1 call | **Session Hash:** `14da6929...f66e`<br/>**Expected Hash:** `14da6929...f66e` | **PASS** |
| `test_03_order_sensitivity_verification` | Xác minh tính nhạy cảm với thứ tự gọi: đảo thứ tự cập nhật sự kiện (`09:00 -> 10:00` so với `10:00 -> 09:00`). | 2 calls mỗi nhánh | **Hash 1 (09h->10h):** `8bb6bba4...1cfb`<br/>**Hash 2 (10h->09h):** `24df61ff...dd6c`<br/>(Hai hash khác nhau hoàn toàn) | **PASS** |
| `test_04_replay_with_invalid_calls_preserves_state` | Replay chuỗi lời gọi có chứa call lỗi schema (`calendar.update_event` với `event_id` sai kiểu). Xác nhận replay không làm sai lệch trạng thái. | 3 calls (1 lỗi, 2 hợp lệ) | **Original:** `14da6929...f66e`<br/>**Replay:** `14da6929...f66e`<br/>(Trùng khớp 100%) | **PASS** |

---

## 3. Command và Log thực tế

**Lệnh chạy kiểm thử đơn lẻ P0.4:**
```bash
python -W ignore::ResourceWarning -X utf8 tests/test_state_replay.py -v
```

**Bằng chứng log thực tế:**
```text
test_01_single_and_multi_call_replay (__main__.TestStateReplay.test_01_single_and_multi_call_replay)
Xác minh replay một chuỗi tool calls hoàn chỉnh: ... ok
test_02_executor_replay_api (__main__.TestStateReplay.test_02_executor_replay_api)
Xác minh cơ chế replay cấp thấp Executor.replay() do chính SDK zaic_tools cung cấp: ... ok
test_03_order_sensitivity_verification (__main__.TestStateReplay.test_03_order_sensitivity_verification)
Xác minh rằng thứ tự thực thi của các thao tác ghi ảnh hưởng trực tiếp đến trạng thái cuối. ... ok
test_04_replay_with_invalid_calls_preserves_state (__main__.TestStateReplay.test_04_replay_with_invalid_calls_preserves_state)
Xác minh rằng các lời gọi không hợp lệ (sai schema) khi được replay ... ok

----------------------------------------------------------------------
Ran 4 tests in 0.380s

OK
```

**Lệnh kiểm tra Regression toàn bộ Test Suite (P0.2, P0.3, P0.4):**
```bash
python -W ignore::ResourceWarning -X utf8 -m unittest discover tests -v
```

**Kết quả:**
```text
Ran 13 tests in 0.368s
OK
```

---

## 4. Các phát hiện kỹ thuật quan trọng trong P0.4

1. **Khả năng tái lập 100% (Determinism):**  
   Với cùng một chuỗi `tool_calls`, việc replay trên `ToolEnv` hoặc `Executor.replay()` luôn tạo ra cùng một `state` và cùng một `state_hash`. Không có yếu tố ngẫu nhiên hay phụ thuộc vào thời gian chạy lại.
2. **Độ nhạy thứ tự (Execution Order Sensitivity):**  
   Đúng như thiết kế của SDK, việc hoán đổi thứ tự các tool ghi đè dữ liệu (mutating tools) sẽ làm thay đổi giá trị thuộc tính cuối cùng của thực thể, dẫn tới sai khác `state_hash`. Do đó, Agent phải duy trì đúng trật tự phụ thuộc logic giữa các tool calls.
3. **Các lời gọi lỗi schema trong Trace:**  
   Khi Agent submit các tool calls có lỗi cú pháp/schema, quá trình replay vẫn chạy tuần tự và ghi nhận lỗi `ok: False`, hoàn toàn không gây corrupt trạng thái bộ nhớ hay làm lệch `state_hash` của các thao tác ghi hợp lệ trước đó.

---

## 5. Đánh giá điều kiện chuyển sang P0.5

- **Đủ điều kiện chuyển sang P0.5 (Negative Tests & Edge Cases):** **CÓ (ĐẠT)**.
- **Căn cứ:**
  1. Đã kiểm chứng trọn vẹn vòng lặp: Thực thi $\rightarrow$ Lấy trace $\rightarrow$ Lấy hash $\rightarrow$ Replay $\rightarrow$ Khớp hash và khớp trạng thái.
  2. Toàn bộ 13 unit tests chạy ổn định, không có bất kỳ regression nào.

