import shutil
from pathlib import Path

exp_dir = Path("LifeMate/notebooks/experiments")
best_dir = Path("LifeMate/notebooks/best")

pairs = [
    ("01_train_asr.ipynb", "01_asr_train_best.ipynb"),
    ("02_asr_inference.ipynb", "02_asr_inference_best.ipynb"),
    ("03_agent_train.ipynb", "03_agent_train_best.ipynb"),
    ("04_agent_inference.ipynb", "04_agent_inference_best.ipynb"),
]

for src_name, dest_name in pairs:
    src = exp_dir / src_name
    dest = best_dir / dest_name
    shutil.copyfile(src, dest)
    print(f"✓ Copied {src} -> {dest}")

print("All best notebooks synchronized successfully!")
