#!/usr/bin/env bash
# shellcheck shell=bash disable=SC2015  # `test && pass || fail`: pass() always returns 0
# ---------------------------------------------------------------------------
# test_operator_sudoers.sh — DEC-PHASE13-123: once the first-boot wizard has
# set the operator's password, sudo asks for it except for a reviewed list of
# Orion-X commands, and live-config's approve-everything polkit rule is gone.
#
# Checks, in order:
#   1. the template's allowlist: absolute /usr/bin paths that the 0700 hook
#      links to Orion-X scripts in this repo, no interpreter or generic tool,
#      every entry's arguments pinned (literal, "" or a ^...$ regex with no
#      path in it);
#   2. no SETENV, no !env_reset, no env_keep; runcwd=/ for the list; the
#      password line comes before the NOPASSWD line (sudo: last match wins);
#   3. rendering for a sample name: 0440, valid under `visudo -cf` (skipped
#      when visudo is absent, and said so), refused for a bad name, refused
#      when visudo is missing (fail closed), rolled back when the whole
#      configuration does not check;
#   4. the wizard installs it only after chpasswd succeeded, neutralises the
#      polkit rule only then, and says plainly when sudo stays password-free;
#   5. an account rename renders an existing drop-in for the new name;
#   6. every Cockpit/menu `sudo` launch runs in a terminal, so commands that
#      now ask for the password can show the prompt.
#
# Usage: bash tests/unit/test_operator_sudoers.sh
# ---------------------------------------------------------------------------
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
GREEN='\033[0;32m'; RED='\033[0;31m'; YELLOW='\033[0;33m'; NC='\033[0m'
PASS=0; FAIL=0; SKIP=0
pass() { PASS=$((PASS+1)); printf "  ${GREEN}PASS${NC}: %s\n" "$1"; }
fail() { FAIL=$((FAIL+1)); printf "  ${RED}FAIL${NC}: %s -- %s\n" "$1" "${2:-}"; }
skip() { SKIP=$((SKIP+1)); printf "  ${YELLOW}SKIP${NC}: %s -- %s\n" "$1" "${2:-}"; }
section() { printf "\n[%s]\n" "$1"; }

WIZARD="$REPO_ROOT/scripts/security/first-boot-wizard.sh"
TEMPLATE="$REPO_ROOT/scripts/security/orionx-operator.sudoers.in"
HOOK0700="$REPO_ROOT/iso/config/hooks/live/0700-orionx-setup.hook.chroot"

mkdir -p "$REPO_ROOT/tmp"
WORK="$(mktemp -d "$REPO_ROOT/tmp/operator-sudoers.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

# The drop-in targets the image's sudo: Debian trixie's classic sudo 1.9.16
# (regex arguments and per-command runcwd need classic sudo >= 1.9.10).
# sudo-rs, which ubuntu-26.04 CI runners ship, rejects that syntax, so a
# sudo-rs visudo would make this suite test the wrong sudo. On such a host the
# suite skips as a whole and says so; lint.yml runs it again inside
# debian:trixie-slim with Debian's own sudo, which is the check that counts.
if command -v visudo >/dev/null 2>&1 \
    && ! visudo -V 2>/dev/null | head -1 | grep -qi '^visudo version 1\.'; then
    printf "  ${YELLOW}SKIP${NC}: whole suite -- visudo here is not classic sudo (%s); run in debian:trixie (lint.yml step 'Sudoers drop-in under Debian sudo')\n" \
        "$(visudo -V 2>/dev/null | head -1)"
    exit 0
fi

HAVE_VISUDO=0
command -v visudo >/dev/null 2>&1 && HAVE_VISUDO=1

# ---------------------------------------------------------------------------
section "1. allowlist entries"
# ---------------------------------------------------------------------------
[[ -f "$TEMPLATE" ]] && pass "template ships beside the wizard" || fail "template" "$TEMPLATE missing"

ENTRIES="$WORK/entries"
python3 -I - "$TEMPLATE" "$HOOK0700" "$REPO_ROOT" > "$ENTRIES" <<'PY'
import re, sys
from pathlib import Path
tpl, hook, repo = sys.argv[1], sys.argv[2], Path(sys.argv[3])
lines = [l for l in Path(tpl).read_text().splitlines() if not l.lstrip().startswith("#")]
text = "\n".join(lines).replace("\\\n", " ")
m = re.search(r"^Cmnd_Alias ORIONX_OPERATOR_NOPASSWD = (.*)$", text, re.M)
if not m:
    print("ERR no Cmnd_Alias ORIONX_OPERATOR_NOPASSWD"); sys.exit(0)
script_map = dict(re.findall(r'\["([^"]+)"\]="(/opt/orionx/scripts/[^"]+)"', Path(hook).read_text()))
for e in (x.strip() for x in m.group(1).split(",")):
    path, _, args = e.partition(" ")
    src = script_map.get(Path(path).name, "")
    repo_file = repo / "scripts" / src[len("/opt/orionx/scripts/"):] if src else None
    ok = "yes" if repo_file and repo_file.is_file() else "no"
    print(f"{path}\t{args.strip()}\t{ok}\t{repo_file or ''}")
PY
if grep -q '^ERR' "$ENTRIES"; then fail "template parses" "$(cat "$ENTRIES")"; fi
N="$(wc -l < "$ENTRIES" | tr -d ' ')"
[[ "$N" -ge 10 ]] && pass "allowlist parsed ($N entries)" || fail "allowlist parsed" "$N entries"

# Interpreters, shells, editors, pagers, package managers, file writers and
# anything else that runs or writes what it is given.
FORBIDDEN=' sh bash dash zsh ksh csh tcsh fish busybox python python3 perl ruby node lua php env xargs find awk gawk mawk sed tee cp mv dd install rsync tar cpio ln chmod chown vi vim vim.basic nano ed less more man journalctl systemctl apt apt-get dpkg pip pip3 git make sudo su nmcli ip iptables nft visudo passwd chpasswd usermod crontab at docker ssh scp curl wget gdb strace '
bad_path=(); bad_tool=(); bad_repo=(); bad_args=()
while IFS=$'\t' read -r path args ok _repo_file; do
    [[ "$path" == /usr/bin/* ]] || bad_path+=("$path")
    case "$FORBIDDEN" in *" $(basename "$path") "*) bad_tool+=("$path") ;; esac
    [[ "$ok" == yes ]] || bad_repo+=("$path")
    if [[ "$args" == '""' ]]; then :
    elif [[ "$args" =~ ^\^.*\$$ ]]; then
        [[ "$args" == */* ]] && bad_args+=("$path $args (regex can name a path)")
    elif [[ "$args" =~ ^--?[a-z][a-z-]*( [a-z][a-z-]*)*$ || "$args" =~ ^[a-z][a-z-]*( [a-z][a-z-]*)*$ ]]; then :
    else
        bad_args+=("$path '${args}'")
    fi
done < "$ENTRIES"
[[ ${#bad_path[@]} -eq 0 ]] && pass "every entry is an absolute /usr/bin path" || fail "absolute /usr/bin paths" "${bad_path[*]}"
[[ ${#bad_tool[@]} -eq 0 ]] && pass "no interpreter, shell, editor or generic tool on the list" || fail "forbidden tools" "${bad_tool[*]}"
[[ ${#bad_repo[@]} -eq 0 ]] && pass "every entry is an Orion-X script the 0700 hook links into /usr/bin" || fail "image tree" "${bad_repo[*]}"
[[ ${#bad_args[@]} -eq 0 ]] && pass "every entry's arguments are pinned (literal words, \"\" or a ^...\$ regex without a path)" || fail "pinned arguments" "${bad_args[*]}"
for left_off in orionx-wizard orionx-optional setup-matrix.sh setup-wireguard.sh run-lynis.sh; do
    if cut -f1 "$ENTRIES" | grep -q "/$left_off\$"; then fail "$left_off asks for the password" "it is on the NOPASSWD list"
    else pass "$left_off is not on the NOPASSWD list"; fi
done
offlist="$(cut -f2 "$ENTRIES" | grep -nwE 'export|--to|--dir|--state-dir|--config|generate|install|approve|run|renew|autonomy|--profile|--output-dir' || true)"
[[ -z "$offlist" ]] \
    && pass "export, --config, psk generate/install, candidates approve, heal run/renew/autonomy stay off" \
    || fail "reviewed-out subcommands stay off" "$offlist"

# ---------------------------------------------------------------------------
section "2. environment and rule order"
# ---------------------------------------------------------------------------
CODE="$(grep -vE '^[[:space:]]*#' "$TEMPLATE")"
if printf '%s\n' "$CODE" | grep -qE 'SETENV|env_reset|env_keep|env_check|env_delete|secure_path|authenticate|NOEXEC'; then
    fail "no SETENV / env_reset / env_keep / secure_path overrides" "$(printf '%s\n' "$CODE" | grep -E 'SETENV|env_|secure_path|authenticate')"
else
    pass "no SETENV, !env_reset, env_keep or secure_path override (sudo's env_reset applies)"
fi
printf '%s\n' "$CODE" | grep -qx 'Defaults!ORIONX_OPERATOR_NOPASSWD runcwd=/' \
    && pass "listed commands start in / (runcwd=/)" || fail "runcwd=/" "missing"
SPECS="$(printf '%s\n' "$CODE" | grep -E '^@OPERATOR@ ')"
EXPECT=$'@OPERATOR@ ALL=(ALL:ALL) ALL\n@OPERATOR@ ALL=(root) NOPASSWD: ORIONX_OPERATOR_NOPASSWD'
[[ "$SPECS" == "$EXPECT" ]] && pass "password line first, NOPASSWD alias line last (last match wins)" \
    || fail "user specs" "$SPECS"
[[ "$(printf '%s\n' "$CODE" | grep -c 'NOPASSWD:')" -eq 1 ]] && ! printf '%s\n' "$CODE" | grep -q 'NOPASSWD: *ALL' \
    && pass "NOPASSWD only for the alias, never ALL" || fail "NOPASSWD scope" "$(printf '%s\n' "$CODE" | grep NOPASSWD)"

# ---------------------------------------------------------------------------
section "3. render, check, install"
# ---------------------------------------------------------------------------
# wiz ENV... -- BASH: run BASH with the wizard's functions loaded.
wiz() {
    local -a envs=()
    while [[ "$1" != "--" ]]; do envs+=("$1"); shift; done
    shift
    env ORIONX_WIZARD_SOURCED=1 ORIONX_SUDOERS_TEMPLATE="$TEMPLATE" "${envs[@]}" \
        bash -c 'source "$1"; shift; eval "$1"' _ "$WIZARD" "$@"
}

R="$WORK/render"; mkdir -p "$R/sudoers.d"
printf 'root ALL=(ALL) ALL\n@includedir %s/sudoers.d\n' "$R" > "$R/sudoers"
if [[ $HAVE_VISUDO -eq 1 ]]; then
    wiz ORIONX_SUDOERS_OPERATOR="$R/sudoers.d/zz-orionx-operator" ORIONX_SUDOERS_MAIN="$R/sudoers" -- \
        '_install_operator_sudoers jdoe' > "$R/out" 2>&1; rc=$?
    F="$R/sudoers.d/zz-orionx-operator"
    [[ $rc -eq 0 && -f "$F" ]] && pass "rendered and installed for 'jdoe'" || fail "render jdoe" "rc=$rc $(cat "$R/out")"
    PERM="$(stat -c '%a' "$F" 2>/dev/null || stat -f '%Lp' "$F" 2>/dev/null)"
    [[ "$PERM" == "440" ]] && pass "drop-in is 0440" || fail "drop-in mode" "$PERM"
    grep -qx 'jdoe ALL=(ALL:ALL) ALL' "$F" && grep -qx 'jdoe ALL=(root) NOPASSWD: ORIONX_OPERATOR_NOPASSWD' "$F" && ! grep -q '@OPERATOR@' "$F" \
        && pass "operator name substituted everywhere" || fail "substitution" "$(grep -n 'jdoe\|@OPERATOR@' "$F")"
    out="$(visudo -cf "$F" 2>&1)" && pass "visudo -cf accepts the rendered drop-in ($(visudo -V 2>/dev/null | head -1))" || fail "visudo -cf" "$out"
    leftover=("$R"/sudoers.d/.[!.]*)
    [[ -e "${leftover[0]}" ]] && fail "no temp file left behind" "${leftover[*]}" || pass "no temp file left behind"

    # The whole configuration must check, or the drop-in is taken out again.
    printf 'this is not sudoers\n' > "$R/broken-main"
    wiz ORIONX_SUDOERS_OPERATOR="$R/sudoers.d/zz-orionx-operator" ORIONX_SUDOERS_MAIN="$R/broken-main" -- \
        '_install_operator_sudoers jdoe' > "$R/out" 2>&1; rc=$?
    [[ $rc -ne 0 && ! -e "$F" ]] && grep -q 'removed it' "$R/out" \
        && pass "drop-in removed again when the whole configuration does not check" || fail "rollback" "rc=$rc $(cat "$R/out")"
else
    skip "render + visudo -cf" "visudo is not installed on this host; the rendered drop-in was NOT syntax-checked"
fi

rm -f "$R/sudoers.d/zz-orionx-operator"
wiz ORIONX_SUDOERS_OPERATOR="$R/sudoers.d/zz-orionx-operator" ORIONX_SUDOERS_MAIN="$R/sudoers" -- \
    '_install_operator_sudoers "bad name"' > "$R/out" 2>&1; rc=$?
[[ $rc -ne 0 && ! -e "$R/sudoers.d/zz-orionx-operator" ]] && pass "a name that is not a login name is refused" || fail "bad name" "rc=$rc"

# Fail closed: no visudo on PATH, no install.
NOVIS="$WORK/novisudo"; mkdir -p "$NOVIS"
for t in bash basename cat cut grep head tr sed chmod chown mktemp mv rm dirname readlink id; do
    p="$(command -v "$t")" && ln -sf "$p" "$NOVIS/$t"
done
wiz PATH="$NOVIS" ORIONX_SUDOERS_OPERATOR="$R/sudoers.d/zz-orionx-operator" -- \
    '_install_operator_sudoers jdoe' > "$R/out" 2>&1; rc=$?
[[ $rc -ne 0 && ! -e "$R/sudoers.d/zz-orionx-operator" ]] && grep -q 'visudo is missing' "$R/out" \
    && pass "without visudo nothing is installed (an unchecked sudoers file could lock sudo)" || fail "fail closed" "rc=$rc $(cat "$R/out")"

# ---------------------------------------------------------------------------
section "4. installed only after the password was set"
# ---------------------------------------------------------------------------
# flow NAME CHPASSWD_RC OPERATOR_NAME INPUT: run the account step and the
# sudo step with stubs for chpasswd, logger and the uid-1000 lookup.
flow() {
    local crc="$2" op="$3" input="$4" d="$WORK/flow-$1"
    mkdir -p "$d/sudoers.d"
    printf 'root ALL=(ALL) ALL\n@includedir %s/sudoers.d\n' "$d" > "$d/sudoers"
    printf 'orionx-operator ALL=(ALL) NOPASSWD: ALL\n' > "$d/sudoers.d/live"
    printf 'polkit.addRule(function(action, subject) {\n  if (subject.user === "orionx-operator") { return polkit.Result.YES; }\n});\n' > "$d/sudo_on_live.rules"
    printf '%b' "$input" | wiz ORIONX_FIRST_BOOT_DRY_RUN=0 ORIONX_FIRST_BOOT_PROMPT_TIMEOUT=2 \
        ORIONX_SUDOERS_OPERATOR="$d/sudoers.d/zz-orionx-operator" ORIONX_SUDOERS_MAIN="$d/sudoers" \
        ORIONX_SUDOERS_LIVE="$d/sudoers.d/live" ORIONX_POLKIT_LIVE="$d/sudo_on_live.rules" \
        CRC="$crc" OPN="$op" JOURNAL="$d/journal" -- '
            chpasswd() { cat >/dev/null; return "$CRC"; }
            logger() { printf "%s\n" "$*" >> "$JOURNAL"; }
            _operator_name() { printf "%s\n" "$OPN"; }
            step_set_user_credentials; step_restrict_sudo; echo "POLICY=$SUDO_POLICY"' > "$d/out" 2>&1
    echo "$d"
}
VIS_NOTE=""; [[ $HAVE_VISUDO -eq 1 ]] || VIS_NOTE=" (visudo absent: expecting the fail-closed path)"

d="$(flow ok 0 orionx-operator '\nS3cret-pass\nS3cret-pass\n')"
if [[ $HAVE_VISUDO -eq 1 ]]; then
    [[ -f "$d/sudoers.d/zz-orionx-operator" ]] && grep -q 'POLICY=restricted' "$d/out" \
        && pass "password set: drop-in installed for the operator" || fail "password set" "$(cat "$d/out")"
    ! grep -q 'polkit.Result.YES' "$d/sudo_on_live.rules" && grep -q 'DEC-PHASE13-123' "$d/sudo_on_live.rules" \
        && pass "password set: live-config's approve-everything polkit rule replaced by a comment" || fail "polkit neutralised" "$(cat "$d/sudo_on_live.rules")"
    grep -qx 'orionx-operator ALL=(ALL) NOPASSWD: ALL' "$d/sudoers.d/live" \
        && pass "live-config's own file is left as it is (the later drop-in wins)" || fail "live untouched" "$(cat "$d/sudoers.d/live")"
    grep -q 'now asks for the password' "$d/journal" && pass "the journal records the change" || fail "journal (restricted)" "$(cat "$d/journal" 2>/dev/null)"
else
    skip "password set: drop-in installed" "visudo absent${VIS_NOTE}"
fi

for c in "mismatch 0 orionx-operator \\nS3cret-pass\\nother-pass\\n" \
         "blank 0 orionx-operator \\n\\n" \
         "chpasswd-fails 1 orionx-operator \\nS3cret-pass\\nS3cret-pass\\n" \
         "not-uid-1000 0 someone-else \\nS3cret-pass\\nS3cret-pass\\n"; do
    read -r nm crc op inp <<< "$c"
    d="$(flow "$nm" "$crc" "$op" "$inp")"
    if [[ ! -e "$d/sudoers.d/zz-orionx-operator" ]] && grep -q 'POLICY=open' "$d/out" && grep -q 'polkit.Result.YES' "$d/sudo_on_live.rules"; then
        pass "$nm: no drop-in, polkit rule untouched, sudo stays password-free"
    else
        fail "$nm" "$(cat "$d/out")"
    fi
    grep -q 'password-free' "$d/journal" 2>/dev/null && pass "$nm: the journal says sudo stays password-free" || fail "$nm journal" "$(cat "$d/journal" 2>/dev/null)"
done

# The no-questions boot (orionx.wizard=0 = --non-interactive): summary says so.
D="$WORK/noq"; mkdir -p "$D"
out="$(ORIONX_FIRST_BOOT_DRY_RUN=1 ORIONX_FIRST_BOOT_FLAG="$D/.done" ORIONX_SUDOERS_OPERATOR="$D/zz" bash "$WIZARD" --non-interactive 2>&1)"
printf '%s' "$out" | grep -q 'sudo stays password-free' && printf '%s' "$out" | grep -qE '^  sudo: +no password asked' && [[ ! -e "$D/zz" ]] \
    && pass "no-questions boot: summary and log say sudo stays password-free" || fail "non-interactive summary" "$out"
LC_ALL=C grep -q '[^ -~]' <<< "$out" && fail "wizard output stays ASCII" "non-ASCII byte" || pass "wizard output stays ASCII"

# ---------------------------------------------------------------------------
section "5. rename keeps the restriction"
# ---------------------------------------------------------------------------
if [[ $HAVE_VISUDO -eq 1 ]]; then
    d="$WORK/rename"; mkdir -p "$d/sudoers.d"
    printf 'root ALL=(ALL) ALL\n@includedir %s/sudoers.d\n' "$d" > "$d/sudoers"
    sed 's/@OPERATOR@/orionx-operator/g' "$TEMPLATE" > "$d/sudoers.d/zz-orionx-operator"
    printf 'orionx-operator ALL=(ALL) NOPASSWD: ALL\n' > "$d/sudoers.d/live"
    wiz ORIONX_SUDOERS_OPERATOR="$d/sudoers.d/zz-orionx-operator" ORIONX_SUDOERS_MAIN="$d/sudoers" \
        ORIONX_SUDOERS_LIVE="$d/sudoers.d/live" ORIONX_POLKIT_LIVE="$d/none" -- \
        '_operator_name() { echo jdoe; }; _repoint_privileges orionx-operator jdoe' > "$d/out" 2>&1
    grep -qx 'jdoe ALL=(ALL:ALL) ALL' "$d/sudoers.d/zz-orionx-operator" && ! grep -q '^orionx-operator ' "$d/sudoers.d/zz-orionx-operator" \
        && pass "an existing drop-in follows the renamed account" || fail "rename re-render" "$(cat "$d/out")"
else
    skip "rename re-render" "visudo absent"
fi

# ---------------------------------------------------------------------------
section "6. sudo launches can prompt"
# ---------------------------------------------------------------------------
# The Cockpit passes sudo argv to ux.launch_in_terminal only; menu entries
# that use sudo run it inside xfce4-terminal. A GUI launch with no terminal
# would fail silently now that most sudo calls ask for a password.
# One exception: `sudo -n` never prompts, so it cannot hang or fail unseen;
# it is allowed where the caller reports a refusal (Approve, DEC-PHASE13-225,
# which names the command to run by hand).
silent="$(python3 -I - "$REPO_ROOT/scripts" <<'PY'
import sys
from pathlib import Path
for f in sorted(Path(sys.argv[1]).rglob("*.py")):
    if "orionx-imager" in f.parts:      # host-side writer (macOS/Linux), not on the deck
        continue
    lines = f.read_text(errors="replace").splitlines()
    for i, line in enumerate(lines):
        if '["sudo"' in line.replace("[ ", "[") and '["sudo", "-n"' not in line:
            if not any("launch_in_terminal(" in l for l in lines[max(0, i - 2):i + 1]):
                print(f"{f}:{i + 1}: {line.strip()}")
PY
)"
[[ -z "$silent" ]] && pass "every Cockpit sudo argv goes to launch_in_terminal" || fail "sudo outside a terminal" "$silent"
menu="$(grep -rhE '^Exec=.*\bsudo\b' "$HOOK0700" "$REPO_ROOT/iso/config/includes.chroot/usr/share/applications" 2>/dev/null | grep -v 'xfce4-terminal' || true)"
[[ -z "$menu" ]] && pass "every menu entry that runs sudo runs it in xfce4-terminal" || fail "menu sudo without terminal" "$menu"

printf "\n==========================================\n"
printf "  Results: %d passed, %d failed, %d skipped\n" "$PASS" "$FAIL" "$SKIP"
printf "==========================================\n"
[[ $FAIL -eq 0 ]]
