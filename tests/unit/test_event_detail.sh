#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# test_event_detail.sh — structured event detail + Cockpit drill-down
# (DEC-PHASE12-029)
#
# The bus carried only a flat message string, so the Cockpit could say "port
# scan from 192.168.4.77" and nothing more. Drill-down needs the evidence to
# exist on the bus first.
#
# The constraint that shapes everything here: appends to the O_APPEND bus are
# atomic only below PIPE_BUF (4096 on Linux), and there are many concurrent
# emitters. A fat detail payload would let two of them interleave and corrupt
# the record exactly when it matters most. So the tests below care as much
# about what detail must NOT do as what it must.
# ---------------------------------------------------------------------------
set -uo pipefail
export PYTHONDONTWRITEBYTECODE=1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$(dirname "$SCRIPT_DIR")")"
GREEN='\033[0;32m'; RED='\033[0;31m'; NC='\033[0m'
PASS=0; FAIL=0
pass() { PASS=$((PASS+1)); printf "  ${GREEN}PASS${NC}: %s\n" "$1"; }
fail() { FAIL=$((FAIL+1)); printf "  ${RED}FAIL${NC}: %s — %s\n" "$1" "${2:-}"; }
section() { printf "\n[%s]\n" "$1"; }

section "Bus schema: detail is bounded and never corrupts the log"
if python3 - "$REPO_ROOT" <<'PY'
import sys, json, tempfile, pathlib
from importlib.machinery import SourceFileLoader
root = pathlib.Path(sys.argv[1])
ok = True
def ck(c, label):
    global ok
    print(("  ok   " if c else "  BAD  ") + label); ok = ok and bool(c)

rl = SourceFileLoader("rain_lib", str(root/"scripts/rain/rain_lib.py")).load_module()
td = pathlib.Path(tempfile.mkdtemp(dir=str(root/"tmp")))
rl.EVENT_LOG = td/"events.jsonl"; rl.DETAIL_DIR = td/"details"
sys.path.insert(0, str(root/"tests/unit"))
from broker_fixture import BrokerFixture
fixture = BrokerFixture(td, rl); fixture.__enter__()

# Backward compatibility is non-negotiable: every existing emitter calls the
# 4-arg form and every existing consumer reads these six keys.
rl.emit_event("notice", "cli", "general", "Hello World")
e = json.loads(rl.EVENT_LOG.read_text().splitlines()[0])
ck(sorted(e) == ["category","iso","message","severity","source","ts"],
   f"no-detail event keeps the original six keys -> {sorted(e)}")

rl.emit_event("critical","firewall","scan","port scan",
              detail={"src_ip":"192.168.4.77","signature":"ET SCAN Nmap","sid":2009582})
e2 = json.loads(rl.EVENT_LOG.read_text().splitlines()[1])
ck(e2["detail"]["src_ip"] == "192.168.4.77", "small detail rides inline")
ck(bool(e2.get("id")), "detail-bearing event gets an id for sidecar correlation")

# The load-bearing test: a huge payload must not break line atomicity.
big = "de:ad:be:ef " * 8000
rl.emit_event("critical","zeek","alert","suspicious payload",
              detail={"src_ip":"10.0.0.9","packet_hex":big,"signature":"X"})
line = rl.EVENT_LOG.read_text().splitlines()[2]
size = len(line.encode()) + 1
ck(size < 4096, f"96KB payload still yields an atomically-appendable line ({size} bytes)")
e3 = json.loads(line)
ck("_full" in e3["detail"], "oversized detail spills to a sidecar reference")
full = json.loads(pathlib.Path(e3["detail"]["_full"]).read_text())
ck(len(full["packet_hex"]) == len(big), "sidecar preserves the payload in full")
ck(e3["detail"]["packet_hex"].endswith("…"),
   "inline value is visibly truncated, not silently cut")
ck(e3["detail"]["src_ip"] == "10.0.0.9", "small fields survive alongside a spilled one")

# Many oversized keys at once must still fit.
rl.emit_event("critical","zeek","alert","many blobs",
              detail={f"blob{i}": "x"*9000 for i in range(12)})
line4 = rl.EVENT_LOG.read_text().splitlines()[3]
ck(len(line4.encode())+1 < 4096, f"twelve oversized keys still fit ({len(line4.encode())+1} bytes)")

# A non-dict detail must not explode.
try:
    rl.emit_event("notice","cli","general","bad detail", detail="not-a-dict")
    ck(True, "non-dict detail is ignored rather than raising")
except Exception as exc:
    ck(False, f"non-dict detail raised {exc!r}")
fixture.__exit__(None, None, None)
sys.exit(0 if ok else 1)
PY
then pass "bus schema assertions"; else fail "bus schema assertions" "see above"; fi

section "orionx-event --detail"
if python3 - "$REPO_ROOT" <<'PY'
import sys, json, tempfile, pathlib
from importlib.machinery import SourceFileLoader
root = pathlib.Path(sys.argv[1]); ok = True
def ck(c, label):
    global ok
    print(("  ok   " if c else "  BAD  ") + label); ok = ok and bool(c)
rl = SourceFileLoader("rain_lib", str(root/"scripts/rain/rain_lib.py")).load_module()
td = pathlib.Path(tempfile.mkdtemp(dir=str(root/"tmp")))
rl.EVENT_LOG = td/"events.jsonl"; rl.DETAIL_DIR = td/"details"
sys.path.insert(0, str(root/"tests/unit"))
from broker_fixture import BrokerFixture
fixture = BrokerFixture(td, rl); fixture.__enter__()
sys.modules["rain_lib"] = rl
cli = SourceFileLoader("orionx_event", str(root/"scripts/rain/orionx-event")).load_module()

ck(cli.main(["--severity","critical","--source","firewall","--category","scan",
             "--detail",'{"src_ip":"1.2.3.4","signature":"S"}',"scan"]) == 0,
   "valid --detail accepted")
e = json.loads(rl.EVENT_LOG.read_text().splitlines()[0])
ck(e["detail"]["src_ip"] == "1.2.3.4", "detail round-trips through the CLI")
ck(cli.main(["--detail","{not json","x"]) == 2, "malformed JSON rejected with exit 2")
ck(cli.main(["--detail",'["a"]',"x"]) == 2, "JSON array rejected (must be an object)")
ck(cli.main(["plain"]) == 0, "omitting --detail still works")
ck("detail" not in json.loads(rl.EVENT_LOG.read_text().splitlines()[1]),
   "event without --detail carries no detail key")
fixture.__exit__(None, None, None)
sys.exit(0 if ok else 1)
PY
then pass "CLI assertions"; else fail "CLI assertions" "see above"; fi

section "Producers publish evidence"
if python3 - "$REPO_ROOT" <<'PY'
import sys, pathlib
from importlib.machinery import SourceFileLoader
root = pathlib.Path(sys.argv[1]); ok = True
def ck(c, label):
    global ok
    print(("  ok   " if c else "  BAD  ") + label); ok = ok and bool(c)
sw = SourceFileLoader("sw", str(root/"scripts/rain/orionx-scanwatch")).load_module()
t = sw.ScanTracker()
alert = None
for i in range(40):
    a = t.observe(1000.0 + i/4.3, "192.168.4.77", 20+i, "tcp")
    if a: alert = a
ck(alert is not None, "scan alert produced")
d = sw.build_detail(alert)
for k in ("src_ip","distinct_ports","protocols","detector","evidence","triggering_rule"):
    ck(k in d, f"scan detail carries {k}")
ck(d["src_ip"] == "192.168.4.77", "detail names the actual source IP")
ck("ORIONX-DROP" in d["triggering_rule"], "detail names the nftables rule that produced the evidence")
ck(isinstance(d.get("ports_seen"), list) and d["ports_seen"], "detail lists the ports observed")
ck(len(d["ports_seen"]) <= 64, "port list is bounded")
# #128: attribution is set here, at the producer, and only when a profile matches.
ck("tool" not in d and d.get("scan_order") == "sequential",
   f"a 20..59 walk records scan_order=sequential and names no tool ({d.get('scan_order')}, {d.get('tool')})")
ck("ports_order" not in d, "the raw probe order stays in the alert; the detail carries one port list")
sys.path.insert(0, str(root/"scripts/rain"))
import tool_fingerprint as T
sd = T.attribute({"engine": "suricata", "src_ip": "10.0.0.9", "signature": "ET SCAN Nmap Scripting Engine"})
ck((sd.get("tool"), sd.get("tool_conf")) == ("nmap", "high"), "Suricata detail gets tool + tool_conf from the shared helper")
sys.exit(0 if ok else 1)
PY
then pass "producer evidence assertions"; else fail "producer evidence assertions" "see above"; fi

section "Cockpit: actions readers + drill-down wiring"
if python3 - "$REPO_ROOT" <<'PY'
import sys, pathlib, json, tempfile
from importlib.machinery import SourceFileLoader
root = pathlib.Path(sys.argv[1]); ok = True
def ck(c, label):
    global ok
    print(("  ok   " if c else "  BAD  ") + label); ok = ok and bool(c)
cl = SourceFileLoader("cl", str(root/"scripts/cockpit/cockpit_lib.py")).load_module()

# parse_event must carry detail through untruncated.
ev = cl.parse_event(json.dumps({"ts":1.0,"severity":"critical","source":"firewall",
                                "category":"scan","message":"m","id":"abc",
                                "detail":{"src_ip":"10.0.0.9","signature":"S"}}))
ck(ev["detail"]["src_ip"] == "10.0.0.9", "parse_event carries structured detail")
long = "x" * 500
ev2 = cl.parse_event(json.dumps({"ts":1.0,"severity":"warning","source":"s","category":"c","message":long}))
ck(len(ev2["message"]) == 500, f"parse_event keeps the message whole for the drill-down ({len(ev2['message'])} chars; was clipped to 160)")
ck_src = (root/"scripts/cockpit/orionx-cockpit").read_text()
ck('ev["message"][:96]' not in ck_src, "drill-down no longer clips the message to 96 chars")
ck("L.drill_rows(ev" in ck_src, "drill-down rows come from cockpit_lib.drill_rows (wrapped, never cut; tested in test_cockpit_honesty)")
ck(cl.parse_event(json.dumps({"ts":1.0,"message":"m"}))["detail"] == {},
   "event without detail parses to an empty dict, not None")
ck(cl.parse_event('{"detail":"not-a-dict","ts":1}')["detail"] == {},
   "non-dict detail is coerced away rather than crashing the stream")

# DEC-PHASE12-065: healing state comes ONLY from heald's snapshot
# (/run/orionx/healing-status.json, the A2 contract schema). The chain is
# root:0600 and the Cockpit must not replay it.
td = pathlib.Path(tempfile.mkdtemp(dir=str(root/"tmp")))
NOW = 1_000_000.0
ck(not hasattr(cl, "HEAL_CHAIN") and "chain.jsonl" not in (root/"scripts/cockpit/cockpit_lib.py").read_text(),
   "no direct chain reader remains (single authority)")
snap = td/"healing-status.json"
snap.write_text(json.dumps({
    "ts": NOW - 4, "chain_ok": True, "error": None,
    "in_force": [{"id": "def456", "action": "block_ip", "target": "10.0.0.5",
                  "applied_ts": NOW - 60, "expires_ts": NOW + 540},
                 {"id": "abc123", "action": "kill_process", "target": "4242",
                  "applied_ts": NOW - 30, "expires_ts": None}],
    "pending": [{"id": "p1", "action": "isolate_node", "target": "wlan0", "proposed_ts": NOW - 5}]}))
h = cl.healing_actions(snap, now=NOW)
ck(h["readable"] is True and h["chain_ok"] is True, "fresh snapshot is readable")
ck([r["id"] for r in h["active"]] == ["abc123", "def456"],
   f"IN FORCE shows applied actions, newest first ({[r['id'] for r in h['active']]}) — was always empty (P1-1)")
ck(h["active"][1]["expires_ts"] == NOW + 540 and h["active"][0]["expires_ts"] is None, "expiry carried")
ck([r["id"] for r in h["pending"]] == ["p1"] and h["pending"][0]["action"] == "isolate_node", "pending carried")

# 'nothing pending' vs 'could not look': every failure is readable=False + a reason.
for label, setup, frag in [
    ("missing snapshot", lambda p: None, "not publishing"),
    ("stale snapshot (>30 s)", lambda p: p.write_text(json.dumps({"ts": NOW - 31, "in_force": [], "pending": []})), "31 s old"),
    ("corrupt snapshot", lambda p: p.write_text("{not json"), "not valid JSON"),
    ("snapshot without ts", lambda p: p.write_text(json.dumps({"in_force": []})), "no timestamp"),
    ("heald reports an error", lambda p: p.write_text(json.dumps({"ts": NOW, "error": "chain unreadable", "in_force": [], "pending": []})), "chain unreadable"),
]:
    p = td/(label.replace(" ", "_") + ".json"); setup(p)
    r = cl.healing_actions(p, now=NOW)
    ck(r["readable"] is False and r["pending"] == [] and r["active"] == [] and frag in r["reason"],
       f"{label} -> state unknown ({r['reason']})")
ok_s = td/"edge.json"; ok_s.write_text(json.dumps({"ts": NOW - 30, "in_force": [], "pending": [{"id": ""}, "junk"]}))
r = cl.healing_actions(ok_s, now=NOW)
ck(r["readable"] is True and r["pending"] == [], "30 s exactly is still fresh; malformed records dropped")

# EventTail: a line read mid-write is completed on the next poll (DEC-PHASE12-066).
bus = td/"events.jsonl"; bus.write_text("")
t = cl.EventTail(bus, backfill=0); t.poll()
line = json.dumps({"ts": 1.0, "severity": "critical", "source": "s", "category": "ids", "message": "half"})
with bus.open("a") as fh: fh.write(line[:20])
ck(t.poll() == [], "partial line not yet emitted")
with bus.open("a") as fh: fh.write(line[20:] + "\n")
got = t.poll()
ck(len(got) == 1 and got[0]["message"] == "half", f"partial line completed and delivered ({len(got)} event)")
mk = lambda m: json.dumps({"ts": 2.0, "severity": "warning", "source": "s", "category": "ids", "message": m,
                           "auth": "hmac-sha256:abcd"}) + "\n"
# Rotation: the old file is renamed away and a new one appears with events
# already in it — those must be delivered, not skipped as "backfill".
bus.rename(bus.with_name("events.jsonl.1")); bus.write_text(mk("r1") + mk("r2"))
got = [e["message"] for e in t.poll()]
ck(got == ["r1", "r2"], f"rotated bus read from the top ({got})")
# Deletion: nothing to read, no crash; recreation: read from the top.
bus.unlink()
ck(t.poll() == [], "deleted bus -> no events, no exception")
bus.write_text(mk("d1"))
ck([e["message"] for e in t.poll()] == ["d1"], "recreated bus is picked up")
# Truncation in place.
with bus.open("a") as fh: fh.write(mk("x") * 5)
t.poll()
bus.write_text(mk("t1"))
ck([e["message"] for e in t.poll()] == ["t1"], "truncated bus re-read from the top")
ck(cl.parse_event(mk("a"))["message"] == "a", "events carrying the producers' auth HMAC field parse unchanged")
NOWE = 3_000_000.0
e2 = td/"err.json"; e2.write_text(json.dumps({"ts": NOWE, "chain_ok": None, "error": "chain does not verify at line 42", "in_force": [], "pending": []}))
r = cl.healing_actions(e2, now=NOWE)
e3 = td/"warn.json"; e3.write_text(json.dumps({"ts": NOWE, "chain_ok": True, "error": "bus events cannot be verified: key missing", "in_force": [{"id": "x1", "action": "block_ip", "target": "10.0.0.9", "applied_ts": NOWE - 5, "expires_ts": None}], "pending": []}))
r3 = cl.healing_actions(e3, now=NOWE)
ck(r3["readable"] is True and len(r3["active"]) == 1 and "key missing" in r3.get("warning", ""), f"chain verified + heald warning -> actions shown, warning carried (QA round 2 P3-1) ({r3.get('reason')})")
ck(r["readable"] is False and "line 42" in r["reason"] and r["chain_ok"] is None, f"chain_ok null + error -> state unknown with heald's reason ({r['reason']})")

ok_, msg = cl.approve_action("")
ck(ok_ is False and "no action" in msg, "approving nothing is refused")
ok2, msg2 = cl.approve_action("deadbeef")
ck(ok2 is False and ("not found" in msg2 or "orionx-heal" in msg2),
   "failed approval names the command to run by hand, never silently 'succeeds'")
# #286 / DEC-PHASE13-225: the Cockpit asks sudo for the allowlisted command.
seen = []
ok3, msg3 = cl.approve_action("73f7f1cd4e44", run=lambda a: (seen.append(a), (0, "confirmed"))[1])
ck(ok3 is True and seen == [["confirm", "73f7f1cd4e44"]], f"approve runs confirm ID through the privileged runner ({seen})")
ok4, msg4 = cl.approve_action("73f7f1cd4e44", run=lambda a: (1, "sudo: a password is required"))
ck(ok4 is False and "password" in msg4 and "sudo orionx-heal confirm 73f7f1cd4e44" in msg4, f"sudo refusal is reported with the manual command ({msg4})")
ok5, msg5 = cl.approve_action("73f7; rm -rf /", run=lambda a: (0, ""))
ck(ok5 is False and "not an action id" in msg5, "a non-hex id never reaches sudo")
import inspect
ck('["sudo", "-n", HEAL_BIN' in inspect.getsource(cl._sudo_heal) and cl.HEAL_BIN == "/usr/bin/orionx-heal",
   "the runner is `sudo -n /usr/bin/orionx-heal`, matching the sudoers allowlist path")
sud = (root/"scripts/security/orionx-operator.sudoers.in").read_text()
ck("/usr/bin/orionx-heal ^confirm [0-9a-f]*$" in sud, "sudoers still allowlists exactly that confirm form")
# sudo -n refuses unless that form is passwordless: it must sit in the alias
# granted NOPASSWD, and nothing may demand a terminal.
_alias = sud.split("Cmnd_Alias ORIONX_OPERATOR_NOPASSWD", 1)[-1].split("\n\n", 1)[0]
ck("/usr/bin/orionx-heal ^confirm [0-9a-f]*$" in _alias
   and "@OPERATOR@ ALL=(root) NOPASSWD: ORIONX_OPERATOR_NOPASSWD" in sud
   and "requiretty" not in sud,
   "the confirm form is passwordless (NOPASSWD alias, no requiretty), so sudo -n can run it")

src = (root/"scripts/cockpit/orionx-cockpit").read_text()
for frag, label in [("_drill_overlay","drill-down overlay implemented"),
                    ("_actions_panel","actions panel implemented"),
                    ("_approve_selected","approve handler implemented"),
                    ("APPROVE\\u2026","APPROVE… button rendered (F4: it asks first)"),
                    ("Gtk.MessageDialog","approval is confirmed in a dialog (DEC-PHASE13-093)"),
                    ("L.approve_if_pending(aid)","the captured id is re-checked before confirming"),
                    ("button-press-event","click handling wired"),
                    ("_approve_rect","button hit-region tracked for clicks")]:
    ck(frag in src, label)
ck(src.count("self.drill") >= 3, "drill state actually used, not just declared")
sys.exit(0 if ok else 1)
PY
then pass "cockpit assertions"; else fail "cockpit assertions" "see above"; fi

section "logquery reads what the broker writes (#127, DEC-PHASE13-039)"
# Producer-to-consumer contract: the broker budgets the line and spills the
# rest to a sidecar; logquery must recover the full detail from THAT file,
# by the broker's own naming, with no second copy of the format logic.
if python3 - "$REPO_ROOT" <<'PY'
import sys, json, tempfile, pathlib
from importlib.machinery import SourceFileLoader
root = pathlib.Path(sys.argv[1]); ok = True
def ck(c, label):
    global ok
    print(("  ok   " if c else "  BAD  ") + label); ok = ok and bool(c)
rl = SourceFileLoader("rain_lib", str(root/"scripts/rain/rain_lib.py")).load_module()
td = pathlib.Path(tempfile.mkdtemp(dir=str(root/"tmp")))
rl.EVENT_LOG = td/"events.jsonl"; rl.DETAIL_DIR = td/"details"
sys.path.insert(0, str(root/"tests/unit")); sys.path.insert(0, str(root/"scripts/logquery"))
from broker_fixture import BrokerFixture
import logquery_sources as S
S.DETAIL_DIR = rl.DETAIL_DIR
fixture = BrokerFixture(td, rl); fixture.__enter__()
long_sig = "ET TROJAN " + "payload-" * 120          # > 512 chars: the value is truncated inline
rl.emit_event("critical", "suricata", "ids", "alert",
              detail={"engine": "suricata", "src_ip": "10.0.0.9", "dest_port": 445,
                      "proto": "tcp", "sid": 2031234, "signature": long_sig,
                      "technique": "T1021 Remote Services", "packet_hex": "ab" * 6000})
line = rl.EVENT_LOG.read_text().splitlines()[0]
raw = json.loads(line)
ck("_full" in raw["detail"] and raw["detail"]["signature"].endswith("…"),
   "the broker truncated the signature inline and wrote a sidecar")
stats = S.new_parse_stats()
rec = S.parse_json_line(line, stats)
ck(rec["signature"] == long_sig, f"logquery recovered the full {len(long_sig)}-char signature from the sidecar")
ck(rec["ip"] == "10.0.0.9" and rec["port"] == 445 and rec["sid"] == 2031234
   and rec["detector"] == "suricata" and rec["technique"].startswith("T1021") and rec["tier"] == 3,
   f"ip/port/sid/detector/technique/tier flattened ({rec['ip']}:{rec['port']} sid {rec['sid']} tier {rec['tier']})")
ck(stats["sidecar_read"] == 1 and stats["sidecar_unreadable"] == 0, "the sidecar read is counted")
ck(pathlib.Path(raw["detail"]["_full"]).name == raw["id"] + ".json",
   "the broker names the sidecar <id>.json — the rule logquery enforces")
fixture.__exit__(None, None, None)
sys.exit(0 if ok else 1)
PY
then pass "broker -> logquery sidecar round trip"; else fail "broker -> logquery sidecar round trip" "see above"; fi

section "Category vocabulary is a single authority (DEC-PHASE12-040)"
if python3 - "$REPO_ROOT" <<'PYV'
import sys, pathlib, time
from importlib.machinery import SourceFileLoader
root = pathlib.Path(sys.argv[1]); ok = True
def ck(c, label):
    global ok
    print(("  ok   " if c else "  BAD  ") + label); ok = ok and bool(c)
rl = SourceFileLoader("rain_lib", str(root/"scripts/rain/rain_lib.py")).load_module()
cl = SourceFileLoader("cl", str(root/"scripts/cockpit/cockpit_lib.py")).load_module()
now = time.time()

# The drift invariant. Two copies of this policy in two files is exactly how
# the gauge and the emitters came to disagree.
ck(set(cl.SELF_STATUS_CATEGORIES) == set(rl.STATUS_CATEGORIES),
   "cockpit's exclusion set matches rain_lib's STATUS_CATEGORIES exactly")
ck(not (set(rl.THREAT_CATEGORIES) & set(rl.STATUS_CATEGORIES)),
   "no category is both a threat and self-status")

# Every category a shipped emitter uses must be declared; an unlisted one
# silently counts as a THREAT and moves the gauge.
for cat in ("heal", "capture", "intel", "health", "posture", "tooling", "ids", "scan"):
    ck(cat in rl.CATEGORIES, "'" + cat + "' is in the declared vocabulary")

for cat in rl.STATUS_CATEGORIES:
    p = cl.pressure([{"ts": now, "severity": "critical", "category": cat}], now)
    ck(p == 0.0, "status category '" + cat + "' contributes 0 to threat pressure")
for cat in ("ids", "scan"):
    p = cl.pressure([{"ts": now, "severity": "critical", "category": cat}], now)
    ck(p > 0, "threat category '" + cat + "' still counts")

# The regression the audit found: the engine narrating its own response must
# not amplify the intrusion that triggered it.
alert = [{"ts": now, "severity": "critical", "category": "ids"}]
narrated = alert + [{"ts": now, "severity": "critical", "category": "heal"}]
ck(cl.pressure(alert, now) == cl.pressure(narrated, now),
   "healing narrating its own action does not inflate the intrusion's pressure")

# Fail OPEN on the unknown: losing a detection is worse than an odd label.
ck(rl.is_threat_category("some-new-detector") is True,
   "unknown category counts as threat (a new detector is not silently ignored)")
ck(rl.is_threat_category("health") is False, "a known status category does not")
sys.exit(0 if ok else 1)
PYV
then pass "category vocabulary assertions"; else fail "category vocabulary assertions" "see above"; fi

printf "\n===========================================\n"
printf "  Results: ${GREEN}%s passed${NC}, ${RED}%s failed${NC}\n" "$PASS" "$FAIL"
printf "===========================================\n"
[[ $FAIL -gt 0 ]] && exit 1
exit 0
