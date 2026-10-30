import json
import os
import sys
from types import ModuleType
import unittest
from unittest.mock import MagicMock, patch

import torch

from P1.llm.local_backend import LocalLLMBackend, LocalLLMConfig
from P1.llm.mock_backend import MockLLMBackend
from P1.llm.protocol import LLMBackendProtocol, LLMResponse


def ensure_mock_transformers():
    """Tạo stub module transformers nếu môi trường chưa cài đặt package này."""
    if "transformers" not in sys.modules:
        m = ModuleType("transformers")
        m.AutoTokenizer = MagicMock()
        m.AutoModelForCausalLM = MagicMock()
        sys.modules["transformers"] = m
    return sys.modules["transformers"]


class TestLLMUnit(unittest.TestCase):
    def setUp(self):
        self.tf_module = ensure_mock_transformers()

    # ==========================================
    # MockLLM Tests: T01 - T06
    # ==========================================

    def test_T01_mock_conforms_to_protocol(self):
        """T01: Mock tuân thủ protocol LLMBackendProtocol."""
        mock = MockLLMBackend()
        self.assertIsInstance(mock, LLMBackendProtocol)
        self.assertTrue(callable(getattr(mock, "generate", None)))

    def test_T02_mock_returns_expected_response(self):
        """T02: Mock trả đúng response đã cấu hình."""
        expected = {"type": "CALL", "name": "smart_home.light_set", "arguments": {"device_id": "light_01"}}
        mock = MockLLMBackend(responses=[expected])
        res = mock.generate(messages=[{"role": "user", "content": "Bật đèn"}])
        self.assertIsInstance(res, LLMResponse)
        parsed = json.loads(res.text)
        self.assertEqual(parsed["type"], "CALL")
        self.assertEqual(parsed["name"], "smart_home.light_set")
        self.assertEqual(parsed["arguments"]["device_id"], "light_01")

    def test_T03_mock_multi_turn_sequence(self):
        """T03: Mock nhiều lượt trả đúng thứ tự FIFO."""
        responses = [
            {"type": "CALL", "name": "smart_home.list_devices", "arguments": {}},
            {"type": "CALL", "name": "smart_home.light_set", "arguments": {"device_id": "light_01", "state": "on"}},
            {"type": "FINISH"}
        ]
        mock = MockLLMBackend(responses=responses)

        r1 = mock.generate(messages=[{"role": "user", "content": "Bật đèn"}])
        self.assertEqual(json.loads(r1.text)["name"], "smart_home.list_devices")

        r2 = mock.generate(messages=[{"role": "tool", "content": "device light_01 found"}])
        self.assertEqual(json.loads(r2.text)["name"], "smart_home.light_set")

        r3 = mock.generate(messages=[{"role": "tool", "content": "ok"}])
        self.assertEqual(json.loads(r3.text)["type"], "FINISH")

    def test_T04_mock_exhaustion_raises_index_error(self):
        """T04: Mock hết response báo lỗi IndexError rõ ràng."""
        mock = MockLLMBackend(responses=["response_1"])
        mock.generate(messages=[])
        with self.assertRaises(IndexError) as ctx:
            mock.generate(messages=[])
        self.assertIn("MockLLMBackend đã hết responses", str(ctx.exception))

    def test_T05_mock_captures_input_messages_and_schemas(self):
        """T05: Mock nhận messages/schemas đầy đủ không làm mất dữ liệu."""
        mock = MockLLMBackend(responses=["ok"])
        msgs = [{"role": "user", "content": "test message"}]
        schemas = [{"name": "tool1", "parameters": {}}]

        mock.generate(messages=msgs, tool_schemas=schemas)
        self.assertEqual(len(mock.call_history), 1)
        logged = mock.call_history[0]
        self.assertEqual(logged["messages"], msgs)
        self.assertEqual(logged["tool_schemas"], schemas)

    def test_T06_mock_deterministic(self):
        """T06: Mock deterministic, kết quả các lần chạy giống hệt nhau."""
        resp = ["first", "second"]
        m1 = MockLLMBackend(responses=resp)
        m2 = MockLLMBackend(responses=resp)

        r1_1 = m1.generate([])
        r2_1 = m2.generate([])
        self.assertEqual(r1_1.text, r2_1.text)

        r1_2 = m1.generate([])
        r2_2 = m2.generate([])
        self.assertEqual(r1_2.text, r2_2.text)

    # ==========================================
    # LocalLLM Tests: T07 - T14
    # ==========================================

    def test_T07_local_backend_config_validation(self):
        """T07: Cấu hình LocalLLMBackend validate đúng."""
        # Kiểm tra vượt context tokens
        with self.assertRaises(ValueError):
            LocalLLMBackend(LocalLLMConfig(max_context_tokens=20000))

        # Kiểm tra tự sửa do_sample nếu truyền nhầm True
        cfg = LocalLLMConfig(do_sample=True)
        backend = LocalLLMBackend(cfg)
        self.assertFalse(backend.config.do_sample)

    def test_T08_missing_checkpoint_fails_without_download(self):
        """T08: Thiếu checkpoint báo FileNotFoundError, không tự download."""
        backend = LocalLLMBackend(LocalLLMConfig(model_path="/non_existent/path/model"))
        with self.assertRaises(FileNotFoundError) as ctx:
            backend.load_model()
        self.assertIn("Không tìm thấy thư mục model cục bộ", str(ctx.exception))

    def test_T09_offline_enforcement_env_vars(self):
        """T09: Thiết lập biến môi trường cấm truy cập network khi nạp local."""
        with patch("pathlib.Path.exists", return_value=True), \
             patch.object(self.tf_module.AutoTokenizer, "from_pretrained") as mock_tok, \
             patch.object(self.tf_module.AutoModelForCausalLM, "from_pretrained") as mock_model:
            backend = LocalLLMBackend(LocalLLMConfig(model_path="dummy/path", device="cpu"))
            backend.load_model()
            self.assertEqual(os.environ.get("HF_HUB_OFFLINE"), "1")
            self.assertEqual(os.environ.get("TRANSFORMERS_OFFLINE"), "1")
            mock_tok.assert_called_once()
            self.assertTrue(mock_tok.call_args[1].get("local_files_only"))

    def test_T10_model_loader_singleton_per_instance(self):
        """T10: Model loader không reload model mỗi lượt generate."""
        with patch("pathlib.Path.exists", return_value=True), \
             patch.object(self.tf_module.AutoTokenizer, "from_pretrained") as mock_tok, \
             patch.object(self.tf_module.AutoModelForCausalLM, "from_pretrained") as mock_model:
            backend = LocalLLMBackend(LocalLLMConfig(model_path="dummy/path", device="cpu"))
            backend.load_model()
            self.assertTrue(backend.is_loaded)
            # Gọi lại lần 2
            backend.load_model()
            # Vẫn chỉ gọi from_pretrained 1 lần
            self.assertEqual(mock_tok.call_count, 1)
            self.assertEqual(mock_model.call_count, 1)

    def test_T11_token_limit_exceeded_raises_error(self):
        """T11: Input vượt quá max_context_tokens ném ra ValueError."""
        with patch("pathlib.Path.exists", return_value=True), \
             patch.object(self.tf_module.AutoTokenizer, "from_pretrained") as mock_tok, \
             patch.object(self.tf_module.AutoModelForCausalLM, "from_pretrained") as mock_model_class:
            tok_instance = MagicMock()
            tok_instance.return_value.input_ids = torch.ones((1, 1000), dtype=torch.long)
            tok_instance.chat_template = None
            mock_tok.return_value = tok_instance

            model_instance = MagicMock()
            model_instance.device = "cpu"
            mock_model_class.return_value = model_instance

            backend = LocalLLMBackend(LocalLLMConfig(model_path="dummy/path", max_context_tokens=500, device="cpu"))
            backend.load_model()

            with self.assertRaises(ValueError) as ctx:
                backend.generate(messages=[{"role": "user", "content": "long text"}])
            self.assertIn("vượt quá giới hạn context", str(ctx.exception))

    def test_T12_generation_settings_deterministic(self):
        """T12: Sinh văn bản với do_sample=False."""
        with patch("pathlib.Path.exists", return_value=True), \
             patch.object(self.tf_module.AutoTokenizer, "from_pretrained") as mock_tok, \
             patch.object(self.tf_module.AutoModelForCausalLM, "from_pretrained") as mock_model_class:
            tok_instance = MagicMock()
            tok_instance.return_value.input_ids = torch.ones((1, 5), dtype=torch.long)
            tok_instance.chat_template = None
            tok_instance.eos_token_id = 2
            tok_instance.decode.return_value = "generated text"
            mock_tok.return_value = tok_instance

            model_instance = MagicMock()
            model_instance.device = "cpu"
            model_instance.generate.return_value = torch.ones((1, 10), dtype=torch.long)
            mock_model_class.return_value = model_instance

            backend = LocalLLMBackend(LocalLLMConfig(model_path="dummy/path", device="cpu"))
            backend.load_model()

            res = backend.generate(messages=[{"role": "user", "content": "hi"}])
            self.assertEqual(res.text, "generated text")
            gen_kwargs = model_instance.generate.call_args[1]
            self.assertFalse(gen_kwargs["do_sample"])

    def test_T13_exception_handling_not_swallowed(self):
        """T13: Exception không bị nuốt âm thầm."""
        backend = LocalLLMBackend(LocalLLMConfig(model_path="dummy/path", device="cpu"))
        with patch.object(backend, "load_model", side_effect=RuntimeError("Device OOM")):
            with self.assertRaises(RuntimeError) as ctx:
                backend.generate(messages=[])
            self.assertIn("Device OOM", str(ctx.exception))

    def test_T14_backend_independence_no_toolenv(self):
        """T14: Backend độc lập hoàn toàn, không import hoặc gọi ToolEnv."""
        import P1.llm.local_backend as lb
        import P1.llm.mock_backend as mb
        import P1.llm.protocol as lp

        for module in [lb, mb, lp]:
            self.assertNotIn("ToolEnv", dir(module))
            self.assertNotIn("zaic_tools", dir(module))
            self.assertNotIn("ToolGatewayProtocol", dir(module))


if __name__ == "__main__":
    unittest.main()
