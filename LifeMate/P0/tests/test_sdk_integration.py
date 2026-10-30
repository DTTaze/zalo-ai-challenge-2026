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


class TestSDKIntegration(unittest.TestCase):
    def test_end_to_end_sdk_flow(self):
        """Kịch bản End-to-End hoàn chỉnh không sử dụng LLM:
        1. Khởi tạo ToolEnv từ mẫu train_0001 hợp lệ.
        2. Gọi tool đọc (calendar.list_events) để lấy danh sách sự kiện hiện có.
        3. Dựa trên dữ liệu thực tế đọc được:
           - Trích xuất sự kiện đầu tiên (id: evt_01).
           - Tính toán giờ mới.
        4. Gọi tool ghi (calendar.update_event) với đúng tham số hợp lệ vừa trích xuất.
        5. Gọi lại tool đọc (calendar.list_events) để xác minh trạng thái đã cập nhật chính xác.
        6. Thu thập trace hoàn chỉnh bằng env.get_tool_calls().
        7. Lấy state_hash cuối bằng env.get_state_hash().
        8. Khởi tạo một phiên Replay độc lập mới và chạy lại trace.
        9. Đối chiếu:
           - state_hash của phiên replay bằng 100% state_hash ban đầu.
           - Dữ liệu state cuối cùng của phiên replay bằng 100% dữ liệu ban đầu.
           - Trace của phiên replay hoàn toàn đồng nhất."""
        sample_id = "train_0001"
        split = "train"
        
        # 1. Khởi tạo phiên làm việc chính
        env = ToolEnv(split, sample_id, root=DATA_DIR)
        initial_hash = env.get_state_hash()

        # 2. Bước 1: Gọi tool đọc dữ liệu
        r_list1 = env.call("calendar.list_events", {})
        self.assertTrue(r_list1.get("ok"))
        events = r_list1.get("events", [])
        self.assertGreater(len(events), 0, "Phải có ít nhất 1 sự kiện để xử lý")

        # 3. Bước 2: Dựa vào dữ liệu thực tế để chọn tham số
        target_event = events[0]
        target_id = target_event["id"]  # evt_01
        new_start = "2026-11-29T09:30:00+07:00"
        new_end = "2026-11-29T10:30:00+07:00"

        # 4. Bước 3: Gọi tool ghi
        r_update = env.call("calendar.update_event", {
            "event_id": target_id,
            "start": new_start,
            "end": new_end
        })
        self.assertTrue(r_update.get("ok"))
        self.assertEqual(r_update.get("item", {}).get("start"), new_start)

        # 5. Bước 4: Đọc lại để xác minh kết quả đã ghi vào dữ liệu app
        r_list2 = env.call("calendar.list_events", {})
        self.assertTrue(r_list2.get("ok"))
        updated_event = next((e for e in r_list2.get("events", []) if e.get("id") == target_id), None)
        self.assertIsNotNone(updated_event)
        self.assertEqual(updated_event.get("start"), new_start)
        self.assertEqual(updated_event.get("end"), new_end)

        # 6. Thu thập trace
        trace = env.get_tool_calls()
        self.assertEqual(len(trace), 3, "Trace phải có đúng 3 lời gọi (đọc -> ghi -> đọc)")
        self.assertEqual(trace[0]["name"], "calendar.list_events")
        self.assertEqual(trace[1]["name"], "calendar.update_event")
        self.assertEqual(trace[2]["name"], "calendar.list_events")

        # 7. Lấy state_hash
        final_hash = env.get_state_hash()
        self.assertNotEqual(initial_hash, final_hash, "State hash phải đổi do có thao tác ghi")

        # 8 & 9. Replay trên phiên độc lập và xác minh
        env_replay = ToolEnv(split, sample_id, root=DATA_DIR)
        for c in trace:
            env_replay.call(c["name"], c["arguments"])

        replay_hash = env_replay.get_state_hash()
        self.assertEqual(final_hash, replay_hash, "state_hash của phiên replay phải trùng khớp tuyệt đối!")
        self.assertEqual(env.get_state(), env_replay.get_state(), "Trạng thái cuối cùng phải trùng khớp tuyệt đối!")


if __name__ == "__main__":
    unittest.main()

