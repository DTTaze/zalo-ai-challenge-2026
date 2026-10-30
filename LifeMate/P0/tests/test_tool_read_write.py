import io
import json
import sys
import unittest
from pathlib import Path

# Nạp cấu hình từ module shared dùng chung
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

from shared.env_config import DATA_DIR, setup_zaic_sdk
setup_zaic_sdk("train")
from zaic_tools import ToolEnv


class TestToolReadWrite(unittest.TestCase):
    def setUp(self):
        # Mẫu train_0001 có cài đặt calendar, sms, weather, contacts...
        self.sample_id = "train_0001"
        self.split = "train"
        self.env = ToolEnv(self.split, self.sample_id, root=DATA_DIR)

    def test_01_read_tool_preserves_state(self):
        """Kiểm tra gọi tool đọc hợp lệ (calendar.list_events):
        - Kết quả trả về ok: True kèm danh sách sự kiện.
        - Trạng thái và state_hash trước và sau khi đọc hoàn toàn không đổi."""
        hash_before = self.env.get_state_hash()
        state_before = self.env.get_state()

        res = self.env.call("calendar.list_events", {})
        self.assertIsInstance(res, dict)
        self.assertTrue(res.get("ok"), f"calendar.list_events thất bại: {res}")
        self.assertIn("events", res, "Kết quả calendar.list_events phải chứa khóa events")
        self.assertGreater(len(res["events"]), 0, "Mẫu train_0001 phải có sự kiện ban đầu")

        hash_after = self.env.get_state_hash()
        state_after = self.env.get_state()

        self.assertEqual(hash_before, hash_after, "state_hash không được thay đổi sau tool đọc")
        self.assertEqual(state_before, state_after, "state không được thay đổi sau tool đọc")

    def test_02_write_tool_mutates_state(self):
        """Kiểm tra gọi tool ghi hợp lệ (calendar.update_event):
        - Thay đổi giờ bắt đầu và kết thúc của evt_01.
        - Kết quả trả về ok: True.
        - Trạng thái nội bộ thay đổi theo đúng tham số.
        - state_hash sau khi ghi thay đổi so với trước khi ghi."""
        hash_before = self.env.get_state_hash()
        state_before = self.env.get_state()

        new_start = "2026-11-29T09:00:00+07:00"
        new_end = "2026-11-29T10:00:00+07:00"
        res = self.env.call("calendar.update_event", {
            "event_id": "evt_01",
            "start": new_start,
            "end": new_end
        })

        self.assertIsInstance(res, dict)
        self.assertTrue(res.get("ok"), f"calendar.update_event thất bại: {res}")
        self.assertIn("item", res, "Thao tác cập nhật thành công trả về item đã cập nhật")
        self.assertEqual(res["item"].get("id"), "evt_01", "ID của item cập nhật phải là evt_01")

        hash_after = self.env.get_state_hash()
        state_after = self.env.get_state()

        self.assertNotEqual(hash_before, hash_after, "state_hash bắt buộc phải thay đổi sau tool ghi")
        
        # Kiểm tra nội dung trong state qua get_state()
        events_after = state_after.get("calendar", {}).get("events", [])
        evt_01 = next((e for e in events_after if e.get("id") == "evt_01"), None)
        self.assertIsNotNone(evt_01, "Phải tìm thấy evt_01 trong calendar.events")
        self.assertEqual(evt_01.get("start"), new_start, "Giờ bắt đầu trong state phải được cập nhật mới")
        self.assertEqual(evt_01.get("end"), new_end, "Giờ kết thúc trong state phải được cập nhật mới")

    def test_03_trace_logging_complete(self):
        """Kiểm tra tính đầy đủ của lịch sử gọi (trace):
        - Mọi lời gọi (đọc, ghi) phải xuất hiện trong get_tool_calls() theo đúng thứ tự thời gian."""
        self.env.call("calendar.list_events", {})
        self.env.call("calendar.update_event", {
            "event_id": "evt_01",
            "start": "2026-11-29T09:00:00+07:00",
            "end": "2026-11-29T10:00:00+07:00"
        })

        calls = self.env.get_tool_calls()
        self.assertEqual(len(calls), 2, "Trace phải ghi nhận chính xác 2 cuộc gọi")
        self.assertEqual(calls[0]["name"], "calendar.list_events")
        self.assertEqual(calls[0]["arguments"], {})
        self.assertEqual(calls[1]["name"], "calendar.update_event")
        self.assertEqual(calls[1]["arguments"]["event_id"], "evt_01")

    def test_04_schema_error_handling(self):
        """Kiểm tra gọi sai schema (truyền sai kiểu dữ liệu của tham số bắt buộc):
        - env.call trả về ok: False kèm mô tả lỗi.
        - Lời gọi thất bại này VẪN phải được ghi nhận vào trace theo quy định SDK.
        - state_hash không bị biến đổi bởi lời gọi bị từ chối."""
        hash_before = self.env.get_state_hash()

        # event_id phải là string, ở đây cố ý truyền kiểu int: 12345
        res = self.env.call("calendar.update_event", {"event_id": 12345})
        self.assertFalse(res.get("ok"), "Truyền sai kiểu dữ liệu phải trả về ok: False")
        self.assertIn("error", res, "Phản hồi lỗi phải có trường error")
        self.assertIn("event_id", res["error"], "Thông báo lỗi phải chỉ rõ tham số vi phạm")

        hash_after = self.env.get_state_hash()
        self.assertEqual(hash_before, hash_after, "Lời gọi lỗi schema không được làm thay đổi state_hash")

        # Xác nhận call lỗi vẫn xuất hiện trong trace submission
        calls = self.env.get_tool_calls()
        self.assertEqual(len(calls), 1, "Lời gọi bị từ chối vẫn phải lưu vào get_tool_calls()")
        self.assertEqual(calls[0]["name"], "calendar.update_event")
        self.assertEqual(calls[0]["arguments"], {"event_id": 12345})


if __name__ == "__main__":
    unittest.main()
