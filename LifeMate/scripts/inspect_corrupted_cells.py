import json

with open("LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb", "r", encoding="utf-8") as f:
    nb = json.load(f)

print("=== CELL 8 ===")
print("".join(nb["cells"][8]["source"]))
print("=== CELL 10 ===")
print("".join(nb["cells"][10]["source"]))
