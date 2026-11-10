import json

with open("LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb", "r", encoding="utf-8") as f:
    nb = json.load(f)

print("=== CELL 16 ===")
print("".join(nb["cells"][16]["source"]))
