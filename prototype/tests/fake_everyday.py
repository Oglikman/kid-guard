"""Test helper, run as a real process: the native host or the camera app with no camera, no face models and a temporary folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def run_app(folder: Path) -> int:
    """Runs the real everyday camera loop with a fake camera and face engine, noting in a file each camera open and release."""
    import numpy as np

    import run

    def note(text):
        """Appends one event line for the test to read."""
        with open(folder / "events.txt", "a") as f:
            f.write(text + "\n")

    class Camera:
        """Stands in for the webcam and returns black frames."""

        def __init__(self):
            """Notes that the camera was turned on."""
            note("open")

        def read(self):
            """Returns one black frame."""
            return True, np.zeros((480, 640, 3), dtype=np.uint8)

        def release(self):
            """Notes that the camera was turned off."""
            note("release")

    class Engine:
        """Stands in for the face engine and never finds a face."""

        def detect(self, frame):
            """Returns no faces."""
            return []

    run.open_camera, run.FaceEngine, run.load_templates = Camera, Engine, lambda: {}
    run.cv2.imshow = lambda *a: None
    run.cv2.waitKey = lambda ms: 255
    run.cv2.destroyAllWindows = lambda: None
    return run.main(["--everyday", "--no-liveness", "--no-challenge"], lifecycle_dir=folder)


def run_host(folder: Path) -> int:
    """Runs the real native host, pointed at the temporary folder and starting the fake camera app."""
    import native_host
    from kingate import config, launcher

    config.HOST_LOG_PATH, config.BROWSER_SEEN_PATH = folder / "host.log", folder / "browser_seen.json"
    command = [sys.executable, "-u", __file__, "app", str(folder)]
    return native_host.main(folder, lambda: launcher.start_app(command, folder / "app.log"))


if __name__ == "__main__":
    sys.exit({"app": run_app, "host": run_host}[sys.argv[1]](Path(sys.argv[2])))
