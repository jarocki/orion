#!/usr/bin/env bash
# Alert tuning (DEC-PHASE12-050) and SELF origin (DEC-PHASE12-051): pure library,
# CLI round-trip in a scratch HOME, postured wiring, Cockpit wiring.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PASS=0; FAIL=0
pass() { echo "  PASS: $1"; PASS=$((PASS+1)); }
fail() { echo "  FAIL: $1"; echo "        $2"; FAIL=$((FAIL+1)); }
TMP="$(mktemp -d "$ROOT/tmp/tuning-test.XXXXXX")"; trap 'rm -rf "$TMP"' EXIT

echo "[tuning_lib: pure]"
if python3 - "$ROOT/scripts/awareness" "$TMP" <<'PY'
import sys, json, os, time, pathlib
sys.path.insert(0, sys.argv[1]); import tuning_lib as T
tmp = pathlib.Path(sys.argv[2])
def ck(c, m):
    print(("  ok   " if c else "  FAIL ") + m)
    if not c: raise SystemExit(1)
now = 1_000_000.0
ck(T.load_rules("") == [] and T.load_rules("{not json") == [] and T.load_rules('{"rules":[{"engine":"suricata","mode":"tune"}]}') == [],
   "missing/corrupt/unspecific tuning -> no rules (a broken file silences nothing)")
r1 = T.make_rule("suricata", "squelch", sid=2210000, src_ip="192.168.4.57", signature="ET POLICY archive.ph", now=now)
r2 = T.make_rule("suricata", "tune", sid=2000001, now=now)
r3 = T.make_rule("zeek", "squelch", note="Scan::Port_Scan", ttl=60, now=now)
ck(r1["expires"] == now + 3600 and r2["expires"] is None and r3["expires"] == now + 60, "squelch expires (default 1h), tune never")
rules = [r1, r2, r3]
ck(T.suppressed_by(rules, "suricata", 2210000, None, "192.168.4.57", now)["id"] == r1["id"], "sid+src rule matches that source")
ck(T.suppressed_by(rules, "suricata", 2210000, None, "10.0.0.9", now) is None, "sid+src rule does NOT match another source")
ck(T.suppressed_by(rules, "suricata", 2000001, None, "10.0.0.9", now) is not None, "sid-only rule matches any source")
ck(T.suppressed_by(rules, "zeek", None, "Scan::Port_Scan", "1.2.3.4", now) is not None, "zeek note rule matches")
ck(T.suppressed_by(rules, "zeek", None, "Scan::Port_Scan", "1.2.3.4", now + 61) is None, "squelch expires on time")
ck(T.suppressed_by(rules, "suricata", 2000001, None, None, now + 10**9) is not None, "tune is still in force far later")
ck(T.suppressed_by(rules, "zeek", 2000001, None, None, now) is None, "a suricata sid rule never silences zeek")
txt = T.suricata_threshold_text(rules, now)
ck("suppress gen_id 1, sig_id 2210000, track by_src, ip 192.168.4.57" in txt, "derived threshold: sid+src -> track by_src")
ck("suppress gen_id 1, sig_id 2000001" in txt and "Scan::Port_Scan" not in txt, "derived threshold: sid-only rule; zeek rules have no representation")
ck("GENERATED" in txt.splitlines()[0], "derived file announces itself as generated")
ck(T.suricata_threshold_text(rules, now + 3601).count("suppress") == 1, "derived text drops the expired squelch -> reload is triggered")
# persistence detection
root = tmp / "persistence"
ck(T.persistence_present(root)[0] is False, "no /run/live/persistence -> not persistent")
root.mkdir(); ck(T.persistence_present(root)[0] is False, "empty persistence dir -> not persistent (nothing mounted)")
(root / "sdb3").mkdir(); (root / "sdb3" / "persistence.conf").write_text("/ union\n")
ok, where = T.persistence_present(root); ck(ok and where.endswith("sdb3"), f"mounted-looking child -> persistent at {where}")
ck("NO" in T.survives_reboot_line(False, "x") and "YES" in T.survives_reboot_line(True, "/run/live/persistence/sdb3"), "survives-reboot line is explicit")
# file round trip + TuningState refresh/derived-change signalling
f = tmp / "home" / "op" / ".config" / "orionx" / "tuning.json"
T.write_rules(f, rules); ck(oct(f.stat().st_mode & 0o777) == "0o600", "tuning.json written 0600")
st = T.TuningState(str(f))
ck(st.refresh(now) is True and len(st.rules) == 3, "first refresh loads rules and reports derived change")
ck(st.refresh(now) is False, "unchanged file -> no derived change")
ck(st.refresh(now + 3601) is True, "an expiry alone changes the derived text (reload needed)")
ck(st.suppressed_by("suricata", 2000001, None, None, now) is not None, "TuningState answers the match question")
ck(st.status(now)["rules"] == 3 and "persistent" in st.status(now), "status reports counts + persistence")
ck(T.pick_file([tmp / "nope", f]) == f, "pick_file ignores missing candidates")
PY
then pass "tuning_lib pure semantics"; else fail "tuning_lib assertions" "see output above"; fi

echo "[orionx-tune CLI round trip in a scratch HOME]"
export HOME="$TMP/home2"; mkdir -p "$HOME"; unset ORIONX_TUNING_FILE
TUNE="$ROOT/scripts/awareness/orionx-tune"
OUT="$(PATH="$TMP/nobin:$PATH" python3 "$TUNE" squelch --sid 2210000 --src 192.168.4.57 --signature "ET POLICY archive.ph" --ttl 1800 2>&1)"
if grep -q "squelched: sid 2210000" <<<"$OUT" && grep -qE "survives reboot: (YES|NO)" <<<"$OUT"; then pass "squelch writes a rule and states reboot survival"; else fail "squelch output" "$OUT"; fi
[[ -f "$HOME/.config/orionx/tuning.json" ]] && pass "rule file at ~/.config/orionx/tuning.json" || fail "rule file" "missing"
OUT2="$(python3 "$TUNE" tune --note Scan::Port_Scan 2>&1)"; grep -q "tuned off (kept): Zeek note Scan::Port_Scan" <<<"$OUT2" && pass "tune by Zeek note" || fail "tune output" "$OUT2"
ID="$(python3 "$TUNE" list | awk 'NR==1{print $1}')"
python3 "$TUNE" list | grep -q "active" && pass "list shows active rules" || fail "list" "$(python3 "$TUNE" list)"
python3 "$TUNE" remove "$ID" | grep -q "removed $ID" && pass "remove by id" || fail "remove" "id=$ID"
[[ "$(python3 "$TUNE" list | grep -c .)" -eq 1 ]] && pass "one rule remains after remove" || fail "remove count" "$(python3 "$TUNE" list)"
python3 "$TUNE" status | grep -q "survives reboot" && pass "status states persistence" || fail "status" "$(python3 "$TUNE" status)"
OUTR="$(python3 "$TUNE" squelch 2>&1 || true)"; grep -q "needs a Suricata sid or a Zeek note" <<<"$OUTR" && pass "refuses an unspecific rule" || fail "unspecific rule refused" "$OUTR"
python3 "$TUNE" squelch --sid 1 --ttl 1 >/dev/null; sleep 1.2; python3 "$TUNE" squelch --sid 2 >/dev/null 2>&1; python3 "$TUNE" list | grep -q "sid 1 " && fail "expired squelch pruned on next write" "sid 1 still listed" || pass "expired squelch pruned on next write"

echo "[QA round 1: one bad rule silences nothing else; no threshold injection; trusted reads]"
# DEC-PHASE12-080/081/082. Behavioural: runs the lib and the daemon's real
# _refresh_tuning/_on_eve_line against a corrupt tuning file.
if PYTHONDONTWRITEBYTECODE=1 python3 - "$ROOT/scripts/awareness" "$TMP" <<'PY'
import sys, json, os, re, time, pathlib, io, contextlib
sys.path.insert(0, sys.argv[1]); import tuning_lib as T
from importlib.machinery import SourceFileLoader
tmp = pathlib.Path(sys.argv[2]) / "qa1"; tmp.mkdir()
def ck(c, m):
    print(("  ok   " if c else "  FAIL ") + m)
    if not c: raise SystemExit(1)
now = time.time()
good = T.make_rule("suricata", "tune", sid=2000001, now=now)
bad_doc = {"schema": 1, "rules": [
    {"engine": "suricata", "mode": "tune", "sid": "2210000x"},
    {"engine": "suricata", "mode": "squelch", "sid": 2210001, "expires": "later"},
    {"engine": "suricata", "mode": "tune", "sid": 5, "src_ip": "1.2.3.4\nsuppress gen_id 0, sig_id 0"},
    {"engine": "suricata", "mode": "tune", "sid": 0},
    {"engine": "suricata", "mode": "tune", "sid": True},
    good]}
rules, errs = T.load_rules_report(json.dumps(bad_doc))
ck([r["id"] for r in rules] == [good["id"]] and len(errs) == 5, f"5 bad entries rejected and reported, the good one kept ({errs})")
ck(T.suppressed_by(rules, "suricata", 2999999, None, "10.0.0.1", now) is None, "an unrelated alert is NOT suppressed and nothing raises")
raw_bad = bad_doc["rules"][:3]
ck(all(T.matches(r, "suricata", 2999999, None, "10.0.0.1", now) is False for r in raw_bad), "matches() is total on raw invalid rules (returns False, never raises)")
# F4 injection payload (security.md) straight into the derived text
inj = [{"id": "abc", "engine": "suricata", "mode": "tune", "sid": 1, "src_ip": "1.2.3.4\nsuppress gen_id 0, sig_id 0",
        "signature": "x\nrate_filter gen_id 1, sig_id 2, track by_src, count 1, seconds 1, new_action drop, timeout 60"},
       {"id": "def", "engine": "suricata", "mode": "tune", "sid": 7,
        "signature": "x\nsuppress gen_id 0, sig_id 0\r\n#"}]
txt = T.suricata_threshold_text(inj, now)
body = [l for l in txt.splitlines() if l and not l.startswith("#")]
ck(not any("sig_id 0," in l.split("#")[0] or "rate_filter" in l.split("#")[0] for l in body),
   "injected directives never become threshold lines")
pat = re.compile(r"^suppress gen_id 1, sig_id [0-9]+(, track by_src, ip [0-9a-fA-F.:/]+)?(  # [A-Za-z0-9 ._:/()\[\]@%+,=-]*)?$")
ck(len(body) == 1 and all(pat.match(l) for l in body), f"every derived line is one well-formed suppress directive: {body}")
try:
    T.make_rule("suricata", "tune", sid=5, src_ip="1.2.3.4\nsuppress gen_id 0, sig_id 0"); ck(False, "make_rule must refuse a bad --src")
except ValueError as e:
    ck("not an IP address" in str(e), f"make_rule refuses an injected --src ({e})")
cidr = T.make_rule("suricata", "tune", sid=9, src_ip="10.0.0.0/8", now=now)
ck(T.suppressed_by([cidr], "suricata", 9, None, "10.1.2.3", now) is not None and T.suppressed_by([cidr], "suricata", 9, None, "11.1.2.3", now) is None, "CIDR src matches by membership")

# trusted reads (F18 / P2-6)
f = tmp / "t.json"; T.write_rules(f, [good])
ck(T.read_trusted(f)[0] is not None, "own 0600 file is trusted")
ck(T.read_trusted(f, uids={4242424})[1] and "owned by uid" in T.read_trusted(f, uids={4242424})[1], "a file owned by another uid is refused, with the reason")
link = tmp / "link.json"; link.symlink_to(f)
ck(T.read_trusted(link)[0] is None and "refused" in (T.read_trusted(link)[1] or ""), "a symlink is refused (O_NOFOLLOW)")
gw = tmp / "gw.json"; gw.write_text(T.dump_rules([good])); os.chmod(gw, 0o666)
ck("writable by group/other" in (T.read_trusted(gw)[1] or ""), "a group/other-writable file is refused")
ck(T.read_trusted(tmp / "absent") == (None, None), "absent file is not an error")
homes = tmp / "home"
for u in ("orionx-operator", "intruder"):
    (homes / u / ".config" / "orionx").mkdir(parents=True)
    T.write_rules(homes / u / ".config" / "orionx" / "tuning.json", [good])
c = T.candidates(None, homes / "orionx-operator", env={})
ck(c == [homes / "orionx-operator" / T.TUNING_RELPATH], f"candidates = the operator's home only, not every /home/* ({c})")
import pwd as _pwd
_acct = lambda name, home: _pwd.struct_passwd((name, "x", 1000, 1000, "", home, "/bin/bash"))
def _lookup(uid, a=_acct("john", "/home/john")):
    if uid != 1000: raise KeyError(uid)
    return a
def _none(uid): raise KeyError(uid)
ck(T.operator_user(_lookup) == "john" and str(T.operator_home(_lookup)) == "/home/john" and T.operator_user(_none) == "" and T.operator_home(_none) is None,
   "one operator authority: the uid-1000 account's current name and pw_dir (DEC-PHASE13-076)")
st = T.TuningState(str(link)); st.refresh(now)
ck(st.rules == [] and st.errors and "refused" in st.errors[0], "TuningState reports a refused file instead of silently holding no rules")

# the daemon: corrupt file -> warning on the bus; unrelated alert still published
pd = SourceFileLoader("pd", sys.argv[1] + "/orionx-postured").load_module()
ck(pd.posture_candidates(None, homes / "orionx-operator", env={}) == [homes / "orionx-operator" / pd.POSTURE_RELPATH], "posture candidates = operator home only")
pf = homes / "orionx-operator" / pd.POSTURE_RELPATH; pf.write_text("2\n"); os.chmod(pf, 0o666)
tier, why = pd.read_tier_report(pf)
ck(tier == "0" and "writable by group/other" in why, f"a world-writable posture file is refused -> Tier 0 ({why})")
tf = tmp / "corrupt.json"; tf.write_text(json.dumps(bad_doc)); os.chmod(tf, 0o600)
args = pd.build_parser().parse_args(["--dry-run", "--no-nebula", "--posture-file", str(tmp / "none"),
                                     "--eve", str(tmp / "eve.json"), "--canary-dir", str(tmp / "canary")])
d = pd.PostureDaemon(args)
d.tuning = T.TuningState(str(tf))
seen = []
d.emit = lambda sev, cat, msg, source="postured", detail=None: seen.append((sev, cat, source, msg))
d._refresh_scan_sources = lambda now: None
d._refresh_tuning(time.time())
ck(any(s[1] == "health" and "5 entries ignored" in s[3] for s in seen), f"postured publishes the rejected entries ({[s[3][:70] for s in seen]})")
seen.clear(); d._refresh_tuning(time.time())
ck(not seen, "the same rejection is not re-announced every loop")
alert = {"event_type": "alert", "src_ip": "203.0.113.9", "dest_ip": "192.168.4.2", "proto": "TCP",
         "alert": {"signature_id": 2999999, "signature": "ET TEST unrelated", "severity": 1, "category": "x"}}
d._on_eve_line(json.dumps(alert))
ck(any(s[1] == "ids" and s[2] == "suricata" for s in seen), "an unrelated Suricata alert is still published with a corrupt tuning file")
alert["alert"]["signature_id"] = 2000001
before = d.tuned_suppressed; d._on_eve_line(json.dumps(alert))
ck(d.tuned_suppressed == before + 1, "the valid rule in the same file still applies")
# a raising handler is counted + logged, not swallowed
t = pd.LogTailer(tmp / "x.log", on_line=lambda l: 1 / 0)
err = io.StringIO()
with contextlib.redirect_stderr(err):
    t._callback_failed(ZeroDivisionError("boom")); t._callback_failed(ZeroDivisionError("boom"))
ck(t.callback_errors == 2 and err.getvalue().count("handler failed") == 1, "tail handler errors are counted and logged (rate-limited)")
PY
then pass "QA round 1 tuning hardening (P1-3, F4, F18/P2-6)"; else fail "QA round 1 tuning hardening" "see output above"; fi
LOCKT="$TMP/locktest"; mkdir -p "$LOCKT"
( export HOME="$LOCKT"; for i in 1 2 3 4 5 6; do python3 "$TUNE" tune --sid "$((3000000+i))" >/dev/null 2>&1 & done; wait )
N="$(HOME="$LOCKT" python3 "$TUNE" list | grep -c 'sid 300000')"
[[ "$N" -eq 6 ]] && pass "6 concurrent orionx-tune writes: no lost update (locked read-modify-write)" || fail "concurrent writes" "only $N of 6 rules survived"
find "$LOCKT/.config/orionx/" -name '*.tmp' | grep -q . && fail "temp files" "left behind: $(find "$LOCKT/.config/orionx/" -name '*.tmp')" || pass "no temp files left behind"

echo "[orionx-postured wiring]"
PD="$ROOT/scripts/awareness/orionx-postured"
grep -q "import tuning_lib" "$PD" && pass "postured imports tuning_lib" || fail "import" "missing"
[[ "$(grep -c 'self.tuning.suppressed_by(' "$PD")" -ge 2 ]] && pass "both engines consult the tuning rules" || fail "suppressed_by calls" "$(grep -c 'self.tuning.suppressed_by(' "$PD")"
grep -q 'self.tuned_suppressed += 1' "$PD" && grep -q '"tuned_suppressed": self.tuned_suppressed' "$PD" && pass "tuned suppressions are counted and reported in status" || fail "counting" "missing"
grep -q 'detail=self._alert_detail(alert, "suricata"' "$PD" && grep -q 'detail=self._alert_detail(alert, "zeek"' "$PD" && pass "IDS events carry structured detail (sid/signature/addresses)" || fail "detail" "missing"
grep -q 'd\["origin"\] = "self"' "$PD" && pass "deck-sourced alerts get origin=self (DEC-PHASE12-051)" || fail "origin self" "missing"
grep -q 'ruleset-reload-nonblocking' "$PD" && grep -q 'tuning_lib.THRESHOLD_FILE' "$PD" && pass "derived threshold file written + ruleset reload over the socket" || fail "derived surface" "missing"
grep -q 'self._refresh_tuning(now)' "$PD" && pass "tuning re-read every loop pass" || fail "loop refresh" "missing"
PYTHONPYCACHEPREFIX="${TMPDIR:-/tmp}/orionx-pycache" python3 -m py_compile "$PD" 2>/dev/null && pass "postured compiles" || fail "postured compiles" "syntax error"
grep -q '^threshold-file: /var/lib/suricata/orionx-threshold.config' "$ROOT/iso/config/includes.chroot/etc/suricata/orionx.yaml" && pass "orionx.yaml names the derived threshold file under /var/lib/suricata (writable under postured's hardening)" || fail "orionx.yaml" "threshold-file missing or still under /etc"
[[ -f "$ROOT/iso/config/includes.chroot/var/lib/suricata/orionx-threshold.config" ]] && pass "empty threshold file ships so Suricata starts clean" || fail "shipped threshold file" "missing"
grep -q 'ReadWritePaths=.*\/var\/lib\/suricata' "$ROOT/iso/config/includes.chroot/usr/share/orionx/systemd/orionx-postured.service" && grep -q 'THRESHOLD_FILE = Path("/var/lib/suricata/' "$ROOT/scripts/awareness/tuning_lib.py" && pass "the derived file lives where postured may write" || fail "threshold path vs hardening" "tuning_lib writes outside ReadWritePaths"
grep -q '\["orionx-tune"\]=' "$ROOT/iso/config/hooks/live/0700-orionx-setup.hook.chroot" && pass "orionx-tune on PATH via 0700" || fail "0700 symlink" "missing"

echo "[Cockpit wiring]"
if python3 - "$ROOT/scripts/cockpit" <<'PY'
import sys
sys.path.insert(0, sys.argv[1]); import cockpit_lib as L
def ck(c, m):
    print(("  ok   " if c else "  FAIL ") + m)
    if not c: raise SystemExit(1)
ev = {"source":"suricata","category":"ids","severity":"warning","message":"ET POLICY x — 192.168.4.57 → 1.2.3.4 (tcp) sid:2210000",
      "detail":{"sid":2210000,"signature":"ET POLICY x","src_ip":"192.168.4.57"}}
a = L.tune_args(ev, "squelch")
ck(a[:2] == ["orionx-tune","squelch"] and "--sid" in a and a[a.index("--sid")+1] == "2210000" and "--src" in a, f"suricata event -> squelch args {a}")
ck(L.tune_args({"source":"suricata","message":"x sid:42","detail":{}}, "tune")[3] == "42", "sid recovered from the message when detail lacks it")
ck(L.tune_args({"source":"zeek","detail":{"note":"Scan::Port_Scan","src_ip":"9.9.9.9"}}, "tune")[2:4] == ["--note","Scan::Port_Scan"], "zeek event -> note args")
ck(L.tune_args({"source":"postured","category":"health","message":"x","detail":{}}, "squelch") is None, "a health event is not tunable")
ck(L.tune_args(ev, "delete") is None, "unknown mode refused")
now = 1000.0
hostile = [{"ts":now,"severity":"critical","category":"ids"}]
selfev = [{"ts":now,"severity":"critical","category":"ids","detail":{"origin":"self"}}]
ck(L.pressure(hostile, now) > 0 and L.pressure(selfev, now) == 0.0, "origin=self contributes 0 threat pressure (DEC-PHASE12-051)")
PY
then pass "cockpit_lib tune_args + SELF pressure"; else fail "cockpit_lib assertions" "see output above"; fi
CK="$ROOT/scripts/cockpit/orionx-cockpit"
grep -q 'self._tune_selected("squelch" if name == "s" else "tune")' "$CK" && pass "drill-down keys s/t wired" || fail "keys" "missing"
grep -q '\[s\] squelch this signature' "$CK" && pass "drill-down shows the two keys for tunable events" || fail "footer" "missing"
# The row cell moved to cockpit_lib.source_label (#128); behaviour is asserted in test_cockpit_honesty.
grep -q 'tag = "SELF "' "$ROOT/scripts/cockpit/cockpit_lib.py" && grep -q 'L.source_label(ev)' "$CK" \
    && pass "stream row tags SELF events (via cockpit_lib.source_label)" || fail "SELF tag" "missing"
PYTHONPYCACHEPREFIX="${TMPDIR:-/tmp}/orionx-pycache" python3 -m py_compile "$CK" "$ROOT/scripts/cockpit/cockpit_lib.py" 2>/dev/null && pass "cockpit compiles" || fail "cockpit compiles" "syntax"
# --ttl accepts seconds or m/h/d suffixes and explains a bad value (QA round 2, L-12)
_tt="$(cd "$ROOT/scripts/awareness" && PYTHONDONTWRITEBYTECODE=1 python3 -c '
import argparse
from importlib.machinery import SourceFileLoader
m = SourceFileLoader("ot", "orionx-tune").load_module()
assert (m.ttl_seconds("1800"), m.ttl_seconds("30m"), m.ttl_seconds("2h"), m.ttl_seconds("1d")) == (1800, 1800, 7200, 86400)
try: m.ttl_seconds("30 minutes"); print("bad")
except argparse.ArgumentTypeError as e: print("ok" if "30m" in str(e) else "msg")' 2>&1)"
[[ "$_tt" == ok ]] && pass "orionx-tune --ttl takes seconds or 30m/2h/1d and names the accepted forms on a bad value" || fail "--ttl parsing" "$_tt"
echo "==========================================="; echo "Results: $PASS passed, $FAIL failed"; echo "==========================================="
[[ $FAIL -eq 0 ]]
