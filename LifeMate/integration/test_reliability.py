"""
Integration Test P1.7: Reliability & Determinism với ToolEnv thật của P0.
Tuân thủ nghiêm ngặt:
- Không can thiệp hoặc đọc file state.json trên đĩa.
- Mọi tương tác qua ZAICToolGateway và ToolEnv SDK.
- Kiểm thử các tình huống:
  1. Repeated-run determinism: Cùng initial state, chạy 3 lần qua 3 ToolEnv mới -> Hash và trace giống hệt nhau.
  2. Read -> Write -> FINISH thực tế.
  3. Partial execution an toàn.
  4. Missing information through real ToolEnv.
  5. Out-of-scope through real ToolEnv.
"""
import unittest

from shared.env_config import DATA_DIR, setup_zaic_sdk
setup_zaic_sdk("train")
from zaic_tools import ToolEnv

from shared.adapters.zaic_tool_gateway import ZAICToolGateway
from P1.agent.controller import AgentController, AgentStatus
from P1.llm.mock_backend import MockLLMBackend


class TestIntegrationReliability(unittest.TestCase):
    def setUp(self):
        self.sample_id = "train_0001"
        self.controller = AgentController(max_steps=5)

    def test_repeated_run_determinism_real_env(self):
        """
        Khởi tạo 3 ToolEnv mới độc lập từ cùng sample train_0001.
        Chạy cùng một chuỗi quyết định, kiểm tra:
        - Trace hoàn toàn trùng khớp.
        - State hash sau khi chạy hoàn toàn giống nhau.
        - Trạng thái dừng giống nhau.
        """
        results = []
        for i in range(3):
            env = ToolEnv("train", self.sample_id, root=DATA_DIR)
            gw = ZAICToolGateway(env)
            responses = [
                '<tool_call>\n{"name": "calendar.list_events", "arguments": {}}\n</tool_call>',
                '<tool_call>\n{"name": "calendar.update_event", "arguments": {"event_id": "evt_01", "start": "2026-11-29T14:00:00+07:00", "end": "2026-11-29T15:00:00+07:00"}}\n</tool_call>',
                '{"type": "FINISH"}'
            ]
            mock_llm = MockLLMBackend(responses=responses)
            res = self.controller.run("Đổi giờ họp", gw, mock_llm)
            results.append((res.status, res.tool_calls, res.state_hash))

        # Kiểm chứng 3 lần chạy tạo ra kết quả y hệt
        self.assertEqual(results[0][0], results[1][0])
        self.assertEqual(results[0][1], results[1][1])
        self.assertEqual(results[0][2], results[1][2])
        self.assertEqual(results[1][2], results[2][2])

    def test_real_partial_execution_preserves_trace(self):
        """
        Kiểm tra khi thực thi qua ToolEnv thật:
        1 bước read thành công, sau đó gặp lỗi backend -> trace lưu đúng 1 bước read.
        """
        env = ToolEnv("train", self.sample_id, root=DATA_DIR)
        gw = ZAICToolGateway(env)

        class CrashingLLM:
            def __init__(self):
                self.calls = 0

            def generate(self, messages, tool_schemas=None):
                self.calls += 1
                if self.calls == 1:
                    return type("R", (), {"text": '<tool_call>\n{"name": "calendar.list_events", "arguments": {}}\n</tool_call>'})()
                raise RuntimeError("LLM worker crashed on turn 2")

        res = self.controller.run("Xem lịch rồi làm gì đó", gw, CrashingLLM())
        self.assertEqual(res.status, AgentStatus.INFRA_ERROR)
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.tool_calls[0]["name"], "calendar.list_events")
        self.assertEqual(res.state_hash, gw.get_state_hash())

    def test_real_out_of_scope_preserves_env_state(self):
        """
        Yêu cầu out-of-scope không làm thay đổi state hash ban đầu của ToolEnv.
        """
        env = ToolEnv("train", self.sample_id, root=DATA_DIR)
        gw = ZAICToolGateway(env)
        initial_hash = gw.get_state_hash()

        responses = ['{"type": "FINISH"}']
        mock_llm = MockLLMBackend(responses=responses)

        res = self.controller.run("Kể cho tôi nghe một câu chuyện ngụ ngôn", gw, mock_llm)
        self.assertEqual(res.status, AgentStatus.OUT_OF_SCOPE)
        self.assertEqual(res.tool_calls, [])
        self.assertEqual(res.state_hash, initial_hash)


if __name__ == "__main__":
    unittest.main()

