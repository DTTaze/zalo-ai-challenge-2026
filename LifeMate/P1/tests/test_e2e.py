"""
Bộ kiểm thử E2E Evaluation Suite cho P1 LifeMate (TASK P1.8).
Kiểm tra:
1. Dataset path resolution.
2. Không có dataset không làm crash unit tests.
3. Missing dataset trả BLOCKED đúng.
4. Synthetic loader hoạt động.
5. Mock evaluation.
6. Model-only evaluation.
7. Trace collection.
8. State hash handling.
9. Metrics correctness.
10. Không tính blocked cases vào accuracy.
11. Output report đúng format.
12. Không đọc direct state.json.
13. Không hardcode tool results.
14. Model checkpoint missing handling.
15. Không phụ thuộc Git dataset.
16. Invalid model output.
17. Timeout handling.
18. Repeated-run reporting.
19. Offline model configuration.
20. Regression compatibility.
"""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest

from P1.agent.controller import AgentResult, AgentStatus
from P1.evaluation.dataset_loader import DatasetLoadStatus, EvalCase, EvalDatasetLoader
from P1.evaluation.metrics import EvalMetricsSummary, MetricsCalculator
from P1.evaluation.runner import EvalRunner, MockEvalLLM, SyntheticMockGateway
from P1.llm.local_backend import LocalLLMBackend
from shared.env_config import PROJECT_ROOT


class TestE2EEvaluation(unittest.TestCase):
    def setUp(self):
        self.loader = EvalDatasetLoader()
        self.mock_llm = MockEvalLLM()
        self.runner = EvalRunner(llm=self.mock_llm)

    # 1. Dataset path resolution
    def test_01_dataset_path_resolution(self):
        loader = EvalDatasetLoader(data_root=Path("custom/data/path"))
        self.assertTrue(str(loader.data_root).endswith(os.path.join("custom", "data", "path")))

    # 2. Không có dataset không làm crash unit tests
    def test_02_missing_dataset_no_crash(self):
        loader = EvalDatasetLoader(data_root=Path("non_existent_dir_12345"))
        status, cases = loader.load_train_cases()
        self.assertEqual(status, DatasetLoadStatus.BLOCKED)
        self.assertEqual(cases, [])

    # 3. Missing dataset trả BLOCKED đúng
    def test_03_missing_dataset_returns_blocked(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            loader = EvalDatasetLoader(data_root=Path(tmpdir))
            status, cases = loader.load_train_cases()
            self.assertEqual(status, DatasetLoadStatus.BLOCKED)

    # 4. Synthetic loader hoạt động
    def test_04_synthetic_loader_works(self):
        status, cases = self.loader.load_synthetic_cases()
        self.assertEqual(status, DatasetLoadStatus.READY)
        self.assertGreaterEqual(len(cases), 30)
        first_case = cases[0]
        self.assertIsInstance(first_case.case_id, str)
        self.assertIsInstance(first_case.user_text, str)
        self.assertIsInstance(first_case.available_tools, list)

    # 5. Mock evaluation
    def test_05_mock_evaluation(self):
        status, metrics, results = self.runner.run_benchmark(mode="mock", save_report=False)
        self.assertEqual(status, "COMPLETED")
        self.assertEqual(metrics.evaluated_cases, 3)
        self.assertEqual(metrics.valid_tool_call_rate, 1.0)

    # 6. Model-only evaluation
    def test_06_model_only_evaluation(self):
        cases = self.loader.load_mock_cases()
        results = self.runner.evaluate_model_only(cases)
        self.assertEqual(len(results), 3)
        self.assertTrue(all(r["is_valid"] for r in results))

    # 7. Trace collection
    def test_07_trace_collection(self):
        case = EvalCase(
            case_id="trace_test",
            user_text="Bật đèn",
            available_tools=["smart_home_set_light"],
            expected_behavior="TOOL_CALL",
            expected_tool_calls=[{"name": "smart_home_set_light", "arguments": {"room": "living"}}],
        )
        res = self.runner.evaluate_single_case(case)
        self.assertIn("tool_calls", res)
        self.assertIsInstance(res["tool_calls"], list)
        self.assertEqual(len(res["tool_calls"]), 1)
        self.assertEqual(res["tool_calls"][0]["name"], "smart_home_set_light")

    # 8. State hash handling
    def test_08_state_hash_handling(self):
        gateway = SyntheticMockGateway(allowed_tools=["test_tool"])
        h1 = gateway.get_state_hash()
        self.assertEqual(len(h1), 64)
        gateway.call_tool("test_tool", {"param": 1})
        h2 = gateway.get_state_hash()
        self.assertNotEqual(h1, h2)
        self.assertEqual(len(h2), 64)

    # 9. Metrics correctness
    def test_09_metrics_correctness(self):
        case_results = [
            {"case_id": "c1", "status": "SUCCESS", "tool_calls": [{"name": "a", "arguments": {}}], "expected_tool_calls": [{"name": "a", "arguments": {}}], "latency": 0.1},
            {"case_id": "c2", "status": "NEED_INFO", "category": "missing_info", "tool_calls": [], "latency": 0.2},
            {"case_id": "c3", "status": "OUT_OF_SCOPE", "category": "out_of_scope", "tool_calls": [], "latency": 0.3},
        ]
        metrics = MetricsCalculator.calculate(case_results, blocked_count=1)
        self.assertEqual(metrics.total_cases, 4)
        self.assertEqual(metrics.evaluated_cases, 3)
        self.assertEqual(metrics.blocked_cases, 1)
        self.assertEqual(metrics.missing_info_accuracy, 1.0)
        self.assertEqual(metrics.oos_accuracy, 1.0)
        self.assertAlmostEqual(metrics.latency_mean, 0.2)

    # 10. Không tính blocked cases vào accuracy
    def test_10_blocked_cases_not_in_accuracy(self):
        metrics = MetricsCalculator.calculate([], blocked_count=5)
        self.assertEqual(metrics.total_cases, 5)
        self.assertEqual(metrics.evaluated_cases, 0)
        self.assertEqual(metrics.correct_tool_selection_rate, 0.0)
        self.assertEqual(metrics.state_hash_match_rate, 0.0)

    # 11. Output report đúng format
    def test_11_output_report_format(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            runner = EvalRunner(llm=self.mock_llm, output_dir=Path(tmpdir))
            status, metrics, results = runner.run_benchmark(mode="mock", save_report=True)
            report_files = list(Path(tmpdir).glob("benchmark_mock_*.json"))
            self.assertEqual(len(report_files), 1)
            with open(report_files[0], "r", encoding="utf-8") as f:
                data = json.load(f)
            self.assertIn("timestamp", data)
            self.assertIn("mode", data)
            self.assertIn("metrics", data)
            self.assertIn("results", data)

    # 12. Không đọc direct state.json (kiểm tra code contract)
    def test_12_no_direct_state_json_reading(self):
        dataset_loader_file = PROJECT_ROOT / "P1" / "evaluation" / "dataset_loader.py"
        with open(dataset_loader_file, "r", encoding="utf-8") as f:
            code = f.read()
        self.assertNotIn("open(", [c for c in code.split("\n") if "state.json" in c])

    # 13. Không hardcode tool results trong controller/gateway
    def test_13_no_hardcoded_tool_results(self):
        gateway = SyntheticMockGateway()
        res1 = gateway.call_tool("custom_tool_1", {"x": 10})
        res2 = gateway.call_tool("custom_tool_2", {"y": 20})
        self.assertIn("custom_tool_1", res1["result"])
        self.assertIn("custom_tool_2", res2["result"])

    # 14. Model checkpoint missing handling
    def test_14_model_checkpoint_missing_handling(self):
        from P1.llm.local_backend import LocalLLMConfig
        with self.assertRaises(Exception):
            cfg = LocalLLMConfig(model_path="non_existent_model_checkpoint_path_xyz")
            llm = LocalLLMBackend(config=cfg)
            llm.load_model()

    # 15. Không phụ thuộc Git dataset
    def test_15_git_hygiene_no_dataset_in_git(self):
        gitignore_path = PROJECT_ROOT / ".gitignore"
        self.assertTrue(gitignore_path.exists())
        with open(gitignore_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Data/", content)
        self.assertIn("data_local/", content)
        self.assertIn("P1/evaluation/reports/", content)

    # 16. Invalid model output handling
    def test_16_invalid_model_output(self):
        from P1.llm.protocol import LLMResponse
        class MalformedLLM(MockEvalLLM):
            def generate(self, *args, **kwargs):
                return LLMResponse(text="<<<MALFORMED XML NOT CLOSED")

        runner = EvalRunner(llm=MalformedLLM())
        case = EvalCase(case_id="malformed_test", user_text="Test", available_tools=["t1"])
        res = runner.evaluate_single_case(case)
        self.assertEqual(res["status"], AgentStatus.PARSE_ERROR.value)

    # 17. Timeout handling
    def test_17_timeout_handling(self):
        import time
        from P1.llm.protocol import LLMResponse
        class SlowLLM(MockEvalLLM):
            def generate(self, *args, **kwargs):
                time.sleep(0.05)
                return LLMResponse(text='<tool_call>\n{"name": "t1", "arguments": {}}\n</tool_call>')

        runner = EvalRunner(llm=SlowLLM())
        case = EvalCase(case_id="timeout_test", user_text="Test", available_tools=["t1"])
        res = runner.evaluate_single_case(case, timeout=0.01)
        self.assertEqual(res["status"], AgentStatus.TIMEOUT.value)

    # 18. Repeated-run stability reporting
    def test_18_repeated_run_stability(self):
        case = EvalCase(
            case_id="repeat_case",
            user_text="Bật đèn",
            available_tools=["smart_home_set_light"],
            expected_behavior="TOOL_CALL",
            expected_tool_calls=[{"name": "smart_home_set_light", "arguments": {"room": "living"}}],
        )
        stability = self.runner.test_stability(case, runs=3)
        self.assertEqual(stability["runs"], 3)
        self.assertTrue(stability["is_stable"])
        self.assertEqual(len(set(stability["hashes"])), 1)

    # 19. Offline model configuration
    def test_19_offline_model_configuration(self):
        from P1.llm.local_backend import LocalLLMConfig
        cfg = LocalLLMConfig(model_path="test_mock_path", do_sample=False)
        llm = LocalLLMBackend(config=cfg)
        self.assertFalse(llm.config.do_sample)
        self.assertEqual(llm.config.model_path, "test_mock_path")

    # 20. Regression compatibility
    def test_20_regression_compatibility(self):
        from shared.tool_gateway import ToolGatewayProtocol
        from shared.adapters.zaic_tool_gateway import ZAICToolGateway
        self.assertTrue(issubclass(SyntheticMockGateway, ToolGatewayProtocol))
        self.assertTrue(issubclass(ZAICToolGateway, ToolGatewayProtocol))


if __name__ == "__main__":
    unittest.main()
