"""
Dataset loader cho hệ thống đánh giá P1 LifeMate.
Hỗ trợ độc lập vị trí dataset:
- Mode mock: Trả về cases mock tối thiểu trong code, không cần external files.
- Mode synthetic: Đọc từ data_local/synthetic/synthetic_cases.jsonl.
- Mode train: Sử dụng SDK zaic_tools và train dataset khi có sẵn hợp lệ.
- Mode model_only: Sử dụng synthetic cases hoặc train prompts để đánh giá LLM mà không thực thi tool.
Nếu dataset bị thiếu đối với chế độ yêu cầu (ví dụ train), loader báo BLOCKED chứ không crash và không fake PASS.
"""
from dataclasses import dataclass, field
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from shared.env_config import PROJECT_ROOT, is_dataset_available

logger = logging.getLogger(__name__)


@dataclass
class EvalCase:
    case_id: str
    user_text: str
    available_tools: List[str]
    context: Dict[str, Any] = field(default_factory=dict)
    history: List[Dict[str, str]] = field(default_factory=list)
    category: str = "general"
    expected_behavior: Optional[str] = None
    expected_tool_calls: Optional[List[Dict[str, Any]]] = None
    expected_state_hash: Optional[str] = None
    env_instance: Any = None  # Gán ToolEnv instance nếu chạy với real ToolEnv


class DatasetLoadStatus:
    READY = "READY"
    BLOCKED = "BLOCKED: DATASET_UNAVAILABLE"


class EvalDatasetLoader:
    def __init__(self, data_root: Optional[Path] = None):
        if data_root is not None:
            self.data_root = Path(data_root).resolve()
        else:
            env_override = os.getenv("LIFEMATE_DATA_ROOT")
            if env_override:
                self.data_root = Path(env_override).resolve()
            else:
                self.data_root = PROJECT_ROOT / "Data" / "train+public_test"

        self.synthetic_path = PROJECT_ROOT / "data_local" / "synthetic" / "synthetic_cases.jsonl"
        self.fallback_synthetic_path = PROJECT_ROOT / "P1" / "evaluation" / "holdout" / "synthetic_cases_fallback.json"

    def load_mock_cases(self) -> List[EvalCase]:
        """Tạo sẵn fixture mock nhỏ trong code, không cần external file hay GPU."""
        return [
            EvalCase(
                case_id="mock_01_single",
                user_text="Bật đèn phòng khách",
                available_tools=["smart_home_set_light"],
                category="single_action",
                expected_behavior="TOOL_CALL",
                expected_tool_calls=[{"name": "smart_home_set_light", "arguments": {"room": "phòng khách", "state": "on"}}],
            ),
            EvalCase(
                case_id="mock_02_missing",
                user_text="Chuyển tiền cho tôi",
                available_tools=["banking_transfer"],
                category="missing_info",
                expected_behavior="NEED_INFO",
                expected_tool_calls=[],
            ),
            EvalCase(
                case_id="mock_03_oos",
                user_text="Kể chuyện cổ tích cho tôi nghe",
                available_tools=["smart_home_set_light"],
                category="out_of_scope",
                expected_behavior="OUT_OF_SCOPE",
                expected_tool_calls=[],
            ),
        ]

    def load_synthetic_cases(self, file_path: Optional[Path] = None) -> Tuple[str, List[EvalCase]]:
        """Đọc danh sách synthetic cases từ file JSONL cục bộ hoặc fallback file JSON."""
        target_path = Path(file_path) if file_path else self.synthetic_path
        if not target_path.exists():
            if not file_path and self.fallback_synthetic_path.exists():
                target_path = self.fallback_synthetic_path
            else:
                logger.warning("Synthetic dataset không tìm thấy tại: %s", target_path)
                return DatasetLoadStatus.BLOCKED, []

        cases = []
        try:
            if target_path.suffix == ".json":
                with open(target_path, "r", encoding="utf-8") as f:
                    raw_items = json.load(f)
                for line_idx, item in enumerate(raw_items, start=1):
                    case = EvalCase(
                        case_id=item.get("case_id", f"syn_{line_idx:03d}"),
                        user_text=item.get("user_text", ""),
                        available_tools=item.get("available_tools", []),
                        context=item.get("context", {}),
                        history=item.get("history", []),
                        category=item.get("category", "synthetic"),
                        expected_behavior=item.get("expected_behavior"),
                        expected_tool_calls=item.get("expected_tool_calls"),
                        expected_state_hash=item.get("expected_state_hash"),
                    )
                    cases.append(case)
                return DatasetLoadStatus.READY, cases

            with open(target_path, "r", encoding="utf-8") as f:
                for line_idx, line in enumerate(f, start=1):
                    line_clean = line.strip()
                    if not line_clean:
                        continue
                    item = json.loads(line_clean)
                    case = EvalCase(
                        case_id=item.get("case_id", f"syn_{line_idx:03d}"),
                        user_text=item.get("user_text", ""),
                        available_tools=item.get("available_tools", []),
                        context=item.get("context", {}),
                        history=item.get("history", []),
                        category=item.get("category", "synthetic"),
                        expected_behavior=item.get("expected_behavior"),
                        expected_tool_calls=item.get("expected_tool_calls"),
                        expected_state_hash=item.get("expected_state_hash"),
                    )
                    cases.append(case)
            return DatasetLoadStatus.READY, cases
        except Exception as e:
            logger.exception("Lỗi khi đọc file synthetic dataset: %s", e)
            return f"ERROR: {str(e)}", []

    def check_train_availability(self) -> bool:
        """Kiểm tra train dataset và zaic_tools có sẵn qua env_config."""
        return is_dataset_available("train")

    def load_train_cases(self, max_samples: Optional[int] = 10) -> Tuple[str, List[EvalCase]]:
        """
        Nạp cases từ train environment thông qua SDK zaic_tools hợp lệ.
        Nếu không có dataset, trả về status BLOCKED rõ ràng mà không crash.
        """
        if not self.check_train_availability():
            return DatasetLoadStatus.BLOCKED, []

        try:
            from shared.env_config import setup_zaic_sdk
            setup_zaic_sdk("train")
            from zaic_tools import ToolEnv
        except ImportError as e:
            logger.warning("Không thể import ToolEnv từ SDK train: %s", e)
            return DatasetLoadStatus.BLOCKED, []

        cases: List[EvalCase] = []
        # Danh sách sample id tìm thấy hợp lệ
        train_env_dir = self.data_root / "train" / "train_environment"
        if not train_env_dir.is_dir():
            return DatasetLoadStatus.BLOCKED, []

        sample_dirs = sorted([p.name for p in train_env_dir.iterdir() if p.is_dir()])
        if max_samples:
            sample_dirs = sample_dirs[:max_samples]

        for s_id in sample_dirs:
            try:
                # Khởi tạo ToolEnv theo contract SDK: ToolEnv("train", sample_id, root=self.data_root)
                env = ToolEnv("train", s_id, root=self.data_root)
                allowed = getattr(env, "allowed", None)
                tools_list = list(allowed.keys()) if isinstance(allowed, dict) else (list(allowed) if allowed else [])
                
                # Tạo EvalCase với ToolEnv thật
                case = EvalCase(
                    case_id=s_id,
                    user_text=f"Thực hiện tác vụ trong sample {s_id}",
                    available_tools=tools_list,
                    category="real_train",
                    env_instance=env,
                )
                cases.append(case)
            except Exception as e:
                logger.debug("Bỏ qua sample %s do lỗi khởi tạo env: %s", s_id, e)
                continue

        if not cases:
            return DatasetLoadStatus.BLOCKED, []

        return DatasetLoadStatus.READY, cases
