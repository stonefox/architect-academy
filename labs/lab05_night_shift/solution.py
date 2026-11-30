"""Lab 05 - Night Shift (Message Batches).

Fill in each function marked TODO. Run the tests from this folder:
    python3 -m unittest -v test_lab
"""
import math

MODEL = "claude-sonnet-4-5"


def custom_id_for(doc_id):
    """PROVIDED. The one naming rule for batch request ids: 'doc-' + the document id."""
    return "doc-" + str(doc_id)


# ---------------------------------------------------------------------------
# TODO 1: build the batch requests
# ---------------------------------------------------------------------------
def build_batch_requests(documents, model=MODEL, max_tokens=512):
    """Turn documents into Message Batches requests.

    `documents` is a list like [{"id": "A1", "text": "..."}].
    Return a list of dicts shaped like the real API expects:
        {"custom_id": "doc-A1",
         "params": {"model": model, "max_tokens": max_tokens,
                    "messages": [{"role": "user", "content": <the text>}]}}

    Rules:
      * Use custom_id_for(doc["id"]) for the custom_id.
      * Every custom_id must be unique. If two documents give the same id,
        raise ValueError (a duplicate id means you could not tell results apart).

    HINT: keep a `seen` set while looping.
    """
    requests = []
    seen = set()
    for doc in documents:
        cid = custom_id_for(doc["id"])
        if cid in seen:
            raise ValueError("duplicate custom_id: " + cid)
        seen.add(cid)
        requests.append({
            "custom_id": cid,
            "params": {
                "model": model,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": doc["text"]}],
            },
        })
    return requests


# ---------------------------------------------------------------------------
# TODO 2: the SLA plan
# ---------------------------------------------------------------------------
def submission_interval_hours(sla_hours, max_processing_hours=24, safety_margin_hours=0):
    """How often must you submit a batch to still meet the end-to-end SLA?

    Think it through (write your reasoning here if it helps):
      A document can arrive just AFTER a batch was submitted. It then waits for
      the next submission (up to `interval` hours), and that batch may take the
      full `max_processing_hours` (batches have NO guaranteed latency, only a
      24 hour ceiling). So the worst case is:

            wait for next submission + processing  <=  SLA
            interval + max_processing              <=  SLA

    Return the largest safe interval, minus an optional safety margin:
            sla_hours - max_processing_hours - safety_margin_hours

    Example: 30h SLA, 24h processing -> 6h. With a 2h safety margin -> 4h
    (this is the "4-hour windows" example in the exam guide).

    If the answer would be zero or negative, the SLA cannot be met with
    batches at all: raise ValueError.
    """
    interval = sla_hours - max_processing_hours - safety_margin_hours
    if interval <= 0:
        raise ValueError("SLA too tight for the Batches API")
    return interval


# ---------------------------------------------------------------------------
# TODO 3: which workloads belong in a batch?
# ---------------------------------------------------------------------------
def is_batch_suitable(workload):
    """Return True if the workload can safely use the Message Batches API.

    `workload` is a dict like:
        {"name": "nightly report", "blocking": False, "needs_multi_turn_tools": False}

    Batch is suitable ONLY when BOTH are false:
      * "blocking": someone or something is waiting for the answer
        (for example a pre-merge check). Batches have no latency guarantee.
      * "needs_multi_turn_tools": the request must call a tool mid-request and
        continue (an agentic loop). A batch request is one shot; it cannot
        execute tools and return the results to the model.
    """
    return (not workload["blocking"]) and (not workload["needs_multi_turn_tools"])


# ---------------------------------------------------------------------------
# TODO 4: read the results file (out of order!)
# ---------------------------------------------------------------------------
def process_results(results, requested_ids):
    """Sort batch results into succeeded and failed, matching by custom_id.

    `results` is a list of items (like lines of the results .jsonl file):
        {"custom_id": "doc-A1",
         "result": {"type": "succeeded",
                    "message": {"content": [{"type": "text", "text": "..."}]}}}
        {"custom_id": "doc-B2",
         "result": {"type": "errored",
                    "error": {"type": "error",
                              "error": {"type": "invalid_request_error",
                                        "message": "prompt is too long"}}}}
        {"custom_id": "doc-C3", "result": {"type": "expired"}}

    The results arrive in ANY order, so never use the list position. Use
    custom_id.

    Return {"succeeded": {custom_id: text}, "failed": {custom_id: info}} where
      * text is the text of the first content block of the message
      * info is {"type": "errored" | "expired" | "missing", "message": str}
        - "errored": message is the inner error message
        - "expired": message is "expired before processing"
        - "missing": the id is in `requested_ids` but absent from results at
          all (message "no result returned"). Never silently drop a request.
    """
    succeeded = {}
    failed = {}
    for item in results:
        cid = item["custom_id"]
        res = item["result"]
        kind = res["type"]
        if kind == "succeeded":
            succeeded[cid] = res["message"]["content"][0]["text"]
        elif kind == "errored":
            failed[cid] = {"type": "errored", "message": res["error"]["error"]["message"]}
        else:
            failed[cid] = {"type": "expired", "message": "expired before processing"}
    for cid in requested_ids:
        if cid not in succeeded and cid not in failed:
            failed[cid] = {"type": "missing", "message": "no result returned"}
    return {"succeeded": succeeded, "failed": failed}


# ---------------------------------------------------------------------------
# TODO 5: chunking and resubmission
# ---------------------------------------------------------------------------
def chunk_text(text, chunk_chars):
    """Split text into pieces of at most chunk_chars characters, in order.

    chunk_text("abcdefg", 3) -> ["abc", "def", "g"]
    """
    return [text[i:i + chunk_chars] for i in range(0, len(text), chunk_chars)]


def build_resubmission(documents, failed, chunk_chars=100, model=MODEL, max_tokens=512):
    """Build a NEW batch containing ONLY the documents that failed.

    `failed` is the "failed" dict from process_results (custom_id -> info).

    For each document whose custom_id is in `failed`:
      * if the failure message contains "too long": the document exceeded the
        context limit, so resending it unchanged would fail again. Split its
        text with chunk_text(text, chunk_chars) and make one request per part
        with a derived id: "<custom_id>-part1", "<custom_id>-part2", ...
        (parts count from 1). The original id stays recognisable.
      * any other failure (expired, missing, transient error): resend the
        document unchanged with its ORIGINAL custom_id.

    Documents that already succeeded must NOT be in the new batch (you would
    pay for them twice). Return a list of requests shaped like
    build_batch_requests returns. Keep the documents' original order.
    """
    requests = []
    for doc in documents:
        cid = custom_id_for(doc["id"])
        if cid not in failed:
            continue
        if "too long" in failed[cid]["message"]:
            for n, part in enumerate(chunk_text(doc["text"], chunk_chars), start=1):
                requests.append({
                    "custom_id": "%s-part%d" % (cid, n),
                    "params": {"model": model, "max_tokens": max_tokens,
                               "messages": [{"role": "user", "content": part}]},
                })
        else:
            requests.append({
                "custom_id": cid,
                "params": {"model": model, "max_tokens": max_tokens,
                           "messages": [{"role": "user", "content": doc["text"]}]},
            })
    return requests
