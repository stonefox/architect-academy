#!/usr/bin/env python3
"""Report answer-length tells: how often the correct option is the longest.

Usage: python3 tools/lengthcheck.py [file.json ...]   (default: all question files)
Target per file: correct option is the longest in at most 40% of single items, the shortest in at most 40%,
and never more than 1.2x the length of the longest distractor.
For multi items: average correct-option length should not exceed average distractor length by more than 15%.
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check(path, verbose):
    qs = json.load(open(path, encoding="utf-8"))
    if isinstance(qs, dict):
        qs = [dict(q, type=q.get("type", "single")) for q in qs["questions"]]
    singles = [q for q in qs if q["type"] == "single"]
    longest, over, shortest = [], [], []
    for q in singles:
        a = q["answer"][0]
        L = [len(o["t"]) for o in q["options"]]
        dmax = max(l for i, l in enumerate(L) if i != a)
        if L[a] == max(L):
            longest.append(q["id"])
        if L[a] == min(L):
            shortest.append(q["id"])
        if L[a] > 1.2 * dmax:
            over.append(q["id"])
    multi_bad = []
    for q in qs:
        if q["type"] != "multi":
            continue
        c = [len(q["options"][i]["t"]) for i in q["answer"]]
        d = [len(o["t"]) for i, o in enumerate(q["options"]) if i not in q["answer"]]
        if d and sum(c) / len(c) > 1.15 * sum(d) / len(d):
            multi_bad.append(q["id"])
    pct = 100.0 * len(longest) / max(1, len(singles))
    spct = 100.0 * len(shortest) / max(1, len(singles))
    ok = pct <= 40 and spct <= 40 and not over and not multi_bad
    print("%-28s singles=%3d correct-longest=%5.1f%%  correct-shortest=%5.1f%%  >1.2x=%d  multi-tell=%d  %s" % (
        os.path.basename(path), len(singles), pct, spct, len(over), len(multi_bad), "OK" if ok else "FIX"))
    if verbose:
        if over:
            print("   >1.2x:", ", ".join(over))
        if multi_bad:
            print("   multi:", ", ".join(multi_bad))
        print("   correct-longest:", ", ".join(longest))
        print("   correct-shortest:", ", ".join(shortest))
    return ok


def main(args):
    verbose = "-v" in args
    files = [a for a in args if a != "-v"] or sorted(glob.glob(os.path.join(ROOT, "content", "questions", "*.json")))
    ok = all([check(f, verbose) for f in files])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
