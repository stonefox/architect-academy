# Lab 4: Extractor

## The story

Accounts Payable at **Kiwi Parcel Co** receives 3,000 supplier invoices a week, and a model now reads them. Last month it extracted an invoice where the lines added to $100 but the printed total said $110, and it quietly "fixed" the total. Finance found out in the audit. Another time an invoice had no vendor name (it said "see Master Services Agreement") and the model confidently invented "Kiwi Logistics Ltd". Your job: make extraction honest, and retry only when a retry can help.

## What this drills

| Guide task | Idea |
|---|---|
| F4.3 | Tool use plus JSON schema for structured output: required vs nullable fields, enums with `other` + detail, `unclear` for ambiguity, forced `tool_choice` |
| F4.4 | Validation and retry-with-error-feedback; `calculated_total` vs `stated_total` with `conflict_detected`; knowing when retries are futile |

## Your TODOs (all in `student.py`)

| # | Function | What to do |
|---|---|---|
| 1 | `build_invoice_tool` | Fill the four blanks: nullable date, currency enum and detail, category enum, required list |
| 2 | `validate_semantics` | Report totals that do not add up, unflagged conflicts, blank vendor, `other` currency with no detail, bad dates |
| 3 | `should_retry` | False when the missing information is not in the document |
| 4 | `build_retry_message` | Original document + failed extraction + the specific errors |
| 5 | `extract_with_retry` | The loop: forced tool call, validate, retry only fixable errors, stop at the limit |

A small validator (`schema_check.py`) is given. The fake model is scripted: sometimes it fixes things when you give good feedback, and sometimes the information is simply not in the document.

## Hints

- The schema stops wrong types and bad enum values. It cannot notice that 60 + 40 is not 110.
- Nullable means `"type": ["string", "null"]`. A required field the document lacks pushes the model to invent a value.
- If the totals differ and the model set `conflict_detected` true, that is the right answer: the source is inconsistent. Do not retry it.
- Never change the extraction inside a validator. Report; do not repair.
- Retry messages start fresh: the document, the failed extraction, and a bullet list of exact errors.

## Run it

```
python3 labs/run.py check 4
```

## Why the exam cares

| Trap | Why it is wrong |
|---|---|
| "Tool use guarantees correct data" | It guarantees valid SHAPE, not correct VALUES. Semantic checks are still yours |
| Making every field required | The model fabricates values to satisfy the schema. Use nullable fields |
| An enum with no escape hatch | Use `other` plus a detail string, and `unclear` for genuine ambiguity |
| Retrying with "please try again" | The retry needs the original document, the failed output and the specific errors |
| Retrying when the info is absent | If the data lives in an external document, retries just produce confident guesses. Route to review |
| Silently fixing totals | Extract `calculated_total` next to `stated_total` and flag `conflict_detected` so discrepancies are visible |
