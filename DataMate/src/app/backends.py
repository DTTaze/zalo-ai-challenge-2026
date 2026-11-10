"""Backend composition, kept separate from batch scheduling and persistence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Protocol

from src.app.config import DataMateConfig


class LanguageModelClient(Protocol):
    async def chat_completion(self, messages: list[dict[str, Any]], **kwargs: Any) -> Any: ...

    async def close(self) -> None: ...

    def summary_stats(self) -> list[dict[str, Any]]: ...


@dataclass
class CountingClient:
    """Count per-question model requests while delegating provider lifecycle."""

    inner: LanguageModelClient
    calls: int = 0

    async def chat_completion(self, messages: list[dict[str, Any]], **kwargs: Any) -> Any:
        self.calls += 1
        return await self.inner.chat_completion(messages, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)


@dataclass
class BackendRuntime:
    client: LanguageModelClient
    solver: Callable[..., Any]
    workers: int
    label: str


class BackendFactory(Protocol):
    def create(self, config: DataMateConfig, concurrency: int | None) -> BackendRuntime: ...


class DefaultBackendFactory:
    """Compose existing providers without changing their inference behaviour."""

    def create(self, config: DataMateConfig, concurrency: int | None) -> BackendRuntime:
        from src.agents.agent import solve_question

        if config.agent_mode not in {"tools", "code"}:
            raise ValueError(f"Unsupported agent mode: {config.agent_mode!r}")
        if config.worker_cooldown_sec < 0:
            raise ValueError("worker_cooldown_sec must be nonnegative")
        if concurrency is not None and concurrency < 1:
            raise ValueError("concurrency must be positive")

        if config.llm_backend == "chatgpt_web":
            from src.providers.chatgpt_web import ChatGPTWebClient
            from src.agents.tool_agent import solve_question_tool_first

            client = ChatGPTWebClient(
                profile_dir=config.browser_profile_dir,
                browser_channel=config.browser_channel,
                chatgpt_url=config.chatgpt_url,
                response_timeout_sec=config.request_timeout_sec * 4,
                guest_mode=config.guest_mode,
            )
            solver = solve_question_tool_first if config.agent_mode == "tools" else solve_question
            label = "ChatGPT Web (guest)" if config.guest_mode else "ChatGPT Web (Plus)"
            return BackendRuntime(client, solver, 1 if config.guest_mode else (concurrency or 1),
                                  f"{label} / {config.agent_mode}")
        if config.llm_backend == "groq":
            from src.providers.groq_pool import GroqKeyPool
            from src.agents.tool_agent import solve_question_tool_first

            client = GroqKeyPool(
                api_keys=config.api_keys,
                base_url=config.base_url,
                model=config.model,
                default_tpm_limit=config.default_tpm_limit,
                request_timeout_sec=config.request_timeout_sec,
            )
            solver = solve_question_tool_first if config.agent_mode == "tools" else solve_question
            return BackendRuntime(client, solver,
                                  concurrency or max(1, min(len(config.api_keys), 6)),
                                  f"Groq ({config.model}) / {config.agent_mode}")
        if config.llm_backend in {"local_vllm", "vllm"}:
            from src.providers.local_vllm import LocalVLLMClient
            from src.agents.tool_agent import solve_question_tool_first

            client = LocalVLLMClient(
                base_url=config.vllm_base_url,
                model=config.vllm_model,
                api_key=config.vllm_api_key,
                request_timeout_sec=config.request_timeout_sec,
            )
            solver = solve_question_tool_first if config.agent_mode == "tools" else solve_question
            workers = concurrency or 2
            return BackendRuntime(
                client, solver, workers, f"vLLM ({config.vllm_model}) at {config.vllm_base_url} / {config.agent_mode}"
            )
        raise ValueError(f"Unsupported DATAMATE_LLM_BACKEND: {config.llm_backend!r}")
