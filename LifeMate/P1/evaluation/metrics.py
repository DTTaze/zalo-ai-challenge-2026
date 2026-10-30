"""
Module tính toán metrics cho P1 Evaluation Suite.
Chỉ tính toán các metrics có đủ điều kiện kiểm tra (mẫu số hợp lệ).
Không tính các case bị BLOCKED hoặc thiếu gold reference vào accuracy.
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class EvalMetricsSummary:
    total_cases: int = 0
    blocked_cases: int = 0
    evaluated_cases: int = 0
    valid_tool_calls_count: int = 0
    total_tool_calls_count: int = 0
    valid_tool_call_rate: float = 0.0
    
    # Tool Selection & Accuracy (chỉ tính trên cases có reference)
    cases_with_ref_tools: int = 0
    correct_tool_selection_count: int = 0
    correct_tool_selection_rate: float = 0.0
    
    # State hash match rate (chỉ tính trên cases có expected_state_hash)
    cases_with_ref_state_hash: int = 0
    state_hash_matches: int = 0
    state_hash_match_rate: float = 0.0
    
    # Missing Info & Out of scope
    missing_info_total: int = 0
    missing_info_correct: int = 0
    missing_info_accuracy: float = 0.0
    
    oos_total: int = 0
    oos_correct: int = 0
    oos_accuracy: float = 0.0
    
    # Execution & Errors
    premature_finish_count: int = 0
    premature_finish_rate: float = 0.0
    execution_error_count: int = 0
    execution_error_rate: float = 0.0
    timeout_count: int = 0
    timeout_rate: float = 0.0
    
    # Latency statistics
    latencies: List[float] = field(default_factory=list)
    latency_mean: float = 0.0
    latency_p50: float = 0.0
    latency_p95: float = 0.0
    
    # Hardware details (nếu có)
    peak_vram_mb: Optional[float] = None
    gpu_name: Optional[str] = None


class MetricsCalculator:
    @staticmethod
    def calculate(case_results: List[Dict[str, Any]], blocked_count: int = 0) -> EvalMetricsSummary:
        summary = EvalMetricsSummary()
        summary.blocked_cases = blocked_count
        summary.total_cases = len(case_results) + blocked_count
        summary.evaluated_cases = len(case_results)

        if not case_results:
            return summary

        latencies = []
        for res in case_results:
            latency = res.get("latency", 0.0)
            if latency is not None:
                latencies.append(float(latency))

            status = res.get("status")
            if status == "TIMEOUT":
                summary.timeout_count += 1
            if status == "PREMATURE_FINISH":
                summary.premature_finish_count += 1
            if status in ("INFRA_ERROR", "EXECUTION_ERROR"):
                summary.execution_error_count += 1

            # Tool call validity
            tool_calls = res.get("tool_calls", [])
            summary.total_tool_calls_count += len(tool_calls)
            valid_calls = res.get("valid_tool_calls_count", len(tool_calls))
            summary.valid_tool_calls_count += valid_calls

            category = res.get("category")
            expected_behavior = res.get("expected_behavior")
            
            # Missing Info
            if category == "missing_info" or expected_behavior == "NEED_INFO":
                summary.missing_info_total += 1
                if status == "NEED_INFO":
                    summary.missing_info_correct += 1

            # Out of Scope
            if category == "out_of_scope" or expected_behavior == "OUT_OF_SCOPE":
                summary.oos_total += 1
                if status == "OUT_OF_SCOPE":
                    summary.oos_correct += 1

            # Tool selection vs reference
            expected_calls = res.get("expected_tool_calls")
            if expected_calls is not None:
                summary.cases_with_ref_tools += 1
                actual_names = [c.get("name") for c in tool_calls]
                expected_names = [c.get("name") for c in expected_calls]
                if actual_names == expected_names:
                    summary.correct_tool_selection_count += 1

            # State hash
            expected_hash = res.get("expected_state_hash")
            actual_hash = res.get("state_hash")
            if expected_hash:
                summary.cases_with_ref_state_hash += 1
                if actual_hash == expected_hash:
                    summary.state_hash_matches += 1

        # Rates computation
        n_eval = summary.evaluated_cases
        if summary.total_tool_calls_count > 0:
            summary.valid_tool_call_rate = summary.valid_tool_calls_count / summary.total_tool_calls_count
        else:
            summary.valid_tool_call_rate = 1.0 if n_eval > 0 else 0.0

        if summary.cases_with_ref_tools > 0:
            summary.correct_tool_selection_rate = summary.correct_tool_selection_count / summary.cases_with_ref_tools

        if summary.cases_with_ref_state_hash > 0:
            summary.state_hash_match_rate = summary.state_hash_matches / summary.cases_with_ref_state_hash

        if summary.missing_info_total > 0:
            summary.missing_info_accuracy = summary.missing_info_correct / summary.missing_info_total

        if summary.oos_total > 0:
            summary.oos_accuracy = summary.oos_correct / summary.oos_total

        if n_eval > 0:
            summary.premature_finish_rate = summary.premature_finish_count / n_eval
            summary.execution_error_rate = summary.execution_error_count / n_eval
            summary.timeout_rate = summary.timeout_count / n_eval

        # Latencies
        if latencies:
            latencies.sort()
            summary.latencies = latencies
            summary.latency_mean = sum(latencies) / len(latencies)
            p50_idx = int(0.50 * (len(latencies) - 1))
            p95_idx = int(0.95 * (len(latencies) - 1))
            summary.latency_p50 = latencies[p50_idx]
            summary.latency_p95 = latencies[p95_idx]

        return summary

