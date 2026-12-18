#!/usr/bin/env bash
# shellcheck shell=bash
#
# deck-check.sh (the hardware boot test) against stubs: it bundles every
# step, keeps going when one fails, runs the speech test as the operator, and
# changes nothing. Every system command it may call is a stub that logs its
# argv; the log must contain no verb that writes. Since v3.5.0 it also judges
# the release (DEC-PHASE13-223): the checks run against a fake deck tree built
# from the real files (Vantage page, Cockpit section, Nebula code, a handbook
# built from the real guide) and a fake Nebula runtime speaking Ollama's
# streaming protocol, so each PASS, FAIL and SKIP path is exercised.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DC="$ROOT/iso/config/includes.chroot/opt/orionx/optional/deck-check.sh"
PASS=0; FAIL=0
pass() { echo "  PASS: $1"; PASS=$((PASS+1)); }
fail() { echo "  FAIL: $1"; echo "        ${2:-}"; FAIL=$((FAIL+1)); }

T="$ROOT/tmp/test-deck-check.$$"
mkdir -p "$T"
# shellcheck disable=SC2329  # run by the EXIT trap
cleanup() { kill "${FAKE_PID:-}" 2>/dev/null; wait "${FAKE_PID:-}" 2>/dev/null; rm -rf "$T"; }
trap cleanup EXIT

B="$T/bin"; mkdir -p "$B" "$T/opt/optional" "$T/probes" "$T/home"
CALLS="$T/calls.log"
for c in systemctl systemd-analyze systemd-detect-virt journalctl orionx-rain orionx-optional orionx-heal \
         orionx-logquery ip nmcli ps free nproc ollama apt-get; do
    printf '#!/bin/bash\necho "%s $*" >> "%s"\n[[ "$1" == --version ]] && { echo "%s $(cat %s/tag 2>/dev/null)"; exit 0; }\necho "stub %s output"\n' "$c" "$CALLS" "$c" "$T" "$c" > "$B/$c"
done
# Stubs whose answers the release checks read.
cat > "$B/systemctl" <<EOF
#!/bin/bash
echo "systemctl \$*" >> "$CALLS"
case "\$*" in
    *"--failed --no-legend"*) [[ -f "$T/failed-unit" ]] && cat "$T/failed-unit"; exit 0 ;;
    *"-p Environment nebula-runtime.service"*) echo "Environment=OLLAMA_HOST=127.0.0.1 LLAMA_ARG_CACHE_RAM=512" ;;
    *"--value suricata.service"*) echo inactive ;;
    *) echo "stub systemctl output" ;;
esac
EOF
printf '#!/bin/bash\necho "getent $*" >> "%s"\n[[ "$1" == passwd ]] && echo "alice:x:1000:1000::%s/home/alice:/bin/bash"\n' "$CALLS" "$T" > "$B/getent"
printf '#!/bin/bash\necho "lsblk $*" >> "%s"\n[[ "$*" == *LABEL,MOUNTPOINTS* ]] && echo "persistence /run/live/persistence/sdb3" || echo "stub lsblk output"\n' "$CALLS" > "$B/lsblk"
for c in orionx-diag orionx-mesh; do
    printf '#!/bin/bash\necho "%s $*" >> "%s"\n[[ "$1" == --version ]] && echo "%s $(cat %s/tag) (abc1234, built 2026-12-13)"\n' "$c" "$CALLS" "$c" "$T" > "$B/$c"
done
echo v3.5.0 > "$T/tag"
# The deck has Python >= 3.10; so must the stubbed run.
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    for py in python3.14 python3.13 python3.12 python3.11 python3.10; do
        command -v "$py" >/dev/null && { ln -sf "$(command -v "$py")" "$B/python3"; break; }
    done
fi

# A fake deck: the real files where the checks read content.
R="$T/root"; O="$T/opt"
mkdir -p "$R/etc" "$R/usr/share/applications" "$R/usr/share/doc/orionx/licenses/Qwen3.5-2B" "$R/run/orionx" "$R/proc" \
         "$O/osint/network" "$O/scripts/cockpit_tabs/sections" "$O/nebula" "$T/home/alice/Desktop"
printf 'ISO_VERSION=v3.5.0\nGIT_HEAD_SHA=abc1234\nBUILD_TIMESTAMP=2026-12-13T00:00:00Z\n' > "$R/etc/orionx-version"
printf '[Desktop Entry]\nName=Orion-X User Guide\nExec=xdg-open /usr/share/doc/orionx/User_Guide.html\n' > "$R/usr/share/applications/orionx-guide.desktop"
cp "$R/usr/share/applications/orionx-guide.desktop" "$T/home/alice/Desktop/"
printf '<html><head><link rel="stylesheet" href="guide.css"></head><body>guide <a href="https://github.com/jarocki/orion">repo</a></body></html>\n' > "$R/usr/share/doc/orionx/User_Guide.html"
cp "$ROOT/docs/User_Guide.md" "$R/usr/share/doc/orionx/User_Guide.md"
printf 'Apache License\nVersion 2.0\n' > "$R/usr/share/doc/orionx/licenses/Qwen3.5-2B/LICENSE"
echo "Qwen3.5-2B NOTICE" > "$R/usr/share/doc/orionx/licenses/Qwen3.5-2B/NOTICE"
echo "NEBULA_INTEGRITY=OK" > "$R/run/orionx/nebula-integrity.status"
echo "BOOT_IMAGE=/live/vmlinuz boot=live components persistence persistence-storage=filesystem" > "$R/proc/cmdline"
cp "$ROOT/iso/config/includes.chroot/opt/orionx/osint/network/index.html" "$O/osint/network/"
cp "$ROOT/iso/config/includes.chroot/opt/orionx/osint/links.json" "$O/osint/"
cp "$ROOT/scripts/cockpit_tabs/sections/net_picture.py" "$O/scripts/cockpit_tabs/sections/"
cp -R "$ROOT/scripts/nebula" "$O/scripts/nebula"
cp "$ROOT/scripts/orionx_version.sh" "$O/scripts/"
python3 "$O/scripts/nebula/handbook.py" build "$R/usr/share/doc/orionx/User_Guide.md" "$O/nebula/handbook.sqlite" >/dev/null 2>&1 \
    || PATH="$B:$PATH" python3 "$O/scripts/nebula/handbook.py" build "$R/usr/share/doc/orionx/User_Guide.md" "$O/nebula/handbook.sqlite" >/dev/null
echo "11111111-boot-one" > "$T/boot_id"

# A fake Nebula runtime: /api/tags and a streamed /api/chat whose answers
# follow the question; with $T/model-bad it answers everything wrongly.
cat > "$T/fake_ollama.py" <<'EOF'
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
BAD = sys.argv[2]
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, body, ctype="application/json"):
        self.send_response(200); self.send_header("Content-Type", ctype); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        self._send(json.dumps({"models": [{"name": "qwen3.5:2b-q4_K_M"}]}).encode())
    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"][-1]["content"]
        q = q.split("QUESTION:")[-1]
        if os.path.exists(BAD): a = "Use the orionx-turbo command."
        elif "bigger model" in q: a = "Not in the Orion handbook."
        elif "self-test" in q: a = "Run `sudo orionx-diag` (section: Verifying the Download)."
        elif "ahead of time" in q: a = "Run `nebula warmup`, or press Warm up now in the Settings drawer."
        elif "yara" in q: a = "Run `sudo orionx-freshen-yara`; rules go to /opt/orionx/yara."
        else: a = "OK"
        lines = [{"message": {"content": w + " "}, "done": False} for w in a.split(" ")] + [{"done": True}]
        self._send(b"".join(json.dumps(x).encode() + b"\n" for x in lines), "application/x-ndjson")
import socketserver
class S(HTTPServer):
    def server_bind(self):  # skip HTTPServer's getfqdn(), which can stall on a Mac
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "localhost", self.server_address[1]
s = S(("127.0.0.1", 0), H)
with open(sys.argv[1], "w") as fh:
    fh.write(str(s.server_address[1]))
s.serve_forever()
EOF
PATH="$B:$PATH" python3 "$T/fake_ollama.py" "$T/port" "$T/model-bad" & FAKE_PID=$!
for _ in $(seq 1 50); do [[ -s "$T/port" ]] && break; sleep 0.1; done
OLLAMA="http://127.0.0.1:$(cat "$T/port")"

# A step that fails must not stop the rest.
printf '#!/bin/bash\necho "orionx-logquery $*" >> "%s"\n[[ "$1" == --version ]] && { echo "orionx-logquery $(cat %s/tag)"; exit 0; }\nexit 3\n' "$CALLS" "$T" > "$B/orionx-logquery"
# sudo -u <user> <cmd...>: record who, then run the command.
printf '#!/bin/bash\necho "sudo $*" >> "%s"\n[[ "$1" == -u ]] && shift 2\nexec "$@"\n' "$CALLS" > "$B/sudo"
printf '#!/bin/bash\nshift; exec "$@"\n' > "$B/timeout"        # macOS has none; the deck has coreutils'
printf '#!/bin/bash\necho "probe $(basename "$0") $*" >> "%s"\necho ORIONX_VERIFY_END: overall=PASS\n' "$CALLS" > "$T/probes/runtime-verify.sh"
cp "$T/probes/runtime-verify.sh" "$T/probes/perf-measure.sh"
cat > "$T/opt/optional/apt-evidence.sh" <<EOF
#!/bin/bash
echo "apt-evidence \$ORIONX_APT_EVIDENCE_DIR" >> "$CALLS"
echo apt > "\$ORIONX_APT_EVIDENCE_DIR/orionx-apt-evidence-test.tar.gz"
EOF
chmod +x "$B"/* "$T"/probes/*.sh "$T"/opt/optional/*.sh

run() {
    : > "$CALLS"
    OUT="$(PATH="$B:$PATH" SUDO_USER=alice ORIONX_DECK_CHECK_ALLOW_NONROOT=1 ORIONX_DECK_CHECK_OUT="$T/home" \
           ORIONX_DECK_CHECK_OPT="$T/opt" ORIONX_DECK_CHECK_PROBES="$T/probes" ORIONX_DECK_CHECK_SYSROOT="$R" \
           ORIONX_DECK_CHECK_OLLAMA="${OLLAMA_OVERRIDE:-$OLLAMA}" ORIONX_DECK_CHECK_WORKBENCH="http://127.0.0.1:9" \
           ORIONX_DECK_CHECK_BOOT_ID="$T/boot_id" bash "$DC" "$@" 2>&1)"; RC=$?
    VD="$(find "$T/home" -mindepth 1 -maxdepth 1 -type d -name 'orionx-deck-check-*' | sort | tail -1)/VERDICTS.txt"
}

echo "[deck-check.sh]"
run
[[ $RC -eq 0 ]] && pass "exit 0" || fail "exit 0" "rc=$RC $(tail -5 <<<"$OUT")"
TB="$(tail -1 <<<"$OUT")"
if [[ "$TB" == "$T/home/orionx-deck-check-"*.tar.gz && -f "$TB" ]]; then pass "the tarball path is the last line and the tarball exists"
else fail "tarball" "last line: $TB"; fi
LIST="$(tar -tzf "$TB" 2>/dev/null)"
for f in SUMMARY.txt VERDICTS.txt check-release.txt CHECK-BY-EYE.txt orionx-apt-evidence-test.tar.gz probe-runtime-verify.txt nebula-chat.txt speech-test-3.txt; do
    grep -q "/$f$" <<<"$LIST" && pass "bundle has $f" || fail "bundle has $f" "$(tr '\n' ' ' <<<"$LIST")"
done
D="$(dirname "$VD")"
N="$(wc -l < "$D/SUMMARY.txt" | tr -d ' ')"
[[ "$N" -ge 25 ]] && pass "SUMMARY.txt records every step ($N)" || fail "SUMMARY steps" "$N lines: $(cat "$D/SUMMARY.txt")"
grep -qE '^logquery-summary +rc=3 ' "$D/SUMMARY.txt" && pass "a failing step is recorded with its rc" || fail "rc recorded" "$(grep logquery "$D/SUMMARY.txt")"
grep -q '^apt-evidence ' "$D/SUMMARY.txt" && grep -q '^network ' "$D/SUMMARY.txt" && pass "... and the steps after it still ran" || fail "kept going" "$(tail -3 "$D/SUMMARY.txt")"
[[ "$(grep -c '^sudo -u alice .*orionx-rain --speech-test --all-engines' "$CALLS")" == 3 ]] \
    && pass "the speech test runs three times as the operator (SUDO_USER)" || fail "speech as operator" "$(grep sudo "$CALLS")"
grep -q "XDG_RUNTIME_DIR=/run/user/" "$CALLS" && pass "... in the operator's session (XDG_RUNTIME_DIR)" || fail "operator session env" "$(grep sudo "$CALLS" | head -1)"
grep -q "^apt-evidence $D" "$CALLS" && pass "apt-evidence writes inside the bundle directory" || fail "apt-evidence dir" "$(grep apt-evidence "$CALLS")"
grep -qx "orionx-heal autonomy" "$CALLS" && pass "orionx-heal autonomy is only read (no class or level given)" || fail "heal autonomy read" "$(grep orionx-heal "$CALLS")"

# Nothing that writes: no unit state change, no package change, no model
# change, no install, no healing action, no deletion.
BAD="$(grep -E '^systemctl (start|stop|restart|reload|enable|disable|mask|unmask|kill|isolate|set-property)|^apt-get ([a-z-]+ )*(install|remove|purge|upgrade|dist-upgrade|full-upgrade|autoremove|update)|^ollama (pull|push|rm|create|cp|run)|^orionx-optional (install|uninstall)|^orionx-heal (run|renew|undo|autonomy [a-z])|^orionx-rain --speech (on|off)' "$CALLS" || true)"
[[ -z "$BAD" ]] && pass "no command that changes state was called" || fail "write verbs" "$BAD"
if grep -qE '(^|[;&| ])rm ' "$DC"; then fail "deck-check.sh deletes nothing" "an rm in the script"; else pass "deck-check.sh contains no rm"; fi

run --no-audio
grep -q 'speech-test' "$CALLS" && fail "--no-audio skips the speech test" "$(grep speech-test "$CALLS")" || pass "--no-audio skips the speech test"
grep -q 'orionx-rain --speech-status' "$CALLS" && pass "... and still reads --speech-status" || fail "speech-status" "not read"

# Only meaningful (and only safe: as root it would run for real) as non-root.
if [[ "$(id -u)" -ne 0 ]]; then
    OUT="$(PATH="$B:$PATH" bash "$DC" 2>&1)"; RC=$?
    [[ $RC -eq 1 ]] && grep -q "run it with sudo" <<<"$OUT" && pass "refuses without root, saying why" || fail "non-root refusal" "rc=$RC $OUT"
fi
OUT="$(bash "$DC" --bogus 2>&1)"; RC=$?
[[ $RC -eq 2 ]] && pass "an unknown argument is a usage error (2)" || fail "usage error" "rc=$RC"
bash "$DC" --help | grep -q "sudo /opt/orionx/optional/deck-check.sh" && pass "--help prints the usage" || fail "--help"

verdict() {  # verdict <PASS|FAIL|SKIP> <id> <what>
    if grep -qE "^$1 +[^ ]+ +$2 " "$VD"; then pass "$3"
    else fail "$3" "$(grep -E " $2 " "$VD" || echo "no $2 line in $VD")"; fi
}

echo "[release checks (DEC-PHASE13-223)]"
run --no-audio
[[ $RC -eq 0 ]] && pass "a healthy deck exits 0" || fail "healthy exit 0" "rc=$RC $(cat "$VD")"
verdict PASS release "release: ISO_VERSION read from /etc/orionx-version"
verdict PASS tool-versions "tool-versions: every orionx-* answers --version with the tag"
grep -q '^sudo -u alice .*ORIONX_NO_AUTO_SUDO=1 .*orionx-diag --version' "$CALLS" && pass "... run as the operator, not root, with no self-sudo" || fail "--version as operator" "$(grep -- --version "$CALLS")"
verdict PASS guide-icon "guide-icon: menu + desktop icon, guide on the deck, no remote resources"
verdict PASS model "model: qwen3.5 registered, licence and integrity OK"
verdict PASS handbook-index "handbook-index: built from the shipped guide, finds 5 of 5 facts (real guide, real handbook.py)"
verdict PASS nebula-answers "nebula-answers: real chat.with_handbook + runtime_client against the fake runtime"
grep -q "first word" "$D/check-nebula-answers.txt" && pass "... and times the first word" || fail "first word" "$(cat "$D/check-nebula-answers.txt")"
grep -q "3 of 3 Orion answers" "$D/check-nebula-answers.txt" && pass "... 3 of 3 deck-proven questions (a02 a16 a20) plus the u03 refusal" || fail "3 of 3" "$(cat "$D/check-nebula-answers.txt")"
verdict SKIP cache-cap "cache-cap: cap set in the unit, no llama-server to measure -> SKIP"
verdict PASS vantage "vantage: real page, tile and Cockpit button (Workbench down -> not fetched)"
verdict SKIP suricata-verify "suricata-verify: Suricata never ran -> SKIP"
verdict PASS failed-units "failed-units: none"
verdict PASS apparmor "apparmor: no denials"
verdict SKIP persistence "persistence: first run on the stick -> SKIP, asks for a reboot"
[[ -s "$T/home/alice/.local/state/orionx/deck-check-boots.log" ]] && pass "... and records this boot in the operator's home" || fail "boot record" "none"
grep -qE '^PASS +.*yara' "$VD" && fail "--online is opt-in" "yara ran" || pass "YARA refresh does not run without --online"
grep -q '^orionx-freshen-yara' "$CALLS" && fail "no yara call" "$(grep yara "$CALLS")" || pass "... orionx-freshen-yara not called"

echo "22222222-boot-two" > "$T/boot_id"
run --checks-only
[[ $RC -eq 0 ]] && pass "--checks-only on the next boot exits 0" || fail "checks-only rc" "rc=$RC $(cat "$VD")"
verdict PASS persistence "persistence: the earlier boot's record survived the reboot"
grep -q '^sudo -u alice .* sh -c mkdir' "$CALLS" && pass "the new boot's record is written as the operator, never root (no symlink write)" || fail "record as operator" "$(grep 'sh -c' "$CALLS")"
[[ "$(wc -l < "$T/home/alice/.local/state/orionx/deck-check-boots.log" | tr -d ' ')" == 2 ]] && pass "... one record per boot" || fail "records" "$(cat "$T/home/alice/.local/state/orionx/deck-check-boots.log")"
grep -q '^apt-evidence' "$CALLS" && fail "--checks-only skips evidence" "apt-evidence ran" || pass "--checks-only skips the evidence steps"
run --checks-only
[[ "$(wc -l < "$T/home/alice/.local/state/orionx/deck-check-boots.log" | tr -d ' ')" == 2 ]] && pass "a second run in the same boot adds no record" || fail "same-boot record" "$(cat "$T/home/alice/.local/state/orionx/deck-check-boots.log")"

echo "BOOT_IMAGE=/live/vmlinuz boot=live components" > "$R/proc/cmdline"
run --checks-only
verdict FAIL persistence "the amnesic entry with a persistence volume mounted is a FAIL"
echo "BOOT_IMAGE=/live/vmlinuz boot=live components persistence" > "$R/proc/cmdline"

run --checks-only --expect v9.9.9
[[ $RC -eq 3 ]] && pass "a FAILED check exits 3" || fail "exit 3" "rc=$RC"
verdict FAIL release "--expect another release -> release FAIL"
tail -1 <<<"$OUT" | grep -q 'orionx-deck-check-.*\.tar\.gz$' && pass "... and still writes the bundle (tarball path last)" || fail "bundle on fail" "$(tail -2 <<<"$OUT")"

echo v3.4.9 > "$T/tag"; run --checks-only; echo v3.5.0 > "$T/tag"
verdict FAIL tool-versions "a tool answering another tag -> tool-versions FAIL"
touch "$T/model-bad"; run --checks-only; rm -f "$T/model-bad"
verdict FAIL nebula-answers "a model that invents commands -> nebula-answers FAIL"
OLLAMA_OVERRIDE="http://127.0.0.1:9" run --checks-only
verdict SKIP model "runtime not answering -> model SKIP (never started for you)"
verdict SKIP nebula-answers "... and nebula-answers SKIP"
grep -qE '^systemctl (start|restart) |^nebula (start|warmup)' "$CALLS" && fail "never starts Nebula" "$(grep -E 'start|warmup' "$CALLS")" || pass "... and nothing tried to start it"
printf '<html><script src="https://cdn.example.com/x.js"></script></html>\n' > "$T/remote.html"
cp "$R/usr/share/doc/orionx/User_Guide.html" "$T/guide.bak"; cp "$T/remote.html" "$R/usr/share/doc/orionx/User_Guide.html"
run --checks-only; cp "$T/guide.bak" "$R/usr/share/doc/orionx/User_Guide.html"
verdict FAIL guide-icon "a guide that loads from the network -> guide-icon FAIL"
echo "x" >> "$R/usr/share/doc/orionx/User_Guide.md"; run --checks-only
verdict FAIL handbook-index "a handbook built from a different guide -> handbook-index FAIL"
cp "$ROOT/docs/User_Guide.md" "$R/usr/share/doc/orionx/User_Guide.md"
mkdir -p "$R/var/log/orionx"; echo '{"msg":"Suricata capture could NOT be verified: no answer"}' > "$R/var/log/orionx/events.jsonl"
run --checks-only
verdict SKIP suricata-verify "an old boot's warning in /var/log (persisted) is not this boot's -> still SKIP"
echo '{"msg":"Suricata capture could NOT be verified: no answer"}' > "$R/run/orionx/events.jsonl"
run --checks-only; : > "$R/run/orionx/events.jsonl"
verdict FAIL suricata-verify "this boot's warning (/run) -> suricata-verify FAIL"
echo "orionx-broken.service loaded failed failed Broken" > "$T/failed-unit"; run --checks-only; rm -f "$T/failed-unit"
verdict FAIL failed-units "a failed unit -> failed-units FAIL"

printf '#!/bin/bash\necho "orionx-freshen-yara $*" >> "%s"\necho "  OK      signature-base"\necho "  OK      reversinglabs-yara-rules"\n' "$CALLS" > "$B/orionx-freshen-yara"; chmod +x "$B/orionx-freshen-yara"
run --checks-only --online
verdict PASS yara-online "--online: every ruleset OK -> yara-online PASS"
rm -f "$B/orionx-freshen-yara"

echo ""
echo "Results: ${PASS} passed, ${FAIL} failed"
[[ $FAIL -eq 0 ]]
