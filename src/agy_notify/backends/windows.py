"""Windows backend using PowerShell WinRT toast notifications.

Alert text comes from the agent, so it must never become part of a script. The
scripts below are fixed; the text reaches them through environment variables,
which PowerShell reads as plain data.
"""

from __future__ import annotations

from xml.sax.saxutils import escape

from ..paths import assets_dir, path_exists
from .base import Backend
from .common import spawn

POWERSHELL = ["powershell", "-NoProfile", "-NonInteractive", "-Command"]
TOAST_VARIABLE = "AGY_TOAST_XML"
SPEECH_VARIABLE = "AGY_SPEECH_TEXT"
LOAD_SCRIPT = (
    "$ErrorActionPreference = 'Stop'\n"
    "[Windows.UI.Notifications.ToastNotificationManager, "
    "Windows.UI.Notifications, ContentType = WindowsRuntime] > $null\n"
    "[Windows.Data.Xml.Dom.XmlDocument, "
    "Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null\n"
    "$doc = [Windows.Data.Xml.Dom.XmlDocument]::new()\n"
    f"$doc.LoadXml($env:{TOAST_VARIABLE})\n"
)
SHOW_SCRIPT = LOAD_SCRIPT + (
    "$toast = [Windows.UI.Notifications.ToastNotification]::new($doc)\n"
    "[Windows.UI.Notifications.ToastNotificationManager]"
    "::CreateToastNotifier('Antigravity').Show($toast)"
)
SPEAK_SCRIPT = (
    "Add-Type -AssemblyName System.Speech; "
    "(New-Object System.Speech.Synthesis.SpeechSynthesizer)"
    f".Speak($env:{SPEECH_VARIABLE})"
)
FOCUS_SCRIPT = (
    '$p = Get-Process | Where-Object { $_.MainWindowTitle -like "*Antigravity*" }'
    " | Select-Object -First 1\n"
    "if ($p) {\n"
    "  $sig = '[DllImport(\"user32.dll\")] public static extern bool "
    "SetForegroundWindow(IntPtr hWnd);'\n"
    "  Add-Type -MemberDefinition $sig -Namespace Win32 -Name User32\n"
    "  [Win32.User32]::SetForegroundWindow($p.MainWindowHandle)\n"
    "}"
)


def _icon_xml() -> str:
    """Return the toast ``<image>`` element for the app icon, if the file exists."""
    icon = assets_dir() / "icon.png"
    if not path_exists(icon):
        return ""
    source = escape(str(icon).replace("\\", "/"), {'"': "&quot;"})
    return f'<image placement="appLogoOverride" src="{source}"/>'


def build_toast_xml(title: str, subtitle: str, message: str) -> str:
    """Build the toast document, with all text escaped for XML."""
    header = escape(f"{title} - {subtitle}" if subtitle else title)
    return (
        '<toast><visual><binding template="ToastGeneric">'
        f"<text>{header}</text><text>{escape(message)}</text>{_icon_xml()}"
        "</binding></visual>"
        '<audio src="ms-winsoundevent:Notification.Default"/></toast>'
    )


def notify(title: str, subtitle: str, message: str, sound: str | None) -> None:
    """Show a toast notification; the system sound event replaces ``sound``."""
    del sound
    xml = build_toast_xml(title, subtitle, message)
    spawn([*POWERSHELL, SHOW_SCRIPT], {TOAST_VARIABLE: xml})


def speak(text: str, voice: str) -> None:
    """Speak ``text`` with the .NET speech synthesizer."""
    del voice
    spawn([*POWERSHELL, SPEAK_SCRIPT], {SPEECH_VARIABLE: text})


def focus() -> None:
    """Bring the Antigravity window to the foreground."""
    spawn([*POWERSHELL, FOCUS_SCRIPT])


BACKEND = Backend(notify=notify, speak=speak, focus=focus)
