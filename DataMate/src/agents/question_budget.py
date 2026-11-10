"""One per-question budget shared by tool planning, repair, and Python fallback."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any


class QuestionBudgetExceeded(RuntimeError):
    """The question has exhausted its step, model-call, or elapsed-time budget."""


@dataclass
class QuestionBudget:
    max_steps: int
    max_model_calls: int
    timeout_sec: float
    steps_used: int = 0
    model_calls: int = 0
    started: float = field(default_factory=time.monotonic)

    def __post_init__(self) -> None:
        if self.max_steps < 1 or self.max_model_calls < 1 or self.timeout_sec <= 0:
            raise ValueError("Question budget limits must be positive")

    @property
    def remaining_steps(self) -> int:
        return max(0, self.max_steps - self.steps_used)

    @property
    def remaining_time(self) -> float:
        return max(0.0, self.timeout_sec - (time.monotonic() - self.started))

    def consume_step(self) -> None:
        self.require_time()
        if self.steps_used >= self.max_steps:
            raise QuestionBudgetExceeded("Question step budget exhausted")
        self.steps_used += 1

    def require_time(self) -> float:
        remaining = self.remaining_time
        if remaining <= 0:
            raise QuestionBudgetExceeded("Question time budget exhausted")
        return remaining

    def consume_model_call(self) -> float:
        remaining = self.require_time()
        if self.model_calls >= self.max_model_calls:
            raise QuestionBudgetExceeded("Question model-call budget exhausted")
        self.model_calls += 1
        return remaining

    def summary(self) -> dict[str, Any]:
        return {
            "steps_used": self.steps_used, "max_steps": self.max_steps,
            "model_calls": self.model_calls, "max_model_calls": self.max_model_calls,
            "elapsed_sec": round(time.monotonic() - self.started, 3),
            "timeout_sec": self.timeout_sec,
        }


@dataclass
class BudgetedClient:
    """Delegate provider lifecycle while enforcing the shared call and time limits."""

    inner: Any
    budget: QuestionBudget

    async def chat_completion(self, messages: list[dict[str, Any]], **kwargs: Any) -> Any:
        remaining = self.budget.consume_model_call()
        if getattr(self.inner, "supports_retry_budget", False):
            kwargs = {**kwargs, "on_request_retry": self.budget.consume_model_call}
        try:
            return await asyncio.wait_for(self.inner.chat_completion(messages, **kwargs), timeout=remaining)
        except asyncio.TimeoutError as exc:
            if self.budget.remaining_time <= 0:
                raise QuestionBudgetExceeded("Question time budget exhausted") from exc
            raise

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)
