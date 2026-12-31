"""Gravibell's tests. Run with ``python test_suite.py``; nothing to install."""

import base64
import io
import json
import os
import platform
import re
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent

# Use an empty home folder, so the tests never touch the real settings.
HOME = tempfile.TemporaryDirectory(prefix="gravibell-test-")
os.environ["HOME"] = os.environ["USERPROFILE"] = HOME.name
sys.path.insert(0, str(ROOT / "src"))

from agy_notify import __version__, messages, webhook  # noqa: E402
from agy_notify.backends import windows  # noqa: E402
from agy_notify.config import load_config, save_config, update_config_value  # noqa: E402
from agy_notify.doctor import run_diagnostics  # noqa: E402
from agy_notify.hooks import handle_hook_event  # noqa: E402
from agy_notify.installer import get_hook_entry  # noqa: E402
from agy_notify.metrics import get_history, get_metrics, record_event  # noqa: E402
from agy_notify.notifier import Notifier  # noqa: E402

ALERT = {
    "event": "input",
    "title": "Antigravity",
    "subtitle": "Input Needed",
    "message": "Ship <!channel> & deploy? é 你好 🚀",
    "workspace": "/work/shop",
}


def hostile_text(marker):
    """Return texts that would create ``marker`` if any part of them ran."""
    make = f"New-Item -ItemType File -Force -Path '{marker}'"
    return [
        f"echo $({make})",
        f"pick one\n'@\n{make}\n$x = @'\n",
        f'pick one\n"@\n{make}\n$x = @"\n',
        f"'; {make}; '",
        f"\u2019; {make}; \u2019",
        f'"; {make}; "',
        f"`$({make}) ]]> </text> & <b>",
        "nul \x00 and half a surrogate \ud800 and \ufffe",
    ]


class ConfigTests(unittest.TestCase):
    def test_defaults_and_nested_update(self):
        self.assertEqual(load_config()["sounds"]["complete"], "Hero")
        update_config_value("quiet_hours.start", "21:30")
        self.assertEqual(load_config()["quiet_hours"]["start"], "21:30")
        self.assertEqual(load_config()["quiet_hours"]["end"], "08:00")

    def test_hook_entry(self):
        entry = get_hook_entry("/usr/local/bin/agy-notify")
        self.assertTrue(entry["enabled"])
        self.assertIn("PreToolUse", entry)
        self.assertIn("Stop", entry)

    def test_versions_match(self):
        plugin = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(plugin["version"], __version__)


class HookTests(unittest.TestCase):
    def run_hook(self, payload):
        """Run the hook on ``payload``; return its answer and the notifier mock."""
        raw = payload if isinstance(payload, str) else json.dumps(payload)
        answer = io.StringIO()
        with patch("agy_notify.hooks.Notifier") as notifier, patch(
            "sys.stdin", io.StringIO(raw)
        ), redirect_stdout(answer):
            handle_hook_event()
        return json.loads(answer.getvalue()), notifier.return_value

    def test_question(self):
        call = {"name": "ask_question", "args": {"questions": [{"question": "Staging?"}]}}
        answer, notifier = self.run_hook({"hookEventName": "PreToolUse", "toolCall": call})
        self.assertEqual(answer, {"decision": "allow"})
        notifier.notify_input_needed.assert_called_once()
        self.assertEqual(notifier.notify_input_needed.call_args[1]["question"], "Staging?")

    def test_command_outside_the_sandbox(self):
        args = {"CommandLine": "rm -rf build/", "BypassSandbox": True, "toolSummary": "Clean"}
        call = {"name": "run_command", "args": args}
        answer, notifier = self.run_hook({"hookEventName": "PreToolUse", "toolCall": call})
        self.assertEqual(answer, {"decision": "allow"})
        notifier.notify_permission_required.assert_called_once()
        self.assertEqual(notifier.notify_permission_required.call_args[1]["detail"], "Clean")

    def test_ordinary_command_is_silent(self):
        call = {"name": "run_command", "args": {"CommandLine": "ls"}}
        answer, notifier = self.run_hook({"hookEventName": "PreToolUse", "toolCall": call})
        self.assertEqual(answer, {"decision": "allow"})
        notifier.notify_permission_required.assert_not_called()

    def test_stop_reasons(self):
        for reason, method in (
            ("NO_TOOL_CALL", "notify_task_completed"),
            ("ERROR", "notify_error"),
            ("MAX_INVOCATIONS", "notify_error"),
        ):
            with self.subTest(reason=reason):
                payload = {"hookEventName": "Stop", "terminationReason": reason}
                answer, notifier = self.run_hook(payload)
                self.assertEqual(answer, {})
                getattr(notifier, method).assert_called_once()

    def test_unreadable_input_still_answers(self):
        for raw in ("", "not json", "[]"):
            self.assertEqual(self.run_hook(raw)[0], {"decision": "allow"})


class TextTests(unittest.TestCase):
    def test_clean_text(self):
        self.assertEqual(messages.clean_text("a\r\nb\x00c\td"), "a b c d")
        self.assertEqual(messages.clean_text("half \ud800"), "half ?")
        self.assertEqual(messages.clean_text("é 你好 👨‍💻"), "é 你好 👨‍💻")
        self.assertLessEqual(len(messages.clean_text("x" * 9000)), messages.TEXT_LIMIT + 3)


class WindowsAlertTests(unittest.TestCase):
    def send(self, text, **settings):
        """Send ``text`` through the Windows backend; return the ``spawn`` calls."""
        notifier = Notifier({"cooldown_seconds": 0, "custom_title": text, **settings})
        notifier.os_type = "Windows"
        with patch("agy_notify.backends.windows.spawn") as spawn, patch(
            "agy_notify.backends.windows.register_app"
        ):
            notifier.notify_input_needed(text, "C:/shop")
        return [call[0] for call in spawn.call_args_list]

    def test_text_never_becomes_part_of_a_script(self):
        for text in hostile_text("marker"):
            with self.subTest(text=text):
                toast, speech = self.send(text, voice_enabled=True)
                self.assertEqual(toast[0], [*windows.POWERSHELL, windows.SHOW_SCRIPT])
                self.assertEqual(speech[0], [*windows.POWERSHELL, windows.SPEAK_SCRIPT])
                shown = ElementTree.fromstring(toast[1][windows.TOAST_VARIABLE]).iter("text")
                want = messages.clean_text(f"Agent prompt: {text} in [shop]")
                self.assertEqual([item.text for item in shown][1], want)

    @unittest.skipUnless(platform.system() == "Windows", "needs Windows PowerShell")
    def test_powershell_treats_hostile_text_as_data(self):
        marker = Path(HOME.name) / "marker"
        report = (
            "$text = $doc.GetElementsByTagName('text').Item(1).InnerText\n"
            "[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text))"
        )
        for text in hostile_text(marker):
            with self.subTest(text=text):
                (_, variables), = self.send(text)
                result = subprocess.run(
                    [*windows.POWERSHELL, windows.LOAD_SCRIPT + report],
                    env={**os.environ, **variables},
                    capture_output=True, text=True, timeout=90, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                shown = base64.b64decode(result.stdout).decode("utf-8")
                self.assertEqual(shown, messages.clean_text(f"Agent prompt: {text} in [shop]"))
                self.assertFalse(marker.exists(), "text from the agent was executed")


    @unittest.skipUnless(platform.system() == "Windows", "needs Windows")
    def test_app_registration(self):
        import winreg

        windows.register_app()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, windows.APP_KEY) as key:
            self.assertEqual(winreg.QueryValueEx(key, "DisplayName")[0], "Gravibell")
            self.assertTrue(Path(winreg.QueryValueEx(key, "IconUri")[0]).is_file())
        self.assertEqual(windows.find_problem(), "")
        windows.unregister_app()
        with self.assertRaises(OSError):
            winreg.OpenKey(winreg.HKEY_CURRENT_USER, windows.APP_KEY)


class WebhookFormatTests(unittest.TestCase):
    def test_slack(self):
        url = "https://hooks.slack.com/services/T/B/X"
        target, body = webhook.build_request(url, ALERT)
        self.assertEqual(target, url)
        self.assertEqual(list(body), ["text"])
        self.assertIn("&lt;!channel&gt; &amp; deploy", body["text"])

    def test_discord(self):
        url = "https://discord.com/api/webhooks/1/abc"
        target, body = webhook.build_request(url, {**ALERT, "message": "@everyone " + "x" * 3000})
        self.assertEqual(target, url)
        self.assertEqual(len(body["content"]), 2000)
        self.assertEqual(body["allowed_mentions"], {"parse": []})
        self.assertEqual(webhook.detect_service(url + "/slack"), "slack")

    def test_ntfy(self):
        target, body = webhook.build_request("https://ntfy.sh/my-topic", ALERT)
        self.assertEqual(target, "https://ntfy.sh/")
        self.assertEqual(body["topic"], "my-topic")
        self.assertEqual(body["message"], ALERT["message"])
        target, body = webhook.build_request("http://nas.local/push/shop", ALERT, "ntfy")
        self.assertEqual((target, body["topic"]), ("http://nas.local/push/", "shop"))

    def test_other_services(self):
        url = "https://example.com/hook"
        target, body = webhook.build_request(url, ALERT)
        self.assertEqual(target, url)
        self.assertEqual({key: body[key] for key in ALERT}, ALERT)
        self.assertEqual(webhook.detect_service("https://notdiscord.com/x"), "generic")

    def test_addresses(self):
        for url in (None, "", "ftp://x/y", "https://", "http://[bad", 5):
            self.assertFalse(webhook.is_valid_url(url), url)

    def test_certificates_are_found_and_checked(self):
        context = webhook.ssl_context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)


class Receiver(BaseHTTPRequestHandler):
    """Records requests, answering only once ``server.release`` is set."""

    def do_POST(self):
        size = int(self.headers["Content-Length"])
        self.server.received.append((self.path, json.loads(self.rfile.read(size))))
        self.server.arrived.release()
        self.server.release.wait(60)
        self.send_response(204)
        self.end_headers()

    def log_message(self, *_args):
        """Keep the test output clean."""


class WebhookDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Receiver)
        self.server.received = []
        self.server.arrived = threading.Semaphore(0)
        self.server.release = threading.Event()
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        port = self.server.server_address[1]
        settings = {"cooldown_seconds": 0, "sound_enabled": False}
        save_config({**settings, "webhook_url": f"http://127.0.0.1:{port}/hook"})
        self.addCleanup(save_config, {})
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.server.release.set)

    def run_hook(self, folder):
        """Run ``agy-notify hook`` as Antigravity does, without showing an alert."""
        payload = {"hookEventName": "Stop", "terminationReason": "NO_TOOL_CALL", "cwd": folder}
        with tempfile.TemporaryDirectory() as no_programs:
            return subprocess.run(
                [sys.executable, str(ROOT / "bin" / "agy-notify"), "hook"],
                input=json.dumps(payload), env={**os.environ, "PATH": no_programs},
                capture_output=True, text=True, timeout=60, check=True,
            ).stdout.strip()

    def test_every_alert_arrives_after_the_hook_has_ended(self):
        # The server has not answered yet when the first hook ends, which shows
        # that a slow service cannot hold the agent up.
        self.assertEqual(self.run_hook("/work/one"), "{}")
        self.assertTrue(self.server.arrived.acquire(timeout=30))
        self.server.release.set()
        for folder in ("/work/two", "/work/three", "/work/four", "/work/five"):
            self.run_hook(folder)
        for _ in range(4):
            self.assertTrue(self.server.arrived.acquire(timeout=30))
        folders = {body["workspace"] for _, body in self.server.received}
        self.assertEqual(folders, {f"/work/{n}" for n in ("one", "two", "three", "four", "five")})

    def test_failure_reasons(self):
        self.assertEqual(webhook.send_from_environment(), "AGY_WEBHOOK_URL is not set")
        self.assertTrue(webhook.post_json("http://127.0.0.1:1/", "{}"))


class ReportTests(unittest.TestCase):
    def test_doctor(self):
        self.assertGreaterEqual(len(run_diagnostics()), 5)

    def test_history_and_metrics(self):
        record_event("test_event", "Title", "Sub", "Msg", "/test", True, 12.5)
        self.assertEqual(get_history(limit=1)[0]["event_type"], "test_event")
        self.assertGreater(get_metrics()["total_events"], 0)

    def test_help_hides_the_internal_command(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "agy-notify"), "--help"],
            capture_output=True, text=True, timeout=60, check=True,
        )
        self.assertTrue(re.search(r"^\s+doctor\b", result.stdout, re.M))
        self.assertNotIn("send-webhook", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
