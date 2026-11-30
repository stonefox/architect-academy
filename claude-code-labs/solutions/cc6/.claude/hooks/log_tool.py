#!/usr/bin/env python3
"""PostToolUse hook: append one JSON line per tool call to .claude/hooks/tool-log.jsonl."""
import json
import os
import sys
import time

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)

root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
entry = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "tool": data.get("tool_name"),
         "file": (data.get("tool_input") or {}).get("file_path")}
with open(os.path.join(root, ".claude", "hooks", "tool-log.jsonl"), "a") as f:
    f.write(json.dumps(entry) + "\n")
sys.exit(0)
