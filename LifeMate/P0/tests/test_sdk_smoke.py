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
from zaic_tools import ToolEnv, catalog_path


class TestSDKSmoke(unittest.TestCase):
    def test_01_toolenv_lifecycle_train(self):
        """Kiểm tra khởi tạo ToolEnv trên tập train và vòng đời an toàn."""
        sample_id = "train_0001"
        env = ToolEnv("train", sample_id, root=DATA_DIR)
        self.assertIsNotNone(env, "ToolEnv không được là None")
        self.assertEqual(env.sample_id, sample_id, f"sample_id phải là {sample_id}")

        calls = env.get_tool_calls()
        self.assertIsInstance(calls, list, "get_tool_calls() phải trả về list")
        self.assertEqual(len(calls), 0, "Tool calls ban đầu phải rỗng")

        initial_hash = env.get_state_hash()
        self.assertIsInstance(initial_hash, str)
        self.assertEqual(len(initial_hash), 64, "state_hash phải là chuỗi hex SHA256 64 ký tự")

        st = env.get_state()
        self.assertIsInstance(st, dict, "get_state() phải trả về dict")
        self.assertNotIn("_meta", st, "get_state() không được chứa metadata _meta")

    def test_02_toolenv_lifecycle_public_test(self):
        """Kiểm tra khởi tạo ToolEnv trên tập public_test (mẫu đầu tiên là public_0002)."""
        sample_id = "public_0002"
        env = ToolEnv("public_test", sample_id, root=DATA_DIR)
        self.assertEqual(env.sample_id, sample_id)
        calls = env.get_tool_calls()
        self.assertEqual(len(calls), 0)
        h = env.get_state_hash()
        self.assertEqual(len(h), 64)

    def test_03_safe_read_call(self):
        """Kiểm tra thực thi một tool đọc an toàn: weather.get_forecast."""
        sample_id = "train_0001"
        env = ToolEnv("train", sample_id, root=DATA_DIR)
        initial_hash = env.get_state_hash()

        res = env.call("weather.get_forecast", {"date": "2026-11-29"})
        self.assertIsInstance(res, dict, "Kết quả call phải là dict")
        self.assertTrue(res.get("ok"), f"weather.get_forecast thất bại: {res}")

        post_read_hash = env.get_state_hash()
        self.assertEqual(post_read_hash, initial_hash, "Tool đọc an toàn không được làm thay đổi state_hash")

        calls = env.get_tool_calls()
        self.assertEqual(len(calls), 1, "Phải ghi nhận đúng 1 tool call")
        self.assertEqual(calls[0]["name"], "weather.get_forecast")
        self.assertEqual(calls[0]["arguments"], {"date": "2026-11-29"})

    def test_04_validate_does_not_mutate_calls(self):
        """Kiểm tra env.validate() kiểm tra schema nhưng không lưu vết vào get_tool_calls()."""
        sample_id = "train_0001"
        env = ToolEnv("train", sample_id, root=DATA_DIR)

        val_err = env.validate("sms.send", {})
        self.assertFalse(val_err.get("ok"), "sms.send thiếu content phải trả về False")
        self.assertIn("content", val_err.get("error", ""), "Lỗi phải đề cập đến content")

        val_ok = env.validate("contacts.search", {"query": "Lan"})
        self.assertTrue(val_ok.get("ok"), "contacts.search hợp lệ phải trả về True")

        self.assertEqual(len(env.get_tool_calls()), 0, "env.validate() không được ghi nhận vào get_tool_calls()")

    def test_05_disk_immutability(self):
        """Xác nhận việc gọi tool trên một ToolEnv không làm thay đổi trạng thái khởi tạo ban đầu của phiên ToolEnv mới (in-memory immutability).
        Tuân thủ quy định: Không đọc trực tiếp file state.json từ <split>_environment/."""
        sample_id = "train_0001"
        env1 = ToolEnv("train", sample_id, root=DATA_DIR)
        initial_hash = env1.get_state_hash()
        initial_state = env1.get_state()

        # Gọi thao tác trên env1 (kể cả thao tác ghi nếu có)
        env1.call("weather.get_forecast", {"date": "2026-11-29"})

        # Mở một ToolEnv mới trên cùng sample_id qua API hợp lệ
        env2 = ToolEnv("train", sample_id, root=DATA_DIR)
        fresh_hash = env2.get_state_hash()
        fresh_state = env2.get_state()

        self.assertEqual(initial_hash, fresh_hash, "Trạng thái khởi tạo của phiên mới phải hoàn toàn không đổi!")
        self.assertEqual(initial_state, fresh_state, "Dữ liệu trạng thái ban đầu của phiên mới phải hoàn toàn đồng nhất!")


if __name__ == "__main__":
    unittest.main()
