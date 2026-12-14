#!/usr/bin/env python3
"""Validate question / flashcard JSON files against the authoring brief.

Usage:
  python3 tools/validate.py                 # validate everything in content/
  python3 tools/validate.py path/to/file.json
"""
import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAX = json.load(open(os.path.join(ROOT, "content", "taxonomy.json")))

TASKS = {}
for tk, tr in TAX["tracks"].items():
    for d in tr["domains"]:
        for t in d["tasks"]:
            TASKS[t["id"]] = tk
SCEN = {s["id"] for s in TAX["tracks"]["F"]["scenarios"]}
BANNED = ["—"]  # em-dash


def text_fields(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from text_fields(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from text_fields(v)


def check_question(q, errs, warns):
    qid = q.get("id", "<no id>")

    def e(msg):
        errs.append("%s: %s" % (qid, msg))

    for f in ("id", "track", "task", "type", "difficulty", "stem", "explain"):
        if f not in q:
            e("missing field %s" % f)
    task = q.get("task")
    if task not in TASKS:
        e("unknown task %r" % task)
    elif TASKS[task] != q.get("track"):
        e("track %r does not match task %r" % (q.get("track"), task))
    if q.get("id") and task and not str(q["id"]).startswith(task + "-"):
        e("id should start with task id")
    if q.get("track") == "F":
        if q.get("scenario") not in SCEN:
            e("Foundations item needs scenario S1-S6")
    if "decider" in q and not isinstance(q["decider"], str):
        e("decider must be a string")
    if q.get("kind") not in (None, "fact", "judgement"):
        e("kind must be fact or judgement")
    if q.get("difficulty") not in (1, 2, 3):
        e("difficulty must be 1, 2 or 3")
    typ = q.get("type")
    if typ in ("single", "multi"):
        opts = q.get("options") or []
        ans = q.get("answer") or []
        if len(opts) < 3:
            e("needs at least 3 options")
        for i, o in enumerate(opts):
            if not o.get("t") or not o.get("why"):
                e("option %d needs t and why" % i)
        if not ans or any((not isinstance(a, int)) or a < 0 or a >= len(opts) for a in ans):
            e("answer indices invalid")
        if typ == "single" and len(ans) != 1:
            e("single must have exactly one answer")
        if typ == "multi":
            if len(ans) < 2:
                e("multi must have 2+ answers")
            word = {2: "TWO", 3: "THREE", 4: "FOUR"}.get(len(ans), "")
            if word and ("Select " + word) not in q.get("stem", ""):
                warns.append("%s: multi stem should say 'Select %s.'" % (qid, word))
        if opts and ans and typ == "single":
            lens = [len(o.get("t", "")) for o in opts]
            if lens[ans[0]] == max(lens) and max(lens) > 1.5 * sorted(lens)[-2 if len(lens) > 1 else 0]:
                warns.append("%s: correct option is much longer than others (length tell)" % qid)
    elif typ == "order":
        items = q.get("items") or []
        if not (3 <= len(items) <= 7):
            e("order needs 3-7 items")
    elif typ == "bucket":
        b = q.get("buckets") or []
        items = q.get("items") or []
        if not (2 <= len(b) <= 4):
            e("bucket needs 2-4 buckets")
        if not (3 <= len(items) <= 8):
            e("bucket needs 3-8 items")
        for it in items:
            if not isinstance(it.get("b"), int) or it["b"] < 0 or it["b"] >= len(b):
                e("bucket item %r has bad b" % it.get("t"))
            if not it.get("why"):
                e("bucket item %r needs why" % it.get("t"))
    else:
        e("unknown type %r" % typ)
    art = q.get("artifact")
    if art is not None and (not isinstance(art, dict) or "code" not in art):
        e("artifact must be an object with code")
    for s in text_fields(q):
        for bad in BANNED:
            if bad in s:
                e("contains em-dash")
                break


def case_questions(c, errs):
    """Flatten a case file into questions, applying defaults and case-format rules."""
    cid = c.get("id", "<no case id>")
    for f in ("id", "title", "industry", "text", "questions"):
        if f not in c:
            errs.append("%s: case missing %s" % (cid, f))
    if not str(cid).startswith("C"):
        errs.append("%s: case id should start with C" % cid)
    out = []
    for q in c.get("questions", []):
        q = dict(q)
        q.setdefault("track", "P")
        q.setdefault("scenario", None)
        q.setdefault("type", "single")
        qid = q.get("id", "<no id>")
        if q["type"] != "single":
            errs.append("%s: case questions must be single" % qid)
        if len(q.get("options") or []) != 4:
            errs.append("%s: case questions need exactly 4 options" % qid)
        if "**" in q.get("stem", ""):
            errs.append("%s: no bold in case stems" % qid)
        out.append(q)
    if not (4 <= len(out) <= 8):
        errs.append("%s: a case needs 4-8 questions (has %d)" % (cid, len(out)))
    for s in text_fields(c):
        if "\u2014" in s:
            errs.append("%s: contains em-dash" % cid)
            break
    return out


def check_card(c, errs):
    cid = c.get("id", "<no id>")
    for f in ("id", "task", "front", "back"):
        if f not in c:
            errs.append("%s: missing %s" % (cid, f))
    if c.get("task") not in TASKS:
        errs.append("%s: unknown task %r" % (cid, c.get("task")))
    for s in text_fields(c):
        if "—" in s:
            errs.append("%s: contains em-dash" % cid)
            break


def main(paths):
    if not paths:
        qd = os.path.join(ROOT, "content", "questions")
        fd = os.path.join(ROOT, "content", "flashcards")
        paths = [os.path.join(qd, f) for f in sorted(os.listdir(qd)) if f.endswith(".json")]
        paths += [os.path.join(fd, f) for f in sorted(os.listdir(fd)) if f.endswith(".json")]
        cd = os.path.join(ROOT, "content", "cases")
        if os.path.isdir(cd):
            paths += [os.path.join(cd, f) for f in sorted(os.listdir(cd)) if f.endswith(".json")]
    errs, warns = [], []
    ids = Counter()
    per_task = Counter()
    for p in paths:
        try:
            data = json.load(open(p, encoding="utf-8"))
        except Exception as ex:  # noqa
            errs.append("%s: JSON parse error: %s" % (p, ex))
            continue
        is_cards = "flashcards" in p
        if isinstance(data, dict) and "questions" in data:
            ids[data.get("id")] += 1
            data = case_questions(data, errs)
        for item in data:
            ids[item.get("id")] += 1
            per_task[item.get("task")] += 1
            if is_cards:
                check_card(item, errs)
            else:
                check_question(item, errs, warns)
    for i, n in ids.items():
        if n > 1:
            errs.append("duplicate id %s (x%d)" % (i, n))
    for w in warns:
        print("WARN  " + w)
    for x in errs:
        print("ERROR " + x)
    print("\n%d files, %d items, %d errors, %d warnings" % (len(paths), sum(ids.values()), len(errs), len(warns)))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
