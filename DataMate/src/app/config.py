"""Configuration and environment loader for DataMate."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]


def resolve_browser_profile(path: str | Path) -> Path:
    """Resolve relative profile names consistently, regardless of launch directory."""
    profile = Path(path).expanduser()
    return (profile if profile.is_absolute() else PROJECT_DIR / profile).resolve()


def _load_dotenv_file(env_path: Path) -> dict[str, str]:
    loaded: dict[str, str] = {}
    if not env_path.exists():
        return loaded
    for raw_line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        clean_key = key.strip()
        clean_val = val.strip().strip('"').strip("'")
        loaded[clean_key] = clean_val
    return loaded


def parse_api_keys(raw_keys: str) -> list[str]:
    """Parse comma/semicolon/whitespace-separated API keys preserving unique order."""
    normalized = raw_keys.replace(";", ",").replace("\n", ",")
    seen: set[str] = set()
    result: list[str] = []
    for part in normalized.split(","):
        key = part.strip().strip('"').strip("'")
        if key and key not in seen:
            seen.add(key)
            result.append(key)
    return result


@dataclass(frozen=True)
class DataMateConfig:
    llm_backend: str = "chatgpt_web"
    agent_mode: str = "tools"
    api_keys: list[str] = field(default_factory=list)
    base_url: str = "https://api.groq.com/openai/v1"
    model: str = "openai/gpt-oss-120b"
    temperature: float = 0.0
    seed: int = 42
    max_turns: int = 5
    max_question_steps: int = 6
    max_model_calls: int = 8
    question_timeout_sec: float = 900.0
    sandbox_timeout_sec: int = 60
    request_timeout_sec: float = 90.0
    worker_cooldown_sec: float = 90.0
    default_tpm_limit: int = 8000
    browser_profile_dir: Path = field(default_factory=lambda: PROJECT_DIR / ".chatgpt_profile_login")
    browser_channel: str = "chrome"
    guest_mode: bool = False
    chatgpt_url: str = "https://chatgpt.com/"
    vllm_base_url: str = "http://localhost:8000/v1"
    vllm_model: str = "Qwen/Qwen2.5-14B-Instruct-AWQ"
    vllm_api_key: str = "EMPTY"
    cache_dir: Path = field(default_factory=lambda: Path(tempfile.gettempdir()) / "datamate_cache")

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> DataMateConfig:
        dotenv_vars = _load_dotenv_file(env_file or (PROJECT_DIR / ".env"))
        raw_keys = os.environ.get("GROQ_API_KEY") or dotenv_vars.get("GROQ_API_KEY", "")
        keys = parse_api_keys(raw_keys)

        def _get(name: str, default: str) -> str:
            return os.environ.get(name) or dotenv_vars.get(name, default)

        cache_root = Path(_get("DATAMATE_CACHE_DIR", str(PROJECT_DIR / ".cache")))
        llm_backend = _get("DATAMATE_LLM_BACKEND", "chatgpt_web").strip().lower()
        default_cooldown = "2.0" if llm_backend in {"local_vllm", "vllm"} else "90.0"
        return cls(
            llm_backend=llm_backend,
            agent_mode=_get("DATAMATE_AGENT_MODE", "tools").strip().lower(),
            api_keys=keys,
            base_url=_get("GROQ_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/"),
            model=_get("GROQ_MODEL", "openai/gpt-oss-120b"),
            temperature=float(_get("DATAMATE_TEMPERATURE", "0.0")),
            seed=int(_get("DATAMATE_SEED", "42")),
            max_turns=int(_get("DATAMATE_MAX_TURNS", "5")),
            max_question_steps=int(_get("DATAMATE_MAX_QUESTION_STEPS", "6")),
            max_model_calls=int(_get("DATAMATE_MAX_MODEL_CALLS", "8")),
            question_timeout_sec=float(_get("DATAMATE_QUESTION_TIMEOUT", "900")),
            sandbox_timeout_sec=int(_get("DATAMATE_SANDBOX_TIMEOUT", "60")),
            request_timeout_sec=float(_get("DATAMATE_REQUEST_TIMEOUT", "180.0")),
            worker_cooldown_sec=float(_get("DATAMATE_WORKER_COOLDOWN_SEC", default_cooldown)),
            default_tpm_limit=int(_get("DATAMATE_TPM_LIMIT", "8000")),
            browser_profile_dir=resolve_browser_profile(_get("DATAMATE_BROWSER_PROFILE", ".chatgpt_profile_login")),
            browser_channel=_get("DATAMATE_BROWSER_CHANNEL", "chrome").strip().lower(),
            guest_mode=_get("DATAMATE_GUEST_MODE", "false").strip().lower() in {"1", "true", "yes"},
            chatgpt_url=_get("DATAMATE_CHATGPT_URL", "https://chatgpt.com/"),
            vllm_base_url=_get("DATAMATE_VLLM_URL", "http://localhost:8000/v1").rstrip("/"),
            vllm_model=_get("DATAMATE_VLLM_MODEL", "Qwen/Qwen2.5-14B-Instruct-AWQ"),
            vllm_api_key=_get("DATAMATE_VLLM_API_KEY", "EMPTY"),
            cache_dir=cache_root,
        )

