"""QA chain: assemble prompt with retrieved chunks and emit a cited answer."""

from __future__ import annotations

from collections.abc import Collection, Sequence

from pydantic import BaseModel, Field, model_validator

from telecom_ai.llm.ollama_client import OllamaClient
from telecom_ai.llm.structured import StructuredOutputError, coerce_to_model
from telecom_ai.rag.retriever import HybridRetriever, RetrievedChunk, RetrieverMode

SYSTEM_PROMPT = """You are a telecom service provisioning assistant answering questions from a grounded knowledge base (TMF641, TMF640, product catalogue, and provisioning SOPs).

Rules:
- Answer ONLY using facts explicitly stated in the provided context chunks. Do not rely on outside knowledge or invent requirements, product codes, or field names.
- Output ONLY a single JSON object matching the provided schema: {"text": "...", "citations": ["..."]}. No markdown fences or extra prose.
- Inside "text", cite supporting chunks inline using their exact chunk id in square brackets, e.g. [tmf/tmf641-service-ordering.md#0].
- In "citations", list every chunk id that supports your answer, copied verbatim from the "id:" headers in the context chunks.
- Never invent or alter chunk ids. Every entry in "citations" must exactly match one of the provided chunk ids.
- If the provided context does not contain enough information to answer the question, state that clearly in "text" and return an empty "citations" list [].
"""

_NO_CONTEXT_MESSAGE = "No relevant knowledge-base chunks were found to answer this question."


class CitationError(StructuredOutputError):
    """Raised when an LLM answer cites chunk IDs not present in the retrieved set."""


class Answer(BaseModel):
    text: str = Field(..., min_length=1)
    citations: list[str] = Field(default_factory=list)


def build_qa_user_prompt(question: str, chunks: Sequence[RetrievedChunk]) -> str:
    """Format numbered retrieved chunks and the user question into a QA prompt."""
    sections: list[str] = []
    for idx, chunk in enumerate(chunks, start=1):
        header_lines = [
            f"[{idx}] id: {chunk.id}",
            f"source: {chunk.source}",
        ]
        if chunk.headings:
            header_lines.append(f"section: {' > '.join(chunk.headings)}")
        header = "\n".join(header_lines)
        sections.append(f"{header}\n---\n{chunk.text}")

    context_block = "\n\n".join(sections)
    return (
        f"Context chunks:\n\n{context_block}\n\n"
        f"Question: {question.strip()}\n\n"
        "Respond with JSON matching the Answer schema."
    )


def _normalize_citation(raw: str) -> str:
    return raw.strip().strip("[]").strip()


def validate_citations(answer: Answer, valid_ids: Collection[str]) -> Answer:
    """Normalise, deduplicate, and verify that every citation resolves to a retrieved chunk id."""
    allowed = set(valid_ids)
    cleaned: list[str] = []
    seen: set[str] = set()
    invalid: list[str] = []

    for raw in answer.citations:
        cid = _normalize_citation(raw)
        if not cid:
            continue
        if cid not in allowed:
            invalid.append(cid)
            continue
        if cid not in seen:
            seen.add(cid)
            cleaned.append(cid)

    if invalid:
        raise CitationError(
            f"Unresolved citation(s): {invalid}. Allowed chunk ids: {sorted(allowed)}"
        )

    return Answer(text=answer.text.strip(), citations=cleaned)


def _bound_answer_model(valid_ids: frozenset[str]) -> type[Answer]:
    """Return an Answer subclass whose validator enforces citation resolution during retries."""

    class _ValidatedAnswer(Answer):
        @model_validator(mode="after")
        def _check_citations(self) -> _ValidatedAnswer:
            try:
                validated = validate_citations(self, valid_ids)
            except CitationError as exc:
                # Pydantic only converts ValueError/AssertionError into ValidationError,
                # which lets coerce_to_model retry with the error appended to the prompt.
                raise ValueError(str(exc)) from exc
            self.text = validated.text
            self.citations = validated.citations
            return self

    _ValidatedAnswer.__name__ = Answer.__name__
    return _ValidatedAnswer


async def generate_cited_answer(
    question: str,
    chunks: Sequence[RetrievedChunk],
    *,
    client: OllamaClient | None = None,
    max_retries: int | None = None,
) -> Answer:
    """Generate a grounded ``Answer`` from already-retrieved chunks and verify citations."""
    if not question.strip():
        raise ValueError("question must not be empty")
    if not chunks:
        return Answer(text=_NO_CONTEXT_MESSAGE, citations=[])

    valid_ids = frozenset(chunk.id for chunk in chunks)
    user_prompt = build_qa_user_prompt(question, chunks)
    bound_cls = _bound_answer_model(valid_ids)

    try:
        result = await coerce_to_model(
            bound_cls,
            system=SYSTEM_PROMPT,
            user=user_prompt,
            client=client,
            max_retries=max_retries,
        )
    except StructuredOutputError as exc:
        if "Unresolved citation(s):" in str(exc):
            raise CitationError(str(exc)) from exc
        raise

    return Answer(text=result.text, citations=list(result.citations))


async def answer_with_citations(
    question: str,
    retriever: HybridRetriever,
    k: int = 5,
    mode: RetrieverMode | str = RetrieverMode.hybrid,
    *,
    client: OllamaClient | None = None,
    max_retries: int | None = None,
) -> Answer:
    """Retrieve relevant chunks, call the LLM, validate citations, and return ``Answer``."""
    if not question.strip():
        raise ValueError("question must not be empty")
    chunks = retriever.retrieve(question, k=k, mode=mode)
    return await generate_cited_answer(
        question,
        chunks,
        client=client,
        max_retries=max_retries,
    )
