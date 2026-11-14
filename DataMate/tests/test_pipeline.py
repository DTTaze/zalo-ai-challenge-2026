"""Exercise batch persistence and shutdown without browser or API calls."""

import json
from dataclasses import replace

import pytest

from src.app.backends import BackendRuntime, DefaultBackendFactory
from src.providers.chatgpt_web import ChatGPTWebBlockedError
from src.app.checkpoints import JsonlCheckpointStore
from src.app.config import DataMateConfig, PROJECT_DIR, resolve_browser_profile
from src.app.commands import with_predict_overrides
from src.app.pipeline import BatchPipeline


class FakeClient:
    closed = False

    async def chat_completion(self, messages, **kwargs):
        return {"content": "ok"}

    async def health_check(self):
        return True

    async def close(self):
        self.closed = True

    def summary_stats(self):
        return []


class FakeFactory:
    def __init__(self, solver):
        self.client = FakeClient()
        self.solver = solver

    def create(self, config, concurrency):
        return BackendRuntime(self.client, self.solver, concurrency or 1, "test")


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    split = tmp_path / "split"
    split.mkdir()
    questions = [{"id": f"q{i}", "business_id": "shop", "question": "test"} for i in range(3)]
    (split / "questions.jsonl").write_text("\n".join(map(json.dumps, questions)), encoding="utf-8")
    (split / "rulebook.md").write_text("# Rules", encoding="utf-8")
    monkeypatch.setattr("src.app.pipeline.compile_business_bundle", lambda *args: {})
    return split, tmp_path / "output.jsonl", tmp_path / "logs"


@pytest.mark.asyncio
async def test_resume_retry_preserves_unselected_results(dataset):
    split, output, logs = dataset
    store = JsonlCheckpointStore(output, logs)
    store.load(resume=False)
    store.append({"id": "q0", "type": "number", "answer": 7}, {})
    store.append({"id": "q1", "type": "abstain"}, {})
    calls = []

    async def solve(question, **kwargs):
        calls.append(question["id"])
        return {"id": question["id"], "type": "number", "answer": 9}, {}

    factory = FakeFactory(solve)
    pipeline = BatchPipeline(factory)
    config = replace(DataMateConfig(), llm_backend="groq")
    result = await pipeline.run(split, output, logs, config, question_ids={"q1", "q2"},
                                retry_abstain=True, concurrency=2)
    records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert sorted(calls) == ["q1", "q2"]
    assert [record["id"] for record in records] == ["q0", "q1", "q2"]
    assert records[0]["answer"] == 7
    assert records[1]["answer"] == 9
    assert result["written_count"] == 3
    assert factory.client.closed
    calls.clear()
    await pipeline.run(split, output, logs, config)
    assert not calls


@pytest.mark.asyncio
async def test_resume_retries_only_provider_failure_and_compacts_checkpoint(dataset):
    split, output, logs = dataset
    store = JsonlCheckpointStore(output, logs)
    store.load(resume=False)
    store.append({"id": "q0", "type": "abstain"}, {
        "status": "abstained_on_error", "tool_attempts": [
            {"tool_error": "vLLM returned non-retryable status 530: origin offline"},
        ],
    })
    store.append({"id": "q1", "type": "abstain"}, {
        "status": "complete", "tool_attempts": [],
    })
    store.append({"id": "q0", "type": "abstain"}, store.read_trace("q0"))
    calls = []

    async def solve(question, **kwargs):
        calls.append(question["id"])
        return {"id": question["id"], "type": "number", "answer": 4}, {}

    await BatchPipeline(FakeFactory(solve)).run(
        split, output, logs, replace(DataMateConfig(), llm_backend="groq"),
        question_ids={"q0", "q1"}, retry_provider_errors=True,
    )
    assert calls == ["q0"]
    records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 2
    assert records[0] == {"id": "q0", "type": "number", "answer": 4}
    assert records[1] == {"id": "q1", "type": "abstain"}


@pytest.mark.asyncio
async def test_web_block_preserves_checkpoint_and_closes_client(dataset):
    split, output, logs = dataset
    store = JsonlCheckpointStore(output, logs)
    store.load(resume=False)
    store.append({"id": "q0", "type": "number", "answer": 7}, {})
    before = output.read_bytes()

    async def solve(question, **kwargs):
        raise ChatGPTWebBlockedError("test block")

    factory = FakeFactory(solve)
    with pytest.raises(ChatGPTWebBlockedError):
        await BatchPipeline(factory).run(split, output, logs, DataMateConfig())
    assert output.read_bytes() == before
    assert factory.client.closed
    assert json.loads((logs / "q1.json").read_text())["status"] == "error"


def test_finalize_fills_only_selected_missing_questions(tmp_path):
    store = JsonlCheckpointStore(tmp_path / "output.jsonl", tmp_path / "logs")
    store.load(resume=False)
    store.finalize([{"id": "a"}, {"id": "b"}], {}, fill_ids={"b"})
    assert json.loads(store.output.read_text()) == {"id": "b", "type": "abstain"}
    trace = json.loads((store.logs / "b.json").read_text(encoding="utf-8"))
    assert trace["answer"] == {"type": "abstain"}
    assert isinstance(trace["elapsed_ms"], int)
    assert all(key in trace for key in ("thinking", "code", "output"))


@pytest.mark.asyncio
async def test_transient_timeout_retries_without_false_submission(dataset, monkeypatch):
    split, output, logs = dataset
    calls = 0
    monkeypatch.setattr("src.app.pipeline.random.uniform", lambda *args: 0)

    async def solve(question, **kwargs):
        nonlocal calls
        calls += 1
        if calls < 3:
            raise TimeoutError("test timeout")
        return {"id": question["id"], "type": "number", "answer": 8}, {}

    factory = FakeFactory(solve)
    await BatchPipeline(factory).run(
        split, output, logs, replace(DataMateConfig(), worker_cooldown_sec=0),
        question_ids={"q0"},
    )
    assert calls == 3
    assert json.loads(output.read_text())["answer"] == 8
    assert (logs / "q0.retry1.trace").exists()
    assert (logs / "q0.retry2.trace").exists()
    assert factory.client.closed


def test_profile_resolution_is_independent_of_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DATAMATE_BROWSER_PROFILE", raising=False)
    config = DataMateConfig.from_env(tmp_path / "missing.env")
    expected = PROJECT_DIR / ".chatgpt_profile_login"
    assert config.browser_profile_dir == expected
    assert resolve_browser_profile(".chatgpt_profile_login") == expected
    assert resolve_browser_profile(tmp_path / "custom") == tmp_path / "custom"


def test_backend_rejects_invalid_workers_before_starting_browser():
    with pytest.raises(ValueError, match="concurrency"):
        DefaultBackendFactory().create(DataMateConfig(), 0)


def test_groq_backend_honors_agent_mode():
    from src.agents.agent import solve_question
    from src.agents.tool_agent import solve_question_tool_first

    base = replace(DataMateConfig(), llm_backend="groq", api_keys=["dummy"])
    tools_runtime = DefaultBackendFactory().create(replace(base, agent_mode="tools"), 1)
    code_runtime = DefaultBackendFactory().create(replace(base, agent_mode="code"), 1)
    assert tools_runtime.solver is solve_question_tool_first
    assert code_runtime.solver is solve_question


def test_predict_overrides_are_reusable_without_argparse(tmp_path):
    original = DataMateConfig()
    updated = with_predict_overrides(
        original,
        llm_backend="groq",
        model="small-model",
        browser_profile_dir=tmp_path / "profile",
        worker_cooldown_sec=None,
    )
    assert original.llm_backend == "chatgpt_web"
    assert updated.llm_backend == "groq"
    assert updated.model == "small-model"
    assert updated.browser_profile_dir == tmp_path / "profile"


@pytest.mark.asyncio
async def test_pipeline_records_model_calls_per_question(dataset):
    split, output, logs = dataset

    async def solve(question, *, llm_client, **kwargs):
        await llm_client.chat_completion([{"role": "user", "content": "first"}])
        await llm_client.chat_completion([{"role": "user", "content": "second"}])
        return {"id": question["id"], "type": "number", "answer": 2}, {"id": question["id"]}

    await BatchPipeline(FakeFactory(solve)).run(
        split, output, logs, replace(DataMateConfig(), llm_backend="groq"),
        question_ids={"q0"}, resume=False,
    )

    assert json.loads((logs / "q0.json").read_text(encoding="utf-8"))["model_calls"] == 2


@pytest.mark.asyncio
async def test_transient_retry_shares_question_model_budget(dataset, monkeypatch):
    split, output, logs = dataset
    monkeypatch.setattr("src.app.pipeline.random.uniform", lambda *args: 0)
    attempts = 0

    async def solve(question, *, llm_client, **kwargs):
        nonlocal attempts
        attempts += 1
        await llm_client.chat_completion([{"role": "user", "content": "calculate"}])
        if attempts == 1:
            raise TimeoutError("transient provider timeout")
        return {"id": question["id"], "type": "number", "answer": 2}, {"id": question["id"]}

    await BatchPipeline(FakeFactory(solve)).run(
        split, output, logs,
        replace(DataMateConfig(), worker_cooldown_sec=0, max_model_calls=2),
        question_ids={"q0"}, resume=False,
    )

    trace = json.loads((logs / "q0.json").read_text(encoding="utf-8"))
    assert attempts == 2
    assert trace["model_calls"] == 2
    assert trace["question_budget"]["model_calls"] == 2


@pytest.mark.asyncio
async def test_budget_exhaustion_abstains_without_stopping_batch(dataset):
    split, output, logs = dataset

    async def solve(question, *, llm_client, **kwargs):
        await llm_client.chat_completion([{"role": "user", "content": "first"}])
        await llm_client.chat_completion([{"role": "user", "content": "second"}])
        return {"id": question["id"], "type": "number", "answer": 2}, {}

    await BatchPipeline(FakeFactory(solve)).run(
        split, output, logs, replace(DataMateConfig(), max_model_calls=1),
        question_ids={"q0"}, resume=False,
    )

    assert json.loads(output.read_text(encoding="utf-8"))["type"] == "abstain"
    trace = json.loads((logs / "q0.json").read_text(encoding="utf-8"))
    assert trace["status"] == "abstained_on_budget"
    assert trace["model_calls"] == 1
    assert trace["answer"] == {"type": "abstain"}
    assert isinstance(trace["elapsed_ms"], int)
    assert all(key in trace for key in ("thinking", "code", "output"))


@pytest.mark.asyncio
async def test_unexpected_solver_error_still_writes_submission_trace_schema(dataset):
    split, output, logs = dataset

    async def solve(question, **kwargs):
        raise RuntimeError("solver failed")

    await BatchPipeline(FakeFactory(solve)).run(
        split, output, logs, replace(DataMateConfig(), llm_backend="local_vllm"),
        question_ids={"q0"}, resume=False,
    )

    trace = json.loads((logs / "q0.json").read_text(encoding="utf-8"))
    assert trace["answer"] == {"type": "abstain"}
    assert isinstance(trace["elapsed_ms"], int)
    assert all(key in trace for key in ("thinking", "code", "output"))


@pytest.mark.asyncio
async def test_inference_does_not_read_reference_answers(dataset, monkeypatch, capsys):
    split, output, logs = dataset
    (split / "answers.jsonl").write_text(
        json.dumps({"id": "q0", "type": "number", "answer": 2}), encoding="utf-8",
    )
    import src.data.dataset as dataset_module

    original_loader = dataset_module.load_jsonl_map
    reference_reads = 0

    def tracked_loader(path):
        nonlocal reference_reads
        reference_reads += 1
        return original_loader(path)

    monkeypatch.setattr(dataset_module, "load_jsonl_map", tracked_loader)

    async def solve(question, **kwargs):
        assert reference_reads == 0
        return {"id": question["id"], "type": "number", "answer": 2}, {"id": question["id"]}

    await BatchPipeline(FakeFactory(solve)).run(
        split, output, logs, replace(DataMateConfig(), llm_backend="groq"),
        question_ids={"q0"}, resume=False,
    )

    assert reference_reads == 1
    assert "ref=" not in capsys.readouterr().out.split("=== EVALUATION SUMMARY")[0]
