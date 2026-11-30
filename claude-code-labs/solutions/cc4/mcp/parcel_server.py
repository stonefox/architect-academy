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
        "description": (
            "Look up the static details of one parcel by tracking ID (KP followed by six digits): sender, "
            "recipient suburb, service level, weight in grams and the delivery promise date. Use this when you need "
            "to know what a parcel is or where it is meant to go. Do not use it for scan history or current "
            "location; use track_parcel for that."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"tracking_id": {"type": "string", "description": "Parcel tracking ID, for example KP100001"}},
            "required": ["tracking_id"],
        },
    },
    {
        "name": "track_parcel",
        "description": (
            "Return the scan history and current status of one parcel by tracking ID (KP followed by six digits): "
            "an ordered list of scan events with time, depot and event name, plus the latest event such as "
            "in_transit or delivered. Use this when asked where a parcel is now or why it is late. It does not "
            "return sender or weight; use get_parcel for those."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"tracking_id": {"type": "string", "description": "Parcel tracking ID, for example KP100001"}},
            "required": ["tracking_id"],
        },
    },
]

# TODO-3: list your catalog resource(s) here, e.g. {"uri": "parcel://catalog", "name": ..., "mimeType": ...}
RESOURCES = [
    {"uri": "parcel://catalog", "name": "Parcel catalog", "mimeType": "application/json",
     "description": "All known parcel tracking IDs with service level and latest event. Read this before guessing IDs."}
]


def tool_result(text, is_error=False):
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def tool_error(message, category="business", retryable=False):
    payload = {"errorCategory": category, "isRetryable": retryable, "message": message}
    return tool_result(json.dumps(payload), True)


def get_parcel(args):
    tid = args.get("tracking_id")
    if not isinstance(tid, str) or not tid:
        return tool_error("tracking_id is required, for example KP100001", "validation", False)
    parcel = PARCELS.get(tid)
    if parcel is None:
        return tool_error("No parcel with tracking ID %s" % tid, "business", False)
    details = {k: v for k, v in parcel.items() if k != "scans"}
    return tool_result(json.dumps(details))


def track_parcel(args):
    tid = args.get("tracking_id")
    if not isinstance(tid, str) or not tid:
        return tool_error("tracking_id is required, for example KP100001", "validation", False)
    parcel = PARCELS.get(tid)
    if parcel is None:
        return tool_error("No parcel with tracking ID %s" % tid, "business", False)
    return tool_result(json.dumps({"latest": parcel["scans"][-1], "scans": parcel["scans"]}))


HANDLERS = {"get_parcel": get_parcel, "track_parcel": track_parcel}


def read_resource(uri):
    # TODO-3: return {"contents": [{"uri": uri, "mimeType": "application/json", "text": "..."}]}
    # for your catalog (all parcel IDs with a one-line status), or None if the uri is unknown.
    if uri != "parcel://catalog":
        return None
    catalog = [{"tracking_id": k, "service": v["service"], "latest_event": v["scans"][-1]["event"]}
               for k, v in PARCELS.items()]
    return {"contents": [{"uri": uri, "mimeType": "application/json", "text": json.dumps(catalog)}]}


def handle(method, params):
    """Return a result dict, or raise ValueError(code, message) for JSON-RPC errors."""
    if method == "initialize":
        return {
            "protocolVersion": params.get("protocolVersion", PROTOCOL_VERSION),
            # TODO-3: also advertise resources support: "resources": {}
            "capabilities": {"tools": {}, "resources": {}},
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
