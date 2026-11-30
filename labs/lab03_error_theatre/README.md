# Lab 3: Error Theatre

## The story

Kiwi Parcel Co's tracking subagent has one error message: `"Operation failed"`. When Hamilton's depot API hiccups, the agent retries a policy rejection five times, tells customers "no parcels found" when the real problem was an outage, and once cancelled an entire research run over one timeout. Last Tuesday it announced that a customer's parcel "does not exist". It was in a van. You are going to give the agent a proper vocabulary for failure.

## What this drills

| Guide task | Idea |
|---|---|
| F2.2 | MCP `isError` results with `errorCategory`, `isRetryable`, a message, and `customer_message` for business rules |
| F5.3 | Local recovery in the subagent, then structured error context for the coordinator |

## Your TODOs (all in `student.py`)

| # | Function | What to do |
|---|---|---|
| 1 | `success_result` | Result with items: `isError` False |
| 2 | `empty_result` | Valid "nothing found": `isError` still False |
| 3 | `error_result` | `isError` True plus JSON with `errorCategory`, `isRetryable`, `message` (and `customer_message` for business) |
| 4 | `parse_tool_result` | Classify a result as success, empty or error |
| 5 | `run_with_recovery` | Retry transient errors only, then give up with failure_type, attempted_query, partial_results, alternatives |

No real waiting happens: your code receives a `sleep` function and the tests pass a fake one.

## Hints

- MCP results look like `{"isError": ..., "content": [{"type": "text", "text": "<json string>"}]}`. `_wrap` builds that for you.
- Check `isError` **before** looking at `results`. An error must never be read as "empty".
- Only `transient` errors are retryable. Validation, business and permission errors fail the same way each time.
- When you give up, return everything the coordinator needs to choose its next move.

## Run it

```
python3 labs/run.py check 3
```

## Why the exam cares

| Trap | Why it is wrong |
|---|---|
| Generic "Operation failed" | The agent cannot choose between retry, rephrase, escalate or apologise |
| Returning empty results when a search failed | Silent suppression: the coordinator believes nothing exists |
| Reporting "no matches" as an error | A valid empty result is a successful query. Treating it as a failure triggers wasted retries |
| Retrying every error | Wastes time and calls on errors that cannot succeed |
| Aborting the whole workflow on one failure | Recover locally; propagate only what cannot be fixed, with partial results |
| Business errors without a customer-friendly message | The agent will either leak jargon or invent an explanation |
