# Lab 2: Gatekeeper

## The story

It is 4:55pm on a Friday at **Kiwi Parcel Co**. Your refund agent has been told, politely, in the system prompt, to verify the customer before touching any order. Yesterday it refunded a stranger $1,200 anyway, because the model skipped a step "just this once". Your manager has a message for you: *stop asking nicely.* You are going to build a bouncer.

## What this drills

| Guide task | Idea |
|---|---|
| F1.4 | Programmatic prerequisites (block tools until verification), and structured handoff to a human |
| F1.5 | Hooks: PreToolUse to enforce rules, PostToolUse to normalise data before the model sees it |

Prompts are probabilistic. A rule that must hold every time (identity before money, limits on refunds) belongs in code.

## Your TODOs (all in `student.py`)

| # | Function | What to do |
|---|---|---|
| 1 | `pre_tool_use` (gate) | Block `lookup_order` and `process_refund` until a verified customer id is in the session. Return a message that tells the model what to do |
| 2 | `pre_tool_use` (limit) | Redirect any refund over $500 to `escalate_to_human` |
| 3 | `build_handoff` | Build the 4-field handoff: customer_id, root_cause, refund_amount, recommended_action |
| 4 | `post_tool_use` | Remember a verified customer in the session; return the tidied result |
| 5 | `to_iso_utc` | Unix seconds, Unix milliseconds and ISO strings all become `2025-03-03T20:00:00Z` |
| 6 | `normalise_result` | Time fields become ISO UTC; numeric `status` codes become words |

The mini runtime (`mini_runtime.py`) is given. It calls your hooks around each tool. A scripted fake model tries the bad sequences (refund before verifying, a $750 refund, and so on).

## Hints

- Returning `None` from `pre_tool_use` means "allow".
- `block("...")` stops the call. The message goes back to the model as an error result, so write it for the model: what is missing, and which tool to call.
- `redirect("escalate_to_human", handoff, "...")` runs a different tool in place of the refund.
- A human agent cannot see the chat. The handoff must stand alone.
- Check `verified is True`. A `get_customer` call that returned `verified: False` must not unlock anything.
- Python quirk: `True` is an int. Do not turn booleans into status names.

## Run it

```
python3 labs/run.py check 2
```

## Why the exam cares

| Trap | Why it is wrong |
|---|---|
| "Add 'always verify first' to the system prompt" | Prompt instructions have a non-zero failure rate. Deterministic compliance needs a programmatic gate. |
| Blocking silently or with a vague "Not allowed" | The model needs a recoverable message that names the missing step. |
| Letting the model decide refund limits | Business thresholds are hook territory, not prompt territory. |
| Escalating with "customer is upset" only | Humans lack the transcript. Handoffs carry customer id, root cause, amount and recommended action. |
| Leaving mixed time and status formats for the model to cope with | Normalise in a PostToolUse hook so the model reasons over one format. |
