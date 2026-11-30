"""The app must work from folders with non-English letters and spaces (PRD section 5, install location)."""
import shutil
import subprocess
import sys

import numpy as np
import pytest

import install_host
from kidguard import config
from kidguard.engine import FaceEngine
from kidguard.liveness import MODEL_SPECS, LivenessModel

ODD_NAME = "תיקייה é 100% & (x)"
FACE_MODELS = [config.DETECTOR_MODEL, config.RECOGNIZER_MODEL]
ALL_MODELS = FACE_MODELS + [config.MODELS_DIR / name for name, _ in MODEL_SPECS]
needs_models = pytest.mark.skipif(not all(m.exists() for m in ALL_MODELS), reason="models not downloaded: py fetch_models.py")


@pytest.fixture
def odd_models(tmp_path):
    """Copies the real models into a folder whose name has Hebrew letters, an accent, spaces and symbols."""
    d = tmp_path / ODD_NAME
    d.mkdir()
    for m in ALL_MODELS:
        shutil.copy(m, d / m.name)
    return d


@needs_models
def test_face_models_load_from_non_english_folder_and_match_normal_loading(odd_models, monkeypatch):
    """Detector and recognizer load from the odd folder and give the same output as from the normal folder."""
    normal = FaceEngine()
    monkeypatch.setattr(config, "DETECTOR_MODEL", odd_models / config.DETECTOR_MODEL.name)
    monkeypatch.setattr(config, "RECOGNIZER_MODEL", odd_models / config.RECOGNIZER_MODEL.name)
    odd = FaceEngine()
    rng = np.random.default_rng(0)
    crop = rng.integers(0, 255, (112, 112, 3), np.uint8)
    np.testing.assert_allclose(odd.recognizer.feature(crop), normal.recognizer.feature(crop))
    frame = rng.integers(0, 255, (240, 320, 3), np.uint8)
    for engine in (normal, odd):
        engine.detector.setScoreThreshold(0.0)   # random pixels hold no face, so keep every candidate to have output to compare
    found_normal, found_odd = normal.detect(frame), odd.detect(frame)
    assert found_normal, "no detector output to compare"
    np.testing.assert_allclose(np.array(found_odd), np.array(found_normal))


@needs_models
def test_liveness_models_load_from_non_english_folder_and_match_normal_loading(odd_models):
    """Both liveness models load from the odd folder and score a frame the same as from the normal folder."""
    frame = np.random.default_rng(1).integers(0, 255, (480, 640, 3), np.uint8)
    row = [200, 150, 160, 180]
    assert LivenessModel(odd_models).score(frame, row)["per_model"] == pytest.approx(LivenessModel().score(frame, row)["per_model"])


@pytest.mark.skipif(sys.platform != "win32", reason="Windows batch launcher")
def test_host_launcher_runs_from_non_english_folder(tmp_path, monkeypatch):
    """The generated .bat starts the host script from the odd folder and writes nothing else to stdout."""
    here = tmp_path / ODD_NAME
    here.mkdir()
    (here / "native_host.py").write_text("import sys\nsys.stdout.write('HOST-OK')\n", encoding="ascii")
    monkeypatch.setattr(install_host, "HERE", here)
    monkeypatch.setattr(install_host, "HOST_DIR", here / "native_host_files")
    install_host.write_files("a" * 32)
    done = subprocess.run(["cmd", "/d", "/c", ".\\kidguard_host.bat"], cwd=here / "native_host_files", capture_output=True, timeout=30)
    assert (done.returncode, done.stdout) == (0, b"HOST-OK"), done.stderr.decode("utf-8", "replace")
