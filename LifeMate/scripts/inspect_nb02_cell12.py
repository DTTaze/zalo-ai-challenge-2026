import json

nb = json.load(open("LifeMate/notebooks/02_asr_inference_v2_latest_turbo_colab.ipynb", encoding="utf-8"))
print("=== CELL 12 ===")
print("".join(nb["cells"][12]["source"]))
