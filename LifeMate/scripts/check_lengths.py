import json

train_path = "LifeMate/datasets/train+public_test/train/train.jsonl"
cat_path = "LifeMate/datasets/train+public_test/train/train_tools_catalog.json"
catalog = json.load(open(cat_path, encoding="utf-8"))

lengths = []
with open(train_path, "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip(): continue
        s = json.loads(line)
        # rough word count estimate
        text = json.dumps(s, ensure_ascii=False)
        lengths.append(len(text))

print(f"Max char length: {max(lengths)}, Avg char length: {sum(lengths)/len(lengths):.0f}")
