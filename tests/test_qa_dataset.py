from __future__ import annotations

import json
from pathlib import Path

from telecom_ai.rag.chunker import chunk_document
from telecom_ai.rag.cli import discover_corpus_files

DATASET_PATH = Path("evals/dataset/qa_v1.jsonl")
CORPUS_ROOT = Path("corpus")


def test_qa_v1_dataset_schema_and_chunk_alignment() -> None:
    lines = [line for line in DATASET_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 20

    chunks_by_id = {
        chunk.id: chunk
        for path in discover_corpus_files(CORPUS_ROOT)
        for chunk in chunk_document(path, CORPUS_ROOT)
    }

    seen_ids: set[str] = set()
    for line in lines:
        case = json.loads(line)
        case_id = case["id"]
        assert isinstance(case_id, str) and case_id
        assert case_id not in seen_ids, f"Duplicate case id: {case_id}"
        seen_ids.add(case_id)

        assert isinstance(case["question"], str) and case["question"].strip()
        assert isinstance(case["notes"], str) and case["notes"].strip()

        expected_ids = case["expected_chunk_ids"]
        assert isinstance(expected_ids, list) and len(expected_ids) >= 1
        for cid in expected_ids:
            assert cid in chunks_by_id, f"{case_id}: unknown chunk id {cid!r}"

        keywords = case["expected_answer_keywords"]
        assert isinstance(keywords, list) and len(keywords) >= 1
        combined_text = "\n".join(chunks_by_id[cid].text for cid in expected_ids).lower()
        for kw in keywords:
            assert isinstance(kw, str) and kw.strip()
            msg = f"{case_id}: keyword {kw!r} not found in expected chunks {expected_ids}"
            assert kw.lower() in combined_text, msg
