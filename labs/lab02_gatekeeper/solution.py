"""Lab 2 - Gatekeeper: reference solution."""
from datetime import datetime, timezone

from mini_runtime import block, redirect

REFUND_LIMIT = 500
GATED_TOOLS = ("lookup_order", "process_refund")

STATUS_CODES = {
    "lookup_order": {1: "processing", 2: "shipped", 3: "delivered", 4: "cancelled"},
    "process_refund": {0: "pending", 1: "approved", 2: "declined"},
}


def pre_tool_use(tool_name, tool_input, session):
    if tool_name in GATED_TOOLS and not session.get("verified_customer_id"):
        return block(
            "Blocked: %s needs a verified customer first. No verified customer id "
            "exists in this session. Call get_customer to verify the customer, "
            "then retry." % tool_name
        )
    if tool_name == "process_refund" and tool_input.get("amount", 0) > REFUND_LIMIT:
        handoff = build_handoff(session, tool_input)
        return redirect(
            "escalate_to_human",
            handoff,
            "Refunds over $%d need a human. The case has been escalated with a full "
            "handoff. Tell the customer a human agent will follow up." % REFUND_LIMIT,
        )
    return None


def build_handoff(session, tool_input):
    return {
        "customer_id": session["verified_customer_id"],
        "root_cause": tool_input["reason"],
        "refund_amount": tool_input["amount"],
        "recommended_action": "Review and approve refund of $%s for order %s"
        % (tool_input["amount"], tool_input.get("order_id", "unknown")),
    }


def post_tool_use(tool_name, tool_input, result, session):
    if (tool_name == "get_customer" and result.get("verified") is True
            and result.get("customer_id")):
        session["verified_customer_id"] = result["customer_id"]
    return normalise_result(tool_name, result)


def to_iso_utc(value):
    if isinstance(value, (int, float)):
        seconds = value / 1000.0 if value > 100000000000 else value
        dt = datetime.fromtimestamp(seconds, tz=timezone.utc)
    else:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def normalise_result(tool_name, result):
    def walk(node):
        if isinstance(node, dict):
            out = {}
            for key, value in node.items():
                is_time = key == "at" or key.endswith("_at")
                if is_time and isinstance(value, (int, float, str)) and not isinstance(value, bool):
                    out[key] = to_iso_utc(value)
                elif key == "status" and isinstance(value, int) and not isinstance(value, bool):
                    names = STATUS_CODES.get(tool_name, {})
                    out[key] = names.get(value, "unknown(%s)" % value)
                else:
                    out[key] = walk(value)
            return out
        if isinstance(node, list):
            return [walk(item) for item in node]
        return node

    return walk(result)
