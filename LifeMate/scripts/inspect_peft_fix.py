import json

nb_path = "LifeMate/notebooks/03_agent_train_v2_react_colab.ipynb"
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Cell 2: pip install
print("=== Cell 2 (pip) ===")
print("".join(nb["cells"][4]["source"]))

# Cell 8: load model
print("=== Cell 8 (model) ===")
print("".join(nb["cells"][16]["source"]))
