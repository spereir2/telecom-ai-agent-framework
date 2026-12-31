# BM25 and hybrid retrieval

Dense vectors are good at paraphrase. Telecom questions often hinge on exact identifiers: `TMF641`, `SOP-PROV-002`, `UPRN`, `500Mbps`. **BM25** is a lexical ranker that scores those exact tokens. **Hybrid** retrieval runs both and fuses the rankings with Reciprocal Rank Fusion (RRF).

M2 eval numbers in the [README](../../../README.md) show why: dense hit-rate@3 was 70% on the 20-case set; BM25 and hybrid reached 80%.

## Tokenise for telecom text

```20:22:src/telecom_ai/rag/bm25_index.py
def tokenize(text: str) -> list[str]:
    """Lowercase and split text on whitespace and punctuation into alphanumeric tokens."""
    return _TOKEN_RE.findall(text.lower())
```

`"TMF641: SOP-PROV-002 (500Mbps XGS-PON)!"` becomes `tmf641`, `sop`, `prov`, `002`, `500mbps`, `xgs`, `pon`. Hyphens disappear, so `XGS-PON` and `XGS PON` share tokens.

## Build the index

```42:44:src/telecom_ai/rag/bm25_index.py
        tokenized_corpus = [tokenize(" ".join([*chunk.headings, chunk.text])) for chunk in chunks]
        bm25 = BM25Okapi(tokenized_corpus)
        return cls(chunk_ids=[chunk.id for chunk in chunks], bm25=bm25)
```

Headings are indexed **with** the body. A continuation chunk whose heading line fell in the previous chunk can still match a query for `UPRN Validation Rules`. `[*chunk.headings, chunk.text]` unpacks the heading list into a new list, then appends the body, then joins with spaces.

## Query, filter, sort

```57:64:src/telecom_ai/rag/bm25_index.py
        raw_scores = self._bm25.get_scores(tokens)
        scored: list[tuple[int, str, float]] = [
            (idx, chunk_id, float(score))
            for idx, (chunk_id, score) in enumerate(zip(self._chunk_ids, raw_scores, strict=True))
            if float(score) > 0.0
        ]
        scored.sort(key=lambda item: (-item[2], item[0]))
        return [(chunk_id, score) for _, chunk_id, score in scored[:k]]
```

Zero scores are dropped so unrelated chunks cannot enter RRF. Sorting uses negative score (descending) then corpus index (stable ties).

The index pickles to `.chroma/bm25_index.pkl` beside Chroma. See [02-intermediate/10-pathlib-json-regex-pickle.md](../02-intermediate/10-pathlib-json-regex-pickle.md).

## Reciprocal Rank Fusion

```47:61:src/telecom_ai/rag/retriever.py
    for ranking in rankings:
        seen_in_ranking: set[str] = set()
        rank = 0
        for doc_id in ranking:
            if doc_id in seen_in_ranking:
                continue
            seen_in_ranking.add(doc_id)
            rank += 1
            if doc_id not in first_seen:
                first_seen[doc_id] = counter
                counter += 1
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (rrf_k + rank)

    ordered = sorted(scores.items(), key=lambda item: (-item[1], first_seen[item[0]]))
    return ordered
```

For each ranking, ranks are 1-indexed. A document at rank `r` receives `1 / (rrf_k + r)` from that ranking, with default `rrf_k=60`. Scores add across rankings, so a chunk that both rankers like rises. Duplicates inside one ranking are ignored. Ties break by first-seen order.

Worked numbers from the unit test:

- Ranking A: `doc_a`, `doc_b`, `doc_c`
- Ranking B: `doc_b`, `doc_d`, `doc_a`
- `doc_b` scores `1/62 + 1/61` and wins.

## `HybridRetriever.retrieve`

```101:115:src/telecom_ai/rag/retriever.py
        if resolved_mode is RetrieverMode.bm25:
            scored_ids = self._bm25.query(query, k=k)
        elif resolved_mode is RetrieverMode.dense:
            query_vec = self._embedder.encode_one(query)
            dense_hits = self._store.query_dense(query_vec, k=k)
            scored_ids = [(cid, 1.0 - dist) for cid, dist in dense_hits]
        else:
            candidate_k = max(k * 3, 20)
            bm25_ids = [cid for cid, _ in self._bm25.query(query, k=candidate_k)]
            query_vec = self._embedder.encode_one(query)
            dense_ids = [cid for cid, _ in self._store.query_dense(query_vec, k=candidate_k)]
            scored_ids = reciprocal_rank_fusion(
                [bm25_ids, dense_ids],
                rrf_k=self.rrf_k,
            )[:k]
```

Hybrid mode fetches a **wider** candidate pool (`max(k*3, 20)`) from each ranker, fuses, then truncates to `k`. A chunk that is 8th on BM25 and 7th on dense can still win after fusion.

BM25 mode never calls the embedder — useful for fast tests and for `--mode bm25` on a machine that has not loaded MiniLM yet.

After ids are chosen, one `store.get_many` hydrates `RetrievedChunk` objects, copying text, source, headings, and the mode's score.

## Loading from disk

```137:152:src/telecom_ai/rag/retriever.py
    @classmethod
    def from_disk(
        cls,
        chroma_path: Path = DEFAULT_CHROMA_PATH,
        bm25_path: Path | None = None,
        model_name: str | None = None,
    ) -> HybridRetriever:
        """Convenience constructor that loads persisted indices from disk."""
        resolved_chroma = Path(chroma_path)
        resolved_bm25 = (
            Path(bm25_path) if bm25_path is not None else resolved_chroma / "bm25_index.pkl"
        )
        store = Store(persist_path=resolved_chroma)
        bm25 = BM25Index.load(resolved_bm25)
        embedder = Embedder(model_name) if model_name is not None else Embedder()
        return cls(store=store, bm25=bm25, embedder=embedder)
```

`kb-ask` and the QA eval both use this constructor. Missing pickle raises `FileNotFoundError`, which the CLI turns into a "run make ingest" hint.

## Try this

Using the RRF formula with `rrf_k=60`, compute the fused score of a document ranked 1st by BM25 and 3rd by dense search.

Hints: [../exercises.md](../exercises.md#03-advanced06-bm25-and-hybrid-retrieval).

## Further reading

- [rank_bm25 on PyPI](https://pypi.org/project/rank-bm25/)
- [Robertson and Zaragoza, BM25 and beyond (Foundations and Trends)](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf)
- [Cormack, Clarke, Buettcher: Reciprocal Rank Fusion](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)
- Architecture deep dive: [../../architecture-m2.md](../../architecture-m2.md)
- Next: [Cited Q&A](07-cited-qa.md)
