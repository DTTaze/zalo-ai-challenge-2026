from pathlib import Path
import sys
import os

# Đường dẫn gốc của Repository LifeMate
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Vị trí dữ liệu và zaic_tools môi trường (đặt tại root Data/)
DATA_DIR = PROJECT_ROOT / "Data" / "train+public_test"
TRAIN_SDK_DIR = DATA_DIR / "train"
PUBLIC_TEST_SDK_DIR = DATA_DIR / "public_test"

def setup_zaic_sdk(split: str = "train"):
    """
    Thêm SDK zaic_tools vào sys.path một cách an toàn mà không cần copy hay nhân bản mã nguồn SDK.
    split: 'train' hoặc 'public_test'
    """
    sdk_path = TRAIN_SDK_DIR if split == "train" else PUBLIC_TEST_SDK_DIR
    sdk_str = str(sdk_path)
    if sdk_str not in sys.path:
        sys.path.insert(0, sdk_str)

