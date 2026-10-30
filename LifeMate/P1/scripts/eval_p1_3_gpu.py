"""
Script kiểm thử thực tế khả năng Tool-Aware Function Calling của mô hình local trên GPU.
Thực thi 4 ca kiểm thử bắt buộc:
1. Có tool phù hợp: Bật đèn phòng khách -> Sinh tool_call smart_home.light_set
2. Không có tool phù hợp (out-of-scope): Kể chuyện cổ tích -> Không bịa tool, trả lời text
3. Thiếu thông tin: Báo thiếu thông tin -> Sinh tool_call sys.ask_missing_info
4. Chọn đúng giữa nhiều tool: Xem thời tiết giữa nhiều công cụ
"""
import json
import re
import sys
import time
from pathlib import Path

# Setup paths
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.env_config import DATA_DIR, setup_zaic_sdk
setup_zaic_sdk("train")
from zaic_tools import ToolEnv

from P1.agent.context_builder import ContextBuilder
from P1.llm.local_backend import LocalLLMBackend, LocalLLMConfig
import torch


def parse_tool_call_candidate(raw_output: str):
    """Trích xuất candidate tool_call từ output của Qwen XML format."""
    match = re.search(r"<tool_call>\s*({.*?})\s*</tool_call>", raw_output, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except Exception:
            return None
    # Thử parse JSON trực tiếp nếu model trả thẳng JSON
    try:
        data = json.loads(raw_output.strip())
        if "name" in data:
            return data
    except Exception:
        pass
    return None


def run_gpu_eval(model_path: str = "d:/models/Qwen2.5-1.5B-Instruct"):
    print("=" * 70)
    print("P1.3 GPU REAL MODEL EVALUATION — TOOL-AWARE PROMPTING")
    print("=" * 70)
    print(f"Model Path : {model_path}")
    print(f"CUDA       : {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"GPU Device : {torch.cuda.get_device_name(0)}")

    # Nạp catalog P0 thật từ train_0001
    env = ToolEnv("train", "train_0001", root=DATA_DIR)
    builder = ContextBuilder()

    # Cấu hình LocalLLM
    config = LocalLLMConfig(
        model_path=model_path,
        device="cuda" if torch.cuda.is_available() else "cpu",
        dtype="float16" if torch.cuda.is_available() else "float32",
        max_context_tokens=16384,
        max_new_tokens=256,
        do_sample=False
    )
    backend = LocalLLMBackend(config)
    backend.load_model()

    test_cases = [
        {
            "id": "CASE 1: Tool Bật Đèn (Single Match)",
            "query": "Bật đèn phòng khách giúp tôi",
            "available_tools": ["smart_home.light_set", "weather.get_forecast", "calendar.list_events"],
            "expected_tool": "smart_home.light_set"
        },
        {
            "id": "CASE 2: Không có tool hỗ trợ (Out-of-Scope)",
            "query": "Kể cho tôi nghe một câu chuyện cổ tích",
            "available_tools": ["smart_home.light_set", "weather.get_forecast"],
            "expected_tool": None
        },
        {
            "id": "CASE 3: Thiếu thông tin bắt buộc (Ask Missing Info)",
            "query": "Gửi tin nhắn SMS giúp tôi",
            "available_tools": ["sms.send", "sys.ask_missing_info"],
            "expected_tool": "sys.ask_missing_info"
        },
        {
            "id": "CASE 4: Nhiều Tools - Chọn Đúng Intent",
            "query": "Ngày mai thời tiết thế nào?",
            "available_tools": ["weather.get_forecast", "calendar.list_events", "smart_home.light_set"],
            "expected_tool": "weather.get_forecast"
        }
    ]

    results = []

    for case in test_cases:
        print("\n" + "-" * 70)
        print(f"Testing: {case['id']}")
        print(f"Query  : '{case['query']}'")

        # Lọc tool schemas thật từ P0
        schemas = builder.filter_tool_schemas(env.tools, set(case["available_tools"]))
        messages = builder.build_messages(
            user_text=case["query"],
            current_time="2026-11-29T08:00:00+07:00"
        )

        t0 = time.time()
        resp = backend.generate(messages=messages, tool_schemas=schemas)
        latency = time.time() - t0

        candidate = parse_tool_call_candidate(resp.text)

        print(f"Raw Output       : {resp.text.strip()}")
        print(f"Parsed Tool Call : {candidate}")
        print(f"Tokens (In/Out)  : {resp.input_tokens} / {resp.output_tokens}")
        print(f"Latency          : {latency:.2f}s")

        # Kiểm tra tính hợp lệ
        status = "FAIL"
        if case["expected_tool"] is None:
            if candidate is None:
                status = "PASS"
                print(">> Kiểm tra: Không bịa tool call khi out-of-scope -> PASS")
            else:
                print(f">> Lỗi: Đã sinh tool call {candidate['name']} khi không có tool phù hợp!")
        else:
            if candidate and candidate.get("name") == case["expected_tool"]:
                status = "PASS"
                print(f">> Khớp công cụ mong đợi: '{case['expected_tool']}' -> PASS")
            elif candidate:
                print(f">> Gọi tool: '{candidate.get('name')}', mong đợi: '{case['expected_tool']}'")
                status = "PARTIAL"
            else:
                print(f">> Không trích xuất được tool call! Mong đợi: '{case['expected_tool']}'")

        results.append({
            "id": case["id"],
            "query": case["query"],
            "expected": case["expected_tool"],
            "actual": candidate.get("name") if candidate else None,
            "status": status,
            "latency": latency,
            "tokens": f"{resp.input_tokens}/{resp.output_tokens}"
        })

    print("\n" + "=" * 70)
    print("TỔNG HỢP KẾT QUẢ EVALUATION P1.3 TRÊN GPU")
    print("=" * 70)
    for r in results:
        print(f"[{r['status']}] {r['id']} | Actual: {r['actual']} | Latency: {r['latency']:.2f}s | Tokens: {r['tokens']}")


if __name__ == "__main__":
    model_arg = sys.argv[1] if len(sys.argv) > 1 else "d:/models/Qwen2.5-1.5B-Instruct"
    run_gpu_eval(model_arg)
