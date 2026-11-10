import json
import glob

for path in sorted(glob.glob("LifeMate/notebooks/*.ipynb")):
    try:
        nb = json.load(open(path, encoding="utf-8"))
        print(f"OK: {path} (cells: {len(nb['cells'])})")
    except Exception as e:
        print(f"ERROR in {path}: {e}")
