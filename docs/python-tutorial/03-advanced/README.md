# 03 — Advanced

These chapters assume the [intermediate](../02-intermediate/README.md) material. They follow the AI-agent patterns that M1 and M2 actually implement: async HTTP, structured outputs, prompts, hybrid RAG, cited answers, evaluation, a dynamically built Pydantic subclass, and packaging.

Tool calling, planning loops, MCP, and multi-agent orchestration are **not** in this codebase yet. The [project README](../../../README.md) lists them as M3–M6. This folder teaches the foundation those later milestones will sit on.

| Chapter | File | You will learn |
|---|---|---|
| 1 | [01-async-await.md](01-async-await.md) | `async def`, `await`, and `asyncio.run` around Ollama calls. |
| 2 | [02-structured-outputs.md](02-structured-outputs.md) | JSON mode, schema-guided generation, and the re-ask loop. |
| 3 | [03-prompts-and-few-shot.md](03-prompts-and-few-shot.md) | System prompts, rules, and few-shot examples. |
| 4 | [04-rag-chunking.md](04-rag-chunking.md) | Markdown heading stacks, token budgets, and overlap. |
| 5 | [05-embeddings-and-vector-store.md](05-embeddings-and-vector-store.md) | MiniLM embeddings, lazy loading, and ChromaDB. |
| 6 | [06-bm25-and-hybrid-retrieval.md](06-bm25-and-hybrid-retrieval.md) | Lexical search, cosine similarity, and Reciprocal Rank Fusion. |
| 7 | [07-cited-qa.md](07-cited-qa.md) | Grounded prompts, citation validation, and refusal when context is empty. |
| 8 | [08-evaluation-harnesses.md](08-evaluation-harnesses.md) | Schema validity, hit-rate, keyword overlap, and LLM-as-judge. |
| 9 | [09-dynamic-models.md](09-dynamic-models.md) | Building an `Answer` subclass whose validator closes over retrieved ids. |
| 10 | [10-packaging-and-ci.md](10-packaging-and-ci.md) | Hatchling, Ruff, mypy, pre-commit, Make, and GitHub Actions. |

Next: [04-codebase-walkthroughs](../04-codebase-walkthroughs/README.md).

Back to the [tutorial home](../README.md).
