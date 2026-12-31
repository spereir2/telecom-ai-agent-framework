# 04 — Codebase walkthroughs

These tours follow real flows from the command line to the result. Each step names the file and function. Read them after the concept chapters, or use them as a map and jump back when a step is unclear.

| Walkthrough | Command | What you will trace |
|---|---|---|
| [01-nl-order.md](01-nl-order.md) | `nl-order "..."` | Natural language → prompt → Ollama → `ServiceOrder` JSON |
| [02-kb-ingest.md](02-kb-ingest.md) | `kb-ingest` / `make ingest` | `corpus/` → chunks → embeddings + BM25 → `.chroma/` |
| [03-kb-ask.md](03-kb-ask.md) | `kb-ask "..."` | Question → hybrid retrieve → cited `Answer` |
| [04-eval-harnesses.md](04-eval-harnesses.md) | `make eval` / `make eval-qa` | Dataset loop, metrics, results JSON |

`kb-show` is a short lookup used at the end of the ask walkthrough: it loads one chunk from Chroma by id.

Back to the [tutorial home](../README.md).
