import json

nb_path = "LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb"
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Cell 2: pip install
print("=== Cell 2 (pip) ===")
print("".join(nb["cells"][4]["source"]))

# Cell 5: model load
print("=== Cell 5 (model) ===")
print("".join(nb["cells"][10]["source"]))
