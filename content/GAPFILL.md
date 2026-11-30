# Gap-fill brief (new questions for under-tested guide points)

A coverage audit mapped every exam-guide point to the questions that test it. Your target file `content/review/targets-<group>.json` lists points with 0 or 1 questions; `need` says how many NEW questions to write for each point.

## Rules

1. Read `content/AUTHORING.md` (schema) and `content/REWRITE.md` (quality bar). Every new item must meet the v2 standard from the start: the deciding fact is in the stem, there are at least two defensible-but-loses distractors, no giveaways, and every item has a `decider` (see REWRITE.md rules 1-8).
2. Read the relevant guide text in full (`content/source/foundations-guide.txt` or `professional-guide.txt`) and look at 3-4 existing items for your domains in `content/questions/` for style. Do not duplicate an existing question's scenario. Write a different situation that tests the same point from a new angle.
3. Each new question must genuinely test its target point: it cannot be answered without that knowledge or skill.
4. `task`: use the target's task. If the target task is `FAppendix` or `PROD`, assign the most relevant real task id from `content/taxonomy.json`.
5. IDs: `<task>-81`, `<task>-82` and so on. Check `content/questions/*.json` for any existing id with that task and number 81 or higher, and start above it.
6. Foundations items need `scenario` S1-S6. Pro items have `scenario: null`.
7. Set `kind`: `"fact"` if answering needs specific Claude, Claude Code, Agent SDK or MCP product knowledge, otherwise `"judgement"`. Aim for about 40% fact items in Foundations groups where the points allow it.
8. Mix: mostly single, about 15% multi ("Select TWO."), a few bucket or order where natural. Difficulty mostly 2-3. Use artifacts in at least 30% of items.
9. Accuracy first. For any product claim beyond the guide text, set `verify: true` and be sure it is currently true. Do not invent product behaviour.
10. Write your JSON array to `content/questions/<group>.json` (`indent=1`, `ensure_ascii=False`). Then run `python3 tools/validate.py` (0 errors) and `python3 tools/lengthcheck.py content/questions/<group>.json` (must say OK: correct option is not usually the longest or the shortest).
11. Report: the count per target point, ids, and any verify items.
