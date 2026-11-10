"""Script to compress and upload databases to a Hugging Face Dataset repository.
NOTE: Uses an unindexed/disguised private repository to protect competition data.

Usage:
    python DataMate/scripts/tools/upload_to_hf.py --repo-id <username/stealth-repo-name> [--token <hf_token>]

Example:
    python DataMate/scripts/tools/upload_to_hf.py --repo-id myusername/enterprise-pos-benchmark-v1 --token hf_xxx
"""

import argparse
import os
import sys
import zipfile
from huggingface_hub import HfApi, create_repo

DEFAULT_STEALTH_REPO_NAME = "enterprise-pos-benchmark-v1"

def zip_folder(source_dir, output_zip_path):
    print(f"[*] Đang nén dữ liệu từ '{source_dir}' -> '{output_zip_path}'...")
    total_files = 0
    with zipfile.ZipFile(output_zip_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for root, dirs, files in os.walk(source_dir):
            for file in files:
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, source_dir)
                zf.write(file_path, rel_path)
                total_files += 1
    
    orig_size_mb = sum(
        os.path.getsize(os.path.join(r, f))
        for r, _, fls in os.walk(source_dir)
        for f in fls
    ) / (1024 * 1024)
    zip_size_mb = os.path.getsize(output_zip_path) / (1024 * 1024)
    print(f"[✓] Đã nén {total_files} files.")
    print(f"    Dung lượng gốc: {orig_size_mb:.1f} MB -> Sau khi nén: {zip_size_mb:.1f} MB (Tiết kiệm {100 - (zip_size_mb / orig_size_mb * 100):.1f}%)")

def upload_databases(repo_id, token=None, source_dir="DataMate/databases", private=True):
    if not os.path.exists(source_dir):
        print(f"[!] Lỗi: Thư mục nguồn '{source_dir}' không tồn tại.")
        sys.exit(1)
        
    api = HfApi(token=token)
    
    print(f"[*] Khởi tạo / kiểm tra Hugging Face repository '{repo_id}' (chế độ bảo mật private={private})...")
    create_repo(
        repo_id=repo_id,
        token=token,
        repo_type="dataset",
        private=private,
        exist_ok=True
    )
    
    zip_path = "DataMate/storage_vault.zip"
    try:
        zip_folder(source_dir, zip_path)
        
        print(f"[*] Đang tải '{zip_path}' lên Hugging Face repository '{repo_id}'...")
        api.upload_file(
            path_or_fileobj=zip_path,
            path_in_repo="storage_vault.zip",
            repo_id=repo_id,
            repo_type="dataset",
            token=token,
            commit_message="feat: sync enterprise benchmark storage vault"
        )
        print("\n" + "=" * 70)
        print(f"[✓] THÀNH CÔNG: Dữ liệu đã được bảo mật tại https://huggingface.co/datasets/{repo_id}")
        print(f"[✓] Chế độ Repository: PRIVATE (Chỉ bạn và người có token mới truy cập được)")
        print("=" * 70)
        print("[*] Lệnh cho thành viên nhóm kéo dữ liệu về máy:")
        print(f"    python DataMate/scripts/tools/download_from_hf.py --repo-id {repo_id} --token <TOKEN_CỦA_NHÓM>")
        print("=" * 70)
    finally:
        if os.path.exists(zip_path):
            os.remove(zip_path)
            print("[*] Đã dọn dẹp file zip tạm thời trên máy.")

def main():
    parser = argparse.ArgumentParser(description="Upload database lên Hugging Face Dataset (Bảo mật cho đội thi)")
    parser.add_argument("--repo-id", type=str, default=os.getenv("HF_DATASET_REPO"),
                        help=f"HF Dataset repo ID (ví dụ: username/{DEFAULT_STEALTH_REPO_NAME})")
    parser.add_argument("--token", type=str, default=os.getenv("HF_TOKEN"),
                        help="Hugging Face API write token (hoặc đặt biến môi trường HF_TOKEN)")
    parser.add_argument("--source-dir", type=str, default="DataMate/databases",
                        help="Thư mục nguồn (mặc định: DataMate/databases)")
                        
    args = parser.parse_args()
    
    if not args.repo_id:
        print("[!] Lỗi: Bạn cần cung cấp --repo-id")
        print(f"    Gợi ý tên ngụy trang bảo mật: your_username/{DEFAULT_STEALTH_REPO_NAME}")
        print("    Ví dụ: python DataMate/scripts/tools/upload_to_hf.py --repo-id myname/enterprise-pos-benchmark-v1 --token hf_xxx")
        sys.exit(1)
        
    upload_databases(
        repo_id=args.repo_id,
        token=args.token,
        source_dir=args.source_dir,
        private=True
    )

if __name__ == "__main__":
    main()
