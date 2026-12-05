"""How the Workbench opens in Firefox: its own profile, one tab, raised.

osint_server.py serves the Workbench; this module owns the browser side of a
launch — the profile under $XDG_RUNTIME_DIR, the prefs written into it, the
argv, and raising the window afterwards. Image-wide Firefox behaviour (what
any Firefox on the deck may contact) is NOT here: that is
/usr/lib/firefox-esr/distribution/policies.json (DEC-PHASE13-116). This file
only holds what is specific to the Workbench profile.

@decision DEC-PHASE13-118
@title The Workbench profile is prepared on every launch: memory cache, one reused tab, no restore prompt, raised
@status accepted
@rationale QA on the 1296c1b ISO (D2, D9): the Workbench profile grew to
  118 MB on tmpfs (39 MB of it the HTTP disk cache), every Open / This network
  / Workbench press added another tab (four by the end), Firefox offered to
  "restore previous session", and the window sometimes stayed behind the
  Cockpit. Measured in a trixie container with firefox-esr 153.8.0esr
  (tests/integration/firefox-quiet/handoff.sh keeps checking it): a second
  `firefox-esr --profile P URL` hands URL to the instance already running on
  P — and only to that one; an instance on another profile never received
  it — with or without --no-remote, so --no-remote is dropped as a flag that
  no longer does what its name says. With
  browser.link.open_newwindow.override.external = 1 in P the handed-off URL
  replaces the current tab: three hand-offs left one Workbench tab, not
  four. So the profile gets a user.js written on every launch (the code is
  the authority; a hand edit in the profile does not survive a launch): disk
  cache off and a bounded memory cache, external URLs into the current tab,
  no session restore or restore infobar, no close-tab warning. When no
  Firefox owns the profile, the old session files are deleted first, so a
  crashed or killed Workbench never comes back as a restore prompt. After the
  hand-off the window is raised with an EWMH _NET_ACTIVE_WINDOW request
  marked as coming from a pager (source 2), which xfwm4 honours even when it
  would refuse the application's own focus request; libX11 via ctypes,
  because the image carries no wmctrl/xdotool. Every step is best effort:
  a profile that cannot be prepared or a window that cannot be raised still
  opens the Workbench, never blocks it.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import os
import shutil
import time

PROFILE_NAME = "orionx-workbench"

# Workbench-profile prefs. user.js is re-read at every Firefox start and wins
# over prefs.js, so writing it each launch makes this dict the one authority.
# Prefs that must hold for EVERY Firefox on the deck belong in policies.json.
WORKBENCH_PREFS: dict[str, object] = {
    # D2: no HTTP disk cache on tmpfs; the memory cache is bounded (KiB).
    "browser.cache.disk.enable": False,
    "browser.cache.disk.capacity": 0,
    "browser.cache.memory.capacity": 32768,
    # D9: a URL handed to the running Workbench replaces the current tab.
    "browser.link.open_newwindow.override.external": 1,
    # D9: no "restore previous session" — not after a crash, not as an infobar.
    "browser.sessionstore.resume_from_crash": False,
    "browser.sessionstore.max_resumed_crashes": 0,
    "browser.startup.couldRestoreSession.count": -1,
    "browser.startup.page": 0,
    "toolkit.startup.max_resumed_crashes": -1,
    "browser.tabs.warnOnClose": False,
    "browser.warnOnQuit": False,
}


def profile_dir(runtime_dir: str | None = None) -> str:
    base = runtime_dir or os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/orionx-{os.getuid()}"
    return os.path.join(base, PROFILE_NAME)


def user_js(prefs: dict[str, object] | None = None) -> str:
    """The user.js text for `prefs`. Pure."""
    import json
    lines = ["// Written by orionx-osint on every Workbench launch (DEC-PHASE13-118).",
             "// Edits here are overwritten; change scripts/osint/workbench_browser.py."]
    for key, value in (prefs or WORKBENCH_PREFS).items():
        lines.append("user_pref(%s, %s);" % (json.dumps(key), json.dumps(value)))
    return "\n".join(lines) + "\n"


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def profile_owner(profile: str) -> int | None:
    """PID of the Firefox that has `profile` open, else None.

    Firefox on Linux marks an open profile with a `lock` symlink whose target
    is "<ip>:+<pid>". A dangling one (Firefox killed) names a dead pid.
    """
    try:
        target = os.readlink(os.path.join(profile, "lock"))
        pid = int(target.rsplit("+", 1)[1])
    except (OSError, IndexError, ValueError):
        return None
    return pid if _pid_alive(pid) else None


def prepare_profile(profile: str) -> int | None:
    """Make the profile ready to open; return the pid of a Firefox already on it.

    Best effort: an OSError is reported and swallowed, because a Workbench
    with default prefs is better than no Workbench.
    """
    owner = profile_owner(profile)
    try:
        os.makedirs(os.path.dirname(profile), exist_ok=True)
        os.makedirs(profile, mode=0o700, exist_ok=True)
        os.chmod(profile, 0o700)          # makedirs' mode applies only on create
        if owner is None:
            for name in ("sessionstore.jsonlz4", "sessionstore-backups"):
                path = os.path.join(profile, name)
                if os.path.isdir(path):
                    shutil.rmtree(path, ignore_errors=True)
                elif os.path.lexists(path):
                    os.unlink(path)
        tmp = os.path.join(profile, "user.js.%d.tmp" % os.getpid())
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(user_js())
        os.replace(tmp, os.path.join(profile, "user.js"))
    except OSError as exc:
        print("[orionx-osint] could not prepare the Workbench profile %s (%s); "
              "opening it anyway" % (profile, exc), flush=True)
    return owner


def firefox_argv(firefox: str, profile: str, url: str) -> list[str]:
    """Pure. No --no-remote: see DEC-PHASE13-118 — the hand-off to the running
    Workbench instance is what keeps it to one window and one tab."""
    return [firefox, "--profile", profile, url]


# --- raising the window (EWMH, via libX11) ---------------------------------

class _XClientMessage(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong),
                ("send_event", ctypes.c_int), ("display", ctypes.c_void_p),
                ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int), ("data", ctypes.c_long * 5)]


class _XEvent(ctypes.Union):
    _fields_ = [("xclient", _XClientMessage), ("pad", ctypes.c_long * 24)]


def _x11():
    name = ctypes.util.find_library("X11") or "libX11.so.6"
    lib = ctypes.CDLL(name)
    lib.XOpenDisplay.restype = ctypes.c_void_p
    lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
    lib.XDefaultRootWindow.restype = ctypes.c_ulong
    lib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    lib.XInternAtom.restype = ctypes.c_ulong
    lib.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
    lib.XGetWindowProperty.argtypes = [
        ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long, ctypes.c_long,
        ctypes.c_int, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
        ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_ulong),
        ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_void_p)]
    lib.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int,
                               ctypes.c_long, ctypes.POINTER(_XEvent)]
    lib.XFree.argtypes = [ctypes.c_void_p]
    lib.XFlush.argtypes = [ctypes.c_void_p]
    lib.XCloseDisplay.argtypes = [ctypes.c_void_p]
    return lib


def _cardinals(lib, dpy, window: int, atom: int) -> list[int]:
    """A 32-bit-format window property as Python ints ([] if absent)."""
    actual_type, actual_format = ctypes.c_ulong(), ctypes.c_int()
    nitems, after, data = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p()
    rc = lib.XGetWindowProperty(dpy, window, atom, 0, 4096, 0, 0,   # AnyPropertyType
                                ctypes.byref(actual_type), ctypes.byref(actual_format),
                                ctypes.byref(nitems), ctypes.byref(after), ctypes.byref(data))
    if rc != 0 or not data.value:
        return []
    try:
        if actual_format.value != 32:
            return []
        # Xlib hands 32-bit properties back as C longs.
        arr = ctypes.cast(data, ctypes.POINTER(ctypes.c_ulong * nitems.value)).contents
        return [int(v) for v in arr]
    finally:
        lib.XFree(data)


def raise_window(pid: int, timeout: float = 10.0, display: str | None = None) -> bool:
    """Ask the window manager to activate the top-level window of `pid`.

    Polls _NET_CLIENT_LIST for a window whose _NET_WM_PID is `pid` (Firefox
    maps its window a second or more after exec) and sends
    _NET_ACTIVE_WINDOW with source indication 2 (pager). True when a request
    was sent. Never raises.
    """
    display = display if display is not None else os.environ.get("DISPLAY", "")
    if not display:
        return False
    try:
        lib = _x11()
    except OSError:
        return False
    dpy = lib.XOpenDisplay(display.encode())
    if not dpy:
        return False
    try:
        root = lib.XDefaultRootWindow(dpy)
        client_list = lib.XInternAtom(dpy, b"_NET_CLIENT_LIST", 0)
        wm_pid = lib.XInternAtom(dpy, b"_NET_WM_PID", 0)
        active = lib.XInternAtom(dpy, b"_NET_ACTIVE_WINDOW", 0)
        deadline = time.monotonic() + timeout
        while True:
            mine = [w for w in _cardinals(lib, dpy, root, client_list)
                    if _cardinals(lib, dpy, w, wm_pid)[:1] == [pid]]
            if mine:
                ev = _XEvent()
                ev.xclient.type = 33                       # ClientMessage
                ev.xclient.send_event = 1
                ev.xclient.window = mine[-1]               # newest-stacked of its windows
                ev.xclient.message_type = active
                ev.xclient.format = 32
                ev.xclient.data[0] = 2                     # source: pager
                ev.xclient.data[1] = 0                     # CurrentTime
                mask = (1 << 20) | (1 << 19)               # SubstructureRedirect|Notify
                lib.XSendEvent(dpy, root, 0, mask, ctypes.byref(ev))
                lib.XFlush(dpy)
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.25)
    except Exception:                                      # noqa: BLE001 - best effort, never block the launch
        return False
    finally:
        lib.XCloseDisplay(dpy)
