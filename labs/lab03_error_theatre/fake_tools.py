"""Fake MCP-style tools for Lab 3 (no edits needed).

A tool takes a query and returns an MCP-style result:
    {"isError": False, "content": [{"type": "text", "text": "<json string>"}]}

ScriptedTool plays back a list of results, one per call, and counts calls.
(These fakes build their results by hand on purpose, so they do not depend on
your code.)
"""
import json


def mcp(is_error, payload):
    return {"isError": is_error,
            "content": [{"type": "text", "text": json.dumps(payload)}]}


def fake_success(results):
    return mcp(False, {"results": results, "count": len(results)})


def fake_empty():
    return mcp(False, {"results": [], "count": 0})


def fake_error(category, message, retryable, customer_message=None):
    body = {"errorCategory": category, "isRetryable": retryable, "message": message}
    if customer_message:
        body["customer_message"] = customer_message
    return mcp(True, body)


class ScriptedTool:
    def __init__(self, results):
        self.results = list(results)
        self.queries = []

    @property
    def call_count(self):
        return len(self.queries)

    def __call__(self, query):
        self.queries.append(query)
        if not self.results:
            raise AssertionError(
                "The tool was called again but the script has no more results. "
                "You kept retrying when you should have stopped."
            )
        return self.results.pop(0)


class SleepRecorder:
    """Pass this as `sleep`. It records the delays instead of waiting."""

    def __init__(self):
        self.delays = []

    def __call__(self, seconds):
        self.delays.append(seconds)
