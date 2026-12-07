"""PRD F18: no face can be added, replaced, deleted or given a new role, and no PIN created over saved faces, without the parent PIN."""
import pytest

import delete_templates
import enroll
import set_pin
from kingate import config, people
from kingate.pin import PinGate
from kingate.store import load_templates, save_templates

PIN, WRONG = "246810", "000000"
FACE = [[0.5, 0.25]]


def flip(data: bytes) -> bytes:
    """A stand-in cipher for the PIN file, so these tests do not depend on the PIN file's real encryption."""
    return bytes(b ^ 0x5A for b in data)


class Home:
    """A temporary install folder with its own PIN file, face file and controllable clock."""

    def __init__(self, folder):
        """Uses files inside the given folder only, never the real ones."""
        self.pin_path, self.faces = folder / config.SECURITY_PATH.name, folder / config.TEMPLATES_PATH.name
        self.t = 1000.0

    def gate(self) -> PinGate:
        """Opens the PIN file the way a newly started program would."""
        return PinGate(self.pin_path, encrypt=flip, decrypt=flip, clock=lambda: self.t, wall=lambda: self.t)

    def with_pin(self):
        """Creates the parent PIN, then saves one adult."""
        assert self.gate().set_pin(PIN) == "ok"
        save_templates({"Parent": {"role": "adult", "embeddings": FACE}}, self.faces)
        return self


@pytest.fixture
def home(tmp_path):
    """Returns an empty temporary install folder."""
    return Home(tmp_path)


def permit_for(home, pin):
    """Asks for permission with the given PIN and returns (permit, result)."""
    return people.authorize(lambda: pin, home.gate)


ACTIONS = {
    "add": lambda h, p: people.save_person(p, "Sam", "child", FACE, h.faces),
    "replace": lambda h, p: people.save_person(p, "Parent", "adult", [[1.0, 1.0]], h.faces),
    "change role": lambda h, p: people.change_role(p, "Parent", "child", h.faces),
    "delete one": lambda h, p: people.delete_person(p, "Parent", h.faces),
    "delete all": lambda h, p: people.delete_everyone(p, h.gate(), h.faces),
}


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("permit", [None, True, "246810", object()])
def test_every_action_is_refused_without_a_permit(home, action, permit):
    """Nothing but a permit from a correct PIN lets any action change the saved faces."""
    home.with_pin()
    before = home.faces.read_bytes()
    with pytest.raises(people.NotAllowed):
        ACTIONS[action](home, permit)
    assert home.faces.read_bytes() == before


def test_permit_cannot_be_made_directly():
    """A permit cannot simply be constructed."""
    with pytest.raises(people.NotAllowed):
        people.Permit()


def test_correct_pin_allows_each_action(home):
    """With the right PIN a person can be added, given a new role, replaced and deleted."""
    home.with_pin()
    permit, result = permit_for(home, PIN)
    assert result == "ok"
    ACTIONS["add"](home, permit)
    ACTIONS["change role"](home, permit)
    assert {n: e["role"] for n, e in load_templates(home.faces).items()} == {"Parent": "child", "Sam": "child"}
    ACTIONS["replace"](home, permit)
    assert load_templates(home.faces)["Parent"] == {"role": "adult", "embeddings": [[1.0, 1.0]]}
    assert ACTIONS["delete one"](home, permit) is True
    assert people.delete_person(permit, "Sam", home.faces) is True
    assert not home.faces.exists(), "no empty face file is left behind"


def test_wrong_pins_are_refused_and_lock_across_restarts(home):
    """Wrong PINs give no permit, and the third locks PIN entry even for a newly started program."""
    home.with_pin()
    assert [permit_for(home, WRONG) for _ in range(3)] == [(None, "wrong"), (None, "wrong"), (None, "locked")]
    asked = []
    assert people.authorize(lambda: asked.append(1) or PIN, home.gate) == (None, "locked")
    assert not asked, "no PIN is asked for while locked"
    home.t += config.PIN_LOCKOUTS_S[0] + 1
    assert permit_for(home, PIN)[1] == "ok"


def test_windows_opened_before_typing_share_one_wrong_pin_count(home):
    """Opening several PIN prompts first and typing afterwards gives no extra guesses."""
    home.with_pin()
    gates = [home.gate() for _ in range(4)]
    assert [g.try_pin(WRONG) for g in gates] == ["wrong", "wrong", "locked", "locked"]


def test_a_running_camera_app_does_not_erase_a_lockout_made_elsewhere(home):
    """A program that was already open keeps the lockout that another program triggered."""
    home.with_pin()
    running = home.gate()
    for _ in range(3):
        permit_for(home, WRONG)
    running.fail("attempt")
    assert home.gate().lock_left() > 0
    assert running.try_pin(PIN) == "locked"


def test_a_pin_changed_elsewhere_is_not_undone_by_a_running_program(home):
    """A program that was already open cannot write the old PIN back."""
    home.with_pin()
    running = home.gate()
    assert home.gate().set_pin("135790", PIN) == "ok"
    running.fail("attempt")
    assert home.gate().try_pin("135790") == "ok"


def test_pin_file_deleted_while_running_stays_strict_and_is_not_recreated(home):
    """If the PIN file disappears under a running program, it turns strict and does not write the file again."""
    home.with_pin()
    running = home.gate()
    home.pin_path.unlink()
    running.fail("attempt")
    assert running.status() == "error" and not home.pin_path.exists()


def test_a_brief_read_denial_does_not_break_a_running_program(home, monkeypatch):
    """A read refused while another program replaces the file is retried instead of leaving the program stuck strict."""
    home.with_pin()
    running = home.gate()
    real, denied = type(home.pin_path).read_bytes, [1, 1]

    def flaky(self):
        """Refuses the first two reads, then reads normally."""
        if denied:
            denied.pop()
            raise PermissionError("busy")
        return real(self)

    monkeypatch.setattr(type(home.pin_path), "read_bytes", flaky)
    assert running.try_pin(PIN) == "ok" and not denied


def test_permission_for_a_change_does_not_clear_pin_required_or_allow_an_attempt(home):
    """Using the PIN to manage people does not stand in for the PIN step after a failed head turn."""
    home.with_pin()
    home.gate().fail("attempt")
    assert permit_for(home, PIN)[1] == "ok"
    assert home.gate().status() == "pin"


def test_no_pin_gives_no_permit(home):
    """Before a PIN exists nobody can be given permission, and none is asked for."""
    assert people.authorize(lambda: pytest.fail("asked"), home.gate) == (None, "no_pin")


def test_damaged_pin_file_refuses_everything_including_delete_all(home):
    """An unreadable PIN file allows no permit and no deletion."""
    home.with_pin()
    home.pin_path.write_bytes(b"damaged")
    assert permit_for(home, PIN) == (None, "error")
    with pytest.raises(people.NotAllowed):
        people.delete_everyone(None, home.gate(), home.faces)
    assert home.faces.exists()


def test_faces_without_a_pin_allow_only_deleting_everything(home):
    """With saved faces and no PIN, a first PIN is refused until all faces are deleted."""
    home.with_pin()
    home.pin_path.unlink()
    assert home.gate().set_pin(PIN) == "faces_exist" and not home.pin_path.exists()
    assert people.delete_everyone(None, home.gate(), home.faces) is True
    assert home.gate().set_pin(PIN) == "ok"


# ---- the command-line tools ----

def run_enroll(home, pin, monkeypatch, role="adult", name="Sam"):
    """Runs the enrollment tool with a fake camera and returns (exit code, whether the camera was used)."""
    used = []
    monkeypatch.setattr(enroll, "FaceEngine", lambda: None)
    monkeypatch.setattr(enroll, "capture_embeddings", lambda engine, n: used.append(1) or [__import__("numpy").array(FACE[0])] * n)
    code = enroll.main([name, role], open_gate=home.gate, ask_pin=lambda _: pin, consent=lambda: True, faces_path=home.faces)
    return code, bool(used)


@pytest.mark.parametrize("name", ["Sam", "Parent"])
def test_enroll_tool_with_wrong_pin_never_opens_the_camera(home, monkeypatch, name):
    """Adding or replacing with a wrong PIN captures and saves nothing."""
    home.with_pin()
    before = home.faces.read_bytes()
    assert run_enroll(home, WRONG, monkeypatch, name=name) == (1, False)
    assert home.faces.read_bytes() == before


def test_enroll_tool_refuses_before_a_pin_exists(home, monkeypatch):
    """First setup must create the PIN before anyone is enrolled."""
    assert run_enroll(home, PIN, monkeypatch) == (1, False)
    assert not home.faces.exists()


def test_enroll_tool_with_correct_pin_saves(home, monkeypatch):
    """The right PIN lets the tool enroll a person."""
    home.with_pin()
    assert run_enroll(home, PIN, monkeypatch, role="child") == (0, True)
    assert load_templates(home.faces)["Sam"]["role"] == "child"


@pytest.mark.parametrize("pin,code,left", [(WRONG, 1, True), (PIN, 0, False)])
def test_delete_tool_needs_the_correct_pin(home, pin, code, left):
    """The delete tool removes faces only after the right PIN."""
    home.with_pin()
    assert delete_templates.main(open_gate=home.gate, ask_pin=lambda _: pin, confirm=lambda _: "yes", faces_path=home.faces) == code
    assert home.faces.exists() is left


def test_delete_tool_works_without_a_pin_when_none_is_set(home):
    """With no PIN, deleting everything is the one allowed action."""
    save_templates({"x": {"role": "adult", "embeddings": FACE}}, home.faces)
    assert delete_templates.main(open_gate=home.gate, ask_pin=lambda _: pytest.fail("asked"), confirm=lambda _: "yes",
                                 faces_path=home.faces) == 0
    assert not home.faces.exists()


def test_set_pin_tool_will_not_create_a_pin_over_saved_faces(home, capsys):
    """The PIN tool explains that saved faces must be deleted first, without asking for a PIN."""
    save_templates({"x": {"role": "adult", "embeddings": FACE}}, home.faces)
    assert set_pin.main(home.gate(), lambda _: pytest.fail("asked")) == 1
    assert "delete_templates.py" in capsys.readouterr().out and not home.pin_path.exists()


# ---- lockout messages say how long to wait ----

@pytest.mark.parametrize("seconds,text", [(0.2, "1 second"), (1, "1 second"), (59.1, "1 minute"), (60, "1 minute"), (61, "1 minute 1 second"),
                                          (299.5, "5 minutes"), (905, "15 minutes 5 seconds"), (3600, "60 minutes")])
def test_wait_time_is_rounded_up_and_readable(seconds, text):
    """The wait is shown in minutes and seconds and never rounded down."""
    assert people.wait_text(seconds) == text


def lock_pin_entry(home):
    """Enters three wrong PINs, which locks PIN entry."""
    for _ in range(3):
        permit_for(home, WRONG)


@pytest.mark.parametrize("tool", ["enroll", "delete", "set_pin"])
@pytest.mark.parametrize("already_locked", [False, True])
def test_every_tool_says_how_long_to_wait(home, monkeypatch, capsys, tool, already_locked):
    """Both the wrong PIN that locks entry and a later try show the remaining time."""
    home.with_pin()
    if already_locked:
        lock_pin_entry(home)
        home.t += 18
    else:
        permit_for(home, WRONG)
        permit_for(home, WRONG)
    capsys.readouterr()
    if tool == "enroll":
        run_enroll(home, WRONG, monkeypatch)
    elif tool == "delete":
        delete_templates.main(open_gate=home.gate, ask_pin=lambda _: WRONG, confirm=lambda _: "yes", faces_path=home.faces)
    else:
        answers = iter([WRONG, "135790", "135790"])
        set_pin.main(home.gate(), lambda _: next(answers))
    out = capsys.readouterr().out
    assert ("Try again in 42 seconds." if already_locked else "Try again in 1 minute.") in out
    assert home.faces.exists()
