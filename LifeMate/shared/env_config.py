from pathlib import Path
import sys
import os

# Đường dẫn gốc của Repository LifeMate
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Vị trí dữ liệu và zaic_tools môi trường
# Có thể override qua biến môi trường LIFEMATE_DATA_ROOT
_env_data_root = os.getenv("LIFEMATE_DATA_ROOT")
if _env_data_root:
    DATA_DIR = Path(_env_data_root).resolve()
else:
    DATA_DIR = PROJECT_ROOT / "Data" / "train+public_test"

TRAIN_SDK_DIR = DATA_DIR / "train"
PUBLIC_TEST_SDK_DIR = DATA_DIR / "public_test"

def is_dataset_available(split: str = "train") -> bool:
    """Kiểm tra xem dataset và SDK cho split có tồn tại hay không."""
    sdk_path = TRAIN_SDK_DIR if split == "train" else PUBLIC_TEST_SDK_DIR
    return sdk_path.exists() and (sdk_path / "zaic_tools").is_dir()

def setup_zaic_sdk(split: str = "train"):
    """
    Thêm SDK zaic_tools vào sys.path một cách an toàn mà không cần copy hay nhân bản mã nguồn SDK.
    split: 'train' hoặc 'public_test'
    """
    sdk_path = TRAIN_SDK_DIR if split == "train" else PUBLIC_TEST_SDK_DIR
    sdk_str = str(sdk_path)
    if sdk_str not in sys.path:
        sys.path.insert(0, sdk_str)

