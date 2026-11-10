"""Unit tests for the LocalVLLMClient provider."""

from __future__ import annotations

import json
import pytest
import httpx

from src.providers.local_vllm import LocalVLLMClient, LocalVLLMError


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

