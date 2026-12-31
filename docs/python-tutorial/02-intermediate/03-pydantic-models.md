# Pydantic models

Pydantic v2 models are classes that **validate data at runtime**. The language model emits JSON; Pydantic decides whether that JSON is a legal `ServiceOrder` or `Answer`. Dataclasses, by contrast, trust the caller ([02-dataclasses.md](02-dataclasses.md)).

## A nested model

```20:30:src/telecom_ai/schemas/service_order.py
class ServiceOrder(BaseModel):
    """Subset of TMF641 ServiceOrder, scoped to provisioning intake."""

    order_id: str = Field(default_factory=lambda: f"ord_{uuid4().hex[:12]}")
    state: OrderState = OrderState.DRAFT
    customer: Customer
    service_address: ServiceAddress
    product: Product
    requested_completion_date: datetime | None = None
    notes: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
```

- `class ServiceOrder(BaseModel)` — inherit from Pydantic's base.
- `customer: Customer` — nested models are validated recursively.
- `default_factory=lambda: ...` runs once per instance, so each order gets a fresh id and timestamp.
- Fields without defaults (`customer`, `service_address`, `product`) are required.

`Customer` itself is a small model:

```11:15:src/telecom_ai/schemas/customer.py
class Customer(BaseModel):
    full_name: str = Field(min_length=1)
    email: EmailStr | None = None
    phone: str | None = None
    customer_type: CustomerType = CustomerType.RESIDENTIAL
```

`EmailStr` comes from `pydantic[email]` and rejects strings that are not email addresses. `customer_type` defaults to residential; enums are covered in [04-enums.md](04-enums.md).

## `Field` constraints

```18:21:src/telecom_ai/schemas/common.py
class RequestedBandwidth(BaseModel):
    downstream: float = Field(gt=0)
    upstream: float | None = Field(default=None, gt=0)
    unit: BandwidthUnit = BandwidthUnit.MBPS
```

`gt=0` means "greater than zero". A test expects validation to fail for `downstream=0`:

```44:46:tests/test_schemas.py
def test_bandwidth_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        RequestedBandwidth(downstream=0)
```

Address fields use length bounds:

```24:29:src/telecom_ai/schemas/common.py
class ServiceAddress(BaseModel):
    line1: str = Field(min_length=1)
    line2: str | None = None
    city: str = Field(min_length=1)
    postcode: str = Field(min_length=3, max_length=12)
    country_code: str = Field(min_length=2, max_length=2, description="ISO-3166-1 alpha-2")
```

`description=` is copied into the JSON schema that Ollama sees during structured generation.

## Field validators

```31:34:src/telecom_ai/schemas/common.py
    @field_validator("country_code")
    @classmethod
    def upper_country(cls, v: str) -> str:
        return v.upper()
```

After type checks, Pydantic calls `upper_country`. Input `"gb"` becomes `"GB"`. The test constructs an address with lowercase and asserts the stored value is uppercase.

Validators that run on the whole model (`@model_validator`) appear in the QA citation check; see [03-advanced/09-dynamic-models.md](../03-advanced/09-dynamic-models.md).

## Validate, dump, and JSON schema

The structured-output loop parses JSON then validates:

```33:35:src/telecom_ai/llm/structured.py
            raw = await client.generate_json(system=system, user=current_user, schema=schema)
            data = json.loads(raw)
            return model_cls.model_validate(data)
```

`model_validate` raises `ValidationError` if required fields are missing or constraints fail.

The CLI prints a validated order:

```28:28:src/telecom_ai/cli.py
    rprint(result.model_dump_json(indent=2))
```

`model_dump_json` serialises the model to a JSON string. `model_dump(mode="json")` returns a dict with JSON-friendly values (enums as strings, datetimes as ISO text). The M1 eval uses that dict for field scoring.

The schema sent to Ollama is:

```27:27:src/telecom_ai/llm/structured.py
    schema = model_cls.model_json_schema()
```

Pydantic builds a JSON Schema document from the model fields, nested models, and enums. That is how a 7B local model is steered toward the right keys.

Round-trip testing:

```63:67:tests/test_schemas.py
def test_round_trip_json() -> None:
    order = ServiceOrder(**_valid_order_kwargs())
    payload = order.model_dump_json()
    restored = ServiceOrder.model_validate_json(payload)
    assert restored.product.bandwidth.downstream == 100
```

`**_valid_order_kwargs()` unpacks a dict into keyword arguments. `model_validate_json` parses and validates in one step.

## The `Answer` model

```31:33:src/telecom_ai/rag/qa.py
class Answer(BaseModel):
    text: str = Field(..., min_length=1)
    citations: list[str] = Field(default_factory=list)
```

`Field(...)` means the field is required. `min_length=1` rejects an empty answer string. Citations default to a new empty list.

## Try this

Run:

```bash
python -c "from telecom_ai.schemas import ServiceOrder; import json; print(json.dumps(ServiceOrder.model_json_schema(), indent=2)[:1500])"
```

Find `service_type` in the schema. Which enum values are listed?

Hints: [../exercises.md](../exercises.md#02-intermediate03-pydantic-models).

## Further reading

- [Pydantic models](https://docs.pydantic.dev/latest/concepts/models/)
- [Pydantic fields](https://docs.pydantic.dev/latest/concepts/fields/)
- [Pydantic validators](https://docs.pydantic.dev/latest/concepts/validators/)
- [Pydantic JSON Schema](https://docs.pydantic.dev/latest/concepts/json_schema/)
- Next: [Enums](04-enums.md)
