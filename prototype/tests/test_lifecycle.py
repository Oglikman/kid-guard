"""PRD F19 lifecycle: one camera app at a time, and it stops when no browser connection is alive."""
import subprocess
import sys
import time

from kingate import lifecycle
from kingate.lifecycle import Connections, InstanceLock, StopRule


class FakeProcesses:
    """A pretend process table: pid -> start time; missing pid means the process is gone."""

    def __init__(self, **running):
        """Starts with the given {pid-as-'p123': start time} entries, e.g. FakeProcesses(p10=111)."""
        self.table = {int(k[1:]): v for k, v in running.items()}

    def __call__(self, pid):
        """Returns the fake start time of a pid, or None if it is not running."""
        return self.table.get(pid)


def test_lock_allows_one_holder_and_frees_on_release(tmp_path):
    """A second lock on the same file fails until the first is released."""
    a, b = InstanceLock(tmp_path / "app.lock"), InstanceLock(tmp_path / "app.lock")
    assert a.acquire() and not b.acquire()
    a.release()
    assert b.acquire()
    b.release()


def test_lock_is_freed_when_holder_process_dies(tmp_path):
    """A process that holds the lock and is killed does not leave it stuck."""
    code = ("import sys,time; sys.path.insert(0,'.'); from kingate.lifecycle import InstanceLock;"
            "l=InstanceLock(sys.argv[1]); print(l.acquire(), flush=True); time.sleep(60)")
    path = tmp_path / "app.lock"
    p = subprocess.Popen([sys.executable, "-I", "-c", code, str(path)], stdout=subprocess.PIPE, text=True)
    try:
        assert p.stdout.readline().strip() == "True"
        assert not InstanceLock(path).acquire()   # held by the other process
    finally:
        p.kill()
        p.wait()
    again = InstanceLock(path)
    assert again.acquire()
    again.release()


def test_dead_and_reused_pids_are_not_counted(tmp_path):
    """A record counts only while the same process (same start time) is still running; stale records are deleted."""
    procs = FakeProcesses(p10=111, p20=222, p30=333)
    c = Connections(tmp_path, start_time=procs)
    for pid in (10, 20, 30):
        assert c.register(pid)
    assert c.alive_count() == 3
    del procs.table[20]       # ended
    procs.table[30] = 999     # pid reused by a different process
    assert c.alive_count() == 1
    assert sorted(f.name for f in c.folder.glob("*.json")) == ["10.json"]


def test_unregister_and_unreadable_records(tmp_path):
    """Unregistering removes the record; a damaged record counts as not alive; registering a non-running pid fails."""
    c = Connections(tmp_path, start_time=FakeProcesses(p10=111))
    assert c.register(10) and not c.register(11)
    (c.folder / "bad.json").write_text("not json")
    assert c.alive_count() == 1 and not (c.folder / "bad.json").exists()
    c.unregister(10)
    c.unregister(10)
    assert c.alive_count() == 0


def test_real_process_start_time(tmp_path):
    """The real process check sees this process as running and a finished one as gone."""
    c = Connections(tmp_path)
    assert lifecycle.process_start_time(__import__("os").getpid()) is not None
    p = subprocess.Popen([sys.executable, "-I", "-c", "pass"])
    p.wait()
    assert lifecycle.process_start_time(p.pid) is None
    assert c.register() and c.alive_count() == 1


def test_stop_rule_waits_for_first_connection_then_stops_when_all_gone(tmp_path):
    """No connection yet: wait the grace time. After one was seen: stop at once when none is alive."""
    now = [0.0]
    procs = FakeProcesses(p10=111, p20=222)
    conns = Connections(tmp_path, start_time=procs)
    rule = StopRule(conns, lambda: now[0], first_connection_wait_s=15.0)
    assert not rule.should_stop()
    now[0] = 14.0
    assert not rule.should_stop()
    conns.register(10)
    conns.register(20)
    now[0] = 16.0
    assert not rule.should_stop()
    del procs.table[10]
    assert not rule.should_stop()   # one is still alive
    del procs.table[20]
    assert rule.should_stop()       # the last one is gone: no grace time any more


def test_stop_rule_gives_up_if_no_browser_ever_connects(tmp_path):
    """An app started with no browser connection stops after the grace time."""
    now = [0.0]
    rule = StopRule(Connections(tmp_path, start_time=FakeProcesses()), lambda: now[0], first_connection_wait_s=15.0)
    assert not rule.should_stop()
    now[0] = 15.0
    assert rule.should_stop()
