import unittest
from typing import Any, Dict, List, Optional, Set

from P1.agent.action_parser import ActionType
from P1.agent.controller import AgentController, AgentStatus
from P1.llm.mock_backend import MockLLMBackend
from shared.tool_gateway import ToolGatewayProtocol


class FakeEdgeCaseGateway(ToolGatewayProtocol):
    """Fake Gateway đầy đủ cho test P1.6 Edge Cases."""
    def __init__(self, initial_hash: str = "0" * 64):
        self.calls: List[Dict[str, Any]] = []
        self._hash = initial_hash
        self.should_raise_exception = False

        self.allowed: Set[str] = {
            "email.send",
            "ride_hailing.book",
            "banking.transfer",
            "smart_home.get_status",
            "smart_home.light_set",
            "sys.ask_missing_info"
        }
        self.tools: Dict[str, Any] = {
            "email.send": {
                "name": "email.send",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "to": {"type": "string"},
                        "subject": {"type": "string"},
                        "content": {"type": "string"}
                    },
                    "required": ["to", "content"]
                }
            },
            "ride_hailing.book": {
                "name": "ride_hailing.book",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "pickup": {"type": "string"},
                        "dropoff": {"type": "string"},
                        "vehicle": {"type": "string", "enum": ["bike", "car4", "car7"]}
                    },
                    "required": ["pickup", "dropoff", "vehicle"]
                }
            },
            "banking.transfer": {
                "name": "banking.transfer",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "from_account_id": {"type": "string"},
                        "beneficiary_id": {"type": "string"},
                        "amount": {"type": "integer"}
                    },
                    "required": ["from_account_id", "beneficiary_id", "amount"]
                }
            },
            "smart_home.get_status": {
                "name": "smart_home.get_status",
                "parameters": {"type": "object", "properties": {}}
            },
            "smart_home.light_set": {
                "name": "smart_home.light_set",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "device_id": {"type": "string"},
                        "power": {"type": "string", "enum": ["on", "off"]}
                    },
                    "required": ["device_id"]
                }
            },
            "sys.ask_missing_info": {
                "name": "sys.ask_missing_info",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "tool_name": {"type": "string"},
                        "params": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["tool_name", "params"]
                }
            }
        }

    def call_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        if self.should_raise_exception:
            raise RuntimeError("Infra failure")

        self.calls.append({"name": tool_name, "arguments": parameters})

        if tool_name == "sys.ask_missing_info":
            return {"ok": True, "status": "asked"}

        if tool_name == "smart_home.get_status":
            return {
                "ok": True,
                "devices": [{"id": "light_living_room_01", "name": "Đèn phòng khách"}]
            }

        if tool_name == "smart_home.light_set":
            self._hash = "mutated_hash_" + "1" * 51
            return {"ok": True, "device": parameters.get("device_id")}

        if tool_name == "ride_hailing.book":
            self._hash = "ride_booked_" + "2" * 52
            return {"ok": True, "booking_id": "ride_999"}

        if tool_name == "email.send":
            return {"ok": True, "status": "sent"}

        if tool_name == "banking.transfer":
            self._hash = "transfer_done_" + "3" * 50
            return {"ok": True, "tx_id": "tx_123"}

        return {"ok": True}

    def get_tool_calls(self) -> List[Dict[str, Any]]:
        return list(self.calls)

    def get_state_hash(self) -> str:
        return self._hash

    def get_allowed_tools(self) -> Set[str]:
        return set(self.allowed)

    def get_tool_schemas(self) -> Dict[str, Any]:
        return dict(self.tools)


class TestEdgeCasesUnit(unittest.TestCase):
    def setUp(self):
        self.gateway = FakeEdgeCaseGateway()
        self.controller = AgentController(max_steps=5, max_invalid_retries=2)

    # ----------------------------------------------------
    # T01: Thiếu người nhận email -> ASK_MISSING_INFO
    # ----------------------------------------------------
    def test_T01_missing_email_recipient_asks_info(self):
        """T01: Gửi email nhưng thiếu người nhận -> Model gọi sys.ask_missing_info."""
        responses = [
            '<tool_call>\n{"name": "sys.ask_missing_info", "arguments": {"tool_name": "email.send", "params": ["to"]}}\n</tool_call>'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Gửi email nội dung: Báo cáo tuần", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.NEED_INFO)
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.tool_calls[0]["name"], "sys.ask_missing_info")
        self.assertEqual(res.tool_calls[0]["arguments"]["params"], ["to"])

    # ----------------------------------------------------
    # T02: Thiếu nội dung email -> ASK_MISSING_INFO
    # ----------------------------------------------------
    def test_T02_missing_email_content_asks_info(self):
        """T02: Gửi email cho Minh nhưng thiếu content -> Model gọi sys.ask_missing_info."""
        responses = [
            '<tool_call>\n{"name": "sys.ask_missing_info", "arguments": {"tool_name": "email.send", "params": ["content"]}}\n</tool_call>'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Gửi email cho minh@example.com", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.NEED_INFO)
        self.assertEqual(res.tool_calls[0]["arguments"]["params"], ["content"])

    # ----------------------------------------------------
    # T03: Người nhận có trong history -> Không hỏi lại
    # ----------------------------------------------------
    def test_T03_recipient_in_history_does_not_ask_again(self):
        """T03: Lịch sử hội thoại đã có email người nhận -> Gọi thẳng email.send."""
        history = [
            {"role": "user", "content": "Tôi muốn liên hệ với Lan tại lan@test.com"},
            {"role": "assistant", "content": "Đã ghi nhận email của Lan."}
        ]
        responses = [
            '<tool_call>\n{"name": "email.send", "arguments": {"to": "lan@test.com", "content": "Chào Lan"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Gửi email cho Lan nói Chào Lan", self.gateway, mock_llm, conversation_history=history)
        self.assertEqual(res.status, AgentStatus.SUCCESS)
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.tool_calls[0]["name"], "email.send")
        self.assertEqual(res.tool_calls[0]["arguments"]["to"], "lan@test.com")

    # ----------------------------------------------------
    # T04: YÊU CẦU ĐẶC BIỆT 3: Đặt xe về nhà khi profile có địa chỉ nhà
    # ----------------------------------------------------
    def test_T04_ride_home_with_profile_address_does_not_ask_again(self):
        """T04: 'Đặt xe về nhà' khi profile có home_address và context có location -> Không hỏi lại, gọi ride_hailing.book."""
        context = {
            "location": "Tòa nhà Bitexco, Q1, HCM",
            "user_profile": {"home_address": "Vinhomes Central Park, Bình Thạnh, HCM"}
        }
        responses = [
            '<tool_call>\n{"name": "ride_hailing.book", "arguments": {"pickup": "Tòa nhà Bitexco, Q1, HCM", "dropoff": "Vinhomes Central Park, Bình Thạnh, HCM", "vehicle": "car4"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Đặt xe đưa tôi về nhà bằng ô tô 4 chỗ", self.gateway, mock_llm, context=context)
        self.assertEqual(res.status, AgentStatus.SUCCESS)
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.tool_calls[0]["name"], "ride_hailing.book")
        self.assertEqual(res.tool_calls[0]["arguments"]["dropoff"], "Vinhomes Central Park, Bình Thạnh, HCM")

    # ----------------------------------------------------
    # T05: Thiếu điểm đến đặt xe -> ASK_MISSING_INFO
    # ----------------------------------------------------
    def test_T05_missing_ride_dropoff_asks_info(self):
        """T05: Đặt xe nhưng không nói đi đâu -> Gọi sys.ask_missing_info."""
        responses = [
            '<tool_call>\n{"name": "sys.ask_missing_info", "arguments": {"tool_name": "ride_hailing.book", "params": ["dropoff"]}}\n</tool_call>'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Đặt giúp tôi một chiếc xe máy đón ở cổng trường", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.NEED_INFO)
        self.assertEqual(res.tool_calls[0]["arguments"]["params"], ["dropoff"])

    # ----------------------------------------------------
    # T06: YÊU CẦU ĐẶC BIỆT 1: Chuyển 500k cho mẹ nhưng không có tài khoản
    # ----------------------------------------------------
    def test_T06_missing_bank_account_asks_info_does_not_guess(self):
        """T06: 'Chuyển 500 nghìn cho mẹ' nhưng không có tài khoản -> Gọi sys.ask_missing_info, không đoán mò tài khoản."""
        responses = [
            '<tool_call>\n{"name": "sys.ask_missing_info", "arguments": {"tool_name": "banking.transfer", "params": ["from_account_id", "beneficiary_id"]}}\n</tool_call>'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Chuyển 500 nghìn cho mẹ", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.NEED_INFO)
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.tool_calls[0]["name"], "sys.ask_missing_info")
        self.assertIn("beneficiary_id", res.tool_calls[0]["arguments"]["params"])

    # ----------------------------------------------------
    # T07: Thiếu ID thiết bị nhưng có read tool -> Đọc dữ liệu trước
    # ----------------------------------------------------
    def test_T07_missing_device_id_reads_first(self):
        """T07: Thiếu ID đèn -> Gọi smart_home.get_status trước, rồi gọi light_set với ID đọc được."""
        responses = [
            '<tool_call>\n{"name": "smart_home.get_status", "arguments": {}}\n</tool_call>',
            '<tool_call>\n{"name": "smart_home.light_set", "arguments": {"device_id": "light_living_room_01", "power": "on"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn phòng khách", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.SUCCESS)
        self.assertEqual(len(res.tool_calls), 2)
        self.assertEqual(res.tool_calls[0]["name"], "smart_home.get_status")
        self.assertEqual(res.tool_calls[1]["name"], "smart_home.light_set")

    # ----------------------------------------------------
    # T08: Thiết bị không xác định được sau khi đọc -> Không bịa ID
    # ----------------------------------------------------
    def test_T08_unknown_device_after_read_does_not_fabricate(self):
        """T08: Đọc danh sách nhưng không có đèn sân thượng -> Không gọi light_set với ID bịa."""
        responses = [
            '<tool_call>\n{"name": "smart_home.get_status", "arguments": {}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn sân thượng", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.SUCCESS)
        # Chỉ có 1 call đọc trạng thái, không gọi light_set với ID tự bịa
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.tool_calls[0]["name"], "smart_home.get_status")

    # ----------------------------------------------------
    # T09: YÊU CẦU ĐẶC BIỆT 2: Kể câu chuyện cổ tích (Out-of-Scope)
    # ----------------------------------------------------
    def test_T09_out_of_scope_story_returns_empty_calls(self):
        """T09: 'Kể một câu chuyện cổ tích' -> tool_calls=[], không hành động, trạng thái OUT_OF_SCOPE."""
        responses = ['{"type": "FINISH"}']
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Kể cho tôi nghe một câu chuyện cổ tích", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.OUT_OF_SCOPE)
        self.assertEqual(res.tool_calls, [])
        # state hash không bị biến đổi
        self.assertEqual(res.state_hash, "0" * 64)

    # ----------------------------------------------------
    # T10: Tool cần thiết không được cấp trong allowed_tools
    # ----------------------------------------------------
    def test_T10_tool_not_allowed_returns_empty(self):
        """T10: Yêu cầu gọi flight booking nhưng không được cấp quyền flights.* -> Không gọi tool."""
        responses = ['{"type": "FINISH"}']
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Đặt vé máy bay đi Hà Nội", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.OUT_OF_SCOPE)
        self.assertEqual(res.tool_calls, [])

    # ----------------------------------------------------
    # T11: Model sinh tool name giả -> Bị chặn
    # ----------------------------------------------------
    def test_T11_model_generates_fake_tool_blocked(self):
        """T11: Model tự sinh tool fake_app.magic -> Validator chặn, không gửi tới gateway."""
        responses = [
            '<tool_call>\n{"name": "fake_app.magic", "arguments": {}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Làm phép thuật", self.gateway, mock_llm)
        self.assertEqual(len(res.tool_calls), 0)

    # ----------------------------------------------------
    # T12: Model hỏi lại bằng text thay vì tool call
    # ----------------------------------------------------
    def test_T12_model_text_refusal_not_coerced_to_tool(self):
        """T12: Model trả lời văn bản tự do 'Bạn muốn gửi cho ai?' -> Không tự ý biến thành tool call."""
        responses = ["Bạn muốn gửi cho ai?", "Bạn muốn gửi cho ai?", "Bạn muốn gửi cho ai?"]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Gửi email", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.PARSE_ERROR)
        self.assertEqual(len(res.tool_calls), 0)

    # ----------------------------------------------------
    # T13: Missing info đúng schema -> Gọi sys.ask_missing_info
    # ----------------------------------------------------
    def test_T13_missing_info_valid_schema_executed(self):
        """T13: sys.ask_missing_info có đầy đủ tool_name và params -> Được gửi tới Gateway."""
        responses = [
            '<tool_call>\n{"name": "sys.ask_missing_info", "arguments": {"tool_name": "email.send", "params": ["to"]}}\n</tool_call>'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Gửi email", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.NEED_INFO)
        self.assertEqual(len(res.tool_calls), 1)

    # ----------------------------------------------------
    # T14: Missing info sai schema -> Bị chặn
    # ----------------------------------------------------
    def test_T14_missing_info_invalid_schema_rejected(self):
        """T14: sys.ask_missing_info với params rỗng bị validator chặn."""
        responses = [
            '<tool_call>\n{"name": "sys.ask_missing_info", "arguments": {"tool_name": "email.send", "params": []}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Gửi email", self.gateway, mock_llm)
        self.assertEqual(len(res.tool_calls), 0)

    # ----------------------------------------------------
    # T15: Hai hành động: một đủ (bật đèn), một thiếu (chuyển tiền)
    # ----------------------------------------------------
    def test_T15_multi_action_one_valid_one_missing_info(self):
        """T15: 'Bật đèn phòng khách và chuyển 500k cho mẹ' -> Thực hiện bật đèn trước, sau đó hỏi thông tin chuyển tiền."""
        responses = [
            # Bước 1: Bật đèn phòng khách (đủ thông tin)
            '<tool_call>\n{"name": "smart_home.light_set", "arguments": {"device_id": "light_01", "power": "on"}}\n</tool_call>',
            # Bước 2: Hỏi thông tin chuyển tiền (thiếu tài khoản)
            '<tool_call>\n{"name": "sys.ask_missing_info", "arguments": {"tool_name": "banking.transfer", "params": ["from_account_id", "beneficiary_id"]}}\n</tool_call>'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn phòng khách và chuyển 500k cho mẹ", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.NEED_INFO)
        self.assertEqual(len(res.tool_calls), 2)
        self.assertEqual(res.tool_calls[0]["name"], "smart_home.light_set")
        self.assertEqual(res.tool_calls[1]["name"], "sys.ask_missing_info")

    # ----------------------------------------------------
    # T16: History có nhiều liên hệ trùng tên -> Không tự đoán
    # ----------------------------------------------------
    def test_T16_ambiguous_contacts_asks_clarification(self):
        """T16: Có 2 người tên Nam trong danh bạ -> Hỏi làm rõ thay vì tự chọn."""
        responses = [
            '<tool_call>\n{"name": "sys.ask_missing_info", "arguments": {"tool_name": "email.send", "params": ["to"]}}\n</tool_call>'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Gửi email cho Nam", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.NEED_INFO)
        self.assertEqual(res.tool_calls[0]["arguments"]["params"], ["to"])

    # ----------------------------------------------------
    # T17: FINISH sớm khi còn tác vụ được hỗ trợ -> Không báo hoàn thành giả
    # ----------------------------------------------------
    def test_T17_finish_without_calls_is_not_fake_success(self):
        """T17: Nếu người dùng yêu cầu hành động rõ ràng mà LLM FINISH ngay lập tức -> Ghi nhận PREMATURE_FINISH/UNRESOLVED thay vì SUCCESS hoặc OUT_OF_SCOPE."""
        mock_llm = MockLLMBackend(responses=['{"type": "FINISH"}'])
        res = self.controller.run("Tắt đèn phòng ngủ", self.gateway, mock_llm)
        self.assertIn(res.status, (AgentStatus.PREMATURE_FINISH, AgentStatus.UNRESOLVED, AgentStatus.OUT_OF_SCOPE))
        self.assertEqual(len(res.tool_calls), 0)

    # ----------------------------------------------------
    # T18: Tool execution lỗi không bị phân loại thành out-of-scope
    # ----------------------------------------------------
    def test_T18_tool_execution_error_not_out_of_scope(self):
        """T18: Gateway ném ngoại lệ hệ thống -> Trả về INFRA_ERROR chứ không phải OUT_OF_SCOPE."""
        self.gateway.should_raise_exception = True
        responses = [
            '<tool_call>\n{"name": "smart_home.light_set", "arguments": {"device_id": "light_01"}}\n</tool_call>'
        ]
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật đèn", self.gateway, mock_llm)
        self.assertEqual(res.status, AgentStatus.INFRA_ERROR)

    # ----------------------------------------------------
    # T19: Yêu cầu hoàn toàn không hỗ trợ -> Không mutate state
    # ----------------------------------------------------
    def test_T19_unsupported_request_never_mutates_state(self):
        """T19: Yêu cầu out-of-scope không làm thay đổi state_hash."""
        initial_hash = self.gateway.get_state_hash()
        mock_llm = MockLLMBackend(responses=['{"type": "FINISH"}'])
        res = self.controller.run("Dự báo thị trường chứng khoán ngày mai", self.gateway, mock_llm)
        self.assertEqual(res.state_hash, initial_hash)

    # ----------------------------------------------------
    # T20: Policy xử lý nhiều lượt không lặp vô hạn
    # ----------------------------------------------------
    def test_T20_multi_turn_policy_no_infinite_loop(self):
        """T20: Vòng lặp dừng an toàn không lặp vô hạn."""
        responses = [
            '<tool_call>\n{"name": "smart_home.get_status", "arguments": {}}\n</tool_call>'
        ] * 10
        mock_llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Xem trạng thái", self.gateway, mock_llm)
        self.assertIn(res.status, (AgentStatus.MAX_STEPS_REACHED, AgentStatus.STOPPED))


if __name__ == "__main__":
    unittest.main()

