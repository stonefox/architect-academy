"""A fake Claude client for offline labs (standard library only).

It returns scripted responses shaped exactly like the real Messages API:
  {"id": "msg_...", "type": "message", "role": "assistant",
   "content": [{"type": "text", ...}, {"type": "tool_use", ...}],
   "stop_reason": "tool_use" | "end_turn" | "max_tokens",
   "usage": {...}}

The fake records every call it receives (deep-copied at call time, so later
changes to your messages list cannot rewrite history). Tests read
`client.calls` to check what your code actually sent.

You do not need to edit this file.
"""
import copy

_ids = {"n": 0}


def reset_ids():
    _ids["n"] = 0


def _next_id(prefix):
    _ids["n"] += 1
    return "%s_%02d" % (prefix, _ids["n"])


def text_block(text):
    return {"type": "text", "text": text}


def tool_use_block(name, tool_input=None, block_id=None):
    return {
        "type": "tool_use",
        "id": block_id or _next_id("toolu"),
        "name": name,
        "input": tool_input or {},
    }


def make_response(content, stop_reason):
    return {
        "id": _next_id("msg"),
        "type": "message",
        "role": "assistant",
        "model": "claude-sonnet-4-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 120, "output_tokens": 45},
    }


def tool_response(*blocks, **kw):
    """A response that asks for tools. Pass tool_use blocks; optional text=..."""
    content = []
    if kw.get("text"):
        content.append(text_block(kw["text"]))
    content.extend(blocks)
    return make_response(content, "tool_use")


def final_response(text):
    return make_response([text_block(text)], "end_turn")


def max_tokens_response(text="The answer is long and gets cut o"):
    return make_response([text_block(text)], "max_tokens")


class FakeClaude:
    """Plays back a list of scripted responses, one per create() call."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    @property
    def call_count(self):
        return len(self.calls)

    def create(self, **kwargs):
        self.calls.append(copy.deepcopy(kwargs))
        if not self.script:
            raise AssertionError(
                "The fake model has no more scripted responses, but your code "
                "called it again. Your loop kept going after the model was "
                "finished (or never stopped)."
            )
        return copy.deepcopy(self.script.pop(0))
