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
from zaic_tools.executor import Executor


class TestStateReplay(unittest.TestCase):
    def setUp(self):
        self.sample_id = "train_0001"
        self.split = "train"
        self.catalog_path = DATA_DIR / "train" / "train_tools_catalog.json"
        self.env_dir = DATA_DIR / "train" / "train_environment"

    def test_01_single_and_multi_call_replay(self):
        """Xác minh replay một chuỗi tool calls hoàn chỉnh:
        1. Khởi tạo env_original, thực thi nhiều tool calls đọc và ghi.
        2. Lấy trace từ env_original.get_tool_calls() và state_hash cuối.
        3. Khởi tạo một ToolEnv mới độc lập (mô phỏng quá trình chấm thi của BTC).
        4. Replay toàn bộ trace theo đúng thứ tự.
        5. So sánh state_hash và state giữa 2 môi trường: phải trùng khớp 100%."""
        env_original = ToolEnv(self.split, self.sample_id, root=DATA_DIR)
        
        # Chuỗi gọi tuần tự: đọc thời tiết -> đọc lịch -> ghi lịch -> tìm liên hệ -> gửi tin nhắn
        calls_to_execute = [
            ("weather.get_forecast", {"date": "2026-11-29"}),
            ("calendar.list_events", {}),
            ("calendar.update_event", {
                "event_id": "evt_01",
                "start": "2026-11-29T09:00:00+07:00",
                "end": "2026-11-29T10:00:00+07:00"
            }),
            ("contacts.search", {"query": "Lan"}),
            ("sms.send", {"contact_id": "c_lan", "content": "mai mình dời lịch chạy bộ sang 9h nhé"})
        ]

        for name, args in calls_to_execute:
            env_original.call(name, args)

        trace_original = env_original.get_tool_calls()
        hash_original = env_original.get_state_hash()
        state_original = env_original.get_state()

        self.assertEqual(len(trace_original), len(calls_to_execute))

        # Replay trên phiên ToolEnv mới hoàn toàn
        env_replay = ToolEnv(self.split, self.sample_id, root=DATA_DIR)
        for c in trace_original:
            env_replay.call(c["name"], c["arguments"])

        trace_replay = env_replay.get_tool_calls()
        hash_replay = env_replay.get_state_hash()
        state_replay = env_replay.get_state()

        # Kiểm tra tính toàn vẹn tuyệt đối
        self.assertEqual(hash_original, hash_replay, "state_hash sau khi replay phải trùng khớp hoàn toàn!")
        self.assertEqual(state_original, state_replay, "Dữ liệu state giữa hai phiên phải hoàn toàn giống nhau!")
        self.assertEqual(trace_original, trace_replay, "Trace replay không được thêm, bớt hoặc thay đổi bất kỳ lời gọi nào!")

    def test_02_executor_replay_api(self):
        """Xác minh cơ chế replay cấp thấp Executor.replay() do chính SDK zaic_tools cung cấp:
        - Đây là API chính thức được BTC sử dụng để replay bài nộp."""
        executor = Executor(str(self.env_dir), str(self.catalog_path))
        
        # Chạy chuỗi calls trên ToolEnv để sinh submission trace
        env = ToolEnv(self.split, self.sample_id, root=DATA_DIR)
        env.call("calendar.update_event", {
            "event_id": "evt_01",
            "start": "2026-11-29T09:00:00+07:00",
            "end": "2026-11-29T10:00:00+07:00"
        })
        trace = env.get_tool_calls()
        expected_hash = env.get_state_hash()

        # Replay thông qua Executor
        results, changed = executor.replay(self.sample_id, trace)

        self.assertEqual(len(results), 1)
        self.assertTrue(results[0].get("ok"))
        self.assertIn("calendar", changed, "Executor.replay phải phát hiện app calendar bị thay đổi")

        # Kiểm tra phiên session sau replay từ executor
        session = executor.open(self.sample_id)
        for c in trace:
            session.call(c["name"], c["arguments"])
        self.assertEqual(session.get_state_hash(), expected_hash)

    def test_03_order_sensitivity_verification(self):
        """Xác minh rằng thứ tự thực thi của các thao tác ghi ảnh hưởng trực tiếp đến trạng thái cuối.
        Nếu đảo lộn thứ tự lời gọi, hash và trạng thái cuối sẽ khác nhau."""
        # Thứ tự 1: sửa giờ thành 09:00 rồi sửa tiếp thành 10:00
        env1 = ToolEnv(self.split, self.sample_id, root=DATA_DIR)
        env1.call("calendar.update_event", {"event_id": "evt_01", "start": "2026-11-29T09:00:00+07:00"})
        env1.call("calendar.update_event", {"event_id": "evt_01", "start": "2026-11-29T10:00:00+07:00"})
        hash1 = env1.get_state_hash()
        state1 = env1.get_state()

        # Thứ tự 2 (ngược lại): sửa giờ thành 10:00 rồi sửa lại thành 09:00
        env2 = ToolEnv(self.split, self.sample_id, root=DATA_DIR)
        env2.call("calendar.update_event", {"event_id": "evt_01", "start": "2026-11-29T10:00:00+07:00"})
        env2.call("calendar.update_event", {"event_id": "evt_01", "start": "2026-11-29T09:00:00+07:00"})
        hash2 = env2.get_state_hash()
        state2 = env2.get_state()

        self.assertNotEqual(hash1, hash2, "Đổi thứ tự thao tác ghi phải dẫn tới state_hash khác nhau")
        self.assertNotEqual(state1, state2, "Đổi thứ tự thao tác ghi phải dẫn tới state khác nhau")

    def test_04_replay_with_invalid_calls_preserves_state(self):
        """Xác minh rằng các lời gọi không hợp lệ (sai schema) khi được replay
        vẫn được ghi nhận trong trace nhưng không làm thay đổi trạng thái ngoài dự kiến."""
        env_original = ToolEnv(self.split, self.sample_id, root=DATA_DIR)
        # 1 call đọc hợp lệ
        env_original.call("weather.get_forecast", {"date": "2026-11-29"})
        # 1 call lỗi schema
        env_original.call("calendar.update_event", {"event_id": 99999})
        # 1 call ghi hợp lệ
        env_original.call("calendar.update_event", {
            "event_id": "evt_01",
            "start": "2026-11-29T09:00:00+07:00",
            "end": "2026-11-29T10:00:00+07:00"
        })

        trace = env_original.get_tool_calls()
        hash_original = env_original.get_state_hash()
        self.assertEqual(len(trace), 3)

        # Replay trên môi trường mới
        env_replay = ToolEnv(self.split, self.sample_id, root=DATA_DIR)
        for c in trace:
            env_replay.call(c["name"], c["arguments"])

        self.assertEqual(env_replay.get_state_hash(), hash_original)
        self.assertEqual(env_replay.get_state(), env_original.get_state())
        self.assertEqual(env_replay.get_tool_calls(), trace)


if __name__ == "__main__":
    unittest.main()

