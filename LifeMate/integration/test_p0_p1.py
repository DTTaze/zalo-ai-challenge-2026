import unittest
from shared.env_config import DATA_DIR, setup_zaic_sdk
setup_zaic_sdk("train")
from zaic_tools import ToolEnv

from shared.tool_gateway import ToolGatewayProtocol
from shared.adapters.zaic_tool_gateway import ZAICToolGateway


class TestP0P1Integration(unittest.TestCase):
    """
    T12: Integration Test thực tế giữa P1 (ZAICToolGateway) và P0 (ToolEnv của SDK).
    Không dùng fake, kiểm chứng trên mẫu dữ liệu train_0001 thật.
    """
    def setUp(self):
        self.sample_id = "train_0001"
        self.env = ToolEnv("train", self.sample_id, root=DATA_DIR)
        self.gateway = ZAICToolGateway(self.env)

    def test_T12_real_tool_call_through_gateway(self):
        """Kiểm chứng gọi tool thực tế qua gateway tới ToolEnv P0."""
        # Kiểm tra contract
        self.assertIsInstance(self.gateway, ToolGatewayProtocol)

        # 1. Trạng thái ban đầu
        initial_hash = self.gateway.get_state_hash()
        self.assertEqual(len(initial_hash), 64)
        self.assertEqual(len(self.gateway.get_tool_calls()), 0)

        # 2. Gọi tool đọc an toàn: weather.get_forecast
        read_res = self.gateway.call_tool("weather.get_forecast", {"date": "2026-11-29"})
        self.assertTrue(read_res.get("ok"), f"weather.get_forecast failed: {read_res}")
        self.assertIn("forecast", read_res)

        # Hash không đổi sau read tool
        self.assertEqual(self.gateway.get_state_hash(), initial_hash)

        # 3. Gọi tool ghi: calendar.update_event
        write_res = self.gateway.call_tool("calendar.update_event", {
            "event_id": "evt_01",
            "start": "2026-11-29T10:00:00+07:00",
            "end": "2026-11-29T11:00:00+07:00"
        })
        self.assertTrue(write_res.get("ok"), f"calendar.update_event failed: write_res={write_res}")

        # Hash phải thay đổi sau write tool
        post_write_hash = self.gateway.get_state_hash()
        self.assertNotEqual(post_write_hash, initial_hash)

        # 4. Kiểm tra trace thu được từ gateway
        calls = self.gateway.get_tool_calls()
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["name"], "weather.get_forecast")
        self.assertEqual(calls[0]["arguments"], {"date": "2026-11-29"})
        self.assertEqual(calls[1]["name"], "calendar.update_event")
        self.assertEqual(calls[1]["arguments"]["event_id"], "evt_01")

        # 5. Kiểm tra schemas & allowed tools
        allowed = self.gateway.get_allowed_tools()
        self.assertIsInstance(allowed, set)
        self.assertGreater(len(allowed), 0)
        self.assertIn("weather.get_forecast", allowed)


if __name__ == "__main__":
    unittest.main()

