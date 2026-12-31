# Packaging, tooling, and CI

This chapter is about how the Python project is installed, checked, and run. It is not application logic, but you need it to work in the repo.

## `pyproject.toml`

```1:8:pyproject.toml
[project]
name = "telecom-ai-agent-framework"
version = "0.1.0"
description = "Local-LLM agentic framework for telecom service provisioning workflows"
readme = "README.md"
license = { text = "MIT" }
authors = [{ name = "Shaun Pereira", email = "pereira.shaun@gmail.com" }]
requires-python = ">=3.12"
```

Runtime dependencies include Pydantic, pydantic-settings, httpx, Typer, Rich, ChromaDB, sentence-transformers, and rank-bm25. Dev extras add pytest, pytest-asyncio, pytest-mock, Ruff, mypy, and pre-commit.

```37:39:pyproject.toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

**Hatchling** builds the wheel. The package discovery path is `src/telecom_ai` ([01-basics/01-modules-packages-and-imports.md](../01-basics/01-modules-packages-and-imports.md)).

Console scripts were listed in that same chapter. After `pip install -e ".[dev]"`, `nl-order` and `kb-ask` are on your `PATH`.

`.python-version` pins `3.12.10` for tools that read that file.

## Ruff

```44:51:pyproject.toml
[tool.ruff]
line-length = 100
target-version = "py312"
src = ["src", "tests", "evals"]

[tool.ruff.lint]
select = ["E", "F", "I", "N", "UP", "B", "SIM", "RUF"]
ignore = ["E501"]
```

Ruff lints and formats. Selected rule families include pycodestyle errors, pyflakes, isort, pep8-naming, pyupgrade, bugbear, simplify, and Ruff-specific rules. `E501` (line too long) is ignored because the formatter already wraps at 100.

`make lint` runs `ruff check .`. `make fmt` runs `ruff format .`. CI also runs `ruff format --check .`.

## mypy

Strict mypy over `src`, `tests`, and `evals` was introduced in [01-basics/08-type-hints-basics.md](../01-basics/08-type-hints-basics.md). `make typecheck` runs `mypy`.

## pre-commit

`.pre-commit-config.yaml` runs file hygiene hooks, Ruff, and mypy before each commit. `make install` runs `pip install -e ".[dev]"` and `pre-commit install`.

## Makefile targets

The Makefile is the developer menu: `install`, `up` (start native Ollama and pull the model), `doctor`, `smoke`, `ingest`, `eval`, `eval-qa`, `lint`, `fmt`, `typecheck`, `test`, `ci`, `clean`.

`make ci` is `lint + typecheck + test`. It does not start Ollama. Live model evals are separate because they need a pulled 7B model and several minutes of generation.

## GitHub Actions

```1:22:.github/workflows/ci.yml
name: ci

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  lint-typecheck-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
      - run: pip install -e ".[dev]"
      - run: ruff check .
      - run: ruff format --check .
      - run: mypy
      - run: pytest
```

Every push to `main` and every pull request targeting `main` runs the offline checks.

A second workflow, `.github/workflows/eval.yml`, is **manual** (`workflow_dispatch`). It starts an `ollama/ollama` service container, pulls the chosen model, runs `python -m evals.runner`, and uploads `evals/results/`. Local development uses native Ollama instead; the README documents `brew install ollama` or the official install script.

## What "deployment" means here

There is no web server and no container image for the Python package. "Running the system" means:

1. Install the package.
2. Start Ollama and pull `qwen2.5:7b`.
3. Optionally `make ingest` to build `.chroma/`.
4. Invoke the CLIs.

That is appropriate for a local-LLM framework at M2.

## Try this

Run `make ci` if dependencies are installed. If a check fails, read the tool's message and find the matching `pyproject.toml` section.

Hints: [../exercises.md](../exercises.md#03-advanced10-packaging-and-ci).

## Further reading

- [Python Packaging User Guide: pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)
- [Hatchling](https://hatch.pypa.io/latest/)
- [Ruff documentation](https://docs.astral.sh/ruff/)
- [mypy documentation](https://mypy.readthedocs.io/en/stable/)
- [pre-commit](https://pre-commit.com/)
- [GitHub Actions: workflow syntax](https://docs.github.com/en/actions/using-workflows/workflow-syntax-for-github-actions)
- Next folder: [04-codebase-walkthroughs](../04-codebase-walkthroughs/README.md)
