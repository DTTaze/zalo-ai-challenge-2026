import json
from pathlib import Path

train_jsonl = Path("LifeMate/datasets/train+public_test/train/train.jsonl")
catalog_json = Path("LifeMate/datasets/train+public_test/train/train_tools_catalog.json")

catalog = json.load(open(catalog_json, encoding="utf-8"))

def get_installed_tools(sample_apps: dict, catalog: dict) -> list[dict]:
    installed = set()
    for app_name, app_info in sample_apps.items():
        for t in app_info.get("tools", []):
            installed.add(t)
    installed.add("sys.ask_missing_info")
    
    tools = []
    all_tools = catalog.get("tools", [])
    if "apps" in catalog:
        for app in catalog["apps"]:
            all_tools.extend(app.get("tools", []))
            
    for t in all_tools:
        if t["name"] in installed:
            clean = {
                "name": t["name"],
                "description": t.get("description", ""),
                "kind": t.get("kind", "")
            }
            params = t.get("parameters", {})
            if params:
                clean_params = {"type": "object"}
                if "properties" in params:
                    clean_props = {}
                    for k, v in params["properties"].items():
                        p = {"type": v.get("type", "string")}
                        if "description" in v: p["description"] = v["description"]
                        if "enum" in v: p["enum"] = v["enum"]
                        if "x-ref" in v: p["x-ref"] = v["x-ref"]
                        if "format" in v: p["format"] = v["format"]
                        if "items" in v: p["items"] = v["items"]
                        clean_props[k] = p
                    clean_params["properties"] = clean_props
                if "required" in params:
                    clean_params["required"] = params["required"]
                if "x-one-of" in params:
                    clean_params["x-one-of"] = params["x-one-of"]
                clean["parameters"] = clean_params
            tools.append(clean)
    return tools

SYSTEM_PROMPT = """Bạn là LifeMate AI Agent - Trợ lý ảo thông minh điều khiển thiết bị qua công cụ.
Bạn hoạt động theo cơ chế ReAct (Suy luận & Tương tác từng bước):
1. Mỗi lượt, bạn chỉ được sinh ra DUY NHẤT một đối tượng JSON đại diện cho 1 lệnh gọi công cụ:
   {"tool": "tên_công_cụ", "arguments": {tham_số}}
2. Nếu bạn cần đọc thông tin (để lấy ID, kiểm tra thời tiết, tìm danh bạ), hãy gọi tool loại 'read' trước.
3. Khi nhận được kết quả Observation từ môi trường, hãy dùng ID thực tế đó để gọi lệnh tiếp theo.
4. Nếu yêu cầu đã hoàn tất, hoặc không có ứng dụng phù hợp (out of scope), hoặc sau khi kiểm tra điều kiện thấy không cần làm gì thêm, hãy xuất:
   {"finish": true}
5. Nếu thiếu thông tin bắt buộc hoặc có nhiều lựa chọn nhập nhằng, hãy gọi tool 'sys.ask_missing_info'.
CHÚ Ý: Chỉ xuất định dạng JSON, không giải thích thêm."""

sample_count = 0
dialogues = []

with open(train_jsonl, "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip(): continue
        sample = json.loads(line)
        sample_count += 1
        
        ctx = sample.get("context", {})
        installed_apps = ctx.get("installed_apps", {})
        tools_schema = get_installed_tools(installed_apps, catalog)
        tools_str = json.dumps(tools_schema, ensure_ascii=False)
        user_prof = json.dumps(ctx.get("user_profile", {}), ensure_ascii=False)
        curr_time = ctx.get("current_time", "")
        
        history_str = ""
        for turn in sample.get("history", []):
            role = turn.get("role", "")
            t_text = turn.get("text", turn.get("content", ""))
            history_str += f"{role.upper()}: {t_text}\n"
            if "tool_calls" in turn and turn["tool_calls"]:
                history_str += f"  (Tool calls: {json.dumps(turn['tool_calls'], ensure_ascii=False)})\n"
            if "tool_results" in turn and turn["tool_results"]:
                history_str += f"  (Tool results: {json.dumps(turn['tool_results'], ensure_ascii=False)})\n"
                
        user_text = sample.get("audio_text", "")
        
        base_user_prompt = (
            f"NGỮ CẢNH HỆ THỐNG:\n- Thời gian: {curr_time}\n- Profile: {user_prof}\n\n"
            f"DANH MỤC CÔNG CỤ ĐƯỢC PHÉP DÙNG:\n{tools_str}\n\n"
            f"LỊCH SỬ HỘI THOẠI:\n{history_str}\n"
            f"YÊU CẦU HIỆN TẠI CỦA NGƯỜI DÙNG: {user_text}\n"
            "Hãy thực hiện bước đầu tiên:"
        )
        
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": base_user_prompt}
        ]
        
        lbl = sample.get("label", {})
        calls = lbl.get("tool_calls", [])
        results = lbl.get("tool_results", [])
        
        if not calls:
            messages.append({"role": "assistant", "content": '{"finish": true}'})
        else:
            for step_idx, (c, r) in enumerate(zip(calls, results)):
                asst_reply = json.dumps({"tool": c["name"], "arguments": c["arguments"]}, ensure_ascii=False)
                messages.append({"role": "assistant", "content": asst_reply})
                obs_str = json.dumps(r, ensure_ascii=False)
                if len(obs_str) > 1500:
                    obs_str = obs_str[:1500] + "... (truncated)"
                user_step_prompt = f"Observation: {obs_str}\nTiếp tục bước tiếp theo (hoặc finish):"
                messages.append({"role": "user", "content": user_step_prompt})
            messages.append({"role": "assistant", "content": '{"finish": true}'})
            
        dialogues.append(messages)
        if sample_count <= 2:
            print(f"Sample {sample['id']} turns count: {len(messages)}")
            for m in messages:
                print(f"  [{m['role']}]: {m['content'][:60]}...")

print(f"Total processed dialogues: {len(dialogues)}")
