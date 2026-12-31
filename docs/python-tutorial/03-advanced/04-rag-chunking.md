# RAG chunking

Retrieval-augmented generation (RAG) answers questions from documents rather than from the model's training memory. The first step is to split each markdown file into **chunks**: pieces small enough to embed and cite. `chunk_document` in `src/telecom_ai/rag/chunker.py` does that split.

The existing architecture note [../../architecture-m2.md](../../architecture-m2.md) describes the same algorithm in design terms. This chapter teaches the Python.

## The `Chunk` record

```15:21:src/telecom_ai/rag/chunker.py
@dataclass
class Chunk:
    id: str  # "<rel_path>#<index>"
    text: str
    source: str  # relative path from corpus root
    headings: list[str] = field(default_factory=list)
    index: int = 0
```

`id` looks like `tmf/tmf641-service-ordering.md#2`. That string is what `kb-ask` prints as a citation and what `kb-show` looks up. Dataclasses were covered in [02-intermediate/02-dataclasses.md](../02-intermediate/02-dataclasses.md).

## Pass 1: heading stack

```67:76:src/telecom_ai/rag/chunker.py
    for line in text.splitlines():
        match = _HEADING_RE.match(line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
        result.append((line, [title for _, title in stack]))
    return result
```

`stack` is a list of `(level, title)` pairs. On a new heading:

1. Pop any stack entries at the **same or deeper** level (siblings and their children).
2. Push the new heading.
3. Pair **every** line — heading or body — with a snapshot of the titles currently on the stack.

Example:

```text
# Title            stack: Title
## Section A       stack: Title > Section A
### Sub A1         stack: Title > Section A > Sub A1
## Section B       pops Sub A1 and Section A; stack: Title > Section B
```

The list comprehension `[title for _, title in stack]` drops the numeric levels and keeps titles top-down.

## Pass 2: greedy packing with overlap

```47:56:src/telecom_ai/rag/chunker.py
    for line, headings in lines:
        tokens = _token_count(line)
        if buffer and buffer_tokens + tokens > max_tokens:
            _append_chunk(chunks, buffer, source)
            buffer, buffer_tokens = _overlap_tail(buffer, overlap_tokens)
        buffer.append((line, headings))
        buffer_tokens += tokens

    _append_chunk(chunks, buffer, source)
    return chunks
```

Default budget: 512 approximate tokens per chunk, 64 tokens of overlap. `_token_count` is `len(line.split())` — whitespace words, not a BPE tokenizer.

When the next line would overflow a **non-empty** buffer, the current buffer is flushed and the next buffer is seeded with `_overlap_tail`. Consecutive chunks therefore share trailing/leading lines, so a sentence split across a boundary is still retrievable.

An oversized single line is still accepted when the buffer is empty (`if buffer and ...`). That prevents an infinite loop on a huge table row.

## Deterministic ids

```101:109:src/telecom_ai/rag/chunker.py
    chunks.append(
        Chunk(
            id=f"{source}#{len(chunks)}",
            text=text,
            source=source,
            headings=buffer[0][1] if buffer else [],
            index=len(chunks),
        )
    )
```

Ids depend only on relative path and chunk index. Re-running ingest on the same files yields the same ids, which is why the eval dataset can hard-code `expected_chunk_ids`.

`headings` is taken from the **first line of the buffer**. Overlap can make that first line a blank carried from the previous chunk; [architecture-m2.md](../../architecture-m2.md) documents that metadata lag.

## Corpus discovery

```43:43:src/telecom_ai/rag/cli.py
    return [p for p in sorted(root.rglob("*.md")) if p.resolve() != readme]
```

Ingest walks `corpus/`, skips the root `README.md` inventory, and chunks every other markdown file. The live corpus is TMF641, TMF640, the NexFibre catalogue, and three SOPs. See [../../../corpus/README.md](../../../corpus/README.md).

## Try this

Run a tiny experiment (no Ollama needed):

```bash
python -c "
from pathlib import Path
from telecom_ai.rag.chunker import chunk_document
p = Path('corpus/tmf/tmf641-service-ordering.md')
chunks = chunk_document(p, Path('corpus'))
print(len(chunks), chunks[0].id, chunks[0].headings)
"
```

How many chunks does TMF641 produce at the default budget?

Hints: [../exercises.md](../exercises.md#03-advanced04-rag-chunking).

## Further reading

- [Library reference: `re`](https://docs.python.org/3/library/re.html)
- [Library reference: `dataclasses`](https://docs.python.org/3/library/dataclasses.html)
- Architecture deep dive: [../../architecture-m2.md](../../architecture-m2.md)
- Next: [Embeddings and the vector store](05-embeddings-and-vector-store.md)
