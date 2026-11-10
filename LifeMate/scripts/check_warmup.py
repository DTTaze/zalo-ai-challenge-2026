import json

nb3 = json.load(open("LifeMate/notebooks/03_agent_train_v2_react_colab.ipynb", encoding="utf-8"))
for i, c in enumerate(nb3["cells"]):
    src = "".join(c["source"])
    if "warmup_ratio" in src:
        print(f"nb3 cell {i} has warmup_ratio")

nb1 = json.load(open("LifeMate/notebooks/01_asr_train_v2_turbo_colab.ipynb", encoding="utf-8"))
for i, c in enumerate(nb1["cells"]):
    src = "".join(c["source"])
    if "warmup_ratio" in src:
        print(f"nb1 cell {i} has warmup_ratio")
