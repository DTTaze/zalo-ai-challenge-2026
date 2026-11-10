"""The tool and Python agents must share one per-question resource budget."""

from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest

from src.agents.agent import solve_question
from src.agents.question_budget import BudgetedClient, QuestionBudget, QuestionBudgetExceeded
from src.agents.tool_agent import solve_question_tool_first
from src.app.config import DataMateConfig


class FakeRulebook:
    def render_for_context(self, *args, **kwargs):
        return ""


class FakeCalendar:
    def resolve_as_of(self, value):
        return {"as_of_date": value}


class FakeClient:
    def __init__(self, response='{"mode":"python"}', fail_guided=False):
        self.response = response
        self.fail_guided = fail_guided
        self.calls = 0
        self.starts = 0

    async def start_conversation(self):
        self.starts += 1

    async def chat_completion(self, messages, **kwargs):
        self.calls += 1
        if self.fail_guided and "guided_json" in kwargs:
            raise ValueError("guided decoding unavailable")
        return {"content": self.response}


META = {"prompt_readme": "", "columns_directory": "", "schema_digest": "", "bundle_pkl": "unused.pkl"}
QUESTION = {"id": "q1", "business_id": "shop", "question": "Doanh thu?", "as_of_date": "2026-11-10"}


def test_question_budget_enforces_steps_calls_and_elapsed_time():
    budget = QuestionBudget(max_steps=1, max_model_calls=1, timeout_sec=10)
    budget.consume_step()
    assert budget.consume_model_call() > 0
    with pytest.raises(QuestionBudgetExceeded, match="step"):
        budget.consume_step()
    with pytest.raises(QuestionBudgetExceeded, match="model-call"):
        budget.consume_model_call()
    budget.started -= 11
    with pytest.raises(QuestionBudgetExceeded, match="time"):
        budget.require_time()


@pytest.mark.asyncio
async def test_budgeted_client_keeps_provider_lifecycle_and_deadline():
    inner = FakeClient()
    budget = QuestionBudget(max_steps=2, max_model_calls=1, timeout_sec=10)
    client = BudgetedClient(inner, budget)
    await client.start_conversation()
    await client.chat_completion([])
    assert inner.starts == 1 and inner.calls == 1
    with pytest.raises(QuestionBudgetExceeded, match="model-call"):
        await client.chat_completion([])
    assert inner.calls == 1

    class SlowClient:
        async def chat_completion(self, messages, **kwargs):
            await asyncio.sleep(0.1)
            return {"content": "late"}

    short = BudgetedClient(SlowClient(), QuestionBudget(1, 1, 0.01))
    with pytest.raises(QuestionBudgetExceeded, match="time"):
        await short.chat_completion([])


@pytest.mark.asyncio
async def test_tool_fallback_does_not_reset_step_budget():
    client = FakeClient()
    config = replace(DataMateConfig(), max_question_steps=1, max_model_calls=1)
    pred, trace = await solve_question_tool_first(
        QUESTION, biz_meta=META, rulebook=FakeRulebook(), calendar=FakeCalendar(),
        calendar_csv_path="unused.csv", llm_client=client, config=config,
    )
    assert pred["type"] == "abstain"
    assert client.calls == 1
    assert trace["question_budget"]["steps_used"] == 1
    assert trace["question_budget"]["model_calls"] == 1
    assert trace["agent_mode"] == "tools_then_python"


@pytest.mark.asyncio
async def test_guided_decoding_repair_obeys_model_call_budget():
    client = FakeClient(fail_guided=True)
    config = replace(DataMateConfig(), max_question_steps=2, max_model_calls=1)
    pred, trace = await solve_question_tool_first(
        QUESTION, biz_meta=META, rulebook=FakeRulebook(), calendar=FakeCalendar(),
        calendar_csv_path="unused.csv", llm_client=client, config=config,
    )
    assert pred["type"] == "abstain"
    assert client.calls == 1
    assert trace["question_budget"]["model_calls"] == 1


@pytest.mark.asyncio
async def test_code_mode_uses_same_limits_without_tool_agent():
    client = FakeClient(response="No code yet")
    config = replace(DataMateConfig(), max_turns=5, max_question_steps=1, max_model_calls=1)
    pred, trace = await solve_question(
        QUESTION, biz_meta=META, rulebook=FakeRulebook(), calendar=FakeCalendar(),
        calendar_csv_path="unused.csv", llm_client=client, config=config,
    )
    assert pred["type"] == "abstain"
    assert client.calls == 1
    assert trace["question_budget"]["steps_used"] == 1


@pytest.mark.asyncio
async def test_tool_agent_accepts_provider_without_session_or_guided_json():
    class MinimalClient:
        supports_guided_json = False

        def __init__(self):
            self.calls = 0

        async def chat_completion(self, messages, **kwargs):
            assert "guided_json" not in kwargs
            self.calls += 1
            return {"content": '{"mode":"python"}'}

    client = MinimalClient()
    config = replace(DataMateConfig(), max_question_steps=1, max_model_calls=1)
    pred, trace = await solve_question_tool_first(
        QUESTION, biz_meta=META, rulebook=FakeRulebook(), calendar=FakeCalendar(),
        calendar_csv_path="unused.csv", llm_client=client, config=config,
    )
    assert pred["type"] == "abstain"
    assert client.calls == 1
    assert trace["question_budget"]["model_calls"] == 1
