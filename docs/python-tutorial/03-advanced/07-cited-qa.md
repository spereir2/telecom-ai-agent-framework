# Cited Q&A

Retrieval finds chunks. Generation must answer **from those chunks** and name them. `src/telecom_ai/rag/qa.py` builds the prompt, asks the model for an `Answer`, and rejects citations that were not in the retrieved set.

## Two entry points

```140:158:src/telecom_ai/rag/qa.py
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
```

- `answer_with_citations` is the CLI path: retrieve, then generate.
- `generate_cited_answer` accepts chunks already retrieved. The eval runner uses that split so it can score hit-rate on the same chunks the model sees.

## Empty retrieval short-circuit

```117:118:src/telecom_ai/rag/qa.py
    if not chunks:
        return Answer(text=_NO_CONTEXT_MESSAGE, citations=[])
```

If nothing was retrieved, the code returns a fixed message and **does not call Ollama**. Tests assert that the mock transport recorded zero requests.

## Building the user prompt

```39:54:src/telecom_ai/rag/qa.py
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
```

Each chunk is numbered and labelled with the exact id the model must copy. Headings become a `section:` breadcrumb when present. The system prompt (quoted in [03-prompts-and-few-shot.md](03-prompts-and-few-shot.md)) tells the model to cite those ids inline and in the `citations` list.

## Normalising and validating citations

```57:58:src/telecom_ai/rag/qa.py
def _normalize_citation(raw: str) -> str:
    return raw.strip().strip("[]").strip()
```

Models often wrap ids in brackets. Normalisation strips whitespace and brackets. `validate_citations` then:

1. Drops empty strings.
2. Collects ids that are not in the retrieved set.
3. Deduplicates while preserving order.
4. Raises `CitationError` if any id was illegal.
5. Returns a cleaned `Answer`.

```79:84:src/telecom_ai/rag/qa.py
    if invalid:
        raise CitationError(
            f"Unresolved citation(s): {invalid}. Allowed chunk ids: {sorted(allowed)}"
        )

    return Answer(text=answer.text.strip(), citations=cleaned)
```

The error message lists both the offending ids and the allowed set, which becomes useful feedback on retry.

## Binding validation into the structured-output loop

`coerce_to_model` retries on `ValidationError`. Citation checking is attached as a Pydantic model validator on a dynamically created subclass. That mechanism is the subject of [09-dynamic-models.md](09-dynamic-models.md). The call looks like this:

```120:131:src/telecom_ai/rag/qa.py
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
```

If retries are exhausted and the failure message contains `Unresolved citation(s):`, the function raises `CitationError` rather than a generic `StructuredOutputError`. Other structured-output failures propagate unchanged.

## What "verified citations" means

The README sample transcript ends with:

```text
Citations:
  - [tmf/tmf641-service-ordering.md#2]
  - [sops/new-ftth-residential.md#0]
```

Those ids survived normalisation and membership checks. `kb-show tmf/tmf641-service-ordering.md#2` can print the underlying chunk so a human can audit the answer.

## Try this

Read `test_answer_with_citations_retries_on_hallucinated_citation`. What citation does the first mock response invent, and what string must appear in the second request's user message?

Hints: [../exercises.md](../exercises.md#03-advanced07-cited-qa).

## Further reading

- [Pydantic model validators](https://docs.pydantic.dev/latest/concepts/validators/#model-validators)
- Architecture task 7: [../../architecture-m2.md](../../architecture-m2.md)
- Next: [Evaluation harnesses](08-evaluation-harnesses.md)
