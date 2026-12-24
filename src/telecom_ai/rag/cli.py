"""CLI entry points: kb-ingest, kb-ask, kb-show."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from telecom_ai.llm.ollama_client import OllamaClient, OllamaError
from telecom_ai.llm.structured import StructuredOutputError
from telecom_ai.rag.bm25_index import BM25Index
from telecom_ai.rag.chunker import Chunk, chunk_document
from telecom_ai.rag.embeddings import Embedder
from telecom_ai.rag.qa import Answer, answer_with_citations
from telecom_ai.rag.retriever import HybridRetriever, RetrieverMode
from telecom_ai.rag.store import Store

app = typer.Typer(name="kb", add_completion=False)
_console = Console()
_err_console = Console(stderr=True)


@dataclass(frozen=True)
class IngestStats:
    files: int
    chunks: int
    elapsed_seconds: float
    chroma_path: Path
    bm25_path: Path


def discover_corpus_files(corpus_root: Path) -> list[Path]:
    """Return sorted markdown files under ``corpus_root``, excluding root README.md."""
    root = Path(corpus_root).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Corpus directory not found: {corpus_root}")
    readme = root / "README.md"
    return [p for p in sorted(root.rglob("*.md")) if p.resolve() != readme]


def ingest_corpus(
    corpus_root: Path = Path("corpus"),
    chroma_path: Path = Path(".chroma"),
    *,
    embedder: Embedder | None = None,
    max_tokens: int = 512,
    overlap_tokens: int = 64,
) -> IngestStats:
    """Chunk all corpus documents and rebuild both ChromaDB and BM25 indices."""
    started = time.perf_counter()
    files = discover_corpus_files(corpus_root)

    chunks: list[Chunk] = []
    for path in files:
        chunks.extend(
            chunk_document(
                path,
                corpus_root,
                max_tokens=max_tokens,
                overlap_tokens=overlap_tokens,
            )
        )

    resolved_chroma = Path(chroma_path)
    bm25_path = resolved_chroma / "bm25_index.pkl"

    store = Store(persist_path=resolved_chroma)
    store.reset()

    if chunks:
        active_embedder = embedder or Embedder()
        embeddings = active_embedder.encode([chunk.text for chunk in chunks])
        store.add(chunks, embeddings)

    BM25Index.build(chunks).save(bm25_path)

    return IngestStats(
        files=len(files),
        chunks=len(chunks),
        elapsed_seconds=time.perf_counter() - started,
        chroma_path=resolved_chroma,
        bm25_path=bm25_path,
    )


@app.command("ingest")
def _ingest_cmd(
    corpus: str = typer.Option("corpus", help="Path to corpus root directory"),
    chroma: str = typer.Option(".chroma", help="ChromaDB persist directory"),
    embedding_model: str | None = typer.Option(
        None, "--embedding-model", help="Override sentence-transformers model name"
    ),
    max_tokens: int = typer.Option(512, help="Maximum approximate tokens per chunk"),
    overlap_tokens: int = typer.Option(64, help="Approximate overlap tokens between chunks"),
) -> None:
    """Rebuild the knowledge-base index from corpus/."""
    embedder = Embedder(embedding_model) if embedding_model else None
    try:
        stats = ingest_corpus(
            corpus_root=Path(corpus),
            chroma_path=Path(chroma),
            embedder=embedder,
            max_tokens=max_tokens,
            overlap_tokens=overlap_tokens,
        )
    except (FileNotFoundError, ValueError) as exc:
        _err_console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    _console.print(
        f"Ingested {stats.files} file(s) -> {stats.chunks} chunk(s) "
        f"into {stats.chroma_path} ({stats.elapsed_seconds:.2f}s)"
    )


@app.command("ask")
def _ask_cmd(
    question: str = typer.Argument(..., help="Question to answer"),
    k: int = typer.Option(5, "-k", "--k", help="Number of chunks to retrieve"),
    mode: Annotated[
        RetrieverMode,
        typer.Option("--mode", help="Retriever mode: bm25 | dense | hybrid"),
    ] = RetrieverMode.hybrid,
    chroma: str = typer.Option(".chroma", help="ChromaDB persist directory"),
    model: str | None = typer.Option(None, "--model", "-m", help="Override Ollama model tag"),
    embedding_model: str | None = typer.Option(
        None, "--embedding-model", help="Override sentence-transformers model name"
    ),
    as_json: bool = typer.Option(False, "--json", help="Emit raw Answer JSON"),
) -> None:
    """Answer a question with inline citations."""
    chroma_path = Path(chroma)
    try:
        retriever = HybridRetriever.from_disk(
            chroma_path=chroma_path,
            model_name=embedding_model,
        )
    except FileNotFoundError as exc:
        _err_console.print(
            f"[red]Error:[/red] {exc}\nRun 'make ingest' (or 'kb-ingest') to build the index first."
        )
        raise typer.Exit(code=1) from exc

    client = OllamaClient(model=model) if model else None

    async def _run() -> Answer:
        return await answer_with_citations(
            question,
            retriever,
            k=k,
            mode=mode,
            client=client,
        )

    try:
        answer = asyncio.run(_run())
    except (OllamaError, StructuredOutputError, ValueError) as exc:
        _err_console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    if as_json:
        _console.print(answer.model_dump_json(indent=2), markup=False)
        return

    _console.print(answer.text, markup=False)
    _console.print()
    if answer.citations:
        _console.print("[bold]Citations:[/bold]")
        for cid in answer.citations:
            _console.print(f"  - [{cid}]", markup=False)
    else:
        _console.print("[bold]Citations:[/bold] (none)")


@app.command("show")
def _show_cmd(
    chunk_id: str = typer.Argument(..., help="Chunk id (e.g. tmf/tmf641-service-ordering.md#0)"),
    chroma: str = typer.Option(".chroma", help="ChromaDB persist directory"),
) -> None:
    """Print a stored chunk's text and metadata."""
    clean_id = chunk_id.strip().strip("[]").strip()
    store = Store(persist_path=Path(chroma))
    chunk = store.get(clean_id)
    if chunk is None:
        _err_console.print(f"[red]Error:[/red] Chunk not found: {clean_id}")
        raise typer.Exit(code=1)

    section = " > ".join(chunk.headings) if chunk.headings else "(none)"
    _console.print(f"id: {chunk.id}", markup=False)
    _console.print(f"source: {chunk.source}", markup=False)
    _console.print(f"index: {chunk.index}", markup=False)
    _console.print(f"headings: {section}", markup=False)
    _console.print("---")
    _console.print(chunk.text, markup=False)


# Zero-arg callables referenced by pyproject.toml [project.scripts].
def ingest() -> None:
    typer.run(_ingest_cmd)


def ask() -> None:
    typer.run(_ask_cmd)


def show() -> None:
    typer.run(_show_cmd)


if __name__ == "__main__":
    app()
