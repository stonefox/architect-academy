"""Lab 3 - Error Theatre (guide tasks F2.2, F5.3)

"Operation failed" tells the agent nothing. You will build tool results that
say WHAT went wrong and whether trying again can help, then a wrapper that
retries only what is worth retrying.

Check your work with:   python3 labs/run.py check 3
"""
import json

CATEGORIES = ("transient", "validation", "business", "permission")

# Given: what a coordinator could try next, by failure type.
ALTERNATIVES = {
    "transient": ["Retry later", "Try an alternate data source"],
    "validation": ["Fix the query input and resend"],
    "business": ["Explain the policy to the customer using customer_message"],
    "permission": ["Request access from the data owner", "Use a source you do have access to"],
}


def _wrap(is_error, payload):
    """Given: wrap a dict in the MCP result shape."""
    return {"isError": is_error,
            "content": [{"type": "text", "text": json.dumps(payload)}]}


# ---------------------------------------------------------------------------
# TODO 1 - a successful result
# ---------------------------------------------------------------------------
def success_result(results):
    """results is a list of found items. Return an MCP result with isError False and
    a payload like {"results": [...], "count": <how many>}.   HINT: use _wrap."""
    raise NotImplementedError("TODO 1: write success_result")


# ---------------------------------------------------------------------------
# TODO 2 - a valid empty result
# ---------------------------------------------------------------------------
def empty_result(query):
    """The search worked and found nothing. That is a SUCCESS, not an error.
    isError must be False; payload like {"results": [], "count": 0, "query": query}."""
    raise NotImplementedError("TODO 2: write empty_result")


# ---------------------------------------------------------------------------
# TODO 3 - an error result
# ---------------------------------------------------------------------------
def error_result(category, message, customer_message=None):
    """isError must be True. The payload (JSON in the text block) has:
         errorCategory  -> the category
         isRetryable    -> True ONLY for "transient"; False for the other three
         message        -> the technical message, for the agent
         customer_message -> ONLY for "business" errors (a friendly explanation for the customer)
    Raise ValueError if category is not in CATEGORIES, or if a business error has no customer_message.
    """
    raise NotImplementedError("TODO 3: write error_result")


# ---------------------------------------------------------------------------
# TODO 4 - read a tool result and say what it IS
# ---------------------------------------------------------------------------
def parse_tool_result(result):
    """Return {"kind": "success" | "empty" | "error", "data": <the parsed JSON dict>}.

    Order of checks:
      1. result["isError"] is True            -> "error"
      2. otherwise, payload has no results    -> "empty"  (payload["results"] == [])
      3. otherwise                            -> "success"
    HINT: payload = json.loads(result["content"][0]["text"])
    """
    raise NotImplementedError("TODO 4: write parse_tool_result")


# ---------------------------------------------------------------------------
# TODO 5 - the subagent wrapper
# ---------------------------------------------------------------------------
def run_with_recovery(tool, query, sleep, max_attempts=3, partial_results=None):
    """Call tool(query). Retry LOCALLY only when the error says isRetryable.

    `sleep` is a function you must call between retries: sleep(2 ** (attempt - 1))
    means 1 second after attempt 1, 2 seconds after attempt 2... (Tests pass a
    fake sleep, so nothing really waits. Never use time.sleep directly.)

    Return one of three dicts:
      success: {"status": "ok",    "attempts": n, "data": <payload>}
      empty:   {"status": "empty", "attempts": n, "data": <payload>}   (NOT a failure, never retried)
      gave up: {"status": "failed", "attempts": n,
                "failure_type": <errorCategory>,
                "attempted_query": query,
                "partial_results": partial_results or [],
                "alternatives": ALTERNATIVES[<errorCategory>],
                "message": <the error message>,
                "customer_message": <only if the error had one>}
    Rules:
      * Non-retryable errors (validation, business, permission): stop at once, 1 attempt.
      * Retryable errors: try again until max_attempts, then give up as above.
    """
    # Step a: loop attempt = 1, 2, ... max_attempts
    # Step b: parsed = parse_tool_result(tool(query))
    # Step c: kind "success" or "empty" -> return right away with status "ok" / "empty"
    # Step d: kind "error": err = parsed["data"]. If err["isRetryable"] and attempt < max_attempts:
    #         call sleep(2 ** (attempt - 1)) and loop again. Otherwise return the "failed" dict.
    raise NotImplementedError("TODO 5: write run_with_recovery")
