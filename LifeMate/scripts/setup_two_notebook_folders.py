import shutil
from pathlib import Path

nb_dir = Path("LifeMate/notebooks")
best_dir = nb_dir / "best"
exp_dir = nb_dir / "experiments"

best_dir.mkdir(parents=True, exist_ok=True)
exp_dir.mkdir(parents=True, exist_ok=True)

# 1. Move root best files to best/ directory
root_to_best_map = {
    "00_evaluator_best_cloud.ipynb": "00_evaluator_best.ipynb",
    "01_asr_train_best_turbo.ipynb": "01_asr_train_best.ipynb",
    "02_asr_inference_best_turbo.ipynb": "02_asr_inference_best.ipynb",
    "03_agent_train_best_react_sft.ipynb": "03_agent_train_best.ipynb",
    "04_agent_inference_best_react_sft.ipynb": "04_agent_inference_best.ipynb",
}

for src_name, dst_name in root_to_best_map.items():
    src_p = nb_dir / src_name
    dst_p = best_dir / dst_name
    if src_p.exists():
        if dst_p.exists():
            dst_p.unlink()
        shutil.move(str(src_p), str(dst_p))
        print(f"Moved {src_name} -> best/{dst_name}")

# 2. Standardize names in experiments/ directory (1 single active flow)
exp_rename_map = {
    "00_evaluator_experiment.ipynb": "00_evaluator_experiment.ipynb",
    "01_asr_train_v5_experiment.ipynb": "01_asr_train_experiment.ipynb",
    "02_asr_inference_v5_experiment.ipynb": "02_asr_inference_experiment.ipynb",
    "03_agent_train_v5_experiment.ipynb": "03_agent_train_experiment.ipynb",
    "04_agent_inference_v5_experiment.ipynb": "04_agent_inference_experiment.ipynb",
}

for src_name, dst_name in exp_rename_map.items():
    src_p = exp_dir / src_name
    dst_p = exp_dir / dst_name
    if src_p.exists() and src_name != dst_name:
        if dst_p.exists():
            dst_p.unlink()
        src_p.rename(dst_p)
        print(f"Renamed experiments/{src_name} -> experiments/{dst_name}")

print("\nFiles in best/:")
for p in sorted(best_dir.iterdir()):
    print(" ", p.name)

print("\nFiles in experiments/:")
for p in sorted(exp_dir.iterdir()):
    print(" ", p.name)

print("\nFiles in notebooks root:")
for p in sorted(nb_dir.iterdir()):
    print(" ", p.name, "(dir)" if p.is_dir() else "(file)")
