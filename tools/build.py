#!/usr/bin/env python3
"""Bundle content/ into web/data/bank.js for the static app.

Usage: python3 tools/build.py
Runs the validator first; refuses to build if there are errors.
"""
import glob
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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
    for p in sorted(glob.glob(os.path.join(ROOT, "content", "questions", "*.json"))):
        try:
            questions += load(p)
        except Exception as ex:  # noqa
            print("skip %s: %s" % (p, ex))
    for p in sorted(glob.glob(os.path.join(ROOT, "content", "flashcards", "*.json"))):
        try:
            cards += load(p)
        except Exception as ex:  # noqa
            print("skip %s: %s" % (p, ex))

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
        by_track[q.get("track")] = by_track.get(q.get("track"), 0) + 1
    print("\nBuilt %s (%d KB): questions %s, cards %d, sheets %d, labs %d, version %s" % (
        os.path.relpath(out, ROOT), os.path.getsize(out) // 1024, by_track, len(cards), len(sheets), len(labs), version))
    return 0


if __name__ == "__main__":
    sys.exit(main())
