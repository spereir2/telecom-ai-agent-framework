# Dynamic Pydantic models

Most models in this repository are declared once at import time. Citation checking needs a model whose validator knows **this request's** retrieved ids. `qa.py` builds that model at runtime: a nested class, a closure, and a renamed `__name__`.

## Why a subclass?

`coerce_to_model` only knows how to retry on JSON errors, `ValidationError`, and `OllamaError`. It does not know about citations. If citation checking happened **after** `coerce_to_model` returned, a hallucinated id would not trigger a re-ask.

The solution: make citation failure look like Pydantic validation failure.

## The factory

```87:104:src/telecom_ai/rag/qa.py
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
```

Read it in layers:

1. **`valid_ids` is a closure variable.** The nested class and validator can see the frozenset from the enclosing call. Each `generate_cited_answer` invocation builds a fresh subclass bound to that question's chunks.
2. **`class _ValidatedAnswer(Answer)`** inherits fields and JSON schema from `Answer`. Ollama still sees an `Answer`-shaped schema.
3. **`@model_validator(mode="after")`** runs after fields parse. It calls `validate_citations`.
4. **`CitationError` becomes `ValueError`.** Pydantic wraps `ValueError` as `ValidationError`, which `coerce_to_model` already catches. The retry prompt then includes `Unresolved citation(s): ...`.
5. **Successful validation writes cleaned fields back** onto `self` (stripped text, normalised citations).
6. **`_ValidatedAnswer.__name__ = Answer.__name__`** makes `model_json_schema()` title the schema `Answer` rather than `_ValidatedAnswer`, so the prompt and schema stay aligned with what the system message describes.

## Nested classes

A class defined inside a function is a **nested class**. It is a normal class object; the function returns it. Tests never import `_ValidatedAnswer` directly. They observe the behaviour: a bad citation causes a second HTTP call whose user message contains the illegal id.

```187:190:tests/test_qa_prompt.py
    assert len(recorded) == 2
    assert "Unresolved citation(s):" in recorded[1]["messages"][1]["content"]
    assert "fake/doc.md#9" in recorded[1]["messages"][1]["content"]
    assert answer.citations == ["sops/new-ftth-business.md#1"]
```

## After coercion

```137:137:src/telecom_ai/rag/qa.py
    return Answer(text=result.text, citations=list(result.citations))
```

The result is an instance of the subclass. The function copies fields into a plain `Answer` so callers depend on the public model, not the dynamic type.

## Metaprogramming, kept small

This is the only runtime class construction in the codebase. There are no metaclasses, no `type(name, bases, dict)` calls, and no import hooks. The pattern is: **close over request-specific data, reuse the generic retry loop**.

## Try this

Explain why `valid_ids` is a `frozenset` rather than a `list`. Then explain why the validator raises `ValueError` instead of `CitationError`.

Hints: [../exercises.md](../exercises.md#03-advanced09-dynamic-models).

## Further reading

- [Python tutorial: Nested scopes](https://docs.python.org/3/tutorial/classes.html#python-scopes-and-namespaces)
- [Pydantic model validators](https://docs.pydantic.dev/latest/concepts/validators/#model-validators)
- [Library reference: `frozenset`](https://docs.python.org/3/library/stdtypes.html#frozenset)
- Next: [Packaging and CI](10-packaging-and-ci.md)
