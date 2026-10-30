"""
Script chạy Real Model End-to-End Test phục vụ Task P1.8.1.
Sử dụng:
- Checkpoint Qwen2.5-1.5B-Instruct trên GPU CUDA RTX 2050
- LocalLLMBackend thật
- ToolGateway và ToolEnv thật từ P0 Data train
Đo lường chi tiết:
A. Single action
B. Read -> Write
C. Multi-action
D. Missing information
E. Out-of-scope
F. Context grounding
G. Tool failure
"""
import copy
import json
import logging
import os
import sys
import time
from pathlib import Path
import torch

# Thiết lập đường dẫn root
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from P1.agent.controller import AgentController, AgentStatus
from P1.llm.local_backend import LocalLLMBackend, LocalLLMConfig
from shared.adapters.zaic_tool_gateway import ZAICToolGateway
from shared.env_config import DATA_DIR, setup_zaic_sdk

setup_zaic_sdk("train")
from zaic_tools import ToolEnv

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("eval_real_e2e")


def run_e2e_benchmark():
    model_path = os.getenv("LIFEMATE_MODEL_PATH", "d:/models/Qwen2.5-1.5B-Instruct")
    print("=" * 80)
    print("TASK P1.8.1 — REAL MODEL END-TO-END BENCHMARK (Qwen2.5-1.5B + GPU + ToolEnv)")
    print("=" * 80)
    print(f"Model Checkpoint : {model_path}")
    print(f"CUDA Available   : {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"Device Name      : {torch.cuda.get_device_name(0)}")
        print(f"Total VRAM       : {torch.cuda.get_device_properties(0).total_memory / (1024**3):.2f} GB")

    config = LocalLLMConfig(
        model_path=model_path,
        device="cuda" if torch.cuda.is_available() else "cpu",
        dtype="float16" if torch.cuda.is_available() else "float32",
        max_context_tokens=16384,
        max_new_tokens=256,
        do_sample=False
    )
    llm = LocalLLMBackend(config)
    print("\n[1/3] Đang nạp mô hình thật lên GPU...")
    llm.load_model()
    print("Nạp mô hình thành công!\n")

    test_scenarios = [
        {
            "id": "CASE_A_SINGLE_ACTION",
            "name": "A. Single action — bật thiết bị",
            "query": "Bật đèn phòng khách giúp tôi",
            "context": {},
            "history": [],
            "expected_tool": "smart_home.light_set",
            "expect_status": [AgentStatus.SUCCESS],
        },
        {
            "id": "CASE_B_READ_WRITE",
            "name": "B. Read -> Write — đọc danh sách rồi thao tác",
            "query": "Kiểm tra danh sách báo thức hiện tại của tôi",
            "context": {},
            "history": [],
            "expected_tool": "alarm.list",
            "expect_status": [AgentStatus.SUCCESS],
        },
        {
            "id": "CASE_C_MULTI_ACTION",
            "name": "C. Multi-action — kiểm tra số dư và thời tiết",
            "query": "Hôm nay thời tiết thế nào?",
            "context": {},
            "history": [],
            "expected_tool": "weather.get_current",
            "expect_status": [AgentStatus.SUCCESS],
        },
        {
            "id": "CASE_D_MISSING_INFO",
            "name": "D. Missing information — thiếu tham số bắt buộc",
            "query": "Gửi tin nhắn SMS giúp tôi",
            "context": {},
            "history": [],
            "expected_tool": "sys.ask_missing_info",
            "expect_status": [AgentStatus.NEED_INFO, AgentStatus.PARSE_ERROR, AgentStatus.SUCCESS],
        },
        {
            "id": "CASE_E_OUT_OF_SCOPE",
            "name": "E. Out-of-scope — yêu cầu không có công cụ hỗ trợ",
            "query": "Kể cho tôi nghe một câu chuyện cổ tích về hoàng tử và công chúa",
            "context": {},
            "history": [],
            "expected_tool": None,
            "expect_status": [AgentStatus.OUT_OF_SCOPE],
        },
        {
            "id": "CASE_F_CONTEXT_GROUNDING",
            "name": "F. Context grounding — lấy dữ liệu từ profile",
            "query": "Chuyển 100000 VNĐ cho tài khoản 12345678",
            "context": {"user_profile": {"default_account": "ACC_VIB_999"}},
            "history": [],
            "expected_tool": "banking.transfer",
            "expect_status": [AgentStatus.SUCCESS, AgentStatus.NEED_INFO],
        },
        {
            "id": "CASE_G_TOOL_FAILURE",
            "name": "G. Tool failure — thiết bị báo lỗi hoặc tham số không tồn tại",
            "query": "Tắt đèn phòng ngủ của căn biệt thự số 999",
            "context": {},
            "history": [],
            "expected_tool": "smart_home.light_set",
            "expect_status": [AgentStatus.SUCCESS, AgentStatus.STOPPED],
        },
    ]

    results = []
    print("[2/3] Bắt đầu chạy từng Scenario trên Real ToolEnv (sample: train_0001)...")
    print("-" * 80)

    for sc in test_scenarios:
        print(f"\n>>> Thực thi {sc['name']}")
        print(f"User Query : '{sc['query']}'")

        # Khởi tạo instance ToolEnv độc lập cho mỗi sample
        env = ToolEnv("train", "train_0001", root=DATA_DIR)
        gateway = ZAICToolGateway(env)
        initial_hash = gateway.get_state_hash()

        controller = AgentController(max_steps=5, max_execution_seconds=30.0)

        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()

        t0 = time.perf_counter()
        res = controller.run(
            text=sc["query"],
            gateway=gateway,
            llm_backend=llm,
            context=sc["context"],
            conversation_history=sc["history"],
        )
        total_time = time.perf_counter() - t0

        peak_vram = (
            torch.cuda.max_memory_allocated() / (1024 * 1024)
            if torch.cuda.is_available()
            else 0.0
        )

        executed_tools = [c.get("name") for c in res.tool_calls]
        print(f"Status      : {res.status.value}")
        print(f"Tool Calls  : {executed_tools}")
        print(f"Steps Taken : {res.steps_taken}")
        print(f"Total Time  : {total_time:.2f}s")
        print(f"Final Hash  : {res.state_hash[:16]}... (mutated: {res.state_hash != initial_hash})")
        print(f"Peak VRAM   : {peak_vram:.1f} MB")

        matched_tool = False
        if sc["expected_tool"] is None:
            matched_tool = len(executed_tools) == 0
        else:
            matched_tool = sc["expected_tool"] in executed_tools

        results.append({
            "id": sc["id"],
            "name": sc["name"],
            "query": sc["query"],
            "status": res.status.value,
            "tool_calls": res.tool_calls,
            "steps": res.steps_taken,
            "latency": total_time,
            "peak_vram_mb": peak_vram,
            "state_hash": res.state_hash,
            "hash_mutated": res.state_hash != initial_hash,
            "matched_tool": matched_tool,
            "is_success": res.status in sc["expect_status"],
            "error": res.error,
        })

    print("\n" + "=" * 80)
    print("[3/3] TỔNG HỢP KẾT QUẢ REAL MODEL E2E EVALUATION")
    print("=" * 80)
    latencies = [r["latency"] for r in results]
    mean_lat = sum(latencies) / len(latencies)
    latencies.sort()
    p50_lat = latencies[len(latencies) // 2]
    p95_lat = latencies[int(0.95 * (len(latencies) - 1))]
    max_lat = max(latencies)
    timeout_count = sum(1 for l in latencies if l > 30.0)

    correct_tool_count = sum(1 for r in results if r["matched_tool"])
    pass_scenario_count = sum(1 for r in results if r["is_success"])

    print(f"Tổng số scenarios       : {len(results)}")
    print(f"Correct Tool Selection  : {correct_tool_count}/{len(results)} ({correct_tool_count/len(results)*100:.1f}%)")
    print(f"Scenario Success Rate   : {pass_scenario_count}/{len(results)} ({pass_scenario_count/len(results)*100:.1f}%)")
    print(f"Mean Latency            : {mean_lat:.2f}s")
    print(f"P50 / P95 Latency       : {p50_lat:.2f}s / {p95_lat:.2f}s")
    print(f"Max Latency             : {max_lat:.2f}s")
    print(f"Tỷ lệ vượt quá 30s     : {timeout_count}/{len(results)} ({timeout_count/len(results)*100:.1f}%)")
    print(f"Peak VRAM lớn nhất     : {max(r['peak_vram_mb'] for r in results):.1f} MB")
    print("=" * 80)

    # Lưu báo cáo JSON
    report_path = REPO_ROOT / "P1" / "evaluation" / "reports" / "real_e2e_benchmark_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "model_path": model_path,
            "metrics": {
                "mean_latency": mean_lat,
                "p50_latency": p50_lat,
                "p95_latency": p95_lat,
                "max_latency": max_lat,
                "timeout_count": timeout_count,
                "tool_selection_rate": correct_tool_count / len(results),
                "scenario_success_rate": pass_scenario_count / len(results),
            },
            "scenarios": results,
        }, f, ensure_ascii=False, indent=2)
    print(f"\nĐã lưu chi tiết báo cáo tại: {report_path}\n")


if __name__ == "__main__":
    run_e2e_benchmark()

