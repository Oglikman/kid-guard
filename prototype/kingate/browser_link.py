"""Records that the browser extension reached the app, so setup can check the connection (PRD F20); only the time and the Incognito answer are kept."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import config


def record(path: Path, incognito: bool, now: float | None = None) -> None:
    """Saves when the extension was last heard from and whether it is allowed in Incognito, ignoring write errors."""
    p = Path(path)
    tmp = p.with_name(p.name + ".tmp")
    try:
        tmp.write_text(json.dumps({"ts": time.time() if now is None else now, "incognito": incognito}))
        os.replace(tmp, p)
    except OSError:
        pass   # a missed record only means setup keeps waiting


def read(path: Path, now: float | None = None) -> tuple:
    """Returns (connected recently, allowed in Incognito); anything missing, old or damaged counts as not connected."""
    now = time.time() if now is None else now
    try:
        data = json.loads(Path(path).read_text())
        age = now - float(data["ts"])
        incognito = data["incognito"] is True
    except (OSError, ValueError, KeyError, TypeError):
        return False, False
    if not -2.0 <= age <= config.BROWSER_SEEN_MAX_AGE_S:
        return False, False
    return True, incognito
