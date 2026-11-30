"""Lab 3 - Error Theatre: reference solution."""
import json

CATEGORIES = ("transient", "validation", "business", "permission")

ALTERNATIVES = {
    "transient": ["Retry later", "Try an alternate data source"],
    "validation": ["Fix the query input and resend"],
    "business": ["Explain the policy to the customer using customer_message"],
    "permission": ["Request access from the data owner", "Use a source you do have access to"],
}


def _wrap(is_error, payload):
    return {"isError": is_error,
            "content": [{"type": "text", "text": json.dumps(payload)}]}


def success_result(results):
    return _wrap(False, {"results": list(results), "count": len(results)})


def empty_result(query):
    return _wrap(False, {"results": [], "count": 0, "query": query})


def error_result(category, message, customer_message=None):
    if category not in CATEGORIES:
        raise ValueError("Unknown errorCategory %r; use one of %s" % (category, CATEGORIES))
    if category == "business" and not customer_message:
        raise ValueError("Business errors need a customer_message")
    payload = {"errorCategory": category,
               "isRetryable": category == "transient",
               "message": message}
    if category == "business":
        payload["customer_message"] = customer_message
    return _wrap(True, payload)


def parse_tool_result(result):
    payload = json.loads(result["content"][0]["text"])
    if result.get("isError") is True:
        return {"kind": "error", "data": payload}
    if payload.get("results") == []:
        return {"kind": "empty", "data": payload}
    return {"kind": "success", "data": payload}


def run_with_recovery(tool, query, sleep, max_attempts=3, partial_results=None):
    attempt = 0
    while True:
        attempt += 1
        parsed = parse_tool_result(tool(query))
        if parsed["kind"] == "success":
            return {"status": "ok", "attempts": attempt, "data": parsed["data"]}
        if parsed["kind"] == "empty":
            return {"status": "empty", "attempts": attempt, "data": parsed["data"]}
        err = parsed["data"]
        if err.get("isRetryable") and attempt < max_attempts:
            sleep(2 ** (attempt - 1))
            continue
        failed = {
            "status": "failed",
            "attempts": attempt,
            "failure_type": err["errorCategory"],
            "attempted_query": query,
            "partial_results": partial_results or [],
            "alternatives": ALTERNATIVES[err["errorCategory"]],
            "message": err["message"],
        }
        if err.get("customer_message"):
            failed["customer_message"] = err["customer_message"]
        return failed
