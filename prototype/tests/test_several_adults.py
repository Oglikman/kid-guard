"""At least five adults can be enrolled and each is recognised (PRD F1)."""
import numpy as np

from kingate.engine import best_match
from kingate.store import load_templates
from run import label_frame
from tests.test_setup_wizard_logic import PIN, Home


def face_numbers(i: int) -> list:
    """Returns a made-up face description that is unlike every other index."""
    v = np.zeros(128)
    v[i] = 1.0
    return v.tolist()


class OneFace:
    """Stands in for the face engine, seeing one face with a chosen description."""

    def __init__(self, numbers):
        """Remembers the description to report."""
        self.numbers = np.array(numbers, dtype=np.float32)

    def detect(self, frame):
        """Returns one face."""
        return [np.zeros(15)]

    def embed(self, frame, face):
        """Returns the chosen description."""
        return self.numbers


def test_six_adults_are_all_saved_and_recognised(tmp_path):
    """Adding six adults keeps all of them, each is labelled adult, and a stranger is not."""
    home = Home(tmp_path)
    flow = home.flow()
    assert flow.create_pin(PIN, PIN) is None
    names = [f"Adult {i}" for i in range(6)]
    for i, name in enumerate(names):
        permit, problem = flow.start_person(name, "adult", True, PIN)
        assert problem is None
        flow.save_person(permit, name, "adult", [face_numbers(i)])
    templates = load_templates(home.faces)
    assert list(flow.people()) == names
    for i, name in enumerate(names):
        label, results = label_frame(OneFace(face_numbers(i)), None, templates, 0.363)
        assert label == "adult" and results[0][0] == name
    assert best_match(np.array(face_numbers(100), dtype=np.float32), templates, 0.363)[0] is None
