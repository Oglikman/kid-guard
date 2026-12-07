"""delete_person.py removes only the chosen people, and only with the parent PIN (PRD F18)."""
import delete_person
from kingate import config
from kingate.pin import PinGate
from kingate.store import load_templates, save_templates

PIN, WRONG = "246810", "000000"
FACE = [[0.5, 0.25]]


def flip(data: bytes) -> bytes:
    """A stand-in cipher for the PIN file, so these tests do not depend on its real encryption."""
    return bytes(b ^ 0x5A for b in data)


def setup(tmp_path):
    """Makes a PIN file and three saved people in a temporary folder; returns (gate opener, faces path)."""
    pin_path, faces = tmp_path / config.SECURITY_PATH.name, tmp_path / config.TEMPLATES_PATH.name
    opener = lambda: PinGate(pin_path, encrypt=flip, decrypt=flip, clock=lambda: 1000.0, wall=lambda: 1000.0)
    assert opener().set_pin(PIN) == "ok"
    save_templates({n: {"role": r, "embeddings": FACE} for n, r in (("A", "adult"), ("B", "child"), ("C", "adult"))}, faces)
    return opener, faces


def run(opener, faces, numbers, pin, confirm="yes"):
    """Runs the tool with scripted answers and returns its exit code."""
    answers = iter([numbers, confirm])
    return delete_person.main(open_gate=opener, ask_pin=lambda _: pin, ask=lambda _: next(answers), faces_path=faces)


def test_deletes_only_chosen_with_correct_pin(tmp_path):
    """Choosing 1 and 2 with the right PIN leaves only the third person."""
    opener, faces = setup(tmp_path)
    assert run(opener, faces, "1 2", PIN) == 0
    assert list(load_templates(faces)) == ["C"]


def test_wrong_pin_deletes_nothing(tmp_path):
    """A wrong PIN changes nothing."""
    opener, faces = setup(tmp_path)
    assert run(opener, faces, "1", WRONG) == 1
    assert list(load_templates(faces)) == ["A", "B", "C"]


def test_cancel_bad_number_and_everyone_delete_nothing(tmp_path):
    """No confirmation, an out-of-range number, or choosing everyone all leave the data alone."""
    opener, faces = setup(tmp_path)
    assert run(opener, faces, "1", PIN, confirm="no") == 1
    assert run(opener, faces, "9", PIN) == 1
    assert run(opener, faces, "1 2 3", PIN) == 1
    assert list(load_templates(faces)) == ["A", "B", "C"]
