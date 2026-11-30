"""Lab 07 - Long Haul (context management for a long support session).

Fill in each function marked TODO. Run the tests from this folder:
    python3 -m unittest -v test_lab
"""
import json
import os

from fakes import make_order, naive_summarise  # noqa: F401  (provided)

# The only order fields that matter for a return decision.
RETURN_FIELDS = ("order_id", "status", "total", "order_date", "return_eligible_until")
# The transactional facts we never let a summary touch.
FACT_FIELDS = ("total", "order_date", "status")


# ---------------------------------------------------------------------------
# TODO 1: pull transactional facts out of tool results
# ---------------------------------------------------------------------------
def extract_case_facts(tool_results, existing=None):
    """Build the persistent "case facts" dict from order lookups.

    `tool_results` is a list of order records (dicts that have "order_id").
    Return {order_id: {"total": ..., "order_date": ..., "status": ...}}.

    * Start from a COPY of `existing` (it may be None). Do not modify the
      caller's dict.
    * If an order appears again later (for example its status changed from
      "shipped" to "delivered"), the newer record wins.
    * Ignore every field not in FACT_FIELDS.
    """
    facts = {oid: dict(vals) for oid, vals in (existing or {}).items()}
    for rec in tool_results:
        facts[rec["order_id"]] = {k: rec[k] for k in FACT_FIELDS}
    return facts


# ---------------------------------------------------------------------------
# TODO 2: trim the fat tool output
# ---------------------------------------------------------------------------
def trim_tool_output(record, keep_fields=RETURN_FIELDS):
    """Return a new dict with only the keep_fields that exist in `record`.

    A 40-field order record becomes 5 fields BEFORE it enters the conversation.
    Every extra field costs tokens on every later turn, and buries the
    useful ones.
    """
    return {k: record[k] for k in keep_fields if k in record}


# ---------------------------------------------------------------------------
# TODO 3: lay out the prompt
# ---------------------------------------------------------------------------
def build_prompt(case_facts, key_findings, history_summary, recent_turns):
    """Assemble the text the model sees, in this order:

        ## CASE FACTS            <- one line per order: id, total, date, status
        ## KEY FINDINGS          <- key_findings (a list of strings), one per line
        ## EARLIER CONVERSATION (SUMMARY)   <- history_summary
        ## RECENT TURNS          <- recent_turns (a list of strings), one per line

    Why this order: models read the start and the end of a long input most
    reliably ("lost in the middle"), so the facts that must not be wrong go
    FIRST. The facts sit OUTSIDE the summary, so summarising can never
    corrupt them. Clear headers help the model find each part.

    HINT: build a list of lines and "\\n".join it. An order line could look like
        "- order A100: total 129.95, date 2026-11-02, status shipped"
    """
    lines = ["## CASE FACTS"]
    for oid, f in case_facts.items():
        lines.append("- order %s: total %s, date %s, status %s" % (oid, f["total"], f["order_date"], f["status"]))
    lines.append("")
    lines.append("## KEY FINDINGS")
    lines.extend("- " + k for k in key_findings)
    lines.append("")
    lines.append("## EARLIER CONVERSATION (SUMMARY)")
    lines.append(history_summary)
    lines.append("")
    lines.append("## RECENT TURNS")
    lines.extend(recent_turns)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# TODO 4: scratchpad that survives a context reset
# ---------------------------------------------------------------------------
def append_finding(path, finding):
    """Append one finding (a string) to the scratchpad file at `path`.

    Store it as a JSON list of strings. If the file does not exist yet, create
    it. Earlier findings must be kept. After a context reset the agent has no
    memory, but the file still has everything it learned.
    """
    items = read_findings(path)
    items.append(finding)
    with open(path, "w") as fh:
        json.dump(items, fh)


def read_findings(path):
    """Return the list of findings from the scratchpad, or [] if no file yet."""
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return json.load(fh)


# ---------------------------------------------------------------------------
# TODO 5: manifest for crash recovery
# ---------------------------------------------------------------------------
def export_agent_state(state_dir, agent_name, state):
    """Save one agent's state (a dict) to <state_dir>/<agent_name>.json.

    Create state_dir if needed. Each agent writes to a KNOWN path so the
    coordinator can find it after a crash.
    """
    os.makedirs(state_dir, exist_ok=True)
    with open(os.path.join(state_dir, agent_name + ".json"), "w") as fh:
        json.dump(state, fh)


def write_manifest(state_dir, agent_names):
    """Write <state_dir>/manifest.json: {"agents": {name: "<name>.json", ...}}.

    The manifest is the coordinator's table of contents: which agents exist
    and where each one's state lives.
    """
    os.makedirs(state_dir, exist_ok=True)
    manifest = {"agents": {name: name + ".json" for name in agent_names}}
    with open(os.path.join(state_dir, "manifest.json"), "w") as fh:
        json.dump(manifest, fh)


def resume_from_manifest(state_dir):
    """Load the manifest, then each agent's state file.

    Return {"states": {agent_name: state_dict}, "missing": [agent_names whose
    state file does not exist]}. An agent that crashed before exporting is
    "missing": report it so the coordinator can re-run just that agent
    instead of starting everything again.
    """
    with open(os.path.join(state_dir, "manifest.json")) as fh:
        manifest = json.load(fh)
    states, missing = {}, []
    for name, fname in manifest["agents"].items():
        p = os.path.join(state_dir, fname)
        if os.path.exists(p):
            with open(p) as fh:
                states[name] = json.load(fh)
        else:
            missing.append(name)
    return {"states": states, "missing": missing}
