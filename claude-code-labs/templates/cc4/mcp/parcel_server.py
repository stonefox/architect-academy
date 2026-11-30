#!/usr/bin/env python3
"""Kiwi Parcel Co parcel-tracking MCP server (stdlib only, stdio transport).

Protocol: JSON-RPC 2.0, one JSON message per line on stdin, one per line on stdout.
NEVER print anything else to stdout (it corrupts the protocol). Use stderr for logs.

Your mission (see `python3 claude-code-labs/missions.py start 4`):
  1. Rewrite the two tool descriptions so a model can tell them apart. (TODO-1)
  2. Return structured errors: isError true plus errorCategory and isRetryable. (TODO-2)
  3. Expose a parcel catalog as an MCP resource. (TODO-3)
Do not rename the tools or the `tracking_id` argument.
"""
import json
import os
import sys

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "kiwi-parcels", "version": "0.1.0"}

# In a real server this token would authenticate against the carrier API.
API_TOKEN = os.environ.get("PARCEL_API_TOKEN", "")

PARCELS = {
    "KP100001": {
        "sender": "Kauri Kitchenware", "recipient_suburb": "Ponsonby", "service": "overnight",
        "weight_grams": 1200, "promised": "2026-12-02",
        "scans": [
            {"time": "2026-11-30T08:10:00+13:00", "depot": "Auckland Hub", "event": "picked_up"},
            {"time": "2026-11-30T14:45:00+13:00", "depot": "Auckland Hub", "event": "in_transit"},
        ],
    },
    "KP100002": {
        "sender": "Tui Books", "recipient_suburb": None, "service": "rural",
        "weight_grams": 450, "promised": "2026-12-04",
        "scans": [
            {"time": "2026-11-29T16:00:00+13:00", "depot": "Hamilton Depot", "event": "picked_up"},
            {"time": "2026-11-30T09:30:00+13:00", "depot": "Hamilton Depot", "event": "delayed_weather"},
        ],
    },
    "KP100003": {
        "sender": "Pounamu Gifts", "recipient_suburb": "Karori", "service": "standard",
        "weight_grams": 300, "promised": "2026-11-28",
        "scans": [
            {"time": "2026-11-27T10:00:00+13:00", "depot": "Wellington Hub", "event": "picked_up"},
            {"time": "2026-11-28T11:20:00+13:00", "depot": "Wellington Hub", "event": "delivered"},
        ],
    },
}

# TODO-1: these two descriptions are deliberately vague and overlapping.
# Explain what each tool returns, when to use it, when NOT to use it (name the other tool),
# and the input format (tracking IDs look like KP100001).
TOOLS = [
    {
        "name": "get_parcel",
        "description": "Gets parcel info.",
        "inputSchema": {
            "type": "object",
            "properties": {"tracking_id": {"type": "string", "description": "ID"}},
            "required": ["tracking_id"],
        },
    },
    {
        "name": "track_parcel",
        "description": "Gets info about a parcel.",
        "inputSchema": {
            "type": "object",
            "properties": {"tracking_id": {"type": "string", "description": "ID"}},
            "required": ["tracking_id"],
        },
    },
]

# TODO-3: list your catalog resource(s) here, e.g. {"uri": "parcel://catalog", "name": ..., "mimeType": ...}
RESOURCES = []


def tool_result(text, is_error=False):
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def tool_error(message):
    # TODO-2: replace this with a structured error. The text should be a JSON string such as
    #   {"errorCategory": "validation" | "business" | "transient" | "permission",
    #    "isRetryable": true | false, "message": "..."}
    # Think: is a missing argument retryable? Is "no such parcel"? Is a timeout?
    return tool_result("Error", True)


def get_parcel(args):
    parcel = PARCELS.get(args.get("tracking_id"))
    if parcel is None:
        return tool_error("not found")
    details = {k: v for k, v in parcel.items() if k != "scans"}
    return tool_result(json.dumps(details))


def track_parcel(args):
    parcel = PARCELS.get(args.get("tracking_id"))
    if parcel is None:
        return tool_error("not found")
    return tool_result(json.dumps({"latest": parcel["scans"][-1], "scans": parcel["scans"]}))


HANDLERS = {"get_parcel": get_parcel, "track_parcel": track_parcel}


def read_resource(uri):
    # TODO-3: return {"contents": [{"uri": uri, "mimeType": "application/json", "text": "..."}]}
    # for your catalog (all parcel IDs with a one-line status), or None if the uri is unknown.
    return None


def handle(method, params):
    """Return a result dict, or raise ValueError(code, message) for JSON-RPC errors."""
    if method == "initialize":
        return {
            "protocolVersion": params.get("protocolVersion", PROTOCOL_VERSION),
            # TODO-3: also advertise resources support: "resources": {}
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        }
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        handler = HANDLERS.get(params.get("name"))
        if handler is None:
            raise ValueError(-32602, "Unknown tool: %s" % params.get("name"))
        try:
            return handler(params.get("arguments") or {})
        except Exception as exc:  # never crash the server on a bad call
            return tool_error(str(exc))
    if method == "resources/list":
        return {"resources": RESOURCES}
    if method == "resources/read":
        result = read_resource(params.get("uri"))
        if result is None:
            raise ValueError(-32002, "Resource not found: %s" % params.get("uri"))
        return result
    if method == "ping":
        return {}
    raise ValueError(-32601, "Method not found: %s" % method)


def send(message):
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        if "id" not in msg:  # notification such as notifications/initialized: no reply
            continue
        try:
            send({"jsonrpc": "2.0", "id": msg["id"], "result": handle(msg.get("method"), msg.get("params") or {})})
        except ValueError as exc:
            code, message = exc.args
            send({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": code, "message": message}})


if __name__ == "__main__":
    main()
