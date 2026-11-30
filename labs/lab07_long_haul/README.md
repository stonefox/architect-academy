# Lab 07 - Long Haul

**Story.** A Kiwi Parcel Co customer has been chatting with support for two hours about three late orders. Early on the agent knew the order total was 129.95 and the refund deadline was 1 December. After a few summaries it only remembers "some number". You will rebuild the context so the facts stay exact.

**Concept (guide tasks F5.1, F5.4).**

| Idea | What to remember |
|---|---|
| Summaries lose precision | Amounts, dates and customer expectations blur |
| Case facts block | Extract transactional facts into a block that sits OUTSIDE the summarised history |
| Trim tool output | 40 fields in, 5 relevant fields kept |
| Position effects | Put facts and key findings at the START, with clear headers |
| Surviving resets | Scratchpad files for findings; a manifest so a coordinator can resume after a crash |

`fakes.py` is provided: a 40-field order generator and a lazy summariser that deletes numbers.

## Your TODOs (all in `student.py`)

1. `extract_case_facts` - merge facts from order lookups.
2. `trim_tool_output` - keep only the needed fields.
3. `build_prompt` - facts, key findings, summary, recent turns, in that order with headers.
4. `append_finding` and `read_findings` - the scratchpad.
5. `export_agent_state`, `write_manifest`, `resume_from_manifest` - crash recovery.

## Hints

- Work on a copy of `existing` so you never change the caller's data.
- `os.path.exists` tells you whether a file is there yet.
- The manifest lists agents; resume reads each listed file and reports the missing ones.

Run: `python3 -m unittest -v test_lab`

## Why the exam cares

Questions describe an agent that "forgets the refund amount after a long chat" or wastes tokens on verbose lookups. The answer is a persistent facts block, trimmed tool results, and findings placed at the start, plus file-based state for resets and crashes.
