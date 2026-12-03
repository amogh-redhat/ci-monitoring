#!/usr/bin/env python3
"""Local dev server that serves static files and provides a /api/sync endpoint."""

import http.server
import json
import os
import subprocess
import sys
import threading

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
DOCS_DIR = os.path.join(PROJECT_DIR, "docs")
PORT = 8080

sync_lock = threading.Lock()
sync_status = {"running": False, "last_result": None, "last_time": None}


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DOCS_DIR, **kwargs)

    def do_POST(self):
        if self.path == "/api/sync":
            self.handle_sync()
        else:
            self.send_error(404)

    def do_GET(self):
        if self.path == "/api/sync/status":
            self.send_json(sync_status)
        else:
            super().do_GET()

    def handle_sync(self):
        if not sync_lock.acquire(blocking=False):
            self.send_json({"ok": False, "error": "Sync already in progress"}, status=409)
            return

        sync_status["running"] = True
        self.send_json({"ok": True, "message": "Sync started"})

        def run_sync():
            try:
                result = subprocess.run(
                    [sys.executable, "-I", os.path.join(SCRIPT_DIR, "agent.py"),
                     "run", "--print-summary", "--save-report", "--no-slack"],
                    capture_output=True, text=True, timeout=600,
                    cwd=PROJECT_DIR,
                )
                from datetime import datetime
                sync_status["last_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if result.returncode == 0:
                    sync_status["last_result"] = "success"
                else:
                    sync_status["last_result"] = "error"
                    print(f"Sync stderr: {result.stderr[-500:]}", file=sys.stderr)
            except subprocess.TimeoutExpired:
                sync_status["last_result"] = "timeout"
            except Exception as e:
                sync_status["last_result"] = f"error: {e}"
            finally:
                sync_status["running"] = False
                sync_lock.release()

        threading.Thread(target=run_sync, daemon=True).start()

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        if "/api/" in (args[0] if args else ""):
            super().log_message(fmt, *args)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="CI Monitoring local server")
    parser.add_argument("--port", type=int, default=PORT)
    opts = parser.parse_args()

    server = http.server.ThreadingHTTPServer(("", opts.port), Handler)
    print(f"Serving dashboard at http://localhost:{opts.port}")
    print(f"Sync endpoint:      POST http://localhost:{opts.port}/api/sync")
    print(f"Press Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
