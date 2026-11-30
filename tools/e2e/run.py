#!/usr/bin/env python3
"""Headless-Chrome smoke test of the web app.

Usage: python3 tools/e2e/run.py
Serves the repo on a free port, opens tools/e2e/index.html (a copy of the app page that also loads e2e.js),
and prints the log the test writes into document.title.
"""
import functools
import http.server
import os
import re
import socketserver
import subprocess
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def main():
    shot = sys.argv[1] if len(sys.argv) > 1 else None
    src = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
    page = src.replace("</body>", '<script src="/tools/e2e/e2e.js"></script></body>')
    page = page.replace('href="', 'href="/web/').replace('src="', 'src="/web/').replace('/web/https', 'https').replace('/web//tools', '/tools')
    page = page.replace("register('sw.js')", "register('/web/sw.js')")
    open(os.path.join(ROOT, "tools", "e2e", "index.html"), "w", encoding="utf-8").write(page)

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=ROOT)
    with socketserver.TCPServer(("127.0.0.1", 0), handler) as httpd:
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        prof = tempfile.mkdtemp(prefix="caa-e2e-")
        url = "http://127.0.0.1:%d/tools/e2e/index.html" % port
        if shot:
            dest = os.path.join(tempfile.gettempdir(), "caa-shot-%s.png" % shot)
            subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--user-data-dir=" + prof, "--window-size=500,1300", "--hide-scrollbars",
                            "--virtual-time-budget=20000", "--screenshot=" + dest, url + "?shot=" + shot],
                           capture_output=True, text=True, timeout=120)
            httpd.shutdown()
            print(dest)
            return 0
        out = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--user-data-dir=" + prof, "--window-size=500,1200",
                              "--virtual-time-budget=90000", "--dump-dom", url],
                             capture_output=True, text=True, timeout=180).stdout
        httpd.shutdown()
    m = re.search(r"<title>(.*?)</title>", out, re.S)
    title = m.group(1) if m else "(no title)"
    for part in title.split(" || "):
        print(part)
    return 0 if title.startswith("DONE") and title.rstrip().endswith("ERRS:") else 1


if __name__ == "__main__":
    sys.exit(main())
