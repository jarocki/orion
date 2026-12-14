"""UI/UX review of the Cockpit (2026-11-29): F1-F4, F9-F13, F16, F20. Pure; no GTK.

The behaviour with a live widget tree (clicks, keys, the dialog, the header at
1280 px) is proven in tests/unit/cockpit_gtk_checks.py; this file proves the
logic those surfaces draw from. DEC-PHASE13-090..095.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import time
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/cockpit"))
sys.path.insert(0, str(ROOT / "scripts"))
import cockpit_lib as L  # noqa: E402
from cockpit_tabs.helpers import posture_data as PD  # noqa: E402

_POSTURED: list = []


def postured():
    if not _POSTURED:
        _POSTURED.append(SourceFileLoader("postured_uxr", str(ROOT / "scripts/awareness/orionx-postured")).load_module())
    return _POSTURED[0]


def ev(i, sev="warning", cat="ids", src="suricata", msg=None, ts=None, **detail):
    return {"ts": 1000.0 + i if ts is None else ts, "severity": sev, "source": src, "category": cat,
            "message": msg or f"probe {i}", "id": f"e{i}", "detail": detail}


def lum(rgb) -> float:
    def ch(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg, bg) -> float:
    a, b = sorted((lum(fg), lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


PANEL = (0.04, 0.05, 0.07)   # the LIVE panel fill (orionx-cockpit _panel)


class F1Selection(unittest.TestCase):
    """The selected event is an event: new events never move it (DEC-PHASE13-090)."""

    def setUp(self):
        self.tail = L.EventTail(path=Path("/nonexistent/bus.jsonl"))
        for i in range(6):
            self.tail.push(ev(i))
        self.v = L.StreamView()
        self.v.visible = 20
        self.rows = self.v.rows(self.tail.events, self.tail.seq)      # one live frame

    def test_selection_survives_new_events_and_the_list_freezes(self):
        self.assertTrue(self.v.select_row(2))
        self.assertEqual(self.v.selected()["ev"]["id"], "e3")
        for i in range(6, 11):
            self.tail.push(ev(i))
        rows = self.v.rows(self.tail.events, self.tail.seq)
        self.assertEqual(self.v.selected()["ev"]["id"], "e3")
        self.assertEqual([r["ev"]["id"] for r in rows], [r["ev"]["id"] for r in self.rows])
        self.assertEqual(L.stream_title(self.v, self.tail.seq)[1], "PAUSED · 5 new — Home resumes")

    def test_detail_and_scroll_pause_too_and_home_resumes(self):
        self.v.select_row(0)
        self.v.drill = True
        self.v.sel_key = None
        self.assertTrue(self.v.paused())
        self.v.drill = False
        self.v.scroll = 1
        self.assertTrue(self.v.paused())
        self.tail.push(ev(50))
        self.v.resume()
        rows = self.v.rows(self.tail.events, self.tail.seq)
        self.assertFalse(self.v.paused())
        self.assertEqual(rows[0]["ev"]["id"], "e50")
        self.assertEqual(L.stream_title(self.v, self.tail.seq)[1], "")

    def test_up_down_move_by_event_and_keep_it_on_screen(self):
        self.v.visible = 2
        self.v.move(+1)
        self.assertEqual(self.v.selected()["ev"]["id"], "e5")
        self.v.move(+1)
        self.v.move(+1)
        self.assertEqual(self.v.selected()["ev"]["id"], "e3")
        self.assertEqual(self.v.scroll, 1)        # row 2 of 6 with 2 visible
        self.v.move(-1)
        self.assertEqual(self.v.selected()["ev"]["id"], "e4")

    def test_a_selection_the_filter_hides_is_dropped_not_moved(self):
        self.tail.push(ev(60, cat="health", src="deck", msg="Deck CPU AMBER"))
        self.v.rows(self.tail.events, self.tail.seq)
        self.v.select_row(0)
        self.assertTrue(self.v.selected()["sys"])
        self.v.toggle_threats_only()
        self.v.rows(self.tail.events, self.tail.seq)
        self.assertIsNone(self.v.selected())

    def test_event_key_is_the_id_or_the_whole_event(self):
        self.assertEqual(L.event_key(ev(1)), ("id", "e1"))
        anon = dict(ev(1), id="")
        self.assertEqual(L.event_key(anon), ("ev", 1001.0, "suricata", "ids", "probe 1"))


class F2SelfStatus(unittest.TestCase):
    """Only a threat flashes the deck; the operator's own actions do not (DEC-PHASE13-091)."""

    def test_flash_kind(self):
        self.assertEqual(L.flash_kind(ev(1, sev="critical", cat="deception")), "flash")
        self.assertEqual(L.flash_kind(ev(1, sev="warning", cat="ids")), "flash")
        for cat in ("health", "posture", "service", "heal"):
            self.assertEqual(L.flash_kind(ev(1, sev="warning", cat=cat)), "pulse", cat)
        self.assertEqual(L.flash_kind(ev(1, sev="critical", origin="self")), "pulse")
        self.assertEqual(L.flash_kind(ev(1, sev="notice", cat="ids")), "")

    def _execute(self, info):
        emitted = []
        field = SimpleNamespace(arm=lambda cb: info, disarm=lambda: None, canary_dir=Path("/run/orionx/canary"))
        fake = SimpleNamespace(deception=field, emit=lambda *a, **k: emitted.append(a), _on_decoy_hit=None,
                               dry_run=True)
        postured().PostureDaemon.execute(fake, [("deception", "arm"), ("deception", "disarm")], "2")
        return emitted

    def test_postured_publishes_arming_and_disarming_as_posture(self):
        emitted = self._execute({"ports": [23, 2222], "canaries": ["a"], "firewall_open": False})
        self.assertEqual([(s, c) for s, c, _m in emitted],
                         [("warning", "posture"), ("warning", "posture"), ("notice", "posture")])
        self.assertIn("ARMED", emitted[0][2])
        self.assertIn("firewall opening FAILED", emitted[1][2])
        self.assertIn("disarmed", emitted[2][2])
        bus = [ev(i, sev=s, cat=c, msg=m, ts=time.time()) for i, (s, c, m) in enumerate(emitted)]
        self.assertEqual(L.pressure(bus, time.time()), 0.0)              # not threat pressure
        self.assertTrue(all(L.flash_kind(e) != "flash" for e in bus))    # and no red flash

    def test_decoy_hits_stay_deception(self):
        emitted = []
        fake = SimpleNamespace(decoy_hits=SimpleNamespace(observe=lambda port, peer, t: 1),
                               emit=lambda *a, **k: emitted.append(a))
        postured().PostureDaemon._on_decoy_hit(fake, 23, "203.0.113.9")
        self.assertEqual(emitted[0][:2], ("critical", "deception"))
        self.assertIn("deception", __import__("rain_lib").THREAT_CATEGORIES)


sys.path.insert(0, str(ROOT / "scripts/rain"))


class F3Verdict(unittest.TestCase):
    """UNDER ATTACK > BLIND > DEGRADED > ACTION NEEDED > WATCH > BUSY > NOMINAL (DEC-PHASE13-092)."""

    calm = {"mem": {"pct": 40.0, "level": "ok"}}

    def v(self, pressure=5.0, levels=None, sources=None, tasks=None, delta=None, **health):
        return L.deck_verdict(pressure, self.calm if levels is None else levels, sources or {}, tasks or [], delta,
                              health=health)

    def test_every_level_in_order(self):
        self.assertEqual(self.v()[:2], ("NOMINAL", ""))
        self.assertEqual(self.v(tasks=[{"name": "install zeek"}])[:2], ("BUSY", "installing zeek"))
        self.assertEqual(self.v(30)[:2], ("WATCH", "threat 30"))
        self.assertEqual(self.v(30, approvals=1), ("ACTION NEEDED", "1 approval waiting · threat 30", L.AMBER))
        a = self.v(approvals=2)
        self.assertEqual(a, ("ACTION NEEDED", "2 approvals waiting", L.AMBER))
        d = self.v(approvals=1, degraded=["firewall down"])
        self.assertEqual(d, ("DEGRADED", "firewall down · 1 approval waiting", L.RED))
        b = self.v(blind="IDS has no rules", degraded=["zeek failed"], approvals=1)
        self.assertEqual(b, ("BLIND", "IDS has no rules · zeek failed · 1 approval waiting", L.RED))
        u = self.v(72, blind="IDS has no rules")
        self.assertEqual(u[0], "UNDER ATTACK")
        self.assertNotIn("BLIND", L.VERDICT_HOT)

    def test_first_paint_reads_instead_of_alarming(self):
        # #222: before the first status probe, BLIND/DEGRADED would be about
        # a deck nobody has read yet; an attack (from the bus) still wins.
        r = self.v(reading=True, blind="orionx-postured is not reporting", degraded=["firewall down"])
        self.assertEqual(r, ("READING…", "first status read in progress", L.DIM))
        self.assertNotIn("READING…", L.VERDICT_HOT)
        self.assertEqual(self.v(72, reading=True)[0], "UNDER ATTACK")
        self.assertEqual(self.v(reading=False, degraded=["firewall down"])[0], "DEGRADED")
        self.assertEqual(L.deck_health({}, {}, False, dict.fromkeys(("FIREWALL", "NEBULA"), L.READING), {})["degraded"], [])

    def test_stalled_probe_is_unknown_but_never_hides_an_attack(self):
        # #222 + security review: a first probe that never returns reads
        # UNKNOWN (amber), but it is ranked, so UNDER ATTACK still wins.
        u = self.v(probe_stalled_s=60.0, blind="orionx-postured is not reporting")
        self.assertEqual(u, ("UNKNOWN", "status probe has not returned in 60 s", L.AMBER))
        self.assertEqual(self.v(72, probe_stalled_s=60.0)[0], "UNDER ATTACK")
        self.assertEqual(self.v(probe_stalled_s=0, degraded=["firewall down"])[0], "DEGRADED")

    def test_cpu_amber_during_a_task_is_busy(self):
        cpu = {"cpu": {"pct": 91.0, "level": "amber"}}
        self.assertEqual(self.v(levels=cpu, tasks=[{"name": "install clamav"}])[:2], ("BUSY", "cpu 91% · installing clamav"))
        self.assertEqual(self.v(levels=cpu)[:2], ("WATCH", "cpu 91%"))
        two = [{"name": "install clamav"}, {"name": "remove geoip"}]
        self.assertEqual(self.v(levels=cpu, tasks=two)[1], "cpu 91% · installing clamav +1 more")

    def test_deck_health_inputs(self):
        st = {"applying": False, "sensors": {
            "suricata": {"wanted": True, "state": "active", "capture_ifaces": ["e0"]},
            "zeek": {"wanted": True, "state": "failed", "capture_ifaces": ["e0"]},
            "waiting": {"wanted": True, "state": "inactive", "capture_ifaces": []},       # no interface: WAITING, fine
            "starting": {"wanted": True, "state": "activating", "capture_ifaces": ["e0"]},
            "off": {"wanted": False, "state": "inactive", "capture_ifaces": ["e0"]},
            "overrides_refused": ""}}
        self.assertEqual(L.sensor_gaps(st, True), ["zeek failed"])
        self.assertEqual(L.sensor_gaps(st, False), [])                  # a stale status says nothing
        self.assertEqual(L.sensor_gaps(dict(st, applying=True), True), [])
        h = L.deck_health({"state": "blind", "why": "IDS has no rules"}, st, True, {"FIREWALL": False},
                          {"readable": True, "chain_ok": False, "pending": [{"id": "p1"}]})
        self.assertEqual(h, {"blind": "IDS has no rules", "approvals": 1,
                             "degraded": ["zeek failed", "firewall down", "healing audit chain does not verify"],
                             "off_by_hand": []})
        self.assertEqual(L.deck_health({"state": "pending", "why": ""}, {}, False, {"FIREWALL": None}, {}),
                         {"blind": "", "degraded": [], "approvals": 0, "off_by_hand": []})

    def test_a_sensor_stopped_by_hand_shows_in_the_header(self):
        # #222: QA stopped Zeek by hand at Tier 1; the header still read
        # NOMINAL and TIER 1 · ACTIVE. A hand stop is amber, never red/BLIND.
        st = {"tier": "1", "ts": 1.0, "ids_expected": True, "ids_active": True, "rules_usable": True,
              "sensors": {"suricata": {"source": "tier", "wanted": True, "state": "active", "capture_ifaces": ["e0"]},
                          "zeek": {"source": "manual", "wanted": False, "state": "inactive", "capture_ifaces": []}}}
        self.assertEqual(L.sensors_off_by_hand(st), ["zeek"])
        self.assertEqual(L.posture_badge("1", st), ("TIER 1 · ACTIVE  · ZEEK OFF", "pending"))
        h = L.deck_health(L.posture_header("1", st, True), st, True, {"FIREWALL": True}, {})
        self.assertEqual((h["blind"], h["degraded"], h["off_by_hand"]), ("", [], ["zeek stopped by hand"]))
        self.assertEqual(self.v(**h), ("WATCH", "zeek stopped by hand", L.AMBER))
        # At Tier 0 nothing runs, and a sensor the tier stopped is not "by hand".
        self.assertEqual(L.sensors_off_by_hand(dict(st, tier="0")), [])
        tier_off = {"tier": "1", "sensors": {"zeek": {"source": "tier", "wanted": False}}}
        self.assertEqual(L.sensors_off_by_hand(tier_off), [])

    def test_badge_checks_deception_at_tier_2(self):
        ok = {"ids_expected": True, "ids_active": True, "rules_usable": True}
        self.assertEqual(L.posture_badge("2", dict(ok, deception_armed=True)), ("TIER 2 · DECEPTION", "ok"))
        self.assertEqual(L.posture_badge("2", dict(ok, deception_armed=False))[1], "warn")
        self.assertEqual(L.posture_badge("1", dict(ok, deception_armed=False)), ("TIER 1 · ACTIVE", "ok"))

    def test_header_shows_the_enforced_tier(self):
        now = 10_000.0
        t0 = {"ts": now, "tier": "0"}
        # QEMU 2026-11-29: the request file said 1, the daemon enforced 0.
        for waited, state, colour_state in ((2, "pending", "pending"), (60, "not-enforced", "warn")):
            rv = PD.verdict("1", t0, now - waited, now)
            self.assertEqual(rv["state"], state)
            h = L.posture_header("1", t0, PD.is_fresh(t0, now), rv["state"])
            self.assertEqual((h["label"], h["state"], h["enforced"]), ("TIER 0 · PASSIVE → 1 requested", colour_state, "0"))
        self.assertEqual(h["why"], "Tier 1 requested, not enforced")
        stale = L.posture_header("1", dict(t0, ts=now - 600), PD.is_fresh(dict(t0, ts=now - 600), now))
        self.assertEqual((stale["label"], stale["state"], stale["enforced"]), ("TIER 1 · ACTIVE  ⚠ UNENFORCED", "warn", ""))
        self.assertEqual(L.posture_header("0", {}, False)["state"], "ok")
        blind = L.posture_header("1", {"ts": now, "tier": "1", "ids_expected": True, "rules_usable": False}, True)
        self.assertEqual((blind["state"], blind["why"]), ("blind", "IDS has no rules"))


class F4Approve(unittest.TestCase):
    """Approve asks in plain words and re-checks the captured id (DEC-PHASE13-093)."""

    vit = {"gateway": "10.0.2.2", "primary_ipv4": "10.0.2.15",
           "interfaces": [{"iface": "enp0s1", "ipv4": ["10.0.2.15/24"]}, {"iface": "wg0", "ipv4": ["10.0.99.2/24"]}]}

    def test_prompt(self):
        p = L.approve_prompt({"id": "p1", "action": "block_ip", "target": "10.0.2.2"}, self.vit, 3600.0)
        self.assertEqual(p["title"], "Approve: block all traffic from 10.0.2.2 for 1 h?")
        self.assertEqual(len(p["warnings"]), 1)
        self.assertIn("default gateway", p["warnings"][0])
        self.assertEqual(p["tooltip"], "block_ip → 10.0.2.2  ·  id p1")
        own = L.approve_prompt({"id": "p2", "action": "block_ip", "target": "10.0.99.2"}, self.vit, 1800.0)
        self.assertEqual(own["warnings"], ["⚠ 10.0.99.2 is this deck's own address."])
        self.assertTrue(own["title"].endswith("for 30 min?"))
        keys = L.approve_prompt({"id": "p3", "action": "rotate_mesh_keys", "target": ""}, self.vit, 0.0)
        self.assertEqual(keys["title"], "Approve: rotate this deck's mesh keys with no automatic revert?")
        self.assertIn("does not revert on its own", keys["body"])
        unk = L.approve_prompt({"id": "p4", "action": "block_ip", "target": "203.0.113.9"}, {}, None)
        self.assertEqual((unk["title"], unk["warnings"]), ("Approve: block all traffic from 203.0.113.9?", []))

    def test_ttl_comes_from_healing_lib(self):
        sys.path.insert(0, str(ROOT / "scripts/healing"))
        import healing_lib  # noqa: PLC0415
        self.assertEqual(L.action_ttl("block_ip"), healing_lib.ttl_for("block_ip", healing_lib.load_config()))

    def test_approve_only_what_is_still_pending(self):
        called = []

        def approve(aid):
            called.append(aid)
            return True, f"approved {aid}"
        snap = {"readable": True, "pending": [{"id": "p2"}]}
        self.assertEqual(L.approve_if_pending("p2", read=lambda: snap, approve=approve), (True, "approved p2"))
        ok, msg = L.approve_if_pending("p1", read=lambda: snap, approve=approve)
        self.assertFalse(ok)
        self.assertIn("p1 is no longer pending", msg)
        ok, msg = L.approve_if_pending("p2", read=lambda: {"readable": False, "reason": "heald down"}, approve=approve)
        self.assertFalse(ok)
        self.assertIn("heald down", msg)
        self.assertEqual(called, ["p2"])

    def test_reads_heald_snapshot_by_default(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "healing-status.json")
            f.write_text(json.dumps({"ts": time.time(), "chain_ok": True, "pending": [], "in_force": []}))
            saved, L.HEAL_STATUS = L.HEAL_STATUS, f
            try:
                ok, msg = L.approve_if_pending("p9", approve=lambda aid: (True, "should not run"))
            finally:
                L.HEAL_STATUS = saved
        self.assertFalse(ok)
        self.assertIn("no longer pending", msg)


class F9F10Palette(unittest.TestCase):
    def test_hex_is_the_palette_and_rgb_derives_from_it(self):
        for name, h in L.HEX.items():
            self.assertRegex(h, r"^#[0-9a-f]{6}$")
            self.assertEqual("#" + "".join(f"{round(c * 255):02x}" for c in L.RGB[name]), h)
        self.assertEqual((L.GREEN, L.AMBER, L.RED, L.DIM, L.CYAN, L.EMBER),
                         tuple(L.RGB[k] for k in ("green", "amber", "red", "dim", "cyan", "ember")))

    def test_state_words(self):
        self.assertEqual(L.state_look("service", "stopped"), ("STOPPED", "dim"))
        self.assertEqual(L.state_look("service", "not_joined"), ("NOT JOINED", "dim"))
        self.assertEqual(L.state_look("install", "installing", n=3, m=5), ("INSTALLING 3/5", "amber"))
        self.assertEqual(L.state_look("service", "no-such"), ("UNKNOWN", "amber"))
        self.assertEqual(L.led_colour("dim"), "off")
        self.assertEqual(L.led_colour("red"), "red")
        self.assertEqual([L.led_state("NEBULA", v) for v in (True, "stopped", None, False)],
                         ["running", "stopped", "unknown", "failed"])
        self.assertEqual([L.led_state("FIREWALL", False), L.led_state("MESH", "not_joined")], ["down", "not_joined"])
        # #222: before the first probe, nothing is claimed.
        self.assertEqual({L.led_state(n, L.READING) for n in ("NEBULA", "FIREWALL", "MESH", "R.A.I.N.")}, {"reading"})
        self.assertEqual(L.state_look("service", "reading"), ("reading…", "dim"))

    def test_off_is_an_led_never_a_word(self):
        self.assertLess(contrast(L.OFF, PANEL), 3.0)
        self.assertGreater(contrast(L.DIM, PANEL), 4.5)
        for kind in L.STATE_WORDS.values():
            self.assertNotIn("off", {c for _w, c in kind.values()})

    def test_mesh_never_joined_is_grey(self):
        self.assertEqual(L.mesh_state("active", True), "running")
        self.assertEqual(L.mesh_state("down", False), "not_joined")
        self.assertEqual(L.mesh_state("no-snapshot", False), "not_joined")
        self.assertEqual(L.mesh_state("no-snapshot", True), "unknown")
        self.assertEqual(L.mesh_state("stale", True), "unknown")

    def test_autonomy_off_is_not_amber(self):
        rows = L.actions_pane({"readable": True, "pending": [], "active": [], "proposed": [],
                               "autonomy": {"block_ip": "off"}}, None, 0.0)
        off = [r for r in rows if r["text"].startswith("autonomy is OFF")]
        self.assertEqual(off[0]["tone"], "dim")

    def test_one_source_for_the_tier_words(self):
        self.assertIs(PD.TIER_LABEL, L.TIER_LABEL)
        self.assertEqual(postured().TIER_LABEL, L.TIER_LABEL)       # root's literal copy, held equal here
        self.assertEqual(L.POSTURE_LABEL, {"0": "TIER 0 · PASSIVE", "1": "TIER 1 · ACTIVE", "2": "TIER 2 · DECEPTION"})


class F11Header(unittest.TestCase):
    m = staticmethod(lambda t: 7.0 * len(t))

    def test_the_hostname_is_cut_before_the_address(self):
        self.assertEqual(L.fit_host_ip("orionx-deck", "10.0.2.15", 500, self.m), "orionx-deck · 10.0.2.15")
        s = L.fit_host_ip("orionx-deck-site-bravo", "192.168.4.159", 170, self.m)
        self.assertTrue(s.endswith(" · 192.168.4.159") and s.startswith("orionx") and "…" in s, s)
        self.assertLessEqual(self.m(s), 170)
        self.assertEqual(L.fit_host_ip("orionx-deck", "192.168.4.159", 100, self.m), "192.168.4.159")   # no room for a host
        self.assertEqual(L.fit_host_ip("orionx-deck", "192.168.4.159", 80, self.m), "192.168.4.…")
        self.assertEqual(L.fit_host_ip("", "10.0.2.15", 500, self.m), "10.0.2.15")
        self.assertEqual(L.VERDICT_MIN_W, 300.0)


class F12Contrast(unittest.TestCase):
    def test_the_oldest_row_keeps_5_to_1(self):
        oldest = L.fade_for(10_000)
        self.assertEqual(oldest, L.FADE_FLOOR)
        self.assertGreaterEqual(contrast(tuple(c * oldest for c in L.DIM), PANEL), 4.5)
        self.assertLess(contrast(tuple(c * 0.6 for c in L.DIM), PANEL), 3.0)       # the old floor
        self.assertLess(L.fade_for(10_000, L.DOT_FADE_FLOOR), L.fade_for(10_000))   # the dot carries age
        self.assertGreater(L.fade_for(60), L.fade_for(300))


class F13Stream(unittest.TestCase):
    def test_repeats_fold_within_15_minutes(self):
        z = [ev(i, sev="notice", cat="health", src="zeek", msg="Zeek ingest ACTIVE", ts=1000.0 + i * 60) for i in range(4)]
        rows = L.stream_rows(z + [ev(9, ts=1300.0)])
        self.assertEqual([(r["ev"]["id"], r["count"], r["sys"]) for r in rows], [("e9", 1, False), ("e3", 4, True)])
        self.assertEqual(rows[1]["oldest_ts"], 1000.0)
        far = [ev(1, msg="same", ts=0.0), ev(2, msg="same", ts=1000.0)]
        self.assertEqual([r["count"] for r in L.stream_rows(far)], [1, 1])
        esc = [ev(1, sev="warning", msg="same", ts=0.0), ev(2, sev="critical", msg="same", ts=10.0)]
        self.assertEqual(len(L.stream_rows(esc)), 2)            # an escalation is its own row

    def test_threats_only_and_the_title(self):
        evs = [ev(1), ev(2, cat="health", msg="h"), ev(3, cat="posture", msg="p")]
        self.assertEqual([r["ev"]["id"] for r in L.stream_rows(evs, threats_only=True)], ["e1"])
        v = L.StreamView()
        v.rows(evs, 3)
        self.assertEqual(L.stream_title(v, 3), ("3 events · 2 SYS (f: threats only)", ""))
        v.toggle_threats_only()
        self.assertEqual(L.stream_title(v, 3)[0], "threats only · 2 self-status hidden (f: show all)")


class F16F20Keys(unittest.TestCase):
    def test_actions_pane_is_not_a_map_button(self):
        self.assertEqual(L.ATTACK_MAP_PANELS, ("gauge",))

    def test_tab_count_and_the_user_guide(self):
        app = (ROOT / "scripts/cockpit_tabs/app.py").read_text()
        sections = re.search(r"^SECTIONS = \[(.*?)^\]", app, re.S | re.M).group(1)
        n_tabs = 1 + len(re.findall(r"^\s+\(\"", sections, re.M))
        self.assertEqual(n_tabs, 7)
        keys = dict(L.shortcuts(n_tabs))
        self.assertIn(f"Alt+1 … Alt+{n_tabs}", keys)
        guide = (ROOT / "docs/User_Guide.md").read_text()
        table = guide[guide.index("# Orion Cockpit (all"):]
        table = table[:table.index("\n\n")]
        self.assertNotIn("Alt+8", table)
        for k in keys:
            first = k.split()[0]
            self.assertIn(first, table, f"the User Guide's Cockpit key table lacks {k!r}")


if __name__ == "__main__":
    unittest.main()
