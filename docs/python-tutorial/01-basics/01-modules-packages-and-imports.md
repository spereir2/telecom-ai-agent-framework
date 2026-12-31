# Modules, packages, and imports

A **module** is one `.py` file. A **package** is a folder of modules that Python can import. This project is a package named `telecom_ai`, installed from `src/`.

## Project layout

```text
telecom-ai-agent-framework/
├── pyproject.toml          # package metadata, dependencies, CLI scripts
├── src/telecom_ai/         # the installable package
│   ├── __init__.py
│   ├── cli.py              # nl-order
│   ├── config.py
│   ├── llm/                # Ollama client + structured-output loop
│   ├── prompts/            # order-intake prompt text
│   ├── schemas/            # Pydantic ServiceOrder models
│   └── rag/                # M2 knowledge base
├── tests/                  # pytest suite
├── evals/                  # M1 and M2 evaluation harnesses
└── corpus/                 # markdown ingested by kb-ingest
```

`pyproject.toml` tells the build backend where the package lives:

```41:42:pyproject.toml
[tool.hatch.build.targets.wheel]
packages = ["src/telecom_ai"]
```

That `src/` layout keeps importable code separate from tests and evals. After `pip install -e ".[dev]"`, `import telecom_ai` works from any directory.

## `__init__.py` marks a package

```1:1:src/telecom_ai/__init__.py
__version__ = "0.1.0"
```

A package folder needs `__init__.py` (it can be almost empty). `src/telecom_ai/llm/__init__.py` and `src/telecom_ai/prompts/__init__.py` are empty files: they still make those folders packages, so `from telecom_ai.llm.ollama_client import OllamaClient` works.

The schemas package re-exports the public names:

```1:15:src/telecom_ai/schemas/__init__.py
from telecom_ai.schemas.common import RequestedBandwidth, ServiceAddress, ServiceType
from telecom_ai.schemas.customer import Customer, CustomerType
from telecom_ai.schemas.product import Product
from telecom_ai.schemas.service_order import OrderState, ServiceOrder

__all__ = [
    "Customer",
    "CustomerType",
    "OrderState",
    "Product",
    "RequestedBandwidth",
    "ServiceAddress",
    "ServiceOrder",
    "ServiceType",
]
```

- The `from ... import ...` lines pull names out of sibling modules.
- `__all__` lists what `from telecom_ai.schemas import *` would export. Callers usually write `from telecom_ai.schemas import ServiceOrder`.

The RAG package does the same for the retriever types:

```1:5:src/telecom_ai/rag/__init__.py
"""RAG (Retrieval-Augmented Generation) package for telecom provisioning knowledge base."""

from telecom_ai.rag.retriever import HybridRetriever, RetrievedChunk, RetrieverMode

__all__ = ["HybridRetriever", "RetrievedChunk", "RetrieverMode"]
```

The triple-quoted string at the top is a **module docstring**. It documents the package for humans and for `help(telecom_ai.rag)`.

## Import styles used here

Absolute imports from the package root are the house style:

```1:9:src/telecom_ai/cli.py
import asyncio

import typer
from rich import print as rprint

from telecom_ai.llm.ollama_client import OllamaClient
from telecom_ai.llm.structured import coerce_to_model
from telecom_ai.prompts.order_intake import SYSTEM_PROMPT, build_user_prompt
from telecom_ai.schemas import ServiceOrder
```

Read this in three groups:

1. **Standard library:** `asyncio` ships with Python.
2. **Third-party:** `typer` and `rich` come from `pyproject.toml` dependencies.
3. **This package:** `telecom_ai....` is an absolute import. `from rich import print as rprint` binds Rich's `print` under a new name so it does not shadow the built-in `print`.

Relative imports (`from .llm import ...`) are not used in this codebase.

## `from __future__ import annotations`

Many RAG modules start with:

```3:3:src/telecom_ai/rag/chunker.py
from __future__ import annotations
```

This postpones evaluation of annotations. You can write `list[Chunk]` even when `Chunk` is defined later in the same file, and annotations stay as strings until a type checker reads them. See [PEP 563](https://peps.python.org/pep-0563/) and [08-type-hints-basics.md](08-type-hints-basics.md).

## Entry points: scripts and `if __name__`

Installing the package registers console scripts:

```31:35:pyproject.toml
[project.scripts]
nl-order = "telecom_ai.cli:app"
kb-ingest = "telecom_ai.rag.cli:ingest"
kb-ask = "telecom_ai.rag.cli:ask"
kb-show = "telecom_ai.rag.cli:show"
```

`"telecom_ai.cli:app"` means: import module `telecom_ai.cli` and call the object named `app`. That object is a function:

```31:36:src/telecom_ai/cli.py
def app() -> None:
    typer.run(main)


if __name__ == "__main__":
    app()
```

- `typer.run(main)` turns `main` into a command-line program. See [02-intermediate/12-typer-and-rich.md](../02-intermediate/12-typer-and-rich.md).
- `if __name__ == "__main__":` runs only when you execute the file (`python -m telecom_ai.cli`), not when another module imports it.

Eval harnesses use the same guard and are launched as modules:

```138:139:evals/runner.py
if __name__ == "__main__":
    main()
```

`python -m evals.runner --model qwen2.5:7b` is how `make eval` starts M1 scoring.

## Tests import the package, not files

```6:11:tests/test_schemas.py
from telecom_ai.schemas import (
    Customer,
    CustomerType,
    OrderState,
    Product,
    RequestedBandwidth,
```

Tests never do `from src.telecom_ai...`. After an editable install, `telecom_ai` is on `sys.path` like any other library.

## Try this

Open `src/telecom_ai/rag/cli.py`. List every `from telecom_ai...` import. Which of those names are used by `ingest_corpus`, and which are used only by `kb-ask`?

Hints: [../exercises.md](../exercises.md#01-basics01-modules-packages-and-imports).

## Further reading

- [Python tutorial: Modules](https://docs.python.org/3/tutorial/modules.html)
- [Python tutorial: Packages](https://docs.python.org/3/tutorial/modules.html#packages)
- [Python language reference: The import system](https://docs.python.org/3/reference/import.html)
- [PEP 420: Implicit namespace packages](https://peps.python.org/pep-0420/) (this repo still uses explicit `__init__.py` files)
- [Packaging: src layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/)
- Next: [Functions](02-functions.md)
