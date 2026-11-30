"""Threat-posture questions and the off-deck caution (DEC-PHASE13-097/098). No GTK."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "osint"))
from control_center.helpers import posture_data as P  # noqa: E402


class TierConfirm(unittest.TestCase):
    def test_tier1_asks_nothing(self):
        self.assertEqual(P.tier_confirm("1", ["wlan0"]), "")

    def test_tier2_names_the_interfaces_and_the_workbench(self):
        q = P.tier_confirm("2", ["eth0", "wlan0"])
        self.assertTrue(q.startswith("Switch to Tier 2 · Deception?"), q)
        self.assertIn("Decoys will answer anyone on eth0 and wlan0", q)
        self.assertIn("Workbench off-deck links turn off", q)
        self.assertIn("eth0, wg0 and wlan0", P.tier_confirm("2", ["eth0", "wg0", "wlan0"]))

    def test_tier2_with_no_interface_does_not_pretend(self):
        self.assertIn("every network this deck joins", P.tier_confirm("2", []))

    def test_tier0_says_detection_stops(self):
        q = P.tier_confirm("0", ["wlan0"])
        self.assertIn("Suricata and Zeek stop; nothing detects intrusions", q)

    def test_no_decision_ids_or_issue_numbers_on_screen(self):
        for t in P.TIER_LABEL:
            self.assertNotRegex(P.tier_confirm(t, ["eth0"]), r"DEC-|#\d")

    def test_workbench_clause_matches_the_workbench_gate(self):
        # The "links turn off" claim is true only for the tiers osint_server blocks.
        import osint_server
        for t in P.TIER_LABEL:
            self.assertEqual("off-deck links turn off" in P.TIER_CONFIRM.get(t, ""),
                             t in osint_server.OUTBOUND_BLOCKED_TIERS, t)


class UpIfaces(unittest.TestCase):
    def test_reads_operstate_and_skips_loopback_and_down(self):
        with tempfile.TemporaryDirectory() as td:
            for name, state in (("lo", "unknown"), ("eth0", "down"), ("wlan0", "up"), ("wg0", "unknown")):
                (Path(td) / name).mkdir()
                (Path(td) / name / "operstate").write_text(state + "\n")
            self.assertEqual(P.up_ifaces(Path(td)), ["wg0", "wlan0"])
        self.assertEqual(P.up_ifaces(Path("/nonexistent/net")), [])


class OffDeckCaution(unittest.TestCase):
    def test_follows_the_workbench_gate(self):
        import osint_server
        self.assertEqual(P.offdeck_caution(osint_server.read_posture('{"tier": "2"}')), "Tier 2 · Deception")
        self.assertEqual(P.offdeck_caution(osint_server.read_posture('{"tier": "1"}')), "")
        # Unknown posture: the Workbench fails closed on links; an explicit install is not nagged.
        self.assertEqual(P.offdeck_caution(osint_server.read_posture(None)), "")
        self.assertEqual(P.offdeck_caution({}), "")

    def test_reader_uses_the_status_file(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "posture-status.json"
            f.write_text('{"tier": "2", "label": "Tier 2"}')
            self.assertEqual(P.offdeck_caution(P.read_offdeck_posture(f)), "Tier 2 · Deception")
            self.assertEqual(P.offdeck_caution(P.read_offdeck_posture(Path(td) / "missing")), "")


if __name__ == "__main__":
    unittest.main()
