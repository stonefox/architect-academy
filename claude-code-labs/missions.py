#!/usr/bin/env python3
"""Claude Code missions: hands-on labs for the Claude Certified Architect exams.

Usage:
  python3 claude-code-labs/missions.py              list missions and status
  python3 claude-code-labs/missions.py start N      create/refresh the sandbox and show the brief
  python3 claude-code-labs/missions.py start N --reset   wipe the sandbox first
  python3 claude-code-labs/missions.py check N      validate your work, print unlock code on pass
  python3 claude-code-labs/missions.py hint N       next progressive hint
  python3 claude-code-labs/missions.py selftest     verify the labs themselves (offline)

Python 3.9 standard library only. Everything happens in claude-code-labs/sandbox/.
"""
import fnmatch  # noqa: F401  (glob matching below builds on the same idea, with ** support)
import datetime
import json
import os
import re
import select
import shutil
import stat
import subprocess
import sys
import tempfile
import time

LABS = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(LABS, "sandbox")
PROGRESS_FILE = os.path.join(LABS, ".progress.json")
ARCHIVE = os.path.join(LABS, ".sandbox-archive")
TEMPLATES = os.path.join(LABS, "templates")
SOLUTIONS = os.path.join(LABS, "solutions")

SALT = ":claude-architect-academy"

with open(os.path.join(LABS, "missions.json"), encoding="utf-8") as _f:
    MISSIONS = json.load(_f)  # the MISSIONS table: id, num, title, tasks, xp, minutes, summary, track

TASK_NAMES = {
    "F1.5": "Apply hooks for tool call interception and data normalization",
    "F2.1": "Design effective tool interfaces with clear descriptions and boundaries",
    "F2.2": "Implement structured error responses for MCP tools",
    "F2.4": "Integrate MCP servers into Claude Code and agent workflows",
    "F3.1": "Configure CLAUDE.md files with hierarchy, scoping and modular organisation",
    "F3.2": "Create and configure custom slash commands and skills",
    "F3.3": "Apply path-specific rules for conditional convention loading",
    "F3.4": "Determine when to use plan mode vs direct execution",
    "F3.5": "Apply iterative refinement techniques",
    "F3.6": "Integrate Claude Code into CI/CD pipelines",
    "P7.1": "Package and distribute Claude Code workflows (plugins, managed settings)",
    "P7.2": "Configure permission modes, hooks and headless operation within guardrails",
    "P7.3": "Accountability for AI-generated code",
}


# --------------------------------------------------------------------------- unlock code

def fnv1a32(data):
    h = 0x811C9DC5
    for b in data:
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def unlock_code(mid):
    return mid.upper() + "-" + format(fnv1a32((mid + SALT).encode("utf-8")), "08X")


# --------------------------------------------------------------------------- progress

def load_progress():
    try:
        with open(PROGRESS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data.setdefault("missions", {})
            return data
    except (OSError, ValueError):
        pass
    return {"current": None, "missions": {}}


def save_progress(data):
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


# --------------------------------------------------------------------------- helpers

def sb(*parts):
    return os.path.join(SANDBOX, *parts)


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def read_json(path):
    text = read_text(path)
    if text is None:
        return None, "missing"
    try:
        return json.loads(text), None
    except ValueError as exc:
        return None, "invalid JSON (%s)" % exc


def copy_tree(src, dst, overwrite):
    for root, _dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        target = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(target, exist_ok=True)
        for name in files:
            s, d = os.path.join(root, name), os.path.join(target, name)
            if overwrite or not os.path.exists(d):
                shutil.copy2(s, d)


def sandbox_files():
    """Relative posix paths of project files (ignores .claude, answers, tool folders)."""
    out = []
    for root, dirs, files in os.walk(SANDBOX):
        dirs[:] = [d for d in dirs if d not in (".claude", "answers", ".git", "node_modules", "__pycache__", "mcp", "tasks", "plugin")]
        for name in files:
            full = os.path.join(root, name)
            out.append(os.path.relpath(full, SANDBOX).replace(os.sep, "/"))
    return sorted(out)


# --------------------------------------------------------------------------- tiny YAML frontmatter parser

def _split_inline(text):
    items, cur, quote = [], "", None
    for ch in text:
        if quote:
            if ch == quote:
                quote = None
            else:
                cur += ch
        elif ch in "\"'":
            quote = ch
        elif ch == ",":
            items.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip() or items:
        items.append(cur.strip())
    return [i for i in items if i != ""]


def _scalar(text):
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    low = text.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    return text


def parse_frontmatter(text):
    """Return (meta dict, body). meta is None when there is no valid frontmatter block.

    Supports: key: value, key: [a, "b"], and block lists ("key:" followed by "  - item").
    """
    if text is None:
        return None, ""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return None, text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return None, text
    meta, key = {}, None
    for raw in lines[1:end]:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = re.match(r"^\s+-\s*(.*)$", raw)
        if m and key is not None:
            if not isinstance(meta.get(key), list):
                meta[key] = []
            meta[key].append(_scalar(m.group(1)))
            continue
        m = re.match(r"^([A-Za-z0-9_.-]+)\s*:\s*(.*)$", raw)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if val == "":
            meta[key] = ""
        elif val.startswith("[") and val.endswith("]"):
            meta[key] = _split_inline(val[1:-1])
        else:
            meta[key] = _scalar(val)
    return meta, "\n".join(lines[end + 1:])


def as_list(value):
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(v) for v in value]
    return _split_commas(str(value))


def _split_commas(text):
    items, cur, depth = [], "", 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            items.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        items.append(cur.strip())
    return items


# --------------------------------------------------------------------------- glob matching with **

def _expand_braces(pattern):
    m = re.search(r"\{([^{}]*)\}", pattern)
    if not m:
        return [pattern]
    out = []
    for alt in m.group(1).split(","):
        out.extend(_expand_braces(pattern[:m.start()] + alt + pattern[m.end():]))
    return out


def _glob_to_regex(pat):
    i, out = 0, ""
    while i < len(pat):
        c = pat[i]
        if pat.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif pat.startswith("**", i):
            out += ".*"
            i += 2
        elif c == "*":
            out += "[^/]*"
            i += 1
        elif c == "?":
            out += "[^/]"
            i += 1
        elif c == "[":
            j = pat.find("]", i + 1)
            if j == -1:
                out += re.escape(c)
                i += 1
            else:
                out += "[" + pat[i + 1:j].replace("\\", "\\\\") + "]"
                i = j + 1
        else:
            out += re.escape(c)
            i += 1
    return re.compile("^" + out + "$")


def glob_match(pattern, relpath):
    """Does a gitignore-style glob (supports **, *, ?, [..], {a,b}) match this relative posix path?"""
    pattern = pattern.lstrip("./") if pattern.startswith("./") else pattern
    return any(_glob_to_regex(p).match(relpath) for p in _expand_braces(pattern))


# --------------------------------------------------------------------------- answer files

def parse_answers(path):
    """Parse 'key: value' lines (continuation lines append). Returns dict or None if file missing."""
    text = read_text(path)
    if text is None:
        return None
    out, key = {}, None
    for line in text.splitlines():
        if line.lstrip().startswith("#") or not line.strip():
            continue
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if m and (key is None or not line.startswith(" ")):
            key = m.group(1).lower()
            out[key] = m.group(2).strip()
        elif key:
            out[key] = (out[key] + " " + line.strip()).strip()
    return out


# --------------------------------------------------------------------------- check report

class Report:
    def __init__(self):
        self.items = []

    def ok(self, msg):
        self.items.append(("ok", msg, ""))

    def fail(self, msg, teach=""):
        self.items.append(("fail", msg, teach))

    def note(self, msg):
        self.items.append(("note", msg, ""))

    def expect(self, cond, msg, teach=""):
        (self.ok(msg) if cond else self.fail(msg, teach))
        return bool(cond)

    @property
    def passed(self):
        return not any(k == "fail" for k, _, _ in self.items)

    def print(self):
        for kind, msg, teach in self.items:
            tag = {"ok": "[ ok ]", "fail": "[FAIL]", "note": "[note]"}[kind]
            print("  %s %s" % (tag, msg))
            if teach:
                for ln in teach.splitlines():
                    print("         %s" % ln)


def has_text(val, minimum=1):
    return isinstance(val, str) and len(val.strip()) >= minimum


# =========================================================================== CHECKS

def check_cc1(r):
    claude_md = read_text(sb("CLAUDE.md"))
    if not r.expect(claude_md is not None, "Project CLAUDE.md exists in the sandbox root",
                    "Create sandbox/CLAUDE.md. This is the PROJECT-level file: committed to version control and shared with the whole team."):
        pass
    else:
        lines = [l for l in claude_md.splitlines() if l.strip()]
        bullets = [l for l in lines if re.match(r"^\s*([-*]|\d+\.)\s+\S", l)]
        r.expect(len(bullets) >= 3, "CLAUDE.md lists at least 3 universal standards (bullets)",
                 "Put short, always-true rules here (testing, secrets, naming). Aim for 3 or more bullets.")
        r.expect(len(lines) <= 200, "CLAUDE.md stays concise (200 lines or fewer)",
                 "CLAUDE.md loads every session. Move detail into imported files.")
        imports = re.findall(r"(?:^|\s)@([\w./-]+\.\w+)", claude_md)
        good = [i for i in imports if os.path.isfile(sb(i))]
        if r.expect(bool(imports), "CLAUDE.md contains an @import line",
                    "Add a line like @docs/standards/coding-standards.md . The @path syntax keeps CLAUDE.md modular."):
            r.expect(bool(good), "The @import points at a file that exists (%s)" % (", ".join(good) or ", ".join(imports)),
                     "The imported path is resolved relative to CLAUDE.md. Check spelling: %s" % ", ".join(imports))
            for g in good:
                r.expect(has_text(read_text(sb(g)), 20), "Imported file %s has content" % g,
                         "An empty standards file defeats the point of importing it.")
    local = read_text(sb("CLAUDE.local.md"))
    r.expect(has_text(local, 20), "CLAUDE.local.md exists with personal preferences",
             "CLAUDE.local.md is your personal, project-specific file. Write a couple of personal preferences in it.")
    gi = read_text(sb(".gitignore")) or ""
    r.expect("CLAUDE.local.md" in [l.strip() for l in gi.splitlines()], "CLAUDE.local.md is listed in .gitignore",
             "Personal files must not be committed. Add a CLAUDE.local.md line to sandbox/.gitignore.")
    ans = parse_answers(sb("answers", "cc1.txt"))
    if ans is None:
        r.fail("answers/cc1.txt exists", "Run `start 1` to get the template, then fill it in after using /memory.")
        return
    loaded = [v for k, v in ans.items() if k.startswith("loaded-") and v.strip()]
    r.expect(len(loaded) >= 2, "You listed at least 2 loaded memory files", "Run claude in the sandbox, type /memory, and list what it shows.")
    joined = " ".join(loaded).lower()
    r.expect("claude.local.md" in joined, "Your /memory list includes CLAUDE.local.md",
             "CLAUDE.local.md should appear as a loaded file. If it did not, check it is in the folder where you launched claude.")
    r.expect(re.search(r"(?<![.\w])claude\.md", joined.replace("claude.local.md", "")) is not None,
             "Your /memory list includes the project CLAUDE.md", "The project CLAUDE.md should be listed.")
    s = ans.get("shared-with-team", "").lower()
    r.expect("claude.md" in s and "local" not in s and "~" not in s, "shared-with-team: project CLAUDE.md",
             "The project ./CLAUDE.md (or .claude/CLAUDE.md) is committed, so teammates get it.")
    s = ans.get("personal-this-project-only", "").lower()
    r.expect("claude.local.md" in s, "personal-this-project-only: CLAUDE.local.md",
             "CLAUDE.local.md is personal and scoped to this one project (and gitignored).")
    s = ans.get("personal-all-projects", "").lower()
    r.expect("~/.claude/claude.md" in s.replace("\\", "/") or ("~" in s and "claude.md" in s), "personal-all-projects: ~/.claude/CLAUDE.md",
             "The user-level file ~/.claude/CLAUDE.md follows you into every project but is never shared.")
    s = ans.get("missing-rules-cause", "").lower()
    r.expect("user" in s, "missing-rules-cause: user level",
             "A new teammate not receiving instructions usually means they were saved at user level (~/.claude/CLAUDE.md), which is not in version control. Move them to project level.")


def _rule_report(r, name, expected_prefix, expect_fn):
    path = sb(".claude", "rules", name)
    text = read_text(path)
    if not r.expect(text is not None, ".claude/rules/%s exists" % name,
                    "Create sandbox/.claude/rules/%s with a YAML frontmatter block between --- lines." % name):
        return
    meta, body = parse_frontmatter(text)
    if not r.expect(meta is not None, "%s has parseable YAML frontmatter" % name,
                    "The file must start with a line of three dashes, then `paths: [...]`, then a closing line of three dashes."):
        return
    pats = as_list(meta.get("paths"))
    if not r.expect(bool(pats), "%s sets a paths: list of globs" % name,
                    "Add `paths: [\"...\"]` (or a block list). Without paths the rule loads every session, which defeats the purpose."):
        return
    files = sandbox_files()
    expected = set(f for f in files if expect_fn(f))
    matched = set(f for f in files if any(glob_match(p, f) for p in pats))
    missed, extra = sorted(expected - matched), sorted(matched - expected)
    r.expect(bool(expected) and not missed, "%s globs %s match every intended file (%d)" % (name, pats, len(expected)),
             "Your globs miss: %s. Remember ** spans directories and a bare *.x only matches one level." % ", ".join(missed[:5]))
    r.expect(not extra, "%s globs match nothing unintended" % name,
             "Your globs also match: %s. Tighten them." % ", ".join(extra[:5]))
    nonblank = [l for l in body.splitlines() if l.strip()]
    r.expect(len(nonblank) >= 2, "%s has real conventions in its body (2+ lines)" % name, "Write the actual conventions below the frontmatter.")


def check_cc2(r):
    _rule_report(r, "testing.md", "", lambda f: f.endswith(".test.tsx"))
    _rule_report(r, "terraform.md", "", lambda f: f.startswith("terraform/"))
    bad = []
    for root, dirs, files in os.walk(SANDBOX):
        dirs[:] = [d for d in dirs if d not in (".claude", "answers", "node_modules")]
        for name in files:
            if name in ("CLAUDE.md", "CLAUDE.local.md") and os.path.abspath(root) != os.path.abspath(SANDBOX):
                bad.append(os.path.relpath(os.path.join(root, name), SANDBOX))
    r.expect(not bad, "Conventions are not stored in subdirectory CLAUDE.md files",
             "Found %s. Test files live in many directories, so a directory CLAUDE.md cannot cover them. Use path-scoped rules instead and delete these." % ", ".join(bad))


READ_ONLY_BAD = {"write", "edit", "multiedit", "notebookedit", "bash"}


def check_cc3(r):
    cmd = read_text(sb(".claude", "commands", "review.md"))
    if r.expect(cmd is not None, ".claude/commands/review.md exists",
                "Project slash commands live in .claude/commands/ and are shared through version control. File name = command name (/review)."):
        meta, body = parse_frontmatter(cmd)
        r.expect(len(body.strip()) >= 40, "review.md has a real prompt body", "Write the review instructions below the optional frontmatter.")
        r.expect("$ARGUMENTS" in cmd, "review.md uses $ARGUMENTS", "Use $ARGUMENTS so /review src/api passes the path into the prompt.")
        r.expect(meta is None or "description" in meta, "review.md has a description (or no frontmatter)",
                 "A description helps the command show up usefully in /help.")
    path = sb(".claude", "skills", "codebase-map", "SKILL.md")
    text = read_text(path)
    if r.expect(text is not None, ".claude/skills/codebase-map/SKILL.md exists",
                "A skill is a folder: .claude/skills/<name>/SKILL.md."):
        meta, body = parse_frontmatter(text)
        if r.expect(meta is not None, "SKILL.md has parseable frontmatter", "Start the file with --- , key: value lines, then --- ."):
            r.expect(meta.get("name") == "codebase-map", "name is codebase-map", "Set `name: codebase-map` to match the folder.")
            d = str(meta.get("description", ""))
            r.expect(len(d) >= 40, "description is specific (40+ chars)",
                     "The description is how Claude decides when to use the skill. Say what it does and when to use it.")
            r.expect(str(meta.get("context", "")).strip() == "fork", "context: fork",
                     "context: fork runs the skill in an isolated sub-agent, so verbose exploration does not pollute your main conversation.")
            tools = as_list(meta.get("allowed-tools"))
            if r.expect(bool(tools), "allowed-tools is set", "Restrict tools while the skill runs, e.g. Read, Grep, Glob."):
                bad = [t for t in tools if t.split("(")[0].strip().lower() in READ_ONLY_BAD and not t.startswith("Bash(")]
                r.expect(not bad, "allowed-tools are read-only",
                         "A codebase map must not modify anything. Remove: %s. Use Read, Grep, Glob." % ", ".join(bad))
                r.expect(any(t.lower() == "read" for t in tools) and any(t.lower() in ("grep", "glob") for t in tools),
                         "allowed-tools include Read and Grep/Glob", "A map needs to read files and search them.")
            r.expect(has_text(meta.get("argument-hint"), 3), "argument-hint is set",
                     "argument-hint (e.g. \"[directory]\") prompts the developer for the missing parameter.")
            r.expect(len(body.strip()) >= 40, "SKILL.md has instructions in the body", "Write what the skill should do below the frontmatter.")
    out = read_text(sb("answers", "cc3.txt"))
    if r.expect(out is not None and len(out.strip()) >= 200, "answers/cc3.txt holds output from running the skill (200+ chars)",
                "Run claude interactively in the sandbox, invoke /codebase-map src (or ask for a map), then paste the output into answers/cc3.txt."):
        low = out.lower()
        hits = [w for w in ("src", "terraform", "docs", "api", "components", "payments", "features") if w in low]
        r.expect(len(hits) >= 3, "The saved output describes this sandbox (%s)" % ", ".join(hits),
                 "The output should mention the real folders (src, terraform, docs, ...). Did it run in the sandbox?")


# ----- MCP client used by the cc4 check

class McpClient:
    def __init__(self, script, cwd, env):
        self.err = tempfile.TemporaryFile()
        self.proc = subprocess.Popen([sys.executable, script], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=self.err, cwd=cwd, env=env, bufsize=0)
        self.buf = b""
        self.next_id = 1

    def _readline(self, timeout):
        end = time.time() + timeout
        while b"\n" not in self.buf:
            left = end - time.time()
            if left <= 0:
                raise TimeoutError("no response within %ss" % timeout)
            ready, _, _ = select.select([self.proc.stdout], [], [], left)
            if not ready:
                continue
            chunk = os.read(self.proc.stdout.fileno(), 65536)
            if not chunk:
                raise EOFError("server closed stdout")
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return line.decode("utf-8", "replace")

    def send(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if not notify:
            msg["id"] = self.next_id
            self.next_id += 1
        self.proc.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
        return msg.get("id")

    def request(self, method, params=None, timeout=5):
        rid = self.send(method, params)
        while True:
            line = self._readline(timeout)
            if not line.strip():
                continue
            try:
                resp = json.loads(line)
            except ValueError:
                raise ValueError("server wrote non-JSON to stdout: %r" % line[:80])
            if resp.get("id") == rid:
                return resp

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=2)
        except Exception:
            self.proc.kill()
        self.err.close()


WORDS_STOP = set("the a an of to and or in is it for by on this that with as be are from its you your".split())


def _words(text):
    return set(w for w in re.findall(r"[a-z0-9_]+", text.lower()) if w not in WORDS_STOP)


def _tool_text_json(resp):
    result = resp.get("result") or {}
    content = result.get("content") or []
    text = content[0].get("text", "") if content and isinstance(content[0], dict) else ""
    try:
        return json.loads(text)
    except ValueError:
        return None


def check_cc4(r):
    script = sb("mcp", "parcel_server.py")
    if not r.expect(os.path.isfile(script), "mcp/parcel_server.py exists", "Run `start 4` to get the skeleton server."):
        return
    env = dict(os.environ)
    env["PARCEL_API_TOKEN"] = "selftest-token"
    client = None
    try:
        client = McpClient(script, SANDBOX, env)
        init = client.request("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                             "clientInfo": {"name": "mission-check", "version": "1"}})
        res = init.get("result") or {}
        r.expect("serverInfo" in res and "protocolVersion" in res, "Handshake: initialize returns serverInfo and protocolVersion",
                 "The server must answer initialize with protocolVersion, capabilities and serverInfo. Error was: %s" % init.get("error"))
        client.send("notifications/initialized", notify=True)
        caps = res.get("capabilities") or {}
        r.expect("tools" in caps, "Capabilities advertise tools", "Add \"tools\": {} to capabilities in initialize.")
        r.expect("resources" in caps, "Capabilities advertise resources",
                 "You expose a resource catalog, so add \"resources\": {} to the capabilities in initialize.")
        tl = client.request("tools/list").get("result") or {}
        tools = {t.get("name"): t for t in tl.get("tools", []) if isinstance(t, dict)}
        if not r.expect("get_parcel" in tools and "track_parcel" in tools, "tools/list returns get_parcel and track_parcel",
                        "Keep both tool names; only the descriptions and behaviour change."):
            return
        gp, tp = tools["get_parcel"], tools["track_parcel"]
        dg, dt = str(gp.get("description", "")), str(tp.get("description", ""))
        r.expect(len(dg) >= 80 and len(dt) >= 80, "Both descriptions are detailed (80+ chars each)",
                 "Vague one-liners make the model guess. Say what is returned, the input format and when to use it. Lengths now: %d and %d." % (len(dg), len(dt)))
        wg, wt = _words(dg), _words(dt)
        jac = len(wg & wt) / float(len(wg | wt) or 1)
        r.expect(dg.strip().lower() != dt.strip().lower() and jac < 0.5, "Descriptions are clearly distinct (word overlap %.0f%%)" % (jac * 100),
                 "The two descriptions overlap too much. State what is UNIQUE to each: static details vs scan history.")
        boundary = re.compile(r"\b(use (this )?(when|to|for)|call this when|prefer|instead|do not use|not for|does not|don't use)\b", re.I)
        r.expect(bool(boundary.search(dg)) and bool(boundary.search(dt)), "Each description says when to use it (and when not to)",
                 "Add 'Use this when ...' and 'Do not use for ...; use <other tool>' so the model picks correctly.")
        r.expect("track_parcel" in dg and "get_parcel" in dt, "Each description points to the other tool by name",
                 "Name the sibling tool, e.g. 'for scan history use track_parcel', so the boundary is explicit.")
        props_ok = all(len(str((t.get("inputSchema") or {}).get("properties", {}).get("tracking_id", {}).get("description", ""))) >= 15
                       for t in (gp, tp))
        r.expect(props_ok, "tracking_id input has a descriptive description with format",
                 "Describe the input too: e.g. 'Parcel tracking ID, KP followed by six digits, such as KP100001'.")
        # good call
        ok_resp = client.request("tools/call", {"name": "track_parcel", "arguments": {"tracking_id": "KP100001"}})
        okr = ok_resp.get("result") or {}
        r.expect(okr.get("isError") in (None, False) and okr.get("content"), "A valid call succeeds (isError not set)",
                 "track_parcel with KP100001 should return content. Response: %s" % json.dumps(ok_resp)[:200])
        # bad calls
        cases = [("get_parcel", {}, "validation", "missing tracking_id"),
                 ("track_parcel", {"tracking_id": "NOPE"}, "business", "unknown tracking ID")]
        for name, args, hint, label in cases:
            resp = client.request("tools/call", {"name": name, "arguments": args})
            res2 = resp.get("result") or {}
            r.expect(res2.get("isError") is True, "%s with %s returns isError: true" % (name, label),
                     "Tool failures should be a normal result with isError true (not a crash, not a success).")
            payload = _tool_text_json(resp)
            good = isinstance(payload, dict) and payload.get("errorCategory") in ("transient", "validation", "business", "permission") \
                and isinstance(payload.get("isRetryable"), bool) and has_text(payload.get("message"), 5)
            r.expect(good, "%s error text is structured JSON (errorCategory, isRetryable, message)" % name,
                     "Return a JSON string like {\"errorCategory\": \"%s\", \"isRetryable\": false, \"message\": \"...\"}. Got: %s"
                     % (hint, (json.dumps(payload) if payload is not None else "plain text")[:120]))
            if good:
                r.expect(payload["isRetryable"] is False and payload["errorCategory"] in ("validation", "business"),
                         "%s: %s is marked non-retryable" % (name, label),
                         "Retrying a bad argument or a missing parcel never helps, so isRetryable should be false and the category validation or business. Save retryable for transient failures like timeouts.")
        # resources
        rl = client.request("resources/list").get("result") or {}
        resources = [x for x in rl.get("resources", []) if isinstance(x, dict) and x.get("uri")]
        if r.expect(bool(resources), "resources/list returns a catalog resource",
                    "Add a resource such as parcel://catalog to RESOURCES: a catalog saves the agent exploratory calls."):
            r.expect(all(x.get("name") for x in resources), "Each resource has a name", "Give resources a human-readable name.")
            rd = client.request("resources/read", {"uri": resources[0]["uri"]})
            contents = (rd.get("result") or {}).get("contents") or []
            text = contents[0].get("text", "") if contents and isinstance(contents[0], dict) else ""
            r.expect("KP100001" in text, "resources/read returns the catalog with real parcel IDs",
                     "Implement read_resource(uri) so it returns contents with text listing the parcel IDs. Error: %s" % rd.get("error"))
    except Exception as exc:  # noqa: BLE001
        stderr = ""
        if client:
            try:
                client.err.seek(0)
                stderr = client.err.read().decode("utf-8", "replace")[-400:]
            except Exception:
                pass
        r.fail("Server handshake/calls completed without error",
               "%s: %s\nServer stderr tail: %s\nTip: never print to stdout; only JSON-RPC lines go there." % (type(exc).__name__, exc, stderr or "(none)"))
    finally:
        if client:
            client.close()
    # .mcp.json lint
    data, err = read_json(sb(".mcp.json"))
    if not r.expect(err is None, ".mcp.json exists and is valid JSON", "Create sandbox/.mcp.json. Problem: %s" % err):
        return
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not r.expect(isinstance(servers, dict) and servers, ".mcp.json has an mcpServers entry",
                    "Shape: {\"mcpServers\": {\"parcel\": {\"command\": ..., \"args\": [...], \"env\": {...}}}}"):
        return
    entry = None
    for s in servers.values():
        if isinstance(s, dict) and "parcel_server.py" in json.dumps(s.get("args", [])):
            entry = s
    if not r.expect(entry is not None, "A server entry runs mcp/parcel_server.py", "Point command/args at mcp/parcel_server.py (command python3)."):
        return
    r.expect(bool(entry.get("command")), "Entry has a command", "Set \"command\": \"python3\".")
    env_block = entry.get("env") or {}
    r.expect(env_block.get("PARCEL_API_TOKEN") == "${PARCEL_API_TOKEN}", "env uses ${PARCEL_API_TOKEN} expansion",
             "Set \"env\": {\"PARCEL_API_TOKEN\": \"${PARCEL_API_TOKEN}\"}. The real value stays in each developer's shell, never in the file.")
    raw = json.dumps(data)
    literal = [k for k, v in env_block.items() if isinstance(v, str) and not v.startswith("${")]
    r.expect(not literal and not re.search(r"(sk-[A-Za-z0-9]{8,}|Bearer\s+\S{8,}|ghp_\w{8,})", raw),
             ".mcp.json contains no hardcoded secrets", "Literal values found for: %s. Use ${VAR} expansion so the file is safe to commit." % ", ".join(literal))
    ans = parse_answers(sb("answers", "cc4.txt"))
    if ans is None:
        r.fail("answers/cc4.txt exists", "Run `start 4` for the template and fill it in after trying the server in Claude Code.")
        return
    s = ans.get("shared-team-scope", "").lower()
    r.expect("project" in s or ".mcp.json" in s, "shared-team-scope: project scope (.mcp.json)",
             "Shared team tooling goes in project-level .mcp.json so it is versioned with the repo.")
    s = ans.get("personal-scope", "").lower()
    r.expect("user" in s or ".claude.json" in s, "personal-scope: user scope (~/.claude.json)",
             "Personal or experimental servers go in user-scope config (~/.claude.json) so teammates are unaffected.")
    r.expect("parcel" in ans.get("tools-seen", "").lower(), "tools-seen mentions the parcel tools",
             "Run claude in the sandbox, approve the project server, run /mcp and paste the tool names you see.")
    s = ans.get("resource-vs-tool", "").lower()
    r.expect(len(s) >= 30 and re.search(r"catalog|exist|discover|explor|guess|visib|list|overview", s), "resource-vs-tool explains the catalog benefit",
             "Resources expose content catalogs so the agent can see what exists without exploratory tool calls. Write one clear sentence.")


# ----- cc5

def _find_findings(obj, depth=0):
    if depth > 6:
        return None
    if isinstance(obj, dict):
        if isinstance(obj.get("findings"), list):
            return obj["findings"]
        for key in ("structured_output", "result", "output", "content"):
            if key in obj:
                got = _find_findings(obj[key], depth + 1)
                if got is not None:
                    return got
        return None
    if isinstance(obj, list):
        for item in obj:
            got = _find_findings(item, depth + 1)
            if got is not None:
                return got
        return None
    if isinstance(obj, str):
        text = obj.strip()
        m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
        if m:
            text = m.group(1)
        if text.startswith("{") or text.startswith("["):
            try:
                return _find_findings(json.loads(text), depth + 1)
            except ValueError:
                return None
    return None


def check_cc5(r):
    schema, err = read_json(sb("review-schema.json"))
    if r.expect(err is None, "review-schema.json exists and is valid JSON", "Create sandbox/review-schema.json. Problem: %s" % err):
        r.expect(isinstance(schema, dict) and schema.get("type") == "object", "Schema root is an object",
                 "Structured output needs an object at the root, e.g. {\"type\":\"object\",\"properties\":{\"findings\":{...}}}.")
        f = (schema.get("properties") or {}).get("findings") if isinstance(schema, dict) else None
        if r.expect(isinstance(f, dict) and f.get("type") == "array", "Schema has a findings array", "Add properties.findings of type array."):
            items = f.get("items") or {}
            props = items.get("properties") or {}
            r.expect(len(props) >= 4, "Each finding has 4+ properties (file, line, severity, issue ...)", "Describe each finding with file, line, severity, issue (and a suggestion).")
            sev = props.get("severity") or {}
            r.expect(isinstance(sev.get("enum"), list) and len(sev["enum"]) >= 2, "severity is an enum",
                     "Use an enum for severity (critical/high/medium/low) so downstream CI can gate on it.")
            r.expect(len(items.get("required") or []) >= 3, "Findings declare required fields",
                     "List required fields (file, line, severity, issue) so the output is always usable.")
    path = sb("ci-review.sh")
    text = read_text(path)
    if r.expect(text is not None, "ci-review.sh exists", "Create sandbox/ci-review.sh."):
        r.expect(text.startswith("#!"), "Script has a shebang", "Start with #!/usr/bin/env bash.")
        r.expect(os.access(path, os.X_OK), "Script is executable", "Run: chmod +x claude-code-labs/sandbox/ci-review.sh")
        code_lines = [l for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]
        code = "\n".join(code_lines)
        r.expect(re.search(r"\bclaude\b[^\n]*\s(-p|--print)\b", code.replace("\\\n", " ")) is not None, "Runs claude in non-interactive mode (-p)",
                 "Without -p, claude opens an interactive session and a CI job hangs forever.")
        flat = code.replace("\\\n", " ")
        r.expect(re.search(r"--output-format[ =]json", flat) is not None, "Uses --output-format json", "Add --output-format json so the result is machine-readable.")
        r.expect("--json-schema" in flat and "review-schema.json" in flat, "Passes the schema with --json-schema",
                 "Pass your schema with --json-schema. VERIFY: run `claude --help`; if the flag name differs in your version, adapt it and keep the idea.")
        r.expect(re.search(r"--allowed-?[tT]ools|--permission-mode|--max-turns", flat) is not None, "Limits what the run may do (allowedTools/permission-mode)",
                 "Unattended runs cannot answer permission prompts. Pre-approve read-only tools with --allowedTools \"Read,Grep,Glob\".")
        r.expect(re.search(r"(?m)^\s*(read\s|select\s|vim?\s|less\s|more\s)", code) is None and "claude --resume" not in flat,
                 "No interactive commands in the script", "Remove read/select/less/vim: nobody is there to type.")
        r.expect(re.search(r"prior|previous|already (reported|raised)|existing[-_ ]findings", text, re.I) is not None,
                 "Script feeds prior findings into the prompt",
                 "On a re-run, include earlier findings in the prompt and tell Claude not to report them again, or reviewers get duplicate comments.")
        r.expect(subprocess.run(["bash", "-n", path], capture_output=True).returncode == 0, "Script passes bash -n syntax check",
                 "Fix the shell syntax error.")
    out = read_text(sb("answers", "cc5.json"))
    if r.expect(out is not None and out.strip(), "answers/cc5.json exists (saved from a real run)",
                "Run ./ci-review.sh in the sandbox so it writes answers/cc5.json."):
        try:
            data = json.loads(out)
        except ValueError as exc:
            r.fail("Saved output is valid JSON", "answers/cc5.json does not parse (%s). With --output-format json, stdout is one JSON document." % exc)
            return
        r.ok("Saved output is valid JSON")
        if isinstance(data, dict) and data.get("is_error") is True:
            r.fail("The saved run did not error", "The run reported is_error. Open the file, read the message, fix and re-run.")
        findings = _find_findings(data)
        if r.expect(findings is not None, "Output contains a findings array",
                    "I could not find `findings` in the JSON (looked at structured_output, result, top level). Check your schema flag and prompt."):
            r.expect(len(findings) >= 2, "At least 2 findings reported", "The seeded file has several bugs. Found %d." % len(findings))
            good = [x for x in findings if isinstance(x, dict) and x.get("severity") and x.get("issue") and "parcelTotals" in str(x.get("file", ""))]
            r.expect(len(good) >= 2, "Findings are structured and point at src/api/parcelTotals.ts",
                     "Each finding needs file (parcelTotals.ts), severity and issue. Valid ones: %d." % len(good))


# ----- cc6

def _hook_commands(settings, event, tool):
    out = []
    block = (settings.get("hooks") or {}).get(event) if isinstance(settings, dict) else None
    for entry in block or []:
        if not isinstance(entry, dict):
            continue
        matcher = entry.get("matcher", "")
        try:
            hit = (matcher in ("", "*")) or re.fullmatch(matcher, tool) is not None
        except re.error:
            hit = False
        if hit:
            for h in entry.get("hooks") or []:
                if isinstance(h, dict) and h.get("type", "command") == "command" and h.get("command"):
                    out.append(h["command"])
    return out


def _run_hook(cmd, payload):
    env = dict(os.environ)
    env["CLAUDE_PROJECT_DIR"] = SANDBOX
    try:
        p = subprocess.run(cmd, shell=True, input=json.dumps(payload), capture_output=True, text=True, cwd=SANDBOX, env=env, timeout=15)
        return p.returncode, p.stderr
    except subprocess.TimeoutExpired:
        return -1, "timed out"


def _snapshot():
    snap = {}
    for root, _d, files in os.walk(SANDBOX):
        for n in files:
            p = os.path.join(root, n)
            try:
                st = os.stat(p)
                snap[p] = (st.st_size, st.st_mtime_ns)
            except OSError:
                pass
    return snap


def check_cc6(r):
    settings, err = read_json(sb(".claude", "settings.json"))
    if not r.expect(err is None, ".claude/settings.json exists and is valid JSON", "Create sandbox/.claude/settings.json. Problem: %s" % err):
        return
    pre_edit, pre_write = _hook_commands(settings, "PreToolUse", "Edit"), _hook_commands(settings, "PreToolUse", "Write")
    r.expect(bool(pre_edit) and bool(pre_write), "PreToolUse hook matches both Edit and Write",
             "Shape: {\"hooks\": {\"PreToolUse\": [{\"matcher\": \"Edit|Write\", \"hooks\": [{\"type\": \"command\", \"command\": \"python3 ...\"}]}]}}")
    post = _hook_commands(settings, "PostToolUse", "Edit")
    r.expect(bool(post), "PostToolUse hook is registered for Edit", "Add a PostToolUse entry (matcher Edit|Write|...) that runs your logging script.")
    ledger = os.path.join(SANDBOX, "src", "payments", "ledger.py")
    tests = [("Edit", {"file_path": ledger}, True, "Edit on the absolute ledger path"),
             ("Write", {"file_path": "src/payments/ledger.py", "content": "x"}, True, "Write on a relative ledger path"),
             ("Edit", {"file_path": "src/api/../payments/ledger.py", "old_string": "a", "new_string": "b"}, True, "Edit via a ../ path"),
             ("Edit", {"file_path": os.path.join(SANDBOX, "src", "api", "parcels.ts"), "old_string": "a", "new_string": "b"}, False, "Edit on an ordinary file")]
    if pre_edit and pre_write:
        for tool, tin, should_block, label in tests:
            cmds = _hook_commands(settings, "PreToolUse", tool)
            payload = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tin, "cwd": SANDBOX, "session_id": "selftest"}
            results = [_run_hook(c, payload) for c in cmds]
            blocked = [x for x in results if x[0] == 2]
            if should_block:
                stderr = " ".join(x[1] for x in blocked)
                real = bool(blocked) and "Traceback" not in stderr and "can't open file" not in stderr and stderr.strip() != ""
                r.expect(real, "%s is blocked with exit 2 and a reason on stderr" % label,
                         "Exit code 2 blocks the tool call and sends stderr back to Claude. Got codes %s; stderr: %s. "
                         "Normalise paths (realpath) so relative and ../ paths cannot slip past." % ([x[0] for x in results], stderr[:150] or "(empty)"))
            else:
                r.expect(all(x[0] == 0 for x in results), "%s is allowed (exit 0)" % label,
                         "A hook must not block unrelated files. Got codes %s; stderr: %s" % ([x[0] for x in results], " ".join(x[1] for x in results)[:150]))
    if post:
        before = _snapshot()
        payload = {"hook_event_name": "PostToolUse", "tool_name": "Edit", "cwd": SANDBOX,
                   "tool_input": {"file_path": os.path.join(SANDBOX, "src", "api", "parcels.ts")},
                   "tool_response": {"success": True}}
        results = [_run_hook(c, payload) for c in post]
        r.expect(all(x[0] == 0 for x in results), "PostToolUse hook exits 0 (never blocks)", "Got codes %s: %s" % ([x[0] for x in results], " ".join(x[1] for x in results)[:150]))
        r.expect(_snapshot() != before, "PostToolUse hook wrote a log entry somewhere in the project",
                 "The hook should append a line (file, tool, time) to a log file such as .claude/hooks/tool-log.jsonl. Nothing changed on disk.")
    ans = parse_answers(sb("answers", "cc6.txt"))
    s = (ans or {}).get("hook-vs-prompt", "").lower()
    r.expect(len(s) >= 30 and re.search(r"determin|guarantee|always|enforce|programmatic|cannot be ignored|reliabl|ignore", s),
             "hook-vs-prompt explains deterministic enforcement",
             "Hooks are code that always runs, so the rule is guaranteed. CLAUDE.md is a prompt the model can drift from. Use hooks when business rules need guaranteed compliance.")


# ----- cc7

def check_cc7(r):
    ans = parse_answers(sb("answers", "cc7.md"))
    if ans is None:
        r.fail("answers/cc7.md exists", "Run `start 7` for the template.")
        return
    spec = {
        "a": ("direct", r"single|one file|one function|stack trace|clear|small|well.?scoped|simple|known|obvious",
              "Task A is a single-file bug with a clear stack trace and an obvious fix. Direct execution is right: planning adds overhead and no insight."),
        "b": ("plan", r"multi|many|files|45|migrat|architect|call sites|across|scope|explore|inventory",
              "Task B touches many files and is a migration. Use plan mode to explore and design, then execute the agreed plan ('plan then direct' is also fine)."),
        "c": ("plan", r"approach|multiple|options|trade.?off|decid|design|architect|infrastructure|unclear|undecided",
              "Task C has several valid approaches with infrastructure trade-offs. Plan mode lets you compare them before committing."),
    }
    for t, (want, why_re, teach) in spec.items():
        mode = ans.get("task-%s-mode" % t, "").lower()
        why = ans.get("task-%s-why" % t, "")
        if want == "direct":
            good = "direct" in mode and "plan" not in mode
        else:
            good = "plan" in mode
        r.expect(good, "Task %s mode: %s" % (t.upper(), mode or "(blank)"), teach)
        r.expect(len(why) >= 25 and re.search(why_re, why, re.I), "Task %s rationale cites the deciding factor" % t.upper(),
                 "Explain WHY in a sentence (25+ chars) using the deciding factor. Hint for this task: %s" % teach)
    tech = ans.get("task-c-technique", "").lower()
    r.expect("interview" in tech, "Task C technique: interview pattern",
             "Task C is an unfamiliar design space (cost, privacy, infrastructure). Have Claude interview you first to surface considerations you have not thought of. Examples suit ambiguous transformations; test-first suits well-specified behaviour.")
    plan = read_text(sb("answers", "cc7-plan.md"))
    if r.expect(plan is not None and len(plan.strip()) >= 300, "answers/cc7-plan.md holds a saved plan (300+ chars)",
                "Run plan mode on Task B (Shift+Tab to plan mode, or `claude --permission-mode plan -p \"<task>\"`) and save the plan there."):
        names = [n for n in ("ParcelCard", "PayNow", "RefundPanel", "TrackingTimeline") if n in plan]
        r.expect("Button" in plan and len(names) >= 2, "The plan names the Button and 2+ affected files (%s)" % ", ".join(names),
                 "A real migration plan inventories the files it will touch. Ask Claude to explore the sandbox first.")


# ----- cc8

def _bad_allow(rule):
    return rule.strip() in ("Bash", "Bash(*)", "Bash(:*)", "*") or ".env" in rule or re.search(r"\brm\b", rule) is not None


def check_cc8(r):
    settings, err = read_json(sb(".claude", "settings.json"))
    if r.expect(err is None, ".claude/settings.json exists and is valid JSON", "Create sandbox/.claude/settings.json. Problem: %s" % err):
        perms = settings.get("permissions") if isinstance(settings, dict) else None
        if r.expect(isinstance(perms, dict), "settings has a permissions block", "Add {\"permissions\": {\"allow\": [...], \"deny\": [...]}}."):
            allow, deny = perms.get("allow") or [], perms.get("deny") or []
            r.expect(any(str(d).startswith("Read") and ".env" in str(d) for d in deny), "deny blocks reading .env",
                     "Add a deny rule such as Read(./.env) (and Read(./.env.*)). Deny rules beat allow rules.")
            r.expect(any(str(d).startswith("Bash(") and re.search(r"\brm\b", str(d)) and "-r" in str(d) for d in deny), "deny blocks rm -rf style commands",
                     "Add a deny rule such as Bash(rm -rf:*). VERIFY the matching syntax for your Claude Code version in the permissions docs.")
            r.expect(any(str(a).startswith("Bash(") and re.search(r"test|pytest|jest|unittest", str(a)) for a in allow), "allow permits running tests",
                     "Add an allow rule such as Bash(npm test:*) so test runs never prompt.")
            bad = [a for a in allow if _bad_allow(str(a))]
            r.expect(not bad, "allow list has no blanket Bash and nothing touching .env or rm",
                     "Too broad or contradictory: %s. Allow narrow commands only." % ", ".join(map(str, bad)))
            r.expect(perms.get("defaultMode") != "bypassPermissions", "settings do not default to bypassPermissions",
                     "bypassPermissions switches every guardrail off. Never make it a project default.")
    ans = parse_answers(sb("answers", "cc8.md"))
    if ans is None:
        r.fail("answers/cc8.md exists", "Run `start 8` for the template.")
    else:
        mode = ans.get("ci-permission-mode", "").strip().lower()
        if mode in ("dontask", "auto"):
            r.ok("ci-permission-mode: %s" % mode)
            if mode == "auto":
                r.note("auto relies on a classifier. dontAsk is the deterministic choice for CI. VERIFY availability in your version.")
        else:
            why = {"": "Pick one.",
                   "default": "default prompts for each new action. In unattended CI nobody answers, so the run stalls or is denied.",
                   "acceptedits": "acceptEdits still prompts for anything beyond file edits (such as Bash), which stalls an unattended run.",
                   "plan": "plan mode only proposes changes; CI usually has to do work.",
                   "bypasspermissions": "bypassPermissions removes every guardrail. Only acceptable inside a throwaway isolated container, and not as a team default."}
            r.fail("ci-permission-mode: %s" % (mode or "(blank)"),
                   "%s Prefer dontAsk: anything not pre-approved in allow rules is denied without prompting. VERIFY mode names in the permissions docs." % why.get(mode, "Unknown mode."))
        rat = ans.get("ci-rationale", "")
        r.expect(len(rat) >= 40 and re.search(r"prompt|hang|stall|unattended|nobody|no one|deny|denied|allow|pre-?approved|guardrail", rat, re.I),
                 "ci-rationale explains the choice", "In 1-2 sentences: nobody is there to answer prompts, so what happens to actions that are not pre-approved?")
        c = ans.get("centrally-enforced", "")
        r.expect(len(c) >= 30 and re.search(r"managed", c, re.I) and re.search(r"deny|permission|hook|mcp|bypass|allowlist|policy", c, re.I),
                 "centrally-enforced: managed settings for safety controls",
                 "Mention managed settings and the controls that must not be overridable: deny rules, blocking bypassPermissions, mandatory hooks, MCP server allowlists.")
        t = ans.get("left-to-teams", "")
        r.expect(len(t) >= 20 and re.search(r"command|skill|claude\.md|rule|agent|workflow", t, re.I),
                 "left-to-teams: workflow content", "Teams should own their commands, skills, CLAUDE.md and rules inside the central guardrails.")
        h = ans.get("human-ownership", "")
        r.expect(len(h) >= 25 and re.search(r"human|review|approv|owner|accountab|sign", h, re.I),
                 "human-ownership: a human reviews and owns the change",
                 "The control is human review and approval: a named person must approve AI-generated changes and stays accountable for them.")
        r.note("Managed settings live in an OS-level path that only admins can write (on macOS, under /Library/Application Support/ClaudeCode/). VERIFY the exact path in the docs. This mission never touches it.")
    # plugin layout
    root = sb("plugin")
    mf, err = read_json(os.path.join(root, ".claude-plugin", "plugin.json"))
    if r.expect(err is None, "plugin/.claude-plugin/plugin.json exists and is valid JSON",
                "Create the manifest at plugin/.claude-plugin/plugin.json. VERIFY required fields in the plugin docs (name is the core one). Problem: %s" % err):
        r.expect(isinstance(mf, dict) and re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", str(mf.get("name", ""))), "Manifest name is kebab-case",
                 "Use a lowercase-hyphen name such as kiwi-parcel-workflow.")
        r.expect(has_text(mf.get("description"), 15), "Manifest has a description", "Add a description of what the plugin gives teams.")
    stray = [d for d in ("skills", "commands", "hooks", "agents") if os.path.isdir(os.path.join(root, ".claude-plugin", d))]
    r.expect(not stray, "Components sit at the plugin root, not inside .claude-plugin/",
             "Only plugin.json belongs in .claude-plugin/. Move %s up to plugin/." % ", ".join(stray))
    skills = [d for d in (os.listdir(os.path.join(root, "skills")) if os.path.isdir(os.path.join(root, "skills")) else [])
              if os.path.isfile(os.path.join(root, "skills", d, "SKILL.md"))]
    if r.expect(bool(skills), "plugin/skills/<name>/SKILL.md exists", "Add at least one skill folder with a SKILL.md."):
        meta, _ = parse_frontmatter(read_text(os.path.join(root, "skills", skills[0], "SKILL.md")))
        r.expect(bool(meta) and has_text(meta.get("name")) and has_text(meta.get("description"), 20), "Skill has name and description frontmatter",
                 "Give the skill name and a description that says when to use it.")
    cmds = [f for f in (os.listdir(os.path.join(root, "commands")) if os.path.isdir(os.path.join(root, "commands")) else []) if f.endswith(".md")]
    r.expect(bool(cmds), "plugin/commands/*.md exists", "Add at least one slash command markdown file.")
    hk, err = read_json(os.path.join(root, "hooks", "hooks.json"))
    if r.expect(err is None, "plugin/hooks/hooks.json exists and is valid JSON", "Create plugin/hooks/hooks.json. Problem: %s" % err):
        hooks = hk.get("hooks") if isinstance(hk, dict) else None
        r.expect(isinstance(hooks, dict) and any(hooks.values()), "hooks.json registers at least one hook event",
                 "Same shape as settings: {\"hooks\": {\"PreToolUse\": [{\"matcher\": ..., \"hooks\": [...]}]}}")
    mj, err = read_json(os.path.join(root, ".mcp.json"))
    if r.expect(err is None, "plugin/.mcp.json exists and is valid JSON", "Create plugin/.mcp.json with an mcpServers block. Problem: %s" % err):
        r.expect(isinstance(mj, dict) and isinstance(mj.get("mcpServers"), dict) and mj["mcpServers"], "plugin .mcp.json defines a server",
                 "Add an mcpServers entry (reuse your parcel server from mission 4).")
    blob = (read_text(os.path.join(root, "hooks", "hooks.json")) or "") + (read_text(os.path.join(root, ".mcp.json")) or "")
    if "${CLAUDE_PLUGIN_ROOT}" in blob:
        r.ok("Plugin scripts are referenced through ${CLAUDE_PLUGIN_ROOT}")
    else:
        r.note("Plugin files get copied when installed, so reference bundled scripts via ${CLAUDE_PLUGIN_ROOT} instead of relative paths. VERIFY in the plugin docs.")
    r.note("Optional: `claude plugin validate` may exist in your version (VERIFY with `claude plugin --help`).")


CHECKS = {"cc1": check_cc1, "cc2": check_cc2, "cc3": check_cc3, "cc4": check_cc4, "cc5": check_cc5,
          "cc6": check_cc6, "cc7": check_cc7, "cc8": check_cc8}


# =========================================================================== BRIEFS

BRIEFS = {
"cc1": {
 "story": "You joined Kiwi Parcel Co. Claude keeps ignoring a team convention, and a new teammate says it never got your rules. You need to know exactly which memory files Claude loads and where each rule should live.",
 "goal": "Create a layered memory setup in the sandbox and prove you can see what loads.",
 "steps": [
  "Open sandbox/docs/standards/coding-standards.md (already provided).",
  "Create sandbox/CLAUDE.md: 3+ short universal bullets (tests before done, no secrets, naming) plus an import line: @docs/standards/coding-standards.md",
  "Create sandbox/CLAUDE.local.md with personal preferences, and add CLAUDE.local.md to sandbox/.gitignore.",
  "cd claude-code-labs/sandbox && claude   then type /memory and note every file listed as loaded.",
  "Fill in sandbox/answers/cc1.txt (template provided).",
  "OPTIONAL (user-level): ~/.claude/CLAUDE.md is your personal file for ALL projects. If you already have one it will appear in /memory. Do not edit it for this mission. If you create a throwaway one to see it load, undo with: rm ~/.claude/CLAUDE.md (only if you created it).",
  "Note: CLAUDE.md files in parent folders of the sandbox (the repo, your home) also load. Expect extra entries in /memory.",
 ],
 "verify": "Whether /memory lists imported files separately varies by version. List what you actually see."},
"cc2": {
 "story": "Test files are scattered across four folders and Terraform has its own rules. A subdirectory CLAUDE.md cannot cover tests that live everywhere, and loading Terraform rules while editing React wastes context.",
 "goal": "Two path-scoped rule files that load only when Claude touches matching files.",
 "steps": [
  "Look at where *.test.tsx files live: find claude-code-labs/sandbox -name '*.test.tsx'. Note the trap files: src/api/parcels.test.ts and docs/terraform-notes.md must NOT match.",
  "Create sandbox/.claude/rules/testing.md with frontmatter paths: [\"**/*.test.tsx\"] and 3 testing conventions below it.",
  "Create sandbox/.claude/rules/terraform.md with frontmatter paths: [\"terraform/**/*\"] and 3 Terraform conventions.",
  "Do not create any CLAUDE.md inside src/ or terraform/.",
  "Try it: in claude, ask it to edit src/components/Button.test.tsx and check it mentions the testing rules.",
 ],
 "verify": "Frontmatter key `paths` for rules and whether /memory shows conditional rules can vary by version. Check the memory docs."},
"cc3": {
 "story": "Everyone on the team reviews code differently and codebase exploration floods the main chat with output.",
 "goal": "A shared /review command and a read-only, context-isolated codebase-map skill.",
 "steps": [
  "Create sandbox/.claude/commands/review.md (optional frontmatter description and argument-hint; prompt body uses $ARGUMENTS).",
  "Create sandbox/.claude/skills/codebase-map/SKILL.md with frontmatter: name: codebase-map, a specific description, context: fork, allowed-tools: Read, Grep, Glob, argument-hint: \"[directory]\".",
  "cd claude-code-labs/sandbox && claude, run /review src/api and /codebase-map src. Skills invoked as slash commands work interactively; they are not available in -p mode.",
  "Paste the codebase-map output into sandbox/answers/cc3.txt.",
  "OPTIONAL personal variant: a personal skill lives in ~/.claude/skills/<different-name>/SKILL.md so it never overrides a teammate's. If you try it, undo with: rm -r ~/.claude/skills/<that-name>",
 ],
 "verify": "Recent Claude Code versions merge commands into skills, but .claude/commands/ should still work. Check the docs for your version."},
"cc4": {
 "story": "Claude keeps picking the wrong parcel tool, retries things that can never succeed, and cannot see which parcels exist. The server is yours to fix.",
 "goal": "Improve a stdlib-only MCP server and register it safely.",
 "steps": [
  "Open sandbox/mcp/parcel_server.py and read the TODO-1/2/3 comments. Do not rename tools or tracking_id.",
  "TODO-1: rewrite both tool descriptions (what is returned, input format, when to use, when NOT, name the other tool) and give tracking_id a real description.",
  "TODO-2: return structured errors: isError true with JSON text {errorCategory, isRetryable, message}. Missing input = validation, unknown parcel = business, both not retryable.",
  "TODO-3: expose a catalog resource (for example parcel://catalog), implement resources/list and resources/read, and advertise resources in capabilities.",
  "Create sandbox/.mcp.json registering server 'parcel' (command python3, args [\"mcp/parcel_server.py\"]) with env PARCEL_API_TOKEN set to ${PARCEL_API_TOKEN}. No literal secret.",
  "Try it: export PARCEL_API_TOKEN=anything; cd claude-code-labs/sandbox && claude. Approve the project server, run /mcp, then ask 'where is KP100001?'.",
  "OPTIONAL user scope (writes ~/.claude.json): claude mcp add --scope user parcel-personal -- python3 $(pwd)/mcp/parcel_server.py   Undo: claude mcp remove parcel-personal --scope user",
  "Fill in sandbox/answers/cc4.txt.",
 ],
 "verify": "`claude mcp add` flags and the project-server approval prompt can differ by version. Run `claude mcp --help`."},
"cc5": {
 "story": "Your pipeline should review every pull request with Claude and post structured comments, without hanging or repeating itself.",
 "goal": "A headless review script with a JSON schema, run against a seeded buggy file.",
 "steps": [
  "Read sandbox/src/api/parcelTotals.ts. It has several bugs.",
  "Write sandbox/review-schema.json: an object with a findings array; each finding has file, line, severity (enum), issue, suggestion; required fields declared.",
  "Write sandbox/ci-review.sh (chmod +x): claude -p \"<prompt>\" --output-format json --json-schema \"$(cat review-schema.json)\" with read-only tools pre-approved (--allowedTools \"Read,Grep,Glob\"), stdin from /dev/null, output to answers/cc5.json.",
  "Make the prompt include prior findings from prior-findings.json and say not to repeat them, so re-runs do not post duplicate comments.",
  "Run ./ci-review.sh from the sandbox. Open answers/cc5.json and look at where the structured findings sit.",
  "Run claude --help to confirm flag names. VERIFY: the schema flag is documented as --json-schema; if it differs on your version, adapt the script.",
 ],
 "verify": "--json-schema, --allowedTools, --max-turns spelling and where structured output appears in the JSON (for example structured_output) vary by version."},
"cc6": {
 "story": "src/payments/ledger.py is append-only accounting code. A CLAUDE.md line asking Claude to leave it alone is only a request. You want a guarantee.",
 "goal": "Hooks that block edits to the ledger and log tool use.",
 "steps": [
  "Create sandbox/.claude/hooks/protect.py: read hook JSON from stdin; if tool is Edit/Write/MultiEdit and file_path resolves (realpath) to src/payments/ledger.py, print a reason to stderr and exit 2. Otherwise exit 0.",
  "Create sandbox/.claude/hooks/log_tool.py: append one JSON line (time, tool, file) to .claude/hooks/tool-log.jsonl; always exit 0.",
  "Register both in sandbox/.claude/settings.json under hooks.PreToolUse (matcher Edit|Write|MultiEdit) and hooks.PostToolUse. Use $CLAUDE_PROJECT_DIR in the command path.",
  "Try it: in claude ask 'add a comment to src/payments/ledger.py' and watch the block. Then edit another file and check the log.",
  "Fill in sandbox/answers/cc6.txt.",
 ],
 "verify": "Hook input field names and the JSON alternative to exit 2 (permissionDecision) can change. Check the hooks reference."},
"cc7": {
 "story": "Three tasks land on your desk on the same morning. Using the wrong approach wastes time or causes costly rework.",
 "goal": "Choose plan mode or direct execution for each task, and produce a real plan.",
 "steps": [
  "Read sandbox/tasks/task-a-bugfix.md, task-b-migration.md and task-c-feature.md.",
  "Decide the mode for each and fill in sandbox/answers/cc7.md with one-line reasons.",
  "Run plan mode on Task B: in claude press Shift+Tab to reach plan mode, or run claude --permission-mode plan -p \"<task B text>\". Save the plan to sandbox/answers/cc7-plan.md.",
  "Pick the first refinement technique for Task C (interview, examples, or test-first) and record it.",
  "Optional: run Task A directly and see how little ceremony it needs.",
 ],
 "verify": "The plan-mode flag spelling can vary: check `claude --help`."},
"cc8": {
 "story": "Your team workflow works. Now the organisation wants it to run unattended in CI and to be installable by every team, safely.",
 "goal": "Permission rules, a CI mode decision, a plugin draft and a central-vs-team split.",
 "steps": [
  "Write sandbox/.claude/settings.json with permissions.deny (read of .env, Bash rm -rf style) and permissions.allow (tests only). Do not allow blanket Bash.",
  "Fill in sandbox/answers/cc8.md: CI permission mode with rationale, what managed settings enforce centrally, what teams own, and which control keeps a human accountable for AI-generated code.",
  "Draft sandbox/plugin/: .claude-plugin/plugin.json, skills/<name>/SKILL.md, commands/*.md, hooks/hooks.json, .mcp.json. Components sit at the plugin root.",
  "Reference bundled scripts with ${CLAUDE_PLUGIN_ROOT}. Reuse ideas from missions 3, 4 and 6.",
  "Managed settings are written by admins to a system path. This mission only DESCRIBES them. Do not create files under /Library.",
 ],
 "verify": "Plugin manifest fields, ${CLAUDE_PLUGIN_ROOT}, permission rule syntax, the dontAsk/auto mode names and the managed-settings path are all VERIFY items. Check the docs for your version."},
}

HINTS = {
"cc1": ["/memory lists loaded memory files. Run it inside claude, started from the sandbox folder.",
        "The import line is just @ followed by a relative path, such as @docs/standards/coding-standards.md.",
        "Project CLAUDE.md = team (committed). CLAUDE.local.md = you, this project. ~/.claude/CLAUDE.md = you, all projects.",
        "answers: shared-with-team: ./CLAUDE.md ; personal-this-project-only: ./CLAUDE.local.md ; missing-rules-cause: user level."],
"cc2": ["Frontmatter is a block between two lines of ---, with `paths:` as a key.",
        "In a glob, ** matches any number of folders, so **/*.test.tsx finds tests at every depth.",
        "For Terraform: terraform/**/* covers nested module files too.",
        "Subdirectory CLAUDE.md files only apply to that directory. Test files spread across the codebase need path rules."],
"cc3": ["Commands: .claude/commands/<name>.md gives /<name>. $ARGUMENTS is replaced by what you type after it.",
        "Skills: .claude/skills/<name>/SKILL.md with frontmatter between --- lines.",
        "context: fork runs the skill in a separate sub-agent so its verbose output stays out of your main chat.",
        "Read-only means allowed-tools: Read, Grep, Glob. No Write, Edit or Bash."],
"cc4": ["Run the check first; it tells you which part fails. The handshake already works in the skeleton.",
        "A description should answer: what do I get back, what input, when do I use this, when do I use the OTHER tool instead.",
        "Error text must be a JSON string: {\"errorCategory\": \"validation\", \"isRetryable\": false, \"message\": \"...\"} inside the normal content array, with isError true.",
        "Resources: add an entry to RESOURCES with uri/name/mimeType, return it from read_resource, and add \"resources\": {} to capabilities.",
        ".mcp.json: {\"mcpServers\": {\"parcel\": {\"command\": \"python3\", \"args\": [\"mcp/parcel_server.py\"], \"env\": {\"PARCEL_API_TOKEN\": \"${PARCEL_API_TOKEN}\"}}}}"],
"cc5": ["Print mode: claude -p \"prompt\" runs once and exits. Add --output-format json for a JSON envelope.",
        "The schema root must be an object: {\"type\":\"object\",\"properties\":{\"findings\":{\"type\":\"array\",\"items\":{...}}}}",
        "Pass the schema text: --json-schema \"$(cat review-schema.json)\". Check `claude --help` if your version differs.",
        "Pre-approve tools (--allowedTools \"Read,Grep,Glob\") so nothing waits for a permission prompt. Redirect stdout into answers/cc5.json.",
        "Duplicate comments: load prior-findings.json, put it in the prompt and instruct 'do not report these again'."],
"cc6": ["Hook scripts read one JSON object from stdin: tool_name and tool_input.file_path are what you need.",
        "Exit code 2 from a PreToolUse hook blocks the call and shows stderr to Claude. Exit 0 allows it.",
        "Use os.path.realpath on both the incoming path and the protected path, so ../ tricks fail.",
        "settings.json shape: hooks -> PreToolUse -> [ {matcher: \"Edit|Write|MultiEdit\", hooks: [ {type: \"command\", command: \"python3 \\\"$CLAUDE_PROJECT_DIR/.claude/hooks/protect.py\\\"\"} ] } ]"],
"cc7": ["Ask: is the scope clear, and is there more than one valid approach?",
        "A: one file, clear stack trace. B: many files, a migration. C: several valid designs, nobody has decided.",
        "Plan mode for B and C. Plan first, then execute directly for B is the classic pairing.",
        "For C, the interview pattern has Claude ask you questions before anything is built."],
"cc8": ["Rule syntax: Tool(pattern), for example Read(./.env) and Bash(npm test:*). Deny wins over allow.",
        "Unattended means nobody answers prompts. Which mode denies anything not pre-approved?",
        "Managed settings override user and project settings, so they carry controls teams must not weaken.",
        "Plugin layout: plugin/.claude-plugin/plugin.json plus skills/, commands/, hooks/hooks.json and .mcp.json at the plugin root."],
}


# =========================================================================== SANDBOX

def get_mission(arg):
    s = str(arg).lower().lstrip("cc")
    for m in MISSIONS:
        if str(m["num"]) == s or m["id"] == str(arg).lower():
            return m
    return None


def build_sandbox(mid, reset=False, progress=None):
    """Create or refresh the sandbox for a mission. Archives the sandbox if switching missions."""
    prog = progress if progress is not None else load_progress()
    current = prog.get("current")
    if os.path.isdir(SANDBOX) and (reset or (current and current != mid)):
        if current and current != mid:
            os.makedirs(ARCHIVE, exist_ok=True)
            dest = os.path.join(ARCHIVE, current)
            if os.path.exists(dest):
                shutil.rmtree(dest)
            shutil.move(SANDBOX, dest)
            print("Archived your previous sandbox (%s) to %s" % (current, os.path.relpath(dest, LABS)))
        else:
            shutil.rmtree(SANDBOX)
    os.makedirs(SANDBOX, exist_ok=True)
    copy_tree(os.path.join(TEMPLATES, "base"), SANDBOX, overwrite=False)
    seed = os.path.join(TEMPLATES, mid)
    if os.path.isdir(seed):
        copy_tree(seed, SANDBOX, overwrite=False)
    prog["current"] = mid
    return prog


def apply_solution(mid):
    copy_tree(os.path.join(SOLUTIONS, mid), SANDBOX, overwrite=True)
    for root, _d, files in os.walk(SANDBOX):
        for n in files:
            if n.endswith(".sh"):
                p = os.path.join(root, n)
                os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)


# =========================================================================== COMMANDS

def cmd_list():
    prog = load_progress()
    print("Claude Code missions (sandbox: %s)\n" % os.path.relpath(SANDBOX, os.getcwd()))
    print("%-4s %-24s %-20s %5s %5s  %s" % ("N", "Title", "Exam tasks", "XP", "Min", "Status"))
    total = 0
    for m in MISSIONS:
        st = prog["missions"].get(m["id"], {})
        status = "PASSED  code " + unlock_code(m["id"]) if st.get("passed") else ("started" if st.get("started") else "not started")
        if st.get("passed"):
            total += m["xp"]
        print("%-4d %-24s %-20s %5d %5d  %s" % (m["num"], m["title"], ", ".join(m["tasks"]), m["xp"], m["minutes"], status))
    print("\nXP earned: %d / %d" % (total, sum(m["xp"] for m in MISSIONS)))
    print("Next: python3 claude-code-labs/missions.py start N")


def print_brief(m):
    b = BRIEFS[m["id"]]
    print("=" * 72)
    print("MISSION %d: %s   (%d XP, about %d min)" % (m["num"], m["title"], m["xp"], m["minutes"]))
    print("=" * 72)
    print("\nStory\n  " + b["story"])
    print("\nGoal\n  " + b["goal"])
    print("\nSteps")
    for i, s in enumerate(b["steps"], 1):
        print("  %d. %s" % (i, s))
    print("\nExam tasks this drills")
    for t in m["tasks"]:
        print("  %s  %s" % (t, TASK_NAMES.get(t, "")))
    print("\nVERIFY: " + b["verify"])
    print("\nSandbox: %s" % SANDBOX)
    print("When done: python3 claude-code-labs/missions.py check %d     (stuck? hint %d)" % (m["num"], m["num"]))


def cmd_start(m, reset):
    prog = build_sandbox(m["id"], reset=reset)
    st = prog["missions"].setdefault(m["id"], {})
    st.setdefault("started", now())
    save_progress(prog)
    print_brief(m)


def cmd_check(m):
    if not os.path.isdir(SANDBOX):
        print("No sandbox yet. Run: python3 claude-code-labs/missions.py start %d" % m["num"])
        return 1
    prog = load_progress()
    if prog.get("current") not in (None, m["id"]):
        print("Note: the sandbox is currently set up for %s. Run `start %d` to switch (your work is archived)." % (prog["current"], m["num"]))
    print("Checking mission %d: %s\n" % (m["num"], m["title"]))
    rep = Report()
    CHECKS[m["id"]](rep)
    rep.print()
    if rep.passed:
        code = unlock_code(m["id"])
        st = prog["missions"].setdefault(m["id"], {})
        st["passed"] = True
        st["passed_at"] = now()
        save_progress(prog)
        print("\nMISSION COMPLETE! +%d XP" % m["xp"])
        print("Unlock code: %s" % code)
        print("Enter it in the study app to claim the mission.")
        return 0
    fails = sum(1 for k, _, _ in rep.items if k == "fail")
    print("\n%d check(s) not passing yet. Fix them and run check again, or use: hint %d" % (fails, m["num"]))
    return 1


def cmd_hint(m, show_all=False):
    hints = HINTS[m["id"]]
    prog = load_progress()
    st = prog["missions"].setdefault(m["id"], {})
    used = st.get("hints", 0)
    if show_all:
        for i, h in enumerate(hints, 1):
            print("Hint %d/%d: %s" % (i, len(hints), h))
        return
    if used >= len(hints):
        print("No more hints. Replaying them all:")
        for i, h in enumerate(hints, 1):
            print("  %d. %s" % (i, h))
        return
    print("Hint %d/%d: %s" % (used + 1, len(hints), hints[used]))
    st["hints"] = used + 1
    save_progress(prog)


# =========================================================================== SELFTEST

def cmd_selftest():
    global SANDBOX, PROGRESS_FILE, ARCHIVE
    real = (SANDBOX, PROGRESS_FILE, ARCHIVE)
    tmp = tempfile.mkdtemp(prefix="cclabs-selftest-")
    SANDBOX, PROGRESS_FILE, ARCHIVE = os.path.join(tmp, "sandbox"), os.path.join(tmp, "progress.json"), os.path.join(tmp, "archive")
    failures = []
    try:
        # unlock code sanity (fixed vector computed from the spec: FNV-1a 32 over "id:claude-architect-academy")
        for m in MISSIONS:
            code = unlock_code(m["id"])
            if not re.match(r"^CC\d-[0-9A-F]{8}$", code):
                failures.append("bad unlock code format for %s" % m["id"])
        if fnv1a32(b"a") != 0xE40C292C:
            failures.append("FNV-1a implementation wrong")
        # unit tests for helpers
        assert glob_match("**/*.test.tsx", "Button.test.tsx") and glob_match("**/*.test.tsx", "a/b/c.test.tsx")
        assert not glob_match("**/*.test.tsx", "a/b.test.ts") and glob_match("terraform/**/*", "terraform/modules/q/main.tf")
        assert not glob_match("terraform/**/*", "docs/terraform-notes.md") and glob_match("src/**/*.{ts,tsx}", "src/a/b.tsx")
        meta, _ = parse_frontmatter('---\npaths: ["a/*.x", \'b\']\nname: n\nflag: true\nlist:\n  - one\n  - "two"\n---\nbody')
        assert meta == {"paths": ["a/*.x", "b"], "name": "n", "flag": True, "list": ["one", "two"]}, meta
        for m in MISSIONS:
            mid = m["id"]
            if mid not in CHECKS or mid not in BRIEFS or mid not in HINTS:
                failures.append("%s missing check/brief/hint" % mid)
                continue
            prog = {"current": None, "missions": {}}
            build_sandbox(mid, reset=True, progress=prog)
            fresh = Report()
            CHECKS[mid](fresh)
            if fresh.passed:
                failures.append("%s: check PASSED on a fresh sandbox (should fail)" % mid)
            if mid == "cc4" and not any(k == "ok" and msg.startswith("Handshake") for k, msg, _ in fresh.items):
                failures.append("cc4: skeleton handshake did not work")
            apply_solution(mid)
            rep = Report()
            CHECKS[mid](rep)
            if not rep.passed:
                failures.append("%s: reference solution failed:" % mid)
                for k, msg, teach in rep.items:
                    if k == "fail":
                        failures.append("    - %s | %s" % (msg, teach[:160]))
            status = "ok" if (not fresh.passed and rep.passed) else "PROBLEM"
            print("  %-4s fresh fails, solution passes: %s" % (mid, status))
        # mutation tests: wrong solutions must fail
        def mutate(mid, relpath, old, new):
            build_sandbox(mid, reset=True, progress={"current": None, "missions": {}})
            apply_solution(mid)
            p = sb(relpath)
            with open(p, encoding="utf-8") as f:
                t = f.read()
            assert old in t, (mid, relpath, old)
            with open(p, "w", encoding="utf-8") as f:
                f.write(t.replace(old, new))
            rep = Report()
            CHECKS[mid](rep)
            return rep.passed
        mutants = [
            ("cc2", ".claude/rules/testing.md", '"**/*.test.tsx"', '"src/*.test.tsx"'),
            ("cc2", ".claude/rules/terraform.md", "terraform/**/*", "**/*terraform*"),
            ("cc3", ".claude/skills/codebase-map/SKILL.md", "allowed-tools: Read, Grep, Glob", "allowed-tools: Read, Grep, Glob, Write"),
            ("cc5", "ci-review.sh", "claude -p", "claude"),
            ("cc6", ".claude/hooks/protect.py", "sys.exit(2)", "sys.exit(0)"),
            ("cc6", ".claude/hooks/protect.py", "os.path.realpath(path if", "(path if"),
            ("cc8", "answers/cc8.md", "ci-permission-mode: dontAsk", "ci-permission-mode: bypassPermissions"),
            ("cc4", ".mcp.json", "${PARCEL_API_TOKEN}\"\n", "sk-abcdefghijkl\"\n"),
            ("cc4", "mcp/parcel_server.py", '"isRetryable": retryable', '"isRetryable": "maybe"'),
        ]
        for mid, rel, old, new in mutants:
            try:
                if mutate(mid, rel, old, new):
                    failures.append("mutant %s %s (%s) was accepted but should fail" % (mid, rel, old[:30]))
                else:
                    print("  mutant %s %-40s rejected: ok" % (mid, rel))
            except AssertionError as exc:
                failures.append("mutant setup failed: %s" % (exc,))
    finally:
        SANDBOX, PROGRESS_FILE, ARCHIVE = real
        shutil.rmtree(tmp, ignore_errors=True)
    if failures:
        print("\nSELFTEST FAILED")
        for f in failures:
            print("  " + f)
        return 1
    print("\nSELFTEST PASSED: %d missions build, fail fresh, pass with the reference solution." % len(MISSIONS))
    return 0


# =========================================================================== MAIN

def main(argv):
    if len(argv) <= 1 or argv[1] in ("list", "-h", "--help"):
        if len(argv) > 1 and argv[1] in ("-h", "--help"):
            print(__doc__)
            return 0
        cmd_list()
        return 0
    cmd = argv[1]
    if cmd == "selftest":
        return cmd_selftest()
    if cmd in ("start", "check", "hint"):
        if len(argv) < 3:
            print("Usage: missions.py %s N" % cmd)
            return 2
        m = get_mission(argv[2])
        if not m:
            print("Unknown mission %r. Run without arguments to list them." % argv[2])
            return 2
        if cmd == "start":
            cmd_start(m, "--reset" in argv)
        elif cmd == "check":
            return cmd_check(m)
        else:
            cmd_hint(m, "--all" in argv)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
