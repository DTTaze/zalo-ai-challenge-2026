import json

train_path = "LifeMate/datasets/train+public_test/train/train.jsonl"
cat_path = "LifeMate/datasets/train+public_test/train/train_tools_catalog.json"
catalog = json.load(open(cat_path, encoding="utf-8"))

def get_compact_tools(sample_apps: dict, catalog: dict) -> list[dict]:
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
                "description": (t.get("description", "")[:100]).strip()
            }
            params = t.get("parameters", {})
            if params and "properties" in params:
                clean_props = {}
                for k, v in params["properties"].items():
                    p = {"type": v.get("type", "string")}
                    if "enum" in v: p["enum"] = v["enum"]
                    if "description" in v: p["description"] = v["description"][:60]
                    clean_props[k] = p
                clean_params = {"type": "object", "properties": clean_props}
                if "required" in params:
                    clean_params["required"] = params["required"]
                clean["parameters"] = clean_params
            tools.append(clean)
    return tools

lengths_compact = []
with open(train_path, "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip(): continue
        s = json.loads(line)
        ctx = s.get("context", {})
        apps = ctx.get("installed_apps", {})
        tools = get_compact_tools(apps, catalog)
        tools_str = json.dumps(tools, ensure_ascii=False)
        user_prof = json.dumps(ctx.get("user_profile", {}), ensure_ascii=False)
        curr_time = ctx.get("current_time", "")
        
        user_prompt = f"{curr_time} {user_prof} {tools_str} {s.get('audio_text', '')}"
        lengths_compact.append(len(user_prompt))

print(f"Compact User0 char len - Min: {min(lengths_compact)}, Max: {max(lengths_compact)}, Avg: {sum(lengths_compact)/len(lengths_compact):.0f}")
