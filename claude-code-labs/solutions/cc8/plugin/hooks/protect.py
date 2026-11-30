#!/usr/bin/env python3
import json, sys
data = json.load(sys.stdin)
if str((data.get("tool_input") or {}).get("file_path", "")).endswith("ledger.py"):
    print("Blocked: ledger.py is protected", file=sys.stderr)
    sys.exit(2)
