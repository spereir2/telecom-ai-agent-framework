# Enums

An enum is a closed set of named constants. This project uses `enum.StrEnum` (Python 3.11+) so each member **is also a string**. That matters because JSON and CLI flags are strings.

## Service types

```1:10:src/telecom_ai/schemas/common.py
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class ServiceType(StrEnum):
    FTTH_RESIDENTIAL = "ftth_residential"
    FTTH_BUSINESS = "ftth_business"
    FTTC = "fttc"
    LEASED_LINE = "leased_line"
```

- `FTTH_RESIDENTIAL` is the Python name.
- `"ftth_residential"` is the value that appears in JSON and in the order-intake prompt.
- Because `StrEnum` subclasses `str`, `ServiceType.FTTH_RESIDENTIAL == "ftth_residential"` is true.

`Product.service_type` is annotated as `ServiceType`. Pydantic accepts the string `"ftth_residential"` from model JSON and stores the enum member.

Bandwidth units follow the same pattern:

```13:15:src/telecom_ai/schemas/common.py
class BandwidthUnit(StrEnum):
    MBPS = "Mbps"
    GBPS = "Gbps"
```

The values keep the telecom spelling `Mbps` / `Gbps`, not lowercase Python names.

## Customer type and order state

```6:8:src/telecom_ai/schemas/customer.py
class CustomerType(StrEnum):
    RESIDENTIAL = "residential"
    BUSINESS = "business"
```

```12:17:src/telecom_ai/schemas/service_order.py
class OrderState(StrEnum):
    DRAFT = "draft"
    ACKNOWLEDGED = "acknowledged"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REJECTED = "rejected"
```

New orders start as `OrderState.DRAFT`. Later milestones may move an order through the other states; M1 only creates drafts from natural language.

Tests compare with `is` because enum members are singletons:

```32:33:tests/test_schemas.py
    order = ServiceOrder(**_valid_order_kwargs())
    assert order.state is OrderState.DRAFT
```

## Retriever mode as a CLI choice

```15:18:src/telecom_ai/rag/retriever.py
class RetrieverMode(StrEnum):
    bm25 = "bm25"
    dense = "dense"
    hybrid = "hybrid"
```

Here the member names are already lowercase, matching the CLI flag values. `RetrieverMode(mode)` converts a string to the enum and raises `ValueError` for unknown modes — which the retriever test checks with `mode="invalid"`.

Typer can take the enum as an option type:

```125:128:src/telecom_ai/rag/cli.py
    mode: Annotated[
        RetrieverMode,
        typer.Option("--mode", help="Retriever mode: bm25 | dense | hybrid"),
    ] = RetrieverMode.hybrid,
```

Passing `--mode dense` becomes `RetrieverMode.dense`. `Annotated` is explained in [06-typing.md](06-typing.md).

The eval runner uses the same values as `argparse` choices:

```311:316:evals/qa_runner.py
    parser.add_argument(
        "--mode",
        default=RetrieverMode.hybrid.value,
        choices=[m.value for m in RetrieverMode],
        help="Retriever mode (bm25 | dense | hybrid)",
    )
```

`m.value` is the string `"bm25"` and so on. Iterating a `StrEnum` yields its members in definition order.

## Why not bare strings?

A typo such as `"ftth-residential"` fails validation instead of travelling through the system. Prompts, schemas, tests, and eval datasets all share the same literals because they come from one enum.

## Try this

Print `list(ServiceType)` and `ServiceType.FTTC.value`. Then call `RetrieverMode("hybrid")` and `RetrieverMode("vector")`. What happens on the second call?

Hints: [../exercises.md](../exercises.md#02-intermediate04-enums).

## Further reading

- [Library reference: `enum`](https://docs.python.org/3/library/enum.html)
- [Library reference: `StrEnum`](https://docs.python.org/3/library/enum.html#enum.StrEnum)
- [PEP 663: Standardising enum `str()`](https://peps.python.org/pep-0663/)
- Next: [pydantic-settings](05-pydantic-settings.md)
