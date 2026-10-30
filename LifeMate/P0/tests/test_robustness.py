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


class TestRobustness(unittest.TestCase):
    def setUp(self):
        self.sample_id = "train_0001"
        self.split = "train"
        self.env = ToolEnv(self.split, self.sample_id, root=DATA_DIR)

    def test_01_missing_required_parameter(self):
        """1. Kiểm tra thiếu tham số bắt buộc:
        - calendar.update_event yêu cầu tham số bắt buộc event_id.
        - SDK phải trả về ok: False kèm mô tả lỗi thiếu tham số.
        - Trạng thái state_hash không bị thay đổi."""
        hash_before = self.env.get_state_hash()
        res = self.env.call("calendar.update_event", {})
        
        self.assertFalse(res.get("ok"))
        self.assertIn("thiếu tham số bắt buộc", res.get("error", ""))
        self.assertIn("event_id", res.get("error", ""))
        self.assertEqual(self.env.get_state_hash(), hash_before)

    def test_02_wrong_parameter_type(self):
        """2. Kiểm tra sai kiểu dữ liệu:
        - calendar.update_event yêu cầu event_id là string, truyền int: 12345.
        - SDK phải trả về ok: False kèm thông báo lỗi kiểu dữ liệu.
        - Trạng thái state_hash không bị thay đổi."""
        hash_before = self.env.get_state_hash()
        res = self.env.call("calendar.update_event", {"event_id": 12345})
        
        self.assertFalse(res.get("ok"))
        self.assertIn("sai tham số", res.get("error", ""))
        self.assertIn("phải là string", res.get("error", ""))
        self.assertEqual(self.env.get_state_hash(), hash_before)

    def test_03_invalid_enum_value(self):
        """3. Kiểm tra giá trị enum không hợp lệ:
        - smart_home.light_set yêu cầu power thuộc ['on', 'off'], truyền 'maybe'.
        - SDK phải trả về ok: False kèm thông báo lỗi enum.
        - Trạng thái state_hash không bị thay đổi."""
        hash_before = self.env.get_state_hash()
        res = self.env.call("smart_home.light_set", {
            "device_id": "light_living_room",
            "power": "maybe"
        })
        
        self.assertFalse(res.get("ok"))
        self.assertIn("sai tham số", res.get("error", ""))
        self.assertIn("phải là một trong", res.get("error", ""))
        self.assertEqual(self.env.get_state_hash(), hash_before)

    def test_04_unknown_tool(self):
        """4. Kiểm tra gọi tool không tồn tại:
        - non_existent.tool không có trong catalog.
        - SDK phải từ chối an toàn với ok: False, không crash."""
        hash_before = self.env.get_state_hash()
        res = self.env.call("non_existent.tool", {"foo": "bar"})
        
        self.assertFalse(res.get("ok"))
        self.assertIn("không có trong catalog", res.get("error", ""))
        self.assertEqual(self.env.get_state_hash(), hash_before)

    def test_05_non_existent_entity_id(self):
        """5. Kiểm tra ID đối tượng không tồn tại (Schema hợp lệ nhưng dữ liệu không có):
        - calendar.update_event với event_id='evt_non_existent_9999'.
        - SDK xử lý an toàn: ok: True, done: False, message thông báo không tìm thấy.
        - Không phát sinh exception và không làm đổi state_hash."""
        hash_before = self.env.get_state_hash()
        res = self.env.call("calendar.update_event", {
            "event_id": "evt_non_existent_9999",
            "start": "2026-11-29T09:00:00+07:00"
        })
        
        self.assertTrue(res.get("ok"))
        self.assertFalse(res.get("done"))
        self.assertIn("không tìm thấy", res.get("message", ""))
        self.assertEqual(self.env.get_state_hash(), hash_before)

    def test_06_business_logic_write_failure(self):
        """6. Kiểm tra tool ghi thất bại do ràng buộc nghiệp vụ:
        - banking.transfer với số tiền vượt quá số dư tài khoản.
        - SDK xử lý an toàn: ok: True, done: False, message='số dư không đủ'.
        - Không làm thay đổi số dư hoặc state_hash."""
        hash_before = self.env.get_state_hash()
        state_before = self.env.get_state()

        res = self.env.call("banking.transfer", {
            "from_account_id": "acc_01",
            "beneficiary_id": "ben_01",
            "amount": 999999999999
        })
        
        self.assertTrue(res.get("ok"))
        self.assertFalse(res.get("done"))
        self.assertIn("số dư không đủ", res.get("message", ""))
        
        self.assertEqual(self.env.get_state_hash(), hash_before)
        self.assertEqual(self.env.get_state(), state_before)

    def test_07_multiple_independent_sessions(self):
        """7. Kiểm tra thực hiện nhiều mẫu độc lập:
        - Khởi tạo đồng thời 3 phiên ToolEnv cho 3 mẫu khác nhau (train_0001, train_0002, train_0003).
        - Thực thi thay đổi trên mẫu 1 không được gây ảnh hưởng hay rò rỉ sang mẫu 2 và 3."""
        env1 = ToolEnv(self.split, "train_0001", root=DATA_DIR)
        env2 = ToolEnv(self.split, "train_0002", root=DATA_DIR)
        env3 = ToolEnv(self.split, "train_0003", root=DATA_DIR)

        h2_before = env2.get_state_hash()
        h3_before = env3.get_state_hash()

        # Thực hiện thay đổi trạng thái trên env1
        env1.call("calendar.update_event", {
            "event_id": "evt_01",
            "start": "2026-11-29T09:00:00+07:00",
            "end": "2026-11-29T10:00:00+07:00"
        })

        # Mẫu 2 và 3 phải hoàn toàn giữ nguyên trạng thái
        self.assertEqual(env2.get_state_hash(), h2_before)
        self.assertEqual(env3.get_state_hash(), h3_before)
        self.assertEqual(len(env2.get_tool_calls()), 0)
        self.assertEqual(len(env3.get_tool_calls()), 0)


if __name__ == "__main__":
    unittest.main()

