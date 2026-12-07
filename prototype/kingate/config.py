"""Paths and tunable settings for the prototype."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))   # True in the installed (bundled) version
if FROZEN:   # installed: program files sit beside the .exe; everything saved or downloaded goes to the user's data folder
    RESOURCE_DIR = Path(sys.executable).resolve().parent
    ROOT = Path(os.environ["LOCALAPPDATA"]) / "KinGate"
    ROOT.mkdir(parents=True, exist_ok=True)
else:
    ROOT = Path(__file__).resolve().parent.parent
    RESOURCE_DIR = ROOT.parent
MODELS_DIR = ROOT / "models"
DETECTOR_MODEL = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
RECOGNIZER_MODEL = MODELS_DIR / "face_recognition_sface_2021dec.onnx"
TEMPLATES_PATH = ROOT / "templates.bin"
SETTINGS_PATH = ROOT / "settings.json"
EVAL_LOG_PATH = ROOT / "eval_scores.json"
BLOCKLIST_DIR = (RESOURCE_DIR if FROZEN else ROOT) / "blocklists"
POLICY_PATH = ROOT / "policy.json"
STATE_PATH = Path((not FROZEN and os.environ.get("KINGATE_STATE")) or ROOT / "state.json")   # written by run.py, read by the native host (env override is for tests)
STATE_MAX_AGE_S = 5.0                 # state older than this is treated as 'nobody present' (fail-safe)
HOST_NAME = "com.kingate.host"
HOST_LOG_PATH = ROOT / "host.log"     # debug log of what the extension asked and what the host answered (no URLs)

# SFace's documented cosine threshold; unverified for this setup until evaluate.py report is run (PRD section 6).
DEFAULT_THRESHOLD = 0.363
UNLOCK_FRAMES = 5          # consecutive adult frames needed before the normal profile unlocks (PRD F5)
DETECT_SCORE = 0.9         # minimum detector confidence for a face
MIN_FACE_PX = 80           # enrollment ignores faces narrower than this many pixels
ENROLL_SAMPLES = 8
ENROLL_SAMPLE_SPACING_S = 0.5      # setup wizard values below are proposed and untuned (PRD, setup wizard design)
ENROLL_TIMEOUT_S = 90.0
ENROLL_CAMERA_GRACE_S = 3.0        # camera reads may fail this long before capture stops
ENROLL_DARK_MEAN = 40.0            # average brightness (0-255) below which a missing face is reported as too dark
BROWSER_SEEN_PATH = ROOT / "browser_seen.json"   # when the extension last connected and whether Incognito is allowed
BROWSER_SEEN_MAX_AGE_S = 15.0
LIFECYCLE_DIR = ROOT / "run"            # everyday running (PRD F19): single-instance lock and the connection records
APP_STOP_CHECK_S = 1.0                  # how often the camera app checks that a browser connection is still alive (proposed, untested)
APP_LOCK_WAIT_S = 10.0                  # how long a newly started app waits for a stopping one to free the lock (proposed, untested)
LIVENESS_EVAL_PATH = ROOT / "liveness_scores.json"
DEFAULT_LIVENESS_THRESHOLD = 0.5   # mean 'real' probability of the two MiniFASNet models; unverified until lreport is run
LIVENESS_WINDOW = 5                # frames averaged before deciding live / not live
LIVENESS_MIN_FRAMES = 3            # frames needed before an adult can count as live

# Active head-turn challenge (PRD F14; design in DESIGN-liveness-challenge.md). All values are untuned starting guesses.
CHALLENGE_EVAL_PATH = ROOT / "challenge_scores.json"
YAW_NEUTRAL = 0.10                 # |yaw ratio| below this counts as facing the camera
YAW_TURN = 0.25                    # yaw ratio beyond this, in the requested direction, counts as turned
CHALLENGE_NEUTRAL_FRAMES = 1       # frames facing the camera needed before a turn counts (was 3; a quick pass through the centre could be missed)
CHALLENGE_FRAMES = 3               # consecutive turned frames needed to pass
CHALLENGE_STEPS = 3                # random turns in a row needed to pass; a turn to the wrong side fails the attempt
CHALLENGE_TIMEOUT_S = 6.0          # time allowed for each step, from its start to a completed turn
SECURITY_PATH = ROOT / "security.bin"   # encrypted PIN hash, 'PIN required' flag and lockout (PRD F15; never commit)
PIN_DIGITS = 6                     # the PIN is exactly this many digits
PIN_TRIES_PER_LOCK = 3             # wrong PINs in a row that trigger the next lockout
PIN_LOCKOUTS_S = (60.0, 300.0, 900.0, 3600.0)   # growing lockouts; the last one repeats
PIN_GRANT_S = 30.0                 # a correct PIN allows one new attempt, which must reach its first turn within this time
CHALLENGE_GRACE_S = 3.0            # an adult unseen for longer than this loses their challenge progress / pass
CHALLENGE_REVERIFY_S = 1800.0      # a pass expires after this long even if the adult stays in view (30 min)
YAW_SIGN_USER_LEFT = 1.0           # +1: turning to the user's own left moves the nose toward the right of the (unmirrored) image; set -1 if the camera is mirrored


def load_threshold(path: Path = SETTINGS_PATH) -> float:
    """Returns the saved match threshold, or the default if none has been saved."""
    try:
        return float(json.loads(Path(path).read_text())["threshold"])
    except (OSError, ValueError, KeyError):
        return DEFAULT_THRESHOLD


def _read_settings(path: Path) -> dict:
    """Returns the settings file as a dict, or an empty dict if it is missing or unreadable."""
    try:
        data = json.loads(Path(path).read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_threshold(value: float, path: Path = SETTINGS_PATH) -> None:
    """Saves the chosen match threshold to the settings file, keeping any other saved settings."""
    data = _read_settings(path)
    data["threshold"] = round(float(value), 4)
    Path(path).write_text(json.dumps(data))


def load_liveness_threshold(path: Path = SETTINGS_PATH) -> float:
    """Returns the saved liveness threshold, or the default if none has been saved."""
    try:
        return float(_read_settings(path)["liveness_threshold"])
    except (KeyError, ValueError, TypeError):
        return DEFAULT_LIVENESS_THRESHOLD


def save_liveness_threshold(value: float, path: Path = SETTINGS_PATH) -> None:
    """Saves the chosen liveness threshold to the settings file, keeping any other saved settings."""
    data = _read_settings(path)
    data["liveness_threshold"] = round(float(value), 4)
    Path(path).write_text(json.dumps(data))
