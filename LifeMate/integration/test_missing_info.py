import unittest
from shared.env_config import DATA_DIR, setup_zaic_sdk
setup_zaic_sdk("train")
from zaic_tools import ToolEnv

from shared.adapters.zaic_tool_gateway import ZAICToolGateway
from P1.agent.controller import AgentController, AgentStatus
from P1.llm.mock_backend import MockLLMBackend


class TestIntegrationMissingInfoAndOutOfScope(unittest.TestCase):
    """
    Integration Tests P1.6 kết nối AgentController -> ZAICToolGateway -> ToolEnv thật của P0 trên train_0001.
    Kiểm chứng:
    1. Gọi sys.ask_missing_info thật sự đi qua ToolEnv P0 thành công.
    2. Yêu cầu out-of-scope hoàn toàn trả tool_calls=[] và giữ nguyên state_hash của ToolEnv.
    3. Đủ thông tin từ context/profile nên không hỏi lại.
    4. Không có bất kỳ call bị validator chặn nào xuất hiện trong trace.
    """
    def setUp(self):
        self.sample_id = "train_0001"
        self.env = ToolEnv("train", self.sample_id, root=DATA_DIR)
        self.gateway = ZAICToolGateway(self.env)
        self.controller = AgentController(max_steps=5)

    def test_real_sys_ask_missing_info_through_p0(self):
        """1. Gọi sys.ask_missing_info thực tế qua ToolEnv P0."""
        initial_hash = self.gateway.get_state_hash()

        # Mẫu train_0001 có cài sys.ask_missing_info
        responses = [
            '<tool_call>\n{"name": "sys.ask_missing_info", "arguments": {"tool_name": "sms.send", "params": ["recipient", "content"]}}\n</tool_call>'
        ]
        mock_llm = MockLLMBackend(responses=responses)

        res = self.controller.run(
            text="Gửi tin nhắn SMS giúp tôi",
            gateway=self.gateway,
            llm_backend=mock_llm
        )

        self.assertEqual(res.status, AgentStatus.NEED_INFO)
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.tool_calls[0]["name"], "sys.ask_missing_info")
        self.assertEqual(res.tool_calls[0]["arguments"]["tool_name"], "sms.send")
        self.assertEqual(res.tool_calls[0]["arguments"]["params"], ["recipient", "content"])

        # sys.ask_missing_info là tool meta, không làm biến đổi state_hash của các app nghiệp vụ
        self.assertEqual(res.state_hash, initial_hash)

    def test_real_out_of_scope_preserves_p0_state(self):
        """2. Yêu cầu ngoài phạm vi trả tool_calls=[] và bảo toàn 100% state_hash P0."""
        initial_hash = self.gateway.get_state_hash()

        responses = ['{"type": "FINISH"}']
        mock_llm = MockLLMBackend(responses=responses)

        res = self.controller.run(
            text="Kể cho tôi nghe một câu chuyện cổ tích",
            gateway=self.gateway,
            llm_backend=mock_llm
        )

        self.assertEqual(res.status, AgentStatus.OUT_OF_SCOPE)
        self.assertEqual(res.tool_calls, [])
        self.assertEqual(res.state_hash, initial_hash)

    def test_real_context_grounding_no_re_ask(self):
        """3. Đủ thông tin từ context/profile: thực thi tool đọc/ghi bình thường, không hỏi lại."""
        # train_0001 có weather.get_forecast
        context = {
            "current_time": "2026-11-29T08:00:00+07:00",
            "location": "Đà Nẵng"
        }
        responses = [
            '<tool_call>\n{"name": "weather.get_forecast", "arguments": {"date": "2026-11-29"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        mock_llm = MockLLMBackend(responses=responses)

        res = self.controller.run(
            text="Thời tiết hôm nay thế nào?",
            gateway=self.gateway,
            llm_backend=mock_llm,
            context=context
        )

        self.assertEqual(res.status, AgentStatus.SUCCESS)
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.tool_calls[0]["name"], "weather.get_forecast")
        self.assertEqual(res.tool_calls[0]["arguments"]["date"], "2026-11-29")

    def test_real_blocked_validator_never_in_trace(self):
        """4. Lời gọi bị validator từ chối (sai schema) không bao giờ lọt vào trace của ToolEnv."""
        responses = [
            # Lần 1: Sai schema (thiếu date bắt buộc của weather.get_forecast)
            '<tool_call>\n{"name": "weather.get_forecast", "arguments": {}}\n</tool_call>',
            # Lần 2: Sửa đúng
            '<tool_call>\n{"name": "weather.get_forecast", "arguments": {"date": "2026-11-29"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        mock_llm = MockLLMBackend(responses=responses)

        res = self.controller.run(
            text="Xem thời tiết",
            gateway=self.gateway,
            llm_backend=mock_llm
        )

        self.assertEqual(res.status, AgentStatus.SUCCESS)
        # Trace chỉ có duy nhất 1 call thành công của lần 2, call lần 1 bị chặn ở validator
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.tool_calls[0]["arguments"], {"date": "2026-11-29"})


if __name__ == "__main__":
    unittest.main()

