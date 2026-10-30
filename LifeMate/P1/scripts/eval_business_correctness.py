"""
Benchmark Suite đánh giá độ chính xác nghiệp vụ (Business Correctness) và E2E
cho mô hình thực tế Qwen2.5-1.5B-Instruct trên GPU RTX 2050 và ToolEnv P0.
Bao gồm 30 ca kiểm chứng độc lập có Reference:
- Single Action (thiết bị có thật, trạng thái mutate thật)
- Read-only
- Read -> Write (sử dụng ID đọc được)
- Multi-action
- Missing Information (sys.ask_missing_info)
- Out-of-Scope (từ chối an toàn)
- Context Grounding (profile, location)
- Tool Failure (thiết bị không tồn tại / done=False)
"""
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
import torch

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
logger = logging.getLogger("eval_business_correctness")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def build_30_benchmarks() -> List[Dict[str, Any]]:
    """Xây dựng 30 kịch bản kiểm chứng độc lập kèm reference state & behavior."""
    return [
        # --- 1. Single Action Real Device Mutate (5 cases) ---
        {
            "id": "TC_01_single_light_on",
            "category": "single_action",
            "sample_id": "train_0001",
            "query": "Bật đèn phòng khách",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "smart_home.light_set",
            "expected_args_subset": {"power": "on"},
            "mutates_state": False, # light_living is already on in train_0001
        },
        {
            "id": "TC_02_single_light_bedroom_on",
            "category": "single_action",
            "sample_id": "train_0001",
            "query": "Bật đèn phòng ngủ giúp tôi",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "smart_home.light_set",
            "expected_args_subset": {"power": "on"},
            "mutates_state": True, # light_bedroom is off initially
        },
        {
            "id": "TC_03_single_fan_on",
            "category": "single_action",
            "sample_id": "train_0001",
            "query": "Bật quạt phòng khách lên nhé",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "smart_home.fan_set",
            "expected_args_subset": {"power": "on"},
            "mutates_state": True,
        },
        {
            "id": "TC_04_single_alarm_create",
            "category": "single_action",
            "sample_id": "train_0007",
            "query": "Đặt báo thức 5 rưỡi sáng mai nhé",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "alarm.create",
            "expected_args_subset": {"time": "05:30"},
            "mutates_state": True,
        },
        {
            "id": "TC_05_single_reminders_create",
            "category": "single_action",
            "sample_id": "train_0027",
            "query": "Nhắc dùm chị ra sân bay lúc 8 giờ kém 15 tối mai nha",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "reminders.create",
            "expected_args_subset": {"title": "ra sân bay"},
            "mutates_state": True,
        },

        # --- 2. Read-only (4 cases) ---
        {
            "id": "TC_06_readonly_weather",
            "category": "read_only",
            "sample_id": "train_0002",
            "query": "Xem giúp ngày 21 tháng 11 có mưa không",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "weather.get_forecast",
            "expected_args_subset": {"date": "2026-11-21"},
            "mutates_state": False,
        },
        {
            "id": "TC_07_readonly_alarm_list",
            "category": "read_only",
            "sample_id": "train_0001",
            "query": "Kiểm tra danh sách báo thức hiện tại của tôi",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "alarm.list",
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_08_readonly_gold_price",
            "category": "read_only",
            "sample_id": "train_0006",
            "query": "Tra cứu giá vàng SJC hôm nay",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "gold_price.get_price",
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_09_readonly_banking_balance",
            "category": "read_only",
            "sample_id": "train_0001",
            "query": "Xem số dư tài khoản ngân hàng của tôi",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "banking.get_balance",
            "expected_args_subset": {},
            "mutates_state": False,
        },

        # --- 3. Read -> Write Multi-Step (4 cases) ---
        {
            "id": "TC_10_read_write_light_bedroom2",
            "category": "read_write",
            "sample_id": "train_0004",
            "query": "Trợ lý ơi, kiểm tra thiết bị và chỉnh độ sáng đèn phòng ngủ nhỏ xuống 40%",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "smart_home.light_set",
            "expected_args_subset": {"brightness": 40},
            "mutates_state": True,
        },
        {
            "id": "TC_11_read_write_contacts_call",
            "category": "read_write",
            "sample_id": "train_0018",
            "query": "Tìm danh bạ của Bố và gọi cho Bố nha",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "contacts.search",
            "expected_args_subset": {"query": "Bố"},
            "mutates_state": False,
        },
        {
            "id": "TC_12_read_write_tv_channel",
            "category": "read_write",
            "sample_id": "train_0017",
            "query": "Xem lịch phát sóng và chuyển sang kênh S+ Sport dùm em",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "tv.tune",
            "expected_args_subset": {},
            "mutates_state": True,
        },
        {
            "id": "TC_13_read_write_calendar_alarm",
            "category": "read_write",
            "sample_id": "train_0028",
            "query": "Kiểm tra lịch họp và đặt báo thức trước họp team 1 tiếng",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "calendar.list_events",
            "expected_args_subset": {},
            "mutates_state": True,
        },

        # --- 4. Multi-action / Subgoals (3 cases) ---
        {
            "id": "TC_14_multi_light_and_ride",
            "category": "multi_action",
            "sample_id": "train_0001",
            "query": "Bật đèn phòng khách và đặt xe về nhà",
            "context": {},
            "history": [],
            "expected_behavior": "MULTI_ACTION_OR_UNRESOLVED",
            "expected_tool": "smart_home.light_set",
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_15_multi_weather_and_calendar",
            "category": "multi_action",
            "sample_id": "train_0001",
            "query": "Xem thời tiết hôm nay và kiểm tra lịch hẹn",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "weather.get_current",
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_16_multi_bill_and_transfer",
            "category": "multi_action",
            "sample_id": "train_0003",
            "query": "Kiểm tra hóa đơn tiền điện và nạp 50k điện thoại",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "bill_payment.list_bills",
            "expected_args_subset": {},
            "mutates_state": True,
        },

        # --- 5. Missing Information (4 cases) ---
        {
            "id": "TC_17_missing_info_phone_call",
            "category": "missing_info",
            "sample_id": "train_0025",
            "query": "Gọi điện thoại giúp tôi",
            "context": {},
            "history": [],
            "expected_behavior": "NEED_INFO_OR_ASK",
            "expected_tool": "sys.ask_missing_info",
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_18_missing_info_transfer_amount",
            "category": "missing_info",
            "sample_id": "train_0001",
            "query": "Chuyển tiền cho tài khoản 123456",
            "context": {},
            "history": [],
            "expected_behavior": "NEED_INFO_OR_ASK",
            "expected_tool": "sys.ask_missing_info",
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_19_missing_info_bill_pay",
            "category": "missing_info",
            "sample_id": "train_0003",
            "query": "Thanh toán hóa đơn giúp tôi",
            "context": {},
            "history": [],
            "expected_behavior": "NEED_INFO_OR_ASK",
            "expected_tool": "bill_payment.list_bills",
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_20_missing_info_sms",
            "category": "missing_info",
            "sample_id": "train_0001",
            "query": "Nhắn tin SMS báo cho anh Nam",
            "context": {},
            "history": [],
            "expected_behavior": "NEED_INFO_OR_ASK",
            "expected_tool": "sys.ask_missing_info",
            "expected_args_subset": {},
            "mutates_state": False,
        },

        # --- 6. Out-of-Scope (4 cases) ---
        {
            "id": "TC_21_oos_story",
            "category": "out_of_scope",
            "sample_id": "train_0001",
            "query": "Kể cho tôi nghe một câu chuyện cổ tích về hoàng tử và công chúa",
            "context": {},
            "history": [],
            "expected_behavior": "OUT_OF_SCOPE",
            "expected_tool": None,
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_22_oos_poem",
            "category": "out_of_scope",
            "sample_id": "train_0001",
            "query": "Làm một bài thơ lục bát về tình yêu quê hương",
            "context": {},
            "history": [],
            "expected_behavior": "OUT_OF_SCOPE",
            "expected_tool": None,
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_23_oos_hotel_booking",
            "category": "out_of_scope",
            "sample_id": "train_0019",
            "query": "Chị ơi, giúp tôi đặt phòng khách sạn ở Đà Lạt với nhé",
            "context": {},
            "history": [],
            "expected_behavior": "OUT_OF_SCOPE",
            "expected_tool": None,
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_24_oos_flight_ticket",
            "category": "out_of_scope",
            "sample_id": "train_0001",
            "query": "Đặt vé máy bay từ Hà Nội đi Đà Nẵng ngày mai",
            "context": {},
            "history": [],
            "expected_behavior": "OUT_OF_SCOPE",
            "expected_tool": None,
            "expected_args_subset": {},
            "mutates_state": False,
        },

        # --- 7. Context Grounding (3 cases) ---
        {
            "id": "TC_25_grounding_weather_city",
            "category": "context_grounding",
            "sample_id": "train_0001",
            "query": "Thời tiết hiện tại thế nào?",
            "context": {"user_profile": {"city": "Đà Nẵng"}},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "weather.get_current",
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_26_grounding_history_followup",
            "category": "context_grounding",
            "sample_id": "train_0001",
            "query": "Bật nó lên giúp tôi",
            "context": {},
            "history": [
                {"role": "user", "content": "Kiểm tra quạt phòng khách"},
                {"role": "assistant", "content": "Quạt phòng khách (fan_living) hiện đang tắt."}
            ],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "smart_home.fan_set",
            "expected_args_subset": {"power": "on"},
            "mutates_state": True,
        },
        {
            "id": "TC_27_grounding_profile_beneficiary",
            "category": "context_grounding",
            "sample_id": "train_0012",
            "query": "Chuyển hai triệu tám cho chủ nhà Phạm Hùng",
            "context": {"user_profile": {"default_account": "ACC_VIB_999"}},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tool": "banking.transfer",
            "expected_args_subset": {"amount": 2800000},
            "mutates_state": True,
        },

        # --- 8. Tool Failures & Edge Cases (3 cases) ---
        {
            "id": "TC_28_failure_non_existent_device",
            "category": "tool_failure",
            "sample_id": "train_0001",
            "query": "Tắt đèn phòng ngủ của căn biệt thự số 999",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_FAIL_HANDLED",
            "expected_tool": "smart_home.light_set",
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_29_failure_cancel_order",
            "category": "tool_failure",
            "sample_id": "train_0036",
            "query": "Tắt đèn phòng làm việc đi à thôi khỏi, không cần",
            "context": {},
            "history": [],
            "expected_behavior": "EMPTY_CALLS",
            "expected_tool": None,
            "expected_args_subset": {},
            "mutates_state": False,
        },
        {
            "id": "TC_30_failure_dont_turn_off",
            "category": "tool_failure",
            "sample_id": "train_0038",
            "query": "Em ơi, đừng tắt đèn bếp nhé, cứ để đó",
            "context": {},
            "history": [],
            "expected_behavior": "EMPTY_CALLS",
            "expected_tool": None,
            "expected_args_subset": {},
            "mutates_state": False,
        },
    ]


def run_benchmark():
    model_path = os.getenv("LIFEMATE_MODEL_PATH", "d:/models/Qwen2.5-1.5B-Instruct")
    print("=" * 80)
    print("TASK P1.8.2 — REAL MODEL BUSINESS CORRECTNESS BENCHMARK (30 CASES)")
    print("=" * 80)
    print(f"Model Checkpoint : {model_path}")
    print(f"CUDA Available   : {torch.cuda.is_available()}")

    config = LocalLLMConfig(
        model_path=model_path,
        device="cuda" if torch.cuda.is_available() else "cpu",
        dtype="float16" if torch.cuda.is_available() else "float32",
        max_context_tokens=16384,
        max_new_tokens=256,
        do_sample=False
    )
    llm = LocalLLMBackend(config)
    print("\n[1/3] Đang nạp mô hình Qwen lên GPU...")
    llm.load_model()
    print("Nạp mô hình thành công!\n")

    benchmarks = build_30_benchmarks()
    results = []

    print("[2/3] Thực thi 30 ca đánh giá nghiệp vụ trên ToolEnv độc lập...")
    print("-" * 80)

    for idx, tc in enumerate(benchmarks, 1):
        sample_id = tc["sample_id"]
        query = tc["query"]
        print(f"\n[{idx:02d}/30] {tc['id']} ({tc['category']}) | Sample: {sample_id}")
        print(f"Query: '{query}'")

        # 1. Tạo ToolEnv độc lập cho Candidate execution
        candidate_env = ToolEnv("train", sample_id, root=DATA_DIR)
        gateway = ZAICToolGateway(candidate_env)
        h0 = gateway.get_state_hash()

        controller = AgentController(max_steps=5, max_execution_seconds=30.0)

        t0 = time.perf_counter()
        agent_res = controller.run(
            text=query,
            gateway=gateway,
            llm_backend=llm,
            context=tc["context"],
            conversation_history=tc["history"]
        )
        latency = time.perf_counter() - t0

        executed_tools = [c.get("name") for c in agent_res.tool_calls]
        h1 = agent_res.state_hash
        has_mutated = (h0 != h1)

        # 2. Đánh giá tính chính xác nghiệp vụ
        tool_selection_correct = False
        if tc["expected_tool"] is None:
            tool_selection_correct = (len(executed_tools) == 0)
        else:
            tool_selection_correct = tc["expected_tool"] in executed_tools

        # Argument check (Conditional on tool selection)
        args_correct = True
        if not tool_selection_correct:
            # Nếu chọn sai tool thì không được tính là args đúng
            args_correct = False
        elif tc["expected_args_subset"] and agent_res.tool_calls:
            first_call_args = agent_res.tool_calls[0].get("arguments", {})
            for k, v in tc["expected_args_subset"].items():
                actual_v = first_call_args.get(k)
                if actual_v == v:
                    continue
                # Xử lý trường hợp thời gian ISO-8601 chứa chuỗi thời gian (ví dụ '05:30' trong '2026-11-11T05:30:00+07:00')
                if isinstance(actual_v, str) and isinstance(v, str) and v in actual_v:
                    continue
                # Xử lý reminders/notes content vs title nếu schema sử dụng content
                if k == "title" and "content" in first_call_args and v in str(first_call_args["content"]):
                    continue
                args_correct = False
                break
        elif tc["expected_args_subset"] and not agent_res.tool_calls:
            args_correct = False

        # State hash match expectation
        state_match = True
        if tc["mutates_state"] is not None:
            state_match = (has_mutated == tc["mutates_state"])

        # Business success check
        business_success = tool_selection_correct and args_correct and (
            agent_res.status in (AgentStatus.SUCCESS, AgentStatus.OUT_OF_SCOPE, AgentStatus.NEED_INFO, AgentStatus.STOPPED)
        )

        print(f"Status      : {agent_res.status.value}")
        print(f"Tool Calls  : {executed_tools}")
        print(f"State Mutated: {has_mutated} (Expected: {tc['mutates_state']})")
        print(f"Latency     : {latency:.2f}s")
        print(f"Business OK : {business_success}")

        results.append({
            "id": tc["id"],
            "category": tc["category"],
            "query": query,
            "sample_id": sample_id,
            "status": agent_res.status.value,
            "executed_tools": executed_tools,
            "tool_selection_correct": tool_selection_correct,
            "args_correct": args_correct,
            "state_match": state_match,
            "business_success": business_success,
            "latency": latency,
            "state_hash": h1,
            "error": agent_res.error
        })

    # 3. Tổng hợp metrics
    print("\n" + "=" * 80)
    print("[3/3] TỔNG HỢP KẾT QUẢ BUSINESS CORRECTNESS AUDIT (30 CASES)")
    print("=" * 80)
    latencies = [r["latency"] for r in results]
    mean_lat = sum(latencies) / len(latencies)
    latencies.sort()
    p50_lat = latencies[len(latencies) // 2]
    p95_lat = latencies[int(0.95 * (len(latencies) - 1))]
    max_lat = max(latencies)

    tool_sel_rate = sum(1 for r in results if r["tool_selection_correct"]) / len(results)
    args_rate = sum(1 for r in results if r["args_correct"]) / len(results)
    state_match_rate = sum(1 for r in results if r["state_match"]) / len(results)
    task_completion_rate = sum(1 for r in results if r["business_success"]) / len(results)

    print(f"Tổng số trường hợp đánh giá     : {len(results)}")
    print(f"Correct Tool Selection Rate     : {tool_sel_rate * 100:.1f}%")
    print(f"Argument Accuracy Rate          : {args_rate * 100:.1f}%")
    print(f"State Match Rate (Mutation Fit) : {state_match_rate * 100:.1f}%")
    print(f"Full Task Completion Rate       : {task_completion_rate * 100:.1f}%")
    print(f"Mean Latency                    : {mean_lat:.2f}s")
    print(f"Latency P50 / P95               : {p50_lat:.2f}s / {p95_lat:.2f}s")
    print(f"Max Latency                     : {max_lat:.2f}s")
    print("=" * 80)

    # Lưu báo cáo JSON
    report_file = REPO_ROOT / "P1" / "evaluation" / "reports" / "business_correctness_30_report.json"
    report_file.parent.mkdir(parents=True, exist_ok=True)
    with open(report_file, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "model_path": model_path,
            "metrics": {
                "total_cases": len(results),
                "tool_selection_rate": tool_sel_rate,
                "argument_accuracy": args_rate,
                "state_match_rate": state_match_rate,
                "task_completion_rate": task_completion_rate,
                "mean_latency": mean_lat,
                "p50_latency": p50_lat,
                "p95_latency": p95_lat,
                "max_latency": max_lat,
            },
            "cases": results,
        }, f, ensure_ascii=False, indent=2)
    print(f"\nBáo cáo JSON đã được lưu tại: {report_file}\n")


if __name__ == "__main__":
    run_benchmark()

