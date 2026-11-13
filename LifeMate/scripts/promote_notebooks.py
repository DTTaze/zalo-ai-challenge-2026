import json
from pathlib import Path

# Update 03_agent_train_best.ipynb
p3 = Path("LifeMate/notebooks/best/03_agent_train_best.ipynb")
nb3 = json.load(open(p3, encoding="utf-8"))
for c in nb3["cells"]:
    if c["cell_type"] == "markdown":
        src = "".join(c["source"])
        if "# 🏆 03" in src:
            lines = src.split("\n")
            header = "# 🏆 03 - LifeMate Agent Training (BEST CURRENT - Public Score: 42.94000) 🏆\n\n> **Trạng thái:** Notebook huấn luyện Agent tốt nhất hiện tại (tạo ra Submission `SUB-008` đạt **42.94000** điểm Public Leaderboard).\n"
            rest = "\n".join(lines[3:])
            c["source"] = [header + rest]
    elif c["cell_type"] == "code":
        src = "".join(c["source"])
        if 'OUTPUT_LOCAL_DIR = Path("/content/checkpoint_experiment")' in src:
            src = src.replace('OUTPUT_LOCAL_DIR = Path("/content/checkpoint_experiment")', 'OUTPUT_LOCAL_DIR = Path("/content/checkpoint_best")')
            src = src.replace('OUTPUT_DRIVE_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_experiment")', 'OUTPUT_DRIVE_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best")')
            c["source"] = [src]
with open(p3, "w", encoding="utf-8") as f:
    json.dump(nb3, f, ensure_ascii=False, indent=1)
print("Updated 03_agent_train_best.ipynb")

# Update 04_agent_inference_best.ipynb
p4 = Path("LifeMate/notebooks/best/04_agent_inference_best.ipynb")
nb4 = json.load(open(p4, encoding="utf-8"))
for c in nb4["cells"]:
    if c["cell_type"] == "markdown":
        src = "".join(c["source"])
        if "# 🏆 04" in src:
            lines = src.split("\n")
            header = "# 🏆 04 - LifeMate Agent Inference (BEST CURRENT - Public Score: 42.94000) 🏆\n\n> **Trạng thái:** Notebook suy luận Agent tốt nhất hiện tại (tạo ra Submission `SUB-008` đạt **42.94000** điểm Public Leaderboard).\n"
            rest = "\n".join(lines[3:])
            c["source"] = [header + rest]
    elif c["cell_type"] == "code":
        src = "".join(c["source"])
        if 'AGENT_CHECKPOINT_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_experiment")' in src:
            src = src.replace(
                'AGENT_CHECKPOINT_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_experiment")',
                'AGENT_CHECKPOINT_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best")\n    if not AGENT_CHECKPOINT_DIR.exists():\n        _alt = Path("/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_experiment")\n        if _alt.exists():\n            AGENT_CHECKPOINT_DIR = _alt'
            )
            src = src.replace(
                'SUBMISSION_FILENAME = "sub_008_react_qwen4b_experiment.jsonl"',
                'SUBMISSION_FILENAME = "sub_008_react_qwen4b_best.jsonl"'
            )
            c["source"] = [src]
with open(p4, "w", encoding="utf-8") as f:
    json.dump(nb4, f, ensure_ascii=False, indent=1)
print("Updated 04_agent_inference_best.ipynb")
