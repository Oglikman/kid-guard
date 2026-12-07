"""Behaviour added for the test installer (PRD F16): launch command, safe model download and the wizard's camera lock."""
import hashlib

import fetch_models
from kingate import config, launcher
from kingate.lifecycle import InstanceLock
from tests.test_setup_wizard_logic import PIN
from tests.test_wizard_screens import app, root, wizard   # noqa: F401  (reuses the hidden-wizard fixtures)


def test_installed_launch_command_takes_no_options(monkeypatch, tmp_path):
    """The installed host starts the camera program with no switches."""
    monkeypatch.setattr(config, "FROZEN", True)
    monkeypatch.setattr(config, "RESOURCE_DIR", tmp_path)
    assert launcher.app_command() == [str(tmp_path / "KinGateCamera.exe")]


def test_wrong_download_is_not_kept(monkeypatch, tmp_path):
    """A downloaded file with the wrong hash is thrown away; a correct one is kept."""
    monkeypatch.setattr(fetch_models, "MODELS_DIR", tmp_path)
    monkeypatch.setattr(fetch_models.urllib.request, "urlretrieve", lambda url, dest: dest.write_bytes(b"data"))
    assert not fetch_models.fetch("m.onnx", "u", "0" * 64) and not list(tmp_path.iterdir())
    assert fetch_models.fetch("m.onnx", "u", hashlib.sha256(b"data").hexdigest()) and (tmp_path / "m.onnx").exists()


def test_wizard_leaves_the_camera_alone_while_kingate_uses_it(app):
    """If the camera app holds the lock, the wizard says so and does not open the camera."""
    app.to_face_page()
    held = InstanceLock(app.home.faces.parent / "app.lock")
    assert held.acquire()
    try:
        app.ui.name_box.insert(0, "Parent")
        app.ui.role.set("adult")
        app.ui.person_agrees.set(True)
        app.ui.person_pin.insert(0, PIN)
        app.ui.start_capture()
        assert app.message() == wizard.CAMERA_IN_USE and not app.cameras
    finally:
        held.release()
