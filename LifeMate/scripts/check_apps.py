import json

train_catalog = json.load(open("LifeMate/datasets/train+public_test/train/train_tools_catalog.json", encoding="utf-8"))
test_catalog = json.load(open("LifeMate/datasets/train+public_test/public_test/public_test_tools_catalog.json", encoding="utf-8"))

def get_apps(cat):
    return set(a["id"] for a in cat.get("apps", []))

def get_tools(cat):
    tools = set()
    for a in cat.get("apps", []):
        for t in a.get("tools", []):
            tools.add(t["name"])
    return tools

train_apps = get_apps(train_catalog)
test_apps = get_apps(test_catalog)
print("Train apps count:", len(train_apps))
print("Test apps count:", len(test_apps))
print("Unseen apps in test:", test_apps - train_apps)

train_tools = get_tools(train_catalog)
test_tools = get_tools(test_catalog)
print("Train tools count:", len(train_tools))
print("Test tools count:", len(test_tools))
print("Unseen tools in test count:", len(test_tools - train_tools))
print("Unseen tools in test:", sorted(list(test_tools - train_tools)))
