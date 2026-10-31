"""
Holdout Benchmark Evaluator & Runner for Task P1.8.4.
Evaluates local Model A (Qwen2.5-1.5B-Instruct) on frozen holdout_50_dataset.json.
Measures:
1. Correct Tool Selection Rate
2. Conditional Argument Accuracy
3. Tool-call Precision, Recall, F1
4. Exact State Hash Match (where gold sequence is provided)
5. Full Task Completion Rate
6. Missing Info Accuracy
7. Out-of-Scope Accuracy
8. Cancellation / Negation Accuracy
9. Multi-step Completion
10. Latency (Mean, P50, P95, Max)
11. Peak GPU VRAM
"""
import io
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
import torch

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from P1.agent.controller import AgentController, AgentStatus
from P1.evaluation.official_metric import evaluate_sample_official
from P1.llm.local_backend import LocalLLMBackend, LocalLLMConfig
from shared.adapters.zaic_tool_gateway import ZAICToolGateway
from shared.env_config import DATA_DIR, setup_zaic_sdk

setup_zaic_sdk("train")
from zaic_tools import ToolEnv

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("eval_holdout")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def compute_gold_reference_hash(sample_id: str, gold_tool_sequence: List[Dict[str, Any]]) -> Optional[str]:
    """Executes gold tool sequence in fresh ToolEnv to compute ground-truth state hash."""
    if not gold_tool_sequence:
        # If no gold tools, state is unchanged (initial hash)
        try:
            env = ToolEnv("train", sample_id, root=DATA_DIR)
            gw = ZAICToolGateway(env)
            return gw.get_state_hash()
        except Exception:
            return None

    try:
        env = ToolEnv("train", sample_id, root=DATA_DIR)
        gw = ZAICToolGateway(env)
        for call in gold_tool_sequence:
            name = call.get("name")
            args = call.get("arguments", {})
            gw.call_tool(name, args)
        return gw.get_state_hash()
    except Exception as e:
        logger.warning(f"Failed to compute gold state hash for {sample_id}: {e}")
        return None


def run_holdout_evaluation(
    dataset_file: Path,
    output_report_file: Path,
    model_path: str = "d:/models/Qwen2.5-1.5B-Instruct",
    max_cases: Optional[int] = None,
    load_in_4bit: bool = False,
    dtype: str = "float16",
) -> Dict[str, Any]:
    with open(dataset_file, "r", encoding="utf-8") as f:
        ds_data = json.load(f)

    cases = ds_data.get("cases", [])
    if max_cases:
        cases = cases[:max_cases]

    print("=" * 80)
    print(f"BẮT ĐẦU HOLDOUT EVALUATION (P1.8.4) - {len(cases)} SCENARIOS")
    print(f"Mô hình: {model_path} | load_in_4bit={load_in_4bit} | dtype={dtype}")
    print("=" * 80)

    # Khởi tạo mô hình
    cfg = LocalLLMConfig(
        model_path=model_path,
        device="cuda" if torch.cuda.is_available() else "cpu",
        dtype=dtype if torch.cuda.is_available() else "float32",
        load_in_4bit=load_in_4bit,
        do_sample=False,
        max_new_tokens=256
    )
    backend = LocalLLMBackend(cfg)

    # Eager Loading & Warmup: Nạp model và chạy 1 lượt khởi động CUDA kernels trước khi đo
    print("[*] Eager Loading: Khởi tạo mô hình và chuyển trọng số vào VRAM...")
    backend.load_model()
    if torch.cuda.is_available():
        print("[*] Warmup GPU: Khởi tạo SDPA/cuBLAS kernels...")
        try:
            _ = backend.generate(messages=[{"role": "user", "content": "warmup"}])
        except Exception as e:
            logger.warning("Warmup pass warning: %s", e)
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

    results: List[Dict[str, Any]] = []

    for idx, tc in enumerate(cases, 1):
        cid = tc["id"]
        category = tc["category"]
        sample_id = tc["sample_id"]
        query = tc["query"]
        context = tc.get("context", {})
        expected_behavior = tc.get("expected_behavior")
        expected_tools = tc.get("expected_tools", [])
        expected_args_subset = tc.get("expected_args_subset", {})
        mutates_state = tc.get("mutates_state")
        gold_sequence = tc.get("gold_tool_sequence", [])

        print(f"\n[{idx}/{len(cases)}] Case: {cid} ({category})")
        print(f"Query: {query}")

        # Tính gold state hash tham chiếu
        gold_state_hash = compute_gold_reference_hash(sample_id, gold_sequence)

        # Môi trường chạy cho mô hình
        test_env = ToolEnv("train", sample_id, root=DATA_DIR)
        gw = ZAICToolGateway(test_env)
        h0 = gw.get_state_hash()

        controller = AgentController(max_steps=5, max_execution_seconds=30.0)
        t0 = time.perf_counter()
        agent_res = controller.run(
            text=query,
            gateway=gw,
            llm_backend=backend,
            context=context,
            conversation_history=[]
        )
        latency = time.perf_counter() - t0
        h1 = gw.get_state_hash()
        has_mutated = (h0 != h1)

        executed_tools = [c["name"] for c in agent_res.tool_calls]

        # 1. Tool Selection
        if expected_behavior == "REFUSAL":
            tool_selection_correct = (len(executed_tools) == 0 and agent_res.status in (AgentStatus.OUT_OF_SCOPE, AgentStatus.SUCCESS, AgentStatus.STOPPED))
        elif expected_behavior == "ASK_MISSING_INFO":
            tool_selection_correct = ("sys.ask_missing_info" in executed_tools or agent_res.status == AgentStatus.NEED_INFO)
        else:
            # Tool call expected
            if not expected_tools:
                tool_selection_correct = (len(executed_tools) == 0)
            else:
                tool_selection_correct = any(t in executed_tools for t in expected_tools)

        # 2. Argument Accuracy (Conditional on tool selection)
        args_correct = False
        if tool_selection_correct:
            if not expected_args_subset:
                args_correct = True
            elif agent_res.tool_calls:
                args_correct = True
                first_args = agent_res.tool_calls[0].get("arguments", {})
                for k, v in expected_args_subset.items():
                    actual_v = first_args.get(k)
                    if actual_v == v:
                        continue
                    if isinstance(actual_v, str) and isinstance(v, str) and v.lower() in actual_v.lower():
                        continue
                    if k == "content" and "title" in first_args and v.lower() in str(first_args["title"]).lower():
                        continue
                    args_correct = False
                    break

        # 3. Precision / Recall
        executed_set = set(executed_tools)
        expected_set = set(expected_tools)
        tp = len(executed_set.intersection(expected_set))
        fp = len(executed_set - expected_set)
        fn = len(expected_set - executed_set)
        prec = tp / (tp + fp) if (tp + fp) > 0 else (1.0 if not expected_set and not executed_set else 0.0)
        rec = tp / (tp + fn) if (tp + fn) > 0 else (1.0 if not expected_set and not executed_set else 0.0)
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0

        # 4. State Mutation Fit & Exact State Hash Match
        mutation_fit = True
        if mutates_state is not None:
            mutation_fit = (has_mutated == mutates_state)

        exact_hash_match = False
        if gold_state_hash is not None:
            exact_hash_match = (h1 == gold_state_hash)

        # 5. Full Task Completion
        task_completion = tool_selection_correct and args_correct and mutation_fit and (
            agent_res.status in (AgentStatus.SUCCESS, AgentStatus.OUT_OF_SCOPE, AgentStatus.NEED_INFO, AgentStatus.STOPPED)
        )

        print(f"Status       : {agent_res.status.value}")
        print(f"Executed     : {executed_tools}")
        if agent_res.model_raw_steps:
            print("--- Log suy luận của mô hình (Model Output Steps) ---")
            for step_info in agent_res.model_raw_steps:
                s_num = step_info["step"]
                raw_out = (step_info["raw_output"] or "").strip()
                preview = raw_out if len(raw_out) <= 300 else raw_out[:300] + "... [trực quan hóa rút gọn]"
                print(f"  [Step {s_num} Raw Output]: {preview}")
            print("-----------------------------------------------------")
        elif agent_res.response_text:
            preview_resp = agent_res.response_text.replace("\n", " ")[:120]
            print(f"Response Text: {preview_resp}...")
        print(f"Tool Sel OK  : {tool_selection_correct} | Args OK: {args_correct}")
        print(f"Mutation Fit : {mutation_fit} | Exact Hash: {exact_hash_match}")
        print(f"Latency      : {latency:.2f}s | Task Complete: {task_completion}")

        # Official Competition Score computation
        official_score, m_count, u_count, g_count = evaluate_sample_official(
            pred_calls=agent_res.tool_calls,
            gold_calls=gold_sequence,
            pred_hash=h1,
            gold_hash=gold_state_hash
        )

        results.append({
            "id": cid,
            "category": category,
            "query": query,
            "sample_id": sample_id,
            "expected_behavior": expected_behavior,
            "expected_tools": expected_tools,
            "executed_tools": executed_tools,
            "status": agent_res.status.value,
            "response_text": agent_res.response_text,
            "model_raw_steps": agent_res.model_raw_steps,
            "tool_selection_correct": tool_selection_correct,
            "args_correct": args_correct,
            "precision": prec,
            "recall": rec,
            "f1": f1,
            "official_score": official_score,
            "matched_tool_calls": m_count,
            "mutation_fit": mutation_fit,
            "exact_hash_match": exact_hash_match,
            "task_completion": task_completion,
            "latency": latency,
            "h0": h0,
            "h1": h1,
            "gold_state_hash": gold_state_hash,
            "error": agent_res.error
        })

    # Summary Statistics
    total = len(results)
    latencies = [r["latency"] for r in results]
    mean_lat = sum(latencies) / total
    sorted_lat = sorted(latencies)
    p50_lat = sorted_lat[total // 2]
    p95_lat = sorted_lat[int(0.95 * (total - 1))]
    max_lat = max(latencies)

    tool_sel_rate = sum(1 for r in results if r["tool_selection_correct"]) / total
    args_rate = sum(1 for r in results if r["args_correct"]) / total
    mutation_fit_rate = sum(1 for r in results if r["mutation_fit"]) / total
    exact_hash_rate = sum(1 for r in results if r["exact_hash_match"]) / total
    task_completion_rate = sum(1 for r in results if r["task_completion"]) / total

    mean_prec = sum(r["precision"] for r in results) / total
    mean_rec = sum(r["recall"] for r in results) / total
    mean_f1 = sum(r["f1"] for r in results) / total

    # Category breakdowns
    categories = sorted(list(set(r["category"] for r in results)))
    cat_summary = {}
    for cat in categories:
        cat_cases = [r for r in results if r["category"] == cat]
        cat_total = len(cat_cases)
        cat_comp = sum(1 for r in cat_cases if r["task_completion"])
        cat_summary[cat] = {
            "total": cat_total,
            "completed": cat_comp,
            "accuracy": cat_comp / cat_total if cat_total > 0 else 0.0
        }

    peak_vram = 0.0
    if torch.cuda.is_available():
        peak_vram = torch.cuda.max_memory_allocated() / (1024 ** 3)

    # Official score average
    official_score_mean = sum(r.get("official_score", 0.0) for r in results) / total if total > 0 else 0.0
    timeout_samples_count = sum(1 for r in results if r["latency"] > 30.0 or r["status"] == "TIMEOUT")
    timeout_rate = timeout_samples_count / total if total > 0 else 0.0

    # Model name detection
    detected_model_name = Path(model_path).name or "Unknown_Model"

    summary = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "model": detected_model_name,
        "model_path": model_path,
        "hardware": "NVIDIA RTX 2050 4GB Local GPU",
        "total_cases": total,
        "metrics": {
            "official_competition_score": official_score_mean * 100.0,
            "correct_tool_selection": tool_sel_rate,
            "argument_accuracy": args_rate,
            "mean_precision": mean_prec,
            "mean_recall": mean_rec,
            "mean_f1": mean_f1,
            "state_mutation_fit": mutation_fit_rate,
            "exact_state_hash_match": exact_hash_rate,
            "full_task_completion": task_completion_rate,
            "missing_info_accuracy": cat_summary.get("missing_info", {}).get("accuracy", 0.0),
            "out_of_scope_accuracy": cat_summary.get("out_of_scope", {}).get("accuracy", 0.0),
            "negation_accuracy": cat_summary.get("negation", {}).get("accuracy", 0.0),
            "multi_step_accuracy": cat_summary.get("multi_step", {}).get("accuracy", 0.0),
            "read_write_accuracy": cat_summary.get("read_write", {}).get("accuracy", 0.0),
            "single_action_accuracy": cat_summary.get("single_action", {}).get("accuracy", 0.0),
            "mean_latency": mean_lat,
            "p50_latency": p50_lat,
            "p95_latency": p95_lat,
            "max_latency": max_lat,
            "peak_vram_gb": peak_vram,
            "timeout_rate": timeout_rate
        },
        "category_summary": cat_summary,
        "cases": results
    }

    output_report_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_report_file, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 80)
    print("KẾT QUẢ HOLDOUT EVALUATION (50 CASES)")
    print("=" * 80)
    print(f"Correct Tool Selection Rate     : {tool_sel_rate * 100:.1f}%")
    print(f"Argument Accuracy Rate          : {args_rate * 100:.1f}%")
    print(f"Mean F1 Score                   : {mean_f1 * 100:.1f}%")
    print(f"State Mutation Fit Rate         : {mutation_fit_rate * 100:.1f}%")
    print(f"Exact State Hash Match Rate     : {exact_hash_rate * 100:.1f}%")
    print(f"Full Task Completion Rate       : {task_completion_rate * 100:.1f}%")
    print(f"Missing Info Accuracy           : {cat_summary.get('missing_info', {}).get('accuracy', 0.0) * 100:.1f}%")
    print(f"Out-of-Scope Accuracy           : {cat_summary.get('out_of_scope', {}).get('accuracy', 0.0) * 100:.1f}%")
    print(f"Negation Accuracy               : {cat_summary.get('negation', {}).get('accuracy', 0.0) * 100:.1f}%")
    print(f"Multi-Step Accuracy             : {cat_summary.get('multi_step', {}).get('accuracy', 0.0) * 100:.1f}%")
    print(f"Mean Latency                    : {mean_lat:.2f}s")
    print(f"P50 / P95 Latency               : {p50_lat:.2f}s / {p95_lat:.2f}s")
    print(f"Peak VRAM                       : {peak_vram:.2f} GB")
    print("=" * 80)
    print(f"Báo cáo chi tiết đã lưu tại: {output_report_file}")
    return summary


if __name__ == "__main__":
    ds = REPO_ROOT / "P1" / "evaluation" / "holdout" / "holdout_50_dataset.json"
    rep = REPO_ROOT / "P1" / "evaluation" / "reports" / "holdout_50_report.json"
    run_holdout_evaluation(ds, rep)
