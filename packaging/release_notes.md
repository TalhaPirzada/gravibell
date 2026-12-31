Gravibell tells you when a Google Antigravity agent needs approval for a command, asks a question, finishes or fails.

This project used to be called **Antigravity Desktop Notifier**. The command is still `agy-notify`, and your settings and history carry over.

## Update if you use Windows

- **Security fix (Windows).** Alert text was placed inside a PowerShell script, so a command or question written by an agent could run on your computer when the alert appeared. The text is now passed as plain data and is never run. Every earlier Windows version is affected.

## Fixed

- **Windows alerts now appear.** The script behind them stopped with an error before anything was shown. Alerts now also carry Gravibell's name and icon, and `agy-notify doctor` checks that they can be shown.
- **Webhooks now arrive.** Alerts for Slack, Discord and ntfy were cut off before they were sent. Each service now also gets the message format it expects.
- **One version of the code.** The downloads and the installers now run the same code.

## Download

| System | File |
|---|---|
| Mac with Apple silicon | `agy-notify-v1.0.1-macos-arm64.tar.gz` |
| Windows 10 or 11, 64-bit | `agy-notify-v1.0.1-windows-x86_64.zip` |
| Linux, 64-bit | `agy-notify-v1.0.1-linux-x86_64.tar.gz` |

Unpack the file somewhere permanent, open a terminal in that folder and run `./agy-notify install` (`.\agy-notify.exe install` on Windows). Then run `./agy-notify test all` to see each alert.

**Updating?** Replace the old folder with the new one and run `install` again.

The apps aren't signed, so your system may block the first start:

- **Mac:** in the unpacked folder, run `xattr -dr com.apple.quarantine .` to allow both `agy-notify` and its small notifier app.
- **Windows:** choose **More info → Run anyway**.

Gravibell is an unofficial project and isn't affiliated with Google.
