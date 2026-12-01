# Claude Architect Academy

Adaptive, gamified study for the **Claude Certified Architect - Foundations (CCARF)** exam, built with the **Professional (CCARP)** exam in mind.

| Part | Where | Needs |
|---|---|---|
| Study app (questions, flashcards, boss battles, mock exams, cheat sheets) | `web/` | Any browser. Works on your phone, offline once loaded |
| Python labs (build the agentic loop, hooks, MCP errors, extraction, batches, multi-agent, context, production hardening) | `labs/` | `python3` only (stdlib, Python 3.9+), fully offline |
| Claude Code missions (CLAUDE.md hierarchy, rules, skills, a real MCP server, headless CI, hooks, plan mode, permissions and plugins) | `claude-code-labs/` | `claude` CLI signed in to **any** account |

Nothing is tied to a particular Claude account or API key. The "Ask Claude" button in the app copies a prompt you can paste into any Claude.

## Quick start

| I want to... | Do this |
|---|---|
| Study on the laptop right now | `open web/index.html` (or double-click it) |
| Study on my phone | Deploy once (see [DEPLOY.md](DEPLOY.md)), open the URL on your phone, then Share > **Add to Home Screen** |
| Keep laptop and phone in sync | In the app: **More > Settings and sync**, paste a GitHub token with only the `gist` scope. Same token on each device |
| Do a Python lab | `python3 labs/run.py` (menu), `python3 labs/run.py 1` (read lab 1), edit `labs/lab01_the_loop/student.py`, then `python3 labs/run.py check 1` |
| Do a Claude Code mission | `python3 claude-code-labs/missions.py` (menu), `... start 1`, follow the brief, `... check 1`, `... hint 1` if stuck |
| Claim lab XP | Passing a lab prints an unlock code like `PY1-XXXXXXXX`. Enter it in the app under **Labs** |

## Suggested path

| Week | Focus | Rhythm |
|---|---|---|
| Day 1 | Diagnostic (20 questions). It calibrates both readiness lights | 15 min |
| Weeks 1-2 | Foundations. Adaptive sessions and Quick 5s on the phone; one Python lab or Claude Code mission per evening on the laptop | 20-40 min/day |
| End of week 2 | Half-length Foundations mock. Boss battles on any scenario under 3 stars | |
| Week 3 | Full Foundations mock. Book the exam when the light is green and two mocks score an estimated 720+ | |
| Then | Switch focus to **Pro** (Home > Focus). Lab 08 and missions cc8 cover Pro topics. Repeat the mock cycle | |

## How the app adapts

| Mechanism | Detail |
|---|---|
| Starting guess | Each of the 69 exam tasks starts with a prior: *likely strong* (things you use daily in Claude Code), *partial*, or *likely gap* (raw Messages API, Agent SDK, MCP server design, structured output, batches, and most of Pro). The prior is worth about four answers |
| Evidence wins | Each answer updates mastery; older answers fade. Get "likely strong" topics wrong and they climb up the queue just like gaps |
| Misses come back | A wrong answer returns three questions later in the same session and resets its spaced-repetition box |
| Confidence taps | "guess" on a correct answer earns half credit, so lucky guesses don't inflate readiness |
| Readiness light | Green = predicted 75%+, 70%+ of tasks practised twice, no domain under 60%. Pro readiness includes 20% from Foundations, since Foundations is assumed knowledge |

## Content

| Item | Count |
|---|---|
| Foundations questions (6 scenarios, 30 task statements, every guide bullet tested 2+ times) | 339 |
| Professional questions (7 domains, 39 skills, every named sub-element tested) | 348 |
| Flashcards | 175 |
| Cheat sheets (one per domain) | 12 |
| Deep reading pages (`web/reading/`, linked from More and Cheat sheets) | 1 (Pro hosting, infra and governance) |
| Python labs | 8 |
| Claude Code missions | 8 |

Question types mirror the exam (single and "select TWO/THREE" multi-response), plus ordering and sorting items for drilling. Many questions include an artifact (config, code, trace, log) to reason from, as both exams do.

## Assumptions, gaps and open questions

| Item | Status |
|---|---|
| Foundations questions | Written against the official exam guide's task statements (`content/source/`, local only) |
| Professional questions | The Pro guide lists skills but little product detail. About 70 items rely on general product knowledge (deployment surfaces, Managed Agents, caching prices and TTLs, permission modes, plugins). These show a **verify** tag; check them against current docs or use "Ask Claude" |
| Scaled score | [Assumption] 720 is treated as about 70% correct. Anthropic does not publish the conversion |
| Claude Code missions | Some CLI flags (`--json-schema`, `--permission-mode`), hook payload fields and plugin manifest details are marked verify in the briefs. Run `claude --help` if a flag is rejected |
| Question quality | Generated with AI assistance and machine-checked (schema, answer-length balance), not human-reviewed item by item. Use the **Flag** button on anything that looks wrong |

## Maintaining it

| Task | Command |
|---|---|
| Validate content | `python3 tools/validate.py` |
| Check answer-length balance | `python3 tools/lengthcheck.py` |
| Rebuild the app bundle after editing `content/` | `python3 tools/build.py` |
| Browser smoke test (uses Chrome headless) | `python3 tools/e2e/run.py` |
| Lab self-tests | `python3 labs/run.py selftest` and `python3 claude-code-labs/missions.py selftest` |
| Add questions | Follow `content/AUTHORING.md`, add a JSON file to `content/questions/`, rebuild |
| Switch back to the v1 question bank (before the distractor rewrite) | `python3 tools/build.py --bank v1` (v1 lives in `content/questions-v1/`). Progress carries over because question ids are unchanged |
| Rewrite rules for "best answer" questions | `content/REWRITE.md` |

Folder map: `content/` (source of truth: taxonomy, questions, flashcards, cheat sheets), `web/` (the deployable app; `web/data/bank.js` is generated), `tools/` (build, validate, test), `labs/`, `claude-code-labs/`.
