# Lab 06 - The Coordinator

**Story.** Kiwi Parcel Co wants a freight-options report: rail, trucking and air. As the new architect you run a small research team of subagents. They are forgetful (each starts with a blank mind), one of them keeps timing out, and two sources quote different numbers. The CEO wants a report that shows who said what.

**Concept (guide tasks F1.2, F1.3, F5.6).**

| Idea | What to remember |
|---|---|
| Subagent context | Subagents inherit nothing. Put complete prior findings in the prompt |
| Parallelism | Several `Task` tool calls in ONE coordinator response |
| Provenance | Keep claim-to-source mappings when merging |
| Conflicting numbers | Annotate both values with their sources; do not pick one |
| Dates | Different publication dates are usually change over time, not a contradiction |
| Failures | Report coverage gaps with the structured error, do not hide them |

The runtime (`research_runtime.py`) is provided: fake subagents and a runner that records the prompts they receive.

## Your TODOs (all in `student.py`)

1. `build_subagent_prompt` - include every finding in full.
2. `coordinator_turn` and `run_tasks` - launch all subagents in one turn and return all results in one message.
3. `merge_findings` - same claim from two sources keeps both sources.
4. `annotate_conflicts` - conflict versus temporal difference.
5. `coverage_annotations` - gaps for failed topics.

## Hints

- `json.dumps(finding)` is a quick way to include all fields in a prompt.
- Group by `claim.strip().lower()` so small spelling differences still merge.
- For conflicts, compare the dates: all different means temporal difference.

Run: `python3 -m unittest -v test_lab`

## Why the exam cares

Expect questions where a synthesis step "loses the citations", picks one of two statistics, or a failed subagent silently disappears from the report. The fixes are the ones you build here: structured findings passed explicitly, attribution kept through merges, and honest coverage notes.
