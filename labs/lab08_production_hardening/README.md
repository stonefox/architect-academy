# Lab 08 - Production Hardening

**Story.** Kiwi Parcel Co's payments agent is going live. On launch day the payment provider rate-limits you, one reply times out after the money was taken, the bill for repeated prompts is huge, and the team cannot tell whether the new prompt is better or just lucky. Three fixes, three parts.

**Concept (Professional guide: P3.8 reliability controls, P2.5 caching, P4.3 judge bias, P4.4 experiment design).**

| Part | Idea |
|---|---|
| A. Retries | Honour `retry-after`; otherwise exponential backoff with jitter; ONE idempotency key per logical operation so a retry after a hidden success cannot charge twice |
| B. Caching | Stable content first (tools, system, reference doc), cache breakpoint on the last stable block, dynamic content (timestamp, question) last |
| C. Evaluation | LLM judges favour the first answer: judge both orders and call it a tie if they disagree. Run several trials per case and call small differences "inconclusive" |

`fakes.py` is provided: a payment server that dedupes by key, a cache simulator, a position-biased judge.

## Your TODOs (all in `student.py`)

1. `call_with_retries`
2. `build_cached_request`
3. `judge_pairwise`
4. `trials_needed` and `compare_configs`

## Hints

- Create the idempotency key before the loop, not inside it.
- Anything containing the current time belongs in the user message.
- When the swapped judge call says "first", that means answer B.
- Spread: `statistics.stdev`. A difference smaller than about 2 standard errors is noise.

Run: `python3 -m unittest -v test_lab`

## Why the exam cares

Reliability questions test whether you add idempotency to side-effecting tools before adding retries. Cost questions test prompt ordering (a timestamp in the system prompt gives a 0% hit rate). Evaluation questions test position-bias correction and whether a comparison separates the configuration effect from run-to-run variance.
