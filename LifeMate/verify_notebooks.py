# -*- coding: utf-8 -*-
import json
import ast
import sys
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

def test_notebook(nb_path):
    print(f"\n==========================================")
    print(f"Kiểm tra: {nb_path.name}")
    print(f"==========================================")
    with open(nb_path, "r", encoding="utf-8") as f:
        nb = json.load(f)
        
    cells = nb["cells"]
    print(f"Tổng số cells: {len(cells)}")
    
    is_colab = "colab" in nb_path.name
    
    if not is_colab:
        # Kiểm tra chuẩn hóa nghiêm ngặt các notebook baseline Kaggle
        cell_idx = 1
        for i in range(0, len(cells), 2):
            md = cells[i]
            code = cells[i+1] if i+1 < len(cells) else None
            
            assert md["cell_type"] == "markdown", f"Lỗi: Cell {i+1} phải là markdown!"
            md_text = "".join(md["source"]).strip()
            expected_prefix = f"### Cell {cell_idx} - "
            assert md_text.startswith(expected_prefix), f"Lỗi header markdown tại cell {i+1}: '{md_text}' không bắt đầu bằng '{expected_prefix}'"
            
            assert code is not None, f"Lỗi: Thiếu code cell sau markdown cell {i+1}!"
            assert code["cell_type"] == "code", f"Lỗi: Cell {i+2} phải là code cell!"
            
            code_text = "".join(code["source"])
            clean_code = "\n".join([line for line in code_text.split("\n") if not line.strip().startswith("!") and not line.strip().startswith("%")])
            try:
                ast.parse(clean_code)
            except SyntaxError as e:
                print(f"SyntaxError tại Cell Code {cell_idx}: {e}")
                raise e
                
            print(f"  ✓ Cell {cell_idx}: {md_text.splitlines()[0]}")
            cell_idx += 1
    else:
        # Kiểm tra toàn bộ code cells cho Colab notebooks
        code_count = 0
        for idx, cell in enumerate(cells):
            if cell["cell_type"] == "code":
                code_count += 1
                code_text = "".join(cell["source"])
                clean_code = "\n".join([line for line in code_text.split("\n") if not line.strip().startswith("!") and not line.strip().startswith("%")])
                try:
                    ast.parse(clean_code)
                except SyntaxError as e:
                    print(f"SyntaxError tại Colab Cell {idx+1}: {e}")
                    raise e
                print(f"  ✓ Colab Code Cell {code_count}: Cú pháp hợp lệ")
                
    print(f"--> Notebook {nb_path.name}: HỢP LỆ HOÀN TOÀN 100%!")

if __name__ == "__main__":
    script_dir = Path(__file__).resolve().parent
    nb_dir = script_dir / "notebooks"
    for p in sorted(nb_dir.glob("*.ipynb")):
        test_notebook(p)
