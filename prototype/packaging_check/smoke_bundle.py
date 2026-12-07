"""Packaging check (PRD milestone 8a): proves a bundled build can run KinGate's core parts; it uses no camera and is not the app."""
from __future__ import annotations

import sys
import tempfile
import tkinter
from pathlib import Path

import numpy as np

from kingate import config
from kingate.engine import FaceEngine
from kingate.store import load_templates, save_templates


def check_face_models(models_dir: Path) -> None:
    """Loads the detector and recognizer from the given folder and runs each once on a blank image."""
    config.DETECTOR_MODEL = models_dir / config.DETECTOR_MODEL.name
    config.RECOGNIZER_MODEL = models_dir / config.RECOGNIZER_MODEL.name
    engine = FaceEngine()
    engine.detect(np.zeros((240, 320, 3), np.uint8))
    assert engine.recognizer.feature(np.zeros((112, 112, 3), np.uint8)).size > 0


def check_encrypted_storage() -> None:
    """Saves made-up face data to a temporary file with Windows encryption and reads it back."""
    fake = {"test": {"role": "adult", "embeddings": [[0.5, 0.25]]}}
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "t.bin"
        save_templates(fake, path)
        assert load_templates(path) == fake


def check_window_toolkit() -> None:
    """Creates and closes a hidden Tkinter window."""
    root = tkinter.Tk()
    root.withdraw()
    root.update()
    root.destroy()


def main() -> int:
    """Runs every check against the models folder given as the only argument and returns 0 only if all pass."""
    failed = 0
    models_dir = Path(sys.argv[1])
    for name, check in (("face models", lambda: check_face_models(models_dir)), ("encrypted storage", check_encrypted_storage),
                        ("window toolkit", check_window_toolkit)):
        try:
            check()
            print(f"PASS {name}")
        except Exception as e:  # report every failing part, not just the first
            failed += 1
            print(f"FAIL {name}: {type(e).__name__}: {e}")
    print(f"bundled={getattr(sys, 'frozen', False)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
