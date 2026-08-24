"""``InMemoryMemoryProvider`` — a real, dependency-free ``MemoryProvider`` (AR-009).

Ships in the package itself, not just tests — the same role
``FakeModelProvider`` (AR-005) plays for ``ModelProvider``. Stores committed
candidates in a plain list and does a naive keyword-overlap ranking for
retrieval; nowhere close to a production memory backend (that's exactly
what KGK's adapter, AR-010, is for), but real enough to exercise the full
retrieve/commit cycle in tests, demos, and reference agents without any
external dependency.
"""

from __future__ import annotations

from collections.abc import Sequence

from agent_runtime.contracts import RunContext
from agent_runtime.memory.candidate import MemoryCandidate
from agent_runtime.memory.query import MemoryQuery
from agent_runtime.memory.result import MemoryResult


def _text_of(content: object) -> str:
    return content if isinstance(content, str) else str(content)


def _score(query_text: str, content_text: str) -> float:
    query_words = set(query_text.lower().split())
    content_words = set(content_text.lower().split())
    if not query_words:
        return 0.0
    return len(query_words & content_words) / len(query_words)


class InMemoryMemoryProvider:
    """Stores memories in an in-process list. Not persistent, not shared
    across processes — a real but minimal reference implementation."""

    def __init__(self) -> None:
        self._records: list[MemoryResult] = []

    async def commit(self, candidate: MemoryCandidate, *, context: RunContext) -> MemoryResult:
        result = MemoryResult(content=candidate.content, metadata=dict(candidate.metadata))
        self._records.append(result)
        return result

    async def retrieve(self, query: MemoryQuery, *, context: RunContext) -> Sequence[MemoryResult]:
        if query.text is None:
            # No query text: return the most recently committed records.
            return tuple(reversed(self._records[-query.top_k :]))

        scored = [
            (record, _score(query.text, _text_of(record.content)))
            for record in self._records
        ]
        scored = [(record, score) for record, score in scored if score > 0]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        top = scored[: query.top_k]
        return tuple(record.model_copy(update={"score": score}) for record, score in top)

    def __len__(self) -> int:
        return len(self._records)
