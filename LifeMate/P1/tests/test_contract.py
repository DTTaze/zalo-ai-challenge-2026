import unittest
from typing import Any, Dict, List
from shared.tool_gateway import ToolGatewayProtocol
from P1.config.settings import settings


class DummyGateway:
    """Mock gateway triển khai đúng ToolGatewayProtocol để kiểm tra contract smoke."""
    def __init__(self):
        self.calls: List[Dict[str, Any]] = []

    def call_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        self.calls.append({"name": tool_name, "arguments": parameters})
        return {"ok": True, "result": "mock_success"}

    def get_tool_calls(self) -> List[Dict[str, Any]]:
        return list(self.calls)

    def get_state_hash(self) -> str:
        return "0" * 64


class TestP1ContractSmoke(unittest.TestCase):
    def test_settings_loaded(self):
        """Kiểm tra settings P1 được load đúng các giá trị mặc định."""
        self.assertEqual(settings.max_context_tokens, 16384)
        self.assertEqual(settings.max_steps, 10)
        self.assertEqual(settings.timeout_seconds, 30.0)
        self.assertTrue(settings.deterministic)

    def test_gateway_protocol_conformance(self):
        """Kiểm tra DummyGateway tuân thủ đúng runtime/type contract ToolGatewayProtocol."""
        gw = DummyGateway()
        self.assertTrue(isinstance(gw, ToolGatewayProtocol))

        # Thử gọi tool qua contract
        res = gw.call_tool("weather.get_forecast", {"date": "2026-11-29"})
        self.assertTrue(res.get("ok"))
        self.assertEqual(len(gw.get_tool_calls()), 1)
        self.assertEqual(len(gw.get_state_hash()), 64)


if __name__ == "__main__":
    unittest.main()

