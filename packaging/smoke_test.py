"""Check a packaged ``agy-notify``: python smoke_test.py path/to/agy-notify."""

import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ARRIVED = threading.Event()


class Receiver(BaseHTTPRequestHandler):
    """Accepts one webhook."""

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(204)
        self.end_headers()
        ARRIVED.set()

    def log_message(self, *_args):
        """Keep the output clean."""


def main() -> None:
    program = str(Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        env = {**os.environ, "HOME": home, "USERPROFILE": home}

        def run(*arguments, text=None, check=True, **variables):
            return subprocess.run(
                [program, *arguments], input=text, env={**env, **variables},
                capture_output=True, encoding="utf-8", timeout=120, check=check,
            )

        print(run("--version").stdout.strip())
        print(run("doctor").stdout)

        server = HTTPServer(("127.0.0.1", 0), Receiver)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        run("config", "set", "webhook_url", f"http://127.0.0.1:{server.server_address[1]}/")
        event = {"hookEventName": "Stop", "terminationReason": "NO_TOOL_CALL", "cwd": "/shop"}
        assert run("hook", text=json.dumps(event)).stdout.strip() == "{}"
        assert ARRIVED.wait(60), "the webhook never arrived"
        print("Webhook arrived after the hook ended.")

        # Any HTTP answer will do: it proves the certificate was accepted.
        failed = run(
            "send-webhook", check=False,
            AGY_WEBHOOK_URL="https://github.com/robots.txt", AGY_WEBHOOK_BODY="{}",
        )
        assert "HTTP" in failed.stderr, f"HTTPS did not work: {failed.stderr}"
        print("HTTPS works with this system's certificates.")


if __name__ == "__main__":
    main()
