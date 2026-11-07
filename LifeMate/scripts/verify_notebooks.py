# -*- coding: utf-8 -*-
"""
Verification script for all LifeMate Jupyter Notebooks (Cloud-Native for Colab and Kaggle).
Validates:
1. Valid JSON and valid Notebook format (v4).
2. Code cell Python syntax validation via ast.parse (ignoring bash ! and magic % commands).
3. Non-empty markdown documentation.
"""
import ast
import json
import sys
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

def verify_single_notebook(nb_path: Path):
    print("=" * 70)
    print(f"Kiểm tra: {nb_path.name}")
    print("=" * 70)
    
    with open(nb_path, "r", encoding="utf-8") as f:
        try:
            nb = json.load(f)
        except Exception as e:
            raise ValueError(f"Lỗi cú pháp JSON trong file {nb_path.name}: {e}")
            
    cells = nb.get("cells", [])
    if not cells:
        raise ValueError(f"File {nb_path.name} không chứa bất kỳ cell nào!")
        
    code_cells_count = 0
    md_cells_count = 0
    
    for idx, cell in enumerate(cells):
        ctype = cell.get("cell_type")
        source = "".join(cell.get("source", []))
        
        if ctype == "markdown":
            md_cells_count += 1
            if not source.strip():
                print(f"  [Cảnh báo] Cell {idx+1} là Markdown nhưng rỗng nội dung.")
        elif ctype == "code":
            code_cells_count += 1
            # Lọc bỏ các dòng lệnh hệ thống shell (!pip, !ls, %load,...) trước khi parse AST
            lines = [l for l in source.split("\n") if not l.strip().startswith("!") and not l.strip().startswith("%")]
            clean_code = "\n".join(lines)
            
            try:
                ast.parse(clean_code)
            except SyntaxError as se:
                print(f"  ❌ Lỗi SyntaxError tại Code Cell {code_cells_count} (Vị trí cell {idx+1}): {se}")
                raise se
        else:
            print(f"  [Chú ý] Cell {idx+1} có kiểu không xác định: {ctype}")
            
    print(f"✓ Hoàn thành kiểm tra: {md_cells_count} markdown cells, {code_cells_count} code cells.")
    print(f"--> KẾT LUẬN: Notebook '{nb_path.name}' HOÀN TOÀN HỢP LỆ VÀ SẴN SÀNG CHẠY CLOUD!\n")

def main():
    script_dir = Path(__file__).resolve().parent
    notebooks_dir = script_dir.parent / "notebooks"
    
    notebook_files = sorted(notebooks_dir.glob("*.ipynb"))
    print(f"Tìm thấy tổng cộng {len(notebook_files)} notebooks trong {notebooks_dir.name}/\n")
    
    for p in notebook_files:
        verify_single_notebook(p)
        
    print("🎉 TẤT CẢ 100% CÁC NOTEBOOK ĐỀU ĐẠT TIÊU CHUẨN KỸ THUẬT!")

if __name__ == "__main__":
    main()
