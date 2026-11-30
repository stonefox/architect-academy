#!/usr/bin/env python3
"""Claude Architect Academy - lab runner (Python 3.9, standard library only).

  python3 labs/run.py                 menu of labs
  python3 labs/run.py <num|id>        read a lab
  python3 labs/run.py check <num|id>  run the tests for a lab
  python3 labs/run.py solution <num|id>
  python3 labs/run.py reset <num|id>
  python3 labs/run.py selftest        run every lab against its solution
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
PROGRESS = os.path.join(ROOT, ".progress.json")
MARK = "@@CAA-RESULTS@@"

# ---------------------------------------------------------------------------
# colours
# ---------------------------------------------------------------------------
USE_COLOR = not (os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb")
if "--no-color" in sys.argv:
    USE_COLOR = False
    sys.argv.remove("--no-color")


def c(code, text):
    return "\033[%sm%s\033[0m" % (code, text) if USE_COLOR else text


def bold(t): return c("1", t)
def dim(t): return c("2", t)
def red(t): return c("31", t)
def green(t): return c("32", t)
def yellow(t): return c("33", t)
def blue(t): return c("34", t)
def magenta(t): return c("35", t)
def cyan(t): return c("36", t)


def term_width():
    return max(60, min(shutil.get_terminal_size((100, 24)).columns, 110))


# ---------------------------------------------------------------------------
# unlock code
# ---------------------------------------------------------------------------
def fnv1a32_hex(text):
    h = 0x811c9dc5
    for byte in text.encode("utf-8"):
        h ^= byte
        h = (h * 0x01000193) & 0xffffffff
    return "%08X" % h


def unlock_code(lab_id):
    return lab_id.upper() + "-" + fnv1a32_hex(lab_id + ":claude-architect-academy")


# ---------------------------------------------------------------------------
# labs + progress
# ---------------------------------------------------------------------------
def discover():
    labs = []
    for path in glob.glob(os.path.join(ROOT, "lab*", "lab.json")):
        try:
            with open(path, encoding="utf-8") as fh:
                meta = json.load(fh)
        except (OSError, ValueError) as exc:
            print(red("Skipping %s: %s" % (path, exc)))
            continue
        meta["dir"] = os.path.dirname(path)
        labs.append(meta)
    labs.sort(key=lambda m: m.get("num", 0))
    return labs


def load_progress():
    try:
        with open(PROGRESS, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_progress(progress):
    with open(PROGRESS, "w", encoding="utf-8") as fh:
        json.dump(progress, fh, indent=2, sort_keys=True)


def find_lab(labs, key):
    key = str(key).strip().lower()
    for lab in labs:
        names = {str(lab.get("num")), "%02d" % int(lab.get("num", 0)), lab["id"].lower(),
                 os.path.basename(lab["dir"]).lower()}
        if key in names:
            return lab
    return None


def status_of(lab, progress):
    return progress.get(lab["id"], {}).get("status", "not started")


# ---------------------------------------------------------------------------
# menu
# ---------------------------------------------------------------------------
def cmd_menu(labs):
    progress = load_progress()
    print()
    print(bold(cyan("  Claude Architect Academy  -  Hands-on Labs")))
    print(dim("  Offline Python labs. No API key needed. Edit student.py, run check, collect your code."))
    print()
    if not labs:
        print(yellow("  No labs found (looking for labs/lab*/lab.json)."))
        return 0
    print("  " + bold("%-4s %-22s %-12s %-6s %-5s %s" % ("#", "Lab", "Status", "Mins", "XP", "Guide tasks")))
    print("  " + dim("-" * 76))
    done = 0
    for lab in labs:
        st = status_of(lab, progress)
        if st == "passed":
            done += 1
            st_txt = green("%-12s" % "passed")
        elif st == "in progress":
            st_txt = yellow("%-12s" % "in progress")
        else:
            st_txt = dim("%-12s" % "not started")
        print("  %-4s %-22s %s %-6s %-5s %s" % (
            lab.get("num"), bold(lab.get("title", "?")) + " " * max(0, 22 - len(lab.get("title", "?"))),
            st_txt, lab.get("minutes", "?"), lab.get("xp", "?"), ", ".join(lab.get("tasks", []))))
        print("       " + dim(lab.get("summary", "")))
    print()
    print("  %s of %s labs passed." % (bold(str(done)), len(labs)))
    print()
    print("  " + bold("Commands"))
    print("    python3 labs/run.py 1           read lab 1")
    print("    python3 labs/run.py check 1     test your student.py")
    print("    python3 labs/run.py solution 1  peek at the answer")
    print("    python3 labs/run.py reset 1     start the lab over")
    print()
    return 0


# ---------------------------------------------------------------------------
# markdown-ish rendering
# ---------------------------------------------------------------------------
def strip_md(text):
    text = re.sub(r"`([^`]*)`", r"\1", text)
    return re.sub(r"\*\*([^*]*)\*\*", r"\1", text)


def inline(text, base=None):
    text = re.sub(r"`([^`]*)`", lambda m: green(m.group(1)), text)
    text = re.sub(r"\*\*([^*]*)\*\*", lambda m: bold(m.group(1)), text)
    return text


def render_table(rows, width):
    n = max(len(r) for r in rows)
    rows = [r + [""] * (n - len(r)) for r in rows]
    plain = [[strip_md(cell) for cell in r] for r in rows]
    widths = [max(len(p[i]) for p in plain) for i in range(n)]
    avail = width - 4 - 3 * (n - 1)
    while sum(widths) > avail and max(widths) > 10:
        widths[widths.index(max(widths))] -= 1
    out = []
    for ri, row in enumerate(plain):
        wrapped = [textwrap.wrap(cell, widths[i]) or [""] for i, cell in enumerate(row)]
        height = max(len(w) for w in wrapped)
        for line_no in range(height):
            parts = []
            for i in range(n):
                seg = wrapped[i][line_no] if line_no < len(wrapped[i]) else ""
                pad = " " * (widths[i] - len(seg))
                parts.append((bold(cyan(seg)) if ri == 0 else inline_plain_code(seg)) + pad)
            out.append("  " + dim(" | ").join(parts))
        if ri == 0:
            out.append("  " + dim("-+-".join("-" * w for w in widths)))
    return out


def inline_plain_code(seg):
    return seg


def render_markdown(text):
    width = term_width()
    lines = text.splitlines()
    out = []
    i = 0
    in_code = False
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            in_code = not in_code
            i += 1
            continue
        if in_code:
            out.append("    " + green(line))
            i += 1
            continue
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            rows = []
            for row in block:
                cells = [x.strip() for x in row.strip().strip("|").split("|")]
                if all(re.match(r"^:?-{2,}:?$", x) for x in cells if x):
                    continue
                rows.append(cells)
            out.extend(render_table(rows, width))
            continue
        if line.startswith("# "):
            title = line[2:].strip()
            out.append("")
            out.append(bold(cyan(title)))
            out.append(cyan("=" * min(len(title), width)))
        elif line.startswith("## "):
            out.append("")
            out.append(bold(yellow(strip_md(line[3:].strip()))))
        elif line.startswith("### "):
            out.append(bold(magenta(line[4:].strip())))
        elif re.match(r"^\s*[-*] ", line):
            body = re.sub(r"^\s*[-*] ", "", line)
            wrapped = textwrap.wrap(body, width - 6) or [""]
            for k, seg in enumerate(wrapped):
                out.append(("  " + cyan("*") + " " if k == 0 else "    ") + inline(seg))
        elif line.strip() == "":
            out.append("")
        else:
            for seg in textwrap.wrap(line, width - 2) or [""]:
                out.append("  " + inline(seg))
        i += 1
    return "\n".join(out)


def cmd_read(lab):
    path = os.path.join(lab["dir"], "README.md")
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        print(red("README.md not found for this lab."))
        return 1
    print(render_markdown(text))
    rel = os.path.relpath(os.path.join(lab["dir"], "student.py"), os.getcwd())
    print()
    print(bold("  Next steps"))
    print("    1. Open and edit  " + cyan(rel))
    print("    2. Run            " + cyan("python3 labs/run.py check %s" % lab["num"]))
    print()
    return 0


# ---------------------------------------------------------------------------
# running tests
# ---------------------------------------------------------------------------
HARNESS = r'''
import contextlib, io, json, os, sys, traceback, unittest
sys.path.insert(0, os.getcwd())

class Collect(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.rows = []

    def _row(self, test, status, msg=""):
        doc = test.shortDescription() or ""
        name = getattr(test, "_testMethodName", str(test))
        self.rows.append({"name": name, "doc": doc, "status": status, "msg": msg})

    def addSuccess(self, test):
        super().addSuccess(test)
        self._row(test, "pass")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._row(test, "fail", str(err[1]))

    def addError(self, test, err):
        super().addError(test, err)
        etype, value, tb = err
        where = ""
        for frame in traceback.extract_tb(tb):
            base = os.path.basename(frame.filename)
            if base in ("student.py", "student.orig.py", "solution.py"):
                where = " (%s line %s)" % (base, frame.lineno)
        if issubclass(etype, NotImplementedError):
            msg = "Not written yet. " + str(value)
            kind = "todo"
        elif issubclass(etype, SyntaxError):
            msg = "Python cannot read your file: %s (line %s)" % (value.msg, value.lineno)
            kind = "crash"
        else:
            msg = "Your code crashed with %s: %s%s" % (etype.__name__, value, where)
            kind = "crash"
        self._row(test, kind, msg)

buf = io.StringIO()
result = Collect()
with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
    suite = unittest.defaultTestLoader.loadTestsFromName("test_lab")
    suite.run(result)
sys.stdout.write("@@CAA-RESULTS@@" + json.dumps(result.rows) + "\n")
'''


def run_tests(lab, env_extra=None, timeout=60):
    env = dict(os.environ)
    env.pop("CAA_USE_SOLUTION", None)
    env.pop("CAA_USE_ORIG", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if env_extra:
        env.update(env_extra)
    try:
        proc = subprocess.run([sys.executable, "-c", HARNESS], cwd=lab["dir"], env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              universal_newlines=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "The tests took longer than %ds. Is there a loop in your code that never ends?" % timeout
    out = proc.stdout
    if MARK not in out:
        err = (proc.stderr or out).strip().splitlines()
        return None, "The test runner could not start: " + (err[-1] if err else "unknown error")
    rows = json.loads(out.split(MARK, 1)[1].strip().splitlines()[0])
    return rows, None


def show_rows(rows):
    for row in rows:
        label = (row["doc"] or row["name"]).strip()
        if row["status"] == "pass":
            print("  " + green("PASS") + "  " + label)
        else:
            tag = yellow("TODO") if row["status"] == "todo" else red("FAIL")
            print("  " + tag + "  " + label)
            for seg in textwrap.wrap(row["msg"], term_width() - 12):
                print("        " + dim(seg) if row["status"] == "todo" else "        " + yellow(seg))


def banner(lab):
    code = unlock_code(lab["id"])
    line = "=" * 58
    print()
    print(bold(green("  " + line)))
    print(bold(green("    LAB PASSED!  %s  (+%s XP)" % (lab.get("title", ""), lab.get("xp", 0)))))
    print(bold(green("  " + line)))
    print()
    print("    Your unlock code:   " + bold(magenta(code)))
    print()
    print("    Enter this in the Academy app (Labs tab).")
    print()


def cmd_check(lab):
    print()
    print(bold("  Checking lab %s: %s" % (lab["num"], lab.get("title", ""))))
    print()
    using_solution = os.environ.get("CAA_USE_SOLUTION") == "1"
    rows, err = run_tests(lab, {"CAA_USE_SOLUTION": "1"} if using_solution else None)
    if err:
        print(red("  " + err))
        return 1
    show_rows(rows)
    passed = sum(1 for r in rows if r["status"] == "pass")
    total = len(rows)
    print()
    print("  " + bold("%d / %d tests passing" % (passed, total)))
    ok = total > 0 and passed == total
    if using_solution:
        print(yellow("  (CAA_USE_SOLUTION=1 is set: progress not saved)"))
    else:
        progress = load_progress()
        prev = progress.get(lab["id"], {}).get("status")
        status = "passed" if (ok or prev == "passed") else "in progress"
        progress[lab["id"]] = {"status": status, "passed": passed, "total": total,
                               "updated": datetime.now().isoformat(timespec="seconds")}
        save_progress(progress)
    if ok:
        banner(lab)
        return 0
    if all(r["status"] == "todo" for r in rows if r["status"] != "pass"):
        print(dim("  Start at TODO 1 in student.py. Read the comments in each function."))
    else:
        print(dim("  Fix the first red test, then run check again. Each message says what to look for."))
    print()
    return 1


def confirm(question):
    try:
        answer = input(question + " (y/N) ")
    except EOFError:
        return False
    return answer.strip().lower() in ("y", "yes")


def cmd_solution(lab):
    if not confirm("  Peeking at the solution can spoil the learning. Are you sure?"):
        print("  Good choice. Try the hints in the README first.")
        return 0
    path = os.path.join(lab["dir"], "solution.py")
    try:
        with open(path, encoding="utf-8") as fh:
            print()
            print(dim("  --- %s ---" % os.path.relpath(path, os.getcwd())))
            print(fh.read())
    except OSError:
        print(red("  No solution.py for this lab."))
        return 1
    return 0


def cmd_reset(lab):
    orig = os.path.join(lab["dir"], "student.orig.py")
    if not os.path.exists(orig):
        print(red("  No pristine copy (student.orig.py) found for this lab."))
        return 1
    if not confirm("  This replaces student.py with the original starter. Your work will be lost. Continue?"):
        print("  Nothing changed.")
        return 0
    shutil.copyfile(orig, os.path.join(lab["dir"], "student.py"))
    print(green("  student.py restored from student.orig.py."))
    return 0


def cmd_selftest(labs):
    print()
    print(bold("  Selftest: every lab must pass against solution.py, and the starter must have work to do"))
    print()
    problems = 0
    print("  " + bold("%-4s %-22s %-18s %s" % ("#", "Lab", "Solution", "Starter (student.orig.py)")))
    for lab in labs:
        missing = [f for f in ("README.md", "student.py", "student.orig.py", "solution.py", "test_lab.py")
                   if not os.path.exists(os.path.join(lab["dir"], f))]
        if missing:
            print("  %-4s %-22s %s" % (lab["num"], lab.get("title", ""), red("missing files: " + ", ".join(missing))))
            problems += 1
            continue
        rows, err = run_tests(lab, {"CAA_USE_SOLUTION": "1"})
        if err:
            sol_txt = red("ERROR")
            problems += 1
            detail = err
        else:
            p = sum(1 for r in rows if r["status"] == "pass")
            if rows and p == len(rows):
                sol_txt = green("%d/%d pass" % (p, len(rows)))
                detail = ""
            else:
                sol_txt = red("%d/%d pass" % (p, len(rows)))
                problems += 1
                detail = "; ".join("%s: %s" % (r["name"], r["msg"]) for r in rows if r["status"] != "pass")[:300]
        rows2, err2 = run_tests(lab, {"CAA_USE_ORIG": "1"})
        if err2:
            st_txt = red("ERROR")
            problems += 1
        else:
            failing = sum(1 for r in rows2 if r["status"] != "pass")
            if failing > 0:
                st_txt = green("%d/%d fail (good)" % (failing, len(rows2)))
            else:
                st_txt = red("0 fail: starter already passes!")
                problems += 1
        same = filecmp_same(os.path.join(lab["dir"], "student.py"), os.path.join(lab["dir"], "student.orig.py"))
        note = "" if same else dim("  (student.py has been edited)")
        print("  %-4s %-22s %-27s %s%s" % (lab["num"], lab.get("title", ""), sol_txt, st_txt, note))
        if detail:
            print("       " + red(detail))
    print()
    if problems:
        print(red("  Selftest FAILED: %d problem(s)." % problems))
        return 1
    print(green("  Selftest passed: all %d labs OK." % len(labs)))
    return 0


def filecmp_same(a, b):
    try:
        with open(a, "rb") as fa, open(b, "rb") as fb:
            return fa.read() == fb.read()
    except OSError:
        return False


# ---------------------------------------------------------------------------
def main(argv):
    labs = discover()
    if not argv:
        return cmd_menu(labs)
    cmd = argv[0].lower()
    if cmd in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    if cmd == "selftest":
        return cmd_selftest(labs)
    if cmd in ("check", "solution", "reset"):
        if len(argv) < 2:
            print(red("Usage: python3 labs/run.py %s <lab number or id>" % cmd))
            return 2
        lab = find_lab(labs, argv[1])
        if not lab:
            print(red("No lab matches %r. Run python3 labs/run.py to see the list." % argv[1]))
            return 2
        return {"check": cmd_check, "solution": cmd_solution, "reset": cmd_reset}[cmd](lab)
    lab = find_lab(labs, argv[0])
    if not lab:
        print(red("No lab matches %r. Run python3 labs/run.py to see the list." % argv[0]))
        return 2
    return cmd_read(lab)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
