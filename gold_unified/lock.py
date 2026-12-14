"""Cross-process file lock with verified ownership. Used so two scheduled tasks never talk to one MT5 terminal or run the same heavy step at once.

Design (standard library only):
* The lock file holds JSON metadata: owner pid, owner process START TIME (Windows creation time), a unique token and the child processes (pid + start time) the owner started while holding it.
* A lock is stale ONLY when the owner is verified gone (no process with that pid AND start time; a reused pid has a different start time) AND every registered child is gone too.
  A live owner is never overruled, whatever the lock's age. Unreadable, empty or incomplete metadata, or an owner whose identity cannot be read, FAILS CLOSED (the lock is treated as held and never deleted).
* The metadata is published atomically (temp file + hard link), so a reader never sees a half-written lock. Acquisition, stale recovery, child registration and release all run inside a short
  operating-system file mutex (<lock>.mutex: released automatically if its holder dies), so two processes can never both recover or both acquire the same lock.
* run_child() starts a child process inside a Windows Job Object with KILL_ON_JOB_CLOSE, so a parent that is killed (for example by the Task Scheduler time limit) cannot leave the child running.
  The child is also registered in the lock metadata, so while it is still alive the lock stays held."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

IS_WIN = sys.platform == "win32"
if IS_WIN:
    import ctypes
    import msvcrt
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    _k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
else:
    import fcntl

STILL_ACTIVE = 259
MUTEX_WAIT_S = 20.0


class LockBusy(RuntimeError):
    pass


# ------------------------------------------------------------------------------------------------ process identity
def process_start(pid: int) -> int | None:
    """Start time (Windows FILETIME ticks) of the process with this pid; None if no such live process; 0 if it exists but its start time cannot be read (treated as alive)."""
    if pid <= 0:
        return None
    if IS_WIN:
        h = _k32.OpenProcess(0x1000, False, pid)                      # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return None if ctypes.get_last_error() == 87 else 0       # 87 = no such pid; anything else (access denied...) = exists, identity unknown
        try:
            code = wintypes.DWORD()
            if not _k32.GetExitCodeProcess(h, ctypes.byref(code)):
                return 0
            if code.value != STILL_ACTIVE:
                return None                                           # exited (a handle may still be open elsewhere)
            c, e, k, u = (wintypes.FILETIME() for _ in range(4))
            if not _k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u)):
                return 0
            return (c.dwHighDateTime << 32) | c.dwLowDateTime
        finally:
            _k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    except PermissionError:
        return 0
    try:
        return int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
    except (OSError, IndexError, ValueError):
        return 0


def same_process_alive(pid: int, start: int) -> bool:
    """True if the process (pid, start) is still running. A reused pid has another start time and is NOT the same process. If identity cannot be established, answer True (fail closed)."""
    now = process_start(pid)
    if now is None:
        return False
    if not start or not now:
        return True
    return now == start


# ------------------------------------------------------------------------------------------------ OS file mutex (auto-released when its holder dies)
class _Mutex:
    def __init__(self, path: Path, wait_s: float = MUTEX_WAIT_S):
        self.path, self.wait_s, self.f = path, wait_s, None

    def __enter__(self):
        deadline = time.time() + self.wait_s
        self.f = open(self.path, "a+b")
        while True:
            try:
                if IS_WIN:
                    self.f.seek(0)
                    msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(self.f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except OSError:
                if time.time() >= deadline:
                    self.f.close()
                    raise LockBusy(f"{self.path.name}: lock bookkeeping is busy")
                time.sleep(0.02)

    def __exit__(self, *exc):
        try:
            if IS_WIN:
                self.f.seek(0)
                msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(self.f.fileno(), fcntl.LOCK_UN)
        finally:
            self.f.close()


_HELD: list = []                       # locks held by this process (for child registration)
_HELD_GUARD = threading.Lock()


class FileLock:
    """FileLock(path, wait_s, ttl_s): ttl_s is accepted for compatibility but is no longer used to overrule an owner; only a verified-dead owner makes a lock stale."""

    def __init__(self, path: str | Path, wait_s: float = 0.0, ttl_s: float = 3600.0):
        self.path, self.wait_s, self.ttl_s = Path(path), wait_s, ttl_s
        self.mutex_path = self.path.with_name(self.path.name + ".mutex")
        self.path.parent.mkdir(parents=True, exist_ok=True)                           # a fresh copy of the project has no work/ folder yet
        self.token = uuid.uuid4().hex
        self.why_busy = "held by another process"

    # -------------------------------------------------------------- metadata
    def _meta(self, children=()) -> dict:
        pid = os.getpid()
        return dict(v=2, token=self.token, pid=pid, start=process_start(pid) or 0, created=time.time(), children=list(children))

    def _read(self):
        """('none',) | ('ok', meta) | ('legacy', pid) | ('bad', reason). Never raises."""
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return ("none",)
        except OSError as e:
            return ("bad", f"unreadable: {e}")
        txt = raw.decode("utf-8", "replace").strip()
        if not txt:
            return ("bad", "empty lock file (incomplete metadata)")
        if txt.isdigit():
            return ("legacy", int(txt))
        try:
            m = json.loads(txt)
            if not (isinstance(m, dict) and isinstance(m.get("token"), str) and isinstance(m.get("pid"), int) and isinstance(m.get("start"), int) and isinstance(m.get("children", []), list)):
                raise ValueError("missing fields")
            for c in m.get("children", []):
                if not (isinstance(c, dict) and isinstance(c.get("pid"), int) and isinstance(c.get("start"), int)):
                    raise ValueError("bad child entry")
            return ("ok", m)
        except ValueError as e:
            return ("bad", f"corrupt metadata: {e}")

    def _write_atomic(self, meta: dict, replace: bool) -> bool:
        tmp = self.path.with_name(f"{self.path.name}.{self.token}.tmp")
        tmp.write_text(json.dumps(meta), encoding="utf-8")
        try:
            if replace:
                os.replace(tmp, self.path)
                return True
            try:
                os.link(tmp, self.path)                                # atomic create-if-absent with complete content
                return True
            except FileExistsError:
                return False
            except OSError:                                            # file system without hard links: exclusive create + write
                try:
                    fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                except FileExistsError:
                    return False
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(json.dumps(meta))
                return True
        finally:
            try:
                tmp.unlink()
            except OSError:
                pass

    # -------------------------------------------------------------- staleness
    @staticmethod
    def owner_gone(meta: dict) -> bool:
        if same_process_alive(meta["pid"], meta["start"]):
            return False
        return not any(same_process_alive(c["pid"], c["start"]) for c in meta.get("children", []))

    def _try_acquire(self) -> bool:
        with _Mutex(self.mutex_path):
            st = self._read()
            if st[0] == "ok":
                if not self.owner_gone(st[1]):
                    m = st[1]
                    self.why_busy = f"held by pid {m['pid']}" + (" (owner gone, its child is still running)" if not same_process_alive(m["pid"], m["start"]) else "")
                    return False
                self._unlink_stale()                                    # verified dead owner and children
            elif st[0] == "legacy":
                if process_start(st[1]) is not None:                    # old pid-only lock: identity cannot be proven, so a live pid keeps it
                    self.why_busy = f"held by pid {st[1]} (old-format lock)"
                    return False
                self._unlink_stale()
            elif st[0] == "bad":
                self.why_busy = f"FAIL-CLOSED, lock metadata not trusted ({st[1]}); not deleted, check {self.path}"
                return False
            if self._write_atomic(self._meta(), replace=False):
                return True
            self.why_busy = "held by another process"
            return False

    def _unlink_stale(self):
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass

    # -------------------------------------------------------------- context manager
    def __enter__(self):
        deadline = time.time() + self.wait_s
        while True:
            if self._try_acquire():
                with _HELD_GUARD:
                    _HELD.append(self)
                return self
            if time.time() >= deadline:
                raise LockBusy(f"{self.path.name} is {self.why_busy}")
            time.sleep(min(2.0, max(0.05, deadline - time.time())))

    def __exit__(self, *exc):
        with _HELD_GUARD:
            if self in _HELD:
                _HELD.remove(self)
        try:
            with _Mutex(self.mutex_path):
                st = self._read()
                if st[0] == "ok" and st[1]["token"] == self.token:      # only ever remove our own lock
                    self._unlink_stale()
        except LockBusy:
            pass

    # -------------------------------------------------------------- children
    def add_child(self, pid: int, start: int):
        with _Mutex(self.mutex_path):
            st = self._read()
            if st[0] == "ok" and st[1]["token"] == self.token:
                m = st[1]
                m["children"] = [c for c in m["children"] if c["pid"] != pid] + [dict(pid=pid, start=start)]
                self._write_atomic(m, replace=True)

    def drop_child(self, pid: int):
        with _Mutex(self.mutex_path):
            st = self._read()
            if st[0] == "ok" and st[1]["token"] == self.token:
                m = st[1]
                m["children"] = [c for c in m["children"] if c["pid"] != pid]
                self._write_atomic(m, replace=True)


# ------------------------------------------------------------------------------------------------ children that die with their parent
class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure if IS_WIN else object):
    if IS_WIN:
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64), ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD), ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]


class _IO_COUNTERS(ctypes.Structure if IS_WIN else object):
    if IS_WIN:
        _fields_ = [(n, ctypes.c_uint64) for n in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure if IS_WIN else object):
    if IS_WIN:
        _fields_ = [("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION), ("IoInfo", _IO_COUNTERS), ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


def _kill_on_close_job(proc: subprocess.Popen):
    """Put the child in a job object that terminates it when the last handle to the job closes, which the OS does when this process dies for any reason. Returns the job handle (keep it open) or None."""
    if not IS_WIN:
        return None
    job = _k32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    info.BasicLimitInformation.LimitFlags = 0x2000                    # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not _k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) or not _k32.AssignProcessToJobObject(job, int(proc._handle)):
        _k32.CloseHandle(job)
        return None
    return job


def run_child(cmd, timeout: float | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    """subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env) whose child (a) is killed by the OS if this process dies and (b) is recorded in the metadata of every lock this process holds,
    so a lock is never recovered while the child is still running. On timeout the child is killed and TimeoutExpired is raised, as subprocess.run does."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    job = _kill_on_close_job(proc)
    start = process_start(proc.pid) or 0
    with _HELD_GUARD:
        held = list(_HELD)
    for lk in held:
        try:
            lk.add_child(proc.pid, start)
        except (LockBusy, OSError):
            pass
    try:
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise
        return subprocess.CompletedProcess(cmd, proc.returncode, out, err)
    finally:
        if job:
            _k32.CloseHandle(job)
        for lk in held:
            try:
                lk.drop_child(proc.pid)
            except (LockBusy, OSError):
                pass
