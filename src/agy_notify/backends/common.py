"""Process helpers shared by the platform backends."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Iterable, Mapping, Sequence
from typing import Any


def _detached_options() -> dict[str, Any]:
    """Return the ``Popen`` options that let a process outlive its parent."""
    if os.name == "nt":
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        return {"stdin": subprocess.DEVNULL, "creationflags": flags}
    return {"stdin": subprocess.DEVNULL, "start_new_session": True}


def spawn(
    command: Sequence[str],
    variables: Mapping[str, str] | None = None,
    detached: bool = False,
) -> bool:
    """Start ``command`` silently without waiting; return whether it launched.

    ``variables`` are added to its environment. A ``detached`` process keeps
    running after this one ends.
    """
    options = _detached_options() if detached else {}
    try:
        subprocess.Popen(
            list(command),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={**os.environ, **(variables or {})},
            **options,
        )
    except OSError:
        return False
    return True


def run_quiet(command: Sequence[str], timeout: float = 5) -> bool:
    """Run ``command`` to completion with captured output; return whether it ran."""
    try:
        subprocess.run(
            list(command), capture_output=True, timeout=timeout, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def first_available(commands: Iterable[Sequence[str]]) -> Sequence[str] | None:
    """Return the first command whose executable is on ``PATH``, if any."""
    for command in commands:
        if shutil.which(command[0]):
            return command
    return None


def quote_applescript(text: str) -> str:
    """Escape ``text`` for embedding inside an AppleScript string literal."""
    return text.replace("\\", "\\\\").replace('"', '\\"')
