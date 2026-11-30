"""Lab 2 - Gatekeeper (guide tasks F1.4, F1.5)

Prompts ask the model to behave. Hooks MAKE it behave. You will write the code
that sits between the model and your tools:

  pre_tool_use   runs BEFORE a tool call and can block or redirect it
  post_tool_use  runs AFTER a tool call and can tidy the result

Check your work with:   python3 labs/run.py check 2
"""
import copy
from datetime import datetime, timezone

from mini_runtime import block, redirect   # helpers, already written

REFUND_LIMIT = 500                              # dollars
GATED_TOOLS = ("lookup_order", "process_refund")

# Each tool uses its own numeric status codes. Given to you:
STATUS_CODES = {
    "lookup_order": {1: "processing", 2: "shipped", 3: "delivered", 4: "cancelled"},
    "process_refund": {0: "pending", 1: "approved", 2: "declined"},
}


# ---------------------------------------------------------------------------
# TODO 1 + 2 - the pre-tool-use hook
# ---------------------------------------------------------------------------
def pre_tool_use(tool_name, tool_input, session):
    """Return None to ALLOW the call, or block(...) / redirect(...) to stop it.

    session is a dict. Once the customer is verified, session["verified_customer_id"]
    holds their id (TODO 4 fills that in).
    """
    # TODO 1 - the identity gate.
    #   If tool_name is in GATED_TOOLS and session has no "verified_customer_id":
    #       return block("<message>")
    #   The message goes to the MODEL, so make it useful: say what is missing
    #   and which tool to call first (get_customer), so it can recover.

    # TODO 2 - the refund limit.
    #   If tool_name == "process_refund" and tool_input["amount"] is MORE than REFUND_LIMIT:
    #       handoff = build_handoff(session, tool_input)
    #       return redirect("escalate_to_human", handoff, "<message explaining a human will handle it>")
    #   Exactly 500 is allowed. Over 500 is not.

    # Everything else is fine:
    #   return None
    raise NotImplementedError("TODO 1 and 2: write pre_tool_use")


# ---------------------------------------------------------------------------
# TODO 3 - the structured handoff for the human agent
# ---------------------------------------------------------------------------
def build_handoff(session, tool_input):
    """The human agent cannot see the chat, so spell everything out.

    Return a dict with EXACTLY these keys:
      customer_id         -> session["verified_customer_id"]
      root_cause          -> tool_input["reason"]
      refund_amount       -> tool_input["amount"]
      recommended_action  -> a short sentence, e.g. "Review and approve refund of $750 for order O-1"
    """
    raise NotImplementedError("TODO 3: write build_handoff")


# ---------------------------------------------------------------------------
# TODO 4 - the post-tool-use hook
# ---------------------------------------------------------------------------
def post_tool_use(tool_name, tool_input, result, session):
    """Runs after a tool ran. result is the tool's raw dict.

    Return the result the MODEL should see (the tidied one).
    """
    # Step a: if tool_name == "get_customer" and result["verified"] is True and result has a
    #         customer_id, save it:  session["verified_customer_id"] = result["customer_id"]
    #         (Do this with the RAW result. A customer who is not verified must NOT unlock anything.)
    # Step b: return normalise_result(tool_name, result)
    raise NotImplementedError("TODO 4: write post_tool_use")


# ---------------------------------------------------------------------------
# TODO 5 - one time format
# ---------------------------------------------------------------------------
def to_iso_utc(value):
    """Convert a timestamp to ISO 8601 in UTC, like "2025-03-03T20:00:00Z".

    value may be:
      * Unix seconds (int or float), e.g. 1741032000
      * Unix MILLISECONDS (a number above 100_000_000_000), e.g. 1741032000000
      * an ISO 8601 string, with or without an offset, e.g. "2025-03-04T09:15:00+13:00"
        or "2025-03-03T20:00:00Z". No offset means: treat it as UTC.
    """
    # HINTS:
    #   datetime.fromtimestamp(seconds, tz=timezone.utc)
    #   datetime.fromisoformat(text)   (Python 3.9 does not understand a trailing "Z",
    #                                   so first do text.replace("Z", "+00:00"))
    #   dt.astimezone(timezone.utc)    converts any offset to UTC
    #   dt.strftime("%Y-%m-%dT%H:%M:%SZ")  formats the answer
    raise NotImplementedError("TODO 5: write to_iso_utc")


# ---------------------------------------------------------------------------
# TODO 6 - normalise a whole tool result
# ---------------------------------------------------------------------------
def normalise_result(tool_name, result):
    """Return a COPY of result with consistent formats (do not edit the original).

    Rules, applied to every dict inside the result (including nested dicts and
    lists of dicts):
      * a key named "at" or ending in "_at" (created_at, shipped_at ...) -> to_iso_utc(value)
      * a key named "status" whose value is an int -> the name from STATUS_CODES[tool_name]
        (if the code is unknown, use "unknown(<code>)")
      * everything else is left exactly as it was
    """
    # HINT: write a small helper that handles three cases: dict, list, anything else.
    #       For a dict, build a new dict key by key. For a list, handle each item.
    # WATCH OUT: True and False are ints in Python. A key called "verified" is not "status",
    #            so you will be fine, but do not convert booleans.
    raise NotImplementedError("TODO 6: write normalise_result")
