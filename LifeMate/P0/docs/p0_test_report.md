# Báo cáo Kiểm thử P0 (P0 Test Report)

> **Giai đoạn hoàn thành:** P0.1, P0.2 & P0.3  
> **Môi trường thực thi:** Windows, Python 3.12.0  
> **Bộ dữ liệu kiểm định:** `Data/train+public_test`  
> **Ngày cập nhật:** 2026-10-30  
> **Trạng thái chung:** **ALL TESTS PASSED (9/9 tests)**  

---

## 1. Audit kết quả P0.2 & Ghi nhận kỹ thuật

### 1.1. Khắc phục việc truy cập trực tiếp file `state.json`
- **Vấn đề phát hiện:** Trong bản P0.2 ban đầu, hàm `test_05_disk_immutability` dùng `disk_path.read_text()` để đọc trực tiếp file `state.json` từ ổ đĩa nhằm xác nhận file không bị sửa đổi. Theo quy tắc cuộc thi, không được truy cập trực tiếp file trong `<split>_environment/`.
- **Giải pháp khắc phục:** Đã chuẩn hóa lại `test_05_disk_immutability` để hoàn toàn sử dụng API chính thức của SDK:
  - Khởi tạo `env1 = ToolEnv("train", sample_id, root=DATA_DIR)` và ghi nhận hash/state.
  - Thực hiện gọi tool trên `env1`.
  - Khởi tạo một phiên mới `env2 = ToolEnv("train", sample_id, root=DATA_DIR)`.
  - Đối chiếu `env2.get_state_hash() == env1_initial_hash` và `env2.get_state() == env1_initial_state`.
  - Kết quả: Chứng minh tính bất biến trong RAM và phiên mới luôn bắt đầu từ dữ liệu gốc mà không cần mở file trực tiếp.

### 1.2. Ghi nhận `ResourceWarning` từ mã nguồn SDK
Khi khởi tạo `ToolEnv`, Python 3.12 cảnh báo:
```text
ResourceWarning: unclosed file <_io.TextIOWrapper name='...train_tools_catalog.json' mode='r' encoding='utf-8'>
ResourceWarning: unclosed file <_io.TextIOWrapper name='...state.json' mode='r' encoding='utf-8'>
```
- **Nguyên nhân gốc:** Tại file `zaic_tools/__init__.py` dòng 40-41:
  ```python
  catalog = json.load(open(cp, encoding="utf-8")) if cp.is_file() else None
  return Session(question_id, json.load(open(state_path, encoding="utf-8")), catalog)
  ```
  SDK sử dụng `open()` không kèm context manager (`with open(...)`), khiến file handle được thu dọn muộn bởi garbage collector.
- **Xử lý:** Tuân thủ quy định **không tự ý sửa SDK chính thức**, giữ nguyên mã nguồn SDK và ghi nhận cảnh báo này vào tài liệu kỹ thuật.

---

## 2. Kết quả kiểm thử P0.3 — Tool Read / Write / Trace

Đã xây dựng bộ test `tests/test_tool_read_write.py` để kiểm thử chi tiết hành vi thực thi tool trên mẫu `train_0001` (môi trường train được phép):

| Test Case | Mục đích | Kết quả | Phản hồi SDK / Hành vi |
| :--- | :--- | :---: | :--- |
| `test_01_read_tool_preserves_state` | Gọi tool đọc `calendar.list_events` | **PASS** | `ok: True`, trả về danh sách events; `state_hash` và `state` trước và sau khi gọi đồng nhất 100%. |
| `test_02_write_tool_mutates_state` | Gọi tool ghi `calendar.update_event` (sửa giờ `evt_01`) | **PASS** | `ok: True`, `item.id: evt_01`; `state_hash` thay đổi từ ban đầu; `get_state()['calendar']['events']` được cập nhật chính xác giờ mới. |
| `test_03_trace_logging_complete` | Kiểm tra lịch sử gọi (trace) qua `get_tool_calls()` | **PASS** | Ghi nhận đầy đủ, đúng thứ tự tuần tự cả 2 lời gọi (`calendar.list_events` và `calendar.update_event`). |
| `test_04_schema_error_handling` | Gọi sai schema (truyền `event_id: 12345` kiểu số thay vì chuỗi) | **PASS** | `ok: False`, `error: "sai tham số: event_id phải là string"`; `state_hash` không đổi; **lời gọi lỗi vẫn được ghi nhận vào trace** theo đúng quy định nộp bài. |

---

## 3. Command và Log thực tế toàn bộ Test Suite

**Lệnh chạy:**
```bash
python -X utf8 -m unittest discover tests -v
```

**Bằng chứng log thực tế:**
```text
test_01_toolenv_lifecycle_train (test_sdk_smoke.TestSDKSmoke.test_01_toolenv_lifecycle_train)
Kiểm tra khởi tạo ToolEnv trên tập train và vòng đời an toàn. ... ok
test_02_toolenv_lifecycle_public_test (test_sdk_smoke.TestSDKSmoke.test_02_toolenv_lifecycle_public_test)
Kiểm tra khởi tạo ToolEnv trên tập public_test (mẫu đầu tiên là public_0002). ... ok
test_03_safe_read_call (test_sdk_smoke.TestSDKSmoke.test_03_safe_read_call)
Kiểm tra thực thi một tool đọc an toàn: weather.get_forecast. ... ok
test_04_validate_does_not_mutate_calls (test_sdk_smoke.TestSDKSmoke.test_04_validate_does_not_mutate_calls)
Kiểm tra env.validate() kiểm tra schema nhưng không lưu vết vào get_tool_calls(). ... ok
test_05_disk_immutability (test_sdk_smoke.TestSDKSmoke.test_05_disk_immutability)
Xác nhận việc gọi tool trên một ToolEnv không làm thay đổi trạng thái khởi tạo ban đầu của phiên ToolEnv mới (in-memory immutability). ... ok
test_01_read_tool_preserves_state (test_tool_read_write.TestToolReadWrite.test_01_read_tool_preserves_state)
Kiểm tra gọi tool đọc hợp lệ (calendar.list_events): ... ok
test_02_write_tool_mutates_state (test_tool_read_write.TestToolReadWrite.test_02_write_tool_mutates_state)
Kiểm tra gọi tool ghi hợp lệ (calendar.update_event): ... ok
test_03_trace_logging_complete (test_tool_read_write.TestToolReadWrite.test_03_trace_logging_complete)
Kiểm tra tính đầy đủ của lịch sử gọi (trace): ... ok
test_04_schema_error_handling (test_tool_read_write.TestToolReadWrite.test_04_schema_error_handling)
Kiểm tra gọi sai schema (truyền sai kiểu dữ liệu của tham số bắt buộc): ... ok

----------------------------------------------------------------------
Ran 9 tests in 0.033s

OK
```

---

## 4. Kết luận và Đánh giá điều kiện chuyển sang P0.4

- **Đủ điều kiện chuyển sang P0.4 (Replay):** **CÓ (ĐẠT)**.
- **Căn cứ:**
  1. Thao tác tool đọc và ghi diễn ra chính xác theo quy định của SDK.
  2. Sự biến đổi của trạng thái nội bộ và `state_hash` phản ánh đúng bản chất của từng loại tool (tool đọc không đổi hash, tool ghi làm đổi hash, schema error không đổi hash).
  3. Lịch sử trace ghi nhận đầy đủ mọi lời gọi hợp lệ và không hợp lệ, sẵn sàng để tái lập lại trên môi trường replay.
