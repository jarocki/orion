"""The Cockpit Network tab's words for the network picture (DEC-PHASE13-086). No GTK.

The picture is the REAL network_picture.collect() over the checked-in Zeek and
OUI fixtures (the ones tests/unit/test_network_picture.sh proves), so these
tests check what the tab says about a real picture, not about a hand-made dict.
The probe tests run the real osint_server.run_active() with the gate forced and
every transmitter replaced by one that fails the test if it is called.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from cockpit_tabs.helpers import netpic_view as N  # noqa: E402

FX = ROOT / "tests" / "fixtures"
NOW = 1790658600.0
NEIGH = """192.168.4.1 dev wlan0 lladdr 3c:37:86:aa:bb:cc router REACHABLE
192.168.4.23 dev wlan0 lladdr b8:27:eb:11:22:33 STALE
192.168.4.44 dev wlan0 lladdr 24:0a:c4:de:ad:01 REACHABLE
192.168.4.77 dev wlan0  FAILED
192.168.4.78 dev wlan0 lladdr 02:11:22:33:44:55 DELAY
fe80::be27:ebff:fe11:2233 dev wlan0 lladdr b8:27:eb:11:22:33 router STALE
"""
ADDR = json.dumps([{"ifname": "wlan0", "address": "aa:bb:cc:dd:ee:ff", "operstate": "UP",
                    "addr_info": [{"family": "inet", "local": "192.168.4.57", "prefixlen": 24}]}])


def _run(cmd, timeout=2.0):
    return NEIGH if cmd[:2] == ["ip", "neigh"] else ADDR if cmd[:3] == ["ip", "-j", "addr"] else ""


def rich() -> dict:
    return N.NP.collect(now=NOW, log_dirs=[str(FX / "zeek" / "network_picture")], run=_run,
                        oui_paths=[str(FX / "oui" / "oui.txt")])


def absent() -> dict:
    return N.NP.collect(now=NOW, log_dirs=[str(FX / "zeek" / "does-not-exist")], run=_run,
                        oui_paths=["/nonexistent"])


class Picture(unittest.TestCase):
    def test_headline_is_the_engines_own_words(self):
        p = rich()
        self.assertEqual(N.headline(p), p["summary"]["headline"] + " — " + p["summary"]["split_line"])
        self.assertTrue(N.headline(p).startswith("6 hosts · ARP table + Zeek 15 min · observed by this deck"))

    def test_glance_hosts_split_zeek_oui_engine(self):
        g = {t["name"]: t for t in N.glance(rich())}
        self.assertEqual(list(g), ["Active hosts", "Local vs internet", "Zeek", "OUI registry", "Engine"])
        self.assertEqual(g["Active hosts"]["word"], "6")
        self.assertIn("4 from the neighbour table, 2 only in Zeek conn.log (15 min)", g["Active hosts"]["line"])
        self.assertRegex(g["Local vs internet"]["word"], r"^\d+% / \d+%$")
        self.assertIn("11 connections", g["Local vs internet"]["line"])
        self.assertIn("not location", g["Local vs internet"]["line"])
        self.assertEqual((g["Zeek"]["word"], g["Zeek"]["color"]), ("OK", N.GREEN))
        self.assertTrue(g["OUI registry"]["word"].endswith("PREFIXES"))

    def test_every_sighting_class_in_page_order(self):
        s = N.sightings(rich())
        self.assertEqual([x["name"] for x in s], ["WPAD", "NetBIOS / SMB", "LLMNR", "mDNS / Bonjour", "LDAP",
                                                  "DHCP", "SSDP / UPnP", "IoT (heuristic)"])
        self.assertTrue(all(x["word"] == "PRESENT" and x["color"] == N.AMBER for x in s))
        by = {x["name"]: x for x in s}
        self.assertIn("from 192.168.4.23", by["WPAD"]["line"])
        self.assertIn("wpad.lan", by["WPAD"]["line"])
        self.assertIn("server(s): 192.168.4.1", by["DHCP"]["line"])
        self.assertIn("[heuristic]", by["IoT (heuristic)"]["line"])
        self.assertEqual(N.sighting_count(rich()), "8 present")

    def test_neighbours_carry_vendor_and_say_why_when_none(self):
        line, rows = N.neighbours(rich())
        by = {r[0]: r for r in rows}
        self.assertEqual(by["192.168.4.1"][2], "NETGEAR")
        self.assertIn("router flag", by["192.168.4.1"][5])
        self.assertIn("randomised", by["192.168.4.78"][2])
        self.assertNotIn("192.168.4.77", by)
        self.assertIn("live", line)
        self.assertEqual(len(rows[0]), len(N.ARP_COLUMNS))

    def test_without_zeek_rows_are_unknown_never_zero(self):
        p = absent()
        s = N.sightings(p)
        self.assertTrue(all(x["word"] == "UNKNOWN" for x in s if x["name"] != "IoT (heuristic)"))
        self.assertTrue(all("needs Zeek" in x["line"] for x in s if x["word"] == "UNKNOWN"))
        g = {t["name"]: t for t in N.glance(p)}
        self.assertEqual(g["Local vs internet"]["word"], "UNKNOWN")
        self.assertIn("not shown as 0/0", g["Local vs internet"]["line"])
        self.assertEqual(g["OUI registry"]["word"], "NONE")
        (level, text), = N.banners(p)
        self.assertEqual(level, "warn")
        self.assertIn(N.NP.INSTALL_ZEEK, text)
        self.assertIn("Shown as unknown, not as zero", text)


class ZeekSensorState(unittest.TestCase):
    """#222: the two Network-tab states QA found wrong on a booted v3.2.0."""

    def setUp(self):
        import tempfile  # noqa: PLC0415
        (ROOT / "tmp").mkdir(exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(dir=str(ROOT / "tmp")))
        self.saved = (N.NP.POSTURE_STATUS, N.NP.ZEEK_BINS)
        zb = self.tmp / "zeek"
        zb.write_text("#!/bin/sh\n")
        zb.chmod(0o755)
        N.NP.ZEEK_BINS = (zb,)
        N.NP.POSTURE_STATUS = self.tmp / "posture-status.json"

    def tearDown(self):
        import shutil  # noqa: PLC0415
        N.NP.POSTURE_STATUS, N.NP.ZEEK_BINS = self.saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _status(self, state):
        N.NP.POSTURE_STATUS.write_text(json.dumps({"sensors": {"zeek": {"state": state,
                                                                       "active": state == "active"}}}))

    def test_tier1_running_with_an_empty_log_dir_is_starting_not_install(self):
        self._status("active")
        logdir = self.tmp / "current"          # Zeek made its directory, no log yet
        logdir.mkdir()
        p = N.NP.collect(now=NOW, log_dirs=[str(logdir)], run=_run, oui_paths=["/nonexistent"])
        self.assertEqual(p["zeek"]["state"], "starting")
        (level, text), = N.banners(p)
        self.assertNotIn("install", text)
        self.assertNotIn("raise the posture", text)
        self.assertIn("wait for its first logs", text)

    def test_tier1_running_but_binary_not_found_is_still_starting(self):
        self._status("active")
        N.NP.ZEEK_BINS = (self.tmp / "no-such-zeek",)
        logdir = self.tmp / "current"
        logdir.mkdir()
        p = N.NP.collect(now=NOW, log_dirs=[str(logdir)], run=_run, oui_paths=["/nonexistent"])
        self.assertEqual(p["zeek"]["state"], "starting")
        self.assertNotIn("install", " ".join(t for _l, t in N.banners(p)))

    def test_tier0_after_stop_leftover_logs_say_not_running(self):
        self._status("inactive")
        p = N.NP.collect(now=NOW, log_dirs=[str(FX / "zeek" / "network_picture")], run=_run,
                         oui_paths=[str(FX / "oui" / "oui.txt")])
        self.assertEqual(p["zeek"]["state"], "not running")
        self.assertTrue(p["split"]["available"])          # the leftover history is still read
        g = {t["name"]: t for t in N.glance(p)}
        self.assertEqual(g["Zeek"]["word"], "NOT RUNNING")
        self.assertNotEqual(g["Zeek"]["color"], N.GREEN)
        self.assertNotIn("reading conn.log", g["Zeek"]["line"])
        (level, text), = N.banners(p)
        self.assertIn("Zeek is not running", text)
        self.assertIn("logs it left", text)
        self.assertNotIn("neighbour table and OUI only", text)

    def test_no_status_file_leaves_live_logs_ok(self):
        p = N.NP.collect(now=NOW, log_dirs=[str(FX / "zeek" / "network_picture")], run=_run,
                         oui_paths=[str(FX / "oui" / "oui.txt")])
        self.assertEqual(p["zeek"]["state"], "ok")      # unknown is not "stopped"
        self._status("active")
        p = N.NP.collect(now=NOW, log_dirs=[str(FX / "zeek" / "network_picture")], run=_run,
                         oui_paths=[str(FX / "oui" / "oui.txt")])
        self.assertEqual(p["zeek"]["state"], "ok")


class Probes(unittest.TestCase):
    def setUp(self):
        import osint_server as S  # noqa: PLC0415  (netpic_view put scripts/osint on the path)
        self.S, self.GP = S, N.GP
        self.saved = {k: getattr(self.GP, k) for k in ("dns_query_system", "dns_query_direct", "captive_check",
                                                       "tcp_connect", "ssdp_discover")}
        self.saved_gate = S.current_outbound

        def boom(*_a, **_k):
            raise AssertionError("a transmitter ran")
        for k in self.saved:
            setattr(self.GP, k, boom)

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(self.GP, k, v)
        self.S.current_outbound = self.saved_gate

    def test_tier2_refuses_the_upstream_probe_and_sends_nothing(self):
        self.S.current_outbound = lambda: self.S.outbound_verdict(
            self.S.read_posture('{"tier": "2", "label": "Tier 2 · Deception"}'), {"default_route": True})
        e = N.run_probe("outbound", server=lambda: self.S)
        self.assertEqual(e["state"], "refused")
        card = N.probe_card(N.GP.describe()[1], e)
        kinds = [k for k, _t in card["lines"]]
        self.assertEqual(kinds[0], "error")
        self.assertIn("Tier 2 · Deception", card["lines"][0][1])
        self.assertTrue(any(t.startswith("What was not sent:") for _k, t in card["lines"]))
        self.assertEqual(card["button"], "Run again")
        text, colour = N.gate_line(self.S.current_outbound())
        self.assertIn("REFUSED", text)
        self.assertEqual(colour, N.RED)

    def test_unknown_posture_fails_closed(self):
        self.S.current_outbound = lambda: self.S.outbound_verdict(self.S.read_posture(None), {"default_route": True})
        self.assertEqual(N.run_probe("outbound", server=lambda: self.S)["state"], "refused")

    def test_gateway_runs_the_real_dispatch_and_says_what_it_sent(self):
        self.GP.ssdp_discover = lambda *a, **k: []
        e = N.run_probe("gateway", server=lambda: self.S)
        card = N.probe_card(N.GP.describe()[0], e)
        text = " | ".join(t for _k, t in card["lines"])
        self.assertIn("did not answer", text)
        self.assertIn("Sent (", text)
        self.assertIn("M-SEARCH", text)

    def test_idle_cards_name_the_gate_and_what_a_press_sends(self):
        gw, ob = (N.probe_card(i, None) for i in N.GP.describe())
        self.assertEqual((gw["button"], ob["button"]), ("Ask the gateway", "Probe upstream"))
        self.assertEqual(gw["lines"], [])
        self.assertIn("Pressing sends:", ob["sends"])
        self.assertIn("outbound_verdict", ob["sends"])

    def test_collect_reads_the_gate_and_never_probes(self):
        d = N.collect(picture=lambda window: absent(), gate=lambda: {"allowed": True, "headline": "Link present via wlan0"})
        self.assertEqual([a["state"] for a in d["picture"]["active"]], ["idle", "idle"])
        self.assertEqual(N.gate_line(d["gate"]), ("posture gate now: allowed — Link present via wlan0", N.GREEN))

    def test_a_gate_that_cannot_be_read_is_a_refusal(self):
        def broken():
            raise RuntimeError("no osint_server here")
        v = N.gate_now(server=broken)
        self.assertFalse(v["allowed"])
        self.assertIn("could not be read", v["headline"])



class Surfaces(unittest.TestCase):
    def test_this_network_tile_opens_the_page_not_the_launcher(self):
        from cockpit_tabs.helpers import tools_data as T  # noqa: PLC0415
        self.assertEqual(T.launch_argv({"id": "network", "kind": "page", "launch": "/network/"}),
                         ("detached", ["orionx-osint", "--page", "network"]))

    def test_a_shipped_zeek_is_listed_only_under_sensors(self):
        from cockpit_tabs.helpers import optional_view as V  # noqa: PLC0415
        shipped = {"id": "zeek", "state": "active", "can_uninstall": False}
        absent_zeek = {"id": "zeek", "state": "not_installed", "can_install": True}
        ours = {"id": "zeek", "state": "installed", "can_uninstall": True}
        self.assertFalse(V.listed(shipped))
        self.assertTrue(V.listed(absent_zeek))      # the only Install button the Cockpit has for it
        self.assertTrue(V.listed(ours))
        st = V.listed_status({"tools": [shipped, {"id": "geoip", "state": "installed"}], "summary": {"active": 1}})
        self.assertEqual([t["id"] for t in st["tools"]], ["geoip"])
        self.assertEqual(V.summary_line(st), "1 optional · 1 ready")


if __name__ == "__main__":
    unittest.main()


class QaRound1(unittest.TestCase):
    """QA on the v3.2.0 candidate: the Network tab and the network page (now Vantage)."""

    def test_open_the_page_carries_the_window(self):
        sys.path.insert(0, str(ROOT / "scripts" / "osint"))
        import osint_server as S  # noqa: PLC0415
        self.assertTrue(S.page_url(8765, "network", 3600).endswith("/network/?window=3600"))
        self.assertTrue(S.page_url(8765, "network").endswith("/network/"))
        self.assertTrue(S.page_url(8765, "pewpew", 3600).endswith("/pewpew/"), "only the network page takes it")
        src = (ROOT / "scripts/cockpit_tabs/sections/net_picture.py").read_text()
        self.assertIn('"--network-window", str(int(self.window))', src)
        js = (ROOT / "iso/config/includes.chroot/opt/orionx/osint/network/network.js").read_text()
        self.assertIn('URLSearchParams(window.location.search).get("window")', js)

    def test_installed_zeek_that_is_not_running_is_not_absent(self):
        pic = {"zeek": {"state": "not running", "installed": "/opt/zeek/bin/zeek", "reason": "x"},
               "degraded": ["split"], "bounded": {}}
        level, text = N.banners(pic)[0]
        self.assertEqual(level, "info")
        self.assertIn("Tier 1", text)
        self.assertNotIn("orionx-optional install", text)


class Vantage232(unittest.TestCase):
    """#232 / DEC-PHASE13-218: the page is Vantage; the upstream card reads as rows."""

    OUTBOUND = {"id": "outbound", "state": "ok", "generated": NOW, "result": {
        "dns": {"verdict": "filtered", "rows": [
            {"name": "example.com", "system": ["93.184.215.14"], "system_verdict": "ok",
             "direct": ["2606:2800:21f:cb07:6820:80da:af6b:8b2c"], "direct_verdict": "ok"},
            {"name": "blocked.example", "system": [], "system_verdict": "blocked",
             "direct": ["192.0.2.7"], "direct_verdict": "ok"}],
            "nxdomain": {"name": "nx.example", "verdict": "honest"}},
        "ports": {"verdict": "some blocked", "rows": [
            {"port": 443, "host": "example.com", "service": "https", "result": "open"},
            {"port": 25, "host": "smtp.example", "service": "smtp", "result": "blocked"}]},
        "errors": [], "sent": "4 DNS queries, 2 TCP connects", "elapsed_ms": 12}}

    def test_each_blocked_or_filtered_item_is_its_own_label_value_row(self):
        card = N.probe_card(N.GP.describe()[1], self.OUTBOUND)
        kv = [N.split_kv(t) for k, t in card["lines"] if k == "kv"]
        self.assertIn(("blocked.example · system resolver", "— (blocked)"), kv)
        self.assertIn(("blocked.example · direct", "192.0.2.7 (ok)"), kv)
        self.assertIn(("25 smtp.example (smtp)", "blocked"), kv)
        self.assertIn(("443 example.com (https)", "open"), kv)
        # no run-together line: no kv value carries a second item after "; "
        self.assertFalse([v for _l, v in kv if "; " in v], kv)

    def test_split_kv_keeps_an_ipv6_value_whole(self):
        self.assertEqual(N.split_kv("example.com · direct: 2606:2800::1 (ok)"),
                         ("example.com · direct", "2606:2800::1 (ok)"))
        self.assertEqual(N.split_kv("no separator"), ("", "no separator"))

    def test_one_name_everywhere(self):
        osint = ROOT / "iso/config/includes.chroot/opt/orionx/osint"
        src = (ROOT / "scripts/cockpit_tabs/sections/net_picture.py").read_text()
        self.assertIn('PAGE_BUTTON = "Open Vantage"', src)
        self.assertNotIn('Gtk.Button(label="Open the page")', src)  # the rationale may quote it
        page = (osint / "network/index.html").read_text()
        self.assertIn("&middot; Vantage</h1>", page)
        self.assertIn("Network Terrain &amp; Activity Explorer", page)
        links = json.loads((osint / "links.json").read_text())
        names = {e["id"]: e["name"] for e in links["local"]}
        self.assertEqual(names.get("network"), "Vantage")
        self.assertNotIn("pewpew", names, "one Workbench tile: the Attack Map is Vantage's Activity")
