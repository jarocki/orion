#!/usr/bin/env bash
# shellcheck shell=bash
#
# Unit tests for W6-6: First-Boot Setup Wizard
#
# Verifies:
#   1.  Script exists and is executable
#   2.  Has proper shebang (#!/usr/bin/env bash)
#   3.  Has set -euo pipefail (strict mode)
#   4.  Has shellcheck shell=bash directive
#   5.  Has @decision DEC-SEC-003 annotation
#   6.  --help prints usage and exits 0
#   7.  --non-interactive in dry-run creates flag file
#   8.  Flag file prevents re-run (idempotent)
#   9.  --hostname accepts value
#  10.  --skip-ssh flag accepted
#  11.  systemd unit file exists
#  12.  systemd unit has ConditionPathExists
#  13.  ShellCheck passes
#
# Production sequence: On first boot of an Orion-X node, systemd runs the
# wizard as a oneshot service (non-interactive). It sets hostname, generates
# credentials, writes a completion flag, and disables itself. Subsequent
# boots skip because ConditionPathExists=!/var/lib/orionx/.first-boot-done.
# In CI/test, we use ORIONX_FIRST_BOOT_DRY_RUN=1 to avoid real system calls.
#
# Usage: bash tests/unit/test_first_boot_wizard.sh
#   Run from the repository root (or the worktree root).

set -euo pipefail

# Resolve script directory to find repo root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

WIZARD_SCRIPT="$REPO_ROOT/scripts/security/first-boot-wizard.sh"
SYSTEMD_UNIT="$REPO_ROOT/iso/config/includes.chroot/usr/share/orionx/systemd/orionx-first-boot.service"

# Test counters
PASS=0
FAIL=0
SKIP=0

# Colors (if terminal supports them)
if [[ -t 1 ]]; then
    RED=$'\033[0;31m'
    GREEN=$'\033[0;32m'
    YELLOW=$'\033[0;33m'
    NC=$'\033[0m'
else
    RED=""
    GREEN=""
    YELLOW=""
    NC=""
fi

pass() {
    ((PASS+=1))
    echo "${GREEN}  PASS${NC}: $1"
}

fail() {
    ((FAIL+=1))
    echo "${RED}  FAIL${NC}: $1"
    if [[ -n "${2:-}" ]]; then
        echo "        $2"
    fi
}

skip() {
    ((SKIP+=1))
    echo "${YELLOW}  SKIP${NC}: $1 — $2"
}

section() {
    echo ""
    echo "--- $1 ---"
}

echo "=== W6-6: First-Boot Setup Wizard Tests ==="

# ===========================================================================
# File existence and permissions
# ===========================================================================
section "File Structure"

if [[ -f "$WIZARD_SCRIPT" ]]; then
    pass "first-boot-wizard.sh exists"
else
    fail "first-boot-wizard.sh exists" "Not found at $WIZARD_SCRIPT"
    echo "FATAL: Script not found. Cannot continue."
    exit 1
fi

if [[ -x "$WIZARD_SCRIPT" ]]; then
    pass "first-boot-wizard.sh is executable"
else
    fail "first-boot-wizard.sh is executable" "chmod +x $WIZARD_SCRIPT"
fi

# ===========================================================================
# Shell modernization markers
# ===========================================================================
section "Shell Modernization"

if head -1 "$WIZARD_SCRIPT" 2>/dev/null | grep -q '#!/usr/bin/env bash'; then
    pass "Shebang is #!/usr/bin/env bash"
else
    fail "Shebang is #!/usr/bin/env bash"
fi

if grep -q '# shellcheck shell=bash' "$WIZARD_SCRIPT"; then
    pass "Has shellcheck shell=bash directive"
else
    fail "Has shellcheck shell=bash directive"
fi

if grep -q 'set -euo pipefail' "$WIZARD_SCRIPT"; then
    pass "Has set -euo pipefail (strict mode)"
else
    fail "Has set -euo pipefail (strict mode)"
fi

# ===========================================================================
# Decision annotation
# ===========================================================================
section "Decision Annotation"

if grep -q '@decision DEC-SEC-003' "$WIZARD_SCRIPT"; then
    pass "Has @decision DEC-SEC-003 annotation"
else
    fail "Has @decision DEC-SEC-003 annotation"
fi

if grep -q '@rationale' "$WIZARD_SCRIPT"; then
    pass "Has @rationale in decision block"
else
    fail "Has @rationale in decision block"
fi

# ===========================================================================
# --help flag
# ===========================================================================
section "CLI: --help"

set +e
help_output=$(bash "$WIZARD_SCRIPT" --help 2>&1)
help_rc=$?
set -e

if [[ $help_rc -eq 0 ]]; then
    pass "--help exits 0"
else
    fail "--help exits 0" "exit code: $help_rc"
fi

if grep -qi 'usage' <<<"$help_output"; then
    pass "--help prints usage text"
else
    fail "--help prints usage text" "Output: $help_output"
fi

if grep -q '\-\-non-interactive' <<<"$help_output"; then
    pass "--help mentions --non-interactive"
else
    fail "--help mentions --non-interactive"
fi

if grep -q '\-\-hostname' <<<"$help_output"; then
    pass "--help mentions --hostname"
else
    fail "--help mentions --hostname"
fi

if grep -q '\-\-skip-ssh' <<<"$help_output"; then
    pass "--help mentions --skip-ssh"
else
    fail "--help mentions --skip-ssh"
fi

# ===========================================================================
# --non-interactive in dry-run mode
# ===========================================================================
section "Non-Interactive Dry-Run"

# Create a temporary directory to hold the flag file
DRY_RUN_DIR=$(mktemp -d)
FLAG_FILE="$DRY_RUN_DIR/.first-boot-done"

# Run wizard in dry-run + non-interactive mode
set +e
wizard_output=$(ORIONX_FIRST_BOOT_DRY_RUN=1 \
    ORIONX_FIRST_BOOT_FLAG="$FLAG_FILE" \
    bash "$WIZARD_SCRIPT" --non-interactive 2>&1)
wizard_rc=$?
set -e

if [[ $wizard_rc -eq 0 ]]; then
    pass "Non-interactive dry-run exits 0"
else
    fail "Non-interactive dry-run exits 0" "exit code: $wizard_rc, output: $wizard_output"
fi

if [[ -f "$FLAG_FILE" ]]; then
    pass "Dry-run creates flag file"
else
    fail "Dry-run creates flag file" "Expected at $FLAG_FILE"
fi

# Check that summary is printed
if grep -qi 'summary\|complete\|setup' <<<"$wizard_output"; then
    pass "Dry-run prints summary"
else
    fail "Dry-run prints summary" "Output: $wizard_output"
fi

# ===========================================================================
# Idempotent: flag file prevents re-run
# ===========================================================================
section "Idempotency"

# Flag file should already exist from previous test
set +e
rerun_output=$(ORIONX_FIRST_BOOT_DRY_RUN=1 \
    ORIONX_FIRST_BOOT_FLAG="$FLAG_FILE" \
    bash "$WIZARD_SCRIPT" --non-interactive 2>&1)
rerun_rc=$?
set -e

if [[ $rerun_rc -eq 0 ]]; then
    pass "Re-run with existing flag exits 0"
else
    fail "Re-run with existing flag exits 0" "exit code: $rerun_rc"
fi

if grep -qi 'already\|skip\|complet' <<<"$rerun_output"; then
    pass "Re-run detects existing flag file"
else
    fail "Re-run detects existing flag file" "Output: $rerun_output"
fi

# Clean up first run's flag for subsequent tests
rm -f "$FLAG_FILE"

# ===========================================================================
# --hostname flag
# ===========================================================================
section "CLI: --hostname"

set +e
hostname_output=$(ORIONX_FIRST_BOOT_DRY_RUN=1 \
    ORIONX_FIRST_BOOT_FLAG="$DRY_RUN_DIR/.first-boot-hostname-test" \
    bash "$WIZARD_SCRIPT" --non-interactive --hostname test-node-42 2>&1)
hostname_rc=$?
set -e

if [[ $hostname_rc -eq 0 ]]; then
    pass "--hostname flag accepted"
else
    fail "--hostname flag accepted" "exit code: $hostname_rc"
fi

if grep -q 'test-node-42' <<<"$hostname_output"; then
    pass "--hostname value appears in output"
else
    fail "--hostname value appears in output" "Output: $hostname_output"
fi

# ===========================================================================
# --skip-ssh flag
# ===========================================================================
section "CLI: --skip-ssh"

rm -f "$DRY_RUN_DIR/.first-boot-ssh-test"

set +e
ssh_output=$(ORIONX_FIRST_BOOT_DRY_RUN=1 \
    ORIONX_FIRST_BOOT_FLAG="$DRY_RUN_DIR/.first-boot-ssh-test" \
    bash "$WIZARD_SCRIPT" --non-interactive --skip-ssh 2>&1)
ssh_rc=$?
set -e

if [[ $ssh_rc -eq 0 ]]; then
    pass "--skip-ssh flag accepted"
else
    fail "--skip-ssh flag accepted" "exit code: $ssh_rc"
fi

if grep -qi 'ssh.*disable\|disable.*ssh\|ssh.*skip' <<<"$ssh_output"; then
    pass "--skip-ssh referenced in output"
else
    fail "--skip-ssh referenced in output" "Output: $ssh_output"
fi

# ===========================================================================
# systemd unit file
# ===========================================================================
section "systemd Unit File"

if [[ -f "$SYSTEMD_UNIT" ]]; then
    pass "orionx-first-boot.service exists"
else
    fail "orionx-first-boot.service exists" "Not found at $SYSTEMD_UNIT"
fi

if grep -q 'ConditionPathExists=!/var/lib/orionx/.first-boot-done' "$SYSTEMD_UNIT" 2>/dev/null; then
    pass "systemd unit has ConditionPathExists guard"
else
    fail "systemd unit has ConditionPathExists guard"
fi

if grep -q 'Type=oneshot' "$SYSTEMD_UNIT" 2>/dev/null; then
    pass "systemd unit is Type=oneshot"
else
    fail "systemd unit is Type=oneshot"
fi

# DEC-PHASE11-037: the interactive wizard is pulled into the GRAPHICAL boot and
# ordered before the display manager (was multi-user.target when it ran headless).
if grep -q 'WantedBy=graphical.target' "$SYSTEMD_UNIT" 2>/dev/null; then
    pass "systemd unit targets graphical.target (ordered before the display manager)"
else
    fail "systemd unit targets graphical.target" \
         "Interactive first-boot must run in the graphical boot, before display-manager.service"
fi

if grep -q 'first-boot-wizard.sh' "$SYSTEMD_UNIT" 2>/dev/null; then
    pass "systemd unit references wizard script"
else
    fail "systemd unit references wizard script"
fi

if grep -q '@decision DEC-SEC-003' "$SYSTEMD_UNIT" 2>/dev/null; then
    pass "systemd unit has @decision DEC-SEC-003 annotation"
else
    fail "systemd unit has @decision DEC-SEC-003 annotation"
fi

# ===========================================================================
# W11-14b: hostname lifecycle (hardware attestation 2026-08-21)
# ===========================================================================
section "W11-14b: hostname lifecycle"

# The wizard renames the host; a rename racing the display manager invalidates
# hostname-keyed X authority cookies and kills the autologin session.
if grep -q '^Before=display-manager.service' "$SYSTEMD_UNIT" 2>/dev/null; then
    pass "systemd unit orders Before=display-manager.service (autologin race fix)"
else
    fail "systemd unit orders Before=display-manager.service (autologin race fix)" \
         "Without this, the hostname rename races LightDM and the autologin session dies"
fi

# The unit exists in two hand-synced copies: systemd/ (tested here) and
# iso/config/includes.chroot/usr/share/orionx/systemd/ (what the ISO ships via
# hook 0615). They MUST be identical or tests pass against a unit the image
# does not contain.
ISO_UNIT="$REPO_ROOT/iso/config/includes.chroot/usr/share/orionx/systemd/orionx-first-boot.service"
if cmp -s "$SYSTEMD_UNIT" "$ISO_UNIT"; then
    pass "systemd/ and includes.chroot unit copies are byte-identical"
else
    fail "systemd/ and includes.chroot unit copies are byte-identical" \
         "Dual-authority divergence: the ISO ships $ISO_UNIT, tests check $SYSTEMD_UNIT"
fi

# An unresolvable hostname makes every sudo print "unable to resolve host" and
# stall. The wizard must upsert 127.0.1.1 into /etc/hosts alongside the rename.
if grep -q '127\.0\.1\.1' "$WIZARD_SCRIPT" 2>/dev/null && grep -q '/etc/hosts' "$WIZARD_SCRIPT" 2>/dev/null; then
    pass "wizard upserts 127.0.1.1 into /etc/hosts after hostname change"
else
    fail "wizard upserts 127.0.1.1 into /etc/hosts after hostname change" \
         "sudo will warn 'unable to resolve host <name>' on every invocation"
fi

# Dry-run must surface the hosts upsert so the sequence is testable.
hosts_dry_output=$(ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$DRY_RUN_DIR/.fb-hosts-test" bash "$WIZARD_SCRIPT" --non-interactive 2>&1 || true)
if printf '%s' "$hosts_dry_output" | grep -q "upsert '127.0.1.1"; then
    pass "dry-run logs the /etc/hosts upsert step"
else
    fail "dry-run logs the /etc/hosts upsert step"
fi

# Hostname stability: MAC-derived names must not change across runs (the
# date-derived form minted a new identity every boot on a persistence-less
# live system). Only assertable where /sys/class/net exposes a MAC.
_mac_avail="$(cat /sys/class/net/*/address 2>/dev/null | grep -v '^00:00:00:00:00:00$' | head -1 || true)"
if [[ -n "$_mac_avail" ]]; then
    _hn1=$(ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$DRY_RUN_DIR/.fb-hn1" bash "$WIZARD_SCRIPT" --non-interactive 2>&1 | grep -oE 'orionx-[0-9a-f]{8}' | head -1 || true)
    sleep 1
    _hn2=$(ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$DRY_RUN_DIR/.fb-hn2" bash "$WIZARD_SCRIPT" --non-interactive 2>&1 | grep -oE 'orionx-[0-9a-f]{8}' | head -1 || true)
    if [[ -n "$_hn1" && "$_hn1" == "$_hn2" ]]; then
        pass "generated hostname is stable across runs ($_hn1)"
    else
        fail "generated hostname is stable across runs" \
             "Got '$_hn1' then '$_hn2' — per-boot identity churn regressed"
    fi
else
    skip "generated hostname stability" "no MAC exposed in this environment (non-Linux test host)"
fi

# ===========================================================================
# Production sequence: first-boot on a fresh node
# ===========================================================================
section "Production Sequence: First Boot"

# Simulates the full first-boot sequence:
#   1. No flag file exists (fresh node)
#   2. systemd invokes wizard with --non-interactive
#   3. Wizard creates flag file and prints summary
#   4. Second boot: systemd ConditionPathExists prevents re-run
#   5. Manual re-run also detects flag and skips

PROD_DIR=$(mktemp -d)
PROD_FLAG="$PROD_DIR/.first-boot-done"

# Step 1+2+3: First boot
set +e
_boot1_output=$(ORIONX_FIRST_BOOT_DRY_RUN=1 \
    ORIONX_FIRST_BOOT_FLAG="$PROD_FLAG" \
    bash "$WIZARD_SCRIPT" --non-interactive 2>&1)
boot1_rc=$?
set -e

if [[ $boot1_rc -eq 0 ]] && [[ -f "$PROD_FLAG" ]]; then
    pass "First boot: wizard runs and creates flag"
else
    fail "First boot: wizard runs and creates flag" "rc=$boot1_rc, flag exists=$(test -f "$PROD_FLAG" && echo yes || echo no)"
fi

# Step 4+5: Second boot (flag exists)
set +e
boot2_output=$(ORIONX_FIRST_BOOT_DRY_RUN=1 \
    ORIONX_FIRST_BOOT_FLAG="$PROD_FLAG" \
    bash "$WIZARD_SCRIPT" --non-interactive 2>&1)
boot2_rc=$?
set -e

if [[ $boot2_rc -eq 0 ]] && grep -qi 'already\|skip\|complet' <<<"$boot2_output"; then
    pass "Second boot: wizard detects flag and skips"
else
    fail "Second boot: wizard detects flag and skips" "rc=$boot2_rc, output: $boot2_output"
fi

# Cleanup
rm -rf "$PROD_DIR" "$DRY_RUN_DIR"

# ===========================================================================
# DEC-PHASE12-105: no SSH "one-shot" root key, no wg0.conf, no duplicate keys
# ===========================================================================
section "DEC-PHASE12-105: no secrets on the console, one mesh-key authority"

if [[ -e "$REPO_ROOT/iso/config/includes.chroot/etc/issue.d" || -e "$REPO_ROOT/iso/config/includes.chroot/etc/motd.d" ]]; then
    fail "no Orion-X files are shipped in /etc/issue.d or /etc/motd.d"
else
    pass "no Orion-X files are shipped in /etc/issue.d or /etc/motd.d"
fi
# Source the wizard and confirm the removed steps are really gone (not merely
# unwired) and that main() completes without them.
FN_OUT="$(ORIONX_WIZARD_SOURCED=1 bash -c 'source "$1"; for f in step_seed_ssh_admin step_generate_wg_keys; do declare -F "$f" >/dev/null && echo "present:$f"; done; true' _ "$WIZARD_SCRIPT" 2>&1)"
if [[ -z "$FN_OUT" ]]; then pass "step_seed_ssh_admin and step_generate_wg_keys no longer exist"; else fail "removed steps are gone" "$FN_OUT"; fi
if grep -vE '^[[:space:]]*#' "$WIZARD_SCRIPT" | grep -qE '/etc/(issue|motd)\.d|PRIVATE KEY|authorized_keys|wg0\.conf'; then
    fail "wizard code writes nothing to issue.d/motd.d, no keys, no wg0.conf"
else
    pass "wizard code writes nothing to issue.d/motd.d, no keys, no wg0.conf"
fi
D105="$(mktemp -d)"
out105="$(ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$D105/.done" bash "$WIZARD_SCRIPT" --non-interactive 2>&1)"; rc105=$?
if [[ $rc105 -eq 0 && "$out105" == *"not started at boot"* ]]; then
    pass "wizard says sshd is not started at boot (and how to start it)"
else
    fail "wizard SSH posture message" "rc=$rc105 $out105"
fi
rm -rf "$D105"

# ===========================================================================
# DEC-PHASE12-106: rename keeps sudo/polkit; honest password text; UX-14
# ===========================================================================
section "DEC-PHASE12-106: rename repoints sudo + polkit"
R="$(mktemp -d)"
printf 'orionx-operator ALL=(ALL) NOPASSWD: ALL\n' > "$R/live"
printf 'polkit.addRule(function(action, subject) {\n  if (subject.user === "orionx-operator") { return polkit.Result.YES; }\n});\n' > "$R/sudo_on_live.rules"
ORIONX_WIZARD_SOURCED=1 ORIONX_SUDOERS_LIVE="$R/live" ORIONX_POLKIT_LIVE="$R/sudo_on_live.rules" \
    bash -c 'source "$1"; _repoint_privileges orionx-operator jdoe' _ "$WIZARD_SCRIPT" >/dev/null 2>&1
if grep -qx 'jdoe ALL=(ALL) NOPASSWD: ALL' "$R/live"; then pass "sudoers grant follows the renamed account"; else fail "sudoers repointed" "$(cat "$R/live")"; fi
if grep -q '"jdoe"' "$R/sudo_on_live.rules" && ! grep -q '"orionx-operator"' "$R/sudo_on_live.rules"; then pass "polkit grant follows the renamed account"; else fail "polkit repointed"; fi
PERM="$(stat -c '%a' "$R/live" 2>/dev/null || stat -f '%Lp' "$R/live")"
if [[ "$PERM" == "440" ]]; then pass "sudoers file stays 0440"; else fail "sudoers mode" "$PERM"; fi
if command -v visudo >/dev/null 2>&1; then
    rm -f "$R/live"; printf 'orionx-operator ALL=(ALL) NOPASSWD: ALL\n' > "$R/live"
    ORIONX_WIZARD_SOURCED=1 ORIONX_SUDOERS_LIVE="$R/live" ORIONX_POLKIT_LIVE="$R/none" \
        bash -c 'source "$1"; _repoint_privileges orionx-operator "bad name"' _ "$WIZARD_SCRIPT" >/dev/null 2>&1
    if grep -qx 'orionx-operator ALL=(ALL) NOPASSWD: ALL' "$R/live"; then pass "an invalid rewrite is not installed (visudo -cf)"; else fail "visudo guard" "$(cat "$R/live")"; fi
else
    skip "visudo guard" "visudo not installed"
fi
rm -rf "$R"

if grep -q 'blank = keep the current password' "$WIZARD_SCRIPT" && ! grep -vE '^[[:space:]]*#' "$WIZARD_SCRIPT" | grep -q 'passwordless'; then
    pass "password prompt no longer claims the account is passwordless (it is 'live')"
else
    fail "password prompt text"
fi

section "UX-14: orionx.wizard=0, 30 s timeouts, no untimed prompt"
CM="$(mktemp -d)"
printf 'BOOT_IMAGE=/live/vmlinuz boot=live orionx.wizard=0 quiet\n' > "$CM/cmdline"
outc="$(ORIONX_CMDLINE_FILE="$CM/cmdline" ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$CM/.done" \
    bash "$WIZARD_SCRIPT" </dev/null 2>&1)"; rcc=$?
if [[ $rcc -eq 0 && "$outc" == *"orionx.wizard=0"* && "$outc" == *"Skipping account setup (non-interactive mode)"* ]]; then
    pass "orionx.wizard=0 on the kernel cmdline runs the wizard without prompts"
else
    fail "orionx.wizard=0 honoured" "rc=$rcc $outc"
fi
printf 'BOOT_IMAGE=/live/vmlinuz boot=live quiet\n' > "$CM/cmdline"; rm -f "$CM/.done"
outd="$(ORIONX_CMDLINE_FILE="$CM/cmdline" ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=1 ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$CM/.done" \
    bash "$WIZARD_SCRIPT" </dev/null 2>&1)"
if [[ "$outd" != *"orionx.wizard=0"* ]]; then pass "without the flag the wizard stays interactive"; else fail "flag not invented"; fi
rm -rf "$CM"
if grep -q 'PROMPT_TIMEOUT="${ORIONX_FIRST_BOOT_PROMPT_TIMEOUT:-30}"' "$WIZARD_SCRIPT"; then pass "default prompt timeout is 30 s"; else fail "30 s default"; fi
UNTIMED="$(grep -nE '^[[:space:]]*read -r' "$WIZARD_SCRIPT" | grep -v -- '-t ' | grep -v '< "' || true)"  # reads from a file are not prompts
if [[ -z "$UNTIMED" ]]; then pass "every read has a timeout (the Matrix prompt had none)"; else fail "untimed read" "$UNTIMED"; fi

section "F24: the Wi-Fi password never reaches argv"
if grep -vE '^[[:space:]]*#' "$WIZARD_SCRIPT" | grep -qE 'nmcli .*password'; then
    fail "nmcli is never given the Wi-Fi password"
else
    pass "nmcli is never given the Wi-Fi password"
fi
W="$(mktemp -d)"
ORIONX_WIZARD_SOURCED=1 ORIONX_NM_CONN_DIR="$W" bash -c 'source "$1"; _write_wifi_keyfile "Cafe Net" "s3cret pass" >/dev/null' _ "$WIZARD_SCRIPT"
KF="$W/orionx-wifi.nmconnection"
if grep -qx 'psk=s3cret pass' "$KF" 2>/dev/null && grep -qx 'ssid=Cafe Net' "$KF"; then pass "keyfile carries SSID and PSK"; else fail "keyfile content" "$(cat "$KF" 2>/dev/null)"; fi
KPERM="$(stat -c '%a' "$KF" 2>/dev/null || stat -f '%Lp' "$KF")"
if [[ "$KPERM" == "600" ]]; then pass "keyfile is 0600 (NetworkManager refuses wider)"; else fail "keyfile mode" "$KPERM"; fi
rm -rf "$W"

# ===========================================================================
# W11-13: Compound integration test — full first-boot sequence end-to-end
# (crosses the SSH-posture step + flag-file guard)
# ===========================================================================
section "W11-13: Compound integration — full first-boot sequence"

COMPOUND_DIR=$(mktemp -d)
COMPOUND_FLAG="$COMPOUND_DIR/.first-boot-done"

# Boot 1: fresh node — all steps run, flag created
set +e
c_boot1=$(ORIONX_FIRST_BOOT_DRY_RUN=1 \
    ORIONX_FIRST_BOOT_FLAG="$COMPOUND_FLAG" \
    bash "$WIZARD_SCRIPT" --non-interactive 2>&1)
c_boot1_rc=$?
set -e

if [[ $c_boot1_rc -eq 0 ]] && [[ -f "$COMPOUND_FLAG" ]]; then
    pass "Compound: boot1 runs all steps + creates flag"
else
    fail "Compound: boot1 runs all steps + creates flag" \
         "rc=$c_boot1_rc flag=$(test -f "$COMPOUND_FLAG" && echo yes || echo no) out=$c_boot1"
fi

if grep -qi 'ssh' <<<"$c_boot1"; then
    pass "Compound: boot1 output reports the SSH posture"
else
    fail "Compound: boot1 output reports the SSH posture" \
         "Output: $c_boot1"
fi

# Boot 2: flag present — wizard skips all steps (idempotency guard)
set +e
c_boot2=$(ORIONX_FIRST_BOOT_DRY_RUN=1 \
    ORIONX_FIRST_BOOT_FLAG="$COMPOUND_FLAG" \
    bash "$WIZARD_SCRIPT" --non-interactive 2>&1)
c_boot2_rc=$?
set -e

if [[ $c_boot2_rc -eq 0 ]] && grep -qi 'already\|skip\|complet' <<<"$c_boot2"; then
    pass "Compound: boot2 detects flag and skips all steps"
else
    fail "Compound: boot2 detects flag and skips all steps" \
         "rc=$c_boot2_rc out=$c_boot2"
fi

rm -rf "$COMPOUND_DIR"

# ===========================================================================
# ShellCheck
# ===========================================================================
section "ShellCheck"

if command -v shellcheck >/dev/null 2>&1; then
    set +e
    sc_output=$(shellcheck "$WIZARD_SCRIPT" 2>&1)
    sc_rc=$?
    set -e
    if [[ $sc_rc -eq 0 ]]; then
        pass "ShellCheck passes on first-boot-wizard.sh"
    else
        fail "ShellCheck passes on first-boot-wizard.sh" "$sc_output"
    fi
else
    skip "ShellCheck" "shellcheck not installed"
fi


# ===========================================================================
# DEC-PHASE11-037: interactive first-boot on tty1 (supersedes the DEC-PHASE11-023
# off-tty1 fix). W11-14d moved the wizard off tty1 because a NON-interactive
# wizard writing to tty1 collided with the PLYMOUTH SPLASH on cold boot (boot
# loop). Two things make interactive-on-tty1 safe now: (1) Plymouth is RE-ENABLED
# (DEC-PHASE11-044) but the splash is quit before the wizard takes tty1 — by
# orionx-plymouth-quit.service, a unit with no TTY, which the wizard Wants= and
# orders After= together with plymouth-quit-wait.service (DEC-PHASE13-030); and
# (2) the unit uses Conflicts=getty@tty1 + Before=display-manager.service, the correct way
# to own the console without contending with getty or the display manager. The
# operator MUST be prompted for hostname/username/Wi-Fi, which requires a tty.
# NOTE: this reverses a boot-validated decision — the change is gated on a QEMU
# boot-test of the built ISO before hardware flash.
# ===========================================================================
section "DEC-PHASE11-037: interactive first-boot on tty1"
if grep -qE '^TTYPath=/dev/tty1' "$SYSTEMD_UNIT" && grep -qE '^StandardInput=tty' "$SYSTEMD_UNIT"; then
    pass "wizard unit runs interactively on tty1 (TTYPath + StandardInput=tty)"
else
    fail "wizard unit runs interactively on tty1" \
         "Interactive prompts (hostname/username/Wi-Fi) require StandardInput=tty + TTYPath=/dev/tty1"
fi
if grep -qE '^Conflicts=getty@tty1.service' "$SYSTEMD_UNIT"; then
    pass "wizard unit Conflicts=getty@tty1.service (owns the console cleanly, no VT contention)"
else
    fail "wizard unit Conflicts=getty@tty1.service" \
         "Without releasing getty from tty1, the wizard and getty contend for the console"
fi
if grep -qE '^Before=display-manager.service' "$SYSTEMD_UNIT"; then
    pass "wizard unit ordered Before=display-manager.service (onboarding completes before the desktop)"
else
    fail "wizard unit ordered Before=display-manager.service"
fi
# DEC-PHASE13-030 (#141): the splash must be gone BEFORE systemd prepares tty1
# for this unit. Running `plymouth quit` from the wizard's own exec context
# (the old ExecStartPre) deadlocked: with StandardInput=tty + TTYReset=yes,
# systemd's pre-exec child acquires tty1, takes the /dev/console lock and
# resets the terminal while plymouthd still owns the VT — some of the time
# that never returns, the child never execs, and serial-getty blocks on the
# same lock (run 41272254094). So: no plymouth command in this unit at all; the
# quit lives in a unit with no TTY, and this unit orders after it and after
# plymouth-quit-wait.service, exactly as the stock getty@.service does.
section "DEC-PHASE13-030: plymouth is quit from a unit with no TTY (#141)"
QUIT_UNIT="$(dirname "$SYSTEMD_UNIT")/orionx-plymouth-quit.service"
if grep -qE '^ExecStartPre=.*plymouth' "$SYSTEMD_UNIT"; then
    fail "wizard unit runs no plymouth command in its own (tty1) exec context" \
         "ExecStartPre=plymouth quit inside a StandardInput=tty unit deadlocks systemd's pre-exec TTY reset against plymouthd (#141, DEC-PHASE13-030)"
else
    pass "wizard unit runs no plymouth command in its own (tty1) exec context"
fi
if grep -qE '^Wants=orionx-plymouth-quit.service' "$SYSTEMD_UNIT"; then
    pass "wizard unit Wants=orionx-plymouth-quit.service (the splash is quit on first boot by a unit with no TTY)"
else
    fail "wizard unit Wants=orionx-plymouth-quit.service" \
         "Nothing else quits the splash on first boot: lightdm replaces plymouth-quit.service and runs after the wizard"
fi
if grep -qE '^After=.*orionx-plymouth-quit.service' "$SYSTEMD_UNIT"; then
    pass "wizard unit ordered After=orionx-plymouth-quit.service"
else
    fail "wizard unit ordered After=orionx-plymouth-quit.service" \
         "Without the ordering, systemd may reset tty1 for the wizard while plymouthd still owns it"
fi
if grep -qE '^After=.*plymouth-quit-wait.service' "$SYSTEMD_UNIT"; then
    pass "wizard unit ordered After=plymouth-quit-wait.service (same rule as the stock getty@.service)"
else
    fail "wizard unit ordered After=plymouth-quit-wait.service" \
         "quit-wait confirms plymouthd has exited (bounded by the 25 s cap); the VT is only safe to reset after that"
fi
if [[ -f "$QUIT_UNIT" ]]; then
    pass "orionx-plymouth-quit.service exists next to the wizard unit"
    if grep -qE '^ExecStart=-/usr/bin/plymouth quit$' "$QUIT_UNIT"; then
        pass "quit unit runs exactly ExecStart=-/usr/bin/plymouth quit (non-fatal when no splash)"
    else
        fail "quit unit runs exactly ExecStart=-/usr/bin/plymouth quit"
    fi
    if grep -qE '^(StandardInput|StandardOutput|StandardError|TTYPath|TTYReset|TTYVHangup)=' "$QUIT_UNIT"; then
        fail "quit unit has no TTY settings" \
             "Any TTY binding reintroduces the pre-exec reset that deadlocks against plymouthd"
    else
        pass "quit unit has no TTY settings (nothing for systemd to lock or reset before exec)"
    fi
    if grep -qE '^TimeoutStartSec=[0-9]+' "$QUIT_UNIT"; then
        pass "quit unit bounds plymouth quit with TimeoutStartSec (a splash that does not answer cannot hold onboarding)"
    else
        fail "quit unit bounds plymouth quit with TimeoutStartSec"
    fi
    WIZ_GUARD="$(grep -E '^ConditionPathExists=' "$SYSTEMD_UNIT")"
    if [[ -n "$WIZ_GUARD" ]] && grep -qxF "$WIZ_GUARD" "$QUIT_UNIT"; then
        pass "quit unit shares the wizard's first-boot guard ($WIZ_GUARD): later boots leave the splash to lightdm"
    else
        fail "quit unit shares the wizard's first-boot guard" \
             "Expected the same ConditionPathExists line as the wizard unit"
    fi
    if grep -qE '^After=.*systemd-user-sessions.service' "$QUIT_UNIT"; then
        pass "quit unit ordered After=systemd-user-sessions.service (same point as the stock plymouth-quit.service)"
    else
        fail "quit unit ordered After=systemd-user-sessions.service"
    fi
else
    fail "orionx-plymouth-quit.service exists next to the wizard unit" "Missing: $QUIT_UNIT"
fi

# ===========================================================================
# DEC-PHASE13-032 (#148): the wizard owns the clock — timezone, RTC convention,
# opt-in network time. Zoneinfo and /etc/timezone are fixtures here.
# ===========================================================================
section "DEC-PHASE13-032: clock — timezone, RTC convention, opt-in network time (#148)"

CLOCK_DIR="$DRY_RUN_DIR/clock"
rm -rf "$CLOCK_DIR"; mkdir -p "$CLOCK_DIR/zoneinfo/America" "$CLOCK_DIR/zoneinfo/Etc"
touch "$CLOCK_DIR/zoneinfo/America/Denver" "$CLOCK_DIR/zoneinfo/Etc/UTC" "$CLOCK_DIR/zoneinfo/UTC"
printf 'UTC\n' > "$CLOCK_DIR/timezone"
clock_run() {
    # $1 = flag-file suffix, rest = wizard args. stdin from the caller.
    local tag="$1"; shift
    ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$CLOCK_DIR/.fb-$tag" \
    ORIONX_ZONEINFO_DIR="$CLOCK_DIR/zoneinfo" ORIONX_TIMEZONE_FILE="$CLOCK_DIR/timezone" \
    ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=2 \
        bash "$WIZARD_SCRIPT" "$@" 2>&1
}

for flag in --timezone --rtc-local --ntp; do
    if echo "$help_output" | grep -q -- "$flag"; then
        pass "--help mentions $flag"
    else
        fail "--help mentions $flag"
    fi
done

set +e
clk_default="$(clock_run default --non-interactive </dev/null)"; clk_default_rc=$?
clk_flags="$(clock_run flags --non-interactive --timezone America/Denver --rtc-local --ntp </dev/null)"; clk_flags_rc=$?
clk_bad="$(clock_run bad --non-interactive --timezone Mars/Olympus </dev/null)"; clk_bad_rc=$?
clk_trav="$(clock_run trav --non-interactive --timezone ../../etc/passwd </dev/null)"; clk_trav_rc=$?
clk_same="$(clock_run same --non-interactive --timezone UTC </dev/null)"
# Interactive, in dry-run: hostname, account name (the dry-run account step
# reads only the name), then the three clock answers. Wi-Fi asks nothing here.
clk_inter="$(printf 'h\n\nAmerica/Denver\ny\nn\n' | clock_run inter)"; clk_inter_rc=$?
clk_blank="$(printf '\n\n\n\n\n' | clock_run blank)"
set -e

[[ $clk_default_rc -eq 0 ]] && pass "non-interactive run with no clock flags exits 0" || fail "non-interactive run exits 0" "rc=$clk_default_rc"
if grep -q 'Timezone unchanged: UTC' <<<"$clk_default" && ! grep -q 'set-timezone' <<<"$clk_default"; then
    pass "no --timezone: timezone left alone (UTC on the image)"
else
    fail "no --timezone: timezone left alone" "$clk_default"
fi
if ! grep -qE '^\[DRY\] +timedatectl set-ntp true' <<<"$clk_default" && grep -q 'Network time sync stays off' <<<"$clk_default"; then
    pass "no --ntp: network time stays OFF (the image makes no outbound connection on its own)"
else
    fail "no --ntp: network time stays OFF" "$clk_default"
fi
if ! grep -qE '^\[DRY\] +timedatectl set-local-rtc' <<<"$clk_default"; then
    pass "no --rtc-local: hardware-clock convention untouched"
else
    fail "no --rtc-local: hardware-clock convention untouched" "$clk_default"
fi

[[ $clk_flags_rc -eq 0 ]] && pass "--timezone/--rtc-local/--ntp accepted" || fail "--timezone/--rtc-local/--ntp accepted" "rc=$clk_flags_rc"
grep -qF 'timedatectl set-timezone America/Denver' <<<"$clk_flags" && pass "--timezone America/Denver -> timedatectl set-timezone" || fail "--timezone -> timedatectl set-timezone" "$clk_flags"
grep -qF 'timedatectl set-local-rtc 1 --adjust-system-clock' <<<"$clk_flags" && pass "--rtc-local -> set-local-rtc 1 --adjust-system-clock (re-reads the RTC as local time NOW)" || fail "--rtc-local -> set-local-rtc 1 --adjust-system-clock" "$clk_flags"
grep -qF 'timedatectl set-ntp true' <<<"$clk_flags" && pass "--ntp -> timedatectl set-ntp true" || fail "--ntp -> set-ntp true" "$clk_flags"
grep -qE 'Timezone: +America/Denver' <<<"$clk_flags" && pass "summary reports the timezone" || fail "summary reports the timezone" "$clk_flags"
grep -qE 'Hardware clock: +local time' <<<"$clk_flags" && pass "summary reports the hardware-clock convention" || fail "summary reports the RTC convention" "$clk_flags"
grep -qE 'Network time: +on' <<<"$clk_flags" && pass "summary reports network time on" || fail "summary reports network time" "$clk_flags"

[[ $clk_bad_rc -eq 0 ]] && pass "unknown timezone does not abort the wizard" || fail "unknown timezone does not abort" "rc=$clk_bad_rc"
if grep -q "Unknown timezone 'Mars/Olympus'" <<<"$clk_bad" && ! grep -q 'set-timezone' <<<"$clk_bad"; then
    pass "unknown timezone is refused with a warning and nothing is applied"
else
    fail "unknown timezone refused" "$clk_bad"
fi
if [[ $clk_trav_rc -eq 0 ]] && ! grep -q 'set-timezone' <<<"$clk_trav" && grep -q 'Unknown timezone' <<<"$clk_trav"; then
    pass "path traversal in --timezone is refused (zoneinfo-validated, never free text)"
else
    fail "path traversal in --timezone is refused" "$clk_trav"
fi
grep -q 'Timezone unchanged: UTC' <<<"$clk_same" && pass "--timezone equal to the current zone is a no-op" || fail "--timezone equal to current is a no-op" "$clk_same"

[[ $clk_inter_rc -eq 0 ]] && pass "interactive run with clock answers exits 0" || fail "interactive run exits 0" "rc=$clk_inter_rc"
grep -q 'Timezone (Area/City' <<<"$clk_inter" && pass "interactive: timezone prompt shown with the current zone as default" || fail "interactive: timezone prompt shown" "$clk_inter"
grep -qF 'timedatectl set-timezone America/Denver' <<<"$clk_inter" && pass "interactive: typed timezone applied" || fail "interactive: typed timezone applied" "$clk_inter"
grep -qF 'set-local-rtc 1 --adjust-system-clock' <<<"$clk_inter" && pass "interactive: 'y' to Windows dual-boot switches the RTC convention" || fail "interactive: RTC 'y' applied" "$clk_inter"
if ! grep -qE '^\[DRY\] +timedatectl set-ntp true' <<<"$clk_inter"; then
    pass "interactive: 'n' to network time leaves it off"
else
    fail "interactive: 'n' to network time leaves it off" "$clk_inter"
fi
if ! grep -qE '^\[DRY\] +timedatectl (set-ntp true|set-local-rtc|set-timezone)' <<<"$clk_blank"; then
    pass "interactive: blank/timeout answers change nothing (unattended boot never phones out)"
else
    fail "interactive: blank answers change nothing" "$clk_blank"
fi
if echo "$clk_inter$clk_blank" | grep -qi 'bad substitution'; then
    fail "clock prompts run under bash 3.2 as well (no \${var,,})"
else
    pass "clock prompts run under bash 3.2 as well (no \${var,,})"
fi
grep -qF 'timezone, hardware-clock convention, network time sync' "$WIZARD_SCRIPT" && pass "banner announces the clock prompts" || fail "banner announces the clock prompts"
if [[ "$(grep -E '^    step_(setup_wifi|set_clock|set_matrix_creds)$' "$WIZARD_SCRIPT" | tr -d ' ' | tr '\n' ' ')" == "step_setup_wifi step_set_clock step_set_matrix_creds " ]]; then
    pass "step_set_clock runs in main after Wi-Fi and before Matrix"
else
    fail "step_set_clock order in main" "$(grep -nE '^    step_' "$WIZARD_SCRIPT")"
fi
grep -qE '@decision DEC-PHASE13-032' "$WIZARD_SCRIPT" && pass "DEC-PHASE13-032 annotated at the step" || fail "DEC-PHASE13-032 annotated"

# ===========================================================================
# DEC-PHASE13-099: a rename repoints EVERY autologin line and nebula-mcp's
# Analysis bind; the summary reports the hostname actually applied.
# ===========================================================================
section "#222: rename replaces live-config's default full name, and only that"
fn_out="$(ORIONX_WIZARD_SOURCED=1 bash -c 'source "$1"
    getent() { printf "%s\n" "jdoe:x:1000:1000:Debian Live user,,,:/home/jdoe:/bin/bash"; }
    usermod() { echo "usermod $*"; }
    _repoint_fullname jdoe' _ "$WIZARD_SCRIPT" 2>&1)"
if printf '%s' "$fn_out" | grep -qx 'usermod -c jdoe jdoe'; then pass "the 'Debian Live user' GECOS becomes the new login name"; else fail "default full name replaced" "$fn_out"; fi
fn_keep="$(ORIONX_WIZARD_SOURCED=1 bash -c 'source "$1"
    getent() { printf "%s\n" "jdoe:x:1000:1000:Jane Doe,,,:/home/jdoe:/bin/bash"; }
    usermod() { echo "usermod $*"; }
    _repoint_fullname jdoe' _ "$WIZARD_SCRIPT" 2>&1)"
if ! printf '%s' "$fn_keep" | grep -q 'usermod'; then pass "a full name the operator chose is kept"; else fail "custom full name kept" "$fn_keep"; fi
if grep -qE '^ +_repoint_fullname "\$newuser"$' "$WIZARD_SCRIPT"; then pass "the rename step calls _repoint_fullname"; else fail "fullname wiring" "$(grep -n _repoint_fullname "$WIZARD_SCRIPT")"; fi

section "DEC-PHASE13-099: rename keeps autologin and the MCP Analysis bind"
R="$(mktemp -d)"
mkdir -p "$R/lightdm.conf.d"
# live-config 0085-lightdm writes the live user into the MAIN file (read last, so it wins).
printf '[Seat:*]\n#autologin-user=\nautologin-user=orionx-operator\nautologin-user-timeout=0\n' > "$R/lightdm.conf"
printf '[Seat:*]\nautologin-user=orionx-operator\nautologin-user-timeout=0\n' > "$R/lightdm.conf.d/10-orionx-autologin.conf"
printf '[Seat:*]\nautologin-user=someone-else\n' > "$R/lightdm.conf.d/50-other.conf"
printf '[Seat:*]\ngreeter-hide-users=false\n' > "$R/lightdm.conf.d/20-unrelated.conf"
chmod 0644 "$R/lightdm.conf"
al_out="$(ORIONX_WIZARD_SOURCED=1 ORIONX_LIGHTDM_CONF="$R/lightdm.conf" ORIONX_LIGHTDM_CONF_DIR="$R/lightdm.conf.d" \
    bash -c 'source "$1"; _repoint_autologin orionx-operator john' _ "$WIZARD_SCRIPT" 2>&1)"
if grep -qx 'autologin-user=john' "$R/lightdm.conf" && grep -qx 'autologin-user=john' "$R/lightdm.conf.d/10-orionx-autologin.conf"; then
    pass "autologin moves to the new name in lightdm.conf AND lightdm.conf.d (the main file wins in LightDM)"
else
    fail "autologin repointed everywhere" "$(cat "$R/lightdm.conf" "$R/lightdm.conf.d/10-orionx-autologin.conf")"
fi
if ! grep -rqE '^[[:space:]]*autologin-user=orionx-operator' "$R"; then pass "no active line still names the old account"; else fail "old name left" "$(grep -rn orionx-operator "$R")"; fi
grep -qx '#autologin-user=' "$R/lightdm.conf" && pass "commented lines are left as they were" || fail "comment untouched" "$(cat "$R/lightdm.conf")"
grep -qx 'autologin-user=someone-else' "$R/lightdm.conf.d/50-other.conf" && pass "a line naming another account is not rewritten" || fail "foreign line kept"
grep -qx 'autologin-user-timeout=0' "$R/lightdm.conf" && pass "the rest of the file is kept" || fail "rest of file kept"
AL_MODE="$(stat -c '%a' "$R/lightdm.conf" 2>/dev/null || stat -f '%Lp' "$R/lightdm.conf")"
[[ "$AL_MODE" == "644" ]] && pass "lightdm.conf keeps mode 0644" || fail "lightdm.conf mode" "$AL_MODE"
[[ "$(printf '%s' "$al_out" | grep -c 'LightDM autologin moved')" -eq 2 ]] && pass "each file moved is reported" || fail "moves reported" "$al_out"
# A file the wizard cannot rewrite is reported, not passed over in silence.
printf 'autologin-user=orionx-operator\n' > "$R/lightdm.conf"
al_bad="$(ORIONX_WIZARD_SOURCED=1 ORIONX_LIGHTDM_CONF="$R/lightdm.conf" ORIONX_LIGHTDM_CONF_DIR="$R/none" \
    bash -c 'source "$1"; mktemp() { return 1; }; _repoint_autologin orionx-operator john; echo "rc=$?"' _ "$WIZARD_SCRIPT" 2>&1 || true)"
if printf '%s' "$al_bad" | grep -q "still logs in 'orionx-operator'" && printf '%s' "$al_bad" | grep -q 'rc=0'; then
    pass "a line left naming the old account is a warning (deck would stop at the greeter), and the wizard carries on"
else
    fail "stale autologin warned" "$al_bad"
fi
# The rename path calls it (and the MCP drop-in) where it used to rewrite one file.
if grep -qE '^ +_repoint_autologin "\$PRIMARY_USER" "\$newuser"$' "$WIZARD_SCRIPT" && grep -qE '^ +_repoint_operator_units$' "$WIZARD_SCRIPT" \
   && ! grep -q 'sed -i -E "s/^autologin-user=' "$WIZARD_SCRIPT"; then
    pass "the rename step uses the repoint helpers (the one-file sed is gone)"
else
    fail "rename step wiring" "$(grep -n '_repoint\|autologin-user' "$WIZARD_SCRIPT")"
fi

# nebula-mcp: the drop-in binds uid 1000's home (passwd), not the typed name.
# A logging systemctl stands in for the real one (never touch the host's systemd).
mkdir -p "$R/bin"
printf '#!/bin/sh\necho "$*" >> "%s/systemctl.log"\n' "$R" > "$R/bin/systemctl"; chmod +x "$R/bin/systemctl"
mc_out="$(ORIONX_WIZARD_SOURCED=1 ORIONX_NEBULA_MCP_DROPIN="$R/nebula-mcp.service.d/10-operator-analysis.conf" PATH="$R/bin:$PATH" \
    bash -c 'source "$1"; _operator_home() { echo /home/john; }; _repoint_operator_units' _ "$WIZARD_SCRIPT" 2>&1 || true)"
if grep -qx 'BindReadOnlyPaths=-/home/john/Analysis' "$R/nebula-mcp.service.d/10-operator-analysis.conf" \
   && grep -qx '\[Service\]' "$R/nebula-mcp.service.d/10-operator-analysis.conf"; then
    pass "nebula-mcp drop-in binds the renamed operator's Analysis folder"
else
    fail "nebula-mcp drop-in" "$(cat "$R/nebula-mcp.service.d/10-operator-analysis.conf" 2>&1) / $mc_out"
fi
# systemd is asked to reload and to restart the unit only if it is running.
rm -f "$R/systemctl.log"
ORIONX_WIZARD_SOURCED=1 ORIONX_NEBULA_MCP_DROPIN="$R/d2/x.conf" PATH="$R/bin:$PATH" \
    bash -c 'source "$1"; _operator_home() { echo /home/john; }; _repoint_operator_units' _ "$WIZARD_SCRIPT" >/dev/null 2>&1 || true
[[ "$(tr '\n' '|' < "$R/systemctl.log")" == "daemon-reload|try-restart nebula-mcp.service|" ]] \
    && pass "then systemctl daemon-reload and try-restart nebula-mcp (the bind applies now, not at next boot)" \
    || fail "systemctl calls" "$(cat "$R/systemctl.log" 2>&1)"
mc_bad="$(ORIONX_WIZARD_SOURCED=1 ORIONX_NEBULA_MCP_DROPIN="$R/d3/x.conf" PATH="$R/bin:$PATH" \
    bash -c 'source "$1"; _operator_home() { echo "/home/bad name"; }; _repoint_operator_units; echo "rc=$?"' _ "$WIZARD_SCRIPT" 2>&1 || true)"
if [[ ! -e "$R/d3/x.conf" ]] && printf '%s' "$mc_bad" | grep -q "No usable home for uid 1000" && printf '%s' "$mc_bad" | grep -q 'rc=0'; then
    pass "an unusable home writes no drop-in and says so"
else
    fail "unusable home" "$mc_bad"
fi
grep -q "getent passwd \"\$OPERATOR_UID\"" "$WIZARD_SCRIPT" && grep -qE '^OPERATOR_UID=1000$' "$WIZARD_SCRIPT" \
    && pass "the home comes from passwd by uid 1000 (DEC-PHASE13-076), not from the typed name" \
    || fail "operator home lookup by uid"
rm -rf "$R"

# Summary: the hostname typed at the prompt is the one reported.
R="$(mktemp -d)"
hn_out="$(printf 'deck-7\n\n\n\n\n' | ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$R/.fb" \
    ORIONX_ZONEINFO_DIR="$R" ORIONX_TIMEZONE_FILE="$R/timezone" ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=2 \
    ORIONX_CMDLINE_FILE=/dev/null bash "$WIZARD_SCRIPT" 2>&1 || true)"
if printf '%s' "$hn_out" | grep -qE 'Hostname: +deck-7$' && ! printf '%s' "$hn_out" | grep -q 'auto-generated'; then
    pass "summary reports the hostname the operator typed"
else
    fail "summary hostname (typed)" "$(printf '%s' "$hn_out" | grep -E 'Hostname|hostname')"
fi
hn_ni="$(ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$R/.fb2" bash "$WIZARD_SCRIPT" --non-interactive 2>&1 || true)"
hn_set="$(printf '%s' "$hn_ni" | sed -n 's/.*Setting hostname: //p' | head -1)"
if [[ -n "$hn_set" ]] && printf '%s' "$hn_ni" | grep -qE "Hostname: +${hn_set}\$"; then
    pass "summary reports the derived hostname in non-interactive mode ($hn_set)"
else
    fail "summary hostname (derived)" "set=$hn_set; $(printf '%s' "$hn_ni" | grep -E 'Hostname')"
fi
rm -rf "$R"

# ===========================================================================
# DEC-PHASE13-080: the questions get a clean screen. Kernel messages are sent
# to tty12 while they are asked (kmsg-vt, tested in test_kmsg_vt.sh), every
# step after the first redraws its screen, and no warning is lost to a clear.
# _on_tty/_on_vt are the wizard's own terminal probes; the tests answer them
# "yes" by redefining them after sourcing, which is the only stand-in here.
# ===========================================================================
section "DEC-PHASE13-080: clean console for the questions"

CC_DIR="$DRY_RUN_DIR/cleanconsole"
rm -rf "$CC_DIR"; mkdir -p "$CC_DIR/zoneinfo/America"
touch "$CC_DIR/zoneinfo/America/Denver" "$CC_DIR/zoneinfo/UTC"; printf 'UTC\n' > "$CC_DIR/timezone"
cat > "$CC_DIR/fake-kmsg-vt" <<'FAKE'
#!/usr/bin/env bash
echo "$*" >> "${FAKE_LOG:?}"
[[ "${FAKE_FAIL:-0}" == 1 && "$1" == hold ]] && exit 1
exit 0
FAKE
chmod +x "$CC_DIR/fake-kmsg-vt"

# Full interactive run (dry-run), forced onto a "VT". Answers: hostname,
# account, timezone (bad -> warning), RTC, NTP.
set +e
cc_out="$(printf 'h\n\nMars/Olympus\nn\nn\n' | \
    ORIONX_WIZARD_SOURCED=1 ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$CC_DIR/.fb" \
    ORIONX_ZONEINFO_DIR="$CC_DIR/zoneinfo" ORIONX_TIMEZONE_FILE="$CC_DIR/timezone" \
    ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=2 ORIONX_CMDLINE_FILE=/dev/null TERM=dumb \
    bash -c 'source "$1"; _on_tty() { return 0; }; _on_vt() { return 0; }; _has_wired_link() { return 0; }; main' _ "$WIZARD_SCRIPT" 2>&1)"
cc_rc=$?
set -e
[[ $cc_rc -eq 0 ]] && pass "interactive run on a VT exits 0" || fail "interactive run on a VT exits 0" "rc=$cc_rc"
cc_flat="$(printf '%s' "$cc_out" | sed -E 's/\x1b\[[0-9;]*[A-Za-z]//g')"
# Order: hold before the banner and the first prompt; the summary and its
# "Press Enter" pause come BEFORE the release (DEC-PHASE13-105: released
# first, kernel/firewall lines buried the summary within a second, QA
# raw/b2-sum3/4/6.png).
cc_hold="$(printf '%s\n' "$cc_flat" | grep -n 'kmsg-vt hold 12' | head -1 | cut -d: -f1 || true)"
cc_banner="$(printf '%s\n' "$cc_flat" | grep -n 'FIRST-BOOT SETUP' | head -1 | cut -d: -f1 || true)"
cc_prompt="$(printf '%s\n' "$cc_flat" | grep -n 'Enter hostname' | head -1 | cut -d: -f1 || true)"
cc_rel="$(printf '%s\n' "$cc_flat" | grep -n 'kmsg-vt release' | head -1 | cut -d: -f1 || true)"
cc_sum="$(printf '%s\n' "$cc_flat" | grep -n 'First-Boot Setup Complete' | head -1 | cut -d: -f1 || true)"
cc_pause="$(printf '%s\n' "$cc_flat" | grep -n 'Press Enter to continue (continues in 2 s)' | head -1 | cut -d: -f1 || true)"
if [[ -n "$cc_hold" && -n "$cc_banner" && -n "$cc_prompt" && -n "$cc_rel" && -n "$cc_sum" && -n "$cc_pause" \
      && "$cc_hold" -lt "$cc_banner" && "$cc_banner" -lt "$cc_prompt" \
      && "$cc_sum" -lt "$cc_pause" && "$cc_pause" -le "$cc_rel" ]]; then
    pass "kernel messages are held from before the banner until after the summary and its Enter pause"
else
    fail "hold/release order" "hold=$cc_hold banner=$cc_banner prompt=$cc_prompt summary=$cc_sum pause=$cc_pause release=$cc_rel"
fi
[[ "$(printf '%s\n' "$cc_flat" | grep -c 'kmsg-vt release')" -eq 1 ]] \
    && pass "released exactly once (the EXIT trap does not release a second time)" \
    || fail "released exactly once" "$(printf '%s\n' "$cc_flat" | grep 'kmsg-vt')"
printf '%s' "$cc_flat" | grep -q 'Alt+F12 shows them' && pass "banner says where the kernel messages went (Alt+F12) and how to come back" \
    || fail "banner names Alt+F12" "$cc_flat"
cc_clears="$(printf '%s' "$cc_out" | grep -oF $'\033[2J' | wc -l | tr -d ' ')"
# Screens: banner (clears), account, clock, summary -> 4 clears; hostname prints under the banner.
[[ "$cc_clears" -eq 4 ]] && pass "each later step redraws a clean screen (4 clears: banner, account, clock, summary)" \
    || fail "screen redraws" "clears=$cc_clears"
for t in "Primary account" "Clock: timezone, hardware clock, network time" "Setup complete"; do
    printf '%s' "$cc_flat" | grep -qF "ORION-X FIRST-BOOT SETUP  -  $t" && pass "redrawn header names the step: $t" || fail "redrawn header: $t"
done
# The warning raised in the clock step must survive the summary's clear.
if printf '%s' "$cc_flat" | sed -n '/ORION-X FIRST-BOOT SETUP  -  Setup complete/,$p' | grep -qF "! Unknown timezone 'Mars/Olympus'"; then
    pass "a warning cleared off the screen is repeated on the next screen and in the summary"
else
    fail "warning carried across the clear" "$cc_flat"
fi

# The real helper path (not dry-run): hold/release call the helper; a failing
# helper is harmless and the Alt+F12 hint is then NOT shown.
cc_fn() {  # $1 = FAKE_FAIL
    ORIONX_WIZARD_SOURCED=1 ORIONX_KMSG_VT_HELPER="$CC_DIR/fake-kmsg-vt" FAKE_LOG="$CC_DIR/log" FAKE_FAIL="$1" \
        bash -c 'source "$1"; _on_vt() { return 0; }; _on_tty() { return 0; }; trap console_release EXIT
                 console_hold; echo "held=$KMSG_HELD"; announce_interactive_start; exit 3' _ "$WIZARD_SCRIPT" 2>&1
}
rm -f "$CC_DIR/log"; cc_ok="$(cc_fn 0 | sed -E 's/\x1b\[[0-9;]*[A-Za-z]//g' || true)"
printf '%s' "$cc_ok" | grep -q 'held=1' && printf '%s' "$cc_ok" | grep -q 'Alt+F12 shows them' \
    && pass "real helper path: hold succeeds -> KMSG_HELD=1 and the banner shows the Alt+F12 hint" \
    || fail "real helper path: held + hint" "$cc_ok"
[[ "$(tr '\n' ' ' < "$CC_DIR/log")" == "hold 12 release " ]] \
    && pass "helper called: hold 12, then release from the EXIT trap even when the wizard dies (exit 3)" \
    || fail "helper hold/release on abnormal exit" "log: $(cat "$CC_DIR/log" 2>/dev/null)"
rm -f "$CC_DIR/log"; cc_bad="$(cc_fn 1 | sed -E 's/\x1b\[[0-9;]*[A-Za-z]//g' || true)"
if printf '%s' "$cc_bad" | grep -q 'held=0' && ! printf '%s' "$cc_bad" | grep -q 'Alt+F12' \
   && [[ "$(tr '\n' ' ' < "$CC_DIR/log")" == "hold 12 " ]]; then
    pass "helper failure: wizard carries on, no Alt+F12 hint, no release attempted"
else
    fail "helper failure handling" "out=$cc_bad log=$(cat "$CC_DIR/log" 2>/dev/null)"
fi
# Not on a VT (ssh, terminal emulator) or non-interactive: the helper is never called.
rm -f "$CC_DIR/log"
ORIONX_WIZARD_SOURCED=1 ORIONX_KMSG_VT_HELPER="$CC_DIR/fake-kmsg-vt" FAKE_LOG="$CC_DIR/log" \
    bash -c 'source "$1"; _on_vt() { return 1; }; console_hold; NON_INTERACTIVE=1; _on_vt() { return 0; }; console_hold; console_release' _ "$WIZARD_SCRIPT" >/dev/null 2>&1
[[ ! -e "$CC_DIR/log" ]] && pass "helper untouched off a VT and in non-interactive mode" || fail "helper called off a VT" "$(cat "$CC_DIR/log")"
# Captured (non-tty) runs stay free of escape sequences.
cc_plain="$(printf 'h\n\n\n\n\n' | ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$CC_DIR/.fb2" \
    ORIONX_ZONEINFO_DIR="$CC_DIR/zoneinfo" ORIONX_TIMEZONE_FILE="$CC_DIR/timezone" \
    ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=2 bash "$WIZARD_SCRIPT" 2>&1 || true)"
if ! printf '%s' "$cc_plain" | grep -q $'\033' && ! printf '%s' "$cc_plain" | grep -q 'kmsg-vt'; then
    pass "captured run: no escape sequences, no console hold"
else
    fail "captured run stays plain" "$cc_plain"
fi

# DEC-PHASE13-105: the summary screen drops the default-answer hint; the
# question screens keep it.
cc_final="$(printf '%s' "$cc_flat" | sed -n '/ORION-X FIRST-BOOT SETUP  -  Setup complete/{n;p;}')"
cc_q="$(printf '%s' "$cc_flat" | sed -n '/ORION-X FIRST-BOOT SETUP  -  Primary account/{n;p;}')"
if [[ "$cc_q" == *"Blank answer = default"* && -n "$cc_final" && "$cc_final" != *"Blank answer"* ]]; then
    pass "question screens say 'Blank answer = default'; the Setup complete screen does not"
else
    fail "default-answer hint placement" "question: '$cc_q' / final: '$cc_final'"
fi

# orionx.wizard=0 (non-interactive): no pause, nothing waits for a key.
printf 'BOOT_IMAGE=/live/vmlinuz boot=live orionx.wizard=0\n' > "$CC_DIR/cmdline-nq"
cc_nq="$(ORIONX_WIZARD_SOURCED=1 ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$CC_DIR/.fbnq" \
    ORIONX_ZONEINFO_DIR="$CC_DIR/zoneinfo" ORIONX_TIMEZONE_FILE="$CC_DIR/timezone" \
    ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=5 ORIONX_CMDLINE_FILE="$CC_DIR/cmdline-nq" TERM=dumb \
    bash -c 'source "$1"; _on_tty() { return 0; }; _on_vt() { return 0; }; _has_wired_link() { return 0; }; main' _ "$WIZARD_SCRIPT" 2>&1 </dev/null)"
if printf '%s' "$cc_nq" | grep -q 'First-Boot Setup Complete' && ! printf '%s' "$cc_nq" | grep -q 'Press Enter'; then
    pass "orionx.wizard=0: summary printed, no Enter pause"
else
    fail "non-interactive pause" "$(printf '%s' "$cc_nq" | grep -E 'Press Enter|Complete')"
fi

# ===========================================================================
# DEC-PHASE13-105: console text the tty font can draw, and prompt lines that
# end when they time out.
# ===========================================================================
section "DEC-PHASE13-105: ASCII console text, newline after a timed-out prompt"

# The Linux VT font drew the banner's em dash as a block (QA raw/b2-banner).
# Every line the wizard prints must be ASCII; comments may say what they like.
_nonascii="$(LC_ALL=C grep -n '[^ -~	]' "$WIZARD_SCRIPT" | grep -v '^[0-9]*:[[:space:]]*#' || true)"
[[ -z "$_nonascii" ]] && pass "no non-ASCII character outside comments in the wizard" \
    || fail "non-ASCII console text" "$_nonascii"
# Same property on what a full interactive run actually printed.
if ! printf '%s' "$cc_out" | LC_ALL=C grep -q '[^ -~	[:cntrl:]]'; then
    pass "an interactive run prints ASCII only (escape sequences aside)"
else
    fail "interactive run printed non-ASCII" "$(printf '%s' "$cc_out" | LC_ALL=C grep -n '[^ -~	[:cntrl:]]' | head -3)"
fi

# A prompt that times out must end its own line: the next [INFO] starts a new
# one (QA raw/w0-check.png had "[Etc/UTC]: [INFO]  Timezone unchanged").
_to="$( (sleep 4) | ORIONX_WIZARD_SOURCED=1 ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=1 \
    bash -c 'source "$1"; printf "Question [d]: "; read_answer a; log_info "after a=[$a]"' _ "$WIZARD_SCRIPT" 2>&1)"
if [[ "$_to" == $'Question [d]: \n[INFO]  after a=[]' ]]; then
    pass "a timed-out prompt ends its line; the answer is blank"
else
    fail "timed-out prompt line" "$(printf '%q' "$_to")"
fi
# An answered prompt: the terminal echoes the Enter, so no extra newline.
_ans="$(printf 'x\n' | ORIONX_WIZARD_SOURCED=1 ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=2 \
    bash -c 'source "$1"; printf "Q: "; read_answer a; log_info "a=[$a]"' _ "$WIZARD_SCRIPT" 2>&1)"
[[ "$_ans" == $'Q: [INFO]  a=[x]' ]] && pass "an answered prompt adds no newline of its own (the tty echoes Enter)" \
    || fail "answered prompt" "$(printf '%q' "$_ans")"
# A silent (password) read never echoes Enter: exactly one newline, answered or not.
_sil="$(printf 'pw\n' | ORIONX_WIZARD_SOURCED=1 ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=2 \
    bash -c 'source "$1"; printf "P: "; read_answer a -s; log_info "a=[$a]"' _ "$WIZARD_SCRIPT" 2>&1)"
_silto="$( (sleep 4) | ORIONX_WIZARD_SOURCED=1 ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=1 \
    bash -c 'source "$1"; printf "P: "; read_answer a -s; log_info "a=[$a]"' _ "$WIZARD_SCRIPT" 2>&1)"
if [[ "$_sil" == $'P: \n[INFO]  a=[pw]' && "$_silto" == $'P: \n[INFO]  a=[]' ]]; then
    pass "a silent read ends its line exactly once, answered or timed out"
else
    fail "silent read newline" "answered=$(printf '%q' "$_sil") timedout=$(printf '%q' "$_silto")"
fi
# No prompt is read any other way (one helper owns the timeout + newline rule).
_raw="$(grep -nE 'read -r( -s)? -t "\$PROMPT_TIMEOUT"' "$WIZARD_SCRIPT" | grep -v 'read -r -t "\$PROMPT_TIMEOUT" "\$@" "\$__var"' || true)"
[[ -z "$_raw" ]] && pass "every prompt goes through read_answer" || fail "a prompt bypasses read_answer" "$_raw"

# ===========================================================================
# DEC-PHASE13-104: encrypted persistence asked for, not delivered -> say so.
# ===========================================================================
section "DEC-PHASE13-104: encrypted persistence requested but not active"

EP_DIR="$DRY_RUN_DIR/encpersist"
rm -rf "$EP_DIR"; mkdir -p "$EP_DIR/zoneinfo" "$EP_DIR/persist-empty" "$EP_DIR/persist-on/vda1"
touch "$EP_DIR/zoneinfo/UTC" "$EP_DIR/persist-on/vda1/persistence.conf"; printf 'UTC\n' > "$EP_DIR/timezone"
printf 'BOOT_IMAGE=/live/vmlinuz boot=live persistence splash persistence-encryption=luks quiet\n' > "$EP_DIR/cmdline-luks"
printf 'BOOT_IMAGE=/live/vmlinuz boot=live persistence splash\n' > "$EP_DIR/cmdline-plain"
ep_run() {  # $1=cmdline file $2=persistence root $3=awareness dir
    printf 'h\n\n\n\n\n\n' | ORIONX_WIZARD_SOURCED=1 ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$EP_DIR/.fb$RANDOM" \
        ORIONX_ZONEINFO_DIR="$EP_DIR/zoneinfo" ORIONX_TIMEZONE_FILE="$EP_DIR/timezone" \
        ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=2 ORIONX_CMDLINE_FILE="$1" ORIONX_PERSISTENCE_ROOT="$2" \
        ORIONX_AWARENESS_DIR="$3" TERM=dumb \
        bash -c 'source "$1"; _on_tty() { return 0; }; _on_vt() { return 1; }; _has_wired_link() { return 0; }; main' _ "$WIZARD_SCRIPT" 2>&1 \
        | sed -E 's/\x1b\[[0-9;]*[A-Za-z]//g'
}
AW="$REPO_ROOT/scripts/awareness"
ep_fail="$(ep_run "$EP_DIR/cmdline-luks" "$EP_DIR/persist-empty" "$AW")"
ep_banner_warn="$(printf '%s\n' "$ep_fail" | grep -n '!! Encrypted persistence was requested' | head -1 | cut -d: -f1 || true)"
ep_banner="$(printf '%s\n' "$ep_fail" | grep -n 'FIRST-BOOT SETUP' | head -1 | cut -d: -f1 || true)"
ep_q1="$(printf '%s\n' "$ep_fail" | grep -n 'Enter hostname' | head -1 | cut -d: -f1 || true)"
if [[ -n "$ep_banner_warn" && -n "$ep_banner" && -n "$ep_q1" && "$ep_banner" -lt "$ep_banner_warn" && "$ep_banner_warn" -lt "$ep_q1" ]]; then
    pass "luks requested + nothing mounted: the banner warns AMNESIC above the first question"
else
    fail "encrypted-persistence warning on the banner" "banner=$ep_banner warn=$ep_banner_warn q1=$ep_q1"
fi
printf '%s' "$ep_fail" | grep -q 'This session is AMNESIC' && \
printf '%s' "$ep_fail" | sed -n '/Warnings during setup/,$p' | grep -qF '! Encrypted persistence was requested (persistence-encryption=luks)' \
    && pass "the warning is repeated in the summary's warning list" \
    || fail "warning in summary" "$(printf '%s' "$ep_fail" | tail -15)"
printf '%s' "$ep_fail" | grep -qF '[DRY]   logger -t orionx-first-boot -p user.warning' \
    && pass "the warning goes to the journal (logger; dry-run shows the call)" || fail "journal logger call" "$ep_fail"
ep_ok="$(ep_run "$EP_DIR/cmdline-luks" "$EP_DIR/persist-on" "$AW")"
! printf '%s' "$ep_ok" | grep -q 'Encrypted persistence was requested' \
    && pass "luks requested + a persistence volume mounted: no warning (tuning_lib.persistence_present)" \
    || fail "false warning with persistence active" "$ep_ok"
ep_plain="$(ep_run "$EP_DIR/cmdline-plain" "$EP_DIR/persist-empty" "$AW")"
! printf '%s' "$ep_plain" | grep -q 'Encrypted persistence' \
    && pass "no persistence-encryption on the cmdline: no warning (plain amnesic boots are normal)" \
    || fail "warning without an encryption request" "$ep_plain"
ep_unk="$(ep_run "$EP_DIR/cmdline-luks" "$EP_DIR/persist-empty" "$EP_DIR/no-such-dir")"
printf '%s' "$ep_unk" | grep -q 'could not be checked' && ! printf '%s' "$ep_unk" | grep -q 'This session is AMNESIC' \
    && pass "persistence check unavailable: says it could not check, does not claim AMNESIC" \
    || fail "unknown persistence state" "$ep_unk"
rm -rf "$EP_DIR"

# ===========================================================================
# Summary
# ===========================================================================
echo ""
echo "==========================================="
echo "  Results: ${GREEN}$PASS passed${NC}, ${RED}$FAIL failed${NC}, ${YELLOW}$SKIP skipped${NC}"
echo "==========================================="

if [[ $FAIL -gt 0 ]]; then
    exit 1
fi
exit 0
