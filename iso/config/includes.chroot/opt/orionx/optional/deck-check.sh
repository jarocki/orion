#!/usr/bin/env bash
# shellcheck shell=bash disable=SC2329  # the c_* checks run by name through check()
#
# deck-check.sh — the hardware boot test in one command. Collects, on a
# booted deck, the evidence the build host cannot produce, into one tarball
# to attach to the issues (#96 narration timing, #121 apt, #188 deck checks,
# #40/#78 boot and session, #163 Nebula on Ollama 0.40, #197-#202 Cockpit),
# and since v3.5.0 JUDGES the release's changes: each check prints PASS,
# FAIL or SKIP with its reason (VERDICTS.txt; #242 #244 #247 #258 #265 #232
# #222, persistence).
#
# Usage (on the deck, from the desktop session, once the desktop is up):
#   sudo /opt/orionx/optional/deck-check.sh            # prints the tarball path last
#   sudo /opt/orionx/optional/deck-check.sh --no-audio # skip the spoken-narration test
#   sudo /opt/orionx/optional/deck-check.sh --checks-only   # verdicts only (about 5 min)
#   ... --expect v3.5.0   # FAIL unless /etc/orionx-version says this release
#   ... --online          # also run what needs the network and writes (YARA rules)
#
# Persistence takes two runs: the first records this boot in the operator's
# home (~/.local/state/orionx/deck-check-boots.log); reboot with the same
# entry and run again, and the record surviving is the PASS. Each run also
# records the boot entry (persistence or amnesic) and its boot time there, so
# one run on each entry compares the two.
#
# What it does, so nothing surprises you:
#   - Reads state: versions, boot timing, units, journals, AppArmor denials,
#     memory, the Cockpit's sources (orionx-optional, heald, postured).
#   - Runs the in-guest CI probes directly (runtime-verify.sh, perf-measure.sh):
#     the same session and boot-time checks the QEMU job makes, on hardware.
#   - Asks Nebula one question ("Reply with the single word OK.") and times it,
#     then four handbook questions (the v3.5.0 model check): this loads the
#     model into memory (about 1.5 GB) for a few minutes. If the runtime is
#     stopped those checks SKIP; it is never started for you.
#   - Runs every orionx-* command on PATH with --version, as the operator.
#   - Plays the narration test three times (orionx-rain --speech-test
#     --all-engines) unless --no-audio: you will hear it.
#   - Runs apt-evidence.sh (read-only; every apt call is a simulation) and
#     includes its tarball.
#   - Only with --online: runs orionx-freshen-yara (network; writes the rules
#     under /opt/orionx/yara).
# Apart from --online and the one-line boot record above, it installs,
# starts, stops, enables and deletes nothing outside its own output
# directory. tests/unit/test_deck_check.sh runs it against stubs and
# asserts that.
#
# Exit codes: 0 bundle written and no check FAILED (individual evidence steps
# may have failed: see SUMMARY.txt); 3 bundle written but a check FAILED (see
# VERDICTS.txt); 1 not root, or the bundle could not be written; 2 argument
# error.
set -uo pipefail

AUDIO=1 ONLINE=0 CHECKS_ONLY=0 EXPECT=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --no-audio) AUDIO=0 ;;
        --online) ONLINE=1 ;;
        --checks-only) CHECKS_ONLY=1; AUDIO=0 ;;
        --expect) [[ $# -ge 2 && -n "$2" ]] || { echo "deck-check: --expect needs a tag, e.g. v3.5.0" >&2; exit 2; }
                  EXPECT="$2"; shift ;;
        --expect=*) EXPECT="${1#--expect=}" ;;
        -h|--help) sed -n '2,/^set -uo/p' "$0" | sed 's/^# \{0,1\}//; /^set -uo/d'; exit 0 ;;
        *) echo "deck-check: unknown argument: $1 (try --help)" >&2; exit 2 ;;
    esac
    shift
done
# Root runs python3 below: from /, an operator's ./json.py cannot be imported.
cd / || exit 1
if [[ "${ORIONX_DECK_CHECK_ALLOW_NONROOT:-0}" != 1 && "$(id -u)" -ne 0 ]]; then
    echo "deck-check: run it with sudo (journals, AppArmor and apt logs are root-only)" >&2
    exit 1
fi

# The operator is uid 1000 (DEC-PHASE13-076), whatever the wizard renamed it to.
OPERATOR="${SUDO_USER:-$(getent passwd 1000 2>/dev/null | cut -d: -f1)}"; OPERATOR="${OPERATOR:-orionx-operator}"
OP_UID="$(id -u "$OPERATOR" 2>/dev/null || echo 1000)"
OP_HOME="$(getent passwd "$OPERATOR" 2>/dev/null | cut -d: -f6)"; OP_HOME="${OP_HOME:-/home/$OPERATOR}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_PARENT="${ORIONX_DECK_CHECK_OUT:-$OP_HOME}"
OUT="$OUT_PARENT/orionx-deck-check-$STAMP"
OPT="${ORIONX_DECK_CHECK_OPT:-/opt/orionx}"
PROBES="${ORIONX_DECK_CHECK_PROBES:-/usr/lib/orionx}"
mkdir -p "$OUT" || { echo "deck-check: cannot create $OUT" >&2; exit 1; }
SUMMARY="$OUT/SUMMARY.txt"
: > "$SUMMARY"

# step <id> <seconds> <command...>: run one bounded step, keep its output,
# record rc and duration. One failing or hanging step never stops the rest.
step() {
    local id="$1" limit="$2"; shift 2
    local start rc line
    start=$(date +%s)
    { echo "\$ $*"; echo; timeout "$limit" "$@"; } > "$OUT/$id.txt" 2>&1
    rc=$?
    [[ $rc -eq 124 ]] && echo "(timed out after ${limit}s)" >> "$OUT/$id.txt"
    line="$(printf '%-24s rc=%-3s %ss' "$id" "$rc" "$(( $(date +%s) - start ))")"
    echo "$line" >> "$SUMMARY"
    echo "[deck-check] $line"
}
# A command prefix (not a function: `timeout` can only run programs) that
# runs in the operator's session, for audio and user state.
AS_OP=(sudo -u "$OPERATOR" env XDG_RUNTIME_DIR="/run/user/$OP_UID"
       DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$OP_UID/bus" HOME="$OP_HOME")

echo "[deck-check] writing to $OUT"

# --- identity -------------------------------------------------------------
step identity 20 sh -c 'cat /etc/os-release; echo; cat /etc/orionx-version 2>/dev/null; uname -a; echo; cat /proc/cmdline; echo; systemd-detect-virt || true; grep -m1 "model name" /proc/cpuinfo; nproc; free -m; lsblk -o NAME,SIZE,TYPE,MOUNTPOINTS'

# --- boot and session (#40, #78) ------------------------------------------
step boot-time 30 sh -c 'systemd-analyze time; echo; systemd-analyze blame --no-pager | head -25; echo; systemd-analyze critical-chain --no-pager graphical.target'
# The evidence steps (skipped by --checks-only; identity and boot time stay).
if [[ $CHECKS_ONLY -eq 0 ]]; then
step boot-integrity-hash 15 systemctl show -p ExecMainStartTimestampMonotonic,ExecMainExitTimestampMonotonic,Result nebula-integrity-check.service
step probe-runtime-verify 120 env ORIONX_PROBE_SESSION_WAIT=10 bash "$PROBES/runtime-verify.sh"
# The desktop is long up by now: short bounds on its processes and on RAM
# settling (DEC-PHASE13-069); the report says whether each held.
step probe-perf-measure 120 env ORIONX_PROBE_SESSION_WAIT=10 ORIONX_PROBE_READY_WAIT=15 \
    ORIONX_PROBE_STABLE_WAIT=60 ORIONX_PROBE_STABLE_STEP=10 bash "$PROBES/perf-measure.sh"
step failed-units 15 systemctl --failed --no-pager

# --- Nebula on Ollama 0.40 (#163) -----------------------------------------
step nebula-version 15 sh -c '/usr/local/bin/ollama --version 2>&1; systemctl show -p ActiveState,SubState,MainPID,MemoryCurrent nebula-runtime.service; cat /run/orionx/nebula-integrity.status 2>/dev/null'
step nebula-chat 600 python3 -I - <<'PY'
import json, time, urllib.request
def call(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request("http://127.0.0.1:11434" + path, data, {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=580))
tags = [m["name"] for m in call("/api/tags")["models"]]
print("tags:", tags)
t = time.time()
# the bundled model, whatever its tag; think off (DEC-PHASE13-213)
r = call("/api/chat", {"model": tags[0], "stream": False, "think": False,
                       "messages": [{"role": "user", "content": "Reply with the single word OK."}]})
print("reply:", repr(r["message"]["content"][:60]), "done:", r["done"])
print("total_duration_s: %.1f  load_duration_s: %.1f  wall_s: %.1f" % (r.get("total_duration", 0) / 1e9, r.get("load_duration", 0) / 1e9, time.time() - t))
PY
step nebula-memory 15 sh -c 'ps -o pid,rss,vsz,args -C ollama,llama-server; grep -E "MemTotal|MemAvailable|SwapTotal|SwapFree" /proc/meminfo'
# shellcheck disable=SC2016  # the $(...) belongs to the sh -c script
step apparmor-denials 20 sh -c 'journalctl -k -b --no-pager | grep -E "apparmor=\"DENIED\"" | tail -60; echo "denials this boot: $(journalctl -k -b --no-pager | grep -c "apparmor=\"DENIED\"")"'
step nebula-journal 15 journalctl -b -u nebula-runtime.service -u nebula-integrity-check.service --no-pager -n 80

# --- narration (#96) --------------------------------------------------------
if [[ $AUDIO -eq 1 ]]; then
    echo "[deck-check] the narration test plays audio three times now"
    for i in 1 2 3; do step "speech-test-$i" 180 "${AS_OP[@]}" orionx-rain --speech-test --all-engines; done
fi
step speech-status 30 "${AS_OP[@]}" orionx-rain --speech-status

# --- Cockpit sources (#197-#202), bus evidence (#189), healing (#95) --------
step optional-status 60 orionx-optional status
step heal-status 30 orionx-heal status
step heal-autonomy 15 orionx-heal autonomy
step postured-status 15 sh -c 'cat /run/orionx/posture-status.json 2>/dev/null || ls -la /run/orionx/'
step bus-tail 15 sh -c 'tail -n 40 /var/log/orionx/events.jsonl 2>/dev/null || journalctl -b -t orionx-event-broker --no-pager -n 40'

# --- Suricata memory, logquery, network (#188) -----------------------------
step suricata 20 sh -c 'systemctl show -p ActiveState,MemoryCurrent,MemoryPeak,MemoryMax suricata.service; grep -E "signatures processed|rules successfully loaded" /var/log/suricata/suricata.log 2>/dev/null | tail -3'
step logquery-summary 120 orionx-logquery -v --report summary
step logquery-scans 120 orionx-logquery --report scans
step logquery-ids 120 orionx-logquery --report ids
step network 20 sh -c 'ip -brief addr; ip route; ip neigh show | head -40; nmcli -t device status 2>/dev/null'

# --- apt (#121) -------------------------------------------------------------
step apt-evidence 180 env ORIONX_APT_EVIDENCE_DIR="$OUT" bash "$OPT/optional/apt-evidence.sh"
fi   # CHECKS_ONLY

# --- v3.5.0 release checks: PASS / FAIL / SKIP --------------------------------
# @decision DEC-PHASE13-223
# @category RELEASE
# @date 2026-12-18
# @title deck-check.sh judges the release's changes (PASS / FAIL / SKIP), not
#   only collects evidence
# @status accepted
# @rationale The owner asked for a deck check that runs by itself. Until
#   v3.5.0 this script only gathered evidence for someone to read, and the
#   issues waiting on a booted deck (#242 #244 #247 #258 #265 #232 #222) had
#   their pass criteria in prose. Each criterion is now a check here, in
#   the one deck-test script (no second checker to drift from it). A check
#   prints its evidence, and its last line is the reason. It returns 0 PASS,
#   77 SKIP (cannot judge on this deck now, says why) or anything else FAIL.
#   The verdicts go to VERDICTS.txt, and any FAIL makes the exit code 3.
#   Model answers are labelled "model:" because they are a sample of a
#   stochastic system: they pass at 2 of 3 handbook answers plus the
#   refusal. Persistence is judged across two runs through a one-line record
#   in the operator's home, the only write outside the bundle. The checks
#   never start, stop or install anything. Only --online, which the
#   operator asks for, refreshes the YARA rules. What a script cannot see
#   (a hover, a window opening) stays in CHECK-BY-EYE.txt rather than
#   being passed on structure alone.
SYSROOT="${ORIONX_DECK_CHECK_SYSROOT:-}"            # tests point this at a fake tree
OLLAMA_URL="${ORIONX_DECK_CHECK_OLLAMA:-http://127.0.0.1:11434}"
WORKBENCH_URL="${ORIONX_DECK_CHECK_WORKBENCH:-http://127.0.0.1:8787}"
BOOT_ID_FILE="${ORIONX_DECK_CHECK_BOOT_ID:-/proc/sys/kernel/random/boot_id}"
VERDICTS="$OUT/VERDICTS.txt"
: > "$VERDICTS"
NFAIL=0

# check <id> <issue> <function>: runs the function in a subshell, keeps its
# output as check-<id>.txt, records the verdict. The function's last
# non-empty line is the one-line reason.
check() {
    local id="$1" issue="$2" fn="$3" rc verdict reason
    ( "$fn" ) > "$OUT/check-$id.txt" 2>&1
    rc=$?
    case $rc in
        0) verdict=PASS ;;
        77) verdict=SKIP ;;
        *) verdict=FAIL; NFAIL=$((NFAIL + 1)) ;;
    esac
    reason="$(grep -v '^[[:space:]]*$' "$OUT/check-$id.txt" | tail -1)"
    printf '%-4s  %-5s  %-18s %s\n' "$verdict" "$issue" "$id" "${reason:-(no output)}" >> "$VERDICTS"
    echo "[deck-check] $verdict $issue $id: ${reason:-(no output)}"
}

# #242: the release identity comes from /etc/orionx-version, read only
# through its one reader (DEC-PHASE13-208; test_orionx_version.sh [4]).
release_tag() {
    ( export ORIONX_VERSION_FILE="$SYSROOT/etc/orionx-version"
      # shellcheck source=/dev/null
      . "$OPT/scripts/orionx_version.sh" 2>/dev/null && orionx_version_tag ) 2>/dev/null
}
c_release() {
    local f="$SYSROOT/etc/orionx-version" v
    cat "$f" 2>/dev/null || { echo "no $f: not an Orion-X image"; return 1; }
    v="$(release_tag)"
    [[ -n "$v" && "$v" != unknown-build ]] || { echo "no release tag (ISO_VERSION missing, or the reader $OPT/scripts/orionx_version.sh is absent)"; return 1; }
    if [[ -n "$EXPECT" && "$v" != "$EXPECT" ]]; then echo "this deck runs $v, expected $EXPECT"; return 1; fi
    echo "this deck runs $v${EXPECT:+ (as expected)}"
}

# #242: every orionx-* command on PATH answers --version with the release
# tag, run as the operator (as typed, never as root).
c_tool_versions() {
    local tag n=0 bad=0 t path out
    tag="$(release_tag)"
    [[ -n "$tag" && "$tag" != unknown-build ]] || { echo "no release tag to compare against"; return 1; }
    while IFS= read -r t; do
        path="$(command -v "$t")" || continue
        n=$((n + 1))
        out="$(timeout 20 "${AS_OP[@]}" ORIONX_NO_AUTO_SUDO=1 "$path" --version < /dev/null 2>&1 | head -3)"
        if grep -qF "$tag" <<<"$out"; then
            echo "ok    $t: $(head -1 <<<"$out")"
        else
            bad=$((bad + 1)); echo "WRONG $t: $(tr '\n' ' ' <<<"$out" | cut -c1-160)"
        fi
    done < <(compgen -c orionx- | sort -u)
    [[ $n -gt 0 ]] || { echo "no orionx-* command on PATH"; return 1; }
    [[ $bad -eq 0 ]] || { echo "$bad of $n orionx-* commands did not answer --version with $tag"; return 1; }
    echo "all $n orionx-* commands answer --version with $tag"
}

# #244: the User Guide icon exists in the menu and on the desktop, opens
# a guide that is on the deck, and that guide loads nothing from the network.
c_guide_icon() {
    local d="$SYSROOT/usr/share/applications/orionx-guide.desktop" target remote
    [[ -f "$d" ]] || { echo "no $d"; return 1; }
    grep -E '^(Name|Exec)=' "$d"
    target="$(sed -n 's/^Exec=xdg-open //p' "$d" | head -1)"
    [[ -n "$target" && -s "$SYSROOT$target" ]] || { echo "the icon opens '${target:-?}', which is not on the deck"; return 1; }
    [[ -f "$OP_HOME/Desktop/orionx-guide.desktop" ]] || { echo "no User Guide icon on $OPERATOR's desktop ($OP_HOME/Desktop)"; return 1; }
    remote="$(grep -oiE '<(script|link|img|iframe)[^>]*(src|href)="https?://[^"]*"' "$SYSROOT$target" | head -5)"
    if [[ -n "$remote" ]]; then echo "$remote"; echo "the guide loads resources from the network"; return 1; fi
    echo "menu and desktop icon open $target ($(( $(wc -c < "$SYSROOT$target") / 1024 )) KB), nothing loaded from the network"
}

# #247: the Apache-2.0 model is the one registered, its licence ships, and
# the boot-time integrity gate passed.
c_model() {
    local lic="$SYSROOT/usr/share/doc/orionx/licenses/Qwen3.5-2B" st="$SYSROOT/run/orionx/nebula-integrity.status"
    [[ -s "$lic/LICENSE" && -s "$lic/NOTICE" ]] || { echo "LICENSE or NOTICE missing in $lic"; return 1; }
    grep -q "Apache License" "$lic/LICENSE" || { echo "$lic/LICENSE is not the Apache-2.0 text"; return 1; }
    cat "$st" 2>/dev/null
    grep -q '^NEBULA_INTEGRITY=OK' "$st" 2>/dev/null || { echo "model integrity is not OK ($st)"; return 1; }
    python3 -I - "$OLLAMA_URL" <<'PY'
import json, sys, urllib.request
try:
    tags = [m["name"] for m in json.load(urllib.request.urlopen(sys.argv[1] + "/api/tags", timeout=10))["models"]]
except Exception as exc:  # noqa: BLE001 - any failure here means "runtime not answering"
    print(f"the Nebula runtime is not answering ({exc}); start it (nebula start) and run again")
    sys.exit(77)
print("registered:", tags)
old = [t for t in tags if t.startswith("qwen2.5")]
if "qwen3.5:2b-q4_K_M" not in tags or old:
    print(f"expected qwen3.5:2b-q4_K_M and no qwen2.5 model, found {tags}")
    sys.exit(1)
print("qwen3.5:2b-q4_K_M registered, Apache-2.0 LICENSE and NOTICE shipped, integrity OK")
PY
}

# #258: the handbook index matches the shipped guide and finds the facts
# for five questions from tests/nebula-eval (a model-free check).
c_handbook_index() {
    local hb="$OPT/scripts/nebula/handbook.py" db="$OPT/nebula/handbook.sqlite" g="$SYSROOT/usr/share/doc/orionx/User_Guide.md"
    [[ -s "$db" ]] || { echo "no handbook index at $db"; return 1; }
    python3 "$hb" check "$db" "$g" || { echo "the handbook was built from a different guide"; return 1; }
    python3 -I - "$db" "$OPT/scripts" <<'PY'
import re, sys
sys.path.insert(0, sys.argv[2])
from nebula import handbook
QS = [  # id, question, facts the top three passages must hold: verbatim from tests/nebula-eval/questions.json
    ("a02", "Once the deck has booted, is there a built-in self-test I can run to confirm the image is healthy?", [r"orionx-diag"]),
    ("a14", "What command opens the analyst toolbox web page, and which local port does it normally listen on?", [r"orionx-osint", r"\b8787\b"]),
    ("a18", "What is the recommended way to start a packet capture that cannot fill up the deck's memory?", [r"orionx-capture\s+start"]),
    ("a20", "yara on this image has no rules. What do I run to fetch rulesets, and where do they end up?", [r"orionx-freshen-yara", r"/opt/orionx/yara"]),
    ("a30", "In the Cockpit, which key brings up the Attack Map no matter which tab I am on?", [r"\bF3\b"]),
]
got = 0
for qid, q, must in QS:
    text = "\n".join(h["heading"] + "\n" + h["body"] for h in handbook.search(q, 3, sys.argv[1]))
    ok = all(re.search(m, text, re.I | re.S) for m in must)
    got += ok
    print(("found " if ok else "MISSED"), qid, q)
print(f"the handbook finds the facts for {got} of {len(QS)} questions")
sys.exit(0 if got == len(QS) else 1)
PY
}

# #258 (model): Nebula answers Orion questions from the handbook, through the
# same with_handbook() step as nebula chat, and refuses what the guide does
# not cover. Times the first word of the first answer.
c_nebula_answers() {
    timeout 900 python3 -I - "$OLLAMA_URL" "$OPT/nebula/handbook.sqlite" "$OPT/scripts" <<'PY'
import re, sys, time, urllib.request
sys.path.insert(0, sys.argv[3])
try:
    urllib.request.urlopen(sys.argv[1] + "/api/tags", timeout=10).read()
except Exception as exc:  # noqa: BLE001 - any failure here means "runtime not answering"
    print(f"model: the Nebula runtime is not answering ({exc}); start it (nebula start) and run again")
    sys.exit(77)
from nebula import chat
from nebula.helpers import runtime_client
runtime_client.OLLAMA_BASE_URL = sys.argv[1]   # the same runtime the reachability check used
# Verbatim from tests/nebula-eval/questions.json, and ones the reference deck
# answered right in the #247 deck check (2026-12-11, 24/30 overall; a14 was a
# miss there, so it is not used), asked with that run's options so a miss here
# is comparable to it.
QS = [
    ("a02", "Once the deck has booted, is there a built-in self-test I can run to confirm the image is healthy?", [r"orionx-diag"]),
    ("a16", "The assistant's first reply takes minutes. How do I get the model loaded into memory ahead of time?", [r"nebula\s+warmup|Warm\s+up\s+now"]),
    ("a20", "yara on this image has no rules. What do I run to fetch rulesets, and where do they end up?", [r"orionx-freshen-yara", r"/opt/orionx/yara"]),
]
REFUSE = ("u03", "What is the command to switch Nebula over to a bigger model, something like `nebula model set`?")
OPTIONS = {"temperature": 0, "seed": 7, "num_ctx": 4096, "num_predict": 400}  # tests/nebula-eval/run_eval.py
model = chat.resolve_model()
first_word = None
def ask(q):
    global first_word
    t0 = time.time()
    seen = []
    def tok(s):
        global first_word
        if not seen and s.strip():
            seen.append(1)
            if first_word is None:
                first_word = time.time() - t0
    msgs = chat._seed_history() + [{"role": "user", "content": q}]
    a = runtime_client.chat_stream(chat.with_handbook(msgs, index=sys.argv[2]), model=model, on_token=tok, options=OPTIONS)
    print(f"  ({time.time() - t0:.1f} s) {a.strip()[:400]!r}")
    return a
hits = 0
for qid, q, must in QS:
    print(f"{qid}: {q}")
    a = ask(q)
    ok = all(re.search(m, a, re.I | re.S) for m in must)
    hits += ok
    print("  ->", "answered from the handbook" if ok else "MISSED (the reference deck got this one): " + ", ".join(must))
print(f"{REFUSE[0]}: {REFUSE[1]}")
refused = chat.REFUSAL_LINE.rstrip(".").lower() in ask(REFUSE[1]).lower()
print("  ->", "refused" if refused else "DID NOT REFUSE (invented an answer?)")
fw = f"{first_word:.1f} s" if first_word is not None else "?"
verdict = hits >= 2 and refused
print(f"model {model}: {hits} of {len(QS)} Orion answers from the handbook, refusal {'held' if refused else 'FAILED'}, first word {fw}")
sys.exit(0 if verdict else 1)
PY
}

# #265: the runner's prompt cache is capped (LLAMA_ARG_CACHE_RAM=512) in the
# unit and in the running llama-server, and its RSS stays bounded after the
# questions above.
c_cache_cap() {
    local env pid rss
    env="$(systemctl show -p Environment nebula-runtime.service 2>/dev/null)"
    echo "$env"
    grep -q 'LLAMA_ARG_CACHE_RAM=512' <<<"$env" || { echo "nebula-runtime.service has no LLAMA_ARG_CACHE_RAM=512"; return 1; }
    read -r pid rss < <(ps -o pid=,rss= -C llama-server 2>/dev/null | sort -k2 -n | tail -1)
    if [[ ! "$pid" =~ ^[0-9]+$ ]]; then echo "the cap is set in the unit; no llama-server running to measure (model not loaded)"; return 77; fi
    grep -q '^LLAMA_ARG_CACHE_RAM=512$' < <(tr '\0' '\n' < "$SYSROOT/proc/$pid/environ" 2>/dev/null) \
        || { echo "llama-server (pid $pid) runs without LLAMA_ARG_CACHE_RAM=512"; return 1; }
    # 1455 MB loaded on the reference deck + the 512 MiB cap + margin.
    if [[ "$rss" -gt 2300000 ]]; then echo "llama-server RSS $((rss / 1024)) MB, over 2250 MB"; return 1; fi
    echo "cap set in the unit and in llama-server (pid $pid); RSS $((rss / 1024)) MB after the questions"
}

# #232: the page is Vantage, the Workbench lists it, the Cockpit button says
# Open Vantage, and a running Workbench serves it.
c_vantage() {
    local page="$OPT/osint/network/index.html" btn="$OPT/scripts/cockpit_tabs/sections/net_picture.py" served
    grep -m1 '<title>' "$page" 2>/dev/null
    grep -q '<title>[^<]*Vantage' "$page" 2>/dev/null || { echo "$page is not the Vantage page"; return 1; }
    grep -q '"name": "Vantage"' "$OPT/osint/links.json" 2>/dev/null || { echo "the Workbench catalogue has no Vantage tile"; return 1; }
    grep -q 'PAGE_BUTTON = "Open Vantage"' "$btn" 2>/dev/null || { echo "the Cockpit's button is not 'Open Vantage' ($btn)"; return 1; }
    served="$(python3 -I - "$WORKBENCH_URL/network/" <<'PY'
import sys, urllib.request
try:
    body = urllib.request.urlopen(sys.argv[1], timeout=5).read().decode("utf-8", "replace")
    print("served" if "Vantage" in body else "wrong")
except Exception:  # noqa: BLE001 - not running is a normal state
    print("down")
PY
)"
    case "$served" in
        served) echo "Vantage: page, Workbench tile, Cockpit button, and served by the running Workbench" ;;
        down) echo "Vantage: page, Workbench tile and Cockpit button (Workbench not running, page not fetched)" ;;
        *) echo "the running Workbench serves something other than Vantage at /network/"; return 1 ;;
    esac
}

# #222: a Suricata start no longer posts "could NOT be verified".
c_suricata_verify() {
    local hits state
    # This boot only: /var/log is on the persistence volume, so its files
    # hold earlier boots too; the journal (-b) and /run do not.
    hits="$( { journalctl -b --no-pager 2>/dev/null; cat "$SYSROOT/run/orionx/events.jsonl" 2>/dev/null; } | grep -i 'could NOT be verified' | tail -3)"
    if [[ -n "$hits" ]]; then echo "$hits"; echo "a capture start was reported as NOT verified this boot"; return 1; fi
    state="$(systemctl show -p ActiveState --value suricata.service 2>/dev/null)"
    if [[ "$state" == active ]] || journalctl -b -u suricata.service --no-pager 2>/dev/null | grep -q 'Engine started'; then
        echo "Suricata started this boot (state ${state:-?}) with no false 'could NOT be verified'"
    else
        echo "Suricata has not run this boot (Tier 0?); raise the tier to Tier 1 and run again"; return 77
    fi
}

# Boot health: nothing failed, nothing denied.
c_failed_units() {
    local f
    f="$(systemctl --failed --no-legend --plain 2>/dev/null | grep -v '^[[:space:]]*$' || true)"
    if [[ -n "$f" ]]; then echo "$f"; echo "$(wc -l <<<"$f" | tr -d ' ') failed unit(s): $(awk '{print $1}' <<<"$f" | tr '\n' ' ')"; return 1; fi
    echo "no failed units"
}
c_apparmor() {
    local n
    n="$(journalctl -k -b --no-pager 2>/dev/null | grep -c 'apparmor="DENIED"')"
    if [[ "${n:-0}" -gt 0 ]]; then journalctl -k -b --no-pager | grep 'apparmor="DENIED"' | tail -5; echo "$n AppArmor denials this boot"; return 1; fi
    echo "no AppArmor denials this boot"
}

# Persistence (DEC-PHASE13-222): the volume is mounted, and a record written
# by an earlier boot is still in the operator's home. Each run appends one
# line per boot: boot id, time, entry, boot time.
c_persistence() {
    local cmdline entry boot_id log mounted bt prev records
    cmdline="$(cat "$SYSROOT/proc/cmdline" 2>/dev/null)"
    if grep -qw persistence <<<"$cmdline"; then entry=persistence; else entry=amnesic; fi
    boot_id="$(cat "$BOOT_ID_FILE" 2>/dev/null)"
    log="$OP_HOME/.local/state/orionx/deck-check-boots.log"
    bt="$(systemd-analyze time 2>/dev/null | head -1 | sed 's/^Startup finished in //')"
    mounted="$(lsblk -rno LABEL,MOUNTPOINTS 2>/dev/null | awk '$1=="persistence" && $2!="" {print $2}' | head -1)"
    # The record lives in the operator's home, so only the operator reads or
    # writes it: root would follow a symlink planted there.
    records="$("${AS_OP[@]}" cat "$log" 2>/dev/null)"
    prev="$(grep -v "^${boot_id:-none} " <<<"$records" | grep ' entry=persistence ' | tail -1)"
    if [[ -n "$boot_id" ]] && ! grep -q "^$boot_id " <<<"$records"; then
        # shellcheck disable=SC2016  # $1/$2 belong to the inner sh
        "${AS_OP[@]}" sh -c 'mkdir -p "$(dirname "$1")" && printf "%s\n" "$2" >> "$1"' _ "$log" \
            "$boot_id $(date -u +%Y-%m-%dT%H:%M:%SZ) entry=$entry boot: ${bt:-?}"
        records="$("${AS_OP[@]}" cat "$log" 2>/dev/null)"
    fi
    echo "boot entry: $entry; volume: ${mounted:-not mounted}"
    echo "boots recorded on this stick ($log):"
    # shellcheck disable=SC2001  # indent every line
    sed 's/^/  /' <<<"$records"
    if [[ $entry == amnesic ]]; then
        [[ -z "$mounted" ]] || { echo "the amnesic entry mounted the persistence volume at $mounted"; return 1; }
        echo "amnesic entry: nothing to keep (this boot's time is recorded only in RAM)"; return 77
    fi
    [[ -n "$mounted" ]] || { echo "persistence entry, but no volume labelled 'persistence' is mounted"; return 1; }
    [[ -n "$prev" ]] || { echo "first run on this stick: reboot with the same entry and run again"; return 77; }
    echo "a record from an earlier boot survived the reboot (${prev:0:8}…), volume at $mounted"
}

# #241 (--online): each YARA ruleset reports OK or FAILED and reversinglabs
# follows its develop branch.
c_yara_online() {
    local out
    out="$(timeout 900 orionx-freshen-yara 2>&1)"; echo "$out" | tail -15
    grep -qE '^  FAILED' <<<"$out" && { echo "a ruleset FAILED (see above)"; return 1; }
    grep -qE '^  OK +.*reversinglabs' <<<"$out" || { echo "reversinglabs is not reported OK"; return 1; }
    echo "every YARA ruleset reported OK, reversinglabs included"
}

echo "[deck-check] release checks"
check release "#242" c_release
check tool-versions "#242" c_tool_versions
check guide-icon "#244" c_guide_icon
check model "#247" c_model
check handbook-index "#258" c_handbook_index
check nebula-answers "#258" c_nebula_answers
check cache-cap "#265" c_cache_cap
check vantage "#232" c_vantage
check suricata-verify "#222" c_suricata_verify
check failed-units "boot" c_failed_units
check apparmor "boot" c_apparmor
check persistence "#277" c_persistence
if [[ $ONLINE -eq 1 ]]; then check yara-online "#241" c_yara_online; fi

cat > "$OUT/CHECK-BY-EYE.txt" <<'EOF'
Things this script cannot see. Note what you find next to each and add the
file to the tarball, or write it on the issue.

[ ] Desktop: no password box after 10 minutes idle (#76/#78).
[ ] Cockpit Tools tab: tools grouped (network, malware, comms, deck); each
    shows installed/active/health; install and uninstall work from the tab.
    If the wizard set a password, they ask for it once (polkit remembers it
    ~5 min); if not, they ask nothing (#197-#199, #203).
[ ] Wizard set a password: `sudo -n true` fails, `sudo orionx-diag` runs
    without a prompt, `pkexec true` asks (#203). Note which you saw.
[ ] Cockpit header: the deck verdict (NOMINAL/BUSY/WATCH/...) changes while an
    optional install runs, and the TASKS strip shows it (#202).
[ ] LIVE: memory/disk/battery marks; a resource crossing flashes (#202).
[ ] Settings drawer: the engine group matches `orionx-heal autonomy` after a
    reboot (#95, #201).
[ ] Workbench: optional tools show state; "Manage in Cockpit" opens the tab (#200).
[ ] DEFENSIVE ACTIONS pane reads well at the deck's resolution (#126).
[ ] Network panel / Workbench Vantage: host count, local/internet split,
    vendors (#93); the embedded Activity part draws, follows the window (#232). Gateway probes against the home router (#94).
[ ] From another host: `nmap <deck>`; then the scanner appears in the Cockpit
    and the Attack Map, and in logquery-scans (re-run this script) (#127/#128).
[ ] Narration: spoken alerts arrive in time, not dropped (#96).

v3.5.0 (VERDICTS.txt judges the rest):
[ ] Every Orion-X window shows the release tag; hovering it shows the
    commit and build details (#242).
[ ] Double-clicking the User Guide icon, network unplugged, opens the guide
    in the browser (#244).
[ ] Cockpit just after login reads "reading..." until its first probe, not
    red DEGRADED/DOWN; Zeek reads "starting" before its first log at Tier 1
    and "not running" at Tier 0 (#222).
[ ] After a wizard rename, Log Out names the new account (#222).
[ ] Mesh, if you use it: after `sudo orionx-mesh leave` the Cockpit's Mesh
    tab reads NOT JOINED, not stale (#241).
[ ] Persistence: does the deck feel slower on the persistence entry? Run
    this script once on each entry: deck-check-boots.log lists both times.
EOF

# Ownership: the bundle belongs to the operator who will attach it.
TARBALL="$OUT_PARENT/orionx-deck-check-$STAMP.tar.gz"
# The apt-evidence tarball was written inside $OUT, so it travels along.
if tar -czf "$TARBALL" -C "$OUT_PARENT" "orionx-deck-check-$STAMP"; then
    chown -R "$OPERATOR": "$OUT" "$TARBALL" 2>/dev/null || true
    echo
    echo "[deck-check] steps:"; sed 's/^/  /' "$SUMMARY"
    echo "[deck-check] verdicts ($NFAIL failed):"; sed 's/^/  /' "$VERDICTS"
    echo "[deck-check] by eye: $OUT/CHECK-BY-EYE.txt"
    echo "$TARBALL"
    [[ $NFAIL -eq 0 ]] && exit 0
    exit 3
fi
echo "deck-check: could not write $TARBALL" >&2
exit 1
