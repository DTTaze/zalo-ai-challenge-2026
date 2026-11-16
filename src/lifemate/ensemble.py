"""Step-level ensemble of several LoRA agents on ONE ToolEnv (the kit allows exactly one ToolEnv per sample and counts every call).

At every turn each member sees the same trajectory (assistant calls + tool results so far) under its own orchestration (system
prompt and request message: E1, E1D, E1P, or E1P2), all members are asked in parallel, and the proposals are voted: a proposal is the
ordered list of (tool name, canonical arguments), or STOP when the member emits no call. The proposal with highest weighted votes wins;
ties go to the earliest member in the list. The agent loop (lifemate.agent.execute) then executes only the winning proposal, so
one trajectory is run, exactly as with a single model.
"""
from __future__ import annotations

import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from .agent import prompt_for, user_message
from .llm import LocalChat

UNSEEN_APPS = {"grocery", "ecommerce", "pantry", "train_bus_tickets", "parking", "tv", "stocks", "air_purifier", "robot_vacuum"}


def _proposal_key(response: dict) -> str:
    message = response["choices"][0]["message"]
    calls = message.get("tool_calls") or []
    if not calls:
        return "STOP"
    out = []
    for call in calls:
        fn = call.get("function", {})
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except (TypeError, ValueError):
            args = fn.get("arguments")
        out.append([fn.get("name"), args])
    return json.dumps(out, ensure_ascii=False, sort_keys=True)


class EnsembleChat:
    def __init__(self, url: str, members: list[tuple[str, str]], timeout: float = 25) -> None:
        """members: [(served model name, orchestration), ...]; the first is the tie-breaker."""
        if not members:
            raise ValueError("empty ensemble")
        self.members = [(LocalChat(url, name, timeout), name, orch) for name, orch in members]
        self.pool = ThreadPoolExecutor(max_workers=len(members))
        self.heads: dict[str, tuple[dict, dict]] = {}
        self.last_votes: list[dict] = []
        self.current_weights: list[float] = [1.0] * len(members)

    def bind(self, item: dict, transcript: str, specs: list[dict]) -> None:
        self.heads = {orch: ({"role": "system", "content": prompt_for(orch)}, user_message(item, transcript, orch, specs))
                      for _, _, orch in self.members}
        
        # Adaptive domain-aware voting weights
        installed = {s.get("_app", {}).get("id") for s in specs if s.get("_app")}
        has_unseen = bool(installed & UNSEEN_APPS)
        
        weights = []
        for _, name, _ in self.members:
            w = 1.0
            n_low = name.lower()
            if "p2" in n_low:
                w += 0.5  # Newest unified LoRA with recovery & unseen support
            if has_unseen and "synth" in n_low:
                w += 0.6  # Boost synthetic specialist for unseen apps
            elif not has_unseen and "p1" in n_low:
                w += 0.4  # Boost gold baseline specialist
            weights.append(w)
        self.current_weights = weights

    def _view(self, messages: list[dict], orch: str) -> list[dict]:
        """The agent's messages with the system prompt and the request message of this member's orchestration."""
        system, user = self.heads[orch]
        out = list(messages)
        out[0] = system
        idx = next(i for i, m in enumerate(out) if m.get("role") == "user")
        out[idx] = user
        return out

    def complete(self, messages: list[dict], tools: list[dict], timeout: float | None = None) -> dict:
        futures = [self.pool.submit(chat.complete, self._view(messages, orch), tools, timeout) for chat, _, orch in self.members]
        responses, errors = [], []
        for f in futures:
            try:
                responses.append(f.result())
            except Exception as exc:   # a failed member just loses its vote
                responses.append(None)
                errors.append(f"{type(exc).__name__}: {exc}")
        keys = [(_proposal_key(r) if r is not None else None) for r in responses]
        
        # Weighted voting
        weighted_scores: dict[str, float] = {}
        for k, w in zip(keys, self.current_weights):
            if k is not None:
                weighted_scores[k] = weighted_scores.get(k, 0.0) + w

        if not weighted_scores:
            raise RuntimeError("every ensemble member failed: " + "; ".join(errors))
        
        best_score = max(weighted_scores.values())
        # Earliest candidate achieving max score wins (tie-breaker)
        winner = next(k for k in keys if k is not None and weighted_scores[k] == best_score)
        chosen = responses[keys.index(winner)]
        self.last_votes.append({"members": [name for _, name, _ in self.members], "keys": keys, "winner": keys.index(winner),
                                "weights": self.current_weights, "agreement": f"{best_score:.1f}/{sum(self.current_weights):.1f}", "errors": errors})
        return chosen
