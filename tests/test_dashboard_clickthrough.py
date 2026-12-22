# Author: Victor Ibhafidon
# Date: 22 December 2026
# Purpose: Headless-browser click-through of every dashboard control.
# Connections: Serves the repo, drives tests/clickthrough.html in Chromium, checks web/app.js.
"""Live dashboard click-through.

Skips cleanly where no Chromium binary exists (for example CI runners
without a browser); the static control contract in
test_metrics_dashboard.py still runs everywhere. Set WATTLINE_CHROMIUM to
point at a specific binary.
"""
import functools
import http.server
import os
import shutil
import subprocess
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def find_chromium() -> str | None:
    env = os.environ.get("WATTLINE_CHROMIUM")
    if env and Path(env).exists():
        return env
    for name in ("chromium", "chromium-browser", "google-chrome", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    cache = Path.home() / ".cache" / "ms-playwright"
    if cache.exists():
        for candidate in sorted(cache.glob("chromium*/**/chrome*"), reverse=True):
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
    return None


class TestDashboardClickthrough(unittest.TestCase):
    def test_every_control_clicks_through(self):
        chromium = find_chromium()
        if chromium is None:
            self.skipTest("no Chromium binary available for click-through")
        handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                    directory=str(ROOT))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{server.server_address[1]}/tests/clickthrough.html"
            proc = subprocess.run(
                [chromium, "--headless", "--no-sandbox", "--disable-gpu",
                 "--virtual-time-budget=15000", "--dump-dom", url],
                capture_output=True, text=True, timeout=90)
        finally:
            server.shutdown()
        dom = proc.stdout
        self.assertIn("CLICKTHROUGH_DONE", dom, proc.stderr[-2000:])
        self.assertIn("failed=0", dom, dom[dom.find("RUNNING"):][-3000:])
        self.assertGreaterEqual(dom.count("PASS "), 20)


if __name__ == "__main__":
    unittest.main()
