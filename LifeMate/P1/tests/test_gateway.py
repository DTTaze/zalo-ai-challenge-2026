import unittest
from typing import Any, Dict, List, Optional
from shared.tool_gateway import ToolGatewayProtocol
from shared.adapters.zaic_tool_gateway import ZAICToolGateway


class FakeEnv:
    """Fake ToolEnv độc lập phục vụ unit testing cho ZAICToolGateway với dependency injection."""
    def __init__(self, initial_hash: str = "a" * 64):
        self.calls: List[Dict[str, Any]] = []
        self._hash = initial_hash
        self.allowed = {"weather.get_forecast", "calendar.list_events", "smart_home.light_set"}
        self.tools = {
            "weather.get_forecast": {"parameters": {"type": "object", "properties": {"date": {"type": "string"}}}},
            "smart_home.light_set": {"parameters": {"type": "object", "properties": {"device_id": {"type": "string"}, "state": {"type": "string"}}}}
        }
        self.should_raise_exception = False

    def call(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if arguments is None:
            arguments = {}

        if self.should_raise_exception:
            raise RuntimeError("Fatal infra error in ToolEnv")

        # Lưu mọi call thực tế vào trace (kể cả fail)
        self.calls.append({"name": name, "arguments": arguments})

        if name not in self.allowed and name not in self.tools:
            return {"ok": False, "error": f"tool '{name}' không có trong catalog"}

        if name == "smart_home.light_set":
            if not isinstance(arguments.get("device_id"), str):
                return {"ok": False, "error": "sai tham số: device_id phải là string"}
            # Mutate state hash
            self._hash = "b" * 64
            return {"ok": True, "device": {"id": arguments["device_id"], "state": arguments.get("state")}}

        if name == "weather.get_forecast":
            return {"ok": True, "forecast": []}

        return {"ok": True}

    def validate(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if arguments is None:
            arguments = {}
        if name not in self.tools:
            return {"ok": False, "error": f"tool '{name}' không có trong catalog"}
        return {"ok": True}

    def get_tool_calls(self) -> List[Dict[str, Any]]:
        return list(self.calls)

    def get_state_hash(self) -> str:
        return self._hash


class TestGatewayUnit(unittest.TestCase):
    def setUp(self):
        self.fake_env = FakeEnv()
        self.gateway = ZAICToolGateway(self.fake_env)

    def test_T01_adapter_satisfies_contract(self):
        """T01: Adapter đáp ứng contract ToolGatewayProtocol qua runtime check."""
        self.assertIsInstance(self.gateway, ToolGatewayProtocol)
        self.assertTrue(callable(getattr(self.gateway, "call_tool", None)))
        self.assertTrue(callable(getattr(self.gateway, "get_tool_calls", None)))
        self.assertTrue(callable(getattr(self.gateway, "get_state_hash", None)))

    def test_T02_call_valid_tool(self):
        """T02: Gọi tool hợp lệ và nhận kết quả thực tế."""
        res = self.gateway.call_tool("weather.get_forecast", {"date": "2026-11-29"})
        self.assertIsInstance(res, dict)
        self.assertTrue(res.get("ok"))
        self.assertIn("forecast", res)

    def test_T03_mapping_tool_name_to_name(self):
        """T03: Mapping tool_name -> name và parameters -> arguments chính xác trong env."""
        self.gateway.call_tool("weather.get_forecast", {"date": "2026-11-29"})
        calls = self.fake_env.get_tool_calls()
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["name"], "weather.get_forecast")
        self.assertEqual(calls[0]["arguments"], {"date": "2026-11-29"})

    def test_T04_unknown_tool_handled(self):
        """T04: Tool name không tồn tại trả về ok=False và vẫn được ghi vào trace thực tế."""
        res = self.gateway.call_tool("nonexistent.tool", {})
        self.assertFalse(res.get("ok"))
        self.assertIn("error", res)
        # Trace vẫn ghi nhận vì lệnh đã thực sự gửi tới env
        calls = self.gateway.get_tool_calls()
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["name"], "nonexistent.tool")

    def test_T05_invalid_arguments_handled(self):
        """T05: Arguments sai schema được xử lý đúng, trả ok=False và ghi nhận vào trace."""
        res = self.gateway.call_tool("smart_home.light_set", {"device_id": 12345})
        self.assertFalse(res.get("ok"))
        self.assertIn("device_id", res.get("error", ""))
        self.assertEqual(len(self.gateway.get_tool_calls()), 1)

    def test_T06_exception_from_env_propagated(self):
        """T06: Exception từ ToolEnv không bị nuốt âm thầm."""
        self.fake_env.should_raise_exception = True
        with self.assertRaises(RuntimeError) as ctx:
            self.gateway.call_tool("weather.get_forecast", {})
        self.assertIn("Fatal infra error", str(ctx.exception))

    def test_T07_ordered_trace_preserved(self):
        """T07: Hai calls giữ đúng thứ tự trong trace."""
        self.gateway.call_tool("weather.get_forecast", {"date": "2026-11-29"})
        self.gateway.call_tool("smart_home.light_set", {"device_id": "light_01", "state": "on"})
        calls = self.gateway.get_tool_calls()
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["name"], "weather.get_forecast")
        self.assertEqual(calls[1]["name"], "smart_home.light_set")

    def test_T08_single_instance_persisted_across_calls(self):
        """T08: Nhiều calls cùng thực thi trên một instance ToolEnv duy nhất."""
        initial_hash = self.gateway.get_state_hash()
        self.gateway.call_tool("smart_home.light_set", {"device_id": "light_01", "state": "on"})
        updated_hash = self.gateway.get_state_hash()
        self.assertNotEqual(initial_hash, updated_hash)
        self.assertEqual(self.gateway.env, self.fake_env)

    def test_T09_state_hash_direct_from_env(self):
        """T09: state_hash lấy trực tiếp từ env.get_state_hash(), không tự sinh."""
        h = self.gateway.get_state_hash()
        self.assertEqual(h, self.fake_env.get_state_hash())

    def test_T10_no_unexecuted_calls_in_trace(self):
        """T10: Không tạo hoặc ghi thêm tool_calls khi chỉ validate."""
        val = self.gateway.validate_tool("weather.get_forecast", {"date": "2026-11-29"})
        self.assertTrue(val.get("ok"))
        self.assertEqual(len(self.gateway.get_tool_calls()), 0)

    def test_T11_no_duplicate_calls(self):
        """T11: Không duplicate calls hoặc tự ý retry side-effect."""
        self.gateway.call_tool("smart_home.light_set", {"device_id": "light_01", "state": "on"})
        self.assertEqual(len(self.gateway.get_tool_calls()), 1)

    def test_input_validation(self):
        """Kiểm tra validation kiểu dữ liệu đầu vào của call_tool."""
        with self.assertRaises(ValueError):
            self.gateway.call_tool("", {})
        with self.assertRaises(TypeError):
            self.gateway.call_tool("weather.get_forecast", "not_a_dict")  # type: ignore


if __name__ == "__main__":
    unittest.main()

