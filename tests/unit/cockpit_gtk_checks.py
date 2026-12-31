"""GTK behaviour checks for the Cockpit; driven by tests/unit/test_cockpit_gtk.sh.

Needs a display (xvfb-run). Writes only under a temporary HOME.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
WORK = Path(tempfile.mkdtemp(prefix="orionx-gtk-"))
HOME = WORK / "home"
HOME.mkdir()
os.environ["HOME"] = str(HOME)
BIN = WORK / "bin"
BIN.mkdir()
os.environ["PATH"] = f"{BIN}:{os.environ.get('PATH', '/usr/bin:/bin')}"
# DEC-PHASE13-210 (#242): the longest tag a real image carries (qemu-test's
# dev-qemu-<run id>), so the 1280 px header checks below hold for it too.
(WORK / "orionx-version").write_text(
    "ISO_VERSION=dev-qemu-48994454131\nEDITION=Phoenix Edition\nGIT_DESCRIBE=c541482\n"
    "BUILD_TIMESTAMP=2026-12-12T09:10:11Z\nBUILD_ORIGIN=ci run 48994454131\n"
    "GIT_HEAD_SHA=c541482aa1b2\nGIT_HEAD_TITLE=feat(#242): one version reader (a=b)\n"
    "NEBULA_MODEL_TAG=qwen3.5:2b-instruct-q4_K_M\n", encoding="utf-8")
os.environ["ORIONX_VERSION_FILE"] = str(WORK / "orionx-version")
sys.path.insert(0, str(ROOT / "scripts"))

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

PASS = FAIL = 0


def ck(cond: bool, msg: str) -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  PASS: " + msg)
    else:
        FAIL += 1
        print("  FAIL: " + msg)


def pump(seconds: float = 0.3) -> None:
    end = time.time() + seconds
    while time.time() < end:
        # Bounded by the clock too: under emulation the 160 ms LIVE redraw can
        # keep an event pending forever, and an unbounded inner loop hung.
        while Gtk.events_pending() and time.time() < end:
            Gtk.main_iteration_do(False)
        time.sleep(0.01)


def wait_for(cond, timeout: float = 10.0) -> bool:
    """Pump until cond() is true (emulated amd64 is slow; fixed sleeps flaked)."""
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        pump(0.1)
    return bool(cond())


def stub(name: str, body: str) -> None:
    p = BIN / name
    p.write_text("#!/bin/sh\n" + body + "\n")
    p.chmod(0o755)


def walk(w):
    yield w
    if isinstance(w, Gtk.Container):
        for c in w.get_children():
            yield from walk(c)


SHOTS = Path(os.environ["ORIONX_GTK_SHOTS"]) if os.environ.get("ORIONX_GTK_SHOTS") else None


def shot(win, name: str) -> None:
    """With ORIONX_GTK_SHOTS=DIR, save what X has on screen for `win` as DIR/name.png."""
    if SHOTS is None:
        return
    from gi.repository import Gdk as _Gdk  # noqa: PLC0415
    pump(0.6)
    gw = win.get_window()
    pb = _Gdk.pixbuf_get_from_window(gw, 0, 0, gw.get_width(), gw.get_height()) if gw else None
    if pb is not None:
        pb.savev(str(SHOTS / f"{name}.png"), "png", [], [])
        print(f"  (screenshot {SHOTS / (name + '.png')}: {pb.get_width()}x{pb.get_height()})")


stub("orionx-event", 'echo "$*" >> "$HOME/events.log"; exit 0')
from cockpit_tabs.helpers import ux  # noqa: E402
from cockpit_tabs.helpers import optional_view as OV  # noqa: E402


def _opt(tid, group, state, **kw):
    base = {"id": tid, "name": tid.capitalize(), "group": group, "state": state, "reason": "", "version": "",
            "blurb": "", "size": "~10 MB", "can_install": state in ("not_installed", "failed"),
            "can_uninstall": False, "install_reason": "", "uninstall_reason": "", "progress": None,
            "last": None, "record": None}
    base.update(kw)
    return base


OPT_STATUS = {
    "groups": [{"id": "network", "name": "Network & hunting"}, {"id": "malware", "name": "Malware analysis"},
               {"id": "comms", "name": "Team comms"}, {"id": "deck", "name": "Deck: voice & peripherals"}],
    "tools": [
        _opt("zeek", "network", "active", version="zeek version 9.0.1",
             uninstall_reason="shipped with the image or installed outside orionx-optional; nothing it can safely remove"),
        _opt("geoip", "network", "installed", version="2026-11", can_uninstall=True, record={"apt": 1, "pip": 0, "paths": 1}),
        _opt("duckdb", "network", "not_installed"),
        _opt("clamav", "malware", "degraded", reason="virus signatures: 41 days old (limit 14)", can_uninstall=True,
             record={"apt": 6, "pip": 0, "paths": 0}),
        _opt("floss", "malware", "working", progress={"action": "install", "n": 3, "m": 5, "step": "run installer",
                                                     "line": "Downloading FLOSS v3.1.0..."}),
        _opt("ghidra", "malware", "failed", reason="installer exited 100: E: Unable to locate package openjdk-17-jdk"),
        _opt("element", "comms", "not_installed", can_install=False,
             install_reason="needs network: packages.element.io does not resolve"),
        _opt("signal", "comms", "not_installed", can_install=False, install_reason="blocked: owner decision"),
        _opt("bluetooth", "deck", "not_installed"),
    ],
    "summary": {"active": 1, "installed": 1, "degraded": 1, "failed": 1, "working": 1, "not_installed": 4},
}
OV.collect = lambda *a, **k: OPT_STATUS

TOASTS: list[tuple[str, str]] = []
ux.set_notifier(lambda m, lvl: TOASTS.append((lvl, m)))


def last_toast() -> tuple[str, str]:
    return TOASTS[-1] if TOASTS else ("", "")


# ---------------------------------------------------------------- settings drawer
print("[settings drawer: posture is a request; a failed write reverts and says why (#95)]")
from cockpit_tabs import settings_drawer as SDR  # noqa: E402

win = Gtk.Window()
aw = SDR.SettingsDrawer()
win.add(aw.box)
win.show_all()
pump(0.5)
cfg_dir = HOME / ".config" / "orionx"
cfg_dir.mkdir(parents=True, exist_ok=True)
aw._radios["1"].set_active(True)
pump(0.2)
ck((cfg_dir / "threat-posture").read_text() == "1\n", "selecting Tier 1 writes the request file")
lvl, msg = last_toast()
ck(msg.startswith("requested Tier 1") and "waiting for the deck to confirm" in msg and "survives reboot:" in msg,
   f"toast says requested + reboot truth, not 'set' ({msg})")
ck("enforced" not in aw._posture_status.get_text().split("—")[0], f"status line is not 'enforced' ({aw._posture_status.get_text()})")
aw.confirm_tier = lambda _t, _q: True      # the Tier 2 question is checked below (F5)
if os.geteuid() != 0:
    cfg_dir.chmod(0o500)
    aw._radios["2"].set_active(True)
    pump(0.2)
    cfg_dir.chmod(0o700)
    lvl, msg = last_toast()
    ck(lvl == "error" and "NOT changed" in msg and "threat-posture" in msg, f"unwritable config -> error toast ({msg})")
    ck(aw._radios["1"].get_active() and not aw._radios["2"].get_active(), "the radio reverts to the tier actually requested")
    ck((cfg_dir / "threat-posture").read_text() == "1\n", "request file unchanged")
else:
    print("  (skipped unwritable case: root)")

print("[settings drawer: Tier 2 and Tier 0 ask first, by mouse or arrow key; Cancel writes nothing (F5, DEC-PHASE13-097)]")
asked: list = []
aw.confirm_tier = lambda t, q: (asked.append((t, q)), False)[1]
req = cfg_dir / "threat-posture"
n0 = len(TOASTS)
aw._radios["2"].set_active(True)
pump(0.2)
ck(asked and asked[-1][0] == "2" and asked[-1][1].startswith("Switch to Tier 2 · Deception?")
   and "Decoys will answer anyone on" in asked[-1][1] and "Workbench off-deck links turn off" in asked[-1][1],
   f"Tier 2 asks first, naming the decoys and the Workbench ({asked[-1][1] if asked else 'not asked'!r})")
ck(aw._radios["1"].get_active() and not aw._radios["2"].get_active() and req.read_text() == "1\n",
   "Cancel puts the radio back on Tier 1 and writes nothing")
ck(any("unchanged: still Tier 1" in m for _l, m in TOASTS[n0:]), f"and says nothing changed ({TOASTS[n0:]})")
asked.clear()
_during = []
aw.confirm_tier = lambda t, q: (asked.append((t, q)), _during.append(aw._radios["1"].get_active()), False)[2]
aw._radios["0"].set_active(True)
pump(0.2)
ck(_during == [True], f"while the question is open the radio stays on the tier in force (QA N8) ({_during})")
ck(asked and asked[-1][0] == "0" and "Suricata and Zeek stop; nothing detects intrusions" in asked[-1][1]
   and aw._radios["1"].get_active() and req.read_text() == "1\n", "Tier 0 asks first too; Cancel keeps Tier 1")
from gi.repository import Gdk  # noqa: E402

# An arrow key moves a GTK radio group's selection AND activates it: the
# question must come up for that too (F5: "one arrow key with immediate effect").
win.present()
aw._radios["1"].grab_focus()
pump(0.3)
asked.clear()
kev = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
kev.key.window = win.get_window()
kev.key.keyval = Gdk.KEY_Down
_ok, _keys = Gdk.Keymap.get_default().get_entries_for_keyval(Gdk.KEY_Down)
kev.key.hardware_keycode = _keys[0].keycode if _ok and _keys else 116
kev.set_device(Gdk.Display.get_default().get_default_seat().get_keyboard())
Gtk.main_do_event(kev)
pump(0.3)
ck(asked and asked[-1][0] == "2", f"the Down arrow onto Tier 2 asks first ({[a[0] for a in asked]})")
ck(aw._radios["1"].get_active() and req.read_text() == "1\n", "and, cancelled, leaves Tier 1 requested")
asked.clear()
aw.confirm_tier = lambda t, q: (asked.append((t, q)), True)[1]
aw._radios["2"].set_active(True)
pump(0.2)
ck(req.read_text() == "2\n" and aw._radios["2"].get_active(), "OK requests Tier 2")
asked.clear()
aw._radios["1"].set_active(True)
pump(0.2)
ck(not asked and req.read_text() == "1\n", "Tier 1 asks nothing")
tips = [rb.get_tooltip_text() or "" for rb in aw._radios.values()]
ck(not any("DEC-" in t for t in tips), f"no decision id in the tier tooltips (F17) ({tips})")

print("[settings drawer: a scrim for the Cockpit to lay under the open drawer (F19)]")
closed = []
sw_win = Gtk.Window()
sw_win.set_default_size(200, 120)
ov = Gtk.Overlay()
ov.add(Gtk.Label(label="tab content"))
scrim = SDR.build_scrim(lambda: closed.append(1))
ov.add_overlay(scrim)
sw_win.add(ov)
sw_win.show_all()
pump(0.3)
ck(not scrim.get_visible(), "the scrim stays hidden through show_all()")
scrim.show()
pump(0.3)
_pev = Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
_pev.button.button = 1
scrim.emit("button-press-event", _pev)
ck(closed == [1] and scrim.get_allocated_width() >= 190, "a click on the scrim calls the Cockpit's close, over the whole tab")
_gw = sw_win.get_window()
_pb = Gdk.pixbuf_get_from_window(_gw, 2, 2, 1, 1) if _gw else None
_px = _pb.get_pixels()[:3] if _pb is not None else b"\xff\xff\xff"
ck(max(_px) < 200, f"and it dims what is under it (pixel {tuple(_px)})")
sw_win.destroy()

print("[settings drawer: R.A.I.N. test reports the real outcome (UX-12)]")
stub("orionx-rain", 'echo "paplay: no audio device" >&2; exit 3')
n0 = len(TOASTS)
aw._on_rain_test(None)
wait_for(lambda: any("exit 3" in m for _l, m in TOASTS[n0:]))
msgs = [m for _l, m in TOASTS[n0:]]
ck(any("✗ R.A.I.N. test failed (exit 3): paplay: no audio device" in m for m in msgs), f"failed test says so with the error ({msgs})")
ck(not any("played" in m and "✗" not in m for m in msgs[1:]), "no success toast after a failure")
stub("orionx-rain", "exit 0")
n0 = len(TOASTS)
aw._on_rain_test(None)
wait_for(lambda: any("exit 0" in m for _l, m in TOASTS[n0:]))
ck(any("exit 0" in m for _l, m in TOASTS[n0:]), "exit 0 is reported as exit 0, with the next step if nothing was heard")
(BIN / "orionx-rain").unlink()
n0 = len(TOASTS)
aw._on_rain_test(None)
wait_for(lambda: any("not installed" in m for _l, m in TOASTS[n0:]))
ck(any("not installed" in m for _l, m in TOASTS[n0:]), "missing orionx-rain -> 'not installed'")

print("[settings drawer: a starting IDS is not IDS DOWN; a cleared warning withdraws its toast (DEC-PHASE13-110)]")
_real_rs = SDR.P.read_status
_ok1 = {"tier": "1", "publish_every": 2.0, "ids_expected": True, "rules_usable": True, "ids_active": True,
        "sensors": {"suricata": {"wanted": True, "state": "active", "capture_ifaces": ["eth0"]}}}
_seq = {"st": dict(_ok1, ids_active=False, applying=True,
                   sensors={"suricata": {"wanted": True, "state": "activating", "capture_ifaces": ["eth0"]}})}
SDR.P.read_status = lambda *_a, **_k: dict(_seq["st"], ts=time.time())
aw._requested, aw._requested_at, aw._announced, aw._warned = "1", time.time() - 1, False, ""
n0 = len(TOASTS)
aw._posture_tick()
ck(len(TOASTS) == n0 and "IDS DOWN" not in aw._posture_status.get_text() and "starting" in aw._posture_status.get_text(),
   f"while the daemon starts the IDS: no toast, and it says starting ({aw._posture_status.get_text()!r})")
_seq["st"] = dict(_ok1, ids_active=False, sensors={"suricata": {"wanted": True, "state": "failed",
                                                                "capture_ifaces": ["eth0"]}})
aw._posture_tick()
ck(TOASTS[-1][0] == "error" and "IDS DOWN" in TOASTS[-1][1], f"a real failure is toasted as an error ({TOASTS[-1]})")
_seq["st"] = _ok1
aw._posture_tick()
ck(TOASTS[-1][0] == "ok" and TOASTS[-1][1].endswith("(resolved)") and "enforced" in TOASTS[-1][1],
   f"when it clears, the warning is replaced by the resolved line ({TOASTS[-1]})")
n1 = len(TOASTS)
aw._posture_tick()
ck(len(TOASTS) == n1, "and only once")
SDR.P.read_status = _real_rs

print("[settings drawer: R.A.I.N. settings go through rain_lib and toast (UX-13)]")
n0 = len(TOASTS)
aw._rain_vol.set_value(40)
wait_for(lambda: any("volume 40%" in m for _l, m in TOASTS[n0:]))
saved = (cfg_dir / "rain.json").read_text()
ck('"volume": 0.4' in saved, "volume saved through rain_lib.save_config")
ck(any("volume 40%" in m and "survives reboot:" in m for _l, m in TOASTS[n0:]), f"change toasts the setting + reboot truth ({TOASTS[n0:]})")

print("[settings drawer: Engine changes consent and warm-up in place, through their writers (#201)]")
stub("orionx-heal", 'echo "$*" >> "$HOME/heal-args"; exit 0')
ck(set(aw._consent) == {"block_ip", "kill_process", "quarantine_file", "isolate_node", "rotate_mesh_keys",
                        "revoke_matrix_session"} and all(c.get_active_id() == "off" for c in aw._consent.values()),
   "one control per action class, every unset class shown as off")
n0 = len(TOASTS)
aw._consent["block_ip"].set_active_id("confirm")
wait_for(lambda: (HOME / "heal-args").exists() and any("Block an attacking address: off → confirm" in m for _l, m in TOASTS[n0:]))
ck((HOME / "heal-args").read_text().split("\n")[0] == "autonomy block_ip confirm",
   "a change runs orionx-heal autonomy CLASS LEVEL (the one writer)")
ck(any(m.startswith("✓ auto-healing: Block an attacking address: off → confirm") for _l, m in TOASTS[n0:]),
   f"and toasts it in plain words ({TOASTS[n0:]})")
_eng_names = [w for w in walk(aw._engine_box) if isinstance(w, Gtk.Label) and w.get_text() == "Block an attacking address"]
ck(_eng_names and "class: block_ip" in (_eng_names[0].get_tooltip_text() or "")
   and not any(isinstance(w, Gtk.Label) and w.get_text() in aw._consent for w in walk(aw._engine_box)),
   "consent rows are plain words; the engine id is in the tooltip (F17)")
ck(not (cfg_dir / "autonomy.json").exists(), "the drawer itself writes no consent file")
aw.confirm_autonomous = lambda cls: False
before = (HOME / "heal-args").read_text()
aw._consent["kill_process"].set_active_id("autonomous")
pump(0.6)
ck((HOME / "heal-args").read_text() == before and aw._consent["kill_process"].get_active_id() == "off",
   "declining the autonomous warning changes nothing and puts the control back")
stub("orionx-heal", 'echo "orionx-heal: consent NOT changed — disk full" >&2; exit 1')
n0 = len(TOASTS)
aw._consent["isolate_node"].set_active_id("propose")
wait_for(lambda: any("NOT changed" in m for _l, m in TOASTS[n0:]))
ck(any(lvl == "error" and "NOT changed (Cut this deck off the network)" in m and "disk full" in m for lvl, m in TOASTS[n0:]),
   "a refused change says so, with the writer's reason")
stub("nebula", 'exit 0')
n0 = len(TOASTS)
aw._on_warm_now(None)
wait_for(lambda: any("warm-up finished" in m for _l, m in TOASTS[n0:]))
ck(any(m.startswith("✓ Nebula warm-up finished") for _l, m in TOASTS[n0:]), "Warm up now runs nebula warmup and reports it")
stub("systemctl", 'echo "$*" >> "$HOME/sysctl-args"; exit 0')
ev0 = (HOME / "events.log").read_text() if (HOME / "events.log").exists() else ""
n0 = len(TOASTS)
aw._warm_boot.set_active(True)
wait_for(lambda: any("at boot enabled" in m for _l, m in TOASTS[n0:]))
ck("enable nebula-warmup.service" in (HOME / "sysctl-args").read_text(), "the boot switch runs systemctl enable")
pump(0.4)
ev1 = (HOME / "events.log").read_text() if (HOME / "events.log").exists() else ""
ck("Nebula warm-up at boot enabled" in ev1[len(ev0):], f"and the change is on the bus ({ev1[len(ev0):]!r})")
(BIN / "systemctl").unlink()
(BIN / "nebula").unlink()
win.destroy()

# ---------------------------------------------------------------- Auto-Healing (#95)
print("[auto-healing consent left the Cockpit: no tab, no write on open (DEC-PHASE13-049)]")
ck(not (cfg_dir / "autonomy.json").exists(), "nothing in the Cockpit wrote autonomy.json")

# ---------------------------------------------------------------- whole Cockpit
print("[cockpit: only the visible tab polls; probes never block the main loop (P1-5)]")
from importlib.machinery import SourceFileLoader  # noqa: E402

from gi.repository import Gdk  # noqa: E402

from cockpit_tabs.helpers.background import Poller  # noqa: E402

CK = SourceFileLoader("orionx_cockpit", str(ROOT / "scripts/cockpit/orionx-cockpit")).load_module()
CCAPP = sys.modules["cockpit_tabs.app"]
stub("systemctl", "sleep 3; echo inactive")      # a slow probe: must not stall the loop
Poller.instances.clear()
t0 = time.time()
cw = CK.Cockpit(tab="live")
build_s = time.time() - t0
cw.set_default_size(1366, 701)
cw.show_all()
# #222: first paint, before the (3 s) systemctl probe returns: nothing is
# claimed. QA saw DEGRADED "firewall down", NEBULA FAILED and FIREWALL/MESH/
# R.A.I.N. DOWN in red for ~25 s at launch.
ck(not cw._sys_read and set(cw.systems.values()) == {CK.L.READING},
   f"before the first probe every SYSTEMS value is reading ({cw.systems})")
_first = [CK.L.state_look("service", CK.L.led_state(n, v)) for n, v in cw.systems.items()]
ck(all(w == ("reading…", "dim") for w in _first), f"and draws a dim 'reading…', not DOWN/FAILED ({_first})")
_v = cw.verdict()
ck(_v[0] == "READING…" and "firewall" not in _v[1] and _v[2] == CK.L.DIM, f"the verdict reads, it does not alarm ({_v[:2]})")
ck(cw.posture_view()["label"] == "TIER · reading…", f"the tier pill claims no tier yet ({cw.posture_view()['label']})")
_t0 = cw.t0
cw.t0 -= CK.FIRST_READ_MAX_S + 1
_v = cw.verdict()
ck(_v[0] == "UNKNOWN" and _v[2] == CK.L.AMBER, f"a probe that never returns is UNKNOWN (amber) after {CK.FIRST_READ_MAX_S:.0f} s, not calm ({_v[:2]})")
cw.t0 = _t0
ck(build_s < 2.0, f"window built in {build_s:.2f} s with a 3 s systemctl (was serial, 30 s+ with Matrix unreachable)")
ticks = {"n": 0}
from gi.repository import GLib  # noqa: E402


def _beat() -> bool:
    ticks["n"] += 1
    return True


GLib.timeout_add(50, _beat)
pump(4.0)
ck(ticks["n"] >= 50, f"main loop kept ticking while probes ran ({ticks['n']} x 50 ms beats in 4 s)")
hidden = [p for p in Poller.instances if not p.visible() and not p.run_hidden]
ck(hidden and all(p.runs == 0 for p in hidden), f"{len(hidden)} hidden-tab pollers ran {sum(p.runs for p in hidden)} times")
# #105: the status strip's probes (vitals, systems/posture) belong to the
# strip above the tabs, not to the LIVE canvas, so they run on every tab.
status = [p for p in Poller.instances if p.owner is cw.header]
ck(len(status) == 2 and all(p.runs >= 1 for p in status), f"status-line probes ran ({len(status)} owned by the strip)")
ck(not [p for p in Poller.instances if p.owner is cw.da], "no poller is tied to the LIVE canvas any more")
mesh_page = cw._pages["mesh"]
cw.nb.set_current_page(mesh_page)
wait_for(lambda: all(p.runs >= 1 for p in Poller.instances if p.visible() and p.owner is not cw.header), 5.0)
mesh_pollers = [p for p in Poller.instances if p.visible() and p.owner is not cw.header]
ck(mesh_pollers and all(p.runs >= 1 for p in mesh_pollers), "switching to Mesh collects immediately")
runs_status = sum(p.runs for p in status)
pump(5.5)
ck(sum(p.runs for p in status) > runs_status, "status-line probes keep running while another tab is visible")
seen_header = []
for key in cw._pages:
    cw.select_tab(key)
    pump(0.2)
    seen_header.append(cw.header.get_mapped() and cw.header.get_allocated_height() >= CK.L.HEADER_H)
ck(all(seen_header), f"the status strip is on screen on every tab ({sum(seen_header)}/{len(seen_header)})")
cw.select_tab("mesh")

print("[cockpit: the settings drawer is on every tab, F2 and --settings open it (#95)]")
ck("healing" not in cw._pages and "healing" not in CCAPP.TAB_KEYS, "no Auto-Healing tab (moved to the Workbench)")
ck(not cw.drawer_rev.get_reveal_child() and not cw.settings_btn.get_active(), "the drawer starts closed")
cw.select_tab("live")
cw._on_key(None, type("K", (), {"keyval": Gdk.keyval_from_name("F2"), "state": Gdk.ModifierType(0)})())
wait_for(lambda: cw.drawer_rev.get_child_revealed(), 3.0)
ck(cw.drawer_rev.get_reveal_child() and cw.settings_btn.get_active(), "F2 on LIVE opens it, and the button says so")
dw = cw.drawer_rev.get_allocated_width()
ck(abs(dw - SDR.WIDTH) <= 24, f"it is {dw} px wide (WIDTH {SDR.WIDTH})")
ck(cw.da.get_allocated_width() >= 1100, f"LIVE keeps its width under the drawer ({cw.da.get_allocated_width()} px)")
opened = []
for key in cw._pages:
    cw.select_tab(key)
    pump(0.15)
    opened.append(cw.drawer_rev.get_child_revealed() and cw.settings.box.get_mapped())
ck(all(opened), f"the drawer stays out on every tab ({sum(opened)}/{len(opened)})")
dheads = [w.get_text() for w in walk(cw.settings.box) if isinstance(w, Gtk.Label) and w.get_style_context().has_class("orionx-heading")]
ck(dheads == ["Threat posture", "Engine", "Audible alerts · R.A.I.N.", "Display", "DJ deck"], f"drawer groups: {dheads}")
first = next(w for w in walk(cw.settings.box) if isinstance(w, Gtk.Label))
ck(cw.settings.box.get_style_context().has_class("orionx-page") and first.get_text() == "Settings"
   and first.get_style_context().has_class("orionx-panel-title"), "the drawer wears the tab look, titled Settings")
dbtns = [w.get_label() for w in walk(cw.settings.box) if isinstance(w, Gtk.Button) and w.get_label()]
ck({"Toggle theme", "Open DJ Deck", "Test alert"} <= set(dbtns) and "Open the Workbench" not in dbtns,
   f"drawer buttons, without a second Workbench button (the header has one, F19): {dbtns}")
# F5: the header's tier pill opens the drawer AT Threat posture (focus_posture).
_adj = cw.settings.scroller.get_vadjustment()
_adj.set_value(_adj.get_upper())
pump(0.3)
cw.show_settings(False)
pump(0.4)
cw.show_settings(True)            # what the pill does: open, then focus_posture() at once
cw.settings.focus_posture()
pump(0.8)
_hy = cw.settings._posture_heading.translate_coordinates(cw.settings.scroller, 0, 0)
_req_rb = cw.settings._radios[cw.settings._requested]
ck(_hy is not None and 0 <= _hy[1] <= 80 and _req_rb.has_focus(),
   f"focus_posture() scrolls Threat posture to the top of the drawer and focuses the requested tier (y={_hy})")
shot(cw, "cockpit-settings-posture")
# F19: Esc closes the open drawer, on any tab; the scrim is up while it is out.
ck(cw.scrim.get_visible(), "the scrim is shown under the open drawer (F19)")
cw.select_tab("mesh")
cw._on_key(None, type("K", (), {"keyval": Gdk.keyval_from_name("Escape"), "state": Gdk.ModifierType(0)})())
pump(0.3)
ck(not cw.drawer_rev.get_reveal_child() and not cw.settings_btn.get_active() and not cw.scrim.get_visible(),
   "Esc closes the open drawer, and the scrim goes with it (F19)")
cw.show_settings(True)
pump(0.3)
cw.scrim.emit("button-press-event", Gdk.Event.new(Gdk.EventType.BUTTON_PRESS))
pump(0.3)
ck(not cw.settings_btn.get_active(), "a click on the scrim closes the drawer (F19)")
cw.show_settings(True)
pump(0.3)
aw_box = cw.nb.get_nth_page(cw._pages["awareness"]).get_child().get_child()
aw_radios = [w for w in walk(aw_box) if isinstance(w, Gtk.RadioButton)]
tools_box = cw.nb.get_nth_page(cw._pages["tools"]).get_child().get_child()
tools_btns = [w.get_label() for w in walk(tools_box) if isinstance(w, Gtk.Button)]
neb_box = cw.nb.get_nth_page(cw._pages["nebula"]).get_child().get_child()
neb_btns = [w.get_label() for w in walk(neb_box) if isinstance(w, Gtk.Button)]
ck(not aw_radios and "Toggle Theme" not in tools_btns and "Warm up model" not in neb_btns,
   "no tab still carries a moved control (posture, theme, warm-up)")
OPT_PANEL = next(w.optional_panel for w in walk(tools_box) if hasattr(w, "optional_panel"))
_opt_btns = [w.get_label() for w in walk(OPT_PANEL.box) if isinstance(w, Gtk.Button)]
ck(all(b not in ("Install", "Uninstall", "Retry") for b in tools_btns if b not in _opt_btns),
   "Install/Uninstall/Retry live only in the optional-tools panel (#199)")
cw._on_key(None, type("K", (), {"keyval": Gdk.keyval_from_name("F2"), "state": Gdk.ModifierType(0)})())
pump(0.4)
ck(not cw.drawer_rev.get_reveal_child() and not cw.settings_btn.get_active(), "F2 again closes it")
cw.settings_btn.set_active(True)
pump(0.2)
ck(cw.drawer_rev.get_reveal_child(), "the Settings button opens it")
cw.show_settings(False)
pump(0.3)
cw.select_tab("mesh")

print("[cockpit: one name per tab; no retired surface names on screen (UX-45)]")
for key, label, _icon, _b in CCAPP.SECTIONS:
    page = cw.nb.get_nth_page(cw._pages[key])
    texts = [w.get_text() for w in walk(page) if isinstance(w, Gtk.Label)]
    ck(texts and texts[0] == label, f"tab '{label}' content opens with its own name ({texts[:1]})")

print("[cockpit: every tab wears the LIVE look (#106)]")
import cairo  # noqa: E402
for key, label, _icon, _b in CCAPP.SECTIONS:
    box = cw.nb.get_nth_page(cw._pages[key]).get_child().get_child()
    first = next(w for w in walk(box) if isinstance(w, Gtk.Label))
    ck(box.get_style_context().has_class("orionx-page")
       and first.get_style_context().has_class("orionx-panel-title"),
       f"tab '{label}' is an orionx-page titled by an orionx-panel-title")
net_box = cw.nb.get_nth_page(cw._pages["network"]).get_child().get_child()
net_heads = [w.get_text() for w in walk(net_box) if isinstance(w, Gtk.Label) and w.get_style_context().has_class("orionx-heading")]
ck(net_heads == ["Interfaces", "Vantage", "Neighbours (ARP / NDP)", "Gateway and upstream probes",
                 "Traffic by protocol", "VPN", "Packet capture"],
   f"Network tab has interfaces, the Vantage terrain picture, neighbours, probes, protocol traffic, VPN and capture "
   f"(#107-#109, DEC-PHASE13-086): {net_heads}")
net_buttons = [w.get_label() for w in walk(net_box) if isinstance(w, Gtk.Button)]
ck("Import WireGuard .conf…" in net_buttons and "Open Network Manager" in net_buttons,
   f"Network tab offers WireGuard import and the NM editor ({net_buttons})")
heads = [w for w in walk(cw.nb) if isinstance(w, Gtk.Label) and w.get_style_context().has_class("orionx-heading")]
ck(len(heads) >= 9, f"group headings come from style.heading() ({len(heads)} found)")
page_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 300)
err = None
try:
    awareness_box = cw.nb.get_nth_page(cw._pages["awareness"]).get_child().get_child()
    cw._page_backdrop(awareness_box, cairo.Context(page_surf))
    page_surf.flush()
    px = bytes(page_surf.get_data())
    # BGRA: the frame's ember corner (x=8..22, y=8) must be drawn, the inside dark
    corner = px[(8 * 400 + 12) * 4: (8 * 400 + 12) * 4 + 4]
    inside = px[(150 * 400 + 200) * 4: (150 * 400 + 200) * 4 + 4]
    ck(corner[2] > 150 and corner[2] > corner[0] + 60, f"page backdrop draws the ember frame (corner BGRA {tuple(corner)})")
    ck(max(inside[:3]) < 40, f"page backdrop is LIVE's dark gradient (inside BGRA {tuple(inside)})")
except Exception as exc:  # noqa: BLE001
    err = exc
ck(err is None, f"page backdrop paints without error ({err})")
retired = ("Control Center", "IR Tools", "Investigation Surface", "Situational Awareness")
seen = []
for w in walk(cw):
    for t in ((w.get_text() if isinstance(w, Gtk.Label) else ""), (w.get_tooltip_text() or ""),
              (w.get_label() if isinstance(w, Gtk.Button) else "") or ""):
        if any(r in t for r in retired):
            seen.append(t)
ck(not seen, f"no retired names in any label, button or tooltip ({seen[:3]})")

print("[LIVE at the 1366x768 reference deck (UX-10/16..23)]")
import cairo  # noqa: E402

cw.nb.set_current_page(0)
cw.unmaximize()
cw.resize(1366, 701)            # 768 - 30 px panel - ~37 px title bar
pump(1.0)
W, H = cw.da.get_allocated_width(), cw.da.get_allocated_height()
print(f"  (LIVE drawing area at a 1366x701 window: {W}x{H})")
ck(W >= 1100 and H >= 600, f"LIVE gets {W}x{H}")
cw.vitals = {"hostname": "incident-2026-10-07-site-b-laptop-03-with-an-even-longer-name", "primary_ipv4": "10.200.113.17",
             "interfaces": [{"iface": "wlan0", "ipv4": ["10.200.113.17/24"]}], "gateway": "10.200.113.1",
             "gateway_dev": "wlan0", "uptime_s": 4000, "cpu_pct": 37.0, "load": (0.5, 0.4, 0.3), "cpu_count": 4,
             "mem": {"used_pct": 61.0, "total_kib": 8000000, "available_kib": 3000000},
             "disk": {"used_pct": 40.0, "free_bytes": 9 * 1024 ** 3, "path": "/"}}
cw.posture, cw.posture_status = "1", {}
cw.heal = {"readable": True, "chain_ok": True, "pending": [{"id": "p1", "action": "block_ip", "target": "10.0.0.5", "proposed_ts": time.time()}],
           "active": [{"id": "a1", "action": "kill_process", "target": "4242", "applied_ts": time.time(), "expires_ts": time.time() + 600}],
           "proposed": [{"action": "block_ip", "target": "203.0.113.77", "ts": time.time() - 60, "count": 3, "level": "propose",
                         "reason": "a host that swept our ports is scanning us; drop it", "event_id": "e1"}],
           "proposed_window": 1800.0, "autonomy": {"block_ip": "propose"}}
cw.systems = {"NEBULA": True, "FIREWALL": False, "MESH": None, "R.A.I.N.": True}
cw._sys_read = True            # the values below stand in for a probe that returned
long = "ET SCAN Potential SSH Scan OUTBOUND from 192.168.4.57 to 203.0.113.9 port 22 — repeated 41 times in 60 s by the same source"
for i, sev in enumerate(("info", "notice", "warning", "critical") * 6):
    cw.tail.events.append({"ts": time.time() - i * 90, "severity": sev, "source": "suricata", "category": "ids",
                           "message": long, "id": "", "detail": {"src_ip": "192.168.4.57", "sid": 2210000,
                                                                 "signature": "S" * 3000, "ports_seen": list(range(60))}})
cw._sources_at = 0.0           # the events were appended by hand: let the poll re-aggregate now (#126)
cw._poll_events()
drawn: list = []
orig_text = cw._text


def rec_text(cr, x, y, s, size=12.0, color=None, bold=False, align="left", glow=0.0, max_w=None):
    kw = {"bold": bold, "align": align, "glow": glow, "max_w": max_w}
    if color is not None:
        kw["color"] = color
    adv = orig_text(cr, x, y, s, size, **kw)
    shown = cw._fit(cr, s, size, max_w, bold) if max_w is not None else s
    left = x - (adv if align == "right" else adv / 2 if align == "center" else 0)
    drawn.append((left, y, adv, size, max_w, shown, color if color is not None else CK.L.DIM))
    return adv


cw._text = rec_text
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
cw.view.resume()
cw._draw(cw.da, cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)))   # the rows the selection is made from
drawn.clear()
cw.view.select_row(2)
err = None
try:
    cw._draw(cw.da, cairo.Context(surf))
    n_first = len(drawn)
    cw._header(cairo.Context(surf), W, CK.L.HEADER_H - 1)   # the strip, at window width
    surf.write_to_png(os.environ.get("ORIONX_GTK_PNG", str(WORK / "live.png")).replace(".png", "-stream.png"))
    cw.drill = True
    cw._draw(cw.da, cairo.Context(surf))
    surf.write_to_png(os.environ.get("ORIONX_GTK_PNG") or str(WORK / "live.png"))
except Exception as exc:  # noqa: BLE001
    err = exc
cw._text = orig_text
ck(err is None, f"LIVE renders with long hostname, messages, pending action and drill-down open ({err})")
lay = CK.L.live_layout(W, H, tasks_h=CK.L.TASKS_H)     # F7e: the strip is always reserved
sx, sy, sw, sh = lay["systems"]
sys_texts = [d for d in drawn if sx <= d[0] <= sx + sw and sy <= d[1] <= sy + sh + 30]
ck(sys_texts and all(d[1] <= sy + sh - 4 for d in sys_texts), f"SYSTEMS words sit inside their panel (bottom {sy + sh}; lowest baseline {max(d[1] for d in sys_texts) if sys_texts else None})")
ck(all(d[3] >= 11 or d[3] == 0 for d in drawn), f"no text below 11 px (min {min(d[3] for d in drawn)})")
fitted = [d for d in drawn if d[4] is not None]
ck(fitted and all(d[2] <= d[4] + 0.5 for d in fitted), f"every fitted string fits its width ({len(fitted)} strings)")

print("[LIVE at a glance: TASKS strip, deck verdict, trends fit the 1366 px deck (#202)]")
saved = (cw.tasks, cw.glance, cw.pressure_target, cw.drill, list(drawn))
cw.tasks = [{"name": "install zeek", "step": "apt-get install zeek-core and a very long installer line", "n": 3, "m": 5,
             "frac": 0.6, "age": 40}] * 3
cw.glance = {"src": {"active": 12, "new": 5, "top": "203.0.113.44"},
             "net": {"new_hosts": ["a", "b"], "gateway_change": "gateway 192.168.4.1 \u2192 10.99.99.1"}, "p_delta": 31.0}
cw.pressure_target = 88.0
drawn.clear()
cw._text = rec_text
err = None
try:
    cw.drill = False
    cw._draw(cw.da, cairo.Context(surf))
    cw._header(cairo.Context(surf), 1366, CK.L.HEADER_H - 1)
except Exception as exc:  # noqa: BLE001
    err = exc
cw._text = orig_text
texts = [d[5] for d in drawn]
ck(err is None and "TASKS 3" in texts, f"the TASKS strip is drawn while work runs ({err})")
ck("UNDER ATTACK" in texts and any(str(s).startswith("threat 88 (+31)") for s in texts), "the header verdict says UNDER ATTACK and why")
ck("\u2191 +31 in 15 min" in texts and "12 active sources \u00b7 5 new \u2191" in texts
   and "gateway 192.168.4.1 \u2192 10.99.99.1" in texts, "pressure trend, new sources and the gateway change are drawn")
fitted = [d for d in drawn if d[4] is not None]
ck(all(d[2] <= d[4] + 0.5 for d in fitted), f"every string still fits its width with the strip and verdict ({len(fitted)} strings)")
tl = CK.L.live_layout(W, H, tasks_h=CK.L.TASKS_H)
ck(tl["systems"][3] >= CK.L.SYSTEMS_MIN_H and tl["systems"][1] + tl["systems"][3] <= H, "panels still fit under the strip")
cw.tasks, cw.glance, cw.pressure_target, cw.drill, _drawn = saved
drawn[:] = _drawn          # the checks below read the first render's strings
who = [d for d in drawn if d[5].startswith("incident-")]
ck(who and who[0][5].endswith("…") and who[0][0] + who[0][2] < W - 16 - 180 - 300 - 16, "long hostname ellipsised before the posture badge")
stream = [d for d in drawn[:n_first] if d[5].startswith("ET SCAN") or d[5][1:].lstrip("0123456789").startswith("  ET SCAN")]
ck(stream and all(d[5].endswith("…") for d in stream),
   f"stream messages end with an ellipsis, not a mid-word clip ({[d[5][-24:] for d in stream if not d[5].endswith('…')][:3]})")
ck(any(d[5] == "CRIT" for d in drawn) and any(d[5] == "INFO" for d in drawn), "severity words drawn in the stream")
ck(any("rows 1" in d[5] for d in drawn), "drill-down pages long detail (rows x–y of n)")

# #126 (DEC-PHASE13-041): the pane draws cockpit_lib.actions_pane line for line,
# inside its own rectangle, at >= 11 px, fitted; SOURCES is build_feed's.
ax, ay, aw, ah = lay["actions"]
in_actions = [d for d in drawn[:n_first] if ax <= d[0] <= ax + aw and ay <= d[1] <= ay + ah + 30]
ck(in_actions and all(d[1] <= ay + ah - 4 for d in in_actions),
   f"DEFENSIVE ACTIONS text stays inside its panel (bottom {ay + ah}; lowest {max(d[1] for d in in_actions) if in_actions else None})")
ck(any(d[5].startswith("SUGGESTED (1)") for d in in_actions), "a heald proposal is drawn as SUGGESTED")
ck(any(d[5].startswith("IN FORCE (1)") for d in in_actions) and any(d[5] == "APPROVE\u2026" for d in in_actions),
   "IN FORCE and APPROVE\u2026 are still drawn beside it")
ck(any(d[5].startswith("SOURCES (") for d in in_actions) or any(d[5].startswith("+") and "more lines" in d[5] for d in in_actions),
   f"with every block full, SOURCES is drawn or counted, never silently cut ({[d[5] for d in in_actions][-2:]})")
ck(cw.sources is not None and cw.sources["rows"] == CK.L.attack_sources(cw.tail.events, time.time())["rows"][:len(cw.sources["rows"])]
   and cw.sources["rows"][0]["ip"] == "192.168.4.57", f"the Cockpit's SOURCES are attack_sources over its EventTail ({cw.sources and cw.sources['rows'][:1]})")


def pane_texts(heal: dict) -> list:
    cw.heal = heal
    drawn.clear()
    cw._text = rec_text
    try:
        cw._draw(cw.da, cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)))
    finally:
        cw._text = orig_text
    return [d for d in drawn if ax <= d[0] <= ax + aw and ay <= d[1] <= ay + ah]


cw.drill = False
base = {"readable": True, "chain_ok": True, "pending": [], "active": [], "proposed": [], "proposed_window": 1800.0}
t = pane_texts(dict(base, autonomy={"block_ip": "off", "kill_process": "off"}))
ck(any(d[5].startswith("autonomy is OFF for every action class") for d in t), "empty pane, all classes off: says so on its own line")
ck(all(d[3] >= 11 for d in t) and all(d[2] <= d[4] + 0.5 for d in t if d[4] is not None), "those lines are >= 11 px and fitted")
t = pane_texts(dict(base, autonomy={"block_ip": "propose"}))
ck(any(d[5].startswith("no bus event met a healing trigger") for d in t), "empty pane with consent: no qualifying event, said")
t = pane_texts(dict(base, autonomy={"block_ip": "propose"}, proposed=[
    {"action": "block_ip", "target": "203.0.113.77", "ts": time.time() - 60, "count": 3, "level": "propose", "reason": "r", "event_id": "e1"}]))
ck(any(d[5].startswith("SUGGESTED (1)") for d in t) and any(d[5].startswith("SOURCES (1, last 15 min)") for d in t)
   and any(d[5].startswith("192.168.4.57  CRIT") for d in t), "propose level (no approval waiting): SUGGESTED and SOURCES rows both fit")
# QA (defect 6): IN FORCE read "block_ip → 203.0.113.9" while the approve
# dialog said "block all traffic from …". One wording; the id is the tooltip.
_act = {"id": "a7", "action": "block_ip", "target": "203.0.113.9", "applied_ts": time.time() - 30,
        "expires_ts": time.time() + 3000}
t = pane_texts(dict(base, autonomy={"block_ip": "confirm"}, active=[_act],
                    pending=[{"id": "p8", "action": "kill_process", "target": "4242", "proposed_ts": time.time()}]))
_txt = [d[5] for d in t]
ck(any(x.startswith("block all traffic from 203.0.113.9") for x in _txt) and any(x == "kill process 4242" for x in _txt)
   and not any("block_ip" in x or "kill_process" in x for x in _txt),
   f"DEFENSIVE ACTIONS names actions in the approve dialog's words, never the engine id ({[x for x in _txt if '203' in x or '4242' in x]})")
_row = next((d for d in t if d[5].startswith("block all traffic")), None)
ck(_row is not None and cw.live_tooltip(_row[0] + 5, _row[1] - 4).startswith("block_ip → 203.0.113.9  ·  id a7"),
   f"hovering the row shows the engine id ({cw.live_tooltip(_row[0] + 5, _row[1] - 4) if _row else None!r})")
t = pane_texts({"readable": False, "pending": [], "active": [], "reason": "orionx-heald not publishing (snapshot 45 s old)"})
ck(any(d[5].startswith("state unknown") for d in t) and any(d[5].startswith("SOURCES") for d in t),
   "stale snapshot: state unknown, and SOURCES still drawn")
toasts_before = len(TOASTS)
cw._say("survives reboot: NO — test\nsquelched: sid 1", "ok")
ck(cw.toast_bar.get_reveal_child() and "survives reboot" in cw.toast_bar._label.get_text(), "LIVE outcomes use the shared, wrapping ToastBar")
ck((HOME / ".cache" / "orionx" / "cockpit.log").read_text().count("survives reboot: NO — test") == 1, "toasts are logged to ~/.cache/orionx/cockpit.log")
cw.toast_bar.notify("✗ boom", "error")
pump(9.0)
ck(cw.toast_bar.get_reveal_child(), "an error toast is still up after 9 s (dismiss with ✕)")
_ = toasts_before

print("[LIVE and every tab stay put: TASKS strip always reserved, the toast lies over the page (F7d/e, DEC-PHASE13-084)]")
_saved_tasks = cw.tasks
cw.tasks = []
cw._draw(cw.da, cairo.Context(surf))
idle_lay = dict(cw._live_lay)
cw.tasks = [{"name": "install zeek", "step": "apt-get", "n": 1, "m": 5, "frac": 0.2, "age": 3}]
cw._draw(cw.da, cairo.Context(surf))
busy_lay = dict(cw._live_lay)
cw.tasks = _saved_tasks
ck("tasks" in idle_lay and idle_lay == busy_lay,
   f"no LIVE panel moves when a task starts (events {idle_lay['events']} idle vs {busy_lay['events']} busy)")
cw.toast_bar.set_reveal_child(False)
pump(0.6)
nb_h0, da_h0 = cw.nb.get_allocated_height(), cw.da.get_allocated_height()
cw.toast_bar.notify("✗ a long error toast that wraps " + "and wraps " * 30, "error")
pump(0.8)
nb_h1, da_h1 = cw.nb.get_allocated_height(), cw.da.get_allocated_height()
_tx, _ty = cw.toast_bar.translate_coordinates(cw, 0, 0) or (0, -1)
_th, _wh = cw.toast_bar.get_allocated_height(), cw.get_allocated_height()
ck(cw.toast_bar.get_child_revealed() and nb_h0 == nb_h1 and da_h0 == da_h1,
   f"a toast does not resize the tabs (notebook {nb_h0} -> {nb_h1} px, LIVE {da_h0} -> {da_h1} px)")
ck(_th > 0 and _ty >= 0 and abs(_ty + _th - _wh) <= 1,
   f"the toast sits on the window's bottom edge (top {_ty}, height {_th}, window {_wh})")
# QA (D1, v3.2.0 candidate): a 2-line error toast drawn from y=662 swallowed
# clicks at y=543. GtkOverlay gives each overlay child an input window sized
# from its preferred size (a wrapping label's height at its MINIMUM width) and
# the toast was drawn at the bottom of it: measured here before the fix, a
# 2-line toast's input window began 136 px above it, a long one's covered the
# whole window. That input window must be exactly the toast (DEC-PHASE13-111).
for _n in (0, 4, 12, 30, 2):
    cw.toast_bar.notify("✗ toast " + "and more words " * _n, "error")
    pump(0.8)
    _drawn_top = (cw.toast_bar.get_child().translate_coordinates(cw, 0, 0) or (0, -1))[1]
    _top = (cw.toast_bar.translate_coordinates(cw, 0, 0) or (0, -1))[1]
    _h = cw.toast_bar.get_allocated_height()
    _gw = cw.toast_bar.get_window()
    _in = _gw.get_parent() if _gw is not None else None
    _in_top = (_in.get_origin()[2] - cw.get_window().get_origin()[2]) if _in is not None else -1
    _in_h = _in.get_height() if _in is not None else -1
    ck(_in is not None and abs(_in_top - _top) <= 1 and abs(_in_h - _h) <= 1 and 0 <= _drawn_top - _top <= 6,
       f"a click just above the toast reaches the page ({_n * 3 + 2} words: input window {_in_top}+{_in_h}, "
       f"toast {_top}+{_h}, drawn from {_drawn_top})")
cw.toast_bar.notify("✗ Tier 1 selected but IDS DOWN", "error")
cw.toast_bar.resolve("✗ Tier 1 selected but IDS DOWN", "✓ Tier 1 enforced (resolved)")
ck(cw.toast_bar._label.get_text() == "✓ Tier 1 enforced (resolved)",
   "a resolved warning replaces its own toast (DEC-PHASE13-110)")
cw.toast_bar.notify("✗ something newer", "error")
cw.toast_bar.resolve("✗ Tier 1 selected but IDS DOWN", "✓ Tier 1 enforced (resolved)")
ck(cw.toast_bar._label.get_text() == "✗ something newer"
   and "✓ Tier 1 enforced (resolved)" in (HOME / ".cache" / "orionx" / "cockpit.log").read_text(),
   "but never a newer toast; the resolution is still logged")
cw.toast_bar.set_reveal_child(False)

print("[keys: Ctrl+PgUp/PgDn reach GTK, Alt+N picks a tab, a stray q/Esc does not quit (UX-20, UX-47)]")
from gi.repository import Gdk  # noqa: E402

quits: list = []
CK.Gtk.main_quit = lambda *a: quits.append(1)


class _Key:
    def __init__(self, name: str, state=0):
        self.keyval = Gdk.keyval_from_name(name)
        self.state = Gdk.ModifierType(state)


C_, A_ = int(Gdk.ModifierType.CONTROL_MASK), int(Gdk.ModifierType.MOD1_MASK)
cw.toast_bar.set_reveal_child(False)
cw.drill = False
cw.nb.set_current_page(0)
ck(cw._on_key(None, _Key("Page_Down", C_)) is False, "Ctrl+PgDn on LIVE is left to the notebook")
ck(cw._on_key(None, _Key("3", A_)) is True and cw.nb.get_current_page() == 2, "Alt+3 opens the third tab")
ck(cw._on_key(None, _Key("s")) is False, "'s' on a GTK tab is not swallowed")
cw.nb.set_current_page(0)
cw._on_key(None, _Key("q"))
cw._on_key(None, _Key("Escape"))
ck(not quits, "plain q and Esc do not quit the live view")
cw._on_key(None, _Key("q", C_))
ck(len(quits) == 1, "Ctrl+Q quits")

# QA (N2) on the v3.2.0 candidate: with the drawer out over LIVE, Down moved
# the stream selection behind it and the posture radios never got the key.
cw.nb.set_current_page(0)
pump(0.2)
cw.show_settings(True)
pump(0.6)
_asked_tier = []
_real_ct = cw.settings.confirm_tier
cw.settings.confirm_tier = lambda tier, _text: (_asked_tier.append(tier), False)[1]
_sel0, _drill0 = cw.view.sel_key, cw.view.drill
_req0 = cw.settings._requested
cw.settings._radios[_req0].grab_focus()
pump(0.2)
ck(cw._on_key(None, _Key("Down")) is False and cw._on_key(None, _Key("a")) is False,
   "with the drawer out, LIVE's keys (Down, a) are left to the drawer")
_kev = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
_kev.key.keyval = Gdk.KEY_Down
_kev.key.window = cw.get_window()
cw.emit("key-press-event", _kev)
pump(0.4)
ck(cw.view.sel_key == _sel0 and cw.view.drill == _drill0 and (_asked_tier or cw.get_focus() is not cw.settings._radios[_req0]),
   f"Down reaches the posture radios (moved focus/asked {_asked_tier}), not the stream behind the drawer")
ck(cw.settings._requested == _req0 and cw.settings._radios[_req0].get_active(),
   "a cancelled confirmation leaves the radio on the tier in force (N8)")
cw.settings.confirm_tier = _real_ct
cw.show_settings(False)
pump(0.3)

# --tab must land on the tab: GtkNotebook ignores set_current_page for a page
# that is not visible yet, so selecting in __init__ left every --tab on LIVE.
ck(cw.select_tab("mesh") and cw.nb.get_current_page() == cw._pages["mesh"], "--tab mesh lands on the Mesh tab after show_all")
ck(cw.select_tab("live") and cw.nb.get_current_page() == 0, "and back to LIVE")
ck(not cw.select_tab("no-such-tab"), "unknown tab key is refused, not ignored")

# ---------------------------------------------------------------- UI/UX review (DEC-PHASE13-090..095)
from types import SimpleNamespace  # noqa: E402

L_ = CK.L


def frame(da=True, header_w=None) -> list:
    """Draw LIVE (and the header at header_w) once; return every string drawn."""
    drawn.clear()
    cw._text = rec_text
    try:
        if da:
            cw._draw(cw.da, cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)))
        if header_w:
            cw._header(cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, int(header_w), CK.L.HEADER_H)),
                       header_w, CK.L.HEADER_H - 1)
    finally:
        cw._text = orig_text
    return list(drawn)


def ev_(i, sev="warning", cat="ids", src="suricata", msg=None, ts=None):
    return {"ts": ts if ts is not None else time.time(), "severity": sev, "source": src, "category": cat,
            "message": msg or f"ET SCAN probe {i} from 203.0.113.{i}", "id": f"e{i}",
            "detail": {"sid": 2000 + i, "src_ip": f"203.0.113.{i}", "signature": f"ET SCAN probe {i}"}}


print("[F1: the selected event stays selected, and is what detail and squelch act on, while events arrive]")
# The status pollers would replace the state these checks set (vitals every
# 2 s, posture/heal every 5 s); they are proven above, so park them here.
_applies = (cw._sys_poller.apply, cw._vitals_poller.apply)
cw._sys_poller.apply = cw._vitals_poller.apply = lambda *_a: None
cw.select_tab("live")
pump(0.2)
cw.drill = cw.help = False
cw.view.resume()
cw.tail.events.clear()
t0_ = time.time() - 120
for i in range(6):
    cw.tail.push(ev_(i, ts=t0_ + i))
frame()
ry, rh, idx = cw._row_rects[2]
cw._on_click(None, SimpleNamespace(x=cw._live_lay["events"][0] + 60, y=ry + rh / 2, type=None))
picked = cw.view.selected()["ev"]["id"] if cw.view.selected() else None
ck(picked == "e3", f"a click on the third row selects the third-newest event ({picked})")
seq0 = cw.tail.seq
for i in range(6, 11):
    cw.tail.push(ev_(i))
t = [d[5] for d in frame()]
sel_after = cw.view.selected()["ev"]["id"] if cw.view.selected() else None
ck(sel_after == "e3", f"5 new events later the selection is still that event ({sel_after})")
ck(any(x == "PAUSED · 5 new — Home resumes" for x in t), f"the title says the stream is paused and how many arrived ({[x for x in t if 'PAUSED' in x]})")
ck(not any("probe 10" in x for x in t), "the paused rows did not take the new events")
cw._on_key(None, _Key("Return"))
t = [d[5] for d in frame()]
ck(cw.drill and "2003" in t, "Enter opens the detail of THAT event (its sid 2003 is drawn)")
for i in range(11, 14):
    cw.tail.push(ev_(i))
t = [d[5] for d in frame()]
ck("2003" in t and "2013" not in t and cw.view.selected()["ev"]["id"] == "e3",
   "more events with the detail open: it still shows the event the analyst opened")
stub("orionx-tune", 'echo "$*" >> "$HOME/tune-args"; echo "squelched: sid $3"; exit 0')
cw._on_key(None, _Key("s"))
wait_for(lambda: (HOME / "tune-args").exists())
targs = (HOME / "tune-args").read_text() if (HOME / "tune-args").exists() else ""
ck("--sid 2003" in targs and "--src 203.0.113.3" in targs, f"s squelches the event on screen, not the row under it now ({targs.strip()})")
cw._on_key(None, _Key("Escape"))
cw._on_key(None, _Key("Escape"))
ck(not cw.drill and cw.view.sel_key is None and not cw.view.paused(), "Esc closes the detail, Esc again deselects and resumes")
t = [d[5] for d in frame()]
ck(any("probe 13 from" in x for x in t) and not any("PAUSED" in x for x in t), "back to live: the newest event is on top")
for i in range(40):
    cw.tail.push(ev_(200 + i, ts=time.time() - 400 + i))      # more rows than the panel holds
frame()
cw._on_key(None, _Key("Page_Up"))
t = [d[5] for d in frame()]
ck(cw.view.paused() and any("PAUSED" in x for x in t), "scrolled back: paused too")
cw._on_key(None, _Key("Home"))
ck(not cw.view.paused(), "Home resumes")

print("[F13: repeats fold into one row ×N; the deck's own status is SYS and f hides it]")
cw.view.resume()
cw.tail.events.clear()
for k in range(4):
    cw.tail.push(ev_(90 + k, sev="notice", cat="health", src="zeek", msg="Zeek ingest ACTIVE on enp0s1", ts=time.time() - 300 + k))
cw.tail.push(ev_(1, ts=time.time()))
t = frame()
zrows = [d for d in t if "Zeek ingest ACTIVE" in d[5]]
ck(len(zrows) == 1 and zrows[0][5].startswith("\u00d74"), f"4 identical Zeek rows are one row ×4 ({[d[5] for d in zrows]})")
ck(any(d[5].startswith("SYS zeek/health") for d in t), "it is tagged SYS")
ck(zrows and all(abs(a - b) < 0.02 for a, b in zip(zrows[0][6], (c * CK.L.fade_for(297) for c in CK.L.DIM))), "and drawn dim")
ck(any(d[5].startswith("5 events · 4 SYS (f: threats only)") for d in t), f"the title counts events and SYS, not the bus path ({[d[5] for d in t if 'events' in d[5]][:2]})")
ck(not any("/run/orionx/events.jsonl" == d[5] or "EVENT STREAM  ·  /run" in d[5] for d in t), "the bus path left the title")
cw._on_key(None, _Key("f"))
t = frame()
ck(not any("Zeek ingest" in d[5] for d in t) and any(d[5].startswith("threats only · 4 self-status hidden") for d in t),
   "f: threats only, and the title says how many are hidden")
cw._on_key(None, _Key("f"))
ck(not cw.view.threats_only, "f again shows everything")

print("[F12: no stream text fades below 5:1]")


def _lum(rgb):
    def ch(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


panel_bg = (0.04 * 0.82 + 0.06 * 0.18, 0.05 * 0.82 + 0.07 * 0.18, 0.07 * 0.82 + 0.09 * 0.18)
old_ev = [ev_(70, sev="info", cat="general", ts=time.time() - 7200)]
cw.tail.events.clear()
cw.tail.push(old_ev[0])
t = frame()
ex0, ey0, ew0, eh0 = cw._live_lay["events"]
row_txt = [d for d in t if ex0 <= d[0] <= ex0 + ew0 and ey0 + 30 <= d[1] <= ey0 + eh0]
ratios = [(_lum(d[6]) + 0.05) / (_lum(panel_bg) + 0.05) for d in row_txt]
ck(row_txt and min(ratios) >= 4.5, f"a 2-hour-old INFO row's text is {min(ratios) if ratios else 0:.2f}:1 at the lowest (was 2.87:1)")

print("[F2: only a threat flashes the deck; the deck's own warnings pulse the verdict pill once]")
busf = WORK / "bus.jsonl"
busf.write_text("")
cw.tail = CK.L.EventTail(path=busf)
cw.tail.poll()
import json as _json  # noqa: E402


def bus(ev: dict) -> None:
    with busf.open("a") as fh:
        fh.write(_json.dumps(ev) + "\n")
    cw.flash = cw.pill_pulse = 0.0
    cw._poll_events()


for e, why in ((ev_(1, sev="warning", cat="health", src="deck", msg="Deck CPU AMBER: 91%"), "deck/health CPU AMBER"),
               (ev_(2, sev="warning", cat="health", src="zeek", msg="Zeek has been reading enp0s1 for 10 minutes"), "zeek/health"),
               (ev_(3, sev="warning", cat="posture", src="posture", msg="Threat posture change requested: Tier 2 · Deception"),
                "the drawer's posture change requested"),
               (ev_(4, sev="warning", cat="posture", src="postured", msg="Tier 2 deception ARMED — decoys on tcp/23"), "Tier 2 deception ARMED")):
    bus(e)
    ck(cw.flash == 0.0 and cw.pill_pulse == 1.0, f"{why}: no red flash, one amber pulse on the verdict pill")
bus(ev_(5, sev="critical", cat="deception", src="postured", msg="DECOY HIT tcp/23 from 203.0.113.5"))
ck(cw.flash == 1.0 and cw.pill_pulse == 0.0, "a decoy hit (deception) flashes the deck")
bus(dict(ev_(6, sev="critical"), detail={"origin": "self", "sid": 1}))
ck(cw.flash == 0.0, "the deck's own traffic (origin=self) does not flash it")
cw.flash, cw.pill_pulse = 0.0, 1.0
surf_p = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1280, CK.L.HEADER_H)
cw._header(cairo.Context(surf_p), 1280, CK.L.HEADER_H - 1)
vx_, vy_, vw_, vh_ = cw._hdr_hits["verdict"]
px_ = bytes(surf_p.get_data())
_o = int(vy_ - 2) * surf_p.get_stride() + int(vx_ + vw_ / 2) * 4
b_, g_, r_, _a = px_[_o:_o + 4]
ck(r_ > 180 and g_ > 110 and b_ < 120, f"the pulse is an amber ring around the verdict pill (pixel RGB {r_},{g_},{b_})")
cw.pill_pulse = 0.0
cw.tail.events.clear()

print("[F3: the header shows the ENFORCED tier; BLIND and ACTION NEEDED outrank NOMINAL]")
now_ = time.time()
cw.vitals = {"hostname": "orionx-deck", "primary_ipv4": "10.0.2.15", "gateway": "10.0.2.2",
             "interfaces": [{"iface": "enp0s1", "ipv4": ["10.0.2.15/24"]}],
             "mem": {"used_pct": 40.0, "total_kib": 8000000, "available_kib": 4800000},
             "disk": {"used_pct": 30.0, "free_bytes": 1, "path": "/"}, "cpu_pct": 10.0}
cw.systems = {"NEBULA": True, "FIREWALL": True, "MESH": "not_joined", "R.A.I.N.": True}
cw._sys_read = True
cw.heal = {"readable": True, "chain_ok": True, "pending": [], "active": [], "proposed": []}
cw.tasks, cw.pressure_target = [], 0.0
cw.glance = {"src": {"active": 0, "new": 0, "top": None}, "net": {"new_hosts": [], "gateway_change": None}, "p_delta": None}
healthy1 = {"ts": now_, "tier": "1", "ids_expected": True, "ids_active": True, "rules_usable": True, "deception_armed": False,
            "sensors": {"suricata": {"wanted": True, "active": True, "state": "active", "capture_ifaces": ["enp0s1"]}}}
cw.posture, cw.posture_status, cw.posture_req_at = "1", healthy1, now_ - 600
ck(cw.verdict()[0] == "NOMINAL", f"healthy Tier 1: NOMINAL ({cw.verdict()[:2]})")
cw.posture_status = dict(healthy1, rules_usable=False)
ck(cw.verdict()[:2] == ("BLIND", "IDS has no rules") and cw.verdict()[2] == CK.L.RED, f"no IDS rules: BLIND, red ({cw.verdict()[:2]})")
t = frame(da=False, header_w=1280)
ck("BLIND" in [d[5] for d in t] and cw.verdict()[0] not in CK.L.VERDICT_HOT, "BLIND is drawn and does not flash")
cw.posture_status = dict(healthy1, sensors={"zeek": {"wanted": True, "active": False, "state": "failed", "capture_ifaces": ["enp0s1"]}})
ck(cw.verdict()[:2] == ("DEGRADED", "zeek failed"), f"a wanted sensor failed: DEGRADED ({cw.verdict()[:2]})")
cw.posture_status = healthy1
cw.systems = dict(cw.systems, FIREWALL=False)
ck(cw.verdict()[:2] == ("DEGRADED", "firewall down"), f"firewall down: DEGRADED ({cw.verdict()[:2]})")
cw.systems = dict(cw.systems, FIREWALL=True)
cw.heal = dict(cw.heal, pending=[{"id": "p1", "action": "block_ip", "target": "203.0.113.9", "proposed_ts": now_}])
ck(cw.verdict()[:3] == ("ACTION NEEDED", "1 approval waiting", CK.L.AMBER), f"an approval waiting: ACTION NEEDED, amber ({cw.verdict()[:2]})")
cw.heal = dict(cw.heal, pending=[])
# QA (N6): the verdict grades the HELD levels (deck_vitals.Crossings: the bus
# alarm's sustain window and hysteresis), not one CPU sample.
cw.vitals = dict(cw.vitals, cpu_pct=99.0)
cw.crossings.update({"cpu": 99.0}, 1000.0)
ck(cw.verdict()[0] == "NOMINAL", f"one 99% CPU sample does not move the verdict ({cw.verdict()[:2]})")
cw.crossings.update({"cpu": 99.0}, 1061.0)
ck(cw.verdict()[0] == "DEGRADED", f"a minute of it does ({cw.verdict()[:2]})")
cw.crossings.update({"cpu": 92.0}, 1062.0)
ck(cw.verdict()[0] == "DEGRADED", f"and it clears only 5 points under the line, not at 94.9 ({cw.verdict()[:2]})")
cw.tasks = [{"name": "install clamav", "step": "apt-get", "n": 2, "m": 5, "frac": 0.4, "age": 5}]
cw.vitals = dict(cw.vitals, cpu_pct=92.0)
ck(cw.verdict()[:2] == ("BUSY", "cpu 92% · installing clamav"), f"CPU red while installing: BUSY, not DEGRADED ({cw.verdict()[:2]})")
cw.tasks, cw.vitals = [], dict(cw.vitals, cpu_pct=10.0)
cw.crossings.update({"cpu": 10.0}, 1063.0)
# QEMU, 2026-11-29: daemon enforcing Tier 0, request file says 1.
cw.posture_status = {"ts": now_, "tier": "0", "ids_expected": False, "ids_active": False, "rules_usable": True}
cw.posture_req_at = now_ - 2
t = frame(da=False, header_w=1280)
tier_d = [d for d in t if d[5].startswith("TIER ")]
ck(tier_d and tier_d[0][5] == "TIER 0 · PASSIVE → 1 requested" and tier_d[0][6] == CK.L.AMBER,
   f"a fresh request: the enforced tier with the request, amber ({[d[5] for d in tier_d]})")
cw.posture_req_at = now_ - 60
t = frame(da=False, header_w=1280)
tier_d = [d for d in t if d[5].startswith("TIER ")]
ck(tier_d and tier_d[0][6] == CK.L.RED and cw.verdict()[:2] == ("BLIND", "Tier 1 requested, not enforced"),
   f"unenforced a minute later: red, BLIND ({cw.verdict()[:2]})")
ck("requested: Tier 1 · Active Monitoring" in cw.header_tooltip("tier") and "enforced: Tier 0 · Passive" in cw.header_tooltip("tier"),
   f"the tier tooltip says enforced and requested ({cw.header_tooltip('tier')!r})")
cw.posture, cw.posture_status = "2", {"ts": now_, "tier": "2", "ids_expected": True, "ids_active": True, "rules_usable": True,
                                      "deception_armed": True}
t = frame(da=False, header_w=1280)
tier_d = [d for d in t if d[5].startswith("TIER ")]
ck(tier_d and tier_d[0][5] == "TIER 2 · DECEPTION" and tier_d[0][6] == CK.L.TEXT, f"F9: a healthy Tier 2 is neutral, not red ({tier_d[:1]})")
cw.posture_status = dict(cw.posture_status, deception_armed=False)
ck(cw.verdict()[:2] == ("BLIND", "Tier 2 decoys are not armed"), f"Tier 2 without decoys: BLIND ({cw.verdict()[:2]})")
cw.posture, cw.posture_status = "1", healthy1

print("[F11: the header fits 1280 px with the hostname AND the address; the pills answer clicks and hovers]")
cw.unmaximize()
cw.resize(1280, 720)
pump(1.0)
HW = cw.header.get_allocated_width()
print(f"  (header at a 1280 px window: {HW} px wide)")
cw.vitals = dict(cw.vitals, hostname="orionx-deck-site-bravo-laptop-03", primary_ipv4="192.168.4.159")
cw.posture_status = dict(healthy1, rules_usable=False)          # the longest common tier label
t = frame(da=False, header_w=HW)
texts = [d[5] for d in t]
who_d = [d for d in t if d[5].endswith("192.168.4.159")]
hits = cw._hdr_hits
ck(who_d and who_d[0][5].startswith("orionx-") and "…" in who_d[0][5], f"long hostname ellipsised, the address kept ({[d[5] for d in who_d]})")
ck(hits["verdict"][2] >= 300, f"verdict pill {hits['verdict'][2]:.0f} px (>= 300)")
order = [hits.get("who", (0, 0, 1e9, 0)), hits["verdict"], hits["tier"], hits["clock"]]
ck(all(a[0] + a[2] <= b[0] + 0.5 for a, b in zip(order, order[1:])) and order[-1][0] + order[-1][2] <= HW,
   f"host·IP, verdict, tier and clock do not overlap and fit {HW} px ({[(round(h[0]), round(h[0] + h[2])) for h in order]})")
ck(all(d[2] <= d[4] + 0.5 for d in t if d[4] is not None), "every header string fits its box")
ck(not any("COCKPIT" in x for x in texts), "'// COCKPIT' is gone")
import re as _re  # noqa: E402
ck(any(_re.fullmatch(r"\d\d:\d\d:\d\d", x) for x in texts) and not any(_re.search(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b", x) for x in texts),
   "the clock is the time only; the date is its tooltip")
ck(_re.search(r"\d{4}", cw.header_tooltip("clock")) and "192.168.4.159" in cw.header_tooltip("who")
   and "IDS has no rules" in cw.header_tooltip("verdict"), "tooltips: date, every address, the whole verdict")
ck(cw.header.get_has_tooltip(), "the header canvas answers hovers (has-tooltip)")
# DEC-PHASE13-210 (#242): the release tag beside ORION-X; hover = details(),
# a click copies exactly details().
import orionx_version as OV  # noqa: E402
from gi.repository import Gdk as _GdkV  # noqa: E402
ck(OV.tag() == "dev-qemu-48994454131" and OV.tag() in texts, f"the header shows the release tag ({OV.tag()!r})")
_vh = hits.get("version", (0, 0, 0, 0))
_vt = [d for d in t if d[5] == OV.tag()]
ck(_vh[2] > 0 and _vt and list(hits)[-1] == "version",
   f"the tag is a hover/click target, checked after host · IP ({[round(v) for v in _vh]})")
ck(cw.header_tooltip("version").startswith(OV.details() + "\n") and "Click to copy" in cw.header_tooltip("version")
   and "ci run 48994454131" in OV.details(), "the tag's hover is orionx_version.details(), then how to copy it")
cw._header_click(None, SimpleNamespace(x=_vh[0] + 12, y=_vh[1] + _vh[3] / 2))  # on ORION-X
pump(0.3)
_clip = Gtk.Clipboard.get(_GdkV.SELECTION_CLIPBOARD).wait_for_text()
ck(_clip == OV.details(), f"a click on the tag copies exactly the details ({(_clip or '')[:40]!r}…)")
ck("Release details copied (dev-qemu-48994454131)" in cw.toast_bar._label.get_text(),
   f"and says so ({cw.toast_bar._label.get_text()!r})")
n0 = len(TOASTS)
vx_, vy_, vw_, vh_ = hits["verdict"]
cw._header_click(None, SimpleNamespace(x=vx_ + vw_ / 2, y=vy_ + vh_ / 2))
ck("BLIND: IDS has no rules" in cw.toast_bar._label.get_text(), f"a click on the verdict shows it whole ({cw.toast_bar._label.get_text()!r})")
cw.show_settings(False)
pump(0.3)
tx_, ty_, tw_, th_ = hits["tier"]
cw._header_click(None, SimpleNamespace(x=tx_ + tw_ / 2, y=ty_ + th_ / 2))
wait_for(lambda: cw.drawer_rev.get_child_revealed(), 3.0)
pump(0.8)
_hy = cw.settings._posture_heading.translate_coordinates(cw.settings.scroller, 0, 0)
ck(cw.drawer_rev.get_reveal_child() and _hy is not None and 0 <= _hy[1] <= 80
   and cw.settings._radios[cw.settings._requested].has_focus(),
   f"a click on the tier opens Settings at Threat posture, the requested tier focused (y={_hy})")
shot(cw, "f11-header-1280-drawer")
cw.show_settings(False)
pump(0.3)
cw.posture_status = healthy1
cw.view.resume()
cw.tail.events.clear()
for i in range(8):
    cw.tail.push(ev_(30 + i, sev=("warning", "notice", "info", "critical")[i % 4], ts=time.time() - i * 40))
cw.tail.push(ev_(50, sev="notice", cat="health", src="zeek", msg="Zeek ingest ACTIVE on enp0s1"))
cw.tail.push(ev_(51, sev="notice", cat="health", src="zeek", msg="Zeek ingest ACTIVE on enp0s1"))
cw.heal = {"readable": True, "chain_ok": True, "active": [], "proposed": [],
           "pending": [{"id": "p1", "action": "block_ip", "target": "203.0.113.9", "proposed_ts": time.time()}]}
shot(cw, "f11-live-1280")

print("[F4: APPROVE asks first, names the action, warns about the gateway, re-checks the id]")
heal_file = WORK / "healing-status.json"


def snapshot(pending: list) -> None:
    heal_file.write_text(_json.dumps({"ts": time.time(), "chain_ok": True, "pending": pending, "in_force": [],
                                      "proposed": [], "autonomy": {"block_ip": "confirm"}}))


CK.L.HEAL_STATUS = heal_file
stub("orionx-heal", 'echo "$*" >> "$HOME/heal-confirm"; exit 0')
# #286 (DEC-PHASE13-225): Approve runs `sudo -n /usr/bin/orionx-heal confirm ID`.
# Point the absolute path at the stub, and let a stub sudo require -n and pass through.
_real_heal_bin = CK.L.HEAL_BIN
CK.L.HEAL_BIN = str(BIN / "orionx-heal")
stub("sudo", '[ "$1" = -n ] || { echo "sudo: a password is required" >&2; exit 1; }; shift; exec "$@"')
gw_rec = {"id": "a9a9a9a9a9a9", "action": "block_ip", "target": "10.0.2.2", "proposed_ts": time.time()}
other = {"id": "c10c10c10c10", "action": "block_ip", "target": "203.0.113.77", "proposed_ts": time.time() + 1}
snapshot([gw_rec])
cw.vitals = dict(cw.vitals, gateway="10.0.2.2", primary_ipv4="10.0.2.15")
cw.heal = CK.L.healing_actions(heal_file)
cw.heal_sel_id = ""
cw._on_key(None, _Key("a"))
dlg = cw._approve_dialog
ck(dlg is not None and dlg.get_modal(), "a opens a modal dialog instead of approving")
title = dlg.get_property("text") if dlg else ""
sec = dlg.get_property("secondary-text") if dlg else ""
ck(title == "Approve: block all traffic from 10.0.2.2 for 1 h?", f"in plain words, with how long ({title!r})")
ck("default gateway" in sec and "sudo orionx-heal undo a9a9a9a9a9a9" in sec, f"it warns that 10.0.2.2 is the gateway and says how to undo ({sec!r})")
ck("block_ip" in (dlg.get_tooltip_text() or "") and "a9a9a9a9a9a9" in (dlg.get_tooltip_text() or ""), "the raw action and id are in the tooltip")
shot(dlg, "f4-approve-dialog")
ck(not (HOME / "heal-confirm").exists(), "nothing was approved by opening it")
# heald's snapshot moves under the open dialog: a new action arrives first, then a9a9a9a9a9a9 lapses.
cw.heal = dict(cw.heal, pending=[other, gw_rec])
snapshot([other])
dlg.response(CK.Gtk.ResponseType.OK)
wait_for(lambda: "no longer pending" in cw.toast_bar._label.get_text())
ck("a9a9a9a9a9a9 is no longer pending" in cw.toast_bar._label.get_text() and not (HOME / "heal-confirm").exists(),
   f"a9a9a9a9a9a9 left pending before Approve: nothing approved, and it says so ({cw.toast_bar._label.get_text()!r})")
snapshot([other, gw_rec])
cw.heal = CK.L.healing_actions(heal_file)
cw.heal_sel_id = "a9a9a9a9a9a9"
cw._approve_selected()
cw._approve_dialog.response(CK.Gtk.ResponseType.CANCEL)
pump(0.3)
ck(not (HOME / "heal-confirm").exists() and "still waiting" in cw.toast_bar._label.get_text(), "Cancel approves nothing")
cw._approve_selected()
cw.heal_sel_id = "c10c10c10c10"                     # the pane moves on while the dialog is open
cw._approve_dialog.response(CK.Gtk.ResponseType.OK)
wait_for(lambda: (HOME / "heal-confirm").exists())
conf = (HOME / "heal-confirm").read_text().strip() if (HOME / "heal-confirm").exists() else ""
ck(conf == "confirm a9a9a9a9a9a9", f"Approve confirms the id captured when the dialog opened ({conf!r})")
CK.L.HEAL_BIN = _real_heal_bin
(BIN / "sudo").unlink()
t = [d[5] for d in frame()]
ck("APPROVE\u2026" in t and not any(x == "APPROVE?" for x in t), "the button reads APPROVE\u2026")
cw.heal = {"readable": False, "pending": [], "active": [], "reason": "test"}

print("[F20: ? lists the keys; the tab count is the real one]")
cw._on_key(None, _Key("question"))
t = [d[5] for d in frame()]
ck(cw.help and "KEYS" in t and f"Alt+1 … Alt+{cw.nb.get_n_pages()}" in t and cw.nb.get_n_pages() == len(CCAPP.SECTIONS) + 1,
   f"the overlay lists Alt+1 … Alt+{cw.nb.get_n_pages()} for {cw.nb.get_n_pages()} tabs")
shot(cw, "f20-keys-overlay")
cw._on_key(None, _Key("Escape"))
ck(not cw.help, "Esc closes it")
osint_log = WORK / "osint-f3"
stub("orionx-osint", f'echo "$@" >> "{osint_log}"')
cw.select_tab("mesh")
cw._on_key(None, _Key("F3"))
ck(wait_for(lambda: osint_log.exists() and "--page pewpew" in osint_log.read_text(), 5.0), "F3 opens the Attack Map from any tab")
cw.select_tab("live")
cw.resize(1366, 701)
cw._sys_poller.apply, cw._vitals_poller.apply = _applies
pump(0.6)

print("[cockpit: THREAT PRESSURE, or the pane's 'Attack Map \u2197' link, opens the Attack Map (#124, F16)]")
from types import SimpleNamespace  # noqa: E402
argv_log = WORK / "osint-argv"
stub("orionx-osint", f'echo "$@" >> "{argv_log}"')
cw.select_tab("live")
pump(0.3)
cw._draw(cw.da, cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)))   # refresh the click layout
lay = cw._live_lay              # what was drawn (the TASKS strip is always reserved, F7e)


def _lines() -> list:
    return argv_log.read_text().splitlines() if argv_log.exists() else []


def click(name: str, dx: float = 8, dy: float = 30):
    x, y, w, h = lay[name]
    cw.drill = False
    return cw._on_click(None, SimpleNamespace(x=x + dx, y=y + dy, type=None))


n0 = len(_lines())
ck(click("gauge") is True and wait_for(lambda: len(_lines()) == n0 + 1, 5.0), "a click on THREAT PRESSURE launches orionx-osint")
ck(_lines()[-1:] == ["--page pewpew"], f"with --page pewpew ({_lines()[-1:]})")
ck("Attack Map" in cw.toast_bar._label.get_text(), f"and the toast says so ({cw.toast_bar._label.get_text()!r})")
n1 = len(_lines())
click("actions", dx=lay["actions"][2] / 2, dy=lay["actions"][3] / 2)     # the middle of the pane
pump(0.5)
ck(len(_lines()) == n1, "F16: a click inside DEFENSIVE ACTIONS no longer opens the browser over the Cockpit")
ml = cw._map_link_rect
ck(ml is not None and CK.L.panel_at(lay, ml[0] + ml[2] / 2, ml[1] + ml[3] / 2) == "actions" and ml[1] < lay["actions"][1] + 30,
   f"the pane's title carries the 'Attack Map \u2197' link ({ml})")
cw.drill = False
if ml is not None:
    cw._on_click(None, SimpleNamespace(x=ml[0] + ml[2] / 2, y=ml[1] + ml[3] / 2, type=None))
ck(wait_for(lambda: len(_lines()) == n1 + 1, 5.0), "a click on that link launches it")
# Paint a frame with an action pending (the heal poller has long since replaced
# the render test's state) and click the APPROVE button where it actually is.
cw.heal = {"readable": True, "chain_ok": True, "active": [],
           "pending": [{"id": "p2", "action": "block_ip", "target": "10.0.0.5", "proposed_ts": time.time()}]}
cw._draw(cw.da, cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)))
r = cw._approve_rect
ck(r is not None and CK.L.panel_at(lay, r[0], r[1]) == "actions", f"the APPROVE button is drawn inside DEFENSIVE ACTIONS ({r})")
n2 = len(_lines())
approved = []
cw._approve_selected = lambda: approved.append(1)
cw.drill = False
if r is not None:
    cw._on_click(None, SimpleNamespace(x=r[0] + r[2] / 2, y=r[1] + r[3] / 2, type=None))
pump(0.5)
ck(approved and len(_lines()) == n2, "the APPROVE button still approves and does not open the map")
click("events")
click("net")
click("systems")
pump(0.5)
ck(len(_lines()) == n2, "clicks on EVENTS / NETWORK / SYSTEMS launch nothing")
(BIN / "orionx-osint").unlink()
click("gauge")
pump(0.3)
ck("not installed" in cw.toast_bar._label.get_text(), f"missing orionx-osint -> error toast ({cw.toast_bar._label.get_text()!r})")

# ---------------------------------------------------------------- Tools tab: optional tools (#199)
print("[tools tab: optional tools grouped, state at a glance, install/uninstall in place (#199)]")
cw.select_tab("tools")
P = OPT_PANEL
wait_for(lambda: len(P.tiles) == len(OPT_STATUS["tools"]) - 1, 5.0)
ck(len(P.tiles) == 8 and "zeek" not in P.tiles,
   f"one tile per listed tool; Zeek (present, not removable here) only under Sensors & services ({len(P.tiles)})")
ck(not P._detail_frame.get_visible(), "no empty detail panel before a tool is selected (F18)")
heads = [w.get_text() for w in walk(P.groups) if isinstance(w, Gtk.Label) and "ready" in w.get_text()]
ck([h.split("  ")[0] for h in heads] == ["NETWORK & HUNTING", "MALWARE ANALYSIS", "TEAM COMMS", "DECK: VOICE & PERIPHERALS"],
   f"four groups in catalogue order ({heads})")
words = {tid: w["name"].get_text().split("  ")[-1] for tid, w in P.tiles.items()}
ck(words == {"geoip": "INSTALLED", "duckdb": "NOT INSTALLED", "clamav": "DEGRADED",
             "floss": "INSTALLING 3/5", "ghidra": "FAILED", "element": "NOT INSTALLED", "signal": "NOT INSTALLED",
             "bluetooth": "NOT INSTALLED"}, f"state words ({words})")
btn = {tid: (w["button"].get_label(), w["button"].get_sensitive()) for tid, w in P.tiles.items()}
ck(btn["geoip"] == ("Uninstall", True) and btn["duckdb"] == ("Install", True)
   and btn["ghidra"] == ("Retry", True) and btn["element"] == ("Install", False) and btn["floss"] == ("Details", True),
   f"one button per state, enabled only when it can act ({btn})")
ck("41 days old" in P.tiles["clamav"]["line"].get_text()
   and "blocked: owner decision" in P.tiles["signal"]["line"].get_text(), "each tile says why, in one line")
ck("some download sources do not resolve" in P.net.get_text() and P.summary.get_text() == "8 optional · 1 ready · 1 attention · 1 failed · 1 working",
   f"header: {P.net.get_text()!r} / {P.summary.get_text()!r}")
pump(0.3)
min_w = P.box.get_preferred_width()[0]
ck(min_w <= 1366 - 2 * 24, f"the panel can shrink to a 1366 px deck (minimum {min_w} px)")
tab_min = cw.nb.get_nth_page(cw._pages["tools"]).get_child().get_preferred_width()[0]
ck(tab_min <= 1366 - 2 * 24, f"the whole Orion Tools tab can shrink to a 1366 px deck (minimum {tab_min} px)")
z0 = P.tiles["geoip"]["led"].get_label()
# Two ticks show both phases. One tick compared with the label before it
# depended on the phase the 500 ms timer had reached (a flake, not a fault).
_phases = set()
for _ in range(2):
    P._pulse_tick()
    _phases.add(P.tiles["floss"]["led"].get_label())
ck(len(_phases) == 2 and P.tiles["geoip"]["led"].get_label() == z0,
   "the working tool's light pulses; a steady one does not")
P._select("clamav")
ck(P.d_title.get_text() == "Clamav" and "DEGRADED" in P.d_state.get_text() and P.d_button.get_label() == "Uninstall",
   "selecting a tile fills the detail panel")

print("[tools tab: an install streams progress and log, and ends in one toast (#199)]")
script = WORK / "fake-helper.sh"
script.write_text("#!/bin/sh\necho 'PROGRESS 1/5 preflight'\necho '| [install-duckdb.sh] Ensuring python3-pip'\n"
                  "sleep 0.3\necho 'PROGRESS 3/5 run installer'\necho '| pip install duckdb'\nsleep 0.3\n"
                  "echo 'PROGRESS 5/5 record'\necho 'RESULT ok Duckdb installed'\nexit 0\n")
script.chmod(0o755)
P.start(OPT_STATUS["tools"][2], "install", argv=[str(script)])
pump(0.1)
ck(P.running and not P.tiles["geoip"]["button"].get_sensitive(), "while it runs, the other action buttons wait")
ck(wait_for(lambda: P.running is None, 6.0), "the action finished")
buf = P.d_log.get_buffer()
logtxt = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
ck("pip install duckdb" in logtxt and "Ensuring python3-pip" in logtxt, f"the live log shows the installer output ({logtxt!r})")
ck(abs(P.d_bar.get_fraction() - 1.0) < 1e-6, f"the bar reached 5/5 ({P.d_bar.get_fraction()})")
ck(cw.toast_bar._label.get_text() == "✓ Duckdb installed", f"one success toast ({cw.toast_bar._label.get_text()!r})")
ck(P.tiles["geoip"]["button"].get_sensitive(), "buttons are live again afterwards")

print("[tools tab: a dismissed password prompt changes nothing and says so (#199)]")
deny = WORK / "fake-pkexec-126.sh"
deny.write_text("#!/bin/sh\nexit 126\n")
deny.chmod(0o755)
ev_before = (HOME / "events.log").read_text() if (HOME / "events.log").exists() else ""
P.start(OPT_STATUS["tools"][8], "install", argv=[str(deny)])
ck(wait_for(lambda: P.running is None, 4.0), "the dismissed action ends")
msg = cw.toast_bar._label.get_text()
ck("not started, authentication was dismissed" in msg and not msg.startswith("✗"), f"info, not failure ({msg!r})")
pump(0.5)
ev_after = (HOME / "events.log").read_text() if (HOME / "events.log").exists() else ""
ck("--severity info --source cockpit --category tooling" in ev_after[len(ev_before):],
   f"one info event records it ({ev_after[len(ev_before):]!r})")

# ---------------------------------------------------------------- Tools tab: the install panel holds still (DEC-PHASE13-084/085)
print("[tools tab: the install panel is one fixed size while it runs; tiles update in place (DEC-PHASE13-084/085)]")
OPTM = sys.modules["cockpit_tabs.sections.optional"]
grow = WORK / "fake-helper-grow.sh"
grow.write_text("#!/bin/sh\ni=1\nwhile [ $i -le 12 ]; do\n"
                "  echo \"PROGRESS $i/12 step $i $(printf '%*s' $((i*9)) '' | tr ' ' x)\"\n"
                "  echo \"| [install-duckdb.sh] line $i $(printf '%*s' $((i*20)) '' | tr ' ' y)\"\n"
                "  sleep 0.25\n  i=$((i+1))\ndone\necho 'RESULT ok Duckdb installed'\nexit 0\n")
grow.chmod(0o755)
geo_btn, geo_line = P.tiles["geoip"]["button"], P.tiles["geoip"]["line"]
floss = next(t for t in OPT_STATUS["tools"] if t["id"] == "floss")
P.start(next(t for t in OPT_STATUS["tools"] if t["id"] == "duckdb"), "install", argv=[str(grow)])
ck(wait_for(lambda: P.d_log.get_buffer().get_char_count() > 0, 5.0), "the run view is up")
pump(0.3)


def _sizes():
    a = P._detail_frame.get_allocation()
    groups = tuple((c.get_allocation().x, c.get_allocation().y, c.get_allocation().width) for c in P.groups.get_children())
    return (a.width, a.height), groups, P.box.get_allocated_height()


samples, n = [], 0
while P.running is not None and n < 80:
    n += 1
    floss["progress"]["line"] = "Downloading FLOSS v3.1.0" + (" ...and a much longer installer line" * (n % 4))
    if n % 3 == 0:
        P.poller.kick()
    pump(0.1)
    samples.append(_sizes())
pump(0.5)
samples.append(_sizes())        # the finished run, with its outcome, at the same size
det = {x[0] for x in samples}
grp = {x[1] for x in samples}
tall = {x[2] for x in samples}
ck(len(samples) > 15 and len(det) == 1, f"the panel kept one size across {len(samples)} progress/log updates and the outcome ({sorted(det)})")
ck(next(iter(det))[0] <= OPTM.DETAIL_W + 4, f"and that width is the fixed {OPTM.DETAIL_W} px, not its text's ({next(iter(det))[0]} px)")
ck(len(grp) == 1, f"no tile group moved or changed width while a tile's line changed ({len(grp)} layouts)")
ck(len(tall) == 1, f"nothing below the optional tools moved ({sorted(tall)} px)")
ck(P.tiles["geoip"]["button"] is geo_btn and P.tiles["geoip"]["line"] is geo_line,
   "polls updated the tiles in place: the same widgets, not rebuilt (F7c)")
ck(P.d_logstack.get_visible_child_name() == "log" and P.d_bar.get_visible() and P.d_logstack.get_visible(),
   "bar and log are reserved, not shown and hidden (F7b)")

print("[tools tab: Dismiss and Pop out leave the install running (DEC-PHASE13-085)]")
slow = WORK / "fake-helper-slow.sh"
slow.write_text("#!/bin/sh\necho 'PROGRESS 1/3 preflight'\necho '| preflight ok'\nsleep 1.5\n"
                "echo 'PROGRESS 2/3 run installer'\necho '| pip install duckdb'\nsleep 1.5\n"
                "echo 'PROGRESS 3/3 record'\necho 'RESULT ok Duckdb installed'\nexit 0\n")
slow.chmod(0o755)
P.start(next(t for t in OPT_STATUS["tools"] if t["id"] == "duckdb"), "install", argv=[str(slow)])
wait_for(lambda: "preflight ok" in P.d_log.get_buffer().get_text(*P.d_log.get_buffer().get_bounds(), False), 4.0)
shot(cw, "cockpit-tools-installing")
P.d_dismiss.clicked()
pump(0.3)
ck(not P._detail_frame.get_visible() and P.running is not None, "Dismiss hides the panel and the install keeps running")
ck(not P.tiles["duckdb"]["row"].get_style_context().has_class("orionx-tile-selected"), "and no tile is highlighted then")
body = P.tiles["duckdb"]["body"]
ck(body.get_can_focus(), "a tile can take keyboard focus (F18)")
kev = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
kev.key.keyval = Gdk.KEY_Return
kev.key.window = cw.get_window()
body.emit("key-press-event", kev)
pump(0.3)
ck(P._detail_frame.get_visible() and P.selected == "duckdb"
   and P.tiles["duckdb"]["row"].get_style_context().has_class("orionx-tile-selected"),
   "Enter on the tile brings the run back, and the tile is highlighted (F18)")
ck("preflight ok" in P.d_log.get_buffer().get_text(*P.d_log.get_buffer().get_bounds(), False),
   "with its log intact")
P.d_popout.clicked()
pump(0.5)
po = P.popout
ck(po is not None and po["win"].get_mapped() and not P._detail_frame.get_visible(),
   "Pop out opens the run in its own window and frees the panel's room")
ck(po is not None and po["log"].get_buffer() is P.d_log.get_buffer(), "one log, two views: the window shows the same buffer")
ck(wait_for(lambda: P.popout is not None and abs(P.popout["bar"].get_fraction() - 2 / 3) < 1e-6, 4.0),
   "the window's bar follows the run (2/3)")
if po is not None:
    shot(po["win"], "cockpit-tools-popout")
    po["win"].destroy()
pump(0.3)
ck(P.popout is None and P.running is not None, "closing the window does not stop the install")
ck(wait_for(lambda: P.running is None, 6.0) and cw.toast_bar._label.get_text() == "✓ Duckdb installed",
   f"the install ran to its end ({cw.toast_bar._label.get_text()!r})")

bad = WORK / "fake-helper-fail.sh"
reason = "duckdb: apt-get exited 100: E: Unable to locate package duckdb-cli (check the mirror or the network)"
bad.write_text(f"#!/bin/sh\necho 'PROGRESS 1/2 preflight'\necho '| E: Unable to locate package duckdb-cli'\n"
               f"echo 'RESULT fail {reason}'\nexit 1\n")
bad.chmod(0o755)
P.start(next(t for t in OPT_STATUS["tools"] if t["id"] == "duckdb"), "install", argv=[str(bad)])
ck(wait_for(lambda: P.running is None, 5.0), "a failing install ends")
ck(P.outcomes.get("duckdb", ("", ""))[1] == "error" and reason in P.d_outcome.get_tooltip_text(),
   f"its failure is kept in full in the panel ({P.d_outcome.get_tooltip_text()!r})")
P.dismiss()
pump(0.2)
ck(not P._detail_frame.get_visible(), "a finished, failed run can be dismissed")
P._select("duckdb")
pump(0.2)
ck(P._detail_frame.get_visible() and reason in (P.d_outcome.get_tooltip_text() or "")
   and P.d_logstack.get_visible_child_name() == "log",
   "and selecting the tool again shows the failure text and its log")
P.dismiss()
pump(0.3)

print("[tools tab: the run panel moves nothing (QA round 1 on the v3.2.0 candidate, DEC-PHASE13-112)]")


def _grid_pos():
    return {g: (w.translate_coordinates(P.box, 0, 0) or (-1, -1)) for g, w in P._groups.items()}


_g_closed = _grid_pos()
P._select("geoip")
pump(0.5)
_g_open = _grid_pos()
P.dismiss()
pump(0.5)
ck(_g_closed == _g_open == _grid_pos(),
   f"opening and dismissing the panel does not reflow the tool grid ({_g_closed} / {_g_open})")
ck(P._placeholder.get_visible() and not P._detail_frame.get_visible(), "the panel's column says what goes there")
# GeoIP runs after DuckDB: DuckDB's log is still there (QA: "no output from this
# Cockpit for this tool" for every tool but the last).
ok_geo = WORK / "fake-helper-geo.sh"
ok_geo.write_text("#!/bin/sh\necho 'PROGRESS 1/1 run installer'\necho '| geoip fetched'\n"
                  "echo 'RESULT ok Geoip installed'\nexit 0\n")
ok_geo.chmod(0o755)
P.start(next(t for t in OPT_STATUS["tools"] if t["id"] == "geoip"), "install", argv=[str(ok_geo)])
ck(wait_for(lambda: P.running is None, 5.0), "a second tool's run ends")
P._select("duckdb")
pump(0.3)
_dl = P.d_log.get_buffer().get_text(*P.d_log.get_buffer().get_bounds(), False)
ck(P.d_logstack.get_visible_child_name() == "log" and "Unable to locate package duckdb-cli" in _dl
   and "geoip fetched" not in _dl, f"each tool keeps its own log for the session ({_dl[-60:]!r})")
ck(not P.d_button.get_visible() or P.d_button.get_label() != "Details", "the panel draws no Details button")


def _rows():
    return [(w.translate_coordinates(P._detail_frame, 0, 0) or (-1, -1))[1]
            for w in (P.d_bar, P.d_logstack, P.d_logpath)]


P.outcomes["duckdb"] = ("✗ short", "error")
_saved_status = P.status
P._show_detail()
pump(0.3)
_r1 = _rows()
P.outcomes["duckdb"] = ("✗ " + "a much longer failure that wraps over several lines " * 4, "error")
P.status = dict(P.status, tools=[dict(t, blurb=("x " * 200) if t["id"] == "duckdb" else t.get("blurb", ""))
                                 for t in P.status.get("tools") or []])
P._show_detail()
pump(0.3)
ck(_r1 == _rows(), f"the bar, log and log path stay put whatever the blurb and outcome say ({_r1} vs {_rows()})")
P.status = _saved_status
P.dismiss()

print("[tools tab: at Tier 2 installs say so and ask first; never blocked (F6, DEC-PHASE13-098)]")
_real_offdeck = OPTM.PD.read_offdeck_posture
OPTM.PD.read_offdeck_posture = lambda *_a, **_k: {"tier": "2", "label": "Tier 2", "known": True, "reason": "",
                                                  "outbound_allowed": False}
P.poller.kick()
ck(wait_for(lambda: P.net.get_text().startswith("● Tier 2: installs contact deb.debian.org"), 6.0),
   f"the install line names the Tier 2 consequence ({P.net.get_text()!r})")
ck(OPTM.V.AMBER in (P.net.get_label() or ""), "in amber, not green")
shot(cw, "cockpit-tools-tier2-caution")
asked, started = [], []
_real_start = P.start
P.start = lambda t, a, argv=None: started.append((t["id"], a))
P._confirm = lambda text: (asked.append(text), False)[1]
n0 = len(TOASTS)
P._on_button("bluetooth")
ck(asked and asked[-1].startswith("Install Bluetooth at Tier 2 · Deception?") and not started,
   f"Install asks first; No starts nothing ({asked[-1][:60] if asked else 'not asked'!r})")
ck("install not started (Tier 2" in cw.toast_bar._label.get_text(), f"and says so ({cw.toast_bar._label.get_text()!r})")
P._confirm = lambda text: (asked.append(text), True)[1]
P._on_button("bluetooth")
ck(started == [("bluetooth", "install")], f"Yes installs (asked, not blocked) ({started})")
asked.clear()
P._on_button("geoip")
ck(len(asked) == 1 and asked[0].startswith("Uninstall Geoip?"), "an uninstall asks only its own question")
P.start = _real_start
del P._confirm
OPTM.PD.read_offdeck_posture = _real_offdeck
P.poller.kick()
ck(wait_for(lambda: "do not resolve" in P.net.get_text(), 6.0), "below Tier 2 the line is the network's again")

print("[tools tab: the run panel's buttons are at its top; no line shown twice (F18)]")
_kids = P._detail_frame.get_child().get_children()
_row = P.d_button.get_parent()
ck(_kids.index(_row) < _kids.index(P.d_logstack) and _kids.index(_row) <= 2,
   "Install/Pop out/Dismiss sit under the title, above the log (reachable at 1280x720)")
P.start(next(t for t in OPT_STATUS["tools"] if t["id"] == "duckdb"), "install", argv=[str(slow)])
wait_for(lambda: "preflight ok" in P.d_log.get_buffer().get_text(*P.d_log.get_buffer().get_bounds(), False), 4.0)
pump(0.2)
ck(P.d_step.get_text() != "preflight ok", f"the step line does not repeat the log's last line ({P.d_step.get_text()!r})")
cw.resize(1280, 720)
pump(0.6)
_ra = P.d_dismiss.translate_coordinates(cw, 0, 0)
_tsv = cw.nb.get_nth_page(cw._pages["tools"])
ck(_ra is not None and _ra[1] + P.d_dismiss.get_allocated_height() <= 720 - 44
   and _tsv.get_vadjustment().get_value() == 0,
   f"at 1280x720 Dismiss is on screen, above the toast, without scrolling the page (y={_ra})")
_tadj = _tsv.get_vadjustment()
_tadj.set_value(_tadj.get_upper())
P.dismiss()
pump(0.3)
_far = _tadj.get_value()
P._select("bluetooth")
pump(0.5)
_ra = P.d_dismiss.translate_coordinates(cw, 0, 0)
ck(_ra is not None and 58 <= _ra[1] <= 720 - 44 and 0 < _tadj.get_value() < _far,
   f"opened from a tile at the bottom of the tab, the panel is scrolled into view, no further than needed "
   f"(Dismiss y={_ra}, scroll {_far:.0f} -> {_tadj.get_value():.0f})")
_tsv.get_vadjustment().set_value(0)
P._select("duckdb")
shot(cw, "cockpit-tools-installing-1280")
ck(wait_for(lambda: P.running is None, 6.0), "that run ends")
cw.resize(1366, 701)
P.dismiss()
_note = [w.get_text() for w in walk(P.box) if isinstance(w, Gtk.Label) and "polkit" in w.get_text()]
ck(_note and not any("#" in t for t in _note), f"the polkit note carries no issue number (F17) ({_note})")
ck("NOT INSTALLED" in P.tiles["duckdb"]["name"].get_label() and OPTM.V.DIM in P.tiles["duckdb"]["name"].get_label()
   and OPTM.V.OFF in P.tiles["duckdb"]["led"].get_label(),
   "NOT INSTALLED is drawn in the readable grey; the unlit light keeps OFF (F12)")

# ---------------------------------------------------------------- Tools tab: one tile everywhere (DEC-PHASE13-073/074)
print("[tools tab: sensors, services, guided actions and on-this-deck are status tiles with switches (DEC-PHASE13-073/074)]")
IR = sys.modules["cockpit_tabs.sections.ir"]
IR.T.load_catalogue = lambda *_a, **_k: ([
    {"id": "pewpew", "name": "Orion-X Attack Map", "kind": "page", "launch": "/pewpew/", "blurb": "tracers",
     "runtime_path": str(ROOT / "scripts")},
    {"id": "nmap", "name": "nmap", "kind": "command", "command": "nmap -sV -Pn <target>", "blurb": "discovery",
     "runtime_path": "pkg:nmap-not-on-this-box"},
    {"id": "diag", "name": "orionx-diag", "kind": "command", "command": "sudo orionx-diag", "blurb": "verify",
     "runtime_path": str(ROOT / "scripts/orionx-diag")},
], [])
stub("systemctl", "echo inactive; exit 3")
cw.select_tab("tools")
_in_tools = set(map(id, walk(tools_box)))
for pl in [x for x in Poller.instances if id(x.owner) in _in_tools]:
    pl.kick()


def _tools_labels():
    return [w.get_text() for w in walk(tools_box) if isinstance(w, Gtk.Label)]


ck(wait_for(lambda: any(t.startswith("SENSORS") for t in _tools_labels())
            and any(t.startswith("BASE TOOLS") for t in _tools_labels()), 8.0),
   "the Sensors group and the On-this-deck groups are drawn")
heads = [t.split("  ")[0] for t in _tools_labels() if t.isupper() or "  " in t and t.split("  ")[0].isupper()]
for g in ("SENSORS", "SERVICES", "GUIDED ACTIONS", "WORKBENCH PAGES", "ORION-X COMMANDS", "BASE TOOLS"):
    ck(g in heads, f"group {g} is a titled tile group ({heads})")
names = " | ".join(_tools_labels())
ck("Suricata  UNKNOWN" in names and "Zeek  UNKNOWN" in names,
   "with no posture status the sensors say UNKNOWN, not RUNNING or STOPPED")
ck("nmap  MISSING" in names and "Orion-X Attack Map  READY" in names,
   "an absent catalogue entry is listed as MISSING instead of hidden")
ck("Nebula AI runtime  STOPPED" in names and "Workbench server  " in names, "services show their state")
btns = [w for w in walk(tools_box) if isinstance(w, Gtk.Button)]
start = next((b for b in btns if (b.get_tooltip_text() or "").startswith("Run Suricata now")), None)
ck(start is not None and start.get_sensitive(), "Suricata has a Start switch")
nmap_btn = [b for b in btns if (b.get_tooltip_text() or "").startswith("discovery")]
ck(nmap_btn and not nmap_btn[0].get_sensitive(), "a MISSING tool's button is disabled")
if start is not None:
    start.clicked()
    pump(0.3)
    sens = HOME / ".config" / "orionx" / "sensors"
    ck(sens.exists() and sens.read_text() == "suricata=on\n", f"Start writes the request ({sens.read_text() if sens.exists() else 'absent'!r})")
    ck("Suricata: start requested" in cw.toast_bar._label.get_text(), f"and says it is a request ({cw.toast_bar._label.get_text()!r})")
    ck(wait_for(lambda: any(isinstance(w, Gtk.Button) and w.get_label() == "Follow tier" and w.get_sensitive()
                            and "Suricata" in (w.get_tooltip_text() or "") for w in walk(tools_box)), 8.0),
       "a manual override offers Follow tier")
    fol = next(w for w in walk(tools_box) if isinstance(w, Gtk.Button) and w.get_label() == "Follow tier"
               and w.get_sensitive())
    fol.clicked()
    pump(0.3)
    ck(not sens.exists(), "Follow tier removes the override")

    # DEC-PHASE13-077 (John, v3.2.0 deck): a Start the daemon has not applied
    # yet is STARTING… with Start disabled — never "stopped by you".
    _real_status = IR.PD.read_status
    IR.PD.request_tier("0")      # the drawer checks above left another tier requested in this HOME
    IR.PD.read_status = lambda *_a, **_k: {
        "ts": time.time(), "tier": "0",
        "sensors": {"suricata": {"source": "tier", "wanted": False, "active": False, "state": "inactive",
                                 "capture_ifaces": []},
                    "zeek": {"source": "tier", "wanted": False, "active": False, "state": "inactive",
                             "capture_ifaces": []},
                    "overrides_refused": ""}}
    for pl in [x for x in Poller.instances if id(x.owner) in _in_tools]:
        pl.kick()
    ck(wait_for(lambda: "Suricata  STOPPED" in " | ".join(_tools_labels()), 8.0),
       f"with the daemon reporting Tier 0 the sensor is STOPPED ({[t for t in _tools_labels() if 'Suricata' in t]})")
    start = next((b for b in walk(tools_box) if isinstance(b, Gtk.Button)
                  and (b.get_tooltip_text() or "").startswith("Run Suricata now")), None)
    start.clicked()
    ck(wait_for(lambda: "Suricata  STARTING…" in " | ".join(_tools_labels()), 8.0),
       f"Start the daemon has not confirmed yet draws STARTING… ({[t for t in _tools_labels() if 'Suricata' in t]})")
    labels = " | ".join(_tools_labels())
    ck("stopped by you" not in labels and "start requested" in labels,
       "and its line says the start is requested, never 'stopped by you'")
    sb = [b for b in walk(tools_box) if isinstance(b, Gtk.Button) and b.get_label() == "Start"
          and (b.get_tooltip_text() or "").startswith("Start requested")]
    ck(len(sb) == 1 and not sb[0].get_sensitive(), "the asked-for Start is shown disabled (no second click invited)")
    # QEMU 2026-11-29: the first cut froze the tab here (it set Poller.busy,
    # the poller's own in-flight flag, so no collection ever ran again).
    tpl = next(x for x in Poller.instances if id(x.owner) in _in_tools and x.collect is IR.collect_live)
    r0 = tpl.runs
    pump(5.0)
    ck(tpl.runs >= r0 + 2 and not tpl.busy,
       f"the sensor tiles re-read every 2 s ({tpl.runs - r0} collections in 5 s)")

    # QA (defect 4): at 18:28:50 the sensors had stopped under a Tier 0
    # header while the tiles still said "RUNNING · by Tier 1". With nothing
    # pending the tiles must still follow the daemon within a few seconds.
    IR.PD.request_sensor("suricata", None)
    _st = {"ts": time.time(), "publish_every": 2.0, "tier": "1",
           "sensors": {"suricata": {"source": "tier", "wanted": True, "active": True, "state": "active",
                                    "capture_ifaces": ["eth0"]},
                       "zeek": {"source": "tier", "wanted": True, "active": True, "state": "active",
                                "capture_ifaces": ["eth0"]},
                       "overrides_refused": ""}}
    IR.PD.request_tier("1")
    IR.PD.read_status = lambda *_a, **_k: dict(_st, ts=time.time())
    ck(wait_for(lambda: "Suricata  RUNNING" in " | ".join(_tools_labels()), 8.0), "Tier 1: RUNNING")
    IR.PD.request_tier("0")       # the drawer asks for Tier 0; the tile shows it under way
    ck(wait_for(lambda: "Suricata  STOPPING…" in " | ".join(_tools_labels()), 6.0), "Tier 0 requested: STOPPING…")
    _st = dict(_st, tier="0", sensors={k: {"source": "tier", "wanted": False, "active": False, "state": "inactive",
                                         "capture_ifaces": []} for k in ("suricata", "zeek")})
    _t0 = time.time()
    ck(wait_for(lambda: "Suricata  STOPPED" in " | ".join(_tools_labels()), 6.0) and time.time() - _t0 <= 4.5,
       f"the daemon stops the sensors: the tile says STOPPED within {time.time() - _t0:.1f} s (no click, no pending)")

    # DEC-PHASE13-112 (QA defect 3): Start/Stop moved the buttons under the
    # cursor, so a double-click undid the action. Every state draws the same
    # buttons in the same places, and no tile changes size.
    def _geom():
        out = {}
        for key, w in next(x.service_tiles for x in walk(tools_box) if hasattr(x, "service_tiles")).items():
            r = w["row"]
            x, y = r.translate_coordinates(tools_box, 0, 0) or (-1, -1)
            out[key] = (x, y, r.get_allocated_width(), r.get_allocated_height())
            for b in w["buttons"]:
                bx, by = b.translate_coordinates(tools_box, 0, 0) or (-1, -1)
                out[(bx, by, b.get_allocated_width(), b.get_allocated_height())] = b.get_label()
        return out

    def _sens(tier, src, wanted, state, active):
        return {k: {"source": src, "wanted": wanted, "active": active, "state": state,
                    "capture_ifaces": ["eth0"] if wanted else []} for k in ("suricata", "zeek")}

    _states = [
        ("RUNNING", "1", {}, dict(tier="1", sensors=_sens("1", "tier", True, "active", True))),
        ("STARTING…", "1", {}, dict(tier="1", applying=True, sensors=_sens("1", "tier", True, "activating", False))),
        ("STOPPED", "0", {}, dict(tier="0", sensors=_sens("0", "tier", False, "inactive", False))),
        ("RUNNING", "0", {"suricata": True}, dict(tier="0", sensors=dict(
            _sens("0", "tier", False, "inactive", False),
            suricata={"source": "manual", "wanted": True, "active": True, "state": "active",
                      "capture_ifaces": ["eth0"]}))),
        ("UNKNOWN", "0", {}, dict(tier="0", ts=time.time() - 3600)),
    ]
    _seen = []
    for word, tier, ov, st in _states:
        IR.PD.request_tier(tier)
        for n, on in ov.items():
            IR.PD.request_sensor(n, on)
        _st = dict({"ts": time.time(), "publish_every": 2.0, "sensors": {}}, **st)
        _fixed_ts = "ts" in st
        IR.PD.read_status = (lambda s=_st, f=_fixed_ts: (lambda *_a, **_k: s if f else dict(s, ts=time.time())))()
        tpl.kick()
        ok = wait_for(lambda w=word: f"Suricata  {w}" in " | ".join(_tools_labels()), 6.0)
        pump(0.5)
        _seen.append((word, ok, _geom()))
    _g0 = _seen[0][2]
    ck(all(ok for _w, ok, _g in _seen), f"the tile reached every state ({[(w, ok) for w, ok, _g in _seen]})")
    ck(all(g == _g0 for _w, _ok, g in _seen),
       "every sensor and service button keeps its place, size and action, and no tile resizes, across "
       f"RUNNING, STARTING…, STOPPED, a manual override and UNKNOWN "
       f"({[(w, sorted(set(g.items()) ^ set(_g0.items()), key=str)[:4]) for w, _ok, g in _seen if g != _g0]})")
    _labels = sorted(v for k, v in _g0.items() if isinstance(v, str))
    ck(_labels.count("Start") == 3 and _labels.count("Follow tier") == 2 and _labels.count("Open") == 1,
       f"three fixed slots per sensor, two per service ({_labels})")
    _bw = sorted({k[2] for k in _g0 if isinstance(k, tuple)})
    ck(len(_bw) == 1, f"every sensor and service button is the same width ({_bw})")
    IR.PD.read_status = _real_status
    IR.PD.request_sensor("suricata", None)

print("[tools tab: Download Samples at Tier 2 says so and asks first (F6, DEC-PHASE13-098)]")
stub("download-samples.sh", "exit 0")
_real_ns = IR.network_state
IR.network_state = lambda: ({"default_route": True, "interface": "eth0"},
                            {"tier": "2", "label": "Tier 2", "known": True, "reason": "", "outbound_allowed": False})
for pl in [x for x in Poller.instances if id(x.owner) in _in_tools]:
    pl.kick()
ck(wait_for(lambda: "Download Samples  ASKS FIRST" in " | ".join(_tools_labels()), 8.0),
   f"Download Samples is not READY in green at Tier 2 ({[t for t in _tools_labels() if 'Download' in t or 'downloading' in t]})")
_launched, _asked = [], []
_real_lit, _real_cf = IR.ux.launch_in_terminal, IR._confirm
IR.ux.launch_in_terminal = lambda argv, **k: _launched.append(argv)
IR._confirm = lambda _p, text: (_asked.append(text), False)[1]
n0 = len(TOASTS)
IR._run_samples(tools_box)
ck(_asked and "Download the practice set at Tier 2 · Deception?" in _asked[-1] and not _launched
   and "Download Samples not started" in cw.toast_bar._label.get_text(), "No downloads nothing, and says so")
IR._confirm = lambda _p, text: (_asked.append(text), True)[1]
IR._run_samples(tools_box)
ck(_launched and "--offline" not in _launched[-1], f"Yes downloads (asked, not blocked) ({_launched})")
IR.ux.launch_in_terminal, IR._confirm, IR.network_state = _real_lit, _real_cf, _real_ns
gt = IR.guided_tile("download-samples.sh", online=True, name="Download Samples", caution="")
ck(gt["word"] == "READY" and gt["level"] == "ok", f"below Tier 2 it is READY ({gt})")

# UI/UX review F8: a Nebula start is STARTING… until the worker returns, FAILED past the CLI's own timeout.
st = IR.service_tile("nebula", {"nebula_active": False, "pending": {"nebula": ("start", 100.0)}, "now": 112.0})
ck(st["word"] == "STARTING…" and st["level"] == "warn" and st["busy"] == "start" and "12 s ago" in st["line"],
   f"a Nebula start under way is STARTING…, Start disabled ({st})")
st = IR.service_tile("nebula", {"nebula_active": False, "pending": {"nebula": ("start", 100.0)},
                                "now": 100.0 + IR.NEBULA_DEADLINE})
ck(st["word"] == "FAILED" and "journalctl -u nebula-runtime" in st["line"], f"past the deadline it is FAILED ({st})")
hb = [w.get_label() for w in walk(cw) if isinstance(w, Gtk.Button)]
ck("Attack Map" in hb and "Workbench" in hb, f"the header carries Attack Map and Workbench on every tab ({[b for b in hb if b in ('Attack Map', 'Workbench')]})")
pump(0.3)
tab_min = cw.nb.get_nth_page(cw._pages["tools"]).get_child().get_preferred_width()[0]
ck(tab_min <= 1366 - 2 * 24, f"the rebuilt Orion Tools tab still fits a 1366 px deck (minimum {tab_min} px)")

# ---------------------------------------------------------------- Network tab: Vantage's terrain (DEC-PHASE13-086, -218)
print("[network tab: the whole Vantage terrain picture and its two probes, from network_picture (DEC-PHASE13-086)]")
import json as _json  # noqa: E402

NPV = sys.modules["cockpit_tabs.helpers.netpic_view"]
NPS = sys.modules["cockpit_tabs.sections.net_picture"]
GP = NPV.GP
FXD = ROOT / "tests" / "fixtures"
_NEIGH = ("192.168.4.1 dev wlan0 lladdr 3c:37:86:aa:bb:cc router REACHABLE\n"
          "192.168.4.23 dev wlan0 lladdr b8:27:eb:11:22:33 STALE\n"
          "192.168.4.44 dev wlan0 lladdr 24:0a:c4:de:ad:01 REACHABLE\n"
          "192.168.4.78 dev wlan0 lladdr 02:11:22:33:44:55 DELAY\n")
_ADDR = _json.dumps([{"ifname": "wlan0", "address": "aa:bb:cc:dd:ee:ff", "operstate": "UP",
                      "addr_info": [{"family": "inet", "local": "192.168.4.57", "prefixlen": 24}]}])
FIXTURE = NPV.NP.collect(now=1790658600.0, log_dirs=[str(FXD / "zeek" / "network_picture")],
                         run=lambda c, timeout=2.0: _NEIGH if c[:2] == ["ip", "neigh"] else _ADDR if c[:3] == ["ip", "-j", "addr"] else "",
                         oui_paths=[str(FXD / "oui" / "oui.txt")])
SRV = NPV._server()
(WORK / "posture.json").write_text('{"tier": "2", "label": "Tier 2 · Deception"}')
SRV.POSTURE_STATUS = WORK / "posture.json"
probe_calls = {"run_gateway": 0, "run_outbound": 0, "transmit": 0}
for _fn in ("run_gateway", "run_outbound"):
    setattr(GP, _fn, (lambda real, k: lambda *a, **kw: (probe_calls.__setitem__(k, probe_calls[k] + 1), real(*a, **kw))[1])(getattr(GP, _fn), _fn))


def _no_tx(*_a, **_k):
    probe_calls["transmit"] += 1
    raise OSError("test: no transmitting from the GTK checks")


for _fn in ("dns_query_system", "dns_query_direct", "captive_check", "tcp_connect"):
    setattr(GP, _fn, _no_tx)
GP.ssdp_discover = lambda *a, **k: []          # the gateway "does not answer"; nothing leaves this container
_real_collect = NPV.collect
NPV.collect = lambda window=900.0, **k: _real_collect(window, picture=lambda window: FIXTURE)
cw.select_tab("network")
NP_PANEL = next(w.net_picture for w in walk(net_box) if hasattr(w, "net_picture"))
NP_PANEL.poller.kick()
ck(wait_for(lambda: NP_PANEL.headline.get_text().startswith("6 hosts"), 8.0),
   f"the headline is the engine's own line ({NP_PANEL.headline.get_text()[:70]!r})")
gl = {k: w["name"].get_text() for k, w in NP_PANEL.glance_tiles.items()}
ck(gl.get("Active hosts") == "Active hosts  6" and gl.get("Zeek") == "Zeek  OK" and "%" in gl.get("Local vs internet", ""),
   f"host count, local/internet split, Zeek and OUI state are tiles ({gl})")
sw_ = [w["name"].get_text() for w in NP_PANEL.sight_tiles.values()]
ck(len(sw_) == 8 and all(t.endswith("PRESENT") for t in sw_) and any(t.startswith("WPAD") for t in sw_)
   and any(t.startswith("LLMNR") for t in sw_), f"protocol chatter: all eight classes ({sw_})")
wpad_line = NP_PANEL.sight_tiles["WPAD"]["line"].get_text()
ck("192.168.4.23" in wpad_line and "wpad.lan" in wpad_line, f"each class names who and what was heard ({wpad_line!r})")
arp_rows = [tuple(r) for r in NP_PANEL.arp_store]
ck(len(arp_rows) == len(NPV.neighbours(FIXTURE)[1]) >= 4 and any(r[2] == "NETGEAR" for r in arp_rows),
   f"the neighbour table, with OUI vendors ({len(arp_rows)} rows)")
gate_txt = NP_PANEL.gate_label.get_text()
ck("REFUSED" in gate_txt and "Tier 2" in gate_txt, f"the posture gate is shown before anything is pressed ({gate_txt[:80]!r})")
ck(probe_calls == {"run_gateway": 0, "run_outbound": 0, "transmit": 0}, f"building and polling ran no probe ({probe_calls})")
g_tile, g_btn = NP_PANEL.glance_tiles["Active hosts"]["name"], NP_PANEL.cards["outbound"]["button"]
NP_PANEL.poller.kick()
pump(0.8)
ck(NP_PANEL.glance_tiles["Active hosts"]["name"] is g_tile, "a poll updates the tiles in place")
net_page = cw.nb.get_nth_page(cw._pages["network"])
_adj = net_page.get_vadjustment()
_y = NP_PANEL.box.translate_coordinates(net_page.get_child(), 0, 0)
if _y:
    _adj.set_value(max(0, _y[1] - 8))
shot(cw, "cockpit-network-picture")
_y = NP_PANEL.arp_line.translate_coordinates(net_page.get_child(), 0, 0)
if _y:
    _adj.set_value(max(0, _y[1] - 330))
shot(cw, "cockpit-network-neighbours")
g_btn.clicked()
ck(wait_for(lambda: "outbound" in NP_PANEL.entries, 6.0), "Probe upstream returns")
ob = [w.get_text() for w in walk(NP_PANEL.cards["outbound"]["result"]) if isinstance(w, Gtk.Label)]
ck(ob and "Tier 2 · Deception" in ob[0] and "What was not sent" in ob,
   f"at Tier 2 the upstream probe shows the gate's refusal ({ob[:2]})")
ck(probe_calls["run_outbound"] == 1 and probe_calls["transmit"] == 0,
   f"through gateway_probes.run_outbound once, and nothing was transmitted ({probe_calls})")
NP_PANEL.cards["gateway"]["button"].clicked()
ck(wait_for(lambda: "gateway" in NP_PANEL.entries, 8.0), "Ask the gateway returns")
gw_ = " | ".join(w.get_text() for w in walk(NP_PANEL.cards["gateway"]["result"]) if isinstance(w, Gtk.Label))
ck("did not answer" in gw_ and "M-SEARCH" in gw_ and probe_calls["run_gateway"] == 1,
   f"the gateway card says what it sent and that nobody answered ({gw_[:90]!r})")
ck(NP_PANEL.cards["outbound"]["button"].get_label() == "Run again", "a finished probe offers Run again")
# #232 / DEC-PHASE13-218: the page has one name, and every result row is a
# label/value row with its own copy button.
ck(any(isinstance(w, Gtk.Button) and w.get_label() == "Open Vantage" for w in walk(NP_PANEL.box))
   and not any(isinstance(w, Gtk.Button) and w.get_label() == "Open the page" for w in walk(NP_PANEL.box)),
   "the Network tab's page button reads 'Open Vantage' (#232)")
_kv = [w for w in NP_PANEL.cards["gateway"]["result"].get_children() if isinstance(w, Gtk.Box)]
_sent = [r for r in _kv if any(isinstance(c, Gtk.Label) and "M-SEARCH" in c.get_text() for c in walk(r))]
ck(_sent and all(any(isinstance(c, Gtk.Button) and c.get_label() == "copy" for c in r.get_children()) for r in _kv),
   f"each probe result is its own row with a copy button ({len(_kv)} rows)")
if _sent:
    _val = _sent[0].get_children()[1].get_text()   # [label, value, copy]
    _copied = NPS.copy_text(_val, "Sent")
    ck(_copied == _val and "M-SEARCH" in _val, f"copy puts the value alone on the clipboard ({_val[:50]!r})")
_y = NP_PANEL.cards["gateway"]["gb"].translate_coordinates(net_page.get_child(), 0, 0)
if _y:
    _adj.set_value(max(0, _y[1] - 60))
shot(cw, "cockpit-network-probes")
# #232: a finished upstream probe with filtering and blocking, drawn into the
# card from a fixture result (nothing transmits), so its rows can be checked.
_UP = {"id": "outbound", "state": "ok", "generated": 1790658600.0, "result": {
    "dns": {"verdict": "filtered", "rows": [
        {"name": "example.com", "system": ["93.184.215.14"], "system_verdict": "ok",
         "direct": ["93.184.215.14"], "direct_verdict": "ok"},
        {"name": "blocked.example", "system": [], "system_verdict": "blocked",
         "direct": ["192.0.2.7"], "direct_verdict": "ok"}],
        "nxdomain": {"name": "nx.invalid", "verdict": "honest"}},
    "ports": {"verdict": "some blocked", "rows": [
        {"port": 443, "host": "example.com", "service": "https", "result": "open"},
        {"port": 853, "host": "dns.example", "service": "dns-over-tls", "result": "blocked"},
        {"port": 22, "host": "ssh.example", "service": "ssh", "result": "open"}]},
    "errors": [], "sent": "4 DNS queries, 3 TCP connects", "elapsed_ms": 12}}
NP_PANEL.entries["outbound"] = _UP
NP_PANEL._draw_card("outbound")
pump(0.4)
_ups = [r for r in NP_PANEL.cards["outbound"]["result"].get_children() if isinstance(r, Gtk.Box)]
_upv = {r.get_children()[0].get_text(): r.get_children()[1].get_text() for r in _ups}
ck(_upv.get("blocked.example · system resolver") == "— (blocked)" and _upv.get("853 dns.example (dns-over-tls)") == "blocked"
   and all(isinstance(r.get_children()[-1], Gtk.Button) for r in _ups),
   f"each filtered or blocked item is its own label/value row with copy ({len(_ups)} rows)")
net_min = net_page.get_preferred_width()[0]
ck(net_min <= 754, f"the Network tab can shrink to {net_min} px (<= 754, the Orion Tools tab's minimum)")
# QA (v3.2.0 candidate): the Interfaces columns shifted ~32 px as the rates
# changed width. Rates, totals and packet rates are fixed-width cells now.
_npl = next(x for x in Poller.instances if getattr(x.apply, "__module__", "") == "cockpit_tabs.sections.network"
            and id(x.owner) in set(map(id, walk(net_box))))
_nd = _npl.collect(True)
if _nd.get("interfaces"):
    def _cols(rx, tx):
        for it in _nd["interfaces"]:
            it["rx_s"], it["tx_s"] = rx, tx
        _npl.apply(_nd, None)
        pump(0.4)
        _g = next(w for w in walk(net_box) if isinstance(w, Gtk.Label) and w.get_text() == "since boot").get_parent()
        return {w.get_text(): (w.translate_coordinates(net_box, 0, 0) or (-1, -1))[0]
                for w in _g.get_children() if isinstance(w, Gtk.Label) and w.get_text() in ("share", "since boot", "up")}
    _c0, _c1 = _cols(0.0, 0.0), _cols(987654.3, 123456789.0)
    ck(_c0 == _c1 and len(_c0) == 3, f"the Interfaces columns stay put as the rates change ({_c0} vs {_c1})")
else:
    ck(False, "no interface in this container to measure the Interfaces columns with")
NPV.collect = _real_collect

print("[awareness: an ordinary Nebula start or stop is not 'degraded' (QA D4)]")
AWS = sys.modules["cockpit_tabs.sections.awareness"]
_real_svc = AWS._svc_state
_emitted = []
_real_emit = AWS.ux.emit_event
AWS.ux.emit_event = lambda *a, **k: _emitted.append(a)
_aw = AWS._AwarenessWidget.__new__(AWS._AwarenessWidget)
_aw._svc_prev = {}
for _st in ("active", "deactivating", "inactive", "activating", "active", "failed"):
    AWS._svc_state = lambda _u, s=_st: s
    _v, _c = AWS._nebula_health({})
    _aw._maybe_alert("Nebula AI", _v, _c)
ck(len(_emitted) == 1 and _emitted[0][0] == "critical" and "failed" in _emitted[0][3],
   f"start, stop and their transitions announce nothing; only the crash does ({_emitted})")
AWS._svc_state, AWS.ux.emit_event = _real_svc, _real_emit

print(f"Results: {PASS} passed, {FAIL} failed", flush=True)
os._exit(1 if FAIL else 0)   # skip GTK teardown: it can hang under Xvfb
