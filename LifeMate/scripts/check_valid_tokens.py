import json

train_path = "LifeMate/datasets/train+public_test/train/train.jsonl"
cat_path = "LifeMate/datasets/train+public_test/train/train_tools_catalog.json"
catalog = json.load(open(cat_path, encoding="utf-8"))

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
            if params and "properties" in params:
                clean_props = {}
                for k, v in params["properties"].items():
                    p = {"type": v.get("type", "string")}
                    if "enum" in v: p["enum"] = v["enum"]
                    clean_props[k] = p
                clean["parameters"] = {"type": "object", "properties": clean_props}
            tools.append(clean)
    return tools

# Rough character-based token estimate (1 token ≈ 3.5 chars for Vietnamese/JSON)
CHAR_PER_TOKEN = 3.5

valid_1536 = 0
valid_4096 = 0
total = 0

with open(train_path, "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip(): continue
        total += 1
        s = json.loads(line)
        ctx = s.get("context", {})
        apps = ctx.get("installed_apps", {})
        tools = get_installed_tools(apps, catalog)
        tools_str = json.dumps(tools, ensure_ascii=False)
        user_prof = json.dumps(ctx.get("user_profile", {}), ensure_ascii=False)
        curr_time = ctx.get("current_time", "")
        
        turn0_chars = len(tools_str) + len(user_prof) + len(curr_time) + len(s.get("audio_text", ""))
        turn0_tokens = turn0_chars / CHAR_PER_TOKEN
        
        if turn0_tokens < 1536:
            valid_1536 += 1
        if turn0_tokens < 4096:
            valid_4096 += 1

print(f"Total samples: {total}")
print(f"Samples with Turn 0 < 1536 tokens: {valid_1536} ({valid_1536/total*100:.1f}%)")
print(f"Samples with Turn 0 < 4096 tokens: {valid_4096} ({valid_4096/total*100:.1f}%)")
