import json
from pathlib import Path

nb_path = Path("LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb")
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# CELL 8 (Code Cell 4 in UI)
cell_8_code = """class Config:
    SPLIT_NAME = "public_test"
    DATASET_DIR = DRIVE_DATASET_ROOT
    TEST_DIR = DATASET_DIR / SPLIT_NAME
    TEST_JSONL = TEST_DIR / "public_test.jsonl"
    CATALOG_JSON = TEST_DIR / "public_test_tools_catalog.json"
    
    # Ưu tiên nạp file ASR chuẩn (Large-v3-Turbo) từ Google Drive
    ASR_PREDICTIONS_PATH = Path("/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_002_whisper_large_v3_turbo.jsonl")
    if not ASR_PREDICTIONS_PATH.exists():
        for p in [
            Path("/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_predictions_turbo.jsonl"),
            Path("/content/drive/MyDrive/zaic-2026/lifemate/asr_predictions/asr_002_whisper_large_v3_turbo.jsonl"),
            Path("/content/asr_002_whisper_large_v3_turbo.jsonl"),
            Path("/content/asr_predictions_turbo.jsonl")
        ]:
            if p.exists():
                ASR_PREDICTIONS_PATH = p
                break
                
    BASE_MODEL = "Qwen/Qwen2.5-3B-Instruct"
    AGENT_CHECKPOINT_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best")
    
    SUBMISSION_LOCAL = Path("/content/submission_react_v4_react_sft.jsonl")
    SUBMISSION_DRIVE = Path("/content/drive/MyDrive/zaic-2026/lifemate/submissions/submission_react_v4_react_sft.jsonl")
    SUBMISSION_DRIVE.parent.mkdir(parents=True, exist_ok=True)
    
    MAX_REACT_STEPS = 6      # Tối đa 6 bước tương tác cho mỗi mẫu
    MAX_NEW_TOKENS = 256     # Đủ cho 1 lệnh gọi JSON đơn lẻ kèm arguments
    # Tối ưu riêng cho GPU NVIDIA L4 (Ada Lovelace): Áp dụng Native BFloat16 và Flash Attention / SDPA
    TORCH_DTYPE = torch.bfloat16

cfg = Config()
print("=" * 70)
print(f"ASR Input:      {cfg.ASR_PREDICTIONS_PATH}")
print(f"Base Model:     {cfg.BASE_MODEL}")
print(f"Max ReAct steps:{cfg.MAX_REACT_STEPS}")
print(f"Output Drive:   {cfg.SUBMISSION_DRIVE}")
print(f"Precision:      {cfg.TORCH_DTYPE} (Tối ưu riêng cho GPU NVIDIA L4)")
print("=" * 70)
"""
nb["cells"][8]["source"] = [line + "\n" for line in cell_8_code.split("\n")[:-1]] + [cell_8_code.split("\n")[-1]]

# CELL 10 (Code Cell 5 in UI)
cell_10_code = """print(f"Đang nạp mô hình {cfg.BASE_MODEL} tối ưu riêng cho GPU NVIDIA L4...")
tokenizer = AutoTokenizer.from_pretrained(cfg.BASE_MODEL, use_fast=True)

# Tối ưu hóa tải model: Native bfloat16, Flash Attention (SDPA), cố định trên cuda:0
model_kwargs = {
    "torch_dtype": cfg.TORCH_DTYPE,
    "device_map": {"": 0},
    "low_cpu_mem_usage": True
}

# Kiểm tra hỗ trợ Flash Attention 2
try:
    import flash_attn
    model_kwargs["attn_implementation"] = "flash_attention_2"
    print("✓ Kích hoạt Flash Attention 2 trên GPU L4!")
except ImportError:
    model_kwargs["attn_implementation"] = "sdpa"
    print("✓ Kích hoạt PyTorch SDPA (Scaled Dot-Product Attention) trên GPU L4!")

model = AutoModelForCausalLM.from_pretrained(cfg.BASE_MODEL, **model_kwargs)

if (cfg.AGENT_CHECKPOINT_DIR / "adapter_config.json").exists():
    print(f"Đang nạp LoRA Adapter từ {cfg.AGENT_CHECKPOINT_DIR}...")
    model = PeftModel.from_pretrained(model, str(cfg.AGENT_CHECKPOINT_DIR))
    print("✓ Đã nạp thành công LoRA Adapter!")
else:
    print("ℹ Sử dụng Base Model Qwen 2.5 3B (ReAct + 3 Chốt chặn Guardrail)")

model.eval()
print(f"✓ Mô hình Agent đã sẵn sàng trên GPU: {torch.cuda.get_device_name(0)}")
"""
nb["cells"][10]["source"] = [line + "\n" for line in cell_10_code.split("\n")[:-1]] + [cell_10_code.split("\n")[-1]]

# CELL 16 (Code Cell 8 in UI)
cell_16_code = """def collect_known_entity_ids(sample: dict) -> set[str]:
    \"\"\"Thu thập toàn bộ các entity ID đã xuất hiện trong context/history\"\"\"
    known_ids = set()
    # 1. Từ context.installed_apps state (nếu có)
    ctx = sample.get("context", {})
    apps = ctx.get("installed_apps", {})
    for app_name, app_data in apps.items():
        st = app_data.get("state", {})
        if isinstance(st, dict):
            for k, val in st.items():
                if isinstance(val, list):
                    for item in val:
                        if isinstance(item, dict) and "id" in item:
                            known_ids.add(str(item["id"]))
                            if "phone" in item:
                                known_ids.add(str(item["phone"]))
    # 2. Từ history tool_results và tool_calls
    for turn in sample.get("history", []):
        for tc in turn.get("tool_calls", []):
            for arg_k, arg_v in tc.get("arguments", {}).items():
                if (arg_k.endswith("_id") or arg_k in ("phone", "phone_number")) and arg_v:
                    known_ids.add(str(arg_v))
        for tr in turn.get("tool_results", []):
            if isinstance(tr, dict):
                for k, v in tr.items():
                    if isinstance(v, list):
                        for it in v:
                            if isinstance(it, dict) and "id" in it:
                                known_ids.add(str(it["id"]))
                                if "phone" in it:
                                    known_ids.add(str(it["phone"]))
                    elif isinstance(v, dict) and "id" in v:
                        known_ids.add(str(v["id"]))
                        if "phone" in v:
                            known_ids.add(str(v["phone"]))
    return known_ids

def extract_ids_from_observation(obs: dict) -> set[str]:
    \"\"\"Rút trích các ID thực tế trả về từ Observation sau lệnh Read\"\"\"
    new_ids = set()
    if not isinstance(obs, dict):
        return new_ids
    for k, v in obs.items():
        if isinstance(v, list):
            for it in v:
                if isinstance(it, dict) and "id" in it:
                    new_ids.add(str(it["id"]))
                    if "phone" in it:
                        new_ids.add(str(it["phone"]))
        elif isinstance(v, dict) and "id" in v:
            new_ids.add(str(v["id"]))
            if "phone" in v:
                new_ids.add(str(v["phone"]))
    return new_ids

def run_react_agent_on_sample(sample: dict, user_text: str, catalog: dict, split_name: str, root_dir: Path) -> dict:
    sample_id = sample["id"]
    try:
        env = ToolEnv(split_name, sample_id, root=str(root_dir))
    except Exception:
        return {"id": sample_id, "tool_calls": [], "state_hash": "0" * 64}

    ctx = sample.get("context", {})
    installed_apps = ctx.get("installed_apps", {})
    tools_schema = get_installed_tools(installed_apps, catalog)
    
    temporal_str = build_temporal_info(ctx.get("current_time", ""))
    user_prof = json.dumps(ctx.get("user_profile", {}), ensure_ascii=False)
    tools_str = json.dumps(tools_schema, ensure_ascii=False)
    
    # Khôi phục hội thoại lịch sử (bao gồm cả tool_calls và tool_results của assistant)
    history_str = ""
    for turn in sample.get("history", []):
        role = turn.get("role", "")
        t_text = turn.get("text", turn.get("content", ""))
        history_str += f"{role.upper()}: {t_text}\\n"
        if "tool_calls" in turn and turn["tool_calls"]:
            history_str += f"  (Tool calls: {json.dumps(turn['tool_calls'], ensure_ascii=False)})\\n"
        if "tool_results" in turn and turn["tool_results"]:
            history_str += f"  (Tool results: {json.dumps(turn['tool_results'], ensure_ascii=False)})\\n"
            
    base_user_prompt = (
        f"NGỮ CẢNH HỆ THỐNG:\\n{temporal_str}\\n- Profile: {user_prof}\\n\\n"
        f"DANH MỤC CÔNG CỤ ĐƯỢC PHÉP DÙNG:\\n{tools_str}\\n\\n"
        f"{FEW_SHOT_EXAMPLES}\\n\\n"
        f"LỊCH SỬ HỘI THOẠI:\\n{history_str}\\n"
        f"YÊU CẦU HIỆN TẠI CỦA NGƯỜI DÙNG: {user_text}\\n"
        "Hãy thực hiện bước đầu tiên:"
    )
    
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": base_user_prompt}
    ]
    
    # Bộ nhớ thu thập các ID thực thể đã biết
    known_entity_ids = collect_known_entity_ids(sample)
    executed_call_signatures = set()
    
    # Vòng lặp ReAct tương tác
    for step in range(cfg.MAX_REACT_STEPS):
        prompt_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(prompt_text, return_tensors="pt").to(model.device)
        
        with torch.inference_mode():
            with torch.autocast(device_type="cuda", dtype=cfg.TORCH_DTYPE):
                outputs = model.generate(
                    **inputs,
                    max_new_tokens=cfg.MAX_NEW_TOKENS,
                    do_sample=False,
                    pad_token_id=tokenizer.eos_token_id,
                    use_cache=True
                )
                
        prompt_len = inputs["input_ids"].shape[1]
        step_output = tokenizer.decode(outputs[0][prompt_len:], skip_special_tokens=True).strip()
        parsed = parse_step_output(step_output)
        
        del inputs, outputs
        
        tool_name = parsed.get("tool") or parsed.get("name") or ""
        # Nếu model quyết định kết thúc hoặc không có tên tool hợp lệ
        if parsed.get("finish") is True or not tool_name:
            break
            
        tool_args = sanitize_arguments(parsed.get("arguments", {}))
        call_sig = json.dumps({"name": tool_name, "arguments": tool_args}, sort_keys=True, ensure_ascii=False)
        
        # CHỐT CHẶN 1: Deduplication Guard (Chặn lặp lệnh trùng lặp hoàn toàn)
        if call_sig in executed_call_signatures:
            break
            
        # Tiền kiểm tra Schema Zero-Cost
        val_res = env.validate(tool_name, tool_args)
        if not val_res.get("ok"):
            messages.append({"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)})
            messages.append({"role": "user", "content": f"Lỗi schema: {val_res.get('error')}. Vui lòng sửa lại đối số hoặc chọn công cụ khác."})
            continue
            
        # CHỐT CHẶN 2: Read-before-Write Guard (Chặn bịa đặt ID chưa từng xuất hiện)
        # Nếu gọi tool write chứa tham số kết thúc bằng _id hoặc phone nhưng ID đó chưa từng thấy trong context/observation
        unseen_id_found = False
        unseen_param_info = ""
        tool_kind = env.kind(tool_name) if hasattr(env, "kind") else "write"
        if tool_kind == "write":
            for arg_key, arg_val in tool_args.items():
                if (arg_key.endswith("_id") or arg_key in ("phone", "phone_number")) and arg_val:
                    s_val = str(arg_val)
                    if s_val not in known_entity_ids:
                        unseen_id_found = True
                        unseen_param_info = f"{arg_key}='{arg_val}'"
                        break
                        
        if unseen_id_found:
            # Không gọi env.call() để bảo vệ self.calls và state_hash!
            messages.append({"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)})
            messages.append({"role": "user", "content": f"Lưu ý: ID thực thể {unseen_param_info} chưa có trong hệ thống. Hãy gọi công cụ tra cứu / đọc danh sách trước để lấy ID thực tế, hoặc kết thúc nếu không có."})
            continue
            
        # Thực thi và lấy Observation thực tế
        obs = env.call(tool_name, tool_args)
        executed_call_signatures.add(call_sig)
        
        # Cập nhật ID mới từ observation vào bộ nhớ known_entity_ids
        known_entity_ids.update(extract_ids_from_observation(obs))
        
        # CHỐT CHẶN 3: Dừng ngay lập tức sau sys.ask_missing_info
        if tool_name == "sys.ask_missing_info":
            break
            
        # Nạp Observation vào lịch sử hội thoại của Agent
        messages.append({"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)})
        obs_str = json.dumps(obs, ensure_ascii=False)
        if len(obs_str) > 1500:
            obs_str = obs_str[:1500] + "... (truncated)"
        messages.append({"role": "user", "content": f"Observation: {obs_str}\\nTiếp tục bước tiếp theo (hoặc finish):"})
        
    return {
        "id": sample_id,
        "tool_calls": env.get_tool_calls(),
        "state_hash": env.get_state_hash()
    }

print("Pipeline ReAct Agent (kèm 3 Chốt chặn Guardrail) đã sẵn sàng.")
"""
nb["cells"][16]["source"] = [line + "\n" for line in cell_16_code.split("\n")[:-1]] + [cell_16_code.split("\n")[-1]]

# Also clear old outputs of cell 8, 10, 16, 18, 20
for idx in [8, 10, 16, 18, 20]:
    if idx < len(nb["cells"]):
        nb["cells"][idx]["outputs"] = []
        nb["cells"][idx]["execution_count"] = None

with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=2)

print("Successfully fixed 04_agent_inference_v2_latest_react_colab.ipynb with UTF-8!")
