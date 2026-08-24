"""Shared test doubles for KGK adapter tests.

Not a test module itself (no ``test_`` prefix) — imported by the actual test
modules in this directory. Named ``kgk_doubles`` (not ``doubles``) per this
repo's established convention: every ``tests/<subpkg>/`` doubles module
needs a unique bare module name, since pytest's default "prepend" import
mode collides same-named modules across directories.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.contracts import RunContext, RunRequest


def make_context(*, run_id: str = "run-1", agent_id: str = "agent-1") -> RunContext:
    request = RunRequest(run_id=run_id, agent_id=agent_id, input={})
    return RunContext.from_request(request)


class FakeKGKClient:
    """A structural stand-in for a real KGK client, satisfying the
    KGKClient Protocol without needing kgk installed at all."""

    def __init__(self) -> None:
        self.query_calls: list[dict[str, Any]] = []
        self.ingest_calls: list[dict[str, Any]] = []
        self._next_id = 0

    async def query(self, *, text: str | None, top_k: int, filters: dict[str, Any]) -> list[dict[str, Any]]:
        self.query_calls.append({"text": text, "top_k": top_k, "filters": filters})
        return [
            {"id": "kgk-1", "content": "first record", "score": 0.9, "metadata": {"tag": "a"}},
            {"id": "kgk-2", "content": "second record", "score": 0.5},
        ][:top_k]

    async def ingest(self, *, content: Any, metadata: dict[str, Any]) -> dict[str, Any]:
        self.ingest_calls.append({"content": content, "metadata": metadata})
        self._next_id += 1
        return {"id": f"kgk-new-{self._next_id}", "content": content, "metadata": metadata}
