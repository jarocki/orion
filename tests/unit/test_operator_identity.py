"""The deck's operator survives a first-boot rename (DEC-PHASE13-076) and the
sensor tiles tell the truth about a request (DEC-PHASE13-077).

Found on the v3.2.0 candidate (John, 2026-11-29): after the first-boot wizard
renamed orionx-operator to another name, Tier 1 started neither sensor and
Start said "stopped by you · Follow tier returns it to Tier 0 · Passive".
orionx-postured read /home/orionx-operator/.config/orionx/ (gone) because its
unit pinned ORIONX_OPERATOR_USER=orionx-operator; the Cockpit wrote
/home/<new>/.config/orionx/. No root, systemd or real account needed: passwd
is a lookup function, homes are temp trees.
"""

import importlib.util
import itertools
import os
import pwd
import re
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/awareness"))
sys.path.insert(0, str(ROOT / "scripts/healing"))
sys.path.insert(0, str(ROOT / "scripts"))
LOADER = SourceFileLoader("postured_operator_identity", str(ROOT / "scripts/awareness/orionx-postured"))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
PD = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(PD)

import healing_lib as HL  # noqa: E402
import tuning_lib as T  # noqa: E402
from control_center.helpers import posture_data as PDATA  # noqa: E402

UNITS = ROOT / "iso/config/includes.chroot/usr/share/orionx/systemd"


def _passwd(name, home):
    """A getpwuid that knows one account: uid 1000 = (name, home)."""
    def getpwuid(uid):
        if uid != T.OPERATOR_UID:
            raise KeyError(uid)
        return pwd.struct_passwd((name, "x", uid, uid, "", str(home), "/bin/bash"))
    return getpwuid


def _no_operator(uid):
    raise KeyError(uid)


def _requests(home: Path, tier="1", sensors="suricata=on\nzeek=on\n"):
    d = home / ".config/orionx"
    d.mkdir(parents=True, exist_ok=True)
    (d / "threat-posture").write_text(tier + "\n")
    (d / "sensors").write_text(sensors)
    os.chmod(d / "threat-posture", 0o644)
    os.chmod(d / "sensors", 0o644)


# ------------------------------------------------------------ DEC-076: who
def test_no_unit_pins_the_operator_name():
    for unit in ("orionx-postured.service", "orionx-heald.service"):
        assert "ORIONX_OPERATOR_USER" not in (UNITS / unit).read_text(), unit
    src = (ROOT / "scripts/awareness/orionx-postured").read_text()
    assert "DESKTOP_USER" not in src and "HOME_ROOT" not in src, "no import-time operator name or /home/<name> path"


def test_the_operator_is_uid_1000_by_its_current_name_and_real_home(tmp_path):
    look = _passwd("john", tmp_path / "home/john")
    assert T.operator_user(look) == "john"
    assert T.operator_home(look) == tmp_path / "home/john"
    assert T.operator_label(look) == "john (uid 1000)"
    assert 1000 in T.trusted_uids(look)
    assert T.operator_account(_no_operator) is None and T.operator_home(_no_operator) is None
    assert "no account has uid 1000" in T.operator_label(_no_operator)
    assert 1000 not in T.trusted_uids(_no_operator) or os.geteuid() == 1000


@pytest.mark.parametrize("home_name", ["john", "orionx-operator"],
                         ids=["home moved to /home/john", "usermod -m failed: home stays /home/orionx-operator"])
def test_postured_reads_the_renamed_operators_requests(tmp_path, monkeypatch, home_name):
    home = tmp_path / "home" / home_name
    _requests(home)
    (tmp_path / "home/stale-default").mkdir(parents=True)   # nothing at the old fixed path matters
    monkeypatch.setattr(T.pwd, "getpwuid", _passwd("john", home))
    monkeypatch.delenv("ORIONX_POSTURE_FILE", raising=False)
    monkeypatch.delenv("ORIONX_SENSORS_FILE", raising=False)
    cands = PD.posture_candidates(None)
    assert cands == [home / PD.POSTURE_RELPATH]
    assert PD.read_tier_report(PD.pick_posture_file(cands)) == ("1", None)
    assert PD.sensors_path() == home / PD.SENSORS_RELPATH
    assert PD.read_sensor_overrides(PD.sensors_path()) == ({"suricata": True, "zeek": True}, None)
    plan = PD.tier_plan("1", True, live_ifaces=("eth0",), overrides=PD.read_sensor_overrides(PD.sensors_path())[0])
    assert plan["suricata"] and plan["zeek"] and plan["capture_ifaces"] == ("eth0",)
    assert T.candidates(None) == [home / T.TUNING_RELPATH]


def test_a_rename_while_postured_runs_is_seen_on_the_next_poll(tmp_path, monkeypatch):
    """postured (multi-user.target) starts before the wizard (graphical.target)."""
    old, new = tmp_path / "home/orionx-operator", tmp_path / "home/john"
    _requests(old, tier="0", sensors="")
    monkeypatch.setattr(T.pwd, "getpwuid", _passwd("orionx-operator", old))
    monkeypatch.delenv("ORIONX_POSTURE_FILE", raising=False)
    assert PD.read_tier(PD.pick_posture_file(PD.posture_candidates(None))) == "0"
    old.rename(new)                                          # usermod -l john -d /home/john -m
    _requests(new, tier="1")
    monkeypatch.setattr(T.pwd, "getpwuid", _passwd("john", new))
    assert PD.read_tier(PD.pick_posture_file(PD.posture_candidates(None))) == "1"


def test_no_operator_account_holds_tier_0_and_says_why(tmp_path, monkeypatch):
    monkeypatch.setattr(T.pwd, "getpwuid", _no_operator)
    monkeypatch.delenv("ORIONX_POSTURE_FILE", raising=False)
    monkeypatch.delenv("ORIONX_SENSORS_FILE", raising=False)
    assert PD.posture_candidates(None, env={}) == []
    assert PD.sensors_path(env={}) is None and PD.read_sensor_overrides(None) == ({}, None)
    args = PD.build_parser().parse_args(["--dry-run", "--no-nebula", "--posture-file", str(tmp_path / "none"),
                                         "--eve", str(tmp_path / "eve.json"), "--canary-dir", str(tmp_path / "c")])
    d = PD.PostureDaemon(args)
    seen = []
    d.emit = lambda sev, cat, msg, source="postured", detail=None: seen.append((sev, msg))
    d._check_operator()
    d._check_operator()
    assert len(seen) == 1 and seen[0][0] == "warning" and "no account has uid 1000" in seen[0][1]


def test_heald_finds_autonomy_in_the_renamed_home_without_a_reimport(tmp_path, monkeypatch):
    monkeypatch.delenv("ORIONX_CONFIG_DIR", raising=False)
    monkeypatch.delenv("ORIONX_AUTONOMY_FILE", raising=False)
    monkeypatch.delenv("ORIONX_HEALING_CONFIG", raising=False)
    monkeypatch.setattr(HL.os, "geteuid", lambda: 0)
    monkeypatch.setenv("SUDO_USER", "someone-else")          # no longer a second answer
    monkeypatch.setattr(T.pwd, "getpwuid", _passwd("orionx-operator", tmp_path / "home/orionx-operator"))
    assert HL.autonomy_file() == tmp_path / "home/orionx-operator/.config/orionx/autonomy.json"
    monkeypatch.setattr(T.pwd, "getpwuid", _passwd("john", tmp_path / "home/john"))
    assert HL.autonomy_file() == tmp_path / "home/john/.config/orionx/autonomy.json"
    assert HL.healing_config_file() == tmp_path / "home/john/.config/orionx/healing.json"
    monkeypatch.setattr(HL.os, "geteuid", lambda: 1000)
    monkeypatch.setenv("HOME", str(tmp_path / "me"))
    assert HL.autonomy_file() == tmp_path / "me/.config/orionx/autonomy.json", "unprivileged: our own home"


def test_status_says_where_postured_reads_and_the_cockpit_names_a_mismatch(tmp_path):
    st = {"ts": 1.0, "tier": "0", "operator": {"user": "orionx-operator", "uid": 1000,
                                               "home": str(tmp_path / "home/orionx-operator")}}
    why = PDATA.reader_mismatch(st, tmp_path / "home/john")
    assert "reads requests from" in why and "home/john" in why
    assert PDATA.reader_mismatch(st, tmp_path / "home/orionx-operator") == ""
    assert PDATA.reader_mismatch({"ts": 1.0}, tmp_path) == "", "an older daemon is not evidence"
    assert "no operator account" in PDATA.reader_mismatch({"operator": {"home": "", "uid": 1000}}, tmp_path)
    v = PDATA.verdict("1", dict(st, ts=100.0), 99.0, 100.0, home=tmp_path / "home/john")
    assert v["state"] == "not-enforced" and "reads requests from" in v["text"], "said at once, not after 15 s"


# ------------------------------------------------------- DEC-077: the tile
NOW = 10_000.0


def _st(sensor=None, tier="0", refused="", ts=NOW, operator=None):
    d = {"ts": ts, "tier": tier, "sensors": {"suricata": sensor or {}, "zeek": {}, "overrides_refused": refused}}
    if operator is not None:
        d["operator"] = operator
    return d


def _view(sensor, asked=None, at=NOW - 5, **kw):
    home = kw.pop("home", None)
    req_tier = kw.pop("requested_tier", None)
    return PDATA.sensor_view("suricata", _st(sensor, **kw), NOW, {} if asked is None else {"suricata": asked},
                             at, home, req_tier)


TIER_OFF = {"source": "tier", "wanted": False, "active": False, "state": "inactive", "capture_ifaces": []}


def test_the_owners_report_start_is_never_stopped_by_you():
    # Exactly the deck: Start written locally, the daemon (reading elsewhere or
    # not yet) still reports the sensor off by Tier 0.
    v = _view(TIER_OFF, asked=True)
    assert v["word"] == "STARTING…" and v["level"] == "warn" and v["pulse"]
    assert "stopped by you" not in v["line"] and "start requested 5 s ago" in v["line"]
    assert v["busy"] == "start" and v["start"] and v["stop"], "Start shown but disabled; Stop still reachable"
    late = _view(TIER_OFF, asked=True, at=NOW - 40)
    assert late["word"] == "NOT APPLIED" and late["level"] == "error" and "40 s ago" in late["line"]
    assert not late["start"] and "journalctl -u orionx-postured" in late["line"]


def test_a_daemon_reading_another_home_is_named_at_once(tmp_path):
    v = _view(TIER_OFF, asked=True, at=NOW - 1, home=tmp_path / "home/john",
              operator={"user": "orionx-operator", "uid": 1000, "home": str(tmp_path / "home/orionx-operator")})
    assert v["word"] == "NOT APPLIED" and "home/orionx-operator" in v["line"] and "currently stopped by Tier 0" in v["line"]


def test_a_refused_request_quotes_the_daemon():
    v = _view(TIER_OFF, asked=True, refused="refused /home/john/.config/orionx/sensors: writable by group/other")
    assert v["word"] == "REFUSED" and "writable by group/other" in v["line"]


@pytest.mark.parametrize("sensor,asked,at,word,level", [
    ({"source": "manual", "wanted": True, "active": True, "state": "active", "capture_ifaces": ["eth0"]},
     True, NOW - 5, "RUNNING", "ok"),
    ({"source": "manual", "wanted": True, "active": False, "state": "activating", "capture_ifaces": ["eth0"]},
     True, NOW - 300, "STARTING…", "warn"),
    ({"source": "tier", "wanted": True, "active": False, "state": "inactive", "capture_ifaces": ["eth0"]},
     None, NOW - 10, "STARTING…", "warn"),
    ({"source": "tier", "wanted": True, "active": False, "state": "failed", "capture_ifaces": ["eth0"]},
     None, NOW - 10, "FAILED", "error"),
    ({"source": "tier", "wanted": True, "active": False, "state": "inactive", "capture_ifaces": ["eth0"]},
     None, NOW - 60, "FAILED", "error"),
    ({"source": "tier", "wanted": True, "active": False, "state": "inactive", "capture_ifaces": []},
     None, NOW - 60, "WAITING", "warn"),
    ({"source": "manual", "wanted": False, "active": True, "state": "deactivating", "capture_ifaces": ["eth0"]},
     False, NOW - 5, "STOPPING…", "warn"),
    ({"source": "manual", "wanted": False, "active": True, "state": "active", "capture_ifaces": ["eth0"]},
     False, NOW - 60, "STILL RUNNING", "error"),
    ({"source": "manual", "wanted": False, "active": False, "state": "inactive", "capture_ifaces": []},
     False, NOW - 5, "STOPPED", "off"),        # grey word on the OFF light (DEC-PHASE13-094)
    ({"source": "manual", "wanted": True, "active": True, "state": "active", "capture_ifaces": ["eth0"]},
     None, NOW - 3, "PENDING", "warn"),
], ids=["running", "activating-is-starting", "fresh-start", "failed-unit", "past-deadline",
        "no-interface-amber", "stopping", "still-running", "stopped-by-you", "follow-pending"])
def test_every_phase_has_one_word_and_colour(sensor, asked, at, word, level):
    v = _view(sensor, asked=asked, at=at, tier="1")
    assert (v["word"], v["level"]) == (word, level), v


def test_no_combination_contradicts_the_request():
    """Exhaustive over the inputs: a start the daemon has not applied is never
    'stopped by you', a stop never 'started by you', and every line comes
    from the table (no '· Follow tier returns it to' join)."""
    n = 0
    for asked, source, wanted, state, ifaces, age, refused, req_tier in itertools.product(
            (True, False, None), ("tier", "manual"), (True, False),
            ("active", "activating", "deactivating", "failed", "inactive"),
            ([], ["eth0"]), (1, 20, 100), ("", "refused x"), (None, "0", "1")):
        s = {"source": source, "wanted": wanted, "active": state == "active", "state": state, "capture_ifaces": ifaces}
        v = _view(s, asked=asked, at=NOW - age, refused=refused, requested_tier=req_tier, tier="1")
        n += 1
        assert v["phase"] in PDATA.SENSOR_PHASES and v["word"] == PDATA.SENSOR_PHASES[v["phase"]][0]
        assert "Follow tier returns" not in v["line"]
        if asked is True:
            assert "stopped by you" not in v["line"], (s, age, v)
        if asked is False:
            assert "started by you" not in v["line"], (s, age, v)
        if "by you" in v["line"]:
            assert source == "manual", (s, v)
        assert not re.search(r"\\{\\w+\\}", v["line"]), v["line"]
        assert v["busy"] == "" or v[v["busy"]], "a busy button is a shown button"
    assert n == 3 * 2 * 2 * 5 * 2 * 3 * 2 * 3


def test_request_time_is_the_newest_request(tmp_path):
    sens, post = tmp_path / "sensors", tmp_path / "threat-posture"
    post.write_text("1\n")
    os.utime(post, (100, 100))
    os.utime(tmp_path, (50, 50))
    assert PDATA.request_time(sens, post) == 100.0
    sens.write_text("zeek=on\n")
    os.utime(sens, (200, 200))
    assert PDATA.request_time(sens, post) == 200.0


def test_a_tier_request_that_moves_the_sensor_is_shown_until_applied(tmp_path):
    off = dict(TIER_OFF)
    v = PDATA.sensor_view("suricata", _st(off, tier="0"), NOW, {}, NOW - 2, requested_tier="1")
    assert v["word"] == "STARTING…" and "Tier 1 · Active Monitoring requested 2 s ago" in v["line"] and not v["busy"]
    v = PDATA.sensor_view("suricata", _st(off, tier="0"), NOW, {}, NOW - 40, requested_tier="1")
    assert v["word"] == "NOT APPLIED" and "Tier 1 · Active Monitoring requested 40 s ago" in v["line"]
    v = PDATA.sensor_view("suricata", _st(off, tier="0", operator={"user": "orionx-operator", "uid": 1000,
                                                                   "home": str(tmp_path / "old")}),
                          NOW, {}, NOW - 1, tmp_path / "john", requested_tier="1")
    assert v["word"] == "NOT APPLIED" and "your Tier 1 · Active Monitoring request is not applied" in v["line"]
    on = {"source": "tier", "wanted": True, "active": True, "state": "active", "capture_ifaces": ["eth0"]}
    v = PDATA.sensor_view("suricata", _st(on, tier="1"), NOW, {}, NOW - 2, requested_tier="0")
    assert v["word"] == "STOPPING…"
    v = PDATA.sensor_view("suricata", _st(on, tier="1"), NOW, {}, NOW - 2, requested_tier="2")
    assert v["word"] == "RUNNING", "1 -> 2 does not move this sensor"
    v = PDATA.sensor_view("suricata", _st(on, tier="1"), NOW, {}, NOW - 2, requested_tier="1")
    assert v["word"] == "RUNNING" and v["line"] == "on eth0 · by Tier 1 · Active Monitoring"


def test_a_daemon_busy_starting_an_engine_is_not_reported_as_dead():
    """QEMU 2026-11-29: a Start blocked postured's loop for 38 s and the tile
    said 'orionx-postured is not reporting'. It now publishes applying=True first."""
    busy = {"source": "manual", "wanted": True, "active": False, "state": "activating", "capture_ifaces": ["eth0"]}
    st = _st(busy, tier="1", ts=NOW - 60)
    assert PDATA.sensor_view("suricata", st, NOW, {"suricata": True}, NOW - 61)["word"] == "UNKNOWN"
    st["applying"] = True
    v = PDATA.sensor_view("suricata", st, NOW, {"suricata": True}, NOW - 61)
    assert v["word"] == "STARTING…", v
    assert PDATA.sensor_view("suricata", dict(st, ts=NOW - PDATA.APPLY_STALE_AFTER - 1), NOW,
                             {"suricata": True}, NOW - 300)["word"] == "UNKNOWN", "a hang is still a hang"
    src = (ROOT / "scripts/awareness/orionx-postured").read_text()
    assert '"applying": self._applying' in src and "self._applying = bool(actions)" in src
