"""Async multi-key Groq OpenAI-compatible client with TPM/RPD pacing & 429 rotation."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Any, Callable

import httpx

logger = logging.getLogger("datamate.groq_pool")

_DURATION_RE = re.compile(r"(?:(\d+)h)?(?:(\d+)m(?!s))?(?:(\d+(?:\.\d+)?)s)?(?:(\d+(?:\.\d+)?)ms)?")
_TRY_AGAIN_RE = re.compile(r"try again in\s+([0-9hms.]+)", re.IGNORECASE)


def parse_groq_duration(raw: str | None, fallback: float = 5.0) -> float:
    """Parse Groq duration strings like '1m26.4s', '34.9275s', '450ms', or numeric seconds."""
    if not raw:
        return fallback
    text = raw.strip()
    try:
        return max(0.0, float(text))
    except ValueError:
        pass
    match = _DURATION_RE.fullmatch(text)
    if not match or not any(match.groups()):
        return fallback
    hours = float(match.group(1) or 0.0)
    minutes = float(match.group(2) or 0.0)
    seconds = float(match.group(3) or 0.0)
    millis = float(match.group(4) or 0.0)
    return hours * 3600.0 + minutes * 60.0 + seconds + millis / 1000.0


def mask_key(api_key: str) -> str:
    if len(api_key) <= 10:
        return "***"
    return f"{api_key[:6]}...{api_key[-4:]}"


@dataclass
class KeyState:
    index: int
    api_key: str
    limit_tokens: int = 8000
    remaining_tokens: int = 8000
    tokens_reset_at: float = 0.0
    remaining_requests: int = 1000
    cooldown_until: float = 0.0
    exhausted_daily: bool = False
    auth_invalid: bool = False
    in_flight: int = 0
    total_calls: int = 0
    total_429s: int = 0

    @property
    def masked(self) -> str:
        return mask_key(self.api_key)

    def refresh_if_reset(self, now: float) -> None:
        if self.tokens_reset_at > 0 and now >= self.tokens_reset_at:
            self.remaining_tokens = self.limit_tokens
            self.tokens_reset_at = 0.0

    def update_from_headers(self, headers: httpx.Headers, now: float) -> None:
        lim_tok = headers.get("x-ratelimit-limit-tokens")
        rem_tok = headers.get("x-ratelimit-remaining-tokens")
        rst_tok = headers.get("x-ratelimit-reset-tokens")
        rem_req = headers.get("x-ratelimit-remaining-requests")

        if lim_tok and lim_tok.isdigit():
            self.limit_tokens = int(lim_tok)
        if rem_tok and rem_tok.isdigit():
            self.remaining_tokens = int(rem_tok)
        if rst_tok:
            self.tokens_reset_at = now + parse_groq_duration(rst_tok, fallback=2.0)
        if rem_req and rem_req.isdigit():
            self.remaining_requests = int(rem_req)
            if self.remaining_requests <= 0:
                self.exhausted_daily = True


class GroqAllKeysExhaustedError(RuntimeError):
    """Raised when every configured Groq API key is invalid or out of daily quota."""


class GroqKeyPool:
    """Thread/coroutine-safe pool that rotates across GROQ_API_KEY entries intelligently."""

    supports_guided_json = False
    supports_retry_budget = True

    def __init__(
        self,
        api_keys: list[str],
        base_url: str = "https://api.groq.com/openai/v1",
        model: str = "openai/gpt-oss-120b",
        default_tpm_limit: int = 8000,
        request_timeout_sec: float = 90.0,
    ) -> None:
        if not api_keys:
            raise ValueError("GROQ_API_KEY is empty. Provide at least one API key in .env or ENV.")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.request_timeout_sec = request_timeout_sec
        self.keys = [
            KeyState(index=i, api_key=k, limit_tokens=default_tpm_limit, remaining_tokens=default_tpm_limit)
            for i, k in enumerate(api_keys)
        ]
        self._rr_cursor = 0
        self._lock = asyncio.Lock()
        self._client: httpx.AsyncClient | None = None

    @property
    def usable_key_count(self) -> int:
        return sum(1 for k in self.keys if not k.exhausted_daily and not k.auth_invalid)

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.request_timeout_sec, connect=15.0),
                limits=httpx.Limits(max_connections=max(8, len(self.keys) * 4)),
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()

    def _estimate_prompt_tokens(self, messages: list[dict[str, Any]]) -> int:
        total_chars = sum(len(str(m.get("content") or "")) for m in messages)
        # Vietnamese UTF-8 + Markdown/Python averages ~1.90 chars per o200k_base token
        return max(300, int(total_chars / 1.90) + 250)

    async def _acquire_key(self, estimated_tokens: int) -> KeyState:
        while True:
            async with self._lock:
                now = time.monotonic()
                usable = [k for k in self.keys if not k.exhausted_daily and not k.auth_invalid]
                if not usable:
                    raise GroqAllKeysExhaustedError("All GROQ_API_KEY entries are invalid or exhausted daily RPD quota.")

                for k in usable:
                    k.refresh_if_reset(now)

                # Rotate starting point for fairness across keys
                n = len(self.keys)
                ordered: list[KeyState] = []
                for offset in range(n):
                    candidate = self.keys[(self._rr_cursor + offset) % n]
                    if not candidate.exhausted_daily and not candidate.auth_invalid:
                        ordered.append(candidate)

                # Prefer idle keys with enough remaining TPM budget right now
                ready_full = [
                    k for k in ordered
                    if now >= k.cooldown_until
                    and k.in_flight == 0
                    and (k.remaining_tokens >= min(estimated_tokens, int(k.limit_tokens * 0.85)) or k.tokens_reset_at == 0.0)
                ]
                if ready_full:
                    chosen = ready_full[0]
                    self._rr_cursor = (chosen.index + 1) % n
                    chosen.in_flight += 1
                    return chosen

                # Second choice: any idle key not on explicit 429 cooldown if estimated fits remaining_tokens
                ready_partial = [
                    k for k in ordered
                    if now >= k.cooldown_until and k.in_flight == 0 and k.remaining_tokens >= min(estimated_tokens, k.limit_tokens)
                ]
                if ready_partial:
                    chosen = ready_partial[0]
                    self._rr_cursor = (chosen.index + 1) % n
                    chosen.in_flight += 1
                    return chosen

                # Compute shortest wait until a key becomes idle or resets TPM/cooldown
                wait_candidates: list[float] = []
                for k in usable:
                    if k.in_flight > 0:
                        wait_candidates.append(0.4)
                    elif now < k.cooldown_until:
                        wait_candidates.append(k.cooldown_until - now)
                    elif k.tokens_reset_at > now:
                        # Groq replenishes TPM continuously on sliding window; wait proportional deficit
                        deficit = max(0, min(estimated_tokens, k.limit_tokens) - k.remaining_tokens)
                        ratio = deficit / max(1, k.limit_tokens)
                        wait_candidates.append(max(1.0, min(k.tokens_reset_at - now, ratio * 60.0 + 1.0)))
                    else:
                        wait_candidates.append(0.5)
                sleep_for = min(wait_candidates) if wait_candidates else 1.0
                sleep_for = max(0.25, min(sleep_for, 15.0))

            await asyncio.sleep(sleep_for)

    async def chat_completion(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.0,
        max_completion_tokens: int = 2048,
        reasoning_effort: str | None = "medium",
        seed: int | None = 42,
        max_attempts: int = 10,
        on_request_retry: Callable[[], float] | None = None,
    ) -> dict[str, Any]:
        """Execute chat completion with automatic multi-key failover and 429 cooldown."""
        est_tokens = self._estimate_prompt_tokens(messages)
        client = await self._get_client()
        last_error: Exception | None = None

        for attempt in range(1, max_attempts + 1):
            key_state = await self._acquire_key(est_tokens)
            payload: dict[str, Any] = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_completion_tokens": max_completion_tokens,
            }
            if seed is not None:
                payload["seed"] = seed
            if reasoning_effort and ("gpt-oss" in self.model or "qwen" in self.model):
                payload["reasoning_effort"] = reasoning_effort

            try:
                if attempt > 1 and on_request_retry is not None:
                    on_request_retry()
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {key_state.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                now = time.monotonic()
                async with self._lock:
                    key_state.total_calls += 1
                    key_state.update_from_headers(resp.headers, now)

                if resp.status_code == 200:
                    data = resp.json()
                    msg = data["choices"][0]["message"]
                    return {
                        "content": msg.get("content") or "",
                        "reasoning": msg.get("reasoning") or "",
                        "usage": data.get("usage") or {},
                        "key_index": key_state.index,
                    }

                body_text = resp.text[:500]
                if resp.status_code in (401, 403):
                    async with self._lock:
                        # 401 = invalid key; 403 = org model blocked on that key
                        key_state.auth_invalid = True
                    logger.warning("Key #%d (%s) auth/org error %d; disabling key.", key_state.index, key_state.masked, resp.status_code)
                    last_error = RuntimeError(f"HTTP {resp.status_code}: {body_text}")
                    continue

                if resp.status_code == 413 or (
                    resp.status_code == 429 and ("request too large" in body_text.lower() or "reduce your message size" in body_text.lower())
                ):
                    raise ValueError(f"Prompt exceeded per-request token limit on Groq: {body_text}")

                if resp.status_code == 429:
                    retry_after_hdr = resp.headers.get("retry-after")
                    m = _TRY_AGAIN_RE.search(body_text)
                    wait_sec = (
                        parse_groq_duration(retry_after_hdr, fallback=0.0)
                        or (parse_groq_duration(m.group(1), fallback=8.0) if m else 8.0)
                    )
                    # Only mark permanently exhausted if remaining-requests header is explicitly 0
                    is_daily = key_state.remaining_requests <= 0 and ("requests per day" in body_text.lower() and "try again" not in body_text.lower())
                    async with self._lock:
                        key_state.total_429s += 1
                        if is_daily:
                            key_state.exhausted_daily = True
                            logger.warning("Key #%d (%s) hit DAILY quota limit; rotating to remaining keys.", key_state.index, key_state.masked)
                        else:
                            # Respect Groq's exact reset cooldown (e.g. 9m25s for rolling TPD window or 5s for TPM)
                            key_state.cooldown_until = time.monotonic() + wait_sec + 1.0
                            logger.info("Key #%d (%s) cooling down %.1fs per Groq reset timer.", key_state.index, key_state.masked, wait_sec)
                    last_error = RuntimeError(f"HTTP 429: {body_text}")
                    continue

                if resp.status_code >= 500:
                    async with self._lock:
                        key_state.cooldown_until = time.monotonic() + min(2.0 * attempt, 15.0)
                    last_error = RuntimeError(f"HTTP {resp.status_code}: {body_text}")
                    await asyncio.sleep(min(1.5 * attempt, 6.0))
                    continue

                # Other 4xx errors (e.g. unsupported param on alternative OpenAI-compatible server)
                if resp.status_code == 400 and "reasoning_effort" in body_text and reasoning_effort is not None:
                    reasoning_effort = None
                    continue
                raise RuntimeError(f"Groq API HTTP {resp.status_code}: {body_text}")

            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                async with self._lock:
                    key_state.cooldown_until = time.monotonic() + 3.0
                last_error = exc
                await asyncio.sleep(min(1.5 * attempt, 6.0))
            finally:
                async with self._lock:
                    key_state.in_flight = max(0, key_state.in_flight - 1)

        raise RuntimeError(f"Groq chat_completion failed after {max_attempts} attempts. Last error: {last_error}")

    def summary_stats(self) -> list[dict[str, Any]]:
        return [
            {
                "key_index": k.index,
                "masked": k.masked,
                "calls": k.total_calls,
                "429s": k.total_429s,
                "remaining_requests": k.remaining_requests,
                "remaining_tokens": k.remaining_tokens,
                "exhausted_daily": k.exhausted_daily,
                "auth_invalid": k.auth_invalid,
            }
            for k in self.keys
        ]

