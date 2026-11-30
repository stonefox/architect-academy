# Lab 05 - Night Shift

**Story.** You are the new architect at **Kiwi Parcel Co**. Every night, 40,000 depot manifests need summarising, and the finance team is unhappy about the bill. Someone suggests the Message Batches API: half the price, as long as nobody is waiting. Your job is to build the batch pipeline, and to recover cleanly when some documents fail.

**Concept (guide task F4.5, batch processing).**

| Idea | What to remember |
|---|---|
| Cost and timing | 50% cheaper, up to 24 hours to process, no guaranteed latency |
| Good fit | Overnight reports, weekly audits, nightly test generation |
| Bad fit | Blocking work (a pre-merge check) and anything needing tool calls mid-request |
| `custom_id` | The only link between a request and its result. Results come back in any order |
| Failures | Resubmit only the failed items. If a document was too long, chunk it |

## Your TODOs (all in `student.py`)

1. `build_batch_requests` - one request per document, unique `custom_id`s.
2. `submission_interval_hours` - how often to submit to still meet a 30h SLA.
3. `is_batch_suitable` - decide which workloads may use a batch.
4. `process_results` - match results to requests by `custom_id`, never by position.
5. `build_resubmission` (and `chunk_text`) - a new batch with only the failures; split too-long documents into parts.

## Hints

- Item 2: a document can arrive just after a submission. Write out the worst-case wait before you write the formula.
- Item 4: build dictionaries keyed by `custom_id`. Also check for requested ids that never came back.
- Item 5: derived ids look like `doc-B2-part1`, `doc-B2-part2`.

Run: `python3 -m unittest -v test_lab`

## Why the exam cares

Scenario questions offer "switch everything to batch" as a tempting saving. The right answer matches the API to the latency need (batch for overnight, synchronous for blocking checks), computes the submission window from the SLA, and recovers by `custom_id` instead of rerunning the lot.
