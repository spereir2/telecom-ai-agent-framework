# Python tutorial through the telecom-ai-agent-framework codebase

This tutorial teaches Python by reading the code in this repository. It is written for someone who can already follow a program, but who wants a guided path from everyday Python through the libraries and AI-agent patterns this project actually uses.

**telecom-ai-agent-framework** is a local-LLM agentic framework for telecom **service provisioning**. Milestone 1 (`nl-order`) turns a natural-language broadband order into a validated TMF641-flavoured `ServiceOrder` JSON object using a local Ollama model. Milestone 2 adds a grounded hybrid-RAG knowledge base (`kb-ingest` / `kb-ask` / `kb-show`) over TMF641, TMF640, a product catalogue, and provisioning SOPs, with verified citations. The Python lives mainly under `src/telecom_ai/`, with tests in `tests/` and evaluation harnesses in `evals/`.

Existing architecture notes remain in [`docs/`](../architecture-m1.md). This folder is a separate, code-first reading course.

## How to use this tutorial

1. Open the cited file beside the chapter. Line numbers in citations match the current source.
2. Read the excerpt, then the plain-English notes under it.
3. Follow the cross-links when a later chapter depends on an earlier idea.
4. Try the short exercise at the end of each chapter. Hints and answers sit in [exercises.md](exercises.md).
5. Use [glossary.md](glossary.md) when a term such as *RRF* or *TMF641* is new.

Keep a terminal handy. These commands are useful while you read, and they do not change application behaviour:

```bash
python -c "from telecom_ai.config import settings; print(settings.ollama_model)"
python -c "from telecom_ai.schemas import ServiceOrder; print(ServiceOrder.model_json_schema()['title'])"
ruff check .
mypy
pytest tests/test_schemas.py tests/test_chunker.py
```

Install the project first if you have not already:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Suggested reading order

Read the folders in order. Inside each folder, follow the numbered files.

| Stage | Folder | What you will be able to do afterwards |
|---|---|---|
| 1 | [01-basics/](01-basics/README.md) | Read modules, functions, collections, control flow, comprehensions, f-strings, exceptions, and basic type hints in this repo. |
| 2 | [02-intermediate/](02-intermediate/README.md) | Follow classes, dataclasses, Pydantic models, enums, settings, typing, context managers, decorators, iterators, pathlib/JSON/regex, httpx, Typer, and pytest. |
| 3 | [03-advanced/](03-advanced/README.md) | Trace async I/O, structured LLM outputs, prompts, RAG (chunking, embeddings, BM25, RRF), cited Q&A, eval harnesses, dynamic Pydantic models, packaging, and CI. |
| 4 | [04-codebase-walkthroughs/](04-codebase-walkthroughs/README.md) | Walk four end-to-end flows, naming each file and function along the way. |

If you already know Python well, skim [01-basics](01-basics/README.md), then start at [02-intermediate](02-intermediate/README.md). If you want the system story first, read [the architecture overview](#how-the-packages-fit-together) below, then return to the basics.

## How the packages fit together

Two user-facing flows share one local Ollama process and one `telecom_ai` package:

- **M1 order intake** (`nl-order` → `telecom_ai.cli`) asks the model for JSON, then validates it as a `ServiceOrder`.
- **M2 knowledge base** (`kb-ingest` / `kb-ask` / `kb-show` → `telecom_ai.rag.cli`) chunks `corpus/`, indexes it, retrieves, and answers with citations.

Evaluation scripts in `evals/` reuse the same LLM helpers.

```mermaid
flowchart TB
    subgraph entry["CLI entry points"]
        NL["nl-order<br/>telecom_ai.cli"]
        ING["kb-ingest"]
        ASK["kb-ask"]
        SHOW["kb-show"]
        EVAL["evals.runner / evals.qa_runner"]
    end

    subgraph pkg["src/telecom_ai"]
        CFG["config.py Settings"]
        SCH["schemas/ ServiceOrder"]
        PR["prompts/order_intake.py"]
        LLM["llm/ OllamaClient + coerce_to_model"]
        RAG["rag/ chunker, embeddings, store, BM25, retriever, QA"]
    end

    subgraph local["Local services and data"]
        OLL["Ollama http://localhost:11434"]
        CORP["corpus/*.md"]
        CHR[".chroma/ ChromaDB + bm25_index.pkl"]
    end

    NL --> PR
    NL --> SCH
    NL --> LLM
    ASK --> RAG
    ING --> RAG
    SHOW --> RAG
    EVAL --> LLM
    EVAL --> RAG
    LLM --> CFG
    LLM --> OLL
    RAG --> LLM
    RAG --> CORP
    RAG --> CHR
```

A useful mental model:

1. **Schemas** (`telecom_ai.schemas`) are the contract. The model must emit JSON that Pydantic can validate.
2. **`coerce_to_model`** is the shared retry loop: call Ollama in JSON mode, parse, validate, and re-ask with the error if needed.
3. **RAG** never trusts the model blindly. Retrieved chunk ids become the only legal citations, enforced by a Pydantic validator.
4. **Evals** score the same pipelines offline against JSONL datasets.

## Map from concepts to files

| Concept | Start here |
|---|---|
| Package layout, `src/`, `__init__.py`, `pyproject.toml` | [01-basics/01-modules-packages-and-imports.md](01-basics/01-modules-packages-and-imports.md) |
| Functions, defaults, keyword-only arguments | [01-basics/02-functions.md](01-basics/02-functions.md) |
| `str`, `int`, `list`, `dict`, `set`, `tuple` | [01-basics/03-data-types-and-collections.md](01-basics/03-data-types-and-collections.md) |
| `if`, `for`, `while`, `try` | [01-basics/04-control-flow.md](01-basics/04-control-flow.md) |
| Comprehensions | [01-basics/05-comprehensions.md](01-basics/05-comprehensions.md) |
| f-strings | [01-basics/06-f-strings.md](01-basics/06-f-strings.md) |
| Exceptions | [01-basics/07-exceptions.md](01-basics/07-exceptions.md) |
| Basic type hints | [01-basics/08-type-hints-basics.md](01-basics/08-type-hints-basics.md) |
| Classes | [02-intermediate/01-classes.md](02-intermediate/01-classes.md) |
| Dataclasses | [02-intermediate/02-dataclasses.md](02-intermediate/02-dataclasses.md) |
| Pydantic v2 models | [02-intermediate/03-pydantic-models.md](02-intermediate/03-pydantic-models.md) |
| `StrEnum` | [02-intermediate/04-enums.md](02-intermediate/04-enums.md) |
| pydantic-settings | [02-intermediate/05-pydantic-settings.md](02-intermediate/05-pydantic-settings.md) |
| Generics, `Sequence`, `Annotated`, PEP 695 | [02-intermediate/06-typing.md](02-intermediate/06-typing.md) |
| Context managers | [02-intermediate/07-context-managers.md](02-intermediate/07-context-managers.md) |
| Decorators | [02-intermediate/08-decorators.md](02-intermediate/08-decorators.md) |
| Iterators, `zip`, `pairwise` | [02-intermediate/09-iterators.md](02-intermediate/09-iterators.md) |
| pathlib, JSON, regex, pickle | [02-intermediate/10-pathlib-json-regex-pickle.md](02-intermediate/10-pathlib-json-regex-pickle.md) |
| httpx | [02-intermediate/11-httpx.md](02-intermediate/11-httpx.md) |
| Typer and Rich | [02-intermediate/12-typer-and-rich.md](02-intermediate/12-typer-and-rich.md) |
| pytest | [02-intermediate/13-pytest.md](02-intermediate/13-pytest.md) |
| `async` / `await` / asyncio | [03-advanced/01-async-await.md](03-advanced/01-async-await.md) |
| Structured LLM outputs and retries | [03-advanced/02-structured-outputs.md](03-advanced/02-structured-outputs.md) |
| System prompts and few-shot examples | [03-advanced/03-prompts-and-few-shot.md](03-advanced/03-prompts-and-few-shot.md) |
| Markdown chunking | [03-advanced/04-rag-chunking.md](03-advanced/04-rag-chunking.md) |
| Embeddings and ChromaDB | [03-advanced/05-embeddings-and-vector-store.md](03-advanced/05-embeddings-and-vector-store.md) |
| BM25 and Reciprocal Rank Fusion | [03-advanced/06-bm25-and-hybrid-retrieval.md](03-advanced/06-bm25-and-hybrid-retrieval.md) |
| Cited Q&A | [03-advanced/07-cited-qa.md](03-advanced/07-cited-qa.md) |
| Evaluation harnesses | [03-advanced/08-evaluation-harnesses.md](03-advanced/08-evaluation-harnesses.md) |
| Dynamic Pydantic subclasses | [03-advanced/09-dynamic-models.md](03-advanced/09-dynamic-models.md) |
| Packaging, Ruff, mypy, CI | [03-advanced/10-packaging-and-ci.md](03-advanced/10-packaging-and-ci.md) |
| Natural language to `ServiceOrder` | [04-codebase-walkthroughs/01-nl-order.md](04-codebase-walkthroughs/01-nl-order.md) |
| Corpus ingest | [04-codebase-walkthroughs/02-kb-ingest.md](04-codebase-walkthroughs/02-kb-ingest.md) |
| Grounded `kb-ask` | [04-codebase-walkthroughs/03-kb-ask.md](04-codebase-walkthroughs/03-kb-ask.md) |
| M1 and M2 evals | [04-codebase-walkthroughs/04-eval-harnesses.md](04-codebase-walkthroughs/04-eval-harnesses.md) |

## What this codebase does not use

A few Python and agent features are common in other projects and absent here. Knowing that saves hunting:

- There is **no logging module**. Failures surface as exceptions or CLI messages.
- There is **no `enum.Enum`**. Closed sets of strings use `enum.StrEnum` (see [02-intermediate/04-enums.md](02-intermediate/04-enums.md)).
- There is **no `typing.Protocol`, `Literal`, or `TypedDict`**.
- The walrus operator (`:=`) does not appear.
- `match` / `case` does not appear. Branching uses `if` / `elif`.
- Tool calling, LangGraph workflows, NETCONF, MCP, and multi-agent orchestration are **roadmap items** (M3+). M1 and M2 stop at structured outputs and cited RAG.
- Local development uses **native Ollama**, not Docker. The optional GitHub eval workflow starts an Ollama container as a CI service.

## Further reading

- [Python tutorial](https://docs.python.org/3/tutorial/)
- [PEP 8 – Style Guide for Python Code](https://peps.python.org/pep-0008/)
- Existing system docs: [../architecture-m1.md](../architecture-m1.md), [../architecture-m2.md](../architecture-m2.md)
- Project overview: [../../README.md](../../README.md)
