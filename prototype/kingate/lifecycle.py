"""When the camera app should run: single-instance lock, browser-connection records and the stop rule (PRD F19, proposed design).

No camera or face code is here. A connection record says "this process is connected to a browser"; the camera app keeps running only while at
least one recorded process is still alive, so a crashed browser or host cannot leave the camera on.
"""
from __future__ import annotations

import ctypes
import json
import msvcrt
import os
from pathlib import Path
from typing import Callable

from . import config

_PROCESS_QUERY_LIMITED = 0x1000
_STILL_ACTIVE = 259


class _FileTime(ctypes.Structure):
    """Windows FILETIME: a 64-bit time split into two 32-bit halves."""

    _fields_ = [("low", ctypes.c_uint32), ("high", ctypes.c_uint32)]


def process_start_time(pid: int) -> int | None:
    """Returns the Windows start time of a running process, or None if that process does not exist (or has ended)."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    kernel32.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(_FileTime)] * 4
    kernel32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED, 0, pid)
    if not handle:
        return None
    try:
        code = ctypes.c_uint32()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value != _STILL_ACTIVE:
            return None
        created, ended, kernel, user = _FileTime(), _FileTime(), _FileTime(), _FileTime()
        if not kernel32.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(ended), ctypes.byref(kernel), ctypes.byref(user)):
            return None
        return (created.high << 32) | created.low
    finally:
        kernel32.CloseHandle(handle)


class InstanceLock:
    """A lock file that only one process can hold; Windows frees it when the holder ends, even in a crash."""

    def __init__(self, path: Path) -> None:
        """Remembers the lock file path; nothing is locked until acquire()."""
        self.path = Path(path)
        self._file = None

    def acquire(self) -> bool:
        """Tries to take the lock and returns True if this process now holds it, False if another copy does or the file cannot be used."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            f = open(self.path, "a+b")
        except OSError:
            return False
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            f.close()
            return False
        self._file = f
        return True

    def release(self) -> None:
        """Gives the lock up (safe to call when it is not held)."""
        if self._file is None:
            return
        try:
            self._file.seek(0)
            msvcrt.locking(self._file.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        self._file.close()
        self._file = None


class Connections:
    """Records of the processes currently connected to a browser, one small file per process."""

    def __init__(self, folder: Path = config.LIFECYCLE_DIR, start_time: Callable[[int], int | None] = process_start_time) -> None:
        """Uses the given folder, and a function that returns a process's start time (or None if it is gone), which tests can fake."""
        self.folder = Path(folder) / "connections"
        self._start_time = start_time

    def _file(self, pid: int) -> Path:
        """Returns the record file name for a process id."""
        return self.folder / f"{pid}.json"

    def register(self, pid: int = None) -> bool:
        """Records that this (or the given) process is connected, returning False if it could not be recorded or the process is not running."""
        pid = os.getpid() if pid is None else pid
        started = self._start_time(pid)
        if started is None:
            return False
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            self._file(pid).write_text(json.dumps({"pid": pid, "started": started}))
        except OSError:
            return False
        return True

    def unregister(self, pid: int = None) -> None:
        """Removes the record of this (or the given) process; missing records are ignored."""
        try:
            self._file(os.getpid() if pid is None else pid).unlink()
        except OSError:
            pass

    def alive_count(self) -> int:
        """Returns how many recorded processes are still the same running process; dead or reused ones are deleted and not counted."""
        try:
            files = list(self.folder.glob("*.json"))
        except OSError:
            return 0
        count = 0
        for f in files:
            try:
                rec = json.loads(f.read_text())
                alive = self._start_time(int(rec["pid"])) == rec["started"]
            except (OSError, ValueError, KeyError, TypeError):
                alive = False
            if alive:
                count += 1
            else:
                try:
                    f.unlink()
                except OSError:
                    pass
        return count


class StopRule:
    """Says when the camera app must stop: no browser connection has been alive since the app started waiting for one."""

    def __init__(self, connections: Connections, clock: Callable[[], float], first_connection_wait_s: float = 15.0) -> None:
        """Gives a newly started app this long for its first browser connection to appear before judging it unused (proposed, untested)."""
        self.connections = connections
        self.clock = clock
        self.started = clock()
        self.wait = first_connection_wait_s
        self.seen = False

    def should_stop(self) -> bool:
        """Returns True when no connection is alive (after the startup wait if none has been seen yet)."""
        if self.connections.alive_count() > 0:
            self.seen = True
            return False
        return self.seen or self.clock() - self.started >= self.wait
