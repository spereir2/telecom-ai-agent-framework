from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from telecom_ai.rag.cli import app, discover_corpus_files, ingest_corpus
from telecom_ai.rag.embeddings import Embedder

runner = CliRunner()


class _HashEmbedder(Embedder):
    """Deterministic offline 4-D embedder for CLI tests."""

    def __init__(self, model_name: str = "stub") -> None:
        super().__init__(model_name=model_name)

    def encode(self, texts: Sequence[str], batch_size: int = 64) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            low = text.lower()
            vectors.append(
                [
                    1.0 if "tmf641" in low else 0.1,
                    1.0 if "static" in low else 0.1,
                    1.0 if "uprn" in low else 0.1,
                    0.5,
                ]
            )
        return vectors


def _make_mini_corpus(root: Path) -> Path:
    (root / "tmf").mkdir(parents=True, exist_ok=True)
    (root / "sops").mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text("# Corpus README — should be excluded\n", encoding="utf-8")
    (root / "tmf" / "tmf641.md").write_text(
        "# TMF641 Service Ordering\n\nServiceOrder requires serviceOrderItem and relatedParty.\n",
        encoding="utf-8",
    )
    (root / "sops" / "business.md").write_text(
        "# SOP-PROV-002\n\nBusiness FTTH requires a static IPv4 allocation.\n",
        encoding="utf-8",
    )
    (root / "sops" / "address.md").write_text(
        "# SOP-PROV-003\n\nAddress validation checks UPRN and footprint status.\n",
        encoding="utf-8",
    )
    return root


def _patch_ollama(monkeypatch: pytest.MonkeyPatch, payload: dict[str, object]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"content": json.dumps(payload)}})

    transport = httpx.MockTransport(handler)
    original_init = httpx.AsyncClient.__init__

    def patched_init(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        kwargs["transport"] = transport
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)


def test_discover_corpus_files_excludes_root_readme(tmp_path: Path) -> None:
    corpus = _make_mini_corpus(tmp_path / "corpus")
    files = discover_corpus_files(corpus)

    rel = [p.relative_to(corpus).as_posix() for p in files]
    assert rel == ["sops/address.md", "sops/business.md", "tmf/tmf641.md"]

    with pytest.raises(FileNotFoundError):
        discover_corpus_files(tmp_path / "does-not-exist")


def test_kb_ingest_and_rebuild_removes_stale_chunks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    corpus = _make_mini_corpus(tmp_path / "corpus")
    chroma = tmp_path / "chroma"
    monkeypatch.setattr("telecom_ai.rag.cli.Embedder", _HashEmbedder)

    res = runner.invoke(app, ["ingest", "--corpus", str(corpus), "--chroma", str(chroma)])
    assert res.exit_code == 0, res.output
    assert "Ingested 3 file(s) -> 3 chunk(s)" in res.output
    assert (chroma / "bm25_index.pkl").is_file()

    # Delete one doc and re-ingest -> stale chunk must disappear.
    (corpus / "sops" / "address.md").unlink()
    res2 = runner.invoke(app, ["ingest", "--corpus", str(corpus), "--chroma", str(chroma)])
    assert res2.exit_code == 0, res2.output
    assert "Ingested 2 file(s) -> 2 chunk(s)" in res2.output

    missing = runner.invoke(app, ["show", "sops/address.md#0", "--chroma", str(chroma)])
    assert missing.exit_code == 1


def test_kb_show_prints_chunk_and_strips_brackets(tmp_path: Path) -> None:
    corpus = _make_mini_corpus(tmp_path / "corpus")
    chroma = tmp_path / "chroma"
    ingest_corpus(corpus, chroma, embedder=_HashEmbedder())

    res = runner.invoke(app, ["show", "[tmf/tmf641.md#0]", "--chroma", str(chroma)])
    assert res.exit_code == 0, res.output
    assert "id: tmf/tmf641.md#0" in res.output
    assert "source: tmf/tmf641.md" in res.output
    assert "TMF641 Service Ordering" in res.output
    assert "serviceOrderItem" in res.output


def test_kb_ask_text_and_json_modes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    corpus = _make_mini_corpus(tmp_path / "corpus")
    chroma = tmp_path / "chroma"
    ingest_corpus(corpus, chroma, embedder=_HashEmbedder())

    _patch_ollama(
        monkeypatch,
        {
            "text": "TMF641 requires serviceOrderItem [tmf/tmf641.md#0].",
            "citations": ["tmf/tmf641.md#0"],
        },
    )

    # BM25 mode never touches SentenceTransformer.
    res = runner.invoke(
        app,
        [
            "ask",
            "What does TMF641 require?",
            "--mode",
            "bm25",
            "-k",
            "2",
            "--chroma",
            str(chroma),
        ],
    )
    assert res.exit_code == 0, res.output
    assert "serviceOrderItem" in res.output
    assert "[tmf/tmf641.md#0]" in res.output

    res_json = runner.invoke(
        app,
        [
            "ask",
            "What does TMF641 require?",
            "--mode",
            "bm25",
            "--chroma",
            str(chroma),
            "--json",
        ],
    )
    assert res_json.exit_code == 0, res_json.output
    parsed = json.loads(res_json.output)
    assert parsed["citations"] == ["tmf/tmf641.md#0"]


def test_kb_ask_missing_index_exits_with_hint(tmp_path: Path) -> None:
    res = runner.invoke(app, ["ask", "What is TMF641?", "--chroma", str(tmp_path / "empty")])
    assert res.exit_code == 1
    assert "make ingest" in res.output


def test_kb_ingest_missing_corpus_exits_cleanly(tmp_path: Path) -> None:
    res = runner.invoke(app, ["ingest", "--corpus", str(tmp_path / "nope")])
    assert res.exit_code == 1
