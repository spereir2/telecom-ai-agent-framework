# Prompts and few-shot examples

A prompt is the text that tells the model what role to play and what to emit. This project keeps prompts as Python strings, not as a separate prompt framework. There are three families: order intake, cited Q&A, and the eval judge.

## System versus user messages

Ollama chat takes a list of messages with roles. The client always sends two:

```52:55:src/telecom_ai/llm/ollama_client.py
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
```

The **system** message is standing policy. The **user** message is this request, plus any few-shot examples or retrieved context.

## Order-intake system prompt

```1:13:src/telecom_ai/prompts/order_intake.py
SYSTEM_PROMPT = """You are an order-intake assistant for a UK telecommunications operator.
Your job is to convert a customer's natural-language request into a structured ServiceOrder
aligned with TMF641 (Service Ordering Management).

Rules:
- Output ONLY a single JSON object that matches the provided schema. No prose, no markdown fences.
- service_type values: "ftth_residential", "ftth_business", "fttc", "leased_line".
- bandwidth.unit values: "Mbps", "Gbps".
- country_code is ISO-3166-1 alpha-2 (default "GB" if a UK address is given).
- customer_type defaults to "residential" unless the request mentions a business, company, or office.
- If a field is not stated, omit it (do not invent values).
- For UK postcodes, preserve the original spacing and casing as given.
"""
```

The triple-quoted string can span lines. The rules repeat constraints that Pydantic will enforce anyway (`service_type` enums, omit unknown fields). Prompt rules reduce retries; they do not replace validation.

## Few-shot examples

Few-shot prompting shows the model worked input/output pairs before the real request.

```15:31:src/telecom_ai/prompts/order_intake.py
FEW_SHOT_EXAMPLES = [
    {
        "input": "Set me up with 100 down 20 up FTTH at 5 Acacia Avenue, Manchester M14 5RZ. Name's Tom Wright.",
        "output": {
            "customer": {"full_name": "Tom Wright", "customer_type": "residential"},
            "service_address": {
                "line1": "5 Acacia Avenue",
                "city": "Manchester",
                "postcode": "M14 5RZ",
                "country_code": "GB",
            },
            "product": {
                "service_type": "ftth_residential",
                "bandwidth": {"downstream": 100, "upstream": 20, "unit": "Mbps"},
            },
        },
    },
```

A second example covers business fibre, gigabit units, contract term, and static IP. `build_user_prompt` concatenates them:

```54:58:src/telecom_ai/prompts/order_intake.py
def build_user_prompt(natural_language_order: str) -> str:
    examples = "\n\n".join(
        f"Example input: {ex['input']}\nExample output: {ex['output']}" for ex in FEW_SHOT_EXAMPLES
    )
    return f"{examples}\n\nNow convert this request:\n{natural_language_order}"
```

The real customer sentence is last, after the heading `Now convert this request:`.

## Grounded Q&A prompt

The QA system prompt forbids outside knowledge and demands citations:

```13:22:src/telecom_ai/rag/qa.py
SYSTEM_PROMPT = """You are a telecom service provisioning assistant answering questions from a grounded knowledge base (TMF641, TMF640, product catalogue, and provisioning SOPs).

Rules:
- Answer ONLY using facts explicitly stated in the provided context chunks. Do not rely on outside knowledge or invent requirements, product codes, or field names.
- Output ONLY a single JSON object matching the provided schema: {"text": "...", "citations": ["..."]}. No markdown fences or extra prose.
- Inside "text", cite supporting chunks inline using their exact chunk id in square brackets, e.g. [tmf/tmf641-service-ordering.md#0].
- In "citations", list every chunk id that supports your answer, copied verbatim from the "id:" headers in the context chunks.
- Never invent or alter chunk ids. Every entry in "citations" must exactly match one of the provided chunk ids.
- If the provided context does not contain enough information to answer the question, state that clearly in "text" and return an empty "citations" list [].
"""
```

The user prompt is assembled from retrieved chunks; see [07-cited-qa.md](07-cited-qa.md).

## Judge prompt

```25:31:evals/qa_runner.py
JUDGE_SYSTEM_PROMPT = """You are a strict evaluator grading a telecom provisioning Q&A answer against reference context and expected key facts.

Rules:
- Mark "correct": true ONLY if the candidate answer is factually consistent with the reference context and covers the key expected points accurately.
- Mark "correct": false if the answer is wrong, misses critical required facts, contradicts the reference context, or claims it cannot answer when the reference context contains the answer.
- Output ONLY a single JSON object matching {"correct": true|false, "rationale": "<1-2 concise sentences>"}.
"""
```

LLM-as-judge is still structured output: the same `coerce_to_model` path, a different schema (`JudgeVerdict`).

## Design notes

- Prompts live next to the feature (`prompts/order_intake.py`, `rag/qa.py`, `evals/qa_runner.py`) so a reader can see policy and code together.
- British/Australian spelling appears in user-facing docs; prompt text uses the catalogue spelling `catalogue` in the QA system prompt.
- There is no prompt templating engine. f-strings and `"\n".join` are enough.

## Try this

Compare the two few-shot outputs in `FEW_SHOT_EXAMPLES` with the `ServiceOrder` schema. Which optional fields does the business example populate that the residential example omits?

Hints: [../exercises.md](../exercises.md#03-advanced03-prompts-and-few-shot).

## Further reading

- [Ollama API: Chat messages](https://github.com/ollama/ollama/blob/main/docs/api.md#generate-a-chat-completion)
- [Pydantic JSON Schema](https://docs.pydantic.dev/latest/concepts/json_schema/)
- Architecture note: [../../architecture-m1.md](../../architecture-m1.md)
- Next: [RAG chunking](04-rag-chunking.md)
