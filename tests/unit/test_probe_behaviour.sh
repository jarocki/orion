#!/usr/bin/env bash
# shellcheck shell=bash
#
# #40 / #78 (DEC-PHASE13-067): what the in-guest CI probes report, and how
# the host-side tests judge it. Runs the real probes with stubbed system
# commands, and the real host tests against a fake QEMU harness that "boots"
# a fixture serial log (lines end in \r\n, as the tty writes them).
#
# Not covered here: a real boot. The probes' delivery and timing were
# measured on the v3.1.6 ISO (excerpt on #40);
# the QEMU job on the PR is the end-to-end proof.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LIB="$ROOT/iso/config/includes.chroot/usr/lib/orionx"
PASS=0; FAIL=0
pass() { echo "  PASS: $1"; PASS=$((PASS+1)); }
fail() { echo "  FAIL: $1"; echo "        ${2:-}"; FAIL=$((FAIL+1)); }
has() { grep -qF -- "$2" <<<"$1"; }
check() { if has "$2" "$3"; then pass "$1"; else fail "$1" "no '$3' in: $(tr '\n' '|' <<<"$2")"; fi; }

T="$ROOT/tmp/test-probe-behaviour.$$"
mkdir -p "$T"
# shellcheck disable=SC2329  # run by the EXIT trap
cleanup() { rm -rf "$T"; }
trap cleanup EXIT

# ---------------------------------------------------------------------------
# Stubs: each reads its answers from files under $S, so a case is a few touches.
# ---------------------------------------------------------------------------
S="$T/state"; B="$T/bin"
mkdir -p "$B"
cat > "$B/systemctl" <<'EOF'
#!/bin/bash
# is-active / is-enabled <unit>; show -p ActiveEnterTimestampMonotonic --value <unit>; cat <unit>
if [[ "$1" == is-active && -f "$S/is-active.$2.flip" ]]; then
    n=$(( $(cat "$S/flip-count") + 1 )); echo "$n" > "$S/flip-count"
    (( n >= 3 )) && echo active > "$S/is-active.$2"
fi
case "$1" in
    list-jobs) exit 0 ;;
    is-active|is-enabled) f="$S/$1.$2" ;;
    show) f="$S/mono.${*: -1}" ;;
    *) exit 1 ;;
esac
[[ -f "$f" ]] && cat "$f" && exit 0
exit 3
EOF
cat > "$B/pgrep" <<'EOF'
#!/bin/bash
# pgrep -u <user> -x xfce4-session | pgrep -u <user> -x <desktop proc> | pgrep -x <name>
if [[ "$1" == "-u" ]]; then
    [[ "${*: -1}" == xfce4-session ]] && { [[ -f "$S/session.$2" ]]; exit; }
    [[ -f "$S/proc.$2.${*: -1}" ]]; exit
fi
[[ -f "$S/running.$2" ]]
EOF
# sleep: really sleeps; with $S/grow, each call also takes 50000 kB more
# (MemAvailable shrinks), so "RAM still growing" is a real path.
cat > "$B/sleep" <<'EOF'
#!/bin/bash
/bin/sleep "$1"
if [[ -f "$S/grow" ]]; then
    awk '/^MemAvailable:/ {$2 = $2 - 50000} {print}' "$S/../meminfo" > "$S/../meminfo.new" && mv "$S/../meminfo.new" "$S/../meminfo"
fi
EOF
cat > "$B/dpkg-query" <<'EOF'
#!/bin/bash
pkg="${*: -1}"; [[ -f "$S/installed.$pkg" ]] && printf 'install ok installed'
exit 0
EOF
printf '#!/bin/bash\ncat "$S/virt" 2>/dev/null || echo none\n' > "$B/systemd-detect-virt"
printf '#!/bin/bash\necho 1000\n' > "$B/id"
# getent passwd <uid>: $S/passwd.<uid> when the account exists (DEC-PHASE13-076).
printf '#!/bin/bash\n[[ "$1" == passwd && -f "$S/passwd.$2" ]] && cat "$S/passwd.$2" && exit 0\nexit 2\n' > "$B/getent"
printf '#!/bin/bash\nshift; exec "$@"\n' > "$B/timeout"          # the guest has coreutils timeout
printf '#!/bin/bash\necho "3: wg0: <POINTOPOINT,NOARP,UP> mtu 1420 state UNKNOWN"\n' > "$B/ip"
chmod +x "$B"/*

reset_state() {
    rm -rf "$S"; mkdir -p "$S" "$T/net"
    rm -f "$T/net/wg0" "$T/mesh.state"
    printf 'ollama (enforce)\nnebula-mcp (enforce)\nwireguard (enforce)\ntshark (enforce)\n' > "$T/aa"
    echo "BOOT_IMAGE=/live/vmlinuz boot=live live-config.username=orionx-operator" > "$T/cmdline"
    # A healthy stock deck: mesh not joined, desktop up, no locker.
    echo inactive > "$S/is-active.orionx-mesh-beacon.service"
    echo enabled > "$S/is-enabled.orionx-mesh-discover.timer"
    echo active > "$S/is-active.graphical.target"
    touch "$S/session.orionx-operator"
    for p in xfce4-panel wrapper-2.0 xfdesktop nm-applet; do touch "$S/proc.orionx-operator.$p"; done
}

verify() {
    S="$S" PATH="$B:$PATH" ORIONX_PROBE_LIB="$LIB/probe-lib.sh" ORIONX_AA_KERNEL_PROFILES="$T/aa" \
        ORIONX_PROBE_SYSFS_NET="$T/net" ORIONX_PROBE_CMDLINE="$T/cmdline" ORIONX_PROBE_MESH_STATE="$T/mesh.state" \
        ORIONX_PROBE_SESSION_WAIT=1 ORIONX_PROBE_TARGET_WAIT=1 ORIONX_PROBE_POLL=0.2 bash "$LIB/runtime-verify.sh" 2>&1
}

echo "[runtime-verify.sh]"
reset_state; OUT="$(verify)"
check "stock deck, no wg0: mesh_iface_up passes (opt-in)" "$OUT" "mesh_iface_up=PASS (no wg0: mesh not joined, opt-in)"
check "stock deck: a beacon skipped by its condition passes" "$OUT" "mesh_beacon_active=PASS (inactive)"
check "graphical.target active passes" "$OUT" "graphical_target=PASS (active)"
check "the autologin desktop is found" "$OUT" "desktop_session=PASS (xfce4-session running for orionx-operator)"
check "no screen locker passes" "$OUT" "no_screen_locker=PASS"
check "the sentinel block is framed" "$OUT" "ORIONX_VERIFY_BEGIN"
check "the sentinel block ends with a verdict" "$OUT" "ORIONX_VERIFY_END: overall="

reset_state; echo failed > "$S/is-active.orionx-mesh-beacon.service"; OUT="$(verify)"
check "no wg0 but a FAILED beacon still fails" "$OUT" "mesh_beacon_active=FAIL (failed)"

# #241 (DEC-PHASE13-217): on a joined deck the beacon is a oneshot between
# timer runs, so "inactive" is normal; its timer and its last result decide.
reset_state; touch "$T/net/wg0"; echo active > "$S/is-active.orionx-mesh-discover.timer"; OUT="$(verify)"
check "joined (wg0): the link state is read" "$OUT" "mesh_iface_up=PASS"
check "joined (wg0): an inactive beacon with its timer active passes" "$OUT" \
    "mesh_beacon_active=PASS (beacon inactive, orionx-mesh-discover.timer active, discovery mode)"
reset_state; touch "$T/net/wg0"; OUT="$(verify)"
check "joined (wg0), discovery mode: no beacon timer fails" "$OUT" \
    "mesh_beacon_active=FAIL (beacon inactive, orionx-mesh-discover.timer unknown, discovery mode)"
reset_state; touch "$T/net/wg0"; echo active > "$S/is-active.orionx-mesh-discover.timer"
echo failed > "$S/is-active.orionx-mesh-beacon.service"; OUT="$(verify)"
check "joined (wg0): a failed beacon fails even with its timer active" "$OUT" \
    "mesh_beacon_active=FAIL (beacon failed, orionx-mesh-discover.timer active, discovery mode)"
reset_state; touch "$T/net/wg0"; printf '{\n  "mode": "config"\n}\n' > "$T/mesh.state"; OUT="$(verify)"
check "joined (wg0), --config mode: no timer by design, beacon not failed passes" "$OUT" \
    "mesh_beacon_active=PASS (beacon inactive, orionx-mesh-discover.timer unknown, config mode)"
reset_state; touch "$T/net/wg0"; printf '{\n  "mode": "config"\n}\n' > "$T/mesh.state"
echo failed > "$S/is-active.orionx-mesh-beacon.service"; OUT="$(verify)"
check "joined (wg0), --config mode: a failed beacon still fails" "$OUT" "mesh_beacon_active=FAIL (beacon failed"

# #78 definition of done, at unit level: an image with light-locker back fails.
reset_state; touch "$S/installed.light-locker"; OUT="$(verify)"
check "light-locker installed fails the gate" "$OUT" "no_screen_locker=FAIL (found: light-locker(installed))"
check "... and the overall verdict" "$OUT" "ORIONX_VERIFY_END: overall=FAIL"
reset_state; touch "$S/running.xscreensaver"; OUT="$(verify)"
check "a running xscreensaver fails" "$OUT" "no_screen_locker=FAIL (found: xscreensaver(running))"

reset_state; rm -f "$S/session.orionx-operator"; echo inactive > "$S/is-active.graphical.target"; OUT="$(verify)"
check "no desktop by the deadline fails, saying how long it waited" "$OUT" "desktop_session=FAIL (no xfce4-session for orionx-operator after 1s)"
check "graphical.target not reached fails, saying how long it waited" "$OUT" "graphical_target=FAIL (inactive after 1s; queued jobs: none)"

# DEC-PHASE13-129: the target is reached a few seconds after the probe starts
# (CI run 47030456599: multi-user at 298 s, display manager at ~311 s). The
# stub flips it to active on the third is-active call.
reset_state; echo inactive > "$S/is-active.graphical.target"; echo 0 > "$S/flip-count"
cat > "$S/is-active.graphical.target.flip" <<'FLIP'
FLIP
OUT="$(S="$S" PATH="$B:$PATH" ORIONX_PROBE_LIB="$LIB/probe-lib.sh" ORIONX_AA_KERNEL_PROFILES="$T/aa" \
    ORIONX_PROBE_SYSFS_NET="$T/net" ORIONX_PROBE_CMDLINE="$T/cmdline" \
    ORIONX_PROBE_SESSION_WAIT=1 ORIONX_PROBE_TARGET_WAIT=5 ORIONX_PROBE_POLL=0.2 bash "$LIB/runtime-verify.sh" 2>&1)"
check "graphical.target reached during the wait passes" "$OUT" "graphical_target=PASS (active after waiting"
[[ "$(cat "$S/flip-count")" -ge 3 ]] && pass "... after polling (is-active read $(cat "$S/flip-count") times)" || fail "polling" "is-active read $(cat "$S/flip-count") times"
order="$(grep -oE 'ORIONX_VERIFY: (desktop_session|graphical_target)' <<<"$OUT" | tr '\n' ' ')"
[[ "$order" == "ORIONX_VERIFY: desktop_session ORIONX_VERIFY: graphical_target " ]] \
    && pass "graphical_target is read after the desktop wait" || fail "assertion order" "$order"

reset_state; echo "boot=live live-config.username=alice quiet" > "$T/cmdline"; OUT="$(verify)"
check "the session is looked for under live-config.username" "$OUT" "desktop_session=FAIL (no xfce4-session for alice"
touch "$S/session.alice"; OUT="$(verify)"
check "... and found there" "$OUT" "desktop_session=PASS (xfce4-session running for alice)"

# DEC-PHASE13-099: after a wizard rename the autologin desktop belongs to
# uid 1000's new name, not to live-config.username.
reset_state; echo "john:x:1000:1000::/home/john:/bin/bash" > "$S/passwd.1000"; touch "$S/session.john"; OUT="$(verify)"
check "a renamed operator (uid 1000) is the account whose desktop is looked for" "$OUT" "desktop_session=PASS (xfce4-session running for john)"

echo "[perf-measure.sh]"
perf() {
    S="$S" PATH="$B:$PATH" ORIONX_PROBE_LIB="$LIB/probe-lib.sh" ORIONX_PROBE_CMDLINE="$T/cmdline" \
        ORIONX_PROBE_MEMINFO="$T/meminfo" ORIONX_PROBE_SESSION_WAIT=1 ORIONX_PROBE_POLL=0.2 \
        ORIONX_PROBE_READY_WAIT=1 ORIONX_PROBE_STABLE_WAIT=1 ORIONX_PROBE_STABLE_STEP=0.2 \
        bash "$LIB/perf-measure.sh" 2>&1
}
reset_state; echo qemu > "$S/virt"
echo 319201873 > "$S/mono.multi-user.target"; echo 296931446 > "$S/mono.user@1000.service"
printf 'MemTotal:        4002436 kB\nMemFree:  100 kB\nMemAvailable:    3287720 kB\n' > "$T/meminfo"
OUT="$(perf)"
check "reports the virtualisation" "$OUT" "ORIONX_PERF: virt=qemu"
check "reports when multi-user.target was reached" "$OUT" "ORIONX_PERF: multi_user_seconds=319"
check "boot time is the desktop session's start" "$OUT" "ORIONX_PERF: boot_time_seconds=296"
check "idle RAM is MemTotal - MemAvailable" "$OUT" "ORIONX_PERF: idle_ram_bytes=$(( (4002436 - 3287720) * 1024 ))"
check "where the RAM went is reported with it (meminfo breakdown)" "$OUT" "ORIONX_PERF: mem_detail_kb=MemTotal=4002436 MemFree=100 MemAvailable=3287720"
check "the guest reports and does not judge" "$OUT" "ORIONX_PERF_END: overall=REPORTED"
check "every desktop process running: desktop_ready=yes" "$OUT" "ORIONX_PERF: desktop_ready=yes (xfce4-panel wrapper-2.0 xfdesktop nm-applet running after"
check "unchanging RAM: ram_settled=yes" "$OUT" "ORIONX_PERF: ram_settled=yes (changed 0 kB in 0.2s"
# #216's false pass (DEC-PHASE13-069): the panel plugins had not started yet.
rm -f "$S/proc.orionx-operator.wrapper-2.0"; OUT="$(perf)"
check "panel plugins not yet running: desktop_ready=no, naming them" "$OUT" "ORIONX_PERF: desktop_ready=no (not running after 1s: wrapper-2.0)"
touch "$S/proc.orionx-operator.wrapper-2.0" "$S/grow"; OUT="$(perf)"
check "RAM growing 50000 kB per reading: ram_settled=no" "$OUT" "ORIONX_PERF: ram_settled=no (still changing more than 16384 kB per 0.2s after 1s)"
check "... and the RAM read is the grown one" "$OUT" "ORIONX_PERF: idle_ram_bytes="
rm -f "$S/grow"
printf 'MemTotal:        4002436 kB\nMemFree:  100 kB\nMemAvailable:    3287720 kB\n' > "$T/meminfo"
if grep -qE 'THRESHOLD|-lt [0-9]{2}' "$LIB/perf-measure.sh"; then fail "perf-measure.sh holds no thresholds" "found one"; else pass "perf-measure.sh holds no thresholds (the host test is the authority)"; fi
rm -f "$S/session.orionx-operator"; OUT="$(perf)"
check "no desktop: boot time says why it is missing" "$OUT" "boot_time_seconds=none (no desktop session for orionx-operator after 1s)"
check "no desktop: desktop_ready=no" "$OUT" "ORIONX_PERF: desktop_ready=no (no desktop session)"

# ---------------------------------------------------------------------------
# Host-side tests against a fake harness. The fake "boots" $FIXTURE: it writes
# the serial log the real harness would, then runs the post-boot helper.
# ---------------------------------------------------------------------------
H="$T/repo"
mkdir -p "$H/tests/integration" "$H/scripts" "$H/iso" "$H/output"
cp "$ROOT/tests/integration/test-w7-5-performance.sh" "$ROOT/tests/integration/test-w7-4-b-runtime-verify.sh" "$H/tests/integration/"
cat > "$H/scripts/qemu-boot-test.sh" <<'EOF'
#!/bin/bash
root="$(cd "$(dirname "$0")/.." && pwd)"
while [[ $# -gt 0 ]]; do [[ "$1" == --post-boot-script ]] && helper="$2"; shift; done
sleep 1                                     # the log must be newer than the helper
d="$root/tmp/qemu-artifacts/fake"; mkdir -p "$d"; cp "$FIXTURE" "$d/serial-bios.log"
bash "$helper" fake "$d/serial-bios.log"
EOF
head -c 1024 /dev/zero > "$H/output/fake.iso"
crlf() { printf '%s\r\n' "$@"; }
host() {  # <test file> <fixture> -> output; exit code in $RC
    OUT="$(FIXTURE="$2" ISO="$H/output/fake.iso" PERF_WAIT=5 VERIFY_WAIT=5 bash "$H/tests/integration/$1" 2>&1)"; RC=$?
    rm -rf "$H/tmp/qemu-artifacts"
}

echo "[test-w7-5-performance.sh, fake harness]"
crlf "[  319.9] noise" ORIONX_PERF_BEGIN "ORIONX_PERF: virt=qemu" "ORIONX_PERF: multi_user_seconds=319" \
     "ORIONX_PERF: boot_time_seconds=296" "ORIONX_PERF: desktop_ready=yes (xfce4-panel wrapper-2.0 xfdesktop nm-applet running after 40s)" \
     "ORIONX_PERF: ram_settled=yes (changed 812 kB in 15s, after 15s)" \
     "ORIONX_PERF: idle_ram_bytes=1145085952" "ORIONX_PERF_END: overall=REPORTED" > "$T/tcg.log"
host test-w7-5-performance.sh "$T/tcg.log"
check "TCG: boot time recorded, not judged" "$OUT" "boot_time_seconds=296 recorded (TCG emulation: not judged against 90s)"
check "values are read through the tty's \\r; #217's settled 1,145 MB is within 1.25 GiB" "$OUT" "idle_ram_bytes=1145085952 < 1342177280 (1.25 GiB) [PASS]"
if grep -q '^\[FAIL\]' <<<"$OUT"; then fail "TCG fixture: no failures" "$(grep '^\[FAIL\]' <<<"$OUT")"; else pass "TCG fixture: no failures"; fi
check "the ISO is measured (1024-byte fixture)" "$OUT" "iso_size_bytes=1024 < 4294967296 (4 GiB) [PASS]"
crlf ORIONX_PERF_BEGIN "ORIONX_PERF: virt=kvm" "ORIONX_PERF: boot_time_seconds=120" \
     "ORIONX_PERF: desktop_ready=yes (x)" "ORIONX_PERF: ram_settled=yes (x)" \
     "ORIONX_PERF: idle_ram_bytes=1400000000" "ORIONX_PERF_END: overall=REPORTED" > "$T/kvm.log"
host test-w7-5-performance.sh "$T/kvm.log"
check "KVM: a slow boot is judged and fails" "$OUT" "boot_time_seconds=120 >= 90s threshold"
check "RAM over 1.25 GiB fails" "$OUT" "idle_ram_bytes=1400000000 >= 1342177280 (1.25 GiB) threshold"
if [[ $RC -ne 0 ]]; then pass "... and the test exits non-zero ($RC)"; else fail "KVM fixture exits non-zero" "rc=$RC"; fi
# A low reading of a half-started desktop (#216's 731 MB) must not pass.
crlf ORIONX_PERF_BEGIN "ORIONX_PERF: virt=qemu" "ORIONX_PERF: boot_time_seconds=302" \
     "ORIONX_PERF: desktop_ready=no (not running after 300s: wrapper-2.0)" "ORIONX_PERF: ram_settled=yes (x)" \
     "ORIONX_PERF: idle_ram_bytes=731459584" "ORIONX_PERF_END: overall=REPORTED" > "$T/early.log"
host test-w7-5-performance.sh "$T/early.log"
check "read before the desktop finished starting: not judged, fails" "$OUT" "idle_ram_bytes=731459584 not judged: read before the desktop finished starting"
if [[ $RC -ne 0 ]]; then pass "... and the test exits non-zero"; else fail "early fixture exits non-zero" "rc=$RC"; fi
crlf ORIONX_PERF_BEGIN "ORIONX_PERF: virt=qemu" "ORIONX_PERF: boot_time_seconds=302" "ORIONX_PERF: desktop_ready=yes (x)" \
     "ORIONX_PERF: ram_settled=no (still changing more than 16384 kB per 15s after 180s)" \
     "ORIONX_PERF: idle_ram_bytes=900000000" "ORIONX_PERF_END: overall=REPORTED" > "$T/growing.log"
host test-w7-5-performance.sh "$T/growing.log"
check "RAM still growing: not judged, fails" "$OUT" "idle_ram_bytes=900000000 not judged: RAM was still growing"
crlf ORIONX_PERF_BEGIN "ORIONX_PERF: virt=qemu" "ORIONX_PERF: boot_time_seconds=302" \
     "ORIONX_PERF: idle_ram_bytes=900000000" "ORIONX_PERF_END: overall=REPORTED" > "$T/oldprobe.log"
host test-w7-5-performance.sh "$T/oldprobe.log"
check "a probe that does not say the desktop was ready is not judged" "$OUT" "desktop_ready=missing"
crlf ORIONX_PERF_BEGIN "ORIONX_PERF: virt=qemu" "ORIONX_PERF: boot_time_seconds=none (no desktop session for orionx-operator after 300s)" \
     "ORIONX_PERF: idle_ram_bytes=700000000" "ORIONX_PERF_END: overall=REPORTED" > "$T/nodesk.log"
host test-w7-5-performance.sh "$T/nodesk.log"
check "no desktop: boot time fails as not measured" "$OUT" "boot_time_seconds not measured"

echo "[test-w7-4-b-runtime-verify.sh, fake harness]"
names="mesh_iface_up mesh_beacon_active mesh_discover_enabled matrix_synapse_state apparmor_enforcing zeek_unit_staged graphical_target desktop_session no_screen_locker"
{ crlf ORIONX_VERIFY_BEGIN; for n in $names; do crlf "ORIONX_VERIFY: $n=PASS"; done; crlf "ORIONX_VERIFY_END: overall=PASS"; } > "$T/v-ok.log"
host test-w7-4-b-runtime-verify.sh "$T/v-ok.log"
check "every assertion PASS: the gate passes" "$OUT" "All serial logs show ORIONX_VERIFY_END: overall=PASS"
if [[ $RC -eq 0 ]]; then pass "... exit 0"; else fail "all-PASS fixture exits 0" "rc=$RC $(grep FAIL <<<"$OUT")"; fi
{ crlf ORIONX_VERIFY_BEGIN; for n in $names; do [[ $n == desktop_session ]] || crlf "ORIONX_VERIFY: $n=PASS"; done; crlf "ORIONX_VERIFY_END: overall=PASS"; } > "$T/v-miss.log"
host test-w7-4-b-runtime-verify.sh "$T/v-miss.log"
check "a probe without the session check fails the gate" "$OUT" "assertion sentinel missing: desktop_session"
{ crlf ORIONX_VERIFY_BEGIN; for n in $names; do [[ $n == no_screen_locker ]] && crlf "ORIONX_VERIFY: $n=FAIL (found: light-locker(installed))" || crlf "ORIONX_VERIFY: $n=PASS"; done; crlf "ORIONX_VERIFY_END: overall=FAIL"; } > "$T/v-lock.log"
host test-w7-4-b-runtime-verify.sh "$T/v-lock.log"
check "a screen locker fails the gate" "$OUT" "assertion FAIL: no_screen_locker"
if [[ $RC -ne 0 ]]; then pass "... and the test exits non-zero"; else fail "locker fixture exits non-zero" "rc=$RC"; fi

echo ""
echo "Results: ${PASS} passed, ${FAIL} failed"
[[ $FAIL -eq 0 ]]
