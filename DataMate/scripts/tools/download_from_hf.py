"""Script to download and extract databases from a Hugging Face Dataset repository.
Restores the exact local directory structure.

Usage:
    python DataMate/scripts/tools/download_from_hf.py --repo-id <username/stealth-repo-name> [--token <hf_token>] [--target-dir <dir>]

Example:
    python DataMate/scripts/tools/download_from_hf.py --repo-id myusername/enterprise-pos-benchmark-v1 --token hf_xxx
"""

import argparse
import os
import sys
import zipfile
from huggingface_hub import hf_hub_download

def download_and_extract(repo_id, token=None, target_dir="DataMate/databases"):
    print("=" * 70)
    print(f"[*] Đang tải dữ liệu từ Hugging Face repository: {repo_id}")
    print(f"[*] Thư mục đích giải nén: {target_dir}")
    print("=" * 70)
    
    os.makedirs(target_dir, exist_ok=True)
    
    try:
        downloaded_zip = hf_hub_download(
            repo_id=repo_id,
            filename="storage_vault.zip",
            repo_type="dataset",
            token=token
        )
        print(f"[✓] Đã tải xong tệp lưu trữ: {downloaded_zip}")
    except Exception as e:
        print(f"[!] Lỗi khi tải 'storage_vault.zip' từ repository '{repo_id}': {e}")
        print("    Lưu ý:")
        print("    - Nếu repository ở chế độ PRIVATE, hãy chắc chắn bạn đã truyền --token hoặc đặt HF_TOKEN.")
        print("    - Kiểm tra đúng tên repo_id.")
        sys.exit(1)
        
    print(f"[*] Đang giải nén và khôi phục đúng cấu trúc thư mục vào '{target_dir}'...")
    with zipfile.ZipFile(downloaded_zip, 'r') as zf:
        zf.extractall(target_dir)
        
    # Kiểm tra xác thực các file database sau khi giải nén
    sqlite_files = []
    for root, dirs, files in os.walk(target_dir):
        for f in files:
            if f.endswith('.sqlite'):
                rel = os.path.relpath(os.path.join(root, f), target_dir)
                sqlite_files.append(rel)
                
    print("\n" + "=" * 70)
    print(f"[✓] HOÀN TẤT: Đã khôi phục thành công {len(sqlite_files)} file SQLite tại '{target_dir}'!")
    print("=" * 70)
    for f in sorted(sqlite_files)[:10]:
        print(f"  - {f}")
    if len(sqlite_files) > 10:
        print(f"  ... và {len(sqlite_files) - 10} file khác.")
    print("\nHệ thống cơ sở dữ liệu đã sẵn sàng để truy vấn và suy luận!")

def main():
    parser = argparse.ArgumentParser(description="Tải và giải nén database từ Hugging Face Dataset về máy")
    parser.add_argument("--repo-id", type=str, default=os.getenv("HF_DATASET_REPO"),
                        help="Hugging Face Dataset repo ID (ví dụ: username/enterprise-pos-benchmark-v1)")
    parser.add_argument("--token", type=str, default=os.getenv("HF_TOKEN"),
                        help="Hugging Face API token (bắt buộc nếu repo private)")
    parser.add_argument("--target-dir", type=str, default="DataMate/databases",
                        help="Thư mục giải nén cục bộ (mặc định: DataMate/databases)")
                        
    args = parser.parse_args()
    
    if not args.repo_id:
        print("[!] Lỗi: Bạn cần cung cấp --repo-id")
        print("    Ví dụ: python DataMate/scripts/tools/download_from_hf.py --repo-id myname/enterprise-pos-benchmark-v1 --token hf_xxx")
        sys.exit(1)
        
    download_and_extract(
        repo_id=args.repo_id,
        token=args.token,
        target_dir=args.target_dir
    )

if __name__ == "__main__":
    main()
