import unittest
from shared.env_config import DATA_DIR, setup_zaic_sdk
setup_zaic_sdk("train")
from zaic_tools import ToolEnv

from shared.adapters.zaic_tool_gateway import ZAICToolGateway
from P1.agent.controller import AgentController, AgentStatus
from P1.llm.mock_backend import MockLLMBackend


class TestRealIntegrationAgentLoop(unittest.TestCase):
    """
    Integration Test thực tế giữa AgentController -> ZAICToolGateway -> ToolEnv thật của P0 trên sample train_0001.
    Kiểm tra multi-step dependency, trace thực thi và biến đổi state_hash xác định.
    """
    def setUp(self):
        self.sample_id = "train_0001"
        self.env = ToolEnv("train", self.sample_id, root=DATA_DIR)
        self.gateway = ZAICToolGateway(self.env)
        self.controller = AgentController(max_steps=5)

    def test_real_multi_step_read_and_write(self):
        """
        Kiểm chứng chuỗi hành động thực tế:
        1. Đọc danh sách sự kiện (calendar.list_events).
        2. Dựa trên event_id đọc được (evt_01), thực hiện cập nhật thời gian (calendar.update_event).
        3. Kết thúc FINISH.
        Kiểm tra:
        - state_hash biến đổi chính xác và lấy từ env.
        - trace lấy từ Gateway có đúng 2 calls.
        - Exactly one ToolEnv xuyên suốt vòng đời.
        """
        initial_hash = self.gateway.get_state_hash()

        # Giả lập LLM thực hiện read -> write phụ thuộc dữ liệu
        responses = [
            '<tool_call>\n{"name": "calendar.list_events", "arguments": {}}\n</tool_call>',
            '<tool_call>\n{"name": "calendar.update_event", "arguments": {"event_id": "evt_01", "start": "2026-11-29T14:00:00+07:00", "end": "2026-11-29T15:00:00+07:00"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        mock_llm = MockLLMBackend(responses=responses)

        result = self.controller.run(
            text="Đổi giờ họp của sự kiện đầu tiên sang 14h",
            gateway=self.gateway,
            llm_backend=mock_llm
        )

        self.assertEqual(result.status, AgentStatus.SUCCESS)
        self.assertEqual(len(result.tool_calls), 2)
        self.assertEqual(result.tool_calls[0]["name"], "calendar.list_events")
        self.assertEqual(result.tool_calls[1]["name"], "calendar.update_event")
        self.assertEqual(result.tool_calls[1]["arguments"]["event_id"], "evt_01")

        # Kiểm tra hash thay đổi hợp lệ
        self.assertNotEqual(result.state_hash, initial_hash)
        self.assertEqual(result.state_hash, self.gateway.get_state_hash())

        # Định dạng nộp bài (submission) không chứa các trường debug nội bộ
        submission_data = result.to_submission_format()
        self.assertIn("tool_calls", submission_data)
        self.assertIn("state_hash", submission_data)
        self.assertNotIn("status", submission_data)
        self.assertNotIn("steps_taken", submission_data)


if __name__ == "__main__":
    unittest.main()

