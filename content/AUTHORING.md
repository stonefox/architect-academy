# Content authoring brief (for question and flashcard writers)

You are writing study content for **Claude Architect Academy**, a gamified, adaptive study app for two Anthropic certifications:

- **Foundations (CCARF)** - guide text: `content/source/foundations-guide.txt` (read it IN FULL; the knowledge/skills bullets for each task statement are interleaved oddly because of PDF extraction, so read carefully)
- **Professional (CCARP)** - guide text: `content/source/professional-guide.txt` (read IN FULL, especially Section 5 skills and Section 7 sample questions + rationale)
- Task IDs, names and domain IDs: `content/taxonomy.json` - use these IDs exactly.

The learner: a consultant/product owner with a technical BA background. Uses Claude Code daily (CLAUDE.md, skills, hooks, subagents, headless `claude -p`) but has NOT built against the raw Messages API, Agent SDK, MCP servers, JSON-schema tool use, Batches API, evals, or enterprise deployment surfaces. Reads Python okay.

## Output format

Write ONE JSON file (UTF-8, valid JSON, no comments, no trailing commas) at the path you are given. Top level is an array of question objects:

```json
{
  "id": "F2.3-04",
  "track": "F",
  "task": "F2.3",
  "scenario": "S3",
  "type": "single",
  "difficulty": 2,
  "stem": "Question text. May use `inline code`. Use \\n\\n for paragraph breaks.",
  "artifact": {"lang": "json", "title": "agent-config.json", "code": "{\n  \"allowedTools\": [\"Read\"]\n}"},
  "options": [
    {"t": "Option text", "why": "One or two sentences: why this is right or exactly why it is wrong."},
    {"t": "...", "why": "..."},
    {"t": "...", "why": "..."},
    {"t": "...", "why": "..."}
  ],
  "answer": [0],
  "explain": "The core principle in 1-3 sentences - the 'rule to remember'.",
  "pro": "Optional. Foundations only: 1 sentence on how this idea extends at Professional level. Omit if no genuine link.",
  "verify": false,
  "source": "F guide 2.3"
}
```

Field rules:

| Field | Rule |
|---|---|
| `id` | `<task>-<two-digit seq>`, unique. e.g. `F1.1-01`, `P3.8-03` |
| `track` | `"F"` or `"P"` |
| `task` | exact task id from taxonomy.json |
| `scenario` | Foundations: REQUIRED, one of `S1`-`S6` (best fit; the exam frames every item in one of these six scenarios, so write the stem inside that scenario's world). Professional: `null` (each stem carries its own business context) |
| `type` | `"single"` (exactly one correct), `"multi"` (stem MUST say "Select TWO." or "Select THREE."; `answer` lists all correct indices), `"order"`, or `"bucket"` (formats below) |
| `difficulty` | 1 recall/recognition, 2 apply in scenario, 3 diagnose/tradeoff (exam-hard). Aim for mix ~20% / 45% / 35% |
| `artifact` | Optional. Use for config files, code, logs, traces, tool definitions, system prompts, eval results. Exam (especially Pro) asks you to reason from artifacts - use them in at least 30% of items. Keep under 25 lines. |
| `options` | 4 options for single (occasionally 5), 5 options for multi. Every option has a `why`. |
| `verify` | `true` when the fact goes beyond what the guide text states and relies on your general knowledge of Anthropic products that may have changed (e.g. exact flag names, Managed Agents specifics, Foundry/Bedrock feature details, permission-mode names beyond those listed). Be honest. |
| `source` | e.g. `"F guide 1.4"`, `"F guide sample Q3"`, `"P guide P5.4 + sample 3"`, or `"General knowledge"` |

`order` type (put steps in sequence):
```json
{"type": "order", "stem": "Put the agentic loop steps in order.", "items": ["first", "second", "third", "fourth"], "explain": "...", ...}
```
`items` are listed in the CORRECT order (app shuffles). 4-6 items. No `options`/`answer`.

`bucket` type (sort items into categories):
```json
{"type": "bucket", "stem": "Where does each belong?", "buckets": ["Project .claude/commands/", "~/.claude/commands/"], "items": [{"t": "Team /review command", "b": 0, "why": "..."}, {"t": "...", "b": 1, "why": "..."}], "explain": "...", ...}
```
2-4 buckets, 4-7 items, each item has `b` (bucket index) and `why`.

Use `order`/`bucket` for ~10-15% of items, where they genuinely fit (loop sequence, file locations, error categories, transient vs validation vs business vs permission, retryable vs not, batch vs sync, which tier, gate vs no gate).

## Quality bar (this matters most)

1. **Exam style.** Mirror the sample questions: a realistic production situation, an observed symptom or constraint, "what is the MOST effective / first step / root cause". Test judgement, not trivia.
2. **Distractors must be plausible** and drawn from the real failure modes the guides name: prompt instruction where programmatic enforcement is needed; over-engineering (classifier, routing layer, fine-tuning) when a description/prompt fix is the proportionate first step; self-reported confidence or sentiment as escalation trigger; bigger model/context window as a fix for attention dilution; generic error messages; silently returning empty success; terminating the whole workflow; batch API for blocking work; retry when the data is absent from the source; same-session self-review; ZDR as a residency fix; "no trade-off required"; non-existent flags/config (`CLAUDE_HEADLESS`, `--batch`, `.claude/config.json`).
3. **No length tell.** Correct answer must NOT be systematically the longest or most hedged. Keep options similar length. Do not always put the correct answer first; vary `answer` index (app also shuffles, but vary anyway).
4. **No "all of the above"/"none of the above".**
5. **Every `why` teaches something.** For wrong options say exactly what misconception it represents.
6. **Accuracy over volume.** Ground Foundations items in the guide's stated knowledge/skills. If unsure about a product fact, either don't test it or set `verify: true`.
7. **Cover every task assigned to you**, spread across the knowledge AND skills bullets, not just one angle repeated.
8. **Writing style:** never use em-dashes (use " - " or rewrite). Avoid the "it's not X, it's Y" construction. NZ/UK spelling is fine. Plain, precise language.
9. Do NOT copy the guide's sample questions verbatim; you may write new items on the same principles.

## When done

Validate your JSON parses: `python3 -c "import json;d=json.load(open('<your file>'));print(len(d))"`. Then run `python3 tools/validate.py <your file>` from the repo root if it exists, and fix any errors it reports. Report back: file path, item count per task, and any items you marked `verify: true` with why.
