"""Drives the real wizard window (kept hidden) with a fake camera and temporary files (PRD F17)."""
import time
import tkinter as tk

import numpy as np
import pytest

import wizard
from kingate import browser_link, config
from kingate.store import load_templates, save_templates
from tests.test_setup_wizard_logic import BRIGHT, PIN, WRONG, FACE, Engine, Home


class Camera:
    """A fake camera that can be told to fail."""

    def __init__(self):
        """Starts working and not yet released."""
        self.ok, self.released = True, False

    def read(self):
        """Returns a bright picture, or a failed read."""
        return self.ok, BRIGHT.copy() if self.ok else None

    def release(self):
        """Remembers that the camera was released."""
        self.released = True


class App:
    """A hidden wizard with everything external faked."""

    def __init__(self, root, home):
        """Builds the wizard on the given hidden root."""
        self.home, self.cameras, self.registered, self.engine = home, [], [], Engine()

        def camera():
            """Opens a new fake camera and remembers it."""
            self.cameras.append(Camera())
            return self.cameras[-1]

        self.ui = wizard.Wizard(root, home.flow(), engine_factory=lambda: self.engine, camera_factory=camera,
                                register=lambda: self.registered.append(1),
                                lock_path=home.faces.parent / "app.lock")
        self.root = root

    def message(self):
        """Returns the message currently shown."""
        return str(self.ui.message["text"])

    def page_text(self):
        """Returns all the label text on the current page."""
        return " ".join(str(w.cget("text")) for w in self.ui.body.winfo_children() if "text" in w.keys())

    def to_face_page(self):
        """Walks through the agreement and PIN creation to the face page."""
        self.ui.agree_box.invoke()
        self.ui.next()
        if self.ui.step == "pin":
            self.ui.pin_new.insert(0, PIN)
            self.ui.pin_again.insert(0, PIN)
            self.ui.create_pin()
        assert self.ui.step == "face"

    def fill(self, name="Parent", role="adult", agrees=True, pin=PIN):
        """Fills in the add-person form."""
        self.ui.name_box.delete(0, "end")
        self.ui.name_box.insert(0, name)
        self.ui.role.set(role)
        self.ui.person_agrees.set(agrees)
        self.ui.person_pin.insert(0, pin)

    def run_until(self, done, seconds=8.0):
        """Processes window events until the condition holds."""
        end = time.monotonic() + seconds
        while not done():
            assert time.monotonic() < end, f"timed out; message: {self.message()}"
            self.root.update()
            time.sleep(0.01)


@pytest.fixture
def root():
    """A hidden Tk window, skipped where no display is available."""
    try:
        r = tk.Tk()
    except tk.TclError as e:
        pytest.skip(f"no display: {e}")
    r.withdraw()
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass


@pytest.fixture
def app(root, tmp_path, monkeypatch):
    """A wizard on temporary files with quick sample spacing."""
    monkeypatch.setattr(config, "ENROLL_SAMPLE_SPACING_S", 0.0)
    return App(root, Home(tmp_path))


def disabled(button) -> bool:
    """True if a button cannot be pressed."""
    return str(button["state"]) == "disabled"


def test_notices_come_from_the_release_files_and_must_be_ticked(app):
    """The first page shows the real notices without developer notes and blocks Next until ticked."""
    text = wizard.read_notices()
    assert "work in progress" in text.lower() and "only on the computer" in text and "It may not let you in" in text
    assert "Notes for the developer" not in text and "Release gate" not in text
    assert disabled(app.ui.next_button)
    app.ui.next()
    assert app.ui.step == "welcome"


def test_wrapped_notice_lines_are_joined(app):
    """Sentences are not broken where the source file wraps them, and headings and list items stay separate."""
    assert "your only protection for a child." in wizard.read_notices()
    assert wizard.unwrap("## Title\nOne\ntwo\n\n- item\n  more\n- next\n**Head**\n- x") == [
        "## Title", "One two", "", "- item more", "- next", "**Head**", "- x"]


@pytest.mark.parametrize("screen,height", [(1080, 720), (768, 668), (720, 620), (500, 560)])
def test_window_fits_smaller_screens(screen, height):
    """The window shrinks on short screens."""
    assert wizard.window_height(screen) == height


def test_consent_and_pin_cannot_be_skipped(app):
    """Next stays blocked without agreement and without a PIN."""
    assert disabled(app.ui.next_button) and "No photos or video" in app.page_text()
    app.ui.agree_box.invoke()
    assert not disabled(app.ui.next_button)
    app.ui.agree_box.invoke()
    assert disabled(app.ui.next_button)
    app.ui.show("pin")
    app.ui.next()
    assert app.ui.step == "pin" and app.ui.flow.pin_state() == "new"


def test_pin_boxes_hide_typing_and_are_cleared(app):
    """PIN input is hidden, and cleared after a mistake."""
    app.ui.show("pin")
    assert app.ui.pin_new["show"] and app.ui.pin_again["show"]
    app.ui.pin_new.insert(0, PIN)
    app.ui.pin_again.insert(0, WRONG)
    app.ui.create_pin()
    assert "match" in app.message() and app.ui.pin_new.get() == "" == app.ui.pin_again.get()


@pytest.mark.parametrize("change", [{"name": ""}, {"role": ""}, {"agrees": False}, {"pin": WRONG}])
def test_camera_stays_off_until_details_and_pin_are_right(app, change):
    """A missing detail or wrong PIN never opens the camera."""
    app.to_face_page()
    app.fill(**change)
    app.ui.start_capture()
    assert app.cameras == [] and app.message()


def test_add_an_adult_end_to_end(app):
    """A full capture saves the person, releases the camera and allows Next."""
    app.to_face_page()
    app.ui.next()
    assert app.ui.step == "face" and "adult" in app.message()
    app.fill()
    app.ui.start_capture()
    assert app.ui.person_pin.get() == "" and disabled(app.ui.next_button) and disabled(app.ui.back_button)
    app.run_until(lambda: "was saved" in app.message())
    assert load_templates(app.home.faces)["Parent"]["role"] == "adult"
    assert app.cameras[0].released and app.ui.permit is None
    app.ui.next()
    assert app.ui.step == "browser"


def test_waiting_reason_is_shown_and_cancel_saves_nothing(app):
    """The screen says why it is waiting; cancelling releases the camera and saves nothing."""
    app.to_face_page()
    app.engine.faces = []
    app.fill()
    app.ui.start_capture()
    app.run_until(lambda: "No face found" in app.message())
    app.ui.cancel_capture()
    assert app.cameras[0].released and not app.home.faces.exists() and "Nothing was saved" in app.message()
    assert not disabled(app.ui.start_button) and app.ui.permit is None


@pytest.mark.parametrize("leave", ["close", "page"])
def test_closing_or_leaving_during_capture_releases_the_camera(app, leave):
    """Closing the window or changing page mid-capture saves nothing and turns the camera off."""
    app.to_face_page()
    app.engine.faces = []
    app.fill()
    app.ui.start_capture()
    app.ui.close() if leave == "close" else app.ui.show("welcome")
    assert app.cameras[0].released and not app.home.faces.exists()


def test_camera_failure_and_timeout_explain_and_can_be_retried(app, monkeypatch):
    """A dead camera and a time-out each say nothing was saved, and capture can be started again."""
    monkeypatch.setattr(config, "ENROLL_CAMERA_GRACE_S", 0.1)
    app.to_face_page()
    app.fill()
    app.ui.start_capture()
    app.cameras[-1].ok = False
    app.run_until(lambda: "stopped working" in app.message())
    monkeypatch.setattr(config, "ENROLL_TIMEOUT_S", 0.3)
    app.engine.faces = []
    app.fill()
    app.ui.start_capture()
    app.run_until(lambda: "Time ran out" in app.message())
    assert "No face found" in app.message() and all(c.released for c in app.cameras) and not app.home.faces.exists()


def test_replacing_a_person_needs_a_second_confirmation(app):
    """The first press only warns; the PIN is not used and the camera stays off."""
    app.home.flow().create_pin(PIN, PIN)
    save_templates({"Parent": {"role": "adult", "embeddings": FACE}}, app.home.faces)
    app.to_face_page()
    app.fill()
    app.ui.start_capture()
    assert app.cameras == [] and "replace" in app.message() and app.ui.person_pin.get() == PIN
    app.ui.start_capture()
    assert len(app.cameras) == 1


def test_missing_models_and_busy_camera_are_explained(app):
    """Start-up errors are shown on screen and leave the page usable."""
    app.to_face_page()
    for error, words in ((FileNotFoundError("x"), "files are missing"), (RuntimeError("busy"), "could not be started")):
        def fail(error=error):
            """Raises the given start-up error."""
            raise error
        app.ui.camera_factory = fail
        app.fill()
        app.ui.start_capture()
        assert words in app.message() and app.ui.session is None


def test_damaged_face_data_is_shown_before_any_camera_use(app):
    """Damaged face data replaces the form with a delete option."""
    app.home.flow().create_pin(PIN, PIN)
    app.home.faces.write_bytes(b"junk")
    app.ui.show("face")
    assert "damaged" in app.page_text() and disabled(app.ui.next_button) and app.cameras == []


def test_faces_without_pin_offer_only_deletion(app):
    """With faces but no PIN there is no PIN form, and deleting needs the tick."""
    save_templates({"x": {"role": "adult", "embeddings": FACE}}, app.home.faces)
    app.ui.show("pin")
    assert disabled(app.ui.next_button)
    app.ui.delete_orphan_faces()
    assert app.home.faces.exists()
    app.ui.delete_check.set(True)
    app.ui.delete_orphan_faces()
    assert not app.home.faces.exists() and app.ui.flow.pin_state() == "new"


def test_browser_page_reports_success_only_when_confirmed(app):
    """The page connects by itself, waits, warns about Incognito, and moves on only for a recent connection with Incognito allowed."""
    app.ui.show("browser")
    assert "Not connected" in app.ui.link_status["text"] and app.ui.next_button["text"] == "Skip for now"
    assert app.registered == [1] and app.root.clipboard_get() == str(wizard.EXTENSION_DIR)
    browser_link.record(app.home.seen, incognito=False, now=app.home.t)
    app.run_until(lambda: "still off" in app.ui.link_status["text"])
    assert app.ui.step == "browser" and app.ui.next_button["text"] == "Skip for now"
    browser_link.record(app.home.seen, incognito=True, now=app.home.t)
    app.run_until(lambda: app.ui.step == "done")
    app.ui.back()   # going back does not bounce forward again
    assert app.ui.step == "browser" and "Incognito is covered" in app.ui.link_status["text"] and app.ui.next_button["text"] == "Next"


@pytest.mark.parametrize("off", [True, False])
def test_incognito_step_is_needed_only_when_chrome_still_has_incognito(app, off):
    """With Incognito turned off by policy, the manual step disappears and a plain connection is enough."""
    app.ui.flow.incognito_off = lambda: off
    app.ui.show("browser")
    assert ("Allow in Incognito" in app.page_text()) is not off
    browser_link.record(app.home.seen, incognito=False, now=app.home.t)
    assert app.ui.flow.browser_status() == (True, off)


def test_existing_pin_skips_the_pin_page_both_ways(app):
    """With a PIN already set, the agreement leads straight to the faces and Back returns to it."""
    app.home.flow().create_pin(PIN, PIN)
    app.to_face_page()
    app.ui.back()
    assert app.ui.step == "welcome"


def test_final_page_never_claims_protection(app):
    """An unfinished setup says so, and the page states that protection is not automatic yet."""
    app.ui.show("done")
    assert "NOT finished" in app.page_text() and "does not mean the computer is protected" in app.page_text()
