"""PROVIDED fakes for Lab 08 (do not edit)."""
import json


class RateLimitError(Exception):
    """Like an HTTP 429. `retry_after` is the seconds the server told us to wait (or None)."""

    def __init__(self, retry_after=None):
        Exception.__init__(self, "429 rate limited")
        self.retry_after = retry_after


class FakePaymentServer:
    """A payments tool that dedupes by idempotency key, like a well-built real one.

    script: list of behaviours for successive calls, each one of
        "ok"                 charge and answer
        "rate_limit"         answer 429 (nothing charged)
        ("rate_limit", 7)    answer 429 with retry-after 7 seconds
        "timeout_after_run"  CHARGE, but the reply is lost (client sees a timeout)
    After the script runs out, calls behave as "ok".
    """

    def __init__(self, script=None):
        self.script = list(script or [])
        self.charges = []          # every REAL charge that happened
        self.seen_keys = {}        # idempotency key -> stored result
        self.keys_received = []    # every key the client sent, in order

    def charge(self, payload, idempotency_key):
        self.keys_received.append(idempotency_key)
        step = self.script.pop(0) if self.script else "ok"
        if step == "rate_limit":
            raise RateLimitError()
        if isinstance(step, tuple) and step[0] == "rate_limit":
            raise RateLimitError(retry_after=step[1])
        if idempotency_key in self.seen_keys:
            result = self.seen_keys[idempotency_key]   # replay, no new charge
        else:
            result = {"status": "charged", "amount": payload["amount"], "charge_id": "ch_%d" % (len(self.charges) + 1)}
            self.charges.append(payload["amount"])
            self.seen_keys[idempotency_key] = result
        if step == "timeout_after_run":
            raise TimeoutError("reply lost")
        return result


class CacheSimulator:
    """Tiny prompt-cache model.

    The cacheable PREFIX is: all tools, then the system blocks, up to and
    including the LAST block that carries cache_control. A call is a hit when
    that prefix is identical to the one cached by an earlier call. No
    cache_control anywhere means nothing is cached (always a miss).
    """

    def __init__(self):
        self.cached = None
        self.hits = 0
        self.calls = 0

    def prefix_of(self, request):
        system = request.get("system", [])
        if isinstance(system, str):
            return None
        last = None
        for i, block in enumerate(system):
            if "cache_control" in block:
                last = i
        if last is None:
            return None
        return json.dumps([request.get("tools", []), system[:last + 1]], sort_keys=True)

    def call(self, request):
        self.calls += 1
        prefix = self.prefix_of(request)
        if prefix is not None and prefix == self.cached:
            self.hits += 1
            return "hit"
        self.cached = prefix
        return "miss"

    def hit_rate(self):
        return self.hits / float(self.calls) if self.calls else 0.0


def bad_cached_request(tool_defs, system_prompt, reference_doc, timestamp, user_question):
    """The classic mistake: the timestamp is inside the system prompt."""
    return {
        "model": "claude-sonnet-4-5",
        "max_tokens": 512,
        "tools": tool_defs,
        "system": [
            {"type": "text", "text": "Now: " + timestamp + ". " + system_prompt},
            {"type": "text", "text": reference_doc, "cache_control": {"type": "ephemeral"}},
        ],
        "messages": [{"role": "user", "content": user_question}],
    }


class PositionBiasedJudge:
    """A fake LLM judge. Each answer string has a hidden quality in `quality`.

    If the two answers differ clearly (gap >= 0.2) it picks the better one.
    If they are close, it just picks whichever answer is shown FIRST.
    That is position bias.

    judge(question, first, second) -> "first" or "second"
    """

    def __init__(self, quality):
        self.quality = quality

    def __call__(self, question, first, second):
        qa, qb = self.quality[first], self.quality[second]
        if abs(qa - qb) >= 0.2:
            return "first" if qa > qb else "second"
        return "first"
