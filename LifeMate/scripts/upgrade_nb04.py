import json
from pathlib import Path

nb_path = Path("LifeMate/notebooks/experiments/04_agent_inference.ipynb")
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Read package files from src/lifemate
src_dir = Path("LifeMate/src/lifemate") if Path("LifeMate/src/lifemate").exists() else Path("src/lifemate")
package = {}
for py_file in sorted(src_dir.glob("*.py")):
    package[py_file.name] = py_file.read_text(encoding="utf-8")

# Cell 06: Config
new_cell_06_code = '''import os
import random
import numpy as np
import torch
from pathlib import Path

# ==============================================================================
# CẤU HÌNH SUY LUẬN AGENT v12 (CHỈNH SỬA TẠI ĐÂY)
# ==============================================================================
DRY_RUN = False              # True: chạy thử 5 mẫu | False: chạy toàn bộ 634 mẫu public_test
DRY_RUN_LIMIT = 5            # Số mẫu chạy thử khi DRY_RUN = True
ENABLE_ENSEMBLE = True       # True: Bật Domain-Aware 4-LoRA Voting (p2 + p1 + e1 + synth)
ORCHESTRATION = "E1P2"       # E1P2: Rules + History + Context + Calendar + Unseen Cart-to-Checkout + Pre-Call Guards
RETRY_CAP = 2                # Giới hạn 2 lần thử lại khi đọc rỗng
MAX_TURNS = 10               # Số lượt tương tác tối đa cho 1 câu
DEADLINE_PER_SAMPLE = 120.0  # Giới hạn thời gian (giây) cho GPU Tesla T4 / L4

# Đường dẫn Google Drive
DRIVE_ROOT = Path("/content/drive/MyDrive/zaic-2026/lifemate")
if not DRIVE_ROOT.exists():
    for p in [Path("/content/drive/MyDrive/zaic-2026"), Path("/content/drive/MyDrive")]:
        if p.exists():
            DRIVE_ROOT = p
            break

WORK_DIR = Path("/content")
OUTPUT_DIR = WORK_DIR / "result"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
SUBMISSION_PATH = OUTPUT_DIR / "submission.jsonl"

# Cố định Seed
SEED = 42
random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)

print("✓ Đã nạp cấu hình thực thi Agent v12!")
print(f"Ensemble: {ENABLE_ENSEMBLE} | Orchestration: {ORCHESTRATION} | Deadline: {DEADLINE_PER_SAMPLE}s")
'''
nb["cells"][6]["source"] = [new_cell_06_code]

# Cell 10: Embedded upgraded package
new_cell_10_code = f'''import sys
import shutil
from pathlib import Path

# Đóng gói toàn bộ mã nguồn `lifemate` v12 (E1P2 Agent, Pre-Call Sanitizer, RuntimeStateTracker, 4-LoRA Ensemble)
package = {json.dumps(package, indent=2, ensure_ascii=False)}

SRC_DIR = Path("/content/src")
PKG_DIR = SRC_DIR / "lifemate"
PKG_DIR.mkdir(parents=True, exist_ok=True)
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

for filename, content in package.items():
    (PKG_DIR / filename).write_text(content, encoding="utf-8")

print(f"✓ Đã sẵn sàng {{len(package)}} modules lifemate tại {{PKG_DIR}}!")
'''
nb["cells"][10]["source"] = [new_cell_10_code]

# Cell 14: vLLM Server Startup with 4-LoRA modules
new_cell_14_code = '''import os
import subprocess
import time
import urllib.request
import torch
from lifemate.llm import LocalChat

os.environ["LIFEMATE_SERVED_MODEL"] = "lifemate"
os.environ["LIFEMATE_ASR_DIR"] = str(ASR_DIR)
os.environ["LIFEMATE_ASR_THREADS"] = "4"
os.environ["LIFEMATE_DEADLINE"] = str(DEADLINE_PER_SAMPLE)
os.environ["LIFEMATE_ORCHESTRATION"] = ORCHESTRATION
os.environ["LIFEMATE_RETRY_CAP"] = str(RETRY_CAP)
os.environ["LIFEMATE_MAX_TURNS"] = str(MAX_TURNS)
os.environ["LIFEMATE_MERGE_SYSTEM"] = "1"
os.environ["LIFEMATE_LLM_EXTRA"] = '{"chat_template_kwargs": {"enable_thinking": false}}'

# Cấu hình LoRA modules cho vLLM
lora_modules = [f"lifemate={LORA_P1_DIR}"]
ensemble_spec = ["lifemate:E1P"]

# Kiểm tra nếu có LoRA p2 mới huấn luyện từ Notebook 03
LORA_P2_DIR = DRIVE_ROOT / "llm-lora-p2"
if not LORA_P2_DIR.exists():
    LORA_P2_DIR = Path("/content/llm_lora_p2")
if LORA_P2_DIR.exists():
    lora_modules.append(f"lifemate_p2={LORA_P2_DIR}")
    ensemble_spec.insert(0, "lifemate_p2:E1P2")  # p2 làm tie-breaker chính

if ENABLE_ENSEMBLE:
    lora_modules.extend([
        f"lifemate_e1={RELEASE_DIR / 'llm-lora-e1'}",
        f"lifemate_synth={RELEASE_DIR / 'llm-lora-synth'}",
    ])
    ensemble_spec.extend(["lifemate_e1:E1", "lifemate_synth:E1P2"])

os.environ["LIFEMATE_ENSEMBLE"] = ",".join(ensemble_spec) if ENABLE_ENSEMBLE else ""

def build_vllm_cmd(port: int) -> list[str]:
    cc_major = torch.cuda.get_device_capability(0)[0] if torch.cuda.is_available() else 8
    dtype_flags = ["--dtype", "half", "--enforce-eager"] if cc_major < 8 else []
    return [
        sys.executable, "-m", "vllm.entrypoints.openai.api_server",
        "--model", str(LLM_BASE_DIR),
        "--served-model-name", "base",
        "--host", "127.0.0.1",
        "--port", str(port),
        "--language-model-only",
        "--max-model-len", "16384",
        "--seed", "42",
        "--enable-auto-tool-choice",
        "--tool-call-parser", "qwen3_coder",
        "--reasoning-parser", "qwen3",
        "--enable-lora",
        "--max-lora-rank", "32",
        "--max-loras", str(len(lora_modules)),
        "--gpu-memory-utilization", "0.88",
        "--max-num-seqs", "4",
        *dtype_flags,
        "--lora-modules", *lora_modules,
    ]

def is_server_up(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False

log_path = WORK_DIR / f"vllm_port{VLLM_PORT}.log"
if not is_server_up(VLLM_PORT):
    cmd = build_vllm_cmd(VLLM_PORT)
    print(f"Đang khởi động vLLM Server trên port {VLLM_PORT}...")
    proc = subprocess.Popen(cmd, stdout=open(log_path, "w", encoding="utf-8"), stderr=subprocess.STDOUT)
    t0 = time.perf_counter()
    while not is_server_up(VLLM_PORT):
        if proc.poll() is not None:
            tail = log_path.read_text(encoding="utf-8", errors="replace")[-3000:]
            raise RuntimeError(f"vLLM server dừng đột ngột! Log:\n{tail}")
        if time.perf_counter() - t0 > 900:
            raise TimeoutError("Quá thời gian chờ vLLM khởi động!")
        time.sleep(5)
    print(f"✓ vLLM Server đã sẵn sàng sau {time.perf_counter() - t0:.1f}s!")
else:
    print(f"✓ vLLM Server port {VLLM_PORT} đã hoạt động từ trước!")

# Warm-up
print("Đang warm-up vLLM server...")
warmup_chat = LocalChat(f"http://127.0.0.1:{VLLM_PORT}/v1/chat/completions", os.environ["LIFEMATE_SERVED_MODEL"], timeout=240.0)
warmup_chat.complete([{"role": "user", "content": "xin chào"}], tools=[{"type": "function", "function": {"name": "sys__ask_missing_info", "parameters": {"type": "object"}}}])
print("✓ Warm-up hoàn tất!")
'''
nb["cells"][14]["source"] = [new_cell_14_code]

# Cell 16: Inference Execution with Precomputed ASR & Active Guards
new_cell_16_code = '''import json
from tqdm.auto import tqdm
from lifemate.docker_predict import Predictor
from lifemate.toolenv import new_env

# Nạp file transcript từ Notebook 02 nếu có
asr_dict = {}
candidates_asr = [
    DRIVE_ROOT / "asr_inference" / "asr_transcripts.jsonl",
    DRIVE_ROOT / "asr_inference" / "asr_006_gipformer_transcripts.jsonl",
    Path("/content/asr_transcripts.jsonl"),
    Path("/content/asr_006_gipformer_transcripts.jsonl"),
]
for p in candidates_asr:
    if p.exists():
        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    t_val = rec.get("audio_text") or rec.get("transcript") or rec.get("text")
                    if rec.get("id") and t_val:
                        asr_dict[rec["id"]] = t_val
                    if rec.get("audio") and t_val:
                        asr_dict[rec["audio"]] = t_val
        print(f"✓ Đã nạp {len(asr_dict)} câu nhận dạng từ {p}")
        break

llm_url = f"http://127.0.0.1:{VLLM_PORT}/v1/chat/completions"
predictor = Predictor(
    data=DATA_ROOT,
    llm_url=llm_url,
    model=os.environ["LIFEMATE_SERVED_MODEL"],
    asr_dir=Path(os.environ["LIFEMATE_ASR_DIR"]),
    deadline=float(os.environ["LIFEMATE_DEADLINE"]),
    max_turns=int(os.environ["LIFEMATE_MAX_TURNS"]),
    asr_dict=asr_dict,
)

all_samples = predictor.samples()
target_samples = all_samples[:DRY_RUN_LIMIT] if DRY_RUN else all_samples
print(f"Split: {predictor.split} | Tổng số mẫu: {len(all_samples)} | Số mẫu thực thi: {len(target_samples)}")

times = []
results = []
trace_log = OUTPUT_DIR / "trace.jsonl"

with open(SUBMISSION_PATH, "w", encoding="utf-8") as fout, open(trace_log, "w", encoding="utf-8") as ftrace:
    def log(kind: str, record: dict) -> None:
        ftrace.write(json.dumps({"kind": kind, **record}, ensure_ascii=False, default=str) + "\\n")
        
    for k, item in enumerate(tqdm(target_samples, desc="Agent Inference Loop"), 1):
        # Truyền ASR transcript trực tiếp
        custom_transcript = asr_dict.get(item["id"]) or asr_dict.get(item.get("audio"))
        row = predictor.predict(item, log=log, asr_text=custom_transcript)
        times.append(row["time"])
        results.append(row)
        fout.write(json.dumps(row, ensure_ascii=False) + "\\n")
        fout.flush()

print(f"✓ Đã hoàn tất {len(results)} mẫu! Thời gian trung bình: {sum(times)/len(times):.0f}ms/mẫu")
print(f"✓ File submission lưu tại: {SUBMISSION_PATH}")
'''
nb["cells"][16]["source"] = [new_cell_16_code]

with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, indent=1, ensure_ascii=False)

print(f"✓ Đã nâng cấp thành công {nb_path}!")
