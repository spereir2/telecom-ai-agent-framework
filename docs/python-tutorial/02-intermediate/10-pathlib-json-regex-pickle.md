# pathlib, JSON, regex, and pickle

These four standard-library tools show up throughout RAG and evals. None of them is exotic; together they are how the knowledge base touches the disk.

## `pathlib.Path`

`Path` is an object-oriented filesystem path.

```15:16:src/telecom_ai/rag/store.py
DEFAULT_CHROMA_PATH = Path(".chroma")
COLLECTION_NAME = "telecom_kb"
```

Relative paths resolve against the current working directory, which is why you run `kb-ingest` from the repository root.

Joining paths uses `/`:

```15:15:src/telecom_ai/rag/bm25_index.py
DEFAULT_INDEX_PATH = Path(".chroma") / "bm25_index.pkl"
```

Common methods in this repo:

| Call | Role |
|---|---|
| `path.read_text(encoding="utf-8")` | Load a markdown or JSONL file |
| `path.write_text(...)` | Save eval results |
| `path.resolve()` | Absolute path, used before `relative_to` |
| `path.relative_to(corpus_root)` | Path inside `corpus/`, later stored as `Chunk.source` |
| `path.as_posix()` | Forward-slash string, stable on macOS and Linux |
| `path.rglob("*.md")` | Recursive markdown discovery |
| `path.mkdir(parents=True, exist_ok=True)` | Create parent dirs before pickle save |
| `path.exists()` / `is_dir()` / `is_file()` | Guards |

Chunk ids depend on a portable relative path:

```40:40:src/telecom_ai/rag/chunker.py
    source = path.resolve().relative_to(corpus_root.resolve()).as_posix()
```

`__file__` locates data next to the eval runner, independent of the working directory:

```17:18:evals/runner.py
DATASET = Path(__file__).parent / "dataset" / "orders_v1.jsonl"
RESULTS_DIR = Path(__file__).parent / "results"
```

## JSON and JSONL

`json.loads` parses a string; `json.dumps` produces a string.

```34:34:src/telecom_ai/llm/structured.py
            data = json.loads(raw)
```

The model returns a JSON **string**. The loop parses it into a dict before Pydantic validation.

Chroma metadata must be scalar, so heading lists are stored as JSON text:

```57:57:src/telecom_ai/rag/store.py
                    "headings": json.dumps(chunk.headings),
```

and restored with `json.loads`.

Eval datasets are **JSONL**: one JSON object per line.

```88:88:evals/runner.py
    cases = [json.loads(line) for line in DATASET.read_text().splitlines() if line.strip()]
```

Blank lines are skipped. Each `case` is a dict with `id`, `input`, and `expected` (M1) or `question` and expected chunk ids (M2).

Results are pretty-printed:

```133:133:evals/runner.py
    out.write_text(json.dumps(summary, indent=2))
```

## Regular expressions

```9:9:src/telecom_ai/rag/chunker.py
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
```

- `re.compile` builds a reusable pattern.
- `^` / `$` anchor the whole line.
- `(#{1,6})` captures one to six `#` characters — the heading level.
- `\s+` requires whitespace after the hashes.
- `(.+?)` captures the title, non-greedy.

```68:71:src/telecom_ai/rag/chunker.py
        match = _HEADING_RE.match(line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
```

`match` tries the pattern at the start of the line. `group(1)` is the hashes; `group(2)` is the title.

BM25 tokenisation is a second regex:

```16:16:src/telecom_ai/rag/bm25_index.py
_TOKEN_RE = re.compile(r"[a-z0-9]+")
```

```22:22:src/telecom_ai/rag/bm25_index.py
    return _TOKEN_RE.findall(text.lower())
```

`findall` returns every alphanumeric run. `"SOP-PROV-002"` becomes `["sop", "prov", "002"]`, so hyphen and space variants still match. See [03-advanced/06-bm25-and-hybrid-retrieval.md](../03-advanced/06-bm25-and-hybrid-retrieval.md).

## pickle

BM25 persists the `rank_bm25` object with pickle, Python's native serialisation format:

```74:80:src/telecom_ai/rag/bm25_index.py
        payload = {
            "version": _FORMAT_VERSION,
            "chunk_ids": self._chunk_ids,
            "bm25": self._bm25,
        }
        with target.open("wb") as fh:
            pickle.dump(payload, fh, protocol=pickle.HIGHEST_PROTOCOL)
```

The payload is versioned (`"version": 1`) and stores chunk ids beside the BM25 object so queries can map scores back to ids. Load checks the shape:

```90:92:src/telecom_ai/rag/bm25_index.py
        if not isinstance(payload, dict) or "chunk_ids" not in payload or "bm25" not in payload:
            raise ValueError(f"Invalid BM25 index file at {source}")
        return cls(chunk_ids=payload["chunk_ids"], bm25=payload["bm25"])
```

Pickle can execute code when loading untrusted files. Here the file is produced locally by `kb-ingest` into `.chroma/`, which is gitignored. Do not load a pickle from an unknown source.

## Try this

Run `python -c "from telecom_ai.rag.bm25_index import tokenize; print(tokenize('TMF641: SOP-PROV-002 (500Mbps XGS-PON)!'))"` and compare the output with `tests/test_bm25_index.py`.

Hints: [../exercises.md](../exercises.md#02-intermediate10-pathlib-json-regex-pickle).

## Further reading

- [Library reference: `pathlib`](https://docs.python.org/3/library/pathlib.html)
- [Library reference: `json`](https://docs.python.org/3/library/json.html)
- [Library reference: `re`](https://docs.python.org/3/library/re.html)
- [Library reference: `pickle`](https://docs.python.org/3/library/pickle.html)
- [Regular expression HOWTO](https://docs.python.org/3/howto/regex.html)
- Next: [httpx](11-httpx.md)
