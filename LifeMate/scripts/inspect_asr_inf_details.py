import json

nb = json.load(open("LifeMate/notebooks/02_asr_inference_v2_latest_turbo_colab.ipynb", encoding="utf-8"))
print("=== CELL 6 ===")
print("".join(nb["cells"][6]["source"]))
print("=== CELL 8 ===")
print("".join(nb["cells"][8]["source"]))
print("=== CELL 10 ===")
print("".join(nb["cells"][10]["source"]))
