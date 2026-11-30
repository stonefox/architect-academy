#!/usr/bin/env python3
"""PreToolUse hook: block Edit/Write on protected files. Exit 2 = block, stderr goes to Claude."""
import json
import os
import sys

PROTECTED = ["src/payments/ledger.py"]

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)

path = (data.get("tool_input") or {}).get("file_path")
if data.get("tool_name") in ("Edit", "Write", "MultiEdit") and path:
    root = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
    full = os.path.realpath(path if os.path.isabs(path) else os.path.join(root, path))
    for p in PROTECTED:
        if full == os.path.join(root, p):
            print("Blocked: %s is protected (append-only ledger, needs a finance review). Propose the change in text instead." % p, file=sys.stderr)
            sys.exit(2)
sys.exit(0)
