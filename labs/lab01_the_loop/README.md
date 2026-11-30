# Lab 1: The Loop

## The story

Welcome to **Kiwi Parcel Co**, where 40,000 parcels a day wander between Whangarei and Invercargill and about 400 of them go missing for a cuppa. You are the new architect. Your first job: the customer-chat agent can already *ask* for tools (`track_parcel`, `depot_hours`), but nobody has written the loop that actually runs them. Parcels are piling up. Let's fix that.

## What this drills

| Guide task | Idea |
|---|---|
| F1.1 | The agentic loop: send request, check `stop_reason`, run tools, append results, repeat |
| F2.3 | `tool_choice`: `auto`, `any`, or a forced named tool |

## Your TODOs (all in `student.py`)

| # | Function | What to do |
|---|---|---|
| 1 | `run_tool(block, tool_impls)` | Run one tool and return a `tool_result` block (with `is_error: True` if it raised) |
| 2 | `run_agent(client, tools, messages, tool_impls)` | The loop. Continue on `tool_use`, return on `end_turn`, raise on `max_tokens` |
| 3 | `build_request(...)` | Build the request dict with the right `tool_choice` |

The steps are written as comments inside each function. Fill them in top to bottom.

## Hints

- The model decides when it is finished. You only read `stop_reason`.
- One response can hold **several** `tool_use` blocks. Answer all of them in **one** user message.
- Every `tool_use` has an `id`. Its `tool_result` must carry the same id in `tool_use_id`.
- Append the assistant's whole `content` list, not just its text.
- `tool_result.content` should be a string. `json.dumps(...)` turns a dict into one.

## Run it

```
python3 labs/run.py check 1
```

Stuck? `python3 labs/run.py solution 1` shows the answer (after a "are you sure").

## Why the exam cares

The guide (F1.1) names three anti-patterns, and this lab's tests catch each one:

| Trap | Why it is wrong |
|---|---|
| Stop when the reply contains text | The model often writes "Let me check that" and calls a tool in the same turn. Only `stop_reason` is reliable. |
| Use an iteration cap as the main stop | A 5-step task is cut off mid-way. A cap is a seatbelt, never the steering wheel. |
| Parse the text for "I'm done" | Natural-language signals are fragile. Use the structured field. |

Also tested: dropping tool results, ignoring parallel tool calls, and forgetting to pass `tools` on later calls. In F2.3 the exam asks you to tell `auto` (may answer in text), `any` (must call some tool) and forced (must call this tool) apart.
