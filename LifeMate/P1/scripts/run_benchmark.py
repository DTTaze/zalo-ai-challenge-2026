# CLI Runner cho he thong Benchmark P1 LifeMate
import argparse
import json
import logging
import os
import sys
from pathlib import Path

# Ensure utf-8 stdout/stderr on Windows console
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from P1.evaluation.dataset_loader import DatasetLoadStatus
from P1.evaluation.runner import EvalRunner, MockEvalLLM
from P1.llm.local_backend import LocalLLMBackend

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("run_benchmark")


def main():
    parser = argparse.ArgumentParser(description="LifeMate P1 Benchmark Runner")
    parser.add_argument(
        "--mode",
        type=str,
        default="mock",
        choices=["mock", "synthetic", "train", "model_only"],
        help="Chế độ benchmark: mock, synthetic, train, model_only",
    )
    parser.add_argument(
        "--model-path",
        type=str,
        default=None,
        help="Đường dẫn weights model hoặc repo HuggingFace. Nếu không cung cấp, dùng MockEvalLLM trừ khi mode train/model_only yêu cầu LLM.",
    )
    parser.add_argument(
        "--use-real-model",
        action="store_true",
        help="Bắt buộc tải model thật thay vì MockLLM.",
    )
    parser.add_argument(
        "--data-root",
        type=str,
        default=None,
        help="Thư mục dataset cuộc thi (override LIFEMATE_DATA_ROOT)",
    )
    parser.add_argument(
        "--max-samples",
        type=int,
        default=None,
        help="Giới hạn số lượng samples đánh giá",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="Thư mục lưu báo cáo benchmark",
    )

    args = parser.parse_args()

    mode = args.mode or os.getenv("LIFEMATE_EVAL_MODE", "mock")
    data_root = Path(args.data_root) if args.data_root else None
    output_dir = Path(args.output_dir) if args.output_dir else None

    # Khởi tạo backend LLM
    llm = None
    if args.use_real_model or args.model_path:
        model_target = args.model_path or os.getenv("LIFEMATE_MODEL_PATH", "d:/models/Qwen2.5-1.5B-Instruct")
        logger.info("Đang khởi tạo LocalLLMBackend với checkpoint: %s", model_target)
        from P1.llm.local_backend import LocalLLMConfig
        import torch
        config = LocalLLMConfig(
            model_path=model_target,
            device="cuda" if torch.cuda.is_available() else "cpu",
            dtype="float16" if torch.cuda.is_available() else "float32",
            max_context_tokens=16384,
            max_new_tokens=256,
            do_sample=False
        )
        try:
            llm = LocalLLMBackend(config=config)
            llm.load_model()
            logger.info("LocalLLMBackend nạp thành công trên %s!", config.device)
        except Exception as e:
            logger.error("Không thể load model thật: %s", e)
            print(f"BENCHMARK STATUS: BLOCKED: MODEL_UNAVAILABLE ({e})")
            sys.exit(1)
    else:
        logger.info("Chạy với MockEvalLLM cho chế độ test độc lập (không dùng LLM thật).")
        llm = MockEvalLLM()

    runner = EvalRunner(llm=llm, data_root=data_root, output_dir=output_dir)

    print(f"\n========================================================")
    print(f"  LIFEMATE P1 BENCHMARK - MODE: {mode.upper()}")
    print(f"========================================================\n")

    status, metrics, results = runner.run_benchmark(
        mode=mode,
        max_samples=args.max_samples,
        save_report=True,
    )

    if status == DatasetLoadStatus.BLOCKED:
        print(f"\n[BLOCKED] Dataset không khả dụng cho mode '{mode}'.")
        print("Vui lòng kiểm tra biến môi trường LIFEMATE_DATA_ROOT hoặc nạp dataset hợp lệ.\n")
        sys.exit(0)

    print("--------------------------------------------------------")
    print("  KẾT QUẢ TỔNG QUAN")
    print("--------------------------------------------------------")
    print(f"Tổng số cases:            {metrics.total_cases}")
    print(f"Số cases đã đánh giá:     {metrics.evaluated_cases}")
    print(f"Số cases bị blocked:      {metrics.blocked_cases}")
    print(f"Valid Tool Call Rate:     {metrics.valid_tool_call_rate * 100:.2f}%")
    if metrics.cases_with_ref_tools > 0:
        print(f"Correct Tool Selection:   {metrics.correct_tool_selection_rate * 100:.2f}% ({metrics.correct_tool_selection_count}/{metrics.cases_with_ref_tools})")
    if metrics.cases_with_ref_state_hash > 0:
        print(f"State Hash Match Rate:    {metrics.state_hash_match_rate * 100:.2f}% ({metrics.state_hash_matches}/{metrics.cases_with_ref_state_hash})")
    if metrics.missing_info_total > 0:
        print(f"Missing Info Accuracy:    {metrics.missing_info_accuracy * 100:.2f}% ({metrics.missing_info_correct}/{metrics.missing_info_total})")
    if metrics.oos_total > 0:
        print(f"Out-of-Scope Accuracy:    {metrics.oos_accuracy * 100:.2f}% ({metrics.oos_correct}/{metrics.oos_total})")
    print(f"Latency Mean:             {metrics.latency_mean:.4f}s")
    print(f"Latency P50 / P95:        {metrics.latency_p50:.4f}s / {metrics.latency_p95:.4f}s")
    if metrics.gpu_name:
        print(f"GPU:                      {metrics.gpu_name} (Peak VRAM: {metrics.peak_vram_mb:.1f} MB)")
    print("--------------------------------------------------------\n")


if __name__ == "__main__":
    main()
