import json

train_path = "LifeMate/datasets/train+public_test/train/train.jsonl"
cat_path = "LifeMate/datasets/train+public_test/train/train_tools_catalog.json"
catalog = json.load(open(cat_path, encoding="utf-8"))

def get_lean_tools(sample_apps: dict, catalog: dict) -> list[dict]:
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
                "description": t.get("description", "").split(".")[0].strip()
            }
            params = t.get("parameters", {})
            if params and "properties" in params:
                clean_props = {}
                for k, v in params["properties"].items():
                    p = {"type": v.get("type", "string")}
                    if "enum" in v: p["enum"] = v["enum"]
                    clean_props[k] = p
                clean_params = {"type": "object", "properties": clean_props}
                if "required" in params:
                    clean_params["required"] = params["required"]
                clean["parameters"] = clean_params
            tools.append(clean)
    return tools

CHAR_PER_TOKEN = 3.5

lens_tokens = []
with open(train_path, "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip(): continue
        s = json.loads(line)
        ctx = s.get("context", {})
        apps = ctx.get("installed_apps", {})
        tools = get_lean_tools(apps, catalog)
        tools_str = json.dumps(tools, ensure_ascii=False)
        user_prof = json.dumps(ctx.get("user_profile", {}), ensure_ascii=False)
        curr_time = ctx.get("current_time", "")
        
        full_text = tools_str + user_prof + curr_time + s.get("audio_text", "")
        lbl = s.get("label", {})
        calls = lbl.get("tool_calls", [])
        results = lbl.get("tool_results", [])
        for c, r in zip(calls, results):
            full_text += json.dumps(c, ensure_ascii=False) + json.dumps(r, ensure_ascii=False)
            
        t_count = len(full_text) / CHAR_PER_TOKEN
        lens_tokens.append(t_count)

print(f"Lean tokens - Min: {min(lens_tokens):.0f}, Max: {max(lens_tokens):.0f}, Avg: {sum(lens_tokens)/len(lens_tokens):.0f}")
print(f"Tokens < 3584: {sum(1 for x in lens_tokens if x < 3584)} / {len(lens_tokens)} ({sum(1 for x in lens_tokens if x < 3584)/len(lens_tokens)*100:.1f}%)")
print(f"Tokens < 4096: {sum(1 for x in lens_tokens if x < 4096)} / {len(lens_tokens)} ({sum(1 for x in lens_tokens if x < 4096)/len(lens_tokens)*100:.1f}%)")
