"""JSONL checkpoint storage; inference and scoring do not belong here."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.domain.evaluator import load_jsonl_map


class JsonlCheckpointStore:
    def __init__(self, output: Path, logs: Path) -> None:
        self.output = output
        self.logs = logs

    def load(self, *, resume: bool) -> dict[str, dict[str, Any]]:
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.logs.mkdir(parents=True, exist_ok=True)
        if not resume:
            self.output.write_text("", encoding="utf-8")
            return {}
        return load_jsonl_map(self.output)

    def provider_error_retry_ids(self, predictions: dict[str, dict[str, Any]]) -> set[str]:
        """Retry only abstentions caused by a transport outage, not model abstentions."""
        retry_ids: set[str] = set()
        for question_id, prediction in predictions.items():
            if prediction.get("type") != "abstain":
                continue
            trace = self.read_trace(question_id)
            errors = [str(trace.get("error") or "")]
            errors.extend(str(item.get("tool_error") or "") for item in trace.get("tool_attempts") or [] if isinstance(item, dict))
            if trace.get("status") == "abstained_on_error" and any(
                marker in error.lower()
                for error in errors
                for marker in ("status 530", "status 520", "status 521", "status 522", "status 523", "endpoint unavailable")
            ):
                retry_ids.add(question_id)
        return retry_ids

    def append(self, prediction: dict[str, Any], trace: dict[str, Any]) -> None:
        with self.output.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(prediction, ensure_ascii=False) + "\n")
            stream.flush()
        self.write_trace(prediction["id"], trace)

    def write_trace(self, question_id: str, trace: dict[str, Any]) -> None:
        (self.logs / f"{question_id}.json").write_text(
            json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def read_trace(self, question_id: str) -> dict[str, Any]:
        path = self.logs / f"{question_id}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return {"id": question_id, "execution_trace": []}

    def write_retry_trace(self, question_id: str, retry: int, trace: dict[str, Any]) -> None:
        (self.logs / f"{question_id}.retry{retry}.trace").write_text(
            json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def finalize(
        self,
        questions: list[dict[str, Any]],
        predictions: dict[str, dict[str, Any]],
        *,
        fill_ids: set[str],
    ) -> int:
        """Deduplicate retries and preserve earlier results outside this run's filter."""
        lines = []
        filled_ids: list[str] = []
        for question in questions:
            question_id = question["id"]
            record = predictions.get(question_id)
            if record is None and question_id in fill_ids:
                record = {"id": question_id, "type": "abstain"}
                filled_ids.append(question_id)
            if record is not None:
                lines.append(json.dumps(record, ensure_ascii=False))
        temporary = self.output.with_name(self.output.name + ".tmp")
        temporary.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        temporary.replace(self.output)
        for question_id in filled_ids:
            trace = self.read_trace(question_id)
            trace.update({
                "id": question_id, "answer": {"type": "abstain"},
                "elapsed_ms": int(round(float(trace.get("elapsed_time") or 0) * 1000)),
                "final_answer": {"id": question_id, "type": "abstain"},
                "status": "filled_abstain",
            })
            for key in ("thinking", "code", "output"):
                trace.setdefault(key, None)
            self.write_trace(question_id, trace)
        return len(lines)
