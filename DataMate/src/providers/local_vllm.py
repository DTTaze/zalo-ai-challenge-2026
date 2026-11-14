"""Async OpenAI-compatible client for local vLLM / SGLang / Ollama / Cloudflare-tunneled endpoints."""

from __future__ import annotations

import asyncio
import logging
import random
import re
import time
from typing import Any, Callable

import httpx

logger = logging.getLogger("datamate.local_vllm")

_THINK_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)


class LocalVLLMError(RuntimeError):
    """Base error for local vLLM communication issues."""


class LocalVLLMUnavailableError(LocalVLLMError):
    """The local vLLM server is unreachable or failed health check."""


class LocalVLLMContextLengthError(LocalVLLMError):
    """The request exceeds the model context window and must be compacted."""


def _is_context_length_error(body: str) -> bool:
    normalized = body.casefold()
    return any(marker in normalized for marker in (
        "maximum context length", "max context length", "context length",
        "input tokens", "prompt is too long", "too many tokens",
    ))


def _is_guided_json_rejection(body: str) -> bool:
    normalized = body.casefold()
    return any(marker in normalized for marker in (
        "guided_json", "guided json", "guided decoding", "json schema",
    ))


class LocalVLLMClient:
    """Async client connecting to any OpenAI-compatible vLLM endpoint.

    Works locally or remotely over a Cloudflare Tunnel (e.g. https://zalo-aic.ptquanh.com/v1).
    """

    supports_retry_budget = True

    def __init__(
        self,
        base_url: str = "http://localhost:8000/v1",
        model: str = "Qwen/Qwen2.5-14B-Instruct-AWQ",
        api_key: str | None = None,
        request_timeout_sec: float = 180.0,
        max_retries: int = 4,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key or "EMPTY"
        self.request_timeout_sec = request_timeout_sec
        self.max_retries = max_retries

        self._client: httpx.AsyncClient | None = None
        self._lock = asyncio.Lock()
        self._total_calls = 0
        self._total_errors = 0
        self._total_prompt_tokens = 0
        self._total_completion_tokens = 0
        self._total_latency_sec = 0.0

    async def _get_client(self) -> httpx.AsyncClient:
        async with self._lock:
            if self._client is None or self._client.is_closed:
                headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                }
                self._client = httpx.AsyncClient(
                    headers=headers,
                    timeout=httpx.Timeout(self.request_timeout_sec, connect=15.0),
                    limits=httpx.Limits(max_keepalive_connections=20, max_connections=40),
                )
            return self._client

    async def start_conversation(self) -> None:
        """Compatibility hook with tool_agent / chatgpt_web."""
        pass

    async def health_check(self) -> bool:
        """Verify the vLLM server is responsive and listing models."""
        client = await self._get_client()
        target_url = f"{self.base_url}/models"
        try:
            resp = await client.get(target_url, timeout=10.0)
            if resp.status_code == 200:
                logger.info("vLLM health check OK at %s", target_url)
                return True
            logger.warning("vLLM health check returned status %d at %s", resp.status_code, target_url)
            return False
        except Exception as exc:
            logger.error("vLLM health check failed connecting to %s: %s", target_url, exc)
            return False

    async def chat_completion(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.0,
        max_completion_tokens: int = 2048,
        seed: int | None = 42,
        guided_json: dict[str, Any] | None = None,
        on_request_retry: Callable[[], float] | None = None,
        **extra_kwargs: Any,
    ) -> dict[str, Any]:
        """Send chat completion to vLLM / OpenAI-compatible endpoint with automatic retries."""
        client = await self._get_client()
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_completion_tokens,
        }
        if seed is not None:
            payload["seed"] = seed
        if guided_json:
            payload["guided_json"] = guided_json

        endpoint = f"{self.base_url}/chat/completions"
        last_error: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            if attempt > 1 and on_request_retry is not None:
                on_request_retry()
            t0 = time.perf_counter()
            try:
                resp = await client.post(endpoint, json=payload)
                elapsed = time.perf_counter() - t0

                if resp.status_code == 200:
                    data = resp.json()
                    choice = data["choices"][0]
                    message = choice["message"]
                    raw_content = message.get("content") or ""
                    reasoning_content = message.get("reasoning_content") or ""

                    # If model returned <think> tags inline (e.g. DeepSeek-R1 / Qwen-thinking)
                    if not reasoning_content:
                        think_match = _THINK_RE.search(raw_content)
                        if think_match:
                            reasoning_content = think_match.group(1).strip()
                            raw_content = _THINK_RE.sub("", raw_content).strip()

                    usage = data.get("usage") or {}
                    p_tokens = int(usage.get("prompt_tokens") or 0)
                    c_tokens = int(usage.get("completion_tokens") or 0)

                    async with self._lock:
                        self._total_calls += 1
                        self._total_latency_sec += elapsed
                        self._total_prompt_tokens += p_tokens
                        self._total_completion_tokens += c_tokens

                    return {
                        "content": raw_content,
                        "thinking": reasoning_content,
                        "reasoning_content": reasoning_content,
                        "usage": usage,
                    }

                # Server error or rate limit
                body = resp.text[:300]
                logger.warning(
                    "vLLM status %d (attempt %d/%d) at %s: %s",
                    resp.status_code, attempt, self.max_retries, endpoint, body,
                )
                if resp.status_code == 400 and _is_context_length_error(body):
                    async with self._lock:
                        self._total_errors += 1
                    raise LocalVLLMContextLengthError(
                        f"vLLM request exceeds the model context window: {body}"
                    )

                if resp.status_code in {520, 521, 522, 523, 530}:
                    async with self._lock:
                        self._total_errors += 1
                    raise LocalVLLMUnavailableError(
                        f"vLLM endpoint unavailable (status {resp.status_code}): {body}"
                    )

                if (resp.status_code == 400 and payload.get("guided_json")
                        and _is_guided_json_rejection(body)):
                    logger.warning("vLLM rejected guided_json (status 400): %s. Retrying without guided_json...", body)
                    payload.pop("guided_json")
                    continue

                if resp.status_code in {429, 502, 503, 504, 524}:
                    last_error = httpx.HTTPStatusError(
                        f"Server returned status {resp.status_code}: {body}",
                        request=resp.request,
                        response=resp,
                    )
                    await asyncio.sleep(min(2.0 * attempt, 8.0) + random.uniform(0.5, 2.0))
                    continue

                # Authentication, malformed requests and other 4xx errors will not
                # improve by retrying the exact same payload.
                async with self._lock:
                    self._total_errors += 1
                raise LocalVLLMError(
                    f"vLLM returned non-retryable status {resp.status_code}: {body}"
                )

            except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
                last_error = exc
                logger.warning("vLLM call failed (attempt %d/%d): %s", attempt, self.max_retries, exc)
                if attempt < self.max_retries:
                    await asyncio.sleep(min(1.5 * attempt, 6.0))

        async with self._lock:
            self._total_errors += 1
        raise LocalVLLMError(f"vLLM endpoint failed after {self.max_retries} attempts: {last_error}") from last_error

    async def close(self) -> None:
        async with self._lock:
            if self._client is not None and not self._client.is_closed:
                await self._client.aclose()
                self._client = None

    def summary_stats(self) -> list[dict[str, Any]]:
        avg_latency = round(self._total_latency_sec / self._total_calls, 2) if self._total_calls else 0.0
        return [
            {
                "backend": "local_vllm",
                "base_url": self.base_url,
                "model": self.model,
                "total_calls": self._total_calls,
                "total_errors": self._total_errors,
                "prompt_tokens": self._total_prompt_tokens,
                "completion_tokens": self._total_completion_tokens,
                "avg_latency_sec": avg_latency,
            }
        ]

