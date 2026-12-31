<div align="center">

<img src="docs/screenshots/icon.png" alt="Gravibell" width="112" />

# Gravibell

**Know the moment your Antigravity agent needs you.**  
Desktop alerts with sound for **macOS**, **Windows** and **Linux**, with optional forwarding to Slack, Discord or ntfy.

[![Platforms](https://img.shields.io/badge/platforms-macOS%20%7C%20Windows%20%7C%20Linux-2563eb)](#-platform-dispatch-matrix)
[![Dependencies](https://img.shields.io/badge/dependencies-zero%20external-10b981)](#-what-it-does)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776ab)](#-installation)

[What it does](#-what-it-does) • [Download](#-download-prebuilt-binaries) • [Install](#-installation) • [Commands](#-cli-reference) • [Settings](#-configuration)

</div>

---

When you run several Google Antigravity agents at once, one of them can sit waiting for an answer while you work in another window. Gravibell shows an alert when an agent:

- **asks to run a command outside the sandbox**
- **asks you a question**
- **finishes its turn**
- **stops with an error** or reaches its step limit

![agy-notify doctor reporting that every check passed](docs/screenshots/doctor.svg)

> Gravibell is an unofficial project and isn't affiliated with Google. It used to be called *Antigravity Desktop Notifier*; the command is still `agy-notify`.

### Doesn't Antigravity have notifications already?

Yes. Antigravity can show system notifications and play a sound (**Preferences → Notifications**). Gravibell is for when you want more control: quiet hours, forwarding to Slack, Discord or ntfy, spoken alerts, a different sound for each kind of alert on macOS, and a history you can look back through. If you use both, turn the built-in ones off so you don't get two alerts.

---

## ✨ What it does

- **Nothing runs in the background.** Antigravity starts `agy-notify` through its own hooks, before each tool call and when an agent stops.
- **It never approves anything for you.** Gravibell answers every tool call with `allow`, which in Antigravity means "carry on with the normal permission checks".
- **Nothing extra to install.** It uses only Python's standard library and what your system already has.
- **Keeps the noise down.** Repeated alerts are skipped, and quiet hours mute the sound.
- **Checks itself.** `agy-notify doctor` finds setup problems, and `agy-notify history` lists past alerts.

| Alert | Hook | When |
| :--- | :--- | :--- |
| **Permission Required** | `PreToolUse` | A command asks to run outside the sandbox. To be told about every tool call, set `notify_on_all_commands` to `true`. |
| **Input Needed** | `PreToolUse` | The agent uses `ask_question` |
| **Task Completed** | `Stop` | The agent finished its turn |
| **Execution Error** | `Stop` | The agent stopped with an error or reached its step limit |

Alert history and settings stay on your computer, in `~/.config/antigravity-notifier`. Alert text leaves it only if you set a webhook.

---

## 📦 Download Prebuilt Binaries

Prebuilt standalone executables are attached to every [GitHub Release](../../releases):

| Platform | Release Archive |
| :--- | :--- |
| **macOS** (Apple Silicon, `arm64`) | `agy-notify-<version>-macos-arm64.tar.gz` |
| **Windows** (`x86_64`) | `agy-notify-<version>-windows-x86_64.zip` |
| **Linux** (`x86_64`) | `agy-notify-<version>-linux-x86_64.tar.gz` |

Each archive includes a `.sha256` checksum. Unpack it somewhere permanent and run `./agy-notify install` (`.\agy-notify.exe install` on Windows). Keep the `assets/` folder (and `bin/Antigravity Notifier.app` on macOS) next to the executable.

The apps aren't signed, so your system may block the first start:

- **macOS:** in the unpacked folder, run `xattr -dr com.apple.quarantine .` to allow both `agy-notify` and its small notifier app.
- **Windows:** choose **More info → Run anyway**.

---

## 🚀 Installation

### macOS / Linux

Run inside the repository root:

```bash
chmod +x install.sh && ./install.sh
```

### Windows (PowerShell)

Run inside the repository root:

```powershell
.\install.ps1
```

The installer registers the lifecycle hook in `~/.gemini/config/hooks.json` (backing up any existing file to `hooks.json.bak`), runs `agy-notify doctor`, and dispatches a live test notification.

---

## 🖥 Platform Dispatch Matrix

| Platform | Notification Dispatcher | Icon Strategy | Audio Subsystem |
| :--- | :--- | :--- | :--- |
| **macOS** | Native Notification Center via `Antigravity Notifier.app` | Embedded `AppIcon.icns` bundle | `/usr/bin/afplay` (`Glass`, `Hero`, `Ping`, `Basso`) |
| **Windows** | WinRT XML Toast via PowerShell | `<image placement="appLogoOverride" src="icon.png"/>` | Windows System Sound Events (`ms-winsoundevent`) |
| **Linux** | Freedesktop `notify-send` | `notify-send -i assets/icon.png` | `paplay` (PulseAudio), `pw-play` (PipeWire), `aplay` |

---

## 🛠 CLI Reference

### Verification & Telemetry

```bash
# Run full environment and hook diagnostics
agy-notify doctor

# Display hook registration status and active configuration
agy-notify status

# View aggregate delivery rate and event counts
agy-notify metrics

# View recent alerts. LATENCY is the time taken to hand the alert to your system.
agy-notify history --limit 20
```

### Testing Notifications

```bash
# Dispatch all 4 sample lifecycle notifications sequentially
agy-notify test all

# Dispatch an individual event type
agy-notify test permission
agy-notify test input
agy-notify test complete
agy-notify test error
```

### Hook Management

```bash
# Register globally across all workspaces (~/.gemini/config/hooks.json)
agy-notify install

# Register scoped to the current workspace (.agents/hooks.json)
agy-notify install --workspace

# Remove registered hook
agy-notify uninstall
```

---

## ⚙ Configuration

Settings are persisted at `~/.config/antigravity-notifier/config.json`:

```bash
# Inspect current configuration
agy-notify config list

# Enable quiet hours (mute audio from 22:00 to 08:00)
agy-notify config set quiet_hours.enabled true
agy-notify config set quiet_hours.start 22:00
agy-notify config set quiet_hours.end 08:00

# Forward alerts to Slack, Discord, ntfy or any address that accepts JSON
agy-notify config set webhook_url "https://hooks.slack.com/services/..."
agy-notify config set webhook_url "https://discord.com/api/webhooks/..."
agy-notify config set webhook_url "https://ntfy.sh/your-secret-topic"

# Your own ntfy server, if its address doesn't start with "ntfy."
agy-notify config set webhook_type ntfy

# Stop forwarding
agy-notify config set webhook_url ""

# Enable spoken voice announcements
agy-notify config set voice_enabled true

# Automatically focus the Antigravity IDE window on notification
agy-notify config set focus_window_on_alert true

# Adjust duplicate event suppression cooldown (seconds)
agy-notify config set cooldown_seconds 5
```

Forwarded alerts contain the alert text, which can include a command or a question from your agent. On ntfy.sh, anyone who knows a topic's name can read it, so choose one that's hard to guess. If an alert can't be delivered, the reason is in `~/.config/antigravity-notifier/notifier.log`.

---

## 🧹 Uninstallation

### macOS / Linux

```bash
chmod +x uninstall.sh && ./uninstall.sh
```

### Windows (PowerShell)

```powershell
.\uninstall.ps1
```

Both uninstallers remove the hook entry from `~/.gemini/config/hooks.json` (and workspace `.agents/hooks.json` if present or specified via `--workspace` / `-Workspace`), delete the `~/.local/bin/agy-notify` symlink, remove configuration/logs/history in `~/.config/antigravity-notifier`, and clean up temporary runtime files. Pass `--keep-config` (macOS/Linux) or `-KeepConfig` (Windows) to preserve `~/.config/antigravity-notifier`.

---

## 📁 Project Structure

```text
.
├── assets/                       # Branded icons (icon.png, icon.icns, icon.ico)
├── bin/
│   ├── agy-notify                # CLI entrypoint and lifecycle hook handler
│   ├── agy-notify.bat            # Windows cmd launcher
│   └── Antigravity Notifier.app/ # macOS branded Notification Center applet
├── docs/
│   ├── media/                    # Demo video from before the rename
│   └── screenshots/              # Images
├── packaging/                    # Release entry point, smoke test and release notes
├── src/agy_notify/
│   ├── backends/                 # Platform backends (macos.py, windows.py, linux.py)
│   ├── cli.py                    # CLI commands & argument parser
│   ├── config.py                 # Config schema & persistence
│   ├── cooldown.py               # Duplicate suppression window
│   ├── doctor.py                 # System & hook diagnostic suite
│   ├── hooks.py                  # Antigravity PreToolUse / Stop stdin/stdout handler
│   ├── installer.py              # Safe hooks.json registration with backups
│   ├── metrics.py                # JSONL audit ledger & delivery telemetry
│   ├── notifier.py               # Core notification orchestrator
│   ├── quiet.py                  # Quiet hours schedule evaluator
│   └── webhook.py                # Slack, Discord, ntfy and generic webhooks
├── install.sh / install.ps1      # Automated installers
├── uninstall.sh / uninstall.ps1  # Automated uninstallers
└── test_suite.py                 # Tests
```

---

## 🧪 Running Tests & Cutting Releases

```bash
python test_suite.py
```

Every push is tested and built on macOS, Windows and Linux. A push to `main` also updates the [newest build](../../releases/tag/latest), and a version tag publishes a numbered release. Update `packaging/release_notes.md` and the version in `src/agy_notify/__init__.py` and `plugin.json` first:

```bash
git tag v1.0.1
git push origin v1.0.1
```
