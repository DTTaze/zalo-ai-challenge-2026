import json

nb = json.load(open("LifeMate/notebooks/02_asr_inference_v2_latest_turbo_colab.ipynb", encoding="utf-8"))
for i, c in enumerate(nb["cells"]):
    print(f"Cell {i} ({c['cell_type']}): {repr(c['source'][0][:60] if c['source'] else '')}")
