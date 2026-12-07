"""The only way to change who is enrolled: every change needs a permit that a correct parent PIN gives (PRD F9, F18).

Command-line tools (and later the setup wizard) must use these functions instead of writing the face file themselves. This guards the app's own
screens and tools only: someone using the same Windows account can still delete or replace the files, or run other code (PRD section 7).
"""
from __future__ import annotations

import math
from pathlib import Path

from . import config
from .pin import PinGate
from .store import delete_all, load_templates, save_templates

ROLES = ("adult", "child")
MESSAGES = {
    "wrong": "Wrong PIN. Nothing was changed.",
    "no_pin": "No parent PIN is set. The parent must create it first with: py set_pin.py",
    "error": "The PIN file cannot be read or saved, so nothing was changed.",
}
_KEY = object()   # known only to this module, so that only authorize() creates permits


def wait_text(seconds: float) -> str:
    """Returns a waiting time such as '4 minutes 5 seconds', rounded up to whole seconds."""
    minutes, secs = divmod(max(1, math.ceil(seconds)), 60)
    parts = [f"{n} {unit}{'' if n == 1 else 's'}" for n, unit in ((minutes, "minute"), (secs, "second")) if n]
    return " ".join(parts)


def lock_message(seconds: float) -> str:
    """Returns the message for locked PIN entry, saying how long to wait."""
    wait = f"Try again in {wait_text(seconds)}." if seconds > 0 else "You can try again now."
    return f"Too many wrong PINs, so PIN entry is locked. {wait} Nothing was changed."


def refusal_message(result: str, open_gate=PinGate) -> str:
    """Returns what to tell the user when authorize() gave no permit."""
    return lock_message(open_gate().lock_left()) if result == "locked" else MESSAGES[result]


class NotAllowed(Exception):
    """Raised when a change to the enrolled people is attempted without permission."""


class Permit:
    """Proof that the correct parent PIN was just entered."""

    def __init__(self, key=None) -> None:
        """Refuses to be created anywhere except in authorize()."""
        if key is not _KEY:
            raise NotAllowed("a permit needs the correct parent PIN")


def authorize(ask_pin, open_gate=PinGate):
    """Asks for the PIN if one can be tried now, and returns (permit or None, 'ok'/'wrong'/'locked'/'no_pin'/'error')."""
    gate = open_gate()
    status = gate.status()
    if status in ("no_pin", "error"):
        return None, status
    if gate.lock_left() > 0:
        return None, "locked"
    typed = ask_pin()
    result = gate.try_pin(typed)
    gate.granted_until = None   # managing people never counts as the PIN step before a new head-turn attempt
    return (Permit(_KEY), "ok") if result == "ok" else (None, result)


def _require(permit) -> None:
    """Raises NotAllowed unless given a real permit."""
    if not isinstance(permit, Permit):
        raise NotAllowed("the parent PIN is required")


def _store(templates: dict, path: Path) -> None:
    """Saves the people, removing the face file when nobody is left."""
    if templates:
        save_templates(templates, path)
    else:
        delete_all(path)


def save_person(permit, name: str, role: str, embeddings: list, path: Path = config.TEMPLATES_PATH) -> None:
    """Adds a person, or replaces the one with the same name."""
    _require(permit)
    if role not in ROLES or not name.strip() or not embeddings:
        raise ValueError("a person needs a name, a role (adult or child) and face samples")
    templates = load_templates(path)
    templates[name] = {"role": role, "embeddings": embeddings}
    _store(templates, path)


def change_role(permit, name: str, role: str, path: Path = config.TEMPLATES_PATH) -> None:
    """Changes an enrolled person's role."""
    _require(permit)
    if role not in ROLES:
        raise ValueError("the role must be adult or child")
    templates = load_templates(path)
    templates[name]["role"] = role
    _store(templates, path)


def delete_person(permit, name: str, path: Path = config.TEMPLATES_PATH) -> bool:
    """Deletes one enrolled person and returns True if they existed."""
    _require(permit)
    templates = load_templates(path)
    if templates.pop(name, None) is None:
        return False
    _store(templates, path)
    return True


def delete_everyone(permit, gate: PinGate, path: Path = config.TEMPLATES_PATH) -> bool:
    """Deletes all face data (also if damaged); without a permit this is allowed only while no PIN exists."""
    if gate.status() != "no_pin":
        _require(permit)
    return delete_all(path)
