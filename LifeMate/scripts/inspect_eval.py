import json

nb = json.load(open("LifeMate/notebooks/00_evaluator_v2_latest_cloud.ipynb", encoding="utf-8"))
for i, c in enumerate(nb["cells"]):
    print(f"Cell {i} ({c['cell_type']}): {repr(c['source'][0][:60] if c['source'] else '')}")
