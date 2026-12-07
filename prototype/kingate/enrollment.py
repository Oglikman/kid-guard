"""Collects face samples for one person and says why it is waiting (PRD F17); it has no window and saves nothing itself."""
from __future__ import annotations

import time

from . import config

ENDED = ("done", "timeout", "camera_failed")


class EnrollmentSession:
    """One attempt to collect samples, fed one camera read at a time."""

    def __init__(self, engine, samples: int = config.ENROLL_SAMPLES, clock=time.monotonic) -> None:
        """Starts the time limit now; the engine and clock are replaceable for tests."""
        self.engine, self.wanted, self.clock = engine, samples, clock
        self.samples: list = []
        self.status = "starting"
        self.started = clock()
        self.last_sample = None
        self.failing_since = None

    @property
    def finished(self) -> bool:
        """True once the session has ended, successfully or not."""
        return self.status in ENDED

    def feed(self, ok: bool, frame) -> str:
        """Takes one camera read and returns the status: why it is waiting, 'capturing', or how it ended."""
        if not self.finished:
            self.status = self._judge(ok, frame, self.clock())
        return self.status

    def _judge(self, ok: bool, frame, now: float) -> str:
        """Decides what one camera read means, collecting a sample when the picture is good."""
        if now - self.started >= config.ENROLL_TIMEOUT_S:
            return "timeout"
        if not ok:
            if self.failing_since is None:
                self.failing_since = now
            return "camera_failed" if now - self.failing_since > config.ENROLL_CAMERA_GRACE_S else "camera_wait"
        self.failing_since = None
        faces = self.engine.detect(frame)
        if len(faces) == 0:
            return "too_dark" if float(frame.mean()) < config.ENROLL_DARK_MEAN else "no_face"
        if len(faces) > 1:
            return "many_faces"
        if faces[0][2] < config.MIN_FACE_PX:
            return "too_small"
        if self.last_sample is None or now - self.last_sample >= config.ENROLL_SAMPLE_SPACING_S:
            self.samples.append([float(x) for x in self.engine.embed(frame, faces[0])])
            self.last_sample = now
        return "done" if len(self.samples) >= self.wanted else "capturing"
