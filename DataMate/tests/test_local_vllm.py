"""Unit tests for the LocalVLLMClient provider."""

from __future__ import annotations

import json
import pytest
import httpx

from src.providers.local_vllm import (
    LocalVLLMClient, LocalVLLMContextLengthError, LocalVLLMError, LocalVLLMUnavailableError,
)


@pytest.mark.asyncio
async def test_local_vllm_chat_completion_with_thinking_and_json():
    # Mock response containing <think> reasoning and JSON decision
    fake_payload = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "<think>Filtering order rows for January 2026</think>\n"
                               '{"mode":"final","type":"number","answer":127}',
                }
            }
        ],
        "usage": {"prompt_tokens": 120, "completion_tokens": 45},
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "Qwen/Qwen2.5-14B-Instruct-AWQ"}]})
        if request.url.path.endswith("/chat/completions"):
            return httpx.Response(200, json=fake_payload)
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    client = LocalVLLMClient(base_url="http://mock-vllm:8000/v1", model="Qwen/Qwen2.5-14B-Instruct-AWQ")
    # Inject mock client
    client._client = httpx.AsyncClient(transport=transport, base_url="http://mock-vllm:8000/v1")

    # 1. Health check
    assert await client.health_check() is True

    # 2. Chat completion
    messages = [{"role": "user", "content": "Compute revenue"}]
    res = await client.chat_completion(messages)
    assert res["thinking"] == "Filtering order rows for January 2026"
    assert '{"mode":"final","type":"number","answer":127}' in res["content"]
    assert res["usage"]["prompt_tokens"] == 120

    # 3. Summary stats
    stats = client.summary_stats()
    assert len(stats) == 1
    assert stats[0]["total_calls"] == 1
    assert stats[0]["prompt_tokens"] == 120

    await client.close()


@pytest.mark.asyncio
async def test_guided_json_uses_vllm_request_field_and_can_fall_back():
    payloads = []

    def handler(request: httpx.Request) -> httpx.Response:
        payloads.append(json.loads(request.content))
        if len(payloads) == 1:
            return httpx.Response(400, text="guided JSON unavailable")
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"mode":"tool"}'}}]})

    client = LocalVLLMClient(base_url="http://mock-vllm:8000/v1", max_retries=2)
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        result = await client.chat_completion(
            [{"role": "user", "content": "Choose a tool"}],
            guided_json={"type": "object"},
        )
        assert result["content"] == '{"mode":"tool"}'
        assert payloads[0]["guided_json"] == {"type": "object"}
        assert "extra_body" not in payloads[0]
        assert "guided_json" not in payloads[1]
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_context_overflow_fails_once_for_prompt_compaction():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            400,
            text="This model's maximum context length is 8192 tokens; input tokens are 9000",
        )

    client = LocalVLLMClient(base_url="http://mock-vllm:8000/v1", max_retries=4)
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        with pytest.raises(LocalVLLMContextLengthError, match="context window"):
            await client.chat_completion(
                [{"role": "user", "content": "too long"}],
                guided_json={"type": "object"},
            )
        assert len(requests) == 1
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_non_retryable_bad_request_fails_once():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(400, text="invalid request payload")

    client = LocalVLLMClient(base_url="http://mock-vllm:8000/v1", max_retries=4)
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        with pytest.raises(LocalVLLMError, match="non-retryable"):
            await client.chat_completion([{"role": "user", "content": "bad"}])
        assert len(requests) == 1
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_cloudflare_530_marks_endpoint_unavailable_without_retries():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(530, text="Origin offline")

    client = LocalVLLMClient(base_url="http://mock-vllm:8000/v1", max_retries=4)
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        with pytest.raises(LocalVLLMUnavailableError, match="status 530"):
            await client.chat_completion([{"role": "user", "content": "test"}])
        assert len(requests) == 1
    finally:
        await client.close()

