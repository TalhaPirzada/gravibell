"""Webhook forwarding to Slack, Discord, ntfy or any HTTP endpoint.

A hook process ends as soon as it has answered Antigravity, which would cut off
a request made from one of its threads. The request is therefore made by a
separate ``agy-notify send-webhook`` process that outlives the hook.
"""

from __future__ import annotations

import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from . import __version__
from .backends.common import spawn
from .paths import is_frozen, path_exists, project_root

SEND_COMMAND = "send-webhook"
URL_VARIABLE = "AGY_WEBHOOK_URL"
BODY_VARIABLE = "AGY_WEBHOOK_BODY"
TIMEOUT_SECONDS = 15
DISCORD_LIMIT = 2000
DISCORD_HOSTS = ("discord.com", "discordapp.com")
SYSTEM_CA_FILES = (
    "/etc/ssl/cert.pem",
    "/etc/ssl/certs/ca-certificates.crt",
    "/etc/pki/tls/certs/ca-bundle.crt",
    "/etc/ssl/ca-bundle.pem",
)

Alert = dict[str, str]
Request = tuple[str, dict[str, Any]]


def is_valid_url(url: object) -> bool:
    """Return whether ``url`` is a usable HTTP(S) webhook endpoint."""
    if not isinstance(url, str):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.hostname)


def detect_service(url: str) -> str:
    """Return ``slack``, ``discord``, ``ntfy`` or ``generic`` for ``url``."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if host == "hooks.slack.com":
        return "slack"
    if any(host == name or host.endswith(f".{name}") for name in DISCORD_HOSTS):
        return "slack" if parts.path.rstrip("/").endswith("/slack") else "discord"
    if host.startswith("ntfy."):
        return "ntfy"
    return "generic"


def _slack_escape(text: str) -> str:
    """Escape Slack's control characters, so text cannot mention or link."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _slack(url: str, alert: Alert) -> Request:
    """Format ``alert`` for a Slack incoming webhook."""
    heading = _slack_escape(f"{alert['title']} - {alert['subtitle']}")
    return url, {"text": f"*{heading}*\n{_slack_escape(alert['message'])}"}


def _discord(url: str, alert: Alert) -> Request:
    """Format ``alert`` for a Discord webhook, with mentions switched off."""
    content = f"**{alert['title']} - {alert['subtitle']}**\n{alert['message']}"
    return url, {"content": content[:DISCORD_LIMIT], "allowed_mentions": {"parse": []}}


def _ntfy(url: str, alert: Alert) -> Request:
    """Format ``alert`` for ntfy, which takes JSON at the server's root URL."""
    parts = urlsplit(url)
    root, _, topic = parts.path.rstrip("/").rpartition("/")
    body = {
        "topic": topic,
        "title": f"{alert['title']} - {alert['subtitle']}",
        "message": alert["message"],
    }
    return urlunsplit(parts._replace(path=f"{root}/")), body


def _generic(url: str, alert: Alert) -> Request:
    """Format ``alert`` as plain JSON for any other endpoint."""
    text = f"{alert['title']} - {alert['subtitle']}\n{alert['message']}"
    return url, {"source": "antigravity-notifier", **alert, "text": text}


FORMATS: dict[str, Callable[[str, Alert], Request]] = {
    "slack": _slack,
    "discord": _discord,
    "ntfy": _ntfy,
    "generic": _generic,
}


def build_request(url: str, alert: Alert, service: str = "auto") -> Request:
    """Return the URL and JSON body that deliver ``alert`` to ``service``."""
    formatter = FORMATS.get(service) or FORMATS[detect_service(url)]
    return formatter(url, alert)


def ssl_context() -> ssl.SSLContext:
    """Return a verifying TLS context that finds the system's certificates.

    The packaged app looks for certificates where they were on the build
    machine, so the usual system locations are added when that finds none.
    """
    context = ssl.create_default_context()
    if context.cert_store_stats()["x509_ca"]:
        return context
    for name in SYSTEM_CA_FILES:
        if path_exists(Path(name)):
            context.load_verify_locations(cafile=name)
            break
    return context


def post_json(url: str, body: str) -> str:
    """POST ``body`` as JSON; return ``""`` on success or the reason it failed."""
    request = urllib.request.Request(
        url,
        data=body.encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": f"Gravibell/{__version__}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            request, timeout=TIMEOUT_SECONDS, context=ssl_context()
        ):
            return ""
    except urllib.error.HTTPError as error:
        return f"the server answered HTTP {error.code}"
    except (OSError, ValueError) as error:
        return str(error) or type(error).__name__


def _own_command() -> list[str]:
    """Return the command that starts this program again."""
    if is_frozen():
        return [sys.executable]
    return [sys.executable, str(project_root() / "bin" / "agy-notify")]


def dispatch_webhook(url: object, alert: Alert, service: str = "auto") -> bool:
    """Start sending ``alert`` in the background; return whether it started."""
    if not isinstance(url, str) or not is_valid_url(url):
        return False
    target, body = build_request(url, alert, service)
    variables = {
        URL_VARIABLE: target,
        BODY_VARIABLE: json.dumps(body),
        # The packaged app must unpack its own copy, not share the hook's.
        "PYINSTALLER_RESET_ENVIRONMENT": "1",
    }
    return spawn([*_own_command(), SEND_COMMAND], variables, detached=True)


def send_from_environment() -> str:
    """Send the request described by the environment; return why it failed, if so."""
    url = os.environ.get(URL_VARIABLE, "")
    if not is_valid_url(url):
        return f"{URL_VARIABLE} is not set"
    return post_json(url, os.environ.get(BODY_VARIABLE, "{}"))
