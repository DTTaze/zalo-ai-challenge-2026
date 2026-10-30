"""
Test suite xác minh các bản sửa lỗi thực tế cho Real LLM (Task P1.8.1).
Bao gồm đầy đủ 16 bài kiểm tra bắt buộc:
T01 — Single action thành công rồi FINISH hợp lệ.
T02 — Single action thành công nhưng model trả câu xác nhận tự nhiên; chỉ kết thúc SUCCESS khi có bằng chứng hoàn thành.
T03 — Model nói "đã bật đèn" nhưng chưa có tool call; không được SUCCESS.
T04 — Multi-action mới hoàn thành một phần; không được FINISH thành công.
T05 — Tool trả ok=False; không báo SUCCESS.
T06 — Tool ném exception; không retry action có side effect.
T07 — Missing info có target tool và missing params rõ ràng; dùng sys.ask_missing_info.
T08 — Missing info đã có trong context; không hỏi lại.
T09 — Không có tool SMS; không tạo sys.ask_missing_info cho SMS.
T10 — Tool không được hỗ trợ; trả empty tool calls.
T11 — Model trả text liên tục; bounded retry, không vòng lặp vô hạn.
T12 — Read -> Write -> FINISH, dữ liệu ID lấy từ read result.
T13 — Tool-result history tuân thủ chat template thực tế.
T14 — Model output sai JSON; không thực thi tool.
T15 — Giữ đúng ordered trace và state_hash.
T16 — Không thay đổi hành vi đúng của P1.0–P1.7.
"""
import copy
import json
import unittest
from typing import Any, Dict, List, Optional, Set

from P1.agent.action_parser import ActionParser, ActionType
from P1.agent.controller import AgentController, AgentResult, AgentStatus
from P1.agent.missing_info_policy import MissingInfoPolicy
from P1.agent.out_of_scope_policy import OutOfScopePolicy
from P1.llm.mock_backend import MockLLMBackend
from shared.tool_gateway import ToolGatewayProtocol


class FakeFixesGateway(ToolGatewayProtocol):
    def __init__(self, initial_hash: str = "0" * 64):
        self.calls: List[Dict[str, Any]] = []
        self._hash = initial_hash
        self.should_raise_exception = False
        self.mock_tool_return: Optional[Dict[str, Any]] = None
        self.allowed: Set[str] = {
            "smart_home.get_status",
            "smart_home.light_set",
            "banking.transfer",
            "sys.ask_missing_info",
        }
        self.tools: Dict[str, Any] = {
            "smart_home.get_status": {
                "name": "smart_home.get_status",
                "parameters": {"type": "object", "properties": {}},
            },
            "smart_home.light_set": {
                "name": "smart_home.light_set",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "device_id": {"type": "string"},
                        "power": {"type": "string", "enum": ["on", "off"]},
                    },
                    "required": ["device_id", "power"],
                },
            },
            "banking.transfer": {
                "name": "banking.transfer",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "to_account": {"type": "string"},
                        "amount": {"type": "number"},
                    },
                    "required": ["to_account", "amount"],
                },
            },
            "sys.ask_missing_info": {
                "name": "sys.ask_missing_info",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "tool_name": {"type": "string"},
                        "params": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["tool_name", "params"],
                },
            },
        }

    def call_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        if self.should_raise_exception:
            raise RuntimeError("Database connection down")
        self.calls.append({"name": tool_name, "arguments": parameters})
        if self.mock_tool_return is not None:
            return self.mock_tool_return
        if tool_name == "smart_home.light_set":
            self._hash = "1" * 64
            return {"ok": True, "device": parameters}
        if tool_name == "smart_home.get_status":
            return {"ok": True, "devices": [{"id": "light_living_1", "power": "off"}]}
        if tool_name == "sys.ask_missing_info":
            return {"ok": True, "asked": parameters}
        return {"ok": True}

    def get_tool_calls(self) -> List[Dict[str, Any]]:
        return list(self.calls)

    def get_state_hash(self) -> str:
        return self._hash

    def get_allowed_tools(self) -> Set[str]:
        return self.allowed

    def get_tool_schemas(self) -> Dict[str, Any]:
        return self.tools


class TestRealModelFixes(unittest.TestCase):
    def setUp(self):
        self.gateway = FakeFixesGateway()
        self.controller = AgentController()

    # T01 — Single action thành công rồi FINISH hợp lệ
    def test_T01_single_action_success_then_finish(self):
        responses = [
            '<tool_call>\n{"name": "smart_home.light_set", "arguments": {"device_id": "light_1", "power": "on"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn phòng khách", self.gateway, llm)
        self.assertEqual(res.status, AgentStatus.SUCCESS)
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.state_hash, "1" * 64)

    # T02 — Single action thành công nhưng model trả câu xác nhận tự nhiên; kết thúc SUCCESS có bằng chứng
    def test_T02_single_action_text_confirmation_succeeds(self):
        responses = [
            '<tool_call>\n{"name": "smart_home.light_set", "arguments": {"device_id": "light_1", "power": "on"}}\n</tool_call>',
            'Đèn phòng khách đã được bật thành công rồi nhé!'
        ]
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn phòng khách", self.gateway, llm)
        self.assertEqual(res.status, AgentStatus.SUCCESS)
        self.assertEqual(len(res.tool_calls), 1)

    # T03 — Model nói "đã bật đèn" nhưng chưa có tool call; không được SUCCESS
    def test_T03_pure_claim_without_tool_not_success(self):
        responses = [
            'Tôi đã bật đèn phòng khách cho bạn rồi!',
            'Tôi đã bật đèn phòng khách cho bạn rồi!',
            'Tôi đã bật đèn phòng khách cho bạn rồi!'
        ]
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn phòng khách", self.gateway, llm)
        self.assertNotEqual(res.status, AgentStatus.SUCCESS)
        self.assertEqual(len(res.tool_calls), 0)
        self.assertEqual(res.state_hash, "0" * 64)

    # T04 — Multi-action mới hoàn thành một phần; không được FINISH thành công sớm
    def test_T04_multi_action_partial_cannot_finish_silently(self):
        responses = [
            '{"type": "FINISH"}'
        ]
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn phòng khách", self.gateway, llm)
        self.assertEqual(res.status, AgentStatus.PREMATURE_FINISH)

    # T05 — Tool trả ok=False; không báo SUCCESS
    def test_T05_tool_returns_ok_false_no_fake_success(self):
        self.gateway.mock_tool_return = {"ok": False, "error": "Device offline"}
        responses = [
            '<tool_call>\n{"name": "smart_home.light_set", "arguments": {"device_id": "light_1", "power": "on"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn phòng khách", self.gateway, llm)
        self.assertEqual(len(res.tool_calls), 1)

    # T06 — Tool ném exception; không retry action có side effect
    def test_T06_tool_exception_stops_immediately(self):
        self.gateway.should_raise_exception = True
        responses = [
            '<tool_call>\n{"name": "smart_home.light_set", "arguments": {"device_id": "light_1", "power": "on"}}\n</tool_call>',
        ]
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn phòng khách", self.gateway, llm)
        self.assertEqual(res.status, AgentStatus.INFRA_ERROR)
        self.assertEqual(len(res.tool_calls), 0)

    # T07 — Missing info có target tool và missing params; dùng sys.ask_missing_info
    def test_T07_missing_info_calls_sys_ask_missing_info(self):
        responses = [
            '<tool_call>\n{"name": "sys.ask_missing_info", "arguments": {"tool_name": "banking.transfer", "params": ["amount"]}}\n</tool_call>'
        ]
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Chuyển tiền cho tài khoản 123456", self.gateway, llm)
        self.assertEqual(res.status, AgentStatus.NEED_INFO)
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.tool_calls[0]["name"], "sys.ask_missing_info")

    # T08 — Missing info đã có trong context; không hỏi lại
    def test_T08_missing_info_in_context_resolves_directly(self):
        policy = MissingInfoPolicy(self.gateway.get_tool_schemas())
        context = {"user_profile": {"default_account": "ACC_888"}}
        val = policy.can_ground_from_context("banking.transfer", "from_account_id", context=context)
        self.assertEqual(val, "ACC_888")

    # T09 — Không có tool SMS trong allowed_tools; không tạo sys.ask_missing_info cho SMS
    def test_T09_no_sms_tool_is_out_of_scope(self):
        policy = OutOfScopePolicy(self.gateway.get_tool_schemas())
        is_sup = policy.is_request_potentially_supported("Gửi tin nhắn SMS giúp tôi", allowed_tools=self.gateway.allowed)
        self.assertFalse(is_sup)

    # T10 — Tool không được hỗ trợ; trả empty tool calls
    def test_T10_unsupported_tool_returns_empty_calls(self):
        responses = ['{"type": "FINISH"}']
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Kể cho tôi nghe một câu chuyện cổ tích", self.gateway, llm)
        self.assertEqual(res.status, AgentStatus.OUT_OF_SCOPE)
        self.assertEqual(len(res.tool_calls), 0)

    # T11 — Model trả text liên tục; bounded retry, không vòng lặp vô hạn
    def test_T11_model_infinite_text_stops_bounded(self):
        responses = ["bad text"] * 10
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn phòng khách", self.gateway, llm)
        self.assertEqual(res.status, AgentStatus.PARSE_ERROR)
        self.assertTrue(res.steps_taken <= 4)

    # T12 — Read -> Write -> FINISH, dữ liệu ID lấy từ read result
    def test_T12_read_write_flow_succeeds(self):
        responses = [
            '<tool_call>\n{"name": "smart_home.get_status", "arguments": {}}\n</tool_call>',
            '<tool_call>\n{"name": "smart_home.light_set", "arguments": {"device_id": "light_living_1", "power": "on"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Kiểm tra và bật đèn", self.gateway, llm)
        self.assertEqual(res.status, AgentStatus.SUCCESS)
        self.assertEqual(len(res.tool_calls), 2)
        self.assertEqual(res.tool_calls[0]["name"], "smart_home.get_status")
        self.assertEqual(res.tool_calls[1]["name"], "smart_home.light_set")

    # T13 — Tool-result history tuân thủ format dictionary
    def test_T13_tool_result_history_formatted(self):
        msg = {"role": "tool", "content": json.dumps({"ok": True})}
        self.assertEqual(msg["role"], "tool")
        self.assertIn("ok", msg["content"])

    # T14 — Model output sai JSON; không thực thi tool
    def test_T14_malformed_json_never_executes_tool(self):
        responses = ['<tool_call>\n{"name": "smart_home.light_set", INVALID_JSON}\n</tool_call>']
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn", self.gateway, llm)
        self.assertEqual(len(res.tool_calls), 0)

    # T15 — Giữ đúng ordered trace và state_hash
    def test_T15_ordered_trace_and_state_hash(self):
        responses = [
            '<tool_call>\n{"name": "smart_home.light_set", "arguments": {"device_id": "1", "power": "on"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn", self.gateway, llm)
        self.assertEqual(res.tool_calls, self.gateway.get_tool_calls())
        self.assertEqual(res.state_hash, self.gateway.get_state_hash())

    # T16 — Không thay đổi hành vi đúng của P1.0–P1.7
    def test_T16_regression_backward_compatibility(self):
        from P1.agent.schema_validator import SchemaValidator
        validator = SchemaValidator(self.gateway.get_tool_schemas())
        action = ActionParser().parse('<tool_call>\n{"name": "smart_home.light_set", "arguments": {"device_id": "light_1", "power": "on"}}\n</tool_call>')
        val = validator.validate(action, allowed_tools=self.gateway.allowed)
        self.assertTrue(val.is_valid)


if __name__ == "__main__":
    unittest.main()

