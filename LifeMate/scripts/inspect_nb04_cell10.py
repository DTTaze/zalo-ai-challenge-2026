import json

nb_path = "LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb"
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

print("=== Cell 10 ===")
print("".join(nb["cells"][10]["source"]))
