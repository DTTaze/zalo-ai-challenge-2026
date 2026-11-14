"""The tool and Python agents must share one per-question resource budget."""

from __future__ import annotations

import asyncio
from dataclasses import replace

import httpx
import pytest

from src.agents.agent import solve_question
from src.agents.question_budget import BudgetedClient, QuestionBudget, QuestionBudgetExceeded
from src.agents.tool_agent import _repair_common_tool_args, solve_question_tool_first
from src.app.backends import CountingClient
from src.app.config import DataMateConfig
from src.providers.groq_pool import GroqKeyPool
from src.providers.local_vllm import LocalVLLMClient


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


def test_tool_plan_repairs_last_n_days_and_misplaced_filters():
    decision = {
        "mode": "tool",
        "tool": "aggregate",
        "args": {
            "tables": ["sales"],
            "prep": {"filter": [{"column": "Ngày", "op": "eq", "value": "x"}]},
            "period": {"from": "2026-10-12", "to": "2026-11-10"},
        },
    }

    _repair_common_tool_args(decision, "Doanh thu 30 ngày gần nhất", "2026-11-10")

    assert decision["args"]["filters"][0]["column"] == "Ngày"
    assert "filter" not in decision["args"]["prep"]
    assert decision["args"]["period"] == {
        "kind": "last_n_days", "n": 30, "as_of_date": "2026-11-10",
    }


def test_tool_plan_repairs_shift_comparison_and_misplaced_join():
    decision = {
        "mode": "tool",
        "tool": "revenue_clean",
        "args": {
            "tables": ["orders"],
            "prep": {"join": {"table": "details", "left_on": "id", "right_on": "id"}},
            "variants": [
                {"filters": [{"column": "Kênh", "op": "eq", "value": "ca chieu"}]},
                {"filters": [{"column": "Kênh", "op": "eq", "value": "ca sang"}]},
            ],
        },
    }

    _repair_common_tool_args(
        decision, "Tuần trước số đơn ca chiều chênh ca sáng bao nhiêu phần trăm?", "2026-04-02",
    )

    assert decision["args"]["join"]["table"] == "details"
    assert decision["args"]["metric_mode"] == "order_count"
    assert decision["args"]["variants"] == [
        {"shift": {"kind": "afternoon"}}, {"shift": {"kind": "morning"}},
    ]


def test_tool_plan_repairs_quarter_and_multi_month_trend():
    quarter = {
        "mode": "tool", "tool": "revenue_clean",
        "args": {"tables": ["sales"], "period": {"from": "2026-01-01", "to": "2026-01-31"}},
    }
    _repair_common_tool_args(quarter, "Trong quý 1 năm 2026 doanh thu là bao nhiêu?", "2026-06-06")
    assert quarter["args"]["period"] == {
        "kind": "quarter", "quarter": 1, "year": 2026, "as_of_date": "2026-06-06",
    }

    trend = {
        "mode": "tool", "tool": "revenue_clean",
        "args": {
            "tables": ["sales"], "mode": "compare_percent",
            "variants": [{"period": {}}, {"period": {}}, {"period": {}}],
        },
    }
    _repair_common_tool_args(
        trend, "Doanh thu 3 tháng 2/2026, 3/2026, 4/2026 có tăng liên tục không?", "2026-04-30",
    )
    assert trend["args"]["mode"] == "list"
    assert trend["args"]["metric_mode"] == "revenue"
    assert trend["args"]["variants"] == [
        {"period": {"from": "2026-02-01", "to": "2026-02-28"}},
        {"period": {"from": "2026-03-01", "to": "2026-03-31"}},
        {"period": {"from": "2026-04-01", "to": "2026-04-30"}},
    ]


def test_tool_plan_repairs_multi_period_extreme_and_group_having():
    comparison = {
        "mode": "tool", "tool": "compare",
        "args": {
            "tables": ["sales"], "metric": {"op": "sum", "column": "Tiền"},
            "variants": [{"period": {}}, {"period": {}}, {"period": {}}],
            "mode": "difference",
        },
    }
    _repair_common_tool_args(
        comparison, "So sánh 3 tháng xem tháng nào bán được nhiều tiền nhất", "2026-01-01",
    )
    assert comparison["tool"] == "aggregate"
    assert "mode" not in comparison["args"]
    assert comparison["args"]["variant_output"] == "max_period"

    grouped = {
        "mode": "tool", "tool": "aggregate",
        "args": {
            "tables": ["sales"], "group_by": ["Khách hàng"],
            "metric": {"op": "count_distinct", "column": "Mã đơn hàng"},
            "limit": None,
        },
    }
    _repair_common_tool_args(
        grouped, "Khách mua ít nhất 4 đơn trong tháng có mấy người?", "2026-01-01",
    )
    assert grouped["args"]["having"] == {"op": "gte", "value": 4}
    assert grouped["args"]["group_result"] == "count"
    assert "limit" not in grouped["args"]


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
@pytest.mark.parametrize("backend", ["groq", "local_vllm"])
async def test_provider_http_retry_consumes_question_model_budget(backend):
    for max_calls in (1, 2):
        requests = []

        def respond(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            if len(requests) == 1:
                return httpx.Response(400, text="reasoning_effort or guided_json unsupported")
            return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

        if backend == "groq":
            provider = GroqKeyPool(["test-key"], base_url="https://example.invalid/v1")
            kwargs = {}
        else:
            provider = LocalVLLMClient(base_url="https://example.invalid/v1")
            kwargs = {"guided_json": {"type": "object"}}
        provider._client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
        budget = QuestionBudget(max_steps=1, max_model_calls=max_calls, timeout_sec=10)
        try:
            counted = CountingClient(provider)
            client = BudgetedClient(counted, budget)
            if max_calls == 1:
                with pytest.raises(QuestionBudgetExceeded, match="model-call"):
                    await client.chat_completion([{"role": "user", "content": "test"}], **kwargs)
                assert len(requests) == 1
            else:
                result = await client.chat_completion([{"role": "user", "content": "test"}], **kwargs)
                assert result["content"] == "ok"
                assert len(requests) == 2
            assert budget.model_calls == len(requests)
            assert counted.calls == 1
            if backend == "groq":
                assert all(key.in_flight == 0 for key in provider.keys)
        finally:
            await provider.close()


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


@pytest.mark.asyncio
@pytest.mark.parametrize("tool,value,answer", [
    ("phone_debt_as_of", {"outstanding": 150, "overdue_periods": 1}, 150),
    ("lot_inventory_as_of", {"lots": 2, "quantity": 8, "cost": None}, 8),
])
async def test_tool_agent_accepts_numeric_field_from_new_tool_result(monkeypatch, tool, value, answer):
    class SequenceClient:
        def __init__(self):
            self.calls = []

        async def chat_completion(self, messages, **kwargs):
            self.calls.append((messages, kwargs))
            if len(self.calls) == 1:
                return {"content": f'{{"mode":"tool","tool":"{tool}","args":{{"as_of_date":"2026-11-10"}}}}'}
            return {"content": f'{{"mode":"final","type":"number","answer":{answer}}}'}

    client = SequenceClient()
    monkeypatch.setattr("src.agents.tool_agent.execute_tool", lambda store, plan: {
        "tool": tool, "value": value,
    })
    question = {**QUESTION, "question": "Giá trị tại ngày hỏi là bao nhiêu?"}
    pred, trace = await solve_question_tool_first(
        question, biz_meta=META, rulebook=FakeRulebook(), calendar=FakeCalendar(),
        calendar_csv_path="unused.csv", llm_client=client,
        config=replace(DataMateConfig(), llm_backend="local_vllm"),
    )
    assert pred == {"id": "q1", "type": "number", "answer": answer}
    assert trace["agent_mode"] == "tools"
    assert len(client.calls) == 2
    prompt, kwargs = client.calls[0]
    assert tool in prompt[0]["content"]
    assert tool in kwargs["guided_json"]["properties"]["tool"]["enum"]


@pytest.mark.asyncio
async def test_tool_agent_uses_exact_string_scalar_over_model_hallucination(monkeypatch):
    class SequenceClient:
        def __init__(self):
            self.calls = 0

        async def chat_completion(self, messages, **kwargs):
            self.calls += 1
            if self.calls == 1:
                return {"content": '{"mode":"tool","tool":"aggregate","args":{"tables":["sales"],"metric":{"op":"sum","column":"money"}}}'}
            return {"content": '{"mode":"final","type":"string","answer":"tháng 3 và tháng 5"}'}

    monkeypatch.setattr("src.agents.tool_agent.execute_tool", lambda store, plan: {
        "tool": "aggregate", "value": "5/2025",
    })
    pred, _ = await solve_question_tool_first(
        {**QUESTION, "question": "Tháng nào cao nhất?"},
        biz_meta=META, rulebook=FakeRulebook(), calendar=FakeCalendar(),
        calendar_csv_path="unused.csv", llm_client=SequenceClient(),
        config=replace(DataMateConfig(), llm_backend="local_vllm"),
    )
    assert pred == {"id": "q1", "type": "string", "answer": "5/2025"}


@pytest.mark.asyncio
async def test_local_slm_prompt_keeps_full_train_column_directory():
    columns = "\n".join(f"table_{index}: cot_{index}" for index in range(220))

    class CaptureClient:
        async def chat_completion(self, messages, **kwargs):
            self.messages = messages
            return {"content": '{"mode":"python"}'}

    client = CaptureClient()
    await solve_question_tool_first(
        QUESTION, biz_meta={**META, "columns_directory": columns},
        rulebook=FakeRulebook(), calendar=FakeCalendar(),
        calendar_csv_path="unused.csv", llm_client=client,
        config=replace(DataMateConfig(), llm_backend="local_vllm", max_question_steps=1, max_model_calls=1),
    )
    assert len(columns) > 2800
    assert columns in client.messages[1]["content"]
