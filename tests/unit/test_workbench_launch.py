"""One Workbench server per session, and the Workbench's Firefox profile.

QA D3 (1296c1b ISO): servers on 8787, 8788 and 8789 all alive, the Orion Tools
tile flapping RUNNING/STOPPED. The liveness test was an HTTP probe that a busy
server could miss (DEC-PHASE13-117 replaced it with a lifetime flock). These
tests run the real server as real processes; a frozen (SIGSTOPped) server is
the stand-in for "busy" — the case the old probe got wrong.

QA D9 / D2: tabs piling up, a restore prompt, a 118 MB profile on tmpfs
(DEC-PHASE13-118) — the profile preparation is tested on a real directory.
"""
from __future__ import annotations

import fcntl
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "scripts" / "osint"
WEB = REPO / "iso" / "config" / "includes.chroot" / "opt" / "orionx" / "osint"
sys.path.insert(0, str(SRC))

import workbench_browser as WB  # noqa: E402


@pytest.fixture
def rundir():
    d = REPO / "tmp" / ("pytest-workbench-%d-%d" % (os.getpid(), time.monotonic_ns()))
    d.mkdir(parents=True)
    yield d
    shutil.rmtree(d, ignore_errors=True)


def free_port() -> int:
    """A port with the 7 above it free too (bind() walks up to +7)."""
    for _ in range(200):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            base = s.getsockname()[1]
        if base > 65000:
            continue
        if all(not listening(base + i) for i in range(8)):
            return base
    raise RuntimeError("no free port block")


def listening(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.2)
        return s.connect_ex(("127.0.0.1", port)) == 0


def env(rundir: Path) -> dict:
    e = dict(os.environ, XDG_RUNTIME_DIR=str(rundir), ORIONX_PROC_ROUTE="/dev/null",
             ORIONX_PROC_ROUTE6="/dev/null", PYTHONDONTWRITEBYTECODE="1")
    e.pop("DISPLAY", None)
    return e


def launch(rundir: Path, *args: str) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, str(SRC / "osint_server.py"), "--root", str(WEB),
                             "--no-browser", *args], env=env(rundir),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def status(rundir: Path) -> tuple[int, dict, float]:
    t0 = time.monotonic()
    r = subprocess.run([sys.executable, str(SRC / "osint_server.py"), "--status", "--json"],
                       env=env(rundir), capture_output=True, text=True, timeout=30)
    return r.returncode, json.loads(r.stdout), time.monotonic() - t0


def wait_running(rundir: Path, timeout: float = 15.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        rc, st, _ = status(rundir)
        if rc == 0:
            return st
        time.sleep(0.2)
    raise AssertionError("no server came up: %r" % (st,))


def stop_all(procs):
    for p in procs:
        if p.poll() is None:
            p.send_signal(signal.SIGCONT)
            p.terminate()
    for p in procs:
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()


def test_simultaneous_launches_start_exactly_one_server(rundir):
    port = free_port()
    procs = [launch(rundir, "--port", str(port)) for _ in range(5)]
    try:
        st = wait_running(rundir)
        time.sleep(1.0)
        alive = [p for p in procs if p.poll() is None]
        exited = [p for p in procs if p.poll() is not None]
        assert len(alive) == 1, "expected one server, %d processes still running" % len(alive)
        assert st["pid"] == alive[0].pid and st["port"] == port
        for p in exited:
            out = p.stdout.read()
            assert p.returncode == 0 and ("already serving on :%d" % port) in out, out
        assert [port + i for i in range(1, 8) if listening(port + i)] == []
    finally:
        stop_all(procs)


def test_a_frozen_server_is_still_running_and_still_reused(rundir):
    """The D3 regression: the old probe called a busy server 'not running'
    and the next launch bound port+1."""
    port = free_port()
    server = launch(rundir, "--port", str(port))
    try:
        wait_running(rundir)
        os.kill(server.pid, signal.SIGSTOP)
        rc, st, took = status(rundir)
        assert rc == 0 and st["running"] is True and st["state"] == "running", st
        assert st["pid"] == server.pid and st["answering"] is False, st
        assert took < 5.0, "status took %.1f s on a frozen server" % took
        second = launch(rundir, "--port", str(port))
        out, _ = second.communicate(timeout=20)
        assert second.returncode == 0 and ("already serving on :%d" % port) in out, out
        assert not listening(port + 1), "a second server bound :%d" % (port + 1)
    finally:
        stop_all([server])


def test_a_killed_server_reads_stopped_and_the_next_launch_serves(rundir):
    port = free_port()
    server = launch(rundir, "--port", str(port))
    try:
        wait_running(rundir)
        server.kill()
        server.wait(timeout=5)
        assert (rundir / "orionx-osint.port").exists(), "SIGKILL leaves the state file behind"
        rc, st, _ = status(rundir)
        assert rc == 3 and st["state"] == "stopped" and st["running"] is False, st
        again = launch(rundir, "--port", str(port))
        try:
            st = wait_running(rundir)
            assert st["pid"] == again.pid and st["port"] == port, st
        finally:
            stop_all([again])
    finally:
        stop_all([server])


def test_new_server_never_replaces_the_operators_one(rundir):
    port = free_port()
    server = launch(rundir, "--port", str(port))
    extra = None
    try:
        first = wait_running(rundir)
        extra = launch(rundir, "--new", "--port", str(port))
        deadline = time.monotonic() + 15
        while not listening(port + 1) and time.monotonic() < deadline:
            time.sleep(0.2)
        assert listening(port + 1), "--new should serve on the next port"
        rc, st, _ = status(rundir)
        assert rc == 0 and st["pid"] == first["pid"] == server.pid, st
    finally:
        stop_all([p for p in (server, extra) if p])


def test_stop_then_status_reads_stopped(rundir):
    port = free_port()
    server = launch(rundir, "--port", str(port))
    try:
        wait_running(rundir)
        r = subprocess.run([sys.executable, str(SRC / "osint_server.py"), "--stop"],
                           env=env(rundir), capture_output=True, text=True, timeout=30)
        assert r.returncode == 0 and "stopped" in r.stdout, r.stdout
        rc, st, _ = status(rundir)
        assert rc == 3 and st["state"] == "stopped", st
        assert not (rundir / "orionx-osint.port").exists()
    finally:
        stop_all([server])


def test_lock_held_without_a_published_port_reads_starting(rundir):
    fd = os.open(str(rundir / "orionx-osint.lock"), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rc, st, _ = status(rundir)
        assert rc == 4 and st["state"] == "starting" and st["running"] is False, st
        import osint_server as S
        assert S.claim_or_find(rundir / "orionx-osint.port", wait=0.3) == (None, None)
    finally:
        os.close(fd)


# --- the Workbench's Firefox profile (DEC-PHASE13-118) ----------------------

def test_argv_hands_off_to_the_running_workbench():
    argv = WB.firefox_argv("/usr/bin/firefox-esr", "/run/user/1000/orionx-workbench", "http://127.0.0.1:8787/")
    assert argv == ["/usr/bin/firefox-esr", "--profile", "/run/user/1000/orionx-workbench",
                    "http://127.0.0.1:8787/"]
    assert WB.profile_dir("/run/user/1000") == "/run/user/1000/orionx-workbench"


def test_user_js_carries_every_workbench_pref():
    text = WB.user_js()
    for key, value in WB.WORKBENCH_PREFS.items():
        assert "user_pref(%s, %s);" % (json.dumps(key), json.dumps(value)) in text
    # The prefs the QA defects turn on: one tab (D9), no restore prompt (D9),
    # no disk cache on tmpfs (D2). A future edit must not drop them silently.
    assert WB.WORKBENCH_PREFS["browser.link.open_newwindow.override.external"] == 1
    assert WB.WORKBENCH_PREFS["browser.startup.couldRestoreSession.count"] == -1
    assert WB.WORKBENCH_PREFS["browser.sessionstore.resume_from_crash"] is False
    assert WB.WORKBENCH_PREFS["browser.cache.disk.enable"] is False


def test_prepare_profile_clears_a_dead_session_and_writes_user_js(rundir):
    prof = rundir / "orionx-workbench"
    (prof / "sessionstore-backups").mkdir(parents=True)
    (prof / "sessionstore-backups" / "recovery.jsonlz4").write_bytes(b"x")
    (prof / "sessionstore.jsonlz4").write_bytes(b"x")
    os.symlink("127.0.0.1:+999999999", prof / "lock")          # Firefox was killed
    assert WB.prepare_profile(str(prof)) is None
    assert not (prof / "sessionstore.jsonlz4").exists()
    assert not (prof / "sessionstore-backups").exists()
    assert (prof / "user.js").read_text() == WB.user_js()
    assert (prof.stat().st_mode & 0o777) == 0o700


def test_prepare_profile_leaves_a_live_firefoxs_session_alone(rundir):
    prof = rundir / "orionx-workbench"
    prof.mkdir()
    (prof / "sessionstore.jsonlz4").write_bytes(b"x")
    os.symlink("127.0.0.1:+%d" % os.getpid(), prof / "lock")    # "Firefox" is this process
    assert WB.prepare_profile(str(prof)) == os.getpid()
    assert (prof / "sessionstore.jsonlz4").exists()


def test_raise_window_without_a_display_is_a_quiet_no():
    assert WB.raise_window(os.getpid(), timeout=0.1, display="") is False
