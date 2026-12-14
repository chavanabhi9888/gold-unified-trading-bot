"""Lock ownership, dead-owner recovery, PID reuse, child processes, corrupt metadata, atomic simultaneous recovery. Real processes, real kills (no mocks of the OS)."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from gold_unified.lock import FileLock, LockBusy, process_start, run_child, same_process_alive

ROOT = r"C:\GOLD_UNIFIED"
PY = sys.executable


def spawn(code: str, *args):
    return subprocess.Popen([PY, "-I", "-c", f"import sys; sys.path.insert(0, r'{ROOT}')\n{code}", *map(str, args)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def wait_for(path: Path, timeout=20):
    t = time.time() + timeout
    while time.time() < t:
        if path.exists():
            return True
        time.sleep(0.05)
    return False


def alive(pid: int) -> bool:
    return process_start(pid) is not None


def sleeper():
    return subprocess.Popen([PY, "-I", "-c", "import time; time.sleep(120)"])


HOLD = "from gold_unified.lock import FileLock\nimport time, pathlib\nwith FileLock(sys.argv[1], wait_s=0):\n    pathlib.Path(sys.argv[2]).write_text('held')\n    time.sleep(60)\n"


def write_meta(path: Path, pid: int, start: int, children=()):
    path.write_text(json.dumps(dict(v=2, token="old-token", pid=pid, start=start, created=0, children=list(children))), encoding="utf-8")


# ------------------------------------------------------------------ owner exits normally
def test_normal_exit_removes_the_lock(tmp_path):
    lock = tmp_path / "x.lock"
    p = spawn("from gold_unified.lock import FileLock\nwith FileLock(sys.argv[1], wait_s=0): pass\n", lock)
    assert p.wait(30) == 0
    assert not lock.exists()
    with FileLock(lock, wait_s=0):
        meta = json.loads(lock.read_text())
        assert meta["pid"] == os.getpid() and meta["start"] == process_start(os.getpid()) and meta["start"] > 0
    assert not lock.exists()


# ------------------------------------------------------------------ owner force-killed
def test_force_killed_owner_leaves_a_lock_that_is_recovered(tmp_path):
    lock, ready = tmp_path / "x.lock", tmp_path / "ready"
    p = spawn(HOLD, lock, ready)
    assert wait_for(ready)
    with pytest.raises(LockBusy):                                   # live owner: never taken over
        FileLock(lock, wait_s=0).__enter__()
    p.kill()
    p.wait()
    assert lock.exists()                                            # a killed process cannot clean up
    old = json.loads(lock.read_text())
    assert old["pid"] == p.pid
    with FileLock(lock, wait_s=0):                                  # verified dead -> recovered
        new = json.loads(lock.read_text())
        assert new["pid"] == os.getpid() and new["token"] != old["token"]
    assert not lock.exists()


# ------------------------------------------------------------------ a live owner is never overruled, however old the lock or small the ttl
def test_live_owner_is_never_removed_even_when_the_lock_is_ancient(tmp_path):
    lock = tmp_path / "x.lock"
    s = sleeper()
    try:
        write_meta(lock, s.pid, process_start(s.pid))
        os.utime(lock, (0, 0))
        with pytest.raises(LockBusy):
            FileLock(lock, wait_s=0, ttl_s=0).__enter__()
        assert json.loads(lock.read_text())["token"] == "old-token"
    finally:
        s.kill()


# ------------------------------------------------------------------ PID reuse
def test_reused_pid_with_a_different_start_time_is_not_the_owner(tmp_path):
    lock = tmp_path / "x.lock"
    me, start = os.getpid(), process_start(os.getpid())
    write_meta(lock, me, start)                                     # the real owner: alive -> busy
    with pytest.raises(LockBusy):
        FileLock(lock, wait_s=0).__enter__()
    write_meta(lock, me, start + 123456789)                         # same pid number, another process (reuse): the original owner is gone
    assert not same_process_alive(me, start + 123456789)
    with FileLock(lock, wait_s=0):
        assert json.loads(lock.read_text())["token"] != "old-token"


# ------------------------------------------------------------------ parent dies, child alive
def test_child_still_running_keeps_the_lock_until_it_ends(tmp_path):
    lock = tmp_path / "x.lock"
    dead_owner = spawn("pass")
    dead_owner.wait()
    ch = sleeper()
    try:
        write_meta(lock, dead_owner.pid, 1, children=[dict(pid=ch.pid, start=process_start(ch.pid))])
        with pytest.raises(LockBusy) as e:
            FileLock(lock, wait_s=0).__enter__()
        assert "child is still running" in str(e.value)
        assert json.loads(lock.read_text())["token"] == "old-token"
    finally:
        ch.kill()
        ch.wait()
    with FileLock(lock, wait_s=0):                                  # child gone too -> recovered
        pass


def test_killed_parent_cannot_leave_an_orphan_child_running(tmp_path):
    lock, ready, childpid = tmp_path / "x.lock", tmp_path / "ready", tmp_path / "childpid"
    code = ("from gold_unified.lock import FileLock, run_child\nimport pathlib, subprocess, sys, threading, time\n"
            "with FileLock(sys.argv[1], wait_s=0):\n"
            "    def go():\n        run_child([sys.executable, '-I', '-c', 'import time; time.sleep(120)'], timeout=300)\n"
            "    threading.Thread(target=go, daemon=True).start()\n"
            "    for _ in range(1200):\n"
            "        m = __import__('json').loads(pathlib.Path(sys.argv[1]).read_text())\n"
            "        if m['children']:\n            pathlib.Path(sys.argv[3]).write_text(str(m['children'][0]['pid'])); pathlib.Path(sys.argv[2]).write_text('x'); break\n"
            "        time.sleep(0.05)\n    time.sleep(120)\n")
    p = spawn(code, lock, ready, childpid)
    assert wait_for(ready, 90), p.stderr.read() if p.poll() is not None else "not ready"
    cpid = int(childpid.read_text())
    assert alive(cpid)
    meta = json.loads(lock.read_text())
    assert meta["children"][0]["pid"] == cpid                       # the child is recorded in the lock
    p.kill()                                                        # TerminateProcess, like the Task Scheduler time limit
    p.wait()
    t = time.time() + 10
    while alive(cpid) and time.time() < t:
        time.sleep(0.1)
    assert not alive(cpid), "the child survived its killed parent (job object did not take effect)"
    with FileLock(lock, wait_s=0):                                  # and the lock is recoverable now
        pass


# ------------------------------------------------------------------ corrupt / incomplete metadata fails closed
@pytest.mark.parametrize("content", [b"", b"{not json", b'{"v": 2, "pid": 1}', b'{"token": "t", "pid": "x", "start": 1}', b'{"token":"t","pid":1,"start":1,"children":[{"pid":"a"}]}', b"\xff\xfe\x00garbage"])
def test_corrupt_metadata_is_never_deleted(tmp_path, content):
    lock = tmp_path / "x.lock"
    lock.write_bytes(content)
    with pytest.raises(LockBusy) as e:
        FileLock(lock, wait_s=0).__enter__()
    assert "FAIL-CLOSED" in str(e.value)
    assert lock.read_bytes() == content                             # untouched


def test_old_format_pid_lock(tmp_path):
    lock = tmp_path / "x.lock"
    dead = spawn("pass")
    dead.wait()
    lock.write_text(str(dead.pid))                                  # legacy pid-only lock of a dead process -> safe to recover
    with FileLock(lock, wait_s=0):
        pass
    s = sleeper()
    try:
        lock.write_text(str(s.pid))                                 # legacy lock of a live pid: identity unprovable -> held
        with pytest.raises(LockBusy):
            FileLock(lock, wait_s=0).__enter__()
    finally:
        s.kill()


# ------------------------------------------------------------------ simultaneous stale recovery: exactly one winner
def test_simultaneous_recovery_has_exactly_one_winner(tmp_path):
    lock, go = tmp_path / "x.lock", tmp_path / "go"
    dead = spawn("pass")
    dead.wait()
    write_meta(lock, dead.pid, 1)
    code = ("from gold_unified.lock import FileLock, LockBusy\nimport pathlib, time, sys\n"
            "while not pathlib.Path(sys.argv[2]).exists(): time.sleep(0.001)\n"
            "try:\n    with FileLock(sys.argv[1], wait_s=0):\n        print('WON', flush=True); time.sleep(3)\nexcept LockBusy:\n    print('BUSY')\n")
    procs = [spawn(code, lock, go) for _ in range(8)]
    time.sleep(2.5)                                                 # let every worker reach the starting line
    go.write_text("go")
    outs = [p.communicate(timeout=60)[0].split() for p in procs]
    flat = [w for o in outs for w in o]
    assert flat.count("WON") == 1 and flat.count("BUSY") == 7, outs


# ------------------------------------------------------------------ normal concurrent use still works (mutual exclusion + waiting)
def test_concurrent_critical_sections_do_not_overlap(tmp_path):
    lock, counter = tmp_path / "x.lock", tmp_path / "n.txt"
    counter.write_text("0")
    code = ("from gold_unified.lock import FileLock\nimport pathlib, sys, time\n"
            "for _ in range(15):\n"
            "    with FileLock(sys.argv[1], wait_s=120):\n"
            "        p = pathlib.Path(sys.argv[2]); v = int(p.read_text()); time.sleep(0.005); p.write_text(str(v + 1))\n")
    procs = [spawn(code, lock, counter) for _ in range(4)]
    for p in procs:
        out, err = p.communicate(timeout=240)
        assert p.returncode == 0, err
    assert int(counter.read_text()) == 60
    assert not lock.exists()


def test_release_removes_only_our_own_lock(tmp_path):
    lock = tmp_path / "x.lock"
    lk = FileLock(lock, wait_s=0)
    lk.__enter__()
    write_meta(lock, os.getpid(), process_start(os.getpid()))        # someone else's metadata replaced ours
    lk.__exit__(None, None, None)
    assert lock.exists() and json.loads(lock.read_text())["token"] == "old-token"


# ------------------------------------------------------------------ run_child behaves like subprocess.run
def test_run_child_output_exit_code_and_timeout(tmp_path):
    r = run_child([PY, "-I", "-c", "import sys; print('hi'); sys.stderr.write('err'); sys.exit(3)"], timeout=30)
    assert (r.returncode, r.stdout.strip(), r.stderr) == (3, "hi", "err")
    t = time.time()
    with pytest.raises(subprocess.TimeoutExpired):
        run_child([PY, "-I", "-c", "import time; time.sleep(60)"], timeout=1)
    assert time.time() - t < 15


def test_children_are_registered_while_running_and_dropped_after(tmp_path):
    lock = tmp_path / "x.lock"
    with FileLock(lock, wait_s=0):
        r = run_child([PY, "-I", "-c", "import time; time.sleep(0.5)"], timeout=30)
        assert r.returncode == 0
        assert json.loads(lock.read_text())["children"] == []
