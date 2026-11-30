"""QA round 1 on the v3.2.0 candidate (QEMU, CI ISO of 1296c1b): Cockpit and
orionx-postured defects, pure halves (DEC-PHASE13-109..113).

The GTK halves (button geometry across states, the toast's input window, the
tiles following the daemon, LIVE's action words) are in cockpit_gtk_checks.py.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from importlib.machinery import SourceFileLoader
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/awareness"))
sys.path.insert(0, str(ROOT / "scripts/cockpit"))
sys.path.insert(0, str(ROOT / "scripts"))
LOADER = SourceFileLoader("postured_qa1", str(ROOT / "scripts/awareness/orionx-postured"))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
POSTURED = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(POSTURED)

import cockpit_lib as L  # noqa: E402
from control_center.helpers import net_data as N  # noqa: E402
from control_center.helpers import posture_data as PD  # noqa: E402


# ------------------------------------------------- defect 1/4: one staleness rule (DEC-PHASE13-109)
def test_the_stale_rule_is_derived_from_the_cadence_the_daemon_publishes():
    now = 1_000.0
    st = {"ts": now, "tier": "1", "publish_every": POSTURED.POLL_SECONDS}
    assert PD.stale_after(st) == PD.STALE_BEATS * POSTURED.POLL_SECONDS + PD.STALE_MARGIN == 20.0
    assert PD.STALE_AFTER == PD.stale_after({"ts": now}), "the default is the daemon's shipped poll"
    assert PD.PUBLISH_EVERY_DEFAULT == POSTURED.POLL_SECONDS
    assert PD.is_fresh(dict(st, ts=now - 19.9), now) and not PD.is_fresh(dict(st, ts=now - 20.1), now)
    # A slower daemon (--poll 5) is given 5 beats of ITS cadence, not ours.
    assert PD.is_fresh(dict(st, ts=now - 30, publish_every=5.0), now)
    # A corrupt cadence cannot make a dead daemon look alive for long.
    assert PD.stale_after(dict(st, publish_every=1e9)) == PD.STALE_BEATS * 30.0 + PD.STALE_MARGIN
    assert PD.stale_after(dict(st, publish_every="x")) == 20.0
    # Applying keeps its longer allowance (a start blocks the loop for ~38 s).
    assert PD.is_fresh(dict(st, ts=now - 100, applying=True), now)
    assert not PD.is_fresh({}, now) and not PD.is_fresh({"tier": "1"}, now)


def test_the_qa_ages_were_a_lie_about_the_daemon_and_now_cannot_occur():
    # QA sampled 26.5, 28.8, 31.1, 0.4 s on a healthy deck: the old daemon wrote
    # only every 30 s. The loop now publishes every poll (next test), so a
    # healthy status is at most one poll plus one loop iteration old.
    now = 1_000.0
    st = {"ts": now - 31.0, "tier": "1", "publish_every": 2.0, "ids_expected": True, "ids_active": True,
          "rules_usable": True}
    v = PD.verdict("1", st, now - 120, now)
    assert v["state"] == "not-enforced" and "31 s old" in v["text"], "a 31 s silence IS now a dead daemon"
    v = PD.verdict("1", dict(st, ts=now - 2.5), now - 120, now)
    assert v["state"] == "enforced"


def test_postured_publishes_its_status_every_poll(tmp_path, monkeypatch):
    # Keep the run off the host's real operator home (on CI, uid 1000 is the
    # runner's account and its ~/.config may not be searchable).
    monkeypatch.setenv("ORIONX_SENSORS_FILE", str(tmp_path / "sensors"))
    args = POSTURED.build_parser().parse_args(
        ["--dry-run", "--no-nebula", "--posture-file", str(tmp_path / "tier"), "--eve", str(tmp_path / "eve.json"),
         "--canary-dir", str(tmp_path / "c")])
    (tmp_path / "tier").write_text("1\n")
    d = POSTURED.PostureDaemon(args)
    d.emit = lambda *a, **k: None
    d.check_resources = lambda now, collect=None: []
    writes, sleeps = [], []

    def write_status():
        writes.append(len(sleeps))
        d._status_poll = d._poll_n

    def sleep(_s):
        sleeps.append(1)
        if len(sleeps) >= 6:
            raise KeyboardInterrupt
    d.write_status = write_status
    monkeypatch.setattr(POSTURED.time, "sleep", sleep)
    assert d.run() == 0
    per_poll = [writes.count(i) for i in range(6)]
    assert all(n >= 1 for n in per_poll), f"every poll publishes ({per_poll})"
    assert all(n == 1 for n in per_poll[1:]), f"and only once when nothing is applied ({per_poll})"


def test_write_status_publishes_its_cadence_and_asks_each_unit_once(tmp_path, monkeypatch):
    args = POSTURED.build_parser().parse_args(
        ["--no-nebula", "--posture-file", str(tmp_path / "tier"), "--eve", str(tmp_path / "eve.json"),
         "--canary-dir", str(tmp_path / "c")])
    d = POSTURED.PostureDaemon(args)
    d.state = POSTURED.tier_plan("1", True, live_ifaces=("eth0", "wlan0"))
    asked = []
    monkeypatch.setattr(POSTURED, "unit_state", lambda unit, runner=None: (asked.append(unit), "active")[1])
    monkeypatch.setattr(POSTURED, "STATUS_FILE", tmp_path / "run" / "posture-status.json")
    monkeypatch.setattr(POSTURED, "capture_status", lambda *a, **k: [])
    d.write_status()
    st = json.loads((tmp_path / "run" / "posture-status.json").read_text())
    assert st["publish_every"] == POSTURED.POLL_SECONDS and PD.is_fresh(st, time.time())
    assert sorted(asked) == sorted(set(asked)), f"one systemctl per unit per write ({asked})"
    assert d._status_written_at == st["ts"] and d._status_poll == d._poll_n


def test_the_network_tab_uses_the_same_rule(tmp_path):
    now = time.time()
    p = tmp_path / "posture-status.json"
    p.write_text(json.dumps({"ts": now - 25, "publish_every": 2.0, "capture": []}))
    assert not N.capture_state(p, now=now)["known"], "net_data kept a private 60 s rule"
    p.write_text(json.dumps({"ts": now - 3, "publish_every": 2.0, "capture": []}))
    assert N.capture_state(p, now=now)["known"]
    assert "STATUS_STALE_S" not in (ROOT / "scripts/control_center/helpers/net_data.py").read_text()


def test_no_reader_keeps_its_own_posture_staleness_constant():
    # Every freshness decision about posture-status.json goes through posture_data.
    for rel in ("scripts/cockpit/orionx-cockpit", "scripts/control_center/sections/ir.py",
                "scripts/control_center/settings_drawer.py", "scripts/control_center/helpers/net_data.py"):
        src = (ROOT / rel).read_text()
        assert "now - float(status.get(\"ts\")" not in src and "STALE_S =" not in src, rel


# ------------------------------------------------- defect 2: STARTING, not IDS DOWN (DEC-PHASE13-110)
STARTING = {"tier": "1", "publish_every": 2.0, "ids_expected": True, "ids_active": False, "rules_usable": True,
            "applying": True,
            "sensors": {"suricata": {"wanted": True, "state": "activating", "capture_ifaces": ["eth0"]}}}


def test_a_starting_ids_is_starting_not_down():
    now = 1_000.0
    st = dict(STARTING, ts=now)
    assert L.posture_badge("1", st) == ("TIER 1 · ACTIVE  … IDS STARTING", "pending")
    assert L.posture_badge("1", dict(st, applying=False))[1] == "pending", "systemd's activating is enough"
    down = dict(st, applying=False, sensors={"suricata": {"wanted": True, "state": "failed"}})
    assert L.posture_badge("1", down) == ("TIER 1 · ACTIVE  ⚠ IDS DOWN", "warn")
    v = PD.verdict("1", st, now - 3, now)
    assert v["state"] == "pending" and v["level"] == "info" and "IDS DOWN" not in v["text"], v
    h = L.posture_header("1", st, PD.is_fresh(st, now), v["state"])
    assert h["state"] == "pending" and h["why"] == ""
    health = L.deck_health(h, st, True, {}, {})
    assert health["blind"] == "" and health["degraded"] == []
    word = L.deck_verdict(0.0, {}, {}, [], None, health=health)[0]
    assert word == "NOMINAL", "a normal start does not make the deck BLIND"
    assert L.posture_badge("2", dict(st, ids_active=True, deception_armed=False))[1] == "pending"
    assert L.posture_badge("2", dict(st, ids_active=True, deception_armed=False, applying=False))[1] == "warn"


def test_a_not_enforced_request_still_warns_while_the_old_tier_starts():
    now = 1_000.0
    st = dict(STARTING, ts=now, tier="2")
    h = L.posture_header("1", st, True, "not-enforced")
    assert h["state"] == "warn" and h["why"] == "Tier 1 requested, not enforced"


# ------------------------------------------------- D14: a red CPU during the deck's own task is BUSY
def test_red_cpu_during_a_task_is_busy_with_the_reason():
    cpu = {"cpu": {"pct": 99.0, "level": "red"}}
    task = [{"name": "install clamav"}]
    assert L.deck_verdict(0.0, cpu, {}, task)[:2] == ("BUSY", "cpu 99% · installing clamav")
    assert L.deck_verdict(0.0, cpu, {}, [])[0] == "DEGRADED", "without a task it is still DEGRADED"
    mem = {"mem": {"pct": 97.0, "level": "red"}}
    assert L.deck_verdict(0.0, mem, {}, task)[0] == "DEGRADED", "a task does not excuse memory"


# ------------------------------------------------- defect 6: one wording for an action (DEC-PHASE13-113)
def test_defensive_actions_speak_like_the_approve_dialog():
    now = 1_000.0
    heal = {"readable": True, "chain_ok": True, "pending": [], "proposed_window": 1800.0, "autonomy": {},
            "active": [{"id": "a1", "action": "block_ip", "target": "203.0.113.9", "expires_ts": now + 600}],
            "proposed": [{"action": "kill_process", "target": "4242", "ts": now - 60, "count": 1}]}
    rows = L.actions_pane(heal, None, now)
    texts = [r["text"] for r in rows]
    assert any(t.startswith("block all traffic from 203.0.113.9") for t in texts), texts
    assert any(t.startswith("kill process 4242") for t in texts), texts
    assert not any("block_ip" in t or "kill_process →" in t for t in texts)
    tips = [r["tip"] for r in rows if r["tip"]]
    assert "block_ip → 203.0.113.9  ·  id a1" in tips and "kill_process → 4242" in tips
    p = L.approve_prompt({"id": "p1", "action": "block_ip", "target": "203.0.113.9"}, {}, 3600.0)
    assert p["title"].startswith("Approve: " + L.action_words("block_ip", "203.0.113.9"))
    assert L.action_words("rotate_mesh_keys", "") == "rotate this deck's mesh keys"
    assert L.action_words("new_thing", "x") == "new thing x"


# ------------------------------------------------- defect 3 + Nebula tile (DEC-PHASE13-112)
def _ir():
    import types  # noqa: PLC0415
    # ir.py needs GTK only to draw; its pure helpers are tested without it when gi is absent.
    try:
        from control_center.sections import ir  # noqa: PLC0415
        return ir
    except (ImportError, ValueError):
        return types.SimpleNamespace(skip=True)


def test_sensor_buttons_are_always_the_same_three_slots():
    ir = _ir()
    if getattr(ir, "skip", False):
        import pytest  # noqa: PLC0415
        pytest.skip("python3-gi not installed here; the GTK check covers this on Debian")
    now = time.time()
    seen = set()
    for st, ov in (({}, {}), ({"ts": now, "tier": "1", "sensors": {"suricata": {"source": "tier", "wanted": True,
                     "active": True, "state": "active", "capture_ifaces": ["e0"]}}}, {}),
                   ({"ts": now, "tier": "0", "sensors": {"suricata": {"source": "manual", "wanted": True,
                     "active": False, "state": "activating", "capture_ifaces": ["e0"]}}}, {"suricata": True})):
        v = PD.sensor_view("suricata", st, now, ov)
        seen.add(tuple(b[0] for b in ir.sensor_buttons(v)))
    assert seen == {("Start", "Stop", "Follow tier")}


# ------------------------------------------------- D10: dig is on the deck
# Debian 13 has no package named dnsutils: bind9-dnsutils Provides it, so apt
# installs bind9-dnsutils for the package list's "dnsutils" and dpkg has no
# dnsutils.list. Orion Tools said "dig / dnsutils MISSING" with /usr/bin/dig
# present. (apt-cache in debian:trixie, 2026-11-29; every other pkg: name in
# the catalogue is a real package.)
def test_a_virtual_package_name_is_found_through_its_provider(tmp_path):
    from control_center.helpers import tools_data as T  # noqa: PLC0415
    (tmp_path / "bind9-dnsutils:amd64.list").write_text("/usr/bin/dig\n")
    assert T.pkg_installed("dnsutils", tmp_path)
    assert not T.pkg_installed("nmap", tmp_path)
    assert T.present("pkg:dnsutils", lambda _p: False, lambda n: T.pkg_installed(n, tmp_path))


# ------------------------------------------------- D11: a mesh never set up is not a fault
def test_a_mesh_never_joined_reads_not_joined_on_the_mesh_tab_too():
    from control_center.helpers import mesh_data as M  # noqa: PLC0415
    s = M.mesh_summary(None, 1000.0, wg_up=False)
    assert s["text"].startswith("Mesh: not joined") and "timer" not in s["text"], s
    assert L.mesh_state(s["state"], False) == "not_joined"
    up = M.mesh_summary(None, 1000.0, wg_up=True)
    assert "Is the snapshot timer running?" in up["text"], "wg0 up with no snapshot IS unknown"


# ------------------------------------------------- N6: the verdict uses the bus alarm's held levels
def test_the_verdict_levels_are_the_alarms_held_levels():
    import deck_vitals as V  # noqa: PLC0415
    c = V.Crossings()
    v = {"cpu_pct": 99.0, "mem": {"used_pct": 40.0}, "disk": {"used_pct": 10.0}}
    c.update(V.resource_pcts(v), 1000.0)
    assert V.sustained_levels(v, c)["cpu"]["level"] == "ok", "one sample is not a minute"
    assert L.deck_verdict(0.0, V.sustained_levels(v, c), {}, [])[0] == "NOMINAL"
    c.update(V.resource_pcts(v), 1061.0)
    assert L.deck_verdict(0.0, V.sustained_levels(v, c), {}, [])[0] == "DEGRADED"
    v2 = dict(v, cpu_pct=91.0)
    c.update(V.resource_pcts(v2), 1062.0)
    assert V.sustained_levels(v2, c)["cpu"] == {"pct": 91.0, "level": "red"}, "hysteresis: red until under 90"
    src = (ROOT / "scripts/cockpit/orionx-cockpit").read_text()
    assert "V.sustained_levels(self.vitals or {}, self.crossings)" in src and "V.resource_levels(self.vitals" not in src
