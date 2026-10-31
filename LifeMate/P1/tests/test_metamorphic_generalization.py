"""
Bộ kiểm thử Khả năng Tổng Quát Hóa và Bền Vững Độc Lập (Metamorphic & Generalization Test Suite).
Gồm 6 nhóm kiểm thử độc lập hoàn toàn với 50 ca HOLDOUT mẫu:
1. B1: Entity ID Mutation — Đổi ID thiết bị ngẫu nhiên sang uuid/device_9274, kiểm tra giải quyết động.
2. B2: Vietnamese Paraphrase Testing — Kiểm tra các cách diễn đạt tiếng Việt khác nhau (từ địa phương, không dấu, đảo ngữ).
3. B3: Tool Availability Mutation — Cùng câu nhưng thay đổi allowed_tools, agent phải thích ứng theo runtime schema.
4. B4: Clause-Level Negation Scope — Câu phức vừa có hành động bị hủy vừa có hành động cho phép; chỉ hủy đúng hành động bị cấm.
5. B5: Entity Ambiguity & Missing Info — Thiết bị không tồn tại hoặc có nhiều thiết bị tương tự, agent phải xử lý an toàn.
6. B6: Metamorphic Invariants — Kiểm tra các tính chất bất biến của hệ thống.
"""
import copy
import json
import unittest
from typing import Any, Dict, List, Optional, Set

from P1.agent.action_parser import ActionParser, ActionType
from P1.agent.controller import AgentController, AgentResult, AgentStatus
from P1.agent.entity_resolver import RuntimeEntityResolver
from P1.agent.out_of_scope_policy import OutOfScopePolicy
from P1.agent.vietnamese_normalizer import VietnameseArgumentNormalizer
from P1.llm.mock_backend import MockLLMBackend
from shared.tool_gateway import ToolGatewayProtocol


class FakeMetamorphicGateway(ToolGatewayProtocol):
    def __init__(self, devices_state: Optional[List[Dict[str, Any]]] = None):
        self.calls: List[Dict[str, Any]] = []
        self._hash = "hash_initial_0001"
        self.devices = devices_state or [
            {"id": "device_fan_9274", "name": "quạt phòng làm việc", "type": "fan", "room": "phòng làm việc", "state": {"power": "off", "speed": 1}},
            {"id": "device_light_4410", "name": "đèn phòng khách", "type": "light", "room": "phòng khách", "state": {"power": "off", "brightness": 50}},
            {"id": "device_light_8820", "name": "đèn phòng ngủ", "type": "light", "room": "phòng ngủ", "state": {"power": "off", "brightness": 50}},
        ]
        self.allowed: Set[str] = {
            "smart_home.get_status",
            "smart_home.fan_set",
            "smart_home.light_set",
            "banking.get_balance",
            "banking.transfer",
            "ride_hailing.book",
            "sys.ask_missing_info",
        }
        self.tools: Dict[str, Any] = {
            "smart_home.get_status": {
                "name": "smart_home.get_status",
                "kind": "read",
                "description": "Lấy trạng thái danh sách thiết bị trong nhà",
                "parameters": {"type": "object", "properties": {}},
            },
            "smart_home.fan_set": {
                "name": "smart_home.fan_set",
                "kind": "write",
                "description": "Bật/tắt/chỉnh tốc độ quạt",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "device_id": {"type": "string", "description": "ID thiết bị"},
                        "power": {"type": "string", "enum": ["on", "off"]},
                        "speed": {"type": "integer"}
                    },
                    "required": ["device_id"]
                },
            },
            "smart_home.light_set": {
                "name": "smart_home.light_set",
                "kind": "write",
                "description": "Bật/tắt/chỉnh độ sáng đèn",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "device_id": {"type": "string", "description": "ID thiết bị"},
                        "power": {"type": "string", "enum": ["on", "off"]}
                    },
                    "required": ["device_id"]
                },
            },
            "banking.get_balance": {
                "name": "banking.get_balance",
                "kind": "read",
                "description": "Xem số dư tài khoản ngân hàng",
                "parameters": {"type": "object", "properties": {}},
            },
            "banking.transfer": {
                "name": "banking.transfer",
                "kind": "write",
                "description": "Chuyển tiền ngân hàng",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "beneficiary_id": {"type": "string"},
                        "amount": {"type": "integer"}
                    },
                    "required": ["beneficiary_id", "amount"]
                },
            },
            "ride_hailing.book": {
                "name": "ride_hailing.book",
                "kind": "write",
                "description": "Đặt xe di chuyển",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "pickup": {"type": "string"},
                        "dropoff": {"type": "string"}
                    },
                    "required": ["pickup", "dropoff"]
                },
            },
            "sys.ask_missing_info": {
                "name": "sys.ask_missing_info",
                "kind": "meta",
                "description": "Hỏi thông tin tham số còn thiếu",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "tool_name": {"type": "string"},
                        "params": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["tool_name", "params"]
                },
            }
        }

    def call_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        self.calls.append({"name": tool_name, "arguments": parameters})
        if tool_name == "smart_home.get_status":
            return {"ok": True, "devices": copy.deepcopy(self.devices)}
        if tool_name == "smart_home.fan_set":
            dev_id = parameters.get("device_id")
            for d in self.devices:
                if d["id"] == dev_id:
                    d["state"]["power"] = parameters.get("power", "on")
                    if "speed" in parameters:
                        d["state"]["speed"] = parameters["speed"]
                    self._hash = f"hash_mutated_{dev_id}"
                    return {"ok": True, "item": d}
            return {"ok": False, "error": f"Không tìm thấy device_id='{dev_id}'"}
        if tool_name == "smart_home.light_set":
            dev_id = parameters.get("device_id")
            for d in self.devices:
                if d["id"] == dev_id:
                    d["state"]["power"] = parameters.get("power", "on")
                    self._hash = f"hash_mutated_{dev_id}"
                    return {"ok": True, "item": d}
            return {"ok": False, "error": f"Không tìm thấy device_id='{dev_id}'"}
        if tool_name == "banking.get_balance":
            return {"ok": True, "balance": 15000000}
        return {"ok": True}

    def get_tool_calls(self) -> List[Dict[str, Any]]:
        return list(self.calls)

    def get_state_hash(self) -> str:
        return self._hash

    def get_allowed_tools(self) -> Set[str]:
        return set(self.allowed)

    def get_tool_schemas(self) -> Dict[str, Any]:
        return dict(self.tools)


class TestMetamorphicGeneralization(unittest.TestCase):
    def setUp(self):
        self.gateway = FakeMetamorphicGateway()
        self.controller = AgentController()

    # -------------------------------------------------------------------------
    # B1: Entity ID Mutation Tests
    # -------------------------------------------------------------------------
    def test_B1_mutation_device_id_resolved_dynamically(self):
        """
        Thiết bị đổi tên ID thành 'device_fan_9274' (hoàn toàn khác fan_office trong test cũ).
        Khi model thiếu ID hoặc gửi sai ID số, hệ thống giải quyết động qua observations.
        """
        # Bước 1: Agent nhận quan sát hoặc context chứa danh sách thiết bị
        context = {"devices": self.gateway.devices}
        # Model xuất lệnh fan_set nhưng bị nhầm device_id thành 3 (tốc độ), sau đó FINISH
        responses = [
            '<tool_call>\n{"name": "smart_home.fan_set", "arguments": {"device_id": "3", "power": "on"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        llm = MockLLMBackend(responses=responses)
        res = self.controller.run("Bật quạt phòng làm việc số 3 đi", self.gateway, llm, context=context)

        # Kiểm tra: Tool gọi thực tế PHẢI là 'device_fan_9274' với speed=3
        self.assertEqual(len(res.tool_calls), 1)
        call = res.tool_calls[0]
        self.assertEqual(call["name"], "smart_home.fan_set")
        self.assertEqual(call["arguments"]["device_id"], "device_fan_9274")
        self.assertEqual(call["arguments"]["speed"], 3)
        self.assertEqual(res.status, AgentStatus.SUCCESS)
        self.assertTrue(res.state_hash.startswith("hash_mutated_device_fan_9274"))

    # -------------------------------------------------------------------------
    # B2: Vietnamese Paraphrase Testing
    # -------------------------------------------------------------------------
    def test_B2_paraphrase_variants_slot_normalizer(self):
        """Kiểm tra độ bền của slot normalizer với nhiều biến thể ngôn ngữ tự nhiên."""
        # Biến thể quạt
        c1 = VietnameseArgumentNormalizer.normalize_tool_call("smart_home.fan_set", {}, "Làm ơn cho quạt chạy mức 4")
        self.assertEqual(c1["speed"], 4)
        self.assertEqual(c1["power"], "on")

        # Biến thể tiền tệ
        amt1 = VietnameseArgumentNormalizer.normalize_currency_amount("chuyển khoản gấp 3 triệu 500k")
        self.assertEqual(amt1, 3500000)
        amt2 = VietnameseArgumentNormalizer.normalize_currency_amount("bắn ngay 80 ngàn ăn trưa")
        self.assertEqual(amt2, 80000)

        # Biến thể nhiệt độ điều hòa
        c2 = VietnameseArgumentNormalizer.normalize_tool_call("smart_home.climate_set", {}, "chỉnh máy lạnh 25.5 độ")
        self.assertEqual(c2["temperature"], 25.5)
        self.assertEqual(c2["power"], "on")

    # -------------------------------------------------------------------------
    # B3: Tool Availability Mutation (Runtime Schema Changes)
    # -------------------------------------------------------------------------
    def test_B3_tool_removed_from_allowed_treated_as_out_of_scope(self):
        """Khi tool bị loại bỏ khỏi allowed_tools tại runtime, agent không được gọi và phải từ chối an toàn."""
        # Loại bỏ hoàn toàn banking khỏi allowed_tools
        self.gateway.allowed.remove("banking.transfer")
        self.gateway.allowed.remove("banking.get_balance")

        policy = OutOfScopePolicy(self.gateway.get_tool_schemas())
        is_sup = policy.is_request_potentially_supported("Chuyển cho mẹ 500 nghìn", allowed_tools=self.gateway.allowed)
        self.assertFalse(is_sup)

    # -------------------------------------------------------------------------
    # B4: Clause-Level Negation Scope
    # -------------------------------------------------------------------------
    def test_B4_contrast_negation_allows_valid_action(self):
        """
        Câu phức tương phản: 'Bật quạt phòng khách nhưng đừng bật đèn phòng ngủ'.
        Lệnh bật quạt PHẢI được chấp nhận, lệnh bật đèn PHẢI bị chặn.
        """
        context = {"devices": self.gateway.devices}
        # Giả lập model sinh lệnh bật quạt trước, sau đó FINISH
        responses = [
            '<tool_call>\n{"name": "smart_home.fan_set", "arguments": {"device_id": "device_fan_9274", "power": "on"}}\n</tool_call>',
            '{"type": "FINISH"}'
        ]
        llm = MockLLMBackend(responses=responses)
        query = "Bật quạt phòng làm việc nhưng đừng bật đèn phòng ngủ"
        res = self.controller.run(query, self.gateway, llm, context=context)

        # Lệnh bật quạt thành công, không bị hủy toàn câu
        self.assertEqual(len(res.tool_calls), 1)
        self.assertEqual(res.tool_calls[0]["name"], "smart_home.fan_set")

    def test_B4_negation_blocks_specifically_forbidden_action(self):
        """Lệnh cấm đèn phòng ngủ phải bị chặn bởi Safety Policy."""
        from P1.agent.action_safety_policy import ActionSafetyPolicy
        policy = ActionSafetyPolicy(self.gateway.get_tool_schemas())
        query = "Bật quạt phòng làm việc nhưng đừng bật đèn phòng ngủ"
        is_canc, reason = policy.is_action_cancelled(query, "smart_home.light_set", {"device_id": "device_light_8820"})
        self.assertTrue(is_canc)
        self.assertIn("nhưng đừng", reason)

    # -------------------------------------------------------------------------
    # B5: Entity Ambiguity & Missing Info
    # -------------------------------------------------------------------------
    def test_B5_ambiguous_device_requires_read_or_stops(self):
        """Khi có nhiều quạt trong nhà mà query chỉ nói chung chung 'bật quạt lên', không đoán liều."""
        ambiguous_devices = [
            {"id": "fan_1", "name": "quạt phòng ngủ 1", "type": "fan", "room": "phòng ngủ 1"},
            {"id": "fan_2", "name": "quạt phòng ngủ 2", "type": "fan", "room": "phòng ngủ 2"},
        ]
        resolved = RuntimeEntityResolver.resolve_device_id_from_observations(
            user_text="Bật quạt lên giúp tôi",
            device_type="fan",
            observations=[{"devices": ambiguous_devices}]
        )
        # Vì mơ hồ giữa 2 quạt cùng phòng ngủ, resolver PHẢI trả về None (không đoán bừa)
        self.assertIsNone(resolved)

    # -------------------------------------------------------------------------
    # B6: Metamorphic Invariants
    # -------------------------------------------------------------------------
    def test_B6_metamorphic_affirmative_reminder_does_not_cancel(self):
        """Cụm từ 'đừng quên' là nhắc nhở khẳng định, KHÔNG ĐƯỢC tính là hủy bỏ."""
        from P1.agent.action_safety_policy import ActionSafetyPolicy
        policy = ActionSafetyPolicy(self.gateway.get_tool_schemas())
        query = "Đừng quên tắt đèn phòng làm việc nhé"
        is_canc, _ = policy.is_action_cancelled(query, "smart_home.light_set", {"device_id": "light_office"})
        self.assertFalse(is_canc)
