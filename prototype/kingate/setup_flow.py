"""The setup wizard's rules, kept apart from its screens (PRD F17, F18, F20)."""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from . import browser_link, config, people
from .pin import PinGate, valid_new_pin
from .store import load_templates

STEPS = ("welcome", "pin", "face", "browser", "done")
DAMAGED_FACES = "The saved face data is damaged or cannot be read. Delete all saved faces, then add them again."


@dataclass
class Check:
    """One line of the final checklist."""

    key: str
    ok: bool
    text: str


def incognito_off() -> bool:
    """True if Windows policy turns Incognito off in Chrome, so the extension does not need to be allowed there."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Google\Chrome", 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            return winreg.QueryValueEx(key, "IncognitoModeAvailability")[0] == 1
    except OSError:
        return False


def missing_model_files() -> list:
    """Returns the names of required model files that are not present."""
    names = [config.DETECTOR_MODEL.name, config.RECOGNIZER_MODEL.name, "MiniFASNetV2.onnx", "MiniFASNetV1SE.onnx"]
    return [n for n in names if not (config.MODELS_DIR / n).exists()]


class SetupFlow:
    """What the wizard may do, using replaceable files so tests never touch the real ones."""

    def __init__(self, open_gate=PinGate, faces_path: Path = config.TEMPLATES_PATH, seen_path: Path = config.BROWSER_SEEN_PATH,
                 missing_models=missing_model_files, wall=time.time, incognito_off=incognito_off) -> None:
        """Stores where to find the PIN, face and browser records."""
        self.open_gate, self.faces_path, self.seen_path = open_gate, Path(faces_path), Path(seen_path)
        self.missing_models, self.wall, self.incognito_off = missing_models, wall, incognito_off

    def pin_state(self) -> str:
        """Returns 'new', 'exists', 'faces_without_pin' or 'broken'."""
        gate = self.open_gate()
        if gate.status() == "error":
            return "broken"
        if gate.record is not None:
            return "exists"
        return "faces_without_pin" if self.faces_path.exists() else "new"

    def create_pin(self, new: str, again: str) -> str | None:
        """Creates the first PIN and returns None, or returns why it was not created."""
        if not valid_new_pin(new):
            return f"The PIN must be exactly {config.PIN_DIGITS} digits."
        if new != again:
            return "The two entries do not match. Type them again."
        state = self.pin_state()
        if state != "new":
            return {"exists": "A PIN already exists.", "faces_without_pin": "Delete all saved faces first.",
                    "broken": people.MESSAGES["error"]}[state]
        return None if self.open_gate().set_pin(new) == "ok" else people.MESSAGES["error"]

    def people(self) -> dict | None:
        """Returns {name: role} for the saved faces, or None if the face data cannot be read."""
        try:
            return {name: str(entry["role"]) for name, entry in load_templates(self.faces_path).items()}
        except Exception:      # any damage at all must be reported, not crash the wizard
            return None

    def has_name(self, name: str) -> bool:
        """True if someone with this name is already saved."""
        return name.strip() in (self.people() or {})

    def check_details(self, name: str, role: str, agreed: bool) -> str | None:
        """Returns why a person cannot be added yet, or None; checked before the PIN so mistakes cost no PIN tries."""
        if not name.strip():
            return "Type the person's name."
        if role not in people.ROLES:
            return "Choose adult or child."
        if not agreed:
            return "Tick the box to confirm that this person, or a child's parent or guardian, agrees."
        if self.people() is None:
            return DAMAGED_FACES
        return None

    def start_person(self, name: str, role: str, agreed: bool, pin: str):
        """Checks the details and then the PIN, returning (permit, None) or (None, message)."""
        problem = self.check_details(name, role, agreed)
        if problem:
            return None, problem
        permit, result = people.authorize(lambda: pin, self.open_gate)
        return (permit, None) if permit else (None, people.refusal_message(result, self.open_gate))

    def save_person(self, permit, name: str, role: str, samples: list) -> None:
        """Saves a captured person using a permit."""
        people.save_person(permit, name.strip(), role, samples, self.faces_path)

    def delete_all_faces(self, pin: str) -> str | None:
        """Deletes all saved faces (no PIN needed only when none exists) and returns None, or why not."""
        permit, result = people.authorize(lambda: pin, self.open_gate)
        if permit is None and result != "no_pin":
            return people.refusal_message(result, self.open_gate)
        try:
            people.delete_everyone(permit, self.open_gate(), self.faces_path)
        except (people.NotAllowed, OSError):
            return "The faces could not be deleted. Try again."
        return None

    def has_adult(self) -> bool:
        """True if at least one adult is saved."""
        return "adult" in (self.people() or {}).values()

    def browser_status(self) -> tuple:
        """Returns (connected recently, Incognito is covered: the extension is allowed there or Chrome has Incognito off)."""
        connected, allowed = browser_link.read(self.seen_path, now=self.wall())
        return connected, allowed or (connected and self.incognito_off())

    def final_checks(self) -> list:
        """Returns the final checklist."""
        connected, incognito = self.browser_status()
        return [Check("pin", self.pin_state() == "exists", "Parent PIN created"),
                Check("adult", self.has_adult(), "At least one adult face added"),
                Check("models", not self.missing_models(), "Face recognition files present"),
                Check("browser", connected, "Chrome extension connected"),
                Check("incognito", incognito, "Incognito turned off, or extension allowed in it")]

    def finished(self) -> bool:
        """True only if every final check passes."""
        return all(c.ok for c in self.final_checks())
