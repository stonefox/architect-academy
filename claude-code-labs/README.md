# Claude Code missions

Hands-on labs that drill the Claude Code parts of the Claude Certified Architect exams (Foundations Domain 2.4 and Domain 3, Hooks 1.5, Professional Domain 7). You do the work in a small fake codebase ("Kiwi Parcel Co") with the real `claude` CLI, then a checker validates your result and gives you an unlock code for the study app.

## Quick start

```
python3 claude-code-labs/missions.py            # list missions and status
python3 claude-code-labs/missions.py start 1    # build the sandbox and read the brief
python3 claude-code-labs/missions.py hint 1     # progressive hints (one more each time)
python3 claude-code-labs/missions.py check 1    # validate; prints the unlock code on pass
python3 claude-code-labs/missions.py selftest   # verify the labs themselves, offline
```

Requirements: macOS, Python 3 standard library only, and the `claude` CLI logged in to any account. No API keys, no npm, no account-specific config.

## Missions

| N | Title | Exam tasks | XP | Min |
|---|---|---|---|---|
| 1 | Who said that? | F3.1 | 150 | 20 |
| 2 | Rules of the road | F3.3 | 150 | 20 |
| 3 | Command and skill | F3.2 | 200 | 25 |
| 4 | Plug in a server | F2.4, F2.1, F2.2 | 350 | 45 |
| 5 | Headless | F3.6 | 250 | 30 |
| 6 | Hook line and sinker | F1.5, P7.2 | 250 | 30 |
| 7 | Plan first | F3.4, F3.5 | 200 | 25 |
| 8 | Lock it down | P7.1, P7.2, P7.3 | 400 | 45 |

The table lives in `missions.json` (the single source of truth, also read by the web app).

## How a mission works

1. `start N` creates `claude-code-labs/sandbox/` and prints the story, goal, steps and the exam tasks it drills.
2. You build the thing, run `claude` inside the sandbox, and save any requested answers in `sandbox/answers/`.
3. `check N` inspects the sandbox (file structure, parsed frontmatter and JSON, real hook and MCP server runs, your saved `claude -p` output) and explains each failure.
4. On pass you get a code like `CC1-XXXXXXXX`. Enter it in the study app.

Starting a different mission archives the current sandbox to `.sandbox-archive/` so nothing is lost. `start N --reset` rebuilds the current mission from scratch.

## Safety

- Everything happens inside the disposable `claude-code-labs/sandbox/` folder. Delete it any time.
- Your `~/.claude` user config is never modified by these scripts. Missions that touch user-level config (`~/.claude/CLAUDE.md`, `~/.claude/skills`, `~/.claude.json` via `claude mcp add --scope user`) describe it and make it optional, with the exact undo command.
- Managed settings (mission 8) are described only. Do not create files under `/Library`.
- Dummy values only: `sandbox/.env` holds a fake token. Never put real secrets or customer data in the sandbox.
- Claude also loads CLAUDE.md files from parent folders of the sandbox, so `/memory` may list extra entries.

## Items to verify against your installed version

The checkers test your files and behaviour, not CLI versions. These details change between releases, so each brief marks them VERIFY: `--json-schema`, `--allowedTools`, `--permission-mode plan` flag spellings (`claude --help`), `claude mcp add` options, permission rule syntax and mode names (`dontAsk`, `auto`), plugin manifest fields and `${CLAUDE_PLUGIN_ROOT}`, the managed-settings path, hook JSON fields, and whether commands and skills are merged in your version.

## Layout

| Path | Purpose |
|---|---|
| `missions.py`, `missions.json` | The CLI and the mission table |
| `templates/base`, `templates/ccN` | Sandbox seeds (fake codebase, stubs, answer templates, skeleton MCP server) |
| `solutions/ccN` | Reference solutions used by `selftest`. Spoilers: do not peek |
| `.progress.json` | Your progress (git-ignored) |
