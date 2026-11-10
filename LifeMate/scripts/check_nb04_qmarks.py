import json

with open("LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb", "r", encoding="utf-8") as f:
    nb = json.load(f)

for idx, cell in enumerate(nb["cells"]):
    source_str = "".join(cell.get("source", []))
    q_count = source_str.count("?")
    if q_count > 3:
        print(f"Cell {idx} ({cell.get('cell_type')}) has {q_count} '?' characters")
