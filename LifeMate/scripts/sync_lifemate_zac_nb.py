import json
from pathlib import Path

nb_path = Path("LifeMate/notebooks/best/lifemate-zac-2026.ipynb")
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# 1. Read upgraded src/lifemate files
src_dir = Path("LifeMate/src/lifemate") if Path("LifeMate/src/lifemate").exists() else Path("src/lifemate")
package = {}
for py_file in sorted(src_dir.glob("*.py")):
    package[py_file.name] = py_file.read_text(encoding="utf-8")

print(f"Read {len(package)} files from src/lifemate: {list(package.keys())}")

# 2. Update Cell 04 (Configuration)
c4_src = "".join(nb["cells"][4]["source"])
c4_src = c4_src.replace('ORCHESTRATION = "E1P"', 'ORCHESTRATION = "E1P2"')
c4_src = c4_src.replace('ENABLE_ENSEMBLE = False', 'ENABLE_ENSEMBLE = True')
nb["cells"][4]["source"] = [c4_src]

# 3. Update Cell 08 (Embedded Package)
# We rebuild Cell 08 code to write the new package dictionary
cell_8_code = f"""import json
import shutil
import sys
from pathlib import Path

# Đóng gói toàn bộ source code của package `lifemate` (E1P2 Agent, ASR Fusion, RuntimeStateTracker, Ensemble)
package = {json.dumps(package, indent=2, ensure_ascii=False)}

pkg_dir = WORK_DIR / "src/lifemate"
pkg_dir.mkdir(parents=True, exist_ok=True)
for filename, content in package.items():
    (pkg_dir / filename).write_text(content, encoding="utf-8")

src_path = str((WORK_DIR / "src").resolve())
if src_path not in sys.path:
    sys.path.insert(0, src_path)

print(f"✓ Đã đóng gói thành công {len(package)} modules vào {{pkg_dir}} và thêm {{src_path}} vào sys.path!")
"""
nb["cells"][8]["source"] = [cell_8_code]

# 4. Save updated notebook
with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, indent=1, ensure_ascii=False)

print(f"✓ Đã đồng bộ thành công vào {nb_path}!")
