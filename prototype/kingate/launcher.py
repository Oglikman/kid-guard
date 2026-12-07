"""Starts the camera app from the native host: the one place that holds the launch command (PRD F19)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from . import config

_BREAKAWAY_FROM_JOB = 0x01000000   # lets the app outlive a host whose job object the browser kills
_NO_WINDOW = 0x08000000            # no console window
APP_LOG_MAX_BYTES = 200_000


def app_command() -> list[str]:
    """Returns the command that starts the camera app in everyday mode, using pythonw.exe when it exists so no console appears."""
    if config.FROZEN:
        return [str(config.RESOURCE_DIR / "KinGateCamera.exe")]
    python = Path(sys.executable)
    windowless = python.with_name("pythonw.exe")
    return [str(windowless if windowless.exists() else python), "-u", str(config.ROOT / "run.py"), "--everyday"]


def start_app(command: list[str] | None = None, log_path: Path | None = None) -> None:
    """Starts the camera app detached from the browser's pipes, its output going to a log file; raises OSError if it cannot start.

    Starting it while a copy is already running is harmless: the new one fails to get the lock and exits.
    """
    log_path = Path(log_path or config.LIFECYCLE_DIR / "app.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if log_path.stat().st_size > APP_LOG_MAX_BYTES:
            log_path.unlink()
    except OSError:
        pass   # no log yet, or a running app holds it open
    with open(log_path, "ab") as log:
        options = dict(stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=str(config.ROOT))   # stdout of the host carries the browser protocol
        try:
            subprocess.Popen(command or app_command(), creationflags=_NO_WINDOW | _BREAKAWAY_FROM_JOB, **options)
        except PermissionError:   # the surrounding job forbids breaking away
            subprocess.Popen(command or app_command(), creationflags=_NO_WINDOW, **options)
