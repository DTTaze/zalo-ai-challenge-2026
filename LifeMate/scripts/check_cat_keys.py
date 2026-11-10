import json
cat = json.load(open("LifeMate/datasets/train+public_test/train/train_tools_catalog.json", encoding="utf-8"))
print("Keys:", cat.keys())
if "apps" in cat:
    print("Apps type:", type(cat["apps"]))
    if isinstance(cat["apps"], list) and len(cat["apps"]) > 0:
        print("First app keys:", cat["apps"][0].keys(), cat["apps"][0].get("app"))
    elif isinstance(cat["apps"], dict):
        print("Apps dict keys:", list(cat["apps"].keys())[:5])
