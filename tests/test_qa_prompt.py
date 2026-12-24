from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from telecom_ai.llm.ollama_client import OllamaClient
from telecom_ai.llm.structured import StructuredOutputError
from telecom_ai.rag.qa import (
    SYSTEM_PROMPT,
    Answer,
    CitationError,
    answer_with_citations,
    build_qa_user_prompt,
    generate_cited_answer,
    validate_citations,
)
from telecom_ai.rag.retriever import HybridRetriever, RetrievedChunk, RetrieverMode


class _FakeRetriever(HybridRetriever):
    """Minimal retriever stub returning fixed chunks without Chroma/BM25."""

    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self._chunks = chunks
        self.calls: list[tuple[str, int, RetrieverMode | str]] = []

    def retrieve(
        self,
        query: str,
        k: int = 5,
        mode: RetrieverMode | str = RetrieverMode.hybrid,
    ) -> list[RetrievedChunk]:
        self.calls.append((query, k, mode))
        return self._chunks[:k]


def _sample_retrieved() -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            id="tmf/tmf641-service-ordering.md#0",
            text="A TMF641 ServiceOrder requires serviceOrderItem and relatedParty.",
            score=0.032,
            source="tmf/tmf641-service-ordering.md",
            headings=["TMF641 Service Ordering", "Resource: ServiceOrder"],
        ),
        RetrievedChunk(
            id="sops/new-ftth-business.md#1",
            text="Business FTTH orders mandate a static IPv4 allocation.",
            score=0.016,
            source="sops/new-ftth-business.md",
            headings=[],
        ),
    ]


@pytest.fixture
def patched_ollama(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[[list[str]], tuple[OllamaClient, list[dict[str, Any]]]]:
    def install(responses: list[str]) -> tuple[OllamaClient, list[dict[str, Any]]]:
        iterator = iter(responses)
        recorded: list[dict[str, Any]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            recorded.append(json.loads(request.content.decode("utf-8")))
            content = next(iterator)
            return httpx.Response(200, json={"message": {"content": content}})

        transport = httpx.MockTransport(handler)
        original_init = httpx.AsyncClient.__init__

        def patched_init(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            kwargs["transport"] = transport
            original_init(self, *args, **kwargs)

        monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)
        return OllamaClient(host="http://test", model="test-model"), recorded

    return install


def test_build_qa_user_prompt_formats_numbered_chunks_and_sections() -> None:
    chunks = _sample_retrieved()
    prompt = build_qa_user_prompt("What fields does TMF641 require?", chunks)

    assert "[1] id: tmf/tmf641-service-ordering.md#0" in prompt
    assert "source: tmf/tmf641-service-ordering.md" in prompt
    assert "section: TMF641 Service Ordering > Resource: ServiceOrder" in prompt
    assert "[2] id: sops/new-ftth-business.md#1" in prompt
    assert "Question: What fields does TMF641 require?" in prompt
    # Chunk #2 has no headings -> only one "section:" line should appear.
    assert prompt.count("section:") == 1


def test_validate_citations_normalizes_deduplicates_and_rejects_unknown() -> None:
    valid = {"tmf/tmf641-service-ordering.md#0", "sops/new-ftth-business.md#1"}

    cleaned = validate_citations(
        Answer(
            text="  Requires serviceOrderItem [tmf/tmf641-service-ordering.md#0].  ",
            citations=[
                "[tmf/tmf641-service-ordering.md#0]",
                "tmf/tmf641-service-ordering.md#0",
                " sops/new-ftth-business.md#1 ",
            ],
        ),
        valid,
    )
    assert cleaned.text == "Requires serviceOrderItem [tmf/tmf641-service-ordering.md#0]."
    assert cleaned.citations == [
        "tmf/tmf641-service-ordering.md#0",
        "sops/new-ftth-business.md#1",
    ]

    empty_ok = validate_citations(Answer(text="Not stated in context.", citations=[]), valid)
    assert empty_ok.citations == []

    with pytest.raises(CitationError, match=r"invented\.md#99"):
        validate_citations(
            Answer(text="Claim", citations=["tmf/tmf641-service-ordering.md#0", "invented.md#99"]),
            valid,
        )


async def test_answer_with_citations_success(
    patched_ollama: Callable[[list[str]], tuple[OllamaClient, list[dict[str, Any]]]],
) -> None:
    client, recorded = patched_ollama(
        [
            json.dumps(
                {
                    "text": "TMF641 requires serviceOrderItem [tmf/tmf641-service-ordering.md#0].",
                    "citations": ["[tmf/tmf641-service-ordering.md#0]"],
                }
            )
        ]
    )
    retriever = _FakeRetriever(_sample_retrieved())

    answer = await answer_with_citations(
        "What does TMF641 require?",
        retriever,
        k=3,
        mode=RetrieverMode.hybrid,
        client=client,
    )

    assert retriever.calls == [("What does TMF641 require?", 3, RetrieverMode.hybrid)]
    assert answer.citations == ["tmf/tmf641-service-ordering.md#0"]
    assert "serviceOrderItem" in answer.text
    assert len(recorded) == 1
    assert recorded[0]["messages"][0]["content"] == SYSTEM_PROMPT
    assert "[1] id: tmf/tmf641-service-ordering.md#0" in recorded[0]["messages"][1]["content"]


async def test_answer_with_citations_retries_on_hallucinated_citation(
    patched_ollama: Callable[[list[str]], tuple[OllamaClient, list[dict[str, Any]]]],
) -> None:
    client, recorded = patched_ollama(
        [
            json.dumps(
                {
                    "text": "Static IP is mandatory [fake/doc.md#9].",
                    "citations": ["fake/doc.md#9"],
                }
            ),
            json.dumps(
                {
                    "text": "Static IP is mandatory [sops/new-ftth-business.md#1].",
                    "citations": ["sops/new-ftth-business.md#1"],
                }
            ),
        ]
    )

    answer = await generate_cited_answer(
        "Does business FTTH need a static IP?",
        _sample_retrieved(),
        client=client,
        max_retries=1,
    )

    assert len(recorded) == 2
    assert "Unresolved citation(s):" in recorded[1]["messages"][1]["content"]
    assert "fake/doc.md#9" in recorded[1]["messages"][1]["content"]
    assert answer.citations == ["sops/new-ftth-business.md#1"]


async def test_answer_with_citations_raises_citation_error_when_retries_exhausted(
    patched_ollama: Callable[[list[str]], tuple[OllamaClient, list[dict[str, Any]]]],
) -> None:
    bad = json.dumps({"text": "Answer", "citations": ["bogus#0"]})
    client, recorded = patched_ollama([bad, bad])

    with pytest.raises(CitationError, match="bogus#0") as exc_info:
        await generate_cited_answer(
            "What is required?",
            _sample_retrieved(),
            client=client,
            max_retries=1,
        )

    assert isinstance(exc_info.value, StructuredOutputError)
    assert len(recorded) == 2


async def test_answer_with_citations_no_chunks_skips_llm(
    patched_ollama: Callable[[list[str]], tuple[OllamaClient, list[dict[str, Any]]]],
) -> None:
    client, recorded = patched_ollama([])
    retriever = _FakeRetriever([])

    answer = await answer_with_citations("Unmatched question?", retriever, client=client)

    assert recorded == []
    assert answer.citations == []
    assert "No relevant" in answer.text


async def test_answer_with_citations_empty_question_raises() -> None:
    retriever = _FakeRetriever(_sample_retrieved())
    with pytest.raises(ValueError, match="question"):
        await answer_with_citations("   ", retriever)
