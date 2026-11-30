"""Lab 06 - The Coordinator (multi-agent research).

Fill in each function marked TODO. Run the tests from this folder:
    python3 -m unittest -v test_lab

A "finding" is a dict:
    {"claim": str, "evidence": str, "source_url": str, "published_date": "YYYY-MM-DD",
     "topic": str}          # statistics also carry "metric" and "value"
"""
import json

from research_runtime import FakeRunner  # noqa: F401  (provided runtime)


# ---------------------------------------------------------------------------
# TODO 1: pass context explicitly
# ---------------------------------------------------------------------------
def build_subagent_prompt(role, question, prior_findings):
    """Build the prompt string for a subagent (for example a synthesis agent).

    A subagent starts with an EMPTY mind. It has no access to the coordinator's
    chat history or to other subagents. Anything it must know has to be inside
    this string.

    Your prompt must contain:
      * the role text and the question
      * EVERY prior finding in full: claim, evidence, source_url and
        published_date (not a vague summary; the source details are what lets
        the final report cite its claims)

    HINT: a simple layout works well:
        "ROLE: ...\nQUESTION: ...\nPRIOR FINDINGS:\n" then one block per finding.
        json.dumps(finding) is an easy way to include all fields.
    """
    # YOUR CODE HERE (delete the next line when you start)
    raise NotImplementedError("TODO: implement this function")


# ---------------------------------------------------------------------------
# TODO 2: parallel dispatch
# ---------------------------------------------------------------------------
def coordinator_turn(topics, question):
    """Build ONE coordinator response that launches one subagent per topic.

    Return an assistant message dict:
        {"role": "assistant", "stop_reason": "tool_use",
         "content": [ <one tool_use block per topic> ]}
    where each block is:
        {"type": "tool_use", "id": "toolu_<n>", "name": "Task",
         "input": {"subagent_type": <topic>, "description": "Research <topic>",
                   "prompt": <built with build_subagent_prompt, no prior findings>}}

    All blocks go in the SAME message. That is how parallel subagents are
    spawned: several Task calls in one response, not one call per turn.
    Ids must be unique (toolu_1, toolu_2, ...).
    """
    # YOUR CODE HERE (delete the next line when you start)
    raise NotImplementedError("TODO: implement this function")


def run_tasks(message, runner):
    """Execute every Task call in `message` and return ONE user message.

    Return {"role": "user", "content": [tool_result blocks]} with one block per
    tool_use, in the same order, each:
        {"type": "tool_result", "tool_use_id": <the tool_use id>,
         "content": json.dumps(<subagent result>), "is_error": <True if result has "error">}

    HINT: runner.run(block["input"]) runs a subagent and returns a dict.
    """
    # YOUR CODE HERE (delete the next line when you start)
    raise NotImplementedError("TODO: implement this function")


# ---------------------------------------------------------------------------
# TODO 3: merge without losing who said what
# ---------------------------------------------------------------------------
def merge_findings(findings):
    """Merge a flat list of findings, preserving claim-to-source mappings.

    Findings that make the SAME claim (compare claim.strip().lower()) become one
    merged entry that keeps EVERY source:
        {"claim": <first spelling seen>,
         "sources": [{"source_url": ..., "published_date": ..., "evidence": ...}, ...]}
    Two findings with the same claim AND the same source_url are exact
    duplicates: keep only one source entry for them.

    Never produce a claim without its sources, and never drop a source:
    summarising findings into a bare list of claims is how attribution gets lost.
    Keep entries in first-seen order.
    """
    # YOUR CODE HERE (delete the next line when you start)
    raise NotImplementedError("TODO: implement this function")


def annotate_conflicts(findings):
    """Compare statistics that measure the same "metric" and annotate differences.

    Only look at findings that have a "metric" and a "value". For each metric
    that has more than one DISTINCT value, return one annotation:
        {"metric": ..., "type": "conflict" | "temporal_difference",
         "values": [{"value": ..., "source_url": ..., "published_date": ...}, ...]}

    Do NOT pick a winner. Keep both values with their attribution.

    The type depends on the dates:
      * all the published_dates are different  -> "temporal_difference"
        (the number moved over time; that is not a contradiction. Sort the
        values oldest first.)
      * otherwise (same date, so both claim to describe the same moment)
        -> "conflict"
    Metrics where every source agrees produce no annotation.
    """
    # YOUR CODE HERE (delete the next line when you start)
    raise NotImplementedError("TODO: implement this function")


# ---------------------------------------------------------------------------
# TODO 4: say what you could not cover
# ---------------------------------------------------------------------------
def coverage_annotations(results_by_topic):
    """List the topics that have NO findings because their subagent failed.

    `results_by_topic` maps topic -> the dict a subagent returned. A failed one
    looks like {"error": {"failure_type", "attempted_query", "partial_results",
    "alternatives"}}; a good one looks like {"findings": [...]}.

    For each failed topic return (in the dict's order):
        {"topic": <topic>, "status": "gap", "failure_type": ..., "attempted_query": ...,
         "partial_results": ..., "alternatives": ...,
         "note": "No coverage for <topic>: <failure_type>"}
    Topics that succeeded are not listed. The final report can then say
    honestly what is missing instead of hiding the failure or pretending the
    topic has no results.
    """
    # YOUR CODE HERE (delete the next line when you start)
    raise NotImplementedError("TODO: implement this function")
