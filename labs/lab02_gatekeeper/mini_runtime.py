"""A tiny agent runtime with hook points (a stand-in for the Agent SDK).

You do not need to edit this file. It does the boring loop work and calls YOUR
two hook functions around every tool call:

    pre_hook(tool_name, tool_input, session)  -> None | block(...) | redirect(...)
    post_hook(tool_name, tool_input, result, session) -> result (maybe changed)

`session` is a plain dict that lives for the whole conversation. Hooks can read
and write it. Tests look at `runtime.executed` (tools that REALLY ran) and
`runtime.blocked` (calls your pre-hook stopped).
"""
import json


def block(message):
    """Pre-hook answer: do NOT run the tool; tell the model why."""
    return {"action": "block", "message": message}


def redirect(tool_name, tool_input, message):
    """Pre-hook answer: run a DIFFERENT tool instead, and tell the model."""
    return {"action": "redirect", "tool_name": tool_name,
            "tool_input": tool_input, "message": message}


class AgentRuntime:
    def __init__(self, model, tool_impls, pre_hook=None, post_hook=None, max_turns=12):
        self.model = model
        self.tool_impls = tool_impls
        self.pre_hook = pre_hook
        self.post_hook = post_hook
        self.max_turns = max_turns
        self.session = {}
        self.messages = []
        self.executed = []   # [(tool_name, tool_input), ...] tools that really ran
        self.blocked = []    # [(tool_name, tool_input, message), ...]

    def run(self, user_text):
        self.messages = [{"role": "user", "content": user_text}]
        for _ in range(self.max_turns):
            response = self.model.create(
                model="claude-sonnet-4-5", max_tokens=1024,
                tools=[], messages=self.messages,
            )
            self.messages.append({"role": "assistant", "content": response["content"]})
            if response["stop_reason"] != "tool_use":
                return response
            results = []
            for b in response["content"]:
                if b["type"] == "tool_use":
                    results.append(self._handle(b))
            self.messages.append({"role": "user", "content": results})
        raise RuntimeError("runtime safety cap reached")

    # -- internals ---------------------------------------------------------
    def _handle(self, b):
        name, tool_input = b["name"], b["input"]
        decision = None
        if self.pre_hook:
            decision = self.pre_hook(name, tool_input, self.session)
        if decision is None:
            return self._ok(b, self._execute(name, tool_input))
        if not isinstance(decision, dict) or decision.get("action") not in ("block", "redirect"):
            raise TypeError(
                "pre_tool_use must return None (allow), block(...) or redirect(...). "
                "It returned: %r" % (decision,)
            )
        if decision["action"] == "block":
            self.blocked.append((name, tool_input, decision["message"]))
            return {"type": "tool_result", "tool_use_id": b["id"],
                    "content": decision["message"], "is_error": True}
        self.blocked.append((name, tool_input, decision["message"]))
        result = self._execute(decision["tool_name"], decision["tool_input"])
        wrapped = {"note": decision["message"], "redirected_to": decision["tool_name"],
                   "result": result}
        return self._ok(b, wrapped)

    def _execute(self, name, tool_input):
        result = self.tool_impls[name](**tool_input)
        self.executed.append((name, tool_input))
        if self.post_hook:
            result = self.post_hook(name, tool_input, result, self.session)
        return result

    @staticmethod
    def _ok(b, result):
        content = result if isinstance(result, str) else json.dumps(result)
        return {"type": "tool_result", "tool_use_id": b["id"], "content": content}


def make_tools():
    """Fake Kiwi Parcel Co tools. Each one reports time and status in its OWN style."""

    def get_customer(email):
        if email == "sam@example.nz":
            return {"customer_id": "C-1001", "verified": True, "name": "Sam Tane",
                    "created_at": 1577836800}              # Unix seconds
        return {"customer_id": None, "verified": False}

    def lookup_order(order_id):
        return {"order_id": order_id, "status": 2,           # numeric code
                "shipped_at": "2025-03-04T09:15:00+13:00",   # ISO 8601 with offset
                "events": [{"event": "scanned", "at": 1741032000}]}

    def process_refund(customer_id, order_id, amount, reason):
        return {"refund_id": "R-77", "status": 1, "processed_at": 1741035600}

    def escalate_to_human(customer_id, root_cause, refund_amount, recommended_action):
        return {"ticket_id": "H-9", "queued": True}

    return {"get_customer": get_customer, "lookup_order": lookup_order,
            "process_refund": process_refund, "escalate_to_human": escalate_to_human}
