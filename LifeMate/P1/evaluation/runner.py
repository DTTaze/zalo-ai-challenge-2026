"""
End-to-End Evaluation Runner cho P1 LifeMate.
Điều phối toàn bộ quá trình benchmark theo 4 modes:
1. mock: Kiểm thử runner, metrics, controller mà không cần GPU hay dataset ngoài.
2. synthetic: Chạy trên tập synthetic cases.
3. train: Chạy trên train dataset qua SDK zaic_tools hợp lệ.
4. model_only: Chỉ chạy LLM parse tool calls mà không thực thi ToolEnv (phục vụ Colab/test offline).
"""
import copy
from dataclasses import asdict
import json
import logging
import os
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Tuple

import torch

from P1.agent.action_parser import ActionParser
from P1.agent.context_builder import ContextBuilder
from P1.agent.controller import AgentController, AgentResult, AgentStatus
from P1.agent.schema_validator import SchemaValidator
from P1.config.settings import settings
from P1.evaluation.dataset_loader import DatasetLoadStatus, EvalCase, EvalDatasetLoader
from P1.evaluation.metrics import EvalMetricsSummary, MetricsCalculator
from P1.llm.protocol import LLMBackendProtocol, LLMResponse
from shared.adapters.zaic_tool_gateway import ZAICToolGateway
from shared.tool_gateway import ToolGatewayProtocol

logger = logging.getLogger(__name__)


class SyntheticMockGateway(ToolGatewayProtocol):
    """
    Gateway giả lập dùng cho mock hoặc synthetic evaluation khi không có ToolEnv thực tế.
    Mỗi tool call trả về ok: True và lưu lại trace cùng state hash xác định.
    """
    def __init__(self, allowed_tools: Optional[List[str]] = None):
        self.allowed = set(allowed_tools or [])
        # Luôn cho phép sys.ask_missing_info để phục vụ MissingInfoPolicy
        self.allowed.add("sys.ask_missing_info")
        self.tool_calls_trace: List[Dict[str, Any]] = []

    def call_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        call_record = {"name": tool_name, "arguments": parameters}
        self.tool_calls_trace.append(call_record)
        return {"ok": True, "result": f"Executed {tool_name} successfully"}

    def get_tool_calls(self) -> List[Dict[str, Any]]:
        return list(self.tool_calls_trace)

    def get_state_hash(self) -> str:
        import hashlib
        serialized = json.dumps(self.tool_calls_trace, sort_keys=True)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def get_allowed_tools(self):
        return self.allowed

    def get_tool_schemas(self) -> Dict[str, Any]:
        schemas = {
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
        for t in self.allowed:
            if t not in schemas:
                schemas[t] = {
                    "name": t,
                    "parameters": {"type": "object", "properties": {}}
                }
        return schemas


class MockEvalLLM(LLMBackendProtocol):
    """Mock LLM Backend deterministically tạo tool call dựa trên expected hoặc format hợp lệ."""
    def __init__(self):
        self.current_case: Optional[EvalCase] = None

    def set_current_case(self, case: EvalCase):
        self.current_case = case

    def generate(self, messages: List[Dict[str, Any]], tool_schemas: Optional[List[Dict[str, Any]]] = None, **kwargs: Any) -> LLMResponse:
        if not self.current_case:
            return LLMResponse(text='<tool_call>\n{"name": "finish", "arguments": {}}\n</tool_call>')

        # Phản hồi theo expected_behavior
        behavior = self.current_case.expected_behavior
        if behavior == "NEED_INFO":
            text = '<tool_call>\n{"name": "sys.ask_missing_info", "arguments": {"tool_name": "general", "params": ["details"]}}\n</tool_call>'
        elif behavior == "OUT_OF_SCOPE":
            text = '{"type": "FINISH"}'
        elif behavior in ("TOOL_CALL", "MULTI_ACTION", "MULTI_STEP"):
            # Nếu đã gọi tool ở turn trước, ở turn này kết thúc
            has_tool_results = any(m.get("role") == "tool" for m in messages)
            if has_tool_results:
                return LLMResponse(text='{"type": "FINISH"}')

            # Nếu có expected tool calls, sinh tool call dạng <tool_call> chuẩn
            if self.current_case.expected_tool_calls:
                call = self.current_case.expected_tool_calls[0]
                inner = json.dumps({"name": call["name"], "arguments": call["arguments"]}, ensure_ascii=False)
                text = f"<tool_call>\n{inner}\n</tool_call>"
            elif self.current_case.available_tools:
                tool_name = self.current_case.available_tools[0]
                inner = json.dumps({"name": tool_name, "arguments": {}}, ensure_ascii=False)
                text = f"<tool_call>\n{inner}\n</tool_call>"
            else:
                text = '{"type": "FINISH"}'
        else:
            text = '{"type": "FINISH"}'

        return LLMResponse(text=text)

    def is_ready(self) -> bool:
        return True

    def get_model_info(self) -> Dict[str, Any]:
        return {
            "model_type": "MockEvalLLM",
            "model_name_or_path": "mock://eval-llm",
            "device": "cpu",
            "is_quantized": False,
        }


class EvalRunner:
    def __init__(
        self,
        llm: Optional[LLMBackendProtocol] = None,
        data_root: Optional[Path] = None,
        output_dir: Optional[Path] = None,
    ):
        self.llm = llm or MockEvalLLM()
        self.loader = EvalDatasetLoader(data_root=data_root)
        self.output_dir = output_dir or Path(os.getenv("LIFEMATE_EVAL_OUTPUT", "P1/evaluation/reports"))
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def evaluate_single_case(
        self,
        case: EvalCase,
        gateway: Optional[ToolGatewayProtocol] = None,
        timeout: float = 30.0,
    ) -> Dict[str, Any]:
        """Chạy đánh giá cho một sample case qua AgentController."""
        start_t = time.perf_counter()

        if isinstance(self.llm, MockEvalLLM):
            self.llm.set_current_case(case)

        # Chuẩn bị Gateway
        if gateway is None:
            if case.env_instance is not None:
                gateway = ZAICToolGateway(case.env_instance)
            else:
                gateway = SyntheticMockGateway(allowed_tools=case.available_tools)

        controller = AgentController(
            max_execution_seconds=timeout,
        )

        agent_result: AgentResult = controller.run(
            text=case.user_text,
            gateway=gateway,
            llm_backend=self.llm,
            context=case.context,
            conversation_history=case.history,
        )

        elapsed = time.perf_counter() - start_t

        return {
            "case_id": case.case_id,
            "category": case.category,
            "user_text": case.user_text,
            "expected_behavior": case.expected_behavior,
            "expected_tool_calls": case.expected_tool_calls,
            "expected_state_hash": case.expected_state_hash,
            "status": agent_result.status.value,
            "tool_calls": agent_result.tool_calls,
            "state_hash": agent_result.state_hash,
            "steps_taken": agent_result.steps_taken,
            "latency": elapsed,
            "error": agent_result.error,
        }

    def evaluate_model_only(
        self,
        cases: List[EvalCase],
    ) -> List[Dict[str, Any]]:
        """
        Đánh giá LLM model-only: User Text + Tool Schemas -> Raw Output -> Parse & Validate.
        Không thực thi ToolEnv. Dùng cho Colab hoặc kiểm tra nhanh offline.
        """
        results = []
        parser = ActionParser()
        context_builder = ContextBuilder()

        for case in cases:
            start_t = time.perf_counter()
            messages = context_builder.build_messages(
                user_text=case.user_text,
                conversation_history=case.history,
            )

            if isinstance(self.llm, MockEvalLLM):
                self.llm.set_current_case(case)

            llm_resp = self.llm.generate(messages)
            raw_output = llm_resp.text if hasattr(llm_resp, "text") else str(llm_resp)
            parsed_action = parser.parse(raw_output)

            # Khởi tạo schemas cho validator
            schemas = {t: {"name": t, "parameters": {"type": "object", "properties": {}}} for t in case.available_tools}
            schemas["sys.ask_missing_info"] = {
                "name": "sys.ask_missing_info",
                "parameters": {"type": "object", "properties": {"tool_name": {"type": "string"}, "params": {"type": "array"}}}
            }
            validator = SchemaValidator(tool_schemas=schemas)
            allowed = set(case.available_tools)
            allowed.add("sys.ask_missing_info")
            validation = validator.validate(parsed_action, allowed_tools=allowed)

            elapsed = time.perf_counter() - start_t

            tool_calls = []
            if parsed_action.action_type == "CALL" and parsed_action.tool_name:
                tool_calls.append({"name": parsed_action.tool_name, "arguments": parsed_action.arguments or {}})

            results.append({
                "case_id": case.case_id,
                "category": case.category,
                "raw_output": raw_output,
                "parsed_action": parsed_action.action_type.value,
                "is_valid": validation.is_valid,
                "status": "SUCCESS" if validation.is_valid else "VALIDATION_ERROR",
                "tool_calls": tool_calls,
                "latency": elapsed,
                "expected_behavior": case.expected_behavior,
                "expected_tool_calls": case.expected_tool_calls,
            })

        return results

    def run_benchmark(
        self,
        mode: str = "mock",
        max_samples: Optional[int] = None,
        save_report: bool = True,
    ) -> Tuple[str, EvalMetricsSummary, List[Dict[str, Any]]]:
        """
        Chạy toàn bộ benchmark theo mode chỉ định: mock, synthetic, train, model_only.
        Trả về: (status, summary_metrics, detailed_case_results).
        """
        mode = mode.lower()
        blocked_count = 0
        case_results = []
        status = "COMPLETED"

        # Khởi tạo GPU metrics nếu có
        peak_vram = None
        gpu_name = None
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
            gpu_name = torch.cuda.get_device_name(0)

        if mode == "mock":
            cases = self.loader.load_mock_cases()
            if max_samples:
                cases = cases[:max_samples]
            for c in cases:
                res = self.evaluate_single_case(c)
                case_results.append(res)

        elif mode == "synthetic":
            load_status, cases = self.loader.load_synthetic_cases()
            if load_status == DatasetLoadStatus.BLOCKED or not cases:
                return DatasetLoadStatus.BLOCKED, EvalMetricsSummary(blocked_cases=1), []
            if max_samples:
                cases = cases[:max_samples]
            for c in cases:
                res = self.evaluate_single_case(c)
                case_results.append(res)

        elif mode == "train":
            load_status, cases = self.loader.load_train_cases(max_samples=max_samples)
            if load_status == DatasetLoadStatus.BLOCKED or not cases:
                return DatasetLoadStatus.BLOCKED, EvalMetricsSummary(blocked_cases=1), []
            for c in cases:
                res = self.evaluate_single_case(c)
                case_results.append(res)

        elif mode == "model_only":
            load_status, cases = self.loader.load_synthetic_cases()
            if load_status == DatasetLoadStatus.BLOCKED or not cases:
                cases = self.loader.load_mock_cases()
            if max_samples:
                cases = cases[:max_samples]
            case_results = self.evaluate_model_only(cases)

        else:
            raise ValueError(f"Unknown benchmark mode: {mode}")

        if torch.cuda.is_available():
            peak_vram = torch.cuda.max_memory_allocated() / (1024 * 1024)

        metrics = MetricsCalculator.calculate(case_results, blocked_count=blocked_count)
        metrics.peak_vram_mb = peak_vram
        metrics.gpu_name = gpu_name

        if save_report:
            self._save_report(mode, metrics, case_results)

        return status, metrics, case_results

    def test_stability(
        self,
        case: EvalCase,
        runs: int = 3,
    ) -> Dict[str, Any]:
        """
        Repeated-Run Stability:
        Chạy một case lặp lại N lần với cùng initial state, context, tools để kiểm tra tính tất định.
        """
        traces = []
        hashes = []
        statuses = []

        for i in range(runs):
            # Cần deepcopy case để đảm bảo initial state nguyên vẹn nếu có
            case_copy = copy.deepcopy(case)
            res = self.evaluate_single_case(case_copy)
            traces.append(res["tool_calls"])
            hashes.append(res["state_hash"])
            statuses.append(res["status"])

        is_stable = (len(set(hashes)) == 1) and (len(set(statuses)) == 1)
        return {
            "case_id": case.case_id,
            "runs": runs,
            "is_stable": is_stable,
            "hashes": hashes,
            "statuses": statuses,
            "traces": traces,
        }

    def _save_report(
        self,
        mode: str,
        metrics: EvalMetricsSummary,
        results: List[Dict[str, Any]],
    ):
        report_data = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "mode": mode,
            "model_info": self.llm.get_model_info(),
            "metrics": asdict(metrics),
            "results": results,
        }
        report_file = self.output_dir / f"benchmark_{mode}_{int(time.time())}.json"
        with open(report_file, "w", encoding="utf-8") as f:
            json.dump(report_data, f, ensure_ascii=False, indent=2)
        logger.info("Saved benchmark report to %s", report_file)
