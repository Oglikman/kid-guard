"""Installed camera app: always runs in everyday mode and ignores the command line, so development switches cannot be used."""
import sys

import run
from kingate import config


def main() -> int:
    """Gives a windowed program somewhere to print, then runs the camera app."""
    if sys.stdout is None:
        config.LIFECYCLE_DIR.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(config.LIFECYCLE_DIR / "app.log", "a", encoding="utf-8", buffering=1)
    return run.main(["--everyday"])


if __name__ == "__main__":
    sys.exit(main())
