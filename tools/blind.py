#!/usr/bin/env python3
"""Blind review: strip answers so an independent reviewer can answer questions cold, then score.

  python3 tools/blind.py make  content/questions/f1.json  > review/f1.blind.json
  python3 tools/blind.py score content/questions/f1.json review/f1.answers.json

answers file format: [{"id": "F1.1-01", "pick": ["B"], "ambiguous": false, "note": "..."}]
Letters refer to the blind file's option order (which is shuffled deterministically by id).
Only single and multi items are reviewed.
"""
import hashlib
import json
import random
import sys

L = "ABCDEFG"


def order(q):
    idx = list(range(len(q["options"])))
    random.Random(int(hashlib.md5(q["id"].encode()).hexdigest(), 16)).shuffle(idx)
    return idx


def make(path):
    out = []
    for q in json.load(open(path, encoding="utf-8")):
        if q["type"] not in ("single", "multi"):
            continue
        o = order(q)
        item = {"id": q["id"], "type": q["type"], "select": len(q["answer"]), "stem": q["stem"],
                "options": ["%s. %s" % (L[k], q["options"][i]["t"]) for k, i in enumerate(o)]}
        if q.get("artifact"):
            item["artifact"] = q["artifact"]
        out.append(item)
    json.dump(out, sys.stdout, indent=1, ensure_ascii=False)


def score(path, ans_path):
    qs = {q["id"]: q for q in json.load(open(path, encoding="utf-8"))}
    ans = json.load(open(ans_path, encoding="utf-8"))
    n = agree = 0
    problems = []
    for a in ans:
        q = qs.get(a["id"])
        if not q:
            continue
        o = order(q)
        key = sorted(L[o.index(i)] for i in q["answer"])
        pick = sorted(a.get("pick") or [])
        n += 1
        ok = pick == key
        agree += ok
        if not ok or a.get("ambiguous"):
            problems.append({"id": a["id"], "key": key, "reviewer": pick, "ambiguous": bool(a.get("ambiguous")), "note": a.get("note", "")})
    print("%s: reviewer agreed with key on %d/%d" % (path, agree, n))
    for p in problems:
        print("  %-10s key=%s reviewer=%s%s  %s" % (p["id"], ",".join(p["key"]), ",".join(p["reviewer"]),
                                                  " AMBIGUOUS" if p["ambiguous"] else "", p["note"]))


if __name__ == "__main__":
    if sys.argv[1] == "make":
        make(sys.argv[2])
    else:
        score(sys.argv[2], sys.argv[3])
