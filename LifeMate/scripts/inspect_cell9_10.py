import json

nb = json.load(open("LifeMate/notebooks/03_agent_train_v2_react_colab.ipynb", encoding="utf-8"))
for i in [17, 18, 19, 20]:
    if i < len(nb["cells"]):
        print(f"=== Cell {i} ({nb['cells'][i]['cell_type']}) ===")
        print("".join(nb["cells"][i]["source"]))
