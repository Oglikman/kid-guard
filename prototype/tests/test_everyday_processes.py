"""Real processes, no camera: the host starts the camera app and the app stops by the rule (PRD F19 step 2)."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

import native_host
import run
from kingate import launcher
from kingate.lifecycle import InstanceLock
from kingate.state import read_state

HELPER = Path(__file__).resolve().parent / "fake_everyday.py"


def wait_for(condition, timeout=30.0):
    """Waits until the condition is true, failing the test if it never is."""
    deadline = time.time() + timeout
    while not condition():
        assert time.time() < deadline, "timed out"
        time.sleep(0.1)


def events(folder):
    """Returns the camera open/release lines the fake app has written."""
    try:
        return (folder / "events.txt").read_text().split()
    except OSError:
        return []


@pytest.fixture
def hosts(tmp_path):
    """Gives a function that starts a real host process, and ends every host afterwards so no app is left running."""
    started = []

    def start():
        """Starts one host process, as the browser would."""
        env = dict(os.environ, KINGATE_STATE=str(tmp_path / "state.json"))
        p = subprocess.Popen([sys.executable, str(HELPER), "host", str(tmp_path)], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, env=env)
        started.append(p)
        return p

    yield start
    for p in started:
        p.stdin.close()
        p.wait(timeout=30)
        p.stdout.close()


def app_is_gone(folder):
    """Returns True when no process holds the camera app's lock."""
    lock = InstanceLock(folder / "app.lock")
    free = lock.acquire()
    lock.release()
    return free


def close(host):
    """Closes the host's input, which is what the browser closing looks like."""
    host.stdin.close()
    host.wait(timeout=30)


def test_host_starts_the_app_and_closing_the_browser_stops_it(tmp_path, hosts):
    """A host start turns the (fake) camera on; closing the pipe turns it off, leaves the state strict and ends the app."""
    host = hosts()
    wait_for(lambda: read_state(tmp_path / "state.json").reason == "ok")
    assert events(tmp_path) == ["open"]
    close(host)
    wait_for(lambda: events(tmp_path) == ["open", "release"] and app_is_gone(tmp_path))
    assert read_state(tmp_path / "state.json").label == "none"


def test_killed_host_also_stops_the_app(tmp_path, hosts):
    """A host that is killed cannot clean up, and the app still notices and stops."""
    host = hosts()
    wait_for(lambda: events(tmp_path) == ["open"])
    host.kill()
    host.wait(timeout=30)
    wait_for(lambda: events(tmp_path) == ["open", "release"] and app_is_gone(tmp_path))


def test_two_hosts_share_one_app(tmp_path, hosts):
    """Two connections give one camera app, which outlives the host that started it and stops with the last one."""
    first = hosts()
    wait_for(lambda: events(tmp_path) == ["open"])
    second = hosts()
    wait_for(lambda: len(list((tmp_path / "connections").glob("*.json"))) == 2)
    close(first)
    time.sleep(3)
    assert events(tmp_path) == ["open"] and not app_is_gone(tmp_path)
    close(second)
    wait_for(lambda: events(tmp_path) == ["open", "release"] and app_is_gone(tmp_path))


def test_second_copy_leaves_the_camera_and_state_alone(tmp_path, monkeypatch):
    """A manual start while a copy holds the lock exits with code 3 without opening the camera or writing the state."""
    monkeypatch.setattr(run, "open_camera", lambda: pytest.fail("camera opened"))
    monkeypatch.setattr(run, "write_state", lambda *a: pytest.fail("state written"))
    held = InstanceLock(tmp_path / "app.lock")
    assert held.acquire()
    try:
        assert run.main([], lifecycle_dir=tmp_path) == 3
    finally:
        held.release()


def test_everyday_start_waits_for_a_stopping_copy():
    """An everyday start keeps trying while another copy still holds the lock, and takes it once it is free."""
    answers = iter([False, False, True])
    lock = type("Lock", (), {"acquire": lambda self: next(answers)})()
    rule = type("Rule", (), {"should_stop": lambda self: False})()
    assert run.acquire_lock(lock, rule, wait_s=5)


def test_app_command_is_the_everyday_run_without_a_console():
    """The launch command runs run.py --everyday, with pythonw.exe where it exists."""
    command = launcher.app_command()
    assert Path(command[-2]).name == "run.py" and command[-1] == "--everyday"
    if Path(sys.executable).with_name("pythonw.exe").exists():
        assert Path(command[0]).name == "pythonw.exe"


def test_launch_falls_back_when_breaking_away_is_refused(tmp_path, monkeypatch):
    """If Windows refuses the breakaway flag, the app is started again without it."""
    flags = []

    def popen(command, creationflags, **options):
        """Records the flags and refuses the first attempt."""
        flags.append(creationflags)
        if len(flags) == 1:
            raise PermissionError

    monkeypatch.setattr(launcher.subprocess, "Popen", popen)
    launcher.start_app(["x"], tmp_path / "app.log")
    assert flags[0] & 0x01000000 and not flags[1] & 0x01000000


def test_host_still_serves_when_the_app_cannot_start(tmp_path, monkeypatch):
    """A failed launch is logged, the host carries on, and its connection record is removed at the end."""
    served = []

    def fail():
        """Stands in for a launch that Windows refuses."""
        raise OSError

    monkeypatch.setattr(native_host.config, "HOST_LOG_PATH", tmp_path / "host.log")
    monkeypatch.setattr(native_host, "serve", lambda *a: served.append(True))
    assert native_host.main(tmp_path, fail) == 0
    assert served and "could not be started" in (tmp_path / "host.log").read_text()
    assert not list((tmp_path / "connections").glob("*.json"))
