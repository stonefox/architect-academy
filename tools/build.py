#!/usr/bin/env python3
"""Bundle content/ into web/data/bank.js for the static app.

Usage: python3 tools/build.py            (current bank: content/questions/)
       python3 tools/build.py --bank v1  (backup bank: content/questions-v1/, before the distractor rewrite)
Runs the validator first; refuses to build if there are errors.
"""
import glob
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


FACT_TERMS = (r"stop_reason|end_turn|tool_use|tool_result|tool_choice|allowedTools|AgentDefinition|\bTask\b|fork_session|--resume|"
              r"PostToolUse|PreToolUse|isError|\.mcp\.json|claude\.json|CLAUDE\.md|\.claude/|SKILL\.md|context: fork|allowed-tools|"
              r"argument-hint|paths:|/memory|/compact|Explore|plan mode|\s-p\b|--print|--output-format|--json-schema|Batches|custom_id|"
              r"cache_control|Bedrock|Vertex|Foundry|Managed Agents|Haiku|Sonnet|Opus|acceptEdits|dontAsk|bypassPermissions|plugin|"
              r"marketplace|managed settings|MCP resource|\bGrep\b|\bGlob\b|\bEdit\b|memory tool|context editing|compaction|extended thinking|"
              r"max_tokens|input_schema|Skills?\b")


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main():
    rc = subprocess.call([sys.executable, os.path.join(ROOT, "tools", "validate.py")])
    if rc != 0 and "--force" not in sys.argv:
        print("\nValidation failed. Fix errors (or pass --force to skip invalid files).")
        return 1

    taxonomy = load(os.path.join(ROOT, "content", "taxonomy.json"))
    questions, cards = [], []
    qdir = "questions"
    if "--bank" in sys.argv:
        qdir = "questions-" + sys.argv[sys.argv.index("--bank") + 1]
        print("Using question bank: content/%s" % qdir)
    for p in sorted(glob.glob(os.path.join(ROOT, "content", qdir, "*.json"))):
        try:
            questions += load(p)
        except Exception as ex:  # noqa
            print("skip %s: %s" % (p, ex))
    # Case-study bank: each file is one case with its questions embedded.
    cases = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "content", "cases", "*.json"))):
        try:
            c = load(p)
        except Exception as ex:  # noqa
            print("skip %s: %s" % (p, ex))
            continue
        cases[c["id"]] = {k: c[k] for k in ("id", "title", "industry", "text")}
        for q in c["questions"]:
            q["case"] = c["id"]
            q.setdefault("track", "P")
            q.setdefault("scenario", None)
            q.setdefault("type", "single")
            questions.append(q)
    for p in sorted(glob.glob(os.path.join(ROOT, "content", "flashcards", "*.json"))):
        try:
            cards += load(p)
        except Exception as ex:  # noqa
            print("skip %s: %s" % (p, ex))

    # Tag each question as a product "fact" item or a "judgement" item.
    # Authored items carry an explicit kind; older items are classified by whether the
    # keyed answer itself names a Claude-specific feature, flag, file or API field.
    import re
    fact_re = re.compile(FACT_TERMS)
    for q in questions:
        if q.get("kind") in ("fact", "judgement"):
            continue
        if q["type"] in ("single", "multi"):
            txt = " ".join(q["options"][i]["t"] for i in q["answer"])
        elif q["type"] == "bucket":
            txt = " ".join(q["buckets"]) + " " + " ".join(i["t"] for i in q["items"])
        else:
            txt = " ".join(q["items"])
        q["kind"] = "fact" if fact_re.search(txt) else "judgement"

    sheets = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "content", "cheatsheets", "*.md"))):
        sheets[os.path.splitext(os.path.basename(p))[0]] = open(p, encoding="utf-8").read()

    labs = []
    for p in sorted(glob.glob(os.path.join(ROOT, "labs", "lab*", "lab.json"))):
        try:
            m = load(p)
            m["kind"] = "py"
            m.setdefault("track", "F")
            m["folder"] = os.path.basename(os.path.dirname(p))
            labs.append(m)
        except Exception as ex:  # noqa
            print("skip %s: %s" % (p, ex))
    mj = os.path.join(ROOT, "claude-code-labs", "missions.json")
    if os.path.exists(mj):
        for m in load(mj):
            m["kind"] = "cc"
            m.setdefault("track", "F")
            labs.append(m)

    version = time.strftime("%Y%m%d%H%M%S")
    data = {
        "version": version,
        "taxonomy": taxonomy,
        "questions": questions,
        "cases": cases,
        "cards": cards,
        "sheets": sheets,
        "labs": labs,
    }
    out = os.path.join(ROOT, "web", "data", "bank.js")
    with open(out, "w", encoding="utf-8") as f:
        f.write("window.CAA_DATA=")
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    # bump service worker cache version so phones pick up new content
    sw = os.path.join(ROOT, "web", "sw.js")
    if os.path.exists(sw):
        src = open(sw, encoding="utf-8").read()
        import re
        src = re.sub(r"const VERSION = '[^']*';", "const VERSION = '%s';" % version, src)
        open(sw, "w", encoding="utf-8").write(src)

    by_track = {}
    for q in questions:
        key = "%s-%s" % (q.get("track"), q.get("kind"))
        by_track[key] = by_track.get(key, 0) + 1
    print("\nBuilt %s (%d KB): questions %s, cases %d, cards %d, sheets %d, labs %d, version %s" % (
        os.path.relpath(out, ROOT), os.path.getsize(out) // 1024, by_track, len(cases), len(cards), len(sheets), len(labs), version))
    return 0


if __name__ == "__main__":
    sys.exit(main())
