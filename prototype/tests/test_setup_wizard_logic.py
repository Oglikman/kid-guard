"""PRD F17 and F20: the setup wizard's rules, tested without a window, camera, registry or the real PIN and face files."""
import numpy as np
import pytest

from kingate import browser_link, config
from kingate.enrollment import EnrollmentSession
from kingate.host import HostContext, handle
from kingate.pin import PinGate
from kingate.setup_flow import SetupFlow
from kingate.store import load_templates, save_templates

PIN, WRONG = "246810", "000000"
FACE = [[0.5, 0.25]]
BRIGHT = np.full((480, 640, 3), 120, np.uint8)
DARK = np.zeros((480, 640, 3), np.uint8)
GOOD = [100, 100, 200, 220]


def flip(data: bytes) -> bytes:
    """A stand-in cipher for the PIN file."""
    return bytes(b ^ 0x5A for b in data)


class Engine:
    """A fake face engine that 'sees' whatever faces the test sets."""

    def __init__(self):
        """Starts by seeing one good face."""
        self.faces = [GOOD]

    def detect(self, frame):
        """Returns the faces set by the test."""
        return self.faces

    def embed(self, frame, face):
        """Returns a made-up face description."""
        return np.array([0.5, 0.25])


class Clock:
    """A clock the test moves by hand."""

    t = 100.0

    def __call__(self):
        """Returns the current test time."""
        return self.t


@pytest.fixture
def session():
    """Returns a capture session with a fake engine and clock."""
    s = EnrollmentSession(Engine(), samples=3, clock=Clock())
    return s


def step(s, seconds=0.6, ok=True, frame=BRIGHT):
    """Moves the clock and feeds one camera read to the session."""
    s.clock.t += seconds
    return s.feed(ok, frame if ok else None)


@pytest.mark.parametrize("faces,frame,expected", [([], BRIGHT, "no_face"), ([], DARK, "too_dark"), ([GOOD, GOOD], BRIGHT, "many_faces"),
                                                  ([[0, 0, config.MIN_FACE_PX - 1, 90]], BRIGHT, "too_small")])
def test_says_why_it_is_waiting_and_takes_no_sample(session, faces, frame, expected):
    """Each waiting reason is reported and nothing is collected."""
    session.engine.faces = faces
    assert step(session, frame=frame) == expected and session.samples == [] and not session.finished


def test_collects_spaced_samples_until_done(session):
    """Samples closer than the spacing are not counted, and the session ends when enough are collected."""
    assert step(session) == "capturing" and len(session.samples) == 1
    assert step(session, 0.1) == "capturing" and len(session.samples) == 1
    step(session)
    assert step(session) == "done" and session.finished and len(session.samples) == 3


def test_brief_camera_failures_are_tolerated_but_long_ones_stop(session):
    """A short run of failed reads recovers; failures lasting longer than the grace time end the capture."""
    assert step(session, ok=False) == "camera_wait"
    assert step(session) == "capturing"
    assert step(session, ok=False) == "camera_wait"
    assert step(session, config.ENROLL_CAMERA_GRACE_S + 0.1, ok=False) == "camera_failed" and session.finished


def test_a_good_frame_resets_the_camera_grace_time(session):
    """Separate short failures do not add up."""
    for _ in range(10):
        assert step(session, ok=False) == "camera_wait"
        assert step(session, config.ENROLL_CAMERA_GRACE_S - 0.5, ok=False) == "camera_wait"
        session.engine.faces = []
        step(session, 0.1)


def test_time_limit_ends_capture_and_nothing_more_is_collected(session):
    """After the time limit the session stays timed out."""
    session.engine.faces = []
    step(session)
    assert step(session, config.ENROLL_TIMEOUT_S) == "timeout" and session.finished
    session.engine.faces = [GOOD]
    assert step(session) == "timeout" and session.samples == []


# ---- the flow ----

class Home:
    """A temporary install folder."""

    def __init__(self, folder):
        """Uses files inside the given folder only."""
        self.pin_path, self.faces = folder / "security.bin", folder / "templates.bin"
        self.seen = folder / "browser_seen.json"
        self.t = 1000.0

    def gate(self):
        """Opens the PIN file."""
        return PinGate(self.pin_path, encrypt=flip, decrypt=flip, clock=lambda: self.t, wall=lambda: self.t)

    def flow(self, models=lambda: []):
        """Returns a setup flow using only the temporary files."""
        return SetupFlow(open_gate=self.gate, faces_path=self.faces, seen_path=self.seen, missing_models=models, wall=lambda: self.t,
                         incognito_off=lambda: False)


@pytest.fixture
def home(tmp_path):
    """Returns an empty temporary install folder."""
    return Home(tmp_path)


def test_a_new_pin_is_created_only_when_both_entries_match_and_are_valid(home):
    """Invalid or mismatched entries create nothing and explain why."""
    flow = home.flow()
    assert flow.pin_state() == "new"
    assert "6 digits" in flow.create_pin("123", "123")
    assert "match" in flow.create_pin(PIN, WRONG)
    assert not home.pin_path.exists()
    assert flow.create_pin(PIN, PIN) is None and flow.pin_state() == "exists"


def test_pin_state_reports_faces_without_pin_and_damage(home):
    """The wizard can tell the two blocked situations apart."""
    save_templates({"x": {"role": "adult", "embeddings": FACE}}, home.faces)
    assert home.flow().pin_state() == "faces_without_pin"
    assert home.flow().create_pin(PIN, PIN) is not None and not home.pin_path.exists()
    home.pin_path.write_bytes(b"junk")
    assert home.flow().pin_state() == "broken"


def test_damaged_face_data_is_reported_before_the_camera(home):
    """Unreadable face data is detected, blocks starting a capture, and can be deleted with the PIN."""
    flow = home.flow()
    flow.create_pin(PIN, PIN)
    home.faces.write_bytes(b"not face data")
    assert flow.people() is None
    permit, message = flow.start_person("Sam", "child", True, PIN)
    assert permit is None and "damaged" in message
    assert flow.delete_all_faces(PIN) is None and flow.people() == {}


@pytest.mark.parametrize("name,role,agreed", [("", "adult", True), ("   ", "adult", True), ("Sam", "boss", True), ("Sam", "child", False)])
def test_no_permit_without_name_role_and_agreement(home, name, role, agreed):
    """The details and the person's agreement are checked before the PIN is even tried."""
    flow = home.flow()
    flow.create_pin(PIN, PIN)
    for _ in range(4):
        permit, message = flow.start_person(name, role, agreed, WRONG)
        assert permit is None and message and "PIN" not in message
    assert home.gate().lock_left() == 0


def test_every_person_needs_the_pin_and_lock_message_gives_the_time(home):
    """A wrong PIN gives no permit, and the lock message says how long to wait."""
    flow = home.flow()
    flow.create_pin(PIN, PIN)
    messages = [flow.start_person("Sam", "child", True, WRONG)[1] for _ in range(3)]
    assert messages[0].startswith("Wrong PIN") and "Try again in 1 minute." in messages[2]
    assert flow.start_person("Sam", "child", True, PIN)[0] is None


def test_save_needs_permit_and_trims_the_name(home):
    """Only a permit saves a person, under the trimmed name."""
    flow = home.flow()
    flow.create_pin(PIN, PIN)
    with pytest.raises(Exception):
        flow.save_person(None, "Sam", "child", FACE)
    permit, message = flow.start_person("  Sam  ", "child", True, PIN)
    assert message is None
    flow.save_person(permit, "  Sam  ", "child", FACE)
    assert list(load_templates(home.faces)) == ["Sam"] and flow.has_name(" Sam")


def results(flow):
    """Returns the final checks as {key: passed}."""
    return {c.key: c.ok for c in flow.final_checks()}


def test_finished_only_when_every_check_passes(home):
    """Setup counts as finished only with PIN, an adult, models, a live browser link and Incognito allowed."""
    flow = home.flow()
    assert not any(v for k, v in results(flow).items() if k != "models") and not flow.finished()
    flow.create_pin(PIN, PIN)
    save_templates({"Kid": {"role": "child", "embeddings": FACE}}, home.faces)
    assert results(flow)["adult"] is False
    save_templates({"Mum": {"role": "adult", "embeddings": FACE}}, home.faces)
    browser_link.record(home.seen, incognito=False, now=home.t)
    assert results(flow) == {"pin": True, "adult": True, "models": True, "browser": True, "incognito": False}
    browser_link.record(home.seen, incognito=True, now=home.t)
    assert flow.finished()
    assert not home.flow(models=lambda: ["x.onnx"]).finished()


@pytest.mark.parametrize("age,connected", [(0, True), (14, True), (16, False), (-60, False)])
def test_browser_link_must_be_recent(home, age, connected):
    """An old or future-dated record does not count as connected."""
    browser_link.record(home.seen, incognito=True, now=home.t - age)
    assert home.flow().browser_status() == (connected, connected)


@pytest.mark.parametrize("content", [None, b"junk", b"[]", b'{"ts": "x"}'])
def test_missing_or_damaged_browser_record_means_not_connected(home, content):
    """Anything unreadable is treated as not connected."""
    if content is not None:
        home.seen.write_bytes(content)
    assert home.flow().browser_status() == (False, False)


@pytest.mark.parametrize("sent,stored", [(True, True), (False, False), ("yes", False)])
def test_host_records_only_time_and_incognito_answer(tmp_path, sent, stored):
    """A status request from the extension leaves a record with just the time and whether Incognito is allowed."""
    import json
    seen = tmp_path / "seen.json"
    ctx = HostContext(state_path=tmp_path / "state.json", seen_path=seen)
    handle({"type": "status", "id": 1, "incognito": sent, "url": "http://secret.example"}, ctx)
    data = json.loads(seen.read_text())
    assert set(data) == {"ts", "incognito"} and data["incognito"] is stored


@pytest.mark.parametrize("msg", [{"type": "ping"}, {"type": "status", "id": 1}, {"type": "check", "url": "http://a.test"}])
def test_other_requests_leave_no_browser_record(tmp_path, msg):
    """Only the extension's status request with an Incognito answer counts as a connection."""
    seen = tmp_path / "seen.json"
    handle(msg, HostContext(state_path=tmp_path / "state.json", seen_path=seen))
    assert not seen.exists()
