#!/usr/bin/env bash
# shellcheck shell=bash
#
# first-boot-wizard.sh — Orion-X First-Boot Setup Wizard
#
# Runs once on first boot to configure a fresh Orion-X node. Interactive on the
# console (tty1) via orionx-first-boot.service, BEFORE the display manager:
#   1. Set hostname
#   2. Set primary account username + password (rename the live user if changed)
#   3. Wi-Fi setup (SSID + password) — only when there is no wired link
#   4. Clock: timezone, hardware-clock convention (Windows dual-boot), and
#      opt-in network time sync (DEC-PHASE13-032, #148)
#   5. Matrix admin registration (only if Synapse is already set up)
#   6. Report the SSH posture (sshd is NOT started at boot; --skip-ssh also
#      stops it now)
#   7. Write completion flag to prevent re-runs
#   (Mesh keys are created by `orionx-mesh join`, the single authority, not
#   here: DEC-PHASE12-105.)
#
# Designed to run as a systemd oneshot service (see orionx-first-boot.service)
# or manually via CLI (`sudo orionx-wizard`). Every prompt has an input timeout
# (falls back to defaults) so the wizard always completes and never hangs boot.
# Supports --non-interactive for automated deployments / CI (skips all prompts).
#
# Environment variables:
#   ORIONX_FIRST_BOOT_DRY_RUN  — Set to 1 to skip real system calls
#                                 (passwd, systemctl, hostnamectl). Used in CI/tests.
#   ORIONX_FIRST_BOOT_FLAG     — Override path for the completion flag file.
#                                 Defaults to /var/lib/orionx/.first-boot-done.
#
# @decision DEC-SEC-003
# @title First-boot wizard for Orion-X node initialization
# @status accepted
# @rationale A dedicated first-boot wizard ensures every node starts from a
#   known-good configuration. Running as a systemd oneshot with a flag-file
#   guard guarantees exactly-once execution. Dry-run mode enables safe testing
#   without root privileges or real system mutations. The wizard consolidates
#   hostname, credentials, WireGuard keys, and Matrix setup into a single
#   auditable entry point — reducing misconfiguration risk and ensuring
#   forensic readiness from first power-on.

# --version answers before anything else runs (#242, DEC-PHASE13-208).
if [ "${1:-}" = "--version" ]; then
    # shellcheck source=/dev/null
    . "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../orionx_version.sh" || exit 1
    orionx_version_main orionx-wizard "${@:2}"; exit 0
fi

set -euo pipefail

# ---------------------------------------------------------------------------
# Constants & defaults
# ---------------------------------------------------------------------------

readonly VERSION="1.0.0"
SCRIPT_NAME="$(basename "$0")"
readonly SCRIPT_NAME

FLAG_FILE="${ORIONX_FIRST_BOOT_FLAG:-/var/lib/orionx/.first-boot-done}"
DRY_RUN="${ORIONX_FIRST_BOOT_DRY_RUN:-0}"

# CLI state
NON_INTERACTIVE=0
SKIP_SSH=0
CUSTOM_HOSTNAME=""
CUSTOM_TIMEZONE=""
RTC_LOCAL=0
ENABLE_NTP=0

# Clock authorities (DEC-PHASE13-032). Overridable for tests.
ZONEINFO_DIR="${ORIONX_ZONEINFO_DIR:-/usr/share/zoneinfo}"
TIMEZONE_FILE="${ORIONX_TIMEZONE_FILE:-/etc/timezone}"
LOCALTIME_LINK="${ORIONX_LOCALTIME_LINK:-/etc/localtime}"

# Primary live account (from live-config.username / DEC-PHASE11-012). The operator
# can rename it in the interactive wizard. Overridable for tests.
PRIMARY_USER="${ORIONX_PRIMARY_USER:-orionx-operator}"

# Per-prompt input timeout (seconds). If the operator walks away, prompts fall
# back to their defaults so the wizard always completes and never hangs the boot.
# UX-14 (DEC-PHASE12-106): 30 s, not 120 s — five prompts at 120 s held an
# unattended deck at a text console for up to ten minutes.
PROMPT_TIMEOUT="${ORIONX_FIRST_BOOT_PROMPT_TIMEOUT:-30}"

# Kernel command line (overridable for tests). `orionx.wizard=0` = no prompts.
CMDLINE_FILE="${ORIONX_CMDLINE_FILE:-/proc/cmdline}"

# live-config writes these naming the live user literally (0040-sudo,
# 1080-policykit); an account rename must repoint them (DEC-PHASE12-106).
SUDOERS_LIVE="${ORIONX_SUDOERS_LIVE:-/etc/sudoers.d/live}"
POLKIT_LIVE="${ORIONX_POLKIT_LIVE:-/usr/share/polkit-1/rules.d/sudo_on_live.rules}"
# DEC-PHASE13-123: once the wizard has set the operator's password, sudo asks
# for it except for the Orion-X commands in this drop-in. The template ships
# beside this script (/opt/orionx/scripts/security). Overridable for tests.
SUDOERS_OPERATOR="${ORIONX_SUDOERS_OPERATOR:-/etc/sudoers.d/zz-orionx-operator}"
SUDOERS_TEMPLATE="${ORIONX_SUDOERS_TEMPLATE:-$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/orionx-operator.sudoers.in}"
SUDOERS_MAIN="${ORIONX_SUDOERS_MAIN:-/etc/sudoers}"
PASSWORD_SET=0         # 1 once chpasswd succeeded in this run
SUDO_POLICY=""         # what the summary reports: restricted | open
WIFI_KEYFILE_DIR="${ORIONX_NM_CONN_DIR:-/etc/NetworkManager/system-connections}"
# DEC-PHASE13-099: every LightDM file that can name the autologin account.
# live-config's 0085-lightdm writes autologin-user=<live user> into the main
# lightdm.conf, which LightDM reads AFTER lightdm.conf.d, so it wins.
LIGHTDM_CONF="${ORIONX_LIGHTDM_CONF:-/etc/lightdm/lightdm.conf}"
LIGHTDM_CONF_DIR="${ORIONX_LIGHTDM_CONF_DIR:-/etc/lightdm/lightdm.conf.d}"
# The operator is the account with uid 1000 (DEC-PHASE13-076).
OPERATOR_UID=1000
NEBULA_MCP_DROPIN="${ORIONX_NEBULA_MCP_DROPIN:-/etc/systemd/system/nebula-mcp.service.d/10-operator-analysis.conf}"
MATRIX_CONF="${ORIONX_MATRIX_CONF:-/etc/matrix-synapse/conf.d/orionx.yaml}"

# Persistence (DEC-PHASE13-104). live-boot mounts each persistence volume
# under this directory; tuning_lib.persistence_present() is the one test of
# "is persistence active" and lives beside this script on the image
# (/opt/orionx/scripts/awareness). Overridable for tests.
PERSISTENCE_ROOT="${ORIONX_PERSISTENCE_ROOT:-/run/live/persistence}"
# readlink -f: `sudo orionx-wizard` runs this through a /usr/bin symlink.
AWARENESS_DIR="${ORIONX_AWARENESS_DIR:-$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../awareness" 2>/dev/null && pwd)}"

# Kernel console messages go to this VT while the questions are asked
# (DEC-PHASE13-080, /usr/lib/orionx/kmsg-vt). Overridable for tests.
KMSG_VT_HELPER="${ORIONX_KMSG_VT_HELPER:-/usr/lib/orionx/kmsg-vt}"
KMSG_VT=12
KMSG_HELD=0
WIZARD_SCREENS=0
WIZARD_WARNINGS=()     # every warning, for the summary
WIZARD_PENDING=()      # warnings not yet shown on a redrawn screen

# ---------------------------------------------------------------------------
# Logging helpers
# ---------------------------------------------------------------------------

log_info() {
    printf "[INFO]  %s\n" "$*"
}

log_warn() {
    printf "[WARN]  %s\n" "$*" >&2
    WIZARD_WARNINGS+=("$*")
    WIZARD_PENDING+=("$*")
}

log_step() {
    printf "[STEP]  %s\n" "$*"
}

log_dry() {
    printf "[DRY]   %s (skipped - dry-run mode)\n" "$*"
}

# read_answer VAR [read options]: one answer with the prompt timeout.
# DEC-PHASE13-105: when the timeout fires, the operator never pressed Enter,
# so the cursor is still at the end of the question; end that line, or the
# next [INFO] line is printed beside the question (QA raw/w0-check.png).
# Any failed read (timeout, or EOF: bash 3.2 returns 1 for both, bash 4+
# returns >128 on timeout) means no Enter was echoed. A silent read (-s)
# never echoes the Enter either, so it always ends the line. An answer cut
# off by EOF or the timeout counts as blank, as before.
read_answer() {
    local __var="$1" __rc=0 __silent=0 __opt
    shift
    for __opt in "$@"; do [[ "$__opt" == "-s" ]] && __silent=1; done
    # shellcheck disable=SC2229  # reads into the variable NAMED by $__var
    read -r -t "$PROMPT_TIMEOUT" "$@" "$__var" || __rc=$?
    if [[ "$__silent" -eq 1 || "$__rc" -ne 0 ]]; then
        printf '\n'
    fi
    if [[ "$__rc" -ne 0 ]]; then
        printf -v "$__var" '%s' ""
    fi
    return 0
}

# ---------------------------------------------------------------------------
# Usage / help
# ---------------------------------------------------------------------------

usage() {
    cat <<USAGE_EOF
Usage: $SCRIPT_NAME [OPTIONS]

Orion-X First-Boot Setup Wizard v${VERSION}

Configures a fresh Orion-X node on its first boot. Creates hostname,
registers a Matrix admin if Synapse is set up, and writes a flag
file to prevent re-execution. Mesh keys come from "orionx-mesh join".
Boot with orionx.wizard=0 on the kernel command line to skip all prompts.

Options:
  --non-interactive     Run without prompts (uses defaults or CLI args)
  --hostname <name>     Set the node hostname (default: auto-generated)
  --timezone <Area/City>
                        Set the timezone (default: unchanged, UTC on the image)
  --rtc-local           The hardware clock keeps LOCAL time (Windows dual-boot);
                        re-read it as such now and keep writing it that way
  --ntp                 Sync the clock from the internet once online
                        (systemd-timesyncd; off unless asked, see User Guide)
  --skip-ssh            Also stop sshd now (it is never started at boot)
  -h, --help            Show this help message and exit

Environment:
  ORIONX_FIRST_BOOT_DRY_RUN=1   Skip real system calls (for testing)
  ORIONX_FIRST_BOOT_FLAG=<path>  Override flag file location

Examples:
  # Interactive first-boot (default)
  sudo $SCRIPT_NAME

  # Automated provisioning
  sudo $SCRIPT_NAME --non-interactive --hostname node-alpha-01

  # Test run (no system changes)
  ORIONX_FIRST_BOOT_DRY_RUN=1 $SCRIPT_NAME --non-interactive
USAGE_EOF
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

parse_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --non-interactive)
                NON_INTERACTIVE=1
                shift
                ;;
            --hostname)
                if [[ -z "${2:-}" ]]; then
                    log_warn "--hostname requires a value"
                    exit 1
                fi
                CUSTOM_HOSTNAME="$2"
                shift 2
                ;;
            --timezone)
                if [[ -z "${2:-}" ]]; then
                    log_warn "--timezone requires a value (Area/City)"
                    exit 1
                fi
                CUSTOM_TIMEZONE="$2"
                shift 2
                ;;
            --rtc-local)
                RTC_LOCAL=1
                shift
                ;;
            --ntp)
                ENABLE_NTP=1
                shift
                ;;
            --skip-ssh)
                SKIP_SSH=1
                shift
                ;;
            -h|--help)
                usage
                exit 0
                ;;
            *)
                log_warn "Unknown option: $1"
                usage >&2
                exit 1
                ;;
        esac
    done
}

# ---------------------------------------------------------------------------
# Idempotency check
# ---------------------------------------------------------------------------

check_already_done() {
    if [[ -f "$FLAG_FILE" ]]; then
        log_info "First-boot setup already completed (flag: $FLAG_FILE). Skipping."
        return 0
    fi
    return 1
}

# ---------------------------------------------------------------------------
# Step 1: Set hostname
# ---------------------------------------------------------------------------

step_set_hostname() {
    local hostname="${CUSTOM_HOSTNAME}"

    if [[ -z "$hostname" ]]; then
        if [[ "$NON_INTERACTIVE" -eq 1 ]]; then
            # Derive from the first non-loopback MAC so the name is STABLE per
            # device. The previous `date +%s | shasum` form minted a different
            # hostname on every boot: a live system has no persistence for the
            # first-boot sentinel, so the wizard re-runs each boot and the node
            # changed identity every time (hardware attestation 2026-08-21
            # observed orionx-218419db). Fallback to the timestamp form only
            # when no NIC exposes an address (e.g. minimal CI containers).
            # `|| true` is load-bearing: under set -euo pipefail an empty grep
            # result would otherwise kill the wizard mid-step (no /sys on
            # non-Linux test hosts; only-lo systems on real hardware).
            # sha1sum (coreutils) rather than shasum (perl): the same SHA-1,
            # so the same 8 hex digits and the same hostname as before, without
            # depending on perl being installed (debian:trixie-slim has none).
            local _mac
            _mac="$(cat /sys/class/net/*/address 2>/dev/null | grep -v '^00:00:00:00:00:00$' | head -1 || true)"
            if [[ -n "$_mac" ]]; then
                hostname="orionx-$(printf '%s' "$_mac" | sha1sum | cut -c1-8)"
            else
                hostname="orionx-$(date +%s | sha1sum | cut -c1-8)"
            fi
        else
            wizard_screen "Hostname"
            printf "Enter hostname for this node [orionx-node]: "
            read_answer hostname
            hostname="${hostname:-orionx-node}"
        fi
    fi

    log_step "Setting hostname: $hostname"
    APPLIED_HOSTNAME="$hostname"     # what the summary reports, typed or derived

    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "hostnamectl set-hostname $hostname"
        log_dry "upsert '127.0.1.1 $hostname' in /etc/hosts"
    else
        hostnamectl set-hostname "$hostname" 2>/dev/null || \
            hostname "$hostname" 2>/dev/null || \
            log_warn "Could not set hostname (not running as root?)"
        # Keep /etc/hosts in sync. An unresolvable hostname makes every sudo
        # invocation print "unable to resolve host <name>" and stall on the
        # lookup timeout (hardware attestation 2026-08-21). Replace an existing
        # 127.0.1.1 line if present, append otherwise.
        if [[ -w /etc/hosts ]]; then
            if grep -qE '^127\.0\.1\.1[[:space:]]' /etc/hosts; then
                sed -i -E "s/^127\.0\.1\.1[[:space:]].*/127.0.1.1\t${hostname}/" /etc/hosts
            else
                printf '127.0.1.1\t%s\n' "$hostname" >> /etc/hosts
            fi
        else
            log_warn "/etc/hosts not writable - hostname will not resolve locally (sudo will warn)"
        fi
    fi
}

# ---------------------------------------------------------------------------
# Step 2: Set primary account username + password
#
# Prompts for the account name (default: the live user) and a password. Runs
# BEFORE the display manager starts, so no graphical session holds the account
# and it is safe to rename. If the operator picks a different name we rename the
# account + move its home + repoint LightDM autologin at it. All destructive
# steps are guarded: a failure leaves the original account usable and warns.
# ---------------------------------------------------------------------------

step_set_user_credentials() {
    if [[ "$NON_INTERACTIVE" -eq 1 ]]; then
        log_step "Skipping account setup (non-interactive mode)"
        return 0
    fi

    wizard_screen "Primary account"
    log_step "Account setup"

    local newuser=""
    printf "Username for the primary account [%s]: " "$PRIMARY_USER"
    read_answer newuser
    newuser="${newuser:-$PRIMARY_USER}"
    # Sanitize: allow only a valid Linux username; otherwise keep the default.
    if ! printf '%s' "$newuser" | grep -qE '^[a-z_][a-z0-9_-]*$'; then
        log_warn "Invalid username '$newuser' - keeping '$PRIMARY_USER'"
        newuser="$PRIMARY_USER"
    fi

    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "rename '$PRIMARY_USER' -> '$newuser' (if changed) + move home + repoint autologin"
        log_dry "set password for '$newuser' via chpasswd"
        return 0
    fi

    # --- Rename the account if the operator chose a different name ---
    if [[ "$newuser" != "$PRIMARY_USER" ]] && id "$PRIMARY_USER" >/dev/null 2>&1; then
        if usermod -l "$newuser" "$PRIMARY_USER" 2>/dev/null; then
            usermod -d "/home/$newuser" -m "$newuser" 2>/dev/null || \
                log_warn "Renamed login but could not move home dir; home stays /home/$PRIMARY_USER"
            groupmod -n "$newuser" "$PRIMARY_USER" 2>/dev/null || true
            _repoint_autologin "$PRIMARY_USER" "$newuser"
            _repoint_privileges "$PRIMARY_USER" "$newuser"
            _repoint_operator_units
            _repoint_fullname "$newuser"
            PRIMARY_USER="$newuser"
            log_info "Primary account renamed to '$newuser'"
        else
            log_warn "Could not rename account to '$newuser' - keeping '$PRIMARY_USER'"
        fi
    fi

    # --- Set the password (confirmed). Blank keeps the CURRENT password ---
    # UX-14 / system P3-1: the account is not passwordless. live-config sets
    # the live user's password to "live" (0030-user-setup); say so truthfully.
    local p1="" p2=""
    printf "Set a password for '%s' (blank = keep the current password): " "$PRIMARY_USER"
    read_answer p1 -s
    if [[ -n "$p1" ]]; then
        printf "Confirm password: "
        read_answer p2 -s
        if [[ "$p1" == "$p2" ]]; then
            if printf '%s:%s\n' "$PRIMARY_USER" "$p1" | chpasswd 2>/dev/null; then
                PASSWORD_SET=1
                log_info "Password set for '$PRIMARY_USER'"
            else
                log_warn "Could not set password for '$PRIMARY_USER'"
            fi
        else
            log_warn "Passwords did not match - '$PRIMARY_USER' keeps its current password"
        fi
    else
        log_info "Keeping the current password for '$PRIMARY_USER' (on a fresh live boot that is: live)"
    fi
}

# ---------------------------------------------------------------------------
# Step 2a: keep sudo and polkit working across an account rename
#
# @decision DEC-PHASE12-106
# @title An account rename repoints live-config's sudo and polkit grants,
#   validated before it is installed
# @status accepted
# @rationale live-config writes the live user's NAME into
#   /etc/sudoers.d/live ("<user> ALL=(ALL) NOPASSWD: ALL", 0040-sudo) and
#   into sudo_on_live.rules (subject.user === "<user>", 1080-policykit).
#   `usermod -l` changed the name and left both pointing at a user that no
#   longer existed, so every Cockpit terminal button (sudo orionx-mesh join,
#   sudo setup-matrix.sh) started asking for a password the operator had
#   just been told did not exist, and NetworkManager/udisks raised polkit
#   prompts (system P2-5). The rewrite replaces the exact old name, checks
#   the sudoers result with `visudo -cf` BEFORE installing it, and keeps the
#   old file (and says so) if the check fails.
# ---------------------------------------------------------------------------

# #222: after a rename the Log Out dialog still said "Log out Debian Live
# user": live-config's default GECOS full name, which `usermod -l` keeps. Only
# that default is replaced, so a full name the operator chose survives.
LIVE_DEFAULT_FULLNAME="Debian Live user"
_repoint_fullname() {
    local new="$1" gecos fullname
    gecos="$(getent passwd "$new" | cut -d: -f5)"
    fullname="${gecos%%,*}"
    [[ "$fullname" == "$LIVE_DEFAULT_FULLNAME" ]] || return 0
    if usermod -c "$new" "$new" 2>/dev/null; then
        log_info "Full name set to '$new' (was live-config's '$LIVE_DEFAULT_FULLNAME')"
    else
        log_warn "Could not change the full name; the Log Out dialog still says '$LIVE_DEFAULT_FULLNAME'"
    fi
}

_repoint_privileges() {
    local old="$1" new="$2" tmp
    if [[ -f "$SUDOERS_LIVE" ]]; then
        tmp="$(mktemp "${SUDOERS_LIVE}.XXXXXX")"
        sed -E "s/^${old}([[:space:]])/${new}\1/" "$SUDOERS_LIVE" > "$tmp"
        chmod 0440 "$tmp"
        if command -v visudo >/dev/null 2>&1 && ! visudo -cf "$tmp" >/dev/null 2>&1; then
            rm -f "$tmp"
            log_warn "sudoers rewrite for '$new' failed validation - left $SUDOERS_LIVE unchanged; 'sudo' will ask '$new' for a password"
        else
            mv -f "$tmp" "$SUDOERS_LIVE"
            log_info "sudo grant moved from '$old' to '$new' ($SUDOERS_LIVE)"
        fi
    fi
    # An earlier run restricted sudo (DEC-PHASE13-123): the drop-in names the
    # old account, so render it again for the new one.
    if [[ -f "$SUDOERS_OPERATOR" ]]; then
        _install_operator_sudoers "$(_operator_name)" || true
    fi
    if [[ -f "$POLKIT_LIVE" ]]; then
        tmp="$(mktemp "${POLKIT_LIVE}.XXXXXX")"
        sed "s/\"${old}\"/\"${new}\"/g" "$POLKIT_LIVE" > "$tmp"
        chmod 0644 "$tmp"
        mv -f "$tmp" "$POLKIT_LIVE"
        log_info "polkit grant moved from '$old' to '$new' ($POLKIT_LIVE)"
    fi
}

# ---------------------------------------------------------------------------
# Step 2b': once the operator has a password, sudo asks for it
#
# @decision DEC-PHASE13-123
# @title After the wizard sets a password, sudo asks for it except for a
#   reviewed list of Orion-X commands, and polkit stops approving everything
# @status accepted
# @date 2026-11-30
# @category SECURITY
# @rationale Owner decision on #203: "After the wizard sets a password:
#   NOPASSWD only for a named command list. Known Orion-X actions stay
#   prompt-free; arbitrary root needs the password." live-config gives the
#   live user `NOPASSWD: ALL` (/etc/sudoers.d/live, 0040-sudo) and a polkit
#   rule that returns YES for every action of that user in an active local
#   session (sudo_on_live.rules, 1080-policykit), so anything running as the
#   operator was root without asking.
#   When chpasswd succeeds, and only then, the wizard renders
#   orionx-operator.sudoers.in (beside this script) for the uid-1000 account's
#   current name (DEC-PHASE13-076, never a hard-coded name), checks it with
#   `visudo -cf`, moves it atomically into /etc/sudoers.d/zz-orionx-operator
#   (0440 root:root), then checks the whole configuration with `visudo -c`
#   and removes the file again if that fails. No visudo, no install: an
#   unchecked sudoers file can lock everyone out of sudo. The file sorts after
#   "live" and sudo applies the LAST matching rule, so its
#   `<op> ALL=(ALL:ALL) ALL` overrides live's NOPASSWD: ALL and its NOPASSWD
#   line for the reviewed alias overrides that in turn. live's file is not
#   edited: 0040-sudo appends its line again whenever its marker
#   (/var/lib/live/config/sudo) is missing, and the later file wins anyway.
#   The allowlist, why each entry is safe without a password and what was
#   left off, is in the template, next to the entries.
#   polkit: without the second half, `pkexec /bin/sh` stayed root without a
#   password and the decision would be cosmetic. polkit has no "fall through
#   to the defaults" result, so a rule of ours placed before live-config's
#   could only swap its YES for one fixed answer to every action; the wizard
#   replaces that file's content with a comment instead. polkit's own defaults then
#   apply: desktop actions an active session may take stay prompt-free, and
#   an administrator prompt takes the operator's password (group sudo). The
#   Cockpit's optional-tool action asks once per ~5 minutes as
#   DEC-PHASE13-058 intended. 1080-policykit rewrites the file only when its
#   marker is missing, which is the same /var that holds this wizard's
#   completion flag, so the wizard runs again on that boot too.
#   No password set (left blank, mismatched, chpasswd failed, the no-questions
#   boot, --non-interactive): nothing changes and the summary and the journal
#   say that sudo stays password-free. A drop-in from an earlier run (a
#   persistent stick) is kept, and an account rename renders it again for the
#   new name.
# ---------------------------------------------------------------------------

_operator_name() {
    getent passwd "$OPERATOR_UID" 2>/dev/null | cut -d: -f1
}

_journal() {  # _journal PRIORITY MESSAGE
    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "logger -t orionx-first-boot -p user.$1 $2"
    else
        logger -t orionx-first-boot -p "user.$1" "$2" 2>/dev/null || true
    fi
}

# Render the template for USER, check it, install it. 0 = installed.
_install_operator_sudoers() {
    local user="$1" tmp
    if [[ ! "$user" =~ ^[a-z_][a-z0-9_-]*$ ]]; then
        log_warn "No usable operator name ('$user') - sudo restriction not installed"
        return 1
    fi
    if [[ ! -r "$SUDOERS_TEMPLATE" ]]; then
        log_warn "sudo restriction not installed: template $SUDOERS_TEMPLATE is missing"
        return 1
    fi
    if ! command -v visudo >/dev/null 2>&1; then
        log_warn "sudo restriction not installed: visudo is missing, so it cannot be checked"
        return 1
    fi
    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "render $SUDOERS_TEMPLATE for '$user', visudo -cf, install 0440 root:root as $SUDOERS_OPERATOR"
        return 0
    fi
    # A name with a '.' is skipped by sudo's includedir, so the half-written
    # file is never read.
    tmp="$(mktemp "$(dirname "$SUDOERS_OPERATOR")/.orionx-operator.XXXXXX" 2>/dev/null)" || {
        log_warn "sudo restriction not installed: cannot write in $(dirname "$SUDOERS_OPERATOR")"; return 1; }
    if ! sed "s/@OPERATOR@/${user}/g" "$SUDOERS_TEMPLATE" > "$tmp" || ! chmod 0440 "$tmp" ||
       { [[ "${EUID:-$(id -u)}" -eq 0 ]] && ! chown 0:0 "$tmp"; }; then
        rm -f "$tmp"
        log_warn "sudo restriction not installed: could not prepare $tmp"
        return 1
    fi
    if ! visudo -cf "$tmp" >/dev/null 2>&1; then
        rm -f "$tmp"
        log_warn "sudo restriction for '$user' failed visudo -cf - not installed; sudo stays password-free"
        return 1
    fi
    mv -f "$tmp" "$SUDOERS_OPERATOR"
    if [[ -r "$SUDOERS_MAIN" ]] && ! visudo -c -q -f "$SUDOERS_MAIN" >/dev/null 2>&1; then
        rm -f "$SUDOERS_OPERATOR"
        log_warn "sudo configuration did not check with $SUDOERS_OPERATOR in place - removed it; sudo stays password-free"
        return 1
    fi
    log_info "sudo for '$user': password required except the Orion-X commands in $SUDOERS_OPERATOR (sudo -l lists them)"
    return 0
}

# Replace live-config's approve-everything polkit rule with a comment.
_neutralize_polkit_live() {
    local tmp
    [[ -f "$POLKIT_LIVE" ]] || return 0
    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "replace $POLKIT_LIVE with a comment (polkit defaults apply)"
        return 0
    fi
    tmp="$(mktemp "${POLKIT_LIVE}.XXXXXX" 2>/dev/null)" || return 1
    if printf '%s\n' \
        "// live-config's rule here (1080-policykit) approved every polkit action of" \
        "// the live user without a prompt. The Orion-X first-boot wizard replaced it" \
        "// with this comment when it set the operator's password (DEC-PHASE13-123):" \
        "// polkit's own defaults apply, and an administrator prompt takes the" \
        "// operator's password." > "$tmp" && chmod 0644 "$tmp" && mv -f "$tmp" "$POLKIT_LIVE"; then
        log_info "polkit: desktop privilege requests use polkit's defaults now ($POLKIT_LIVE)"
        return 0
    fi
    rm -f "$tmp"
    return 1
}

step_restrict_sudo() {
    local op msg
    if [[ "$PASSWORD_SET" -ne 1 ]]; then
        if [[ -f "$SUDOERS_OPERATOR" ]]; then
            SUDO_POLICY="restricted"
            log_info "sudo asks for the password except for the Orion-X commands in $SUDOERS_OPERATOR (set by an earlier run)"
        else
            SUDO_POLICY="open"
            msg="No new password was set, so sudo stays password-free for '$PRIMARY_USER' (live-config's NOPASSWD rule) and polkit approves its requests. Setting a password in this wizard restricts both."
            log_info "$msg"
            _journal notice "$msg"
        fi
        return 0
    fi
    op="$(_operator_name)"
    if [[ -z "$op" || "$op" != "$PRIMARY_USER" ]]; then
        SUDO_POLICY="open"
        log_warn "sudo stays password-free: the password was set for '$PRIMARY_USER', but the operator (uid $OPERATOR_UID) is '${op:-nobody}'"
        _journal warning "sudo stays password-free: the password was set for '$PRIMARY_USER', but the operator (uid $OPERATOR_UID) is '${op:-nobody}'"
        return 0
    fi
    if ! _install_operator_sudoers "$op"; then
        SUDO_POLICY="open"
        _journal warning "sudo stays password-free for '$op': the restriction could not be installed (see the wizard's warnings)"
        return 0
    fi
    SUDO_POLICY="restricted"
    if ! _neutralize_polkit_live; then
        log_warn "polkit still approves every request of '$op' without a password: could not rewrite $POLKIT_LIVE"
    fi
    _journal notice "sudo for '$op' now asks for the password except for the Orion-X commands in $SUDOERS_OPERATOR (DEC-PHASE13-123)"
}

# ---------------------------------------------------------------------------
# Step 2a': keep autologin and the operator's unit binds across a rename
#
# @decision DEC-PHASE13-099
# @title A rename repoints EVERY autologin-user line, and binds the renamed
#   operator's Analysis folder into nebula-mcp, from the uid-1000 account
# @status accepted
# @date 2026-11-29
# @category SECURITY
# @rationale Found in QEMU after renaming orionx-operator to john: the deck
#   booted to the greeter. The wizard rewrote 10-orionx-autologin.conf only,
#   but live-config's 0085-lightdm also writes autologin-user=<live user> into
#   /etc/lightdm/lightdm.conf, which LightDM reads after lightdm.conf.d, so
#   the stale name won. Every active autologin-user line that names the old
#   account, in lightdm.conf and in each lightdm.conf.d/*.conf, now moves to
#   the new one, and the wizard checks afterwards that none still names it
#   (a warning in the summary if one does: the deck would stop at the login
#   screen). Same rename, second casualty: nebula-mcp.service hides /home
#   (ProtectHome=tmpfs) and binds back /home/orionx-operator/Analysis, so
#   the MCP tools could no longer read the operator's Analysis folder. A
#   systemd unit cannot look a path up by uid, so the wizard, the one thing
#   on the image that renames the account, writes a drop-in binding
#   <home of uid 1000>/Analysis, from passwd (DEC-PHASE13-076's authority, not
#   the name typed), then reloads systemd and restarts nebula-mcp if it is
#   running, so the new bind applies now rather than at the next boot. The
#   base unit keeps the default path ('-': ignored when absent). AppArmor and
#   mcp_server already allow /home/*/Analysis.
# ---------------------------------------------------------------------------

_autologin_files() {
    local f
    [[ -f "$LIGHTDM_CONF" ]] && printf '%s\n' "$LIGHTDM_CONF"
    for f in "$LIGHTDM_CONF_DIR"/*.conf; do
        [[ -f "$f" ]] && printf '%s\n' "$f"
    done
    return 0
}

_repoint_autologin() {
    local old="$1" new="$2" f tmp mode left=()
    local re="^([[:space:]]*autologin-user[[:space:]]*=[[:space:]]*)${old}[[:space:]]*\$"
    while IFS= read -r f; do
        grep -qE "$re" "$f" || continue
        tmp="$(mktemp "${f}.XXXXXX" 2>/dev/null)" || continue    # reported by the check below
        mode="$(stat -c '%a' "$f" 2>/dev/null || stat -f '%Lp' "$f" 2>/dev/null || echo 644)"
        if sed -E "s/${re}/\1${new}/" "$f" > "$tmp" && chmod "$mode" "$tmp" && mv -f "$tmp" "$f"; then
            log_info "LightDM autologin moved from '$old' to '$new' ($f)"
        else
            rm -f "$tmp"
        fi
    done < <(_autologin_files)
    while IFS= read -r f; do
        if grep -qE "$re" "$f"; then left+=("$f"); fi
    done < <(_autologin_files)
    if [[ ${#left[@]} -gt 0 ]]; then
        log_warn "LightDM still logs in '$old' automatically (${left[*]}): the deck will stop at the login screen; set autologin-user=$new there"
    fi
    return 0
}

_operator_home() {
    getent passwd "$OPERATOR_UID" 2>/dev/null | cut -d: -f6
}

_repoint_operator_units() {
    local home tmp
    home="$(_operator_home)"
    if [[ ! "$home" =~ ^/[A-Za-z0-9._/-]+$ ]]; then
        log_warn "No usable home for uid $OPERATOR_UID ('$home'): Nebula's tools cannot read ~/Analysis until it is bound (see $NEBULA_MCP_DROPIN)"
        return 0
    fi
    mkdir -p "$(dirname "$NEBULA_MCP_DROPIN")" 2>/dev/null || true
    tmp="$(mktemp "${NEBULA_MCP_DROPIN}.XXXXXX" 2>/dev/null)" || {
        log_warn "Could not write $NEBULA_MCP_DROPIN: Nebula's tools cannot read $home/Analysis"; return 0; }
    printf '%s\n' \
        "# Written by the first-boot wizard after the account rename (DEC-PHASE13-099)." \
        "# The operator is the uid-$OPERATOR_UID account (DEC-PHASE13-076); its home is $home." \
        "[Service]" \
        "BindReadOnlyPaths=-$home/Analysis" > "$tmp"
    chmod 0644 "$tmp"
    mv -f "$tmp" "$NEBULA_MCP_DROPIN"
    log_info "Nebula's tools read $home/Analysis ($NEBULA_MCP_DROPIN)"
    if command -v systemctl >/dev/null 2>&1; then
        systemctl daemon-reload 2>/dev/null || true
        systemctl try-restart nebula-mcp.service 2>/dev/null || \
            log_warn "nebula-mcp did not restart; the new Analysis folder is bound at its next start"
    fi
    return 0
}

# ---------------------------------------------------------------------------
# Step 2b: Wi-Fi setup (only when there is no wired link)
#
# A cyberdeck is often used without ethernet. When no wired NIC has carrier we
# prompt for an SSID + password and bring up the connection via nmcli so the
# operator is online for mesh/updates immediately after first boot.
#
# DEC-PHASE12-106 (security F24): the Wi-Fi password used to go on nmcli's
# argv (`nmcli device wifi connect SSID password PSK`), readable in
# /proc/*/cmdline by every local uid while it ran. It now goes into a
# NetworkManager keyfile created 0600 root (the format NM itself stores
# secrets in), and nmcli only names the connection.
# ---------------------------------------------------------------------------

_has_wired_link() {
    local carrier
    for carrier in /sys/class/net/e*/carrier /sys/class/net/en*/carrier; do
        [[ -e "$carrier" ]] || continue
        [[ "$(cat "$carrier" 2>/dev/null || echo 0)" == "1" ]] && return 0
    done
    return 1
}

# Write a WPA-PSK (or open) keyfile. Args: ssid psk(may be empty). Prints path.
_write_wifi_keyfile() {
    local ssid="$1" psk="$2" f
    mkdir -p "$WIFI_KEYFILE_DIR"
    f="$WIFI_KEYFILE_DIR/orionx-wifi.nmconnection"
    (
        umask 077
        {
            printf '[connection]\nid=orionx-wifi\ntype=wifi\nautoconnect=true\n\n'
            printf '[wifi]\nmode=infrastructure\nssid=%s\n\n' "$ssid"
            if [[ -n "$psk" ]]; then
                printf '[wifi-security]\nkey-mgmt=wpa-psk\npsk=%s\n\n' "$psk"
            fi
            printf '[ipv4]\nmethod=auto\n\n[ipv6]\nmethod=auto\n'
        } > "$f"
    )
    chmod 0600 "$f"
    printf '%s' "$f"
}

step_setup_wifi() {
    if [[ "$NON_INTERACTIVE" -eq 1 ]]; then
        log_step "Skipping Wi-Fi setup (non-interactive mode)"
        return 0
    fi

    if _has_wired_link; then
        log_step "Wired network detected - skipping Wi-Fi setup"
        return 0
    fi

    log_step "No wired network - Wi-Fi setup"

    if ! command -v nmcli >/dev/null 2>&1; then
        log_warn "nmcli not available - skipping Wi-Fi setup"
        return 0
    fi

    wizard_screen "Wi-Fi (no wired network found)"
    local ssid="" psk=""
    printf "Wi-Fi network name (SSID) [blank = skip]: "
    read_answer ssid
    if [[ -z "$ssid" ]]; then
        log_info "No SSID entered - skipping Wi-Fi"
        return 0
    fi
    if [[ "$ssid" == *$'\n'* || "$ssid" == *$'\r'* ]]; then
        log_warn "SSID contains a line break - skipping Wi-Fi"
        return 0
    fi
    printf "Wi-Fi password for '%s' (blank = open network): " "$ssid"
    read_answer psk -s

    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "write $WIFI_KEYFILE_DIR/orionx-wifi.nmconnection (0600) for '$ssid'; nmcli connection up orionx-wifi"
        return 0
    fi

    nmcli radio wifi on 2>/dev/null || true
    _write_wifi_keyfile "$ssid" "$psk" >/dev/null
    psk=""
    nmcli connection reload 2>/dev/null || true
    if nmcli connection up orionx-wifi 2>/dev/null; then
        log_info "Connected to Wi-Fi '$ssid'"
    else
        log_warn "Could not connect to '$ssid' (check name/password/coverage) - you can retry later from the panel"
    fi
}

# ---------------------------------------------------------------------------
# Step 2c: clock — timezone, RTC convention, network time
#
# @decision DEC-PHASE13-032
# @category BOOT
# @title The wizard owns the deck's clock: timezone and RTC convention are
#   operator answers; network time sync is installed but opt-in
# @status accepted
# @rationale On the Pavilion (#148) the clock read local digits under TZ=UTC:
#   the laptop's RTC keeps local time (Windows convention) and the live system
#   read it as UTC, so real UTC was hours off and apt rejected every Release
#   file ("not valid yet"). Nothing on the image corrected it: no NTP client,
#   no timezone, and live-config's utc=no only rewrites /etc/adjtime late in
#   userspace (1120-util-linux), after the kernel has already read the RTC as
#   UTC, so a boot-menu variant could not fix the running clock either.
#   Three answers, in this order, fix it offline and keep the deck's posture:
#     1. timezone: `timedatectl set-timezone` (falls back to the /etc/localtime
#        symlink + /etc/timezone when timedated is unavailable); validated
#        against /usr/share/zoneinfo, never against free text.
#     2. RTC convention: `timedatectl set-local-rtc 1 --adjust-system-clock`
#        re-reads the RTC as local time NOW (the system clock jumps to the
#        right UTC) and writes /etc/adjtime LOCAL so later RTC writes keep the
#        convention the other OS expects. Only on a yes.
#     3. network time: systemd-timesyncd is INSTALLED but not started at boot
#        (0620 hook) because the User Guide promises the image makes no
#        outbound connection on its own (DEC-PHASE12-104 family). The wizard
#        offers it; `timedatectl set-ntp true` enables and starts it. Default
#        on timeout/blank is NO for the same reason: an unattended boot must
#        not phone out.
#   Every prompt keeps the 30 s input timeout (DEC-PHASE12-106).
#
#   Decision Log entry as hand-written on 2026-11-01 (merged into this block
#   by #97, which made the block the authority): The first-boot wizard owns
#   the deck's clock: a timezone prompt (`Area/City`, validated against
#   `/usr/share/zoneinfo`, applied with `timedatectl set-timezone`, fallback
#   `/etc/localtime` + `/etc/timezone`), a hardware-clock-convention prompt
#   (`timedatectl set-local-rtc 1 --adjust-system-clock` on a yes), and an
#   opt-in network-time prompt (`timedatectl set-ntp true` on a yes);
#   `systemd-timesyncd` is installed but disabled at boot by the 0620 hook
#   (never masked); CLI `--timezone`, `--rtc-local`, `--ntp`; blank/timeout
#   answers change nothing. Pavilion report #148: the RTC keeps local time
#   (Windows convention), the live system read it as UTC, apt rejected every
#   Release file as "not valid yet"; the image had no NTP client and no
#   timezone. live-config's `utc=no` (1120-util-linux) only rewrites
#   `/etc/adjtime` late in userspace, after the kernel has read the RTC, so a
#   boot-menu variant cannot fix the running clock; `set-local-rtc
#   --adjust-system-clock` does, offline. Network time is opt-in because the
#   User Guide promises the image makes no outbound connection on its own
#   (DEC-PHASE12-104 family); installing the client while disabling it keeps
#   `timedatectl set-ntp true` one command away. Prompts use `[yY]` matching,
#   not `${var,,}`, so the dry-run suite also runs under macOS bash 3.2
# ---------------------------------------------------------------------------

_current_timezone() {
    local tz=""
    if [[ -r "$TIMEZONE_FILE" ]]; then
        tz="$(head -n1 "$TIMEZONE_FILE" 2>/dev/null || true)"
    fi
    if [[ -z "$tz" && -L "$LOCALTIME_LINK" ]]; then
        tz="$(readlink "$LOCALTIME_LINK" 2>/dev/null | sed -n 's#.*/zoneinfo/##p')"
    fi
    printf '%s' "${tz:-UTC}"
}

# A timezone is valid when it names a zoneinfo file: Area/City or a bare zone
# like UTC. Letters, digits, '_', '+', '-', '/' only; no '..' segments.
_valid_timezone() {
    local tz="$1"
    [[ -n "$tz" ]] || return 1
    [[ "$tz" =~ ^[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+)*$ ]] || return 1
    [[ -f "$ZONEINFO_DIR/$tz" ]]
}

_apply_timezone() {
    local tz="$1"
    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "timedatectl set-timezone $tz"
        return 0
    fi
    if timedatectl set-timezone "$tz" 2>/dev/null; then
        log_info "Timezone set: $tz"
    elif ln -sfn "$ZONEINFO_DIR/$tz" "$LOCALTIME_LINK" 2>/dev/null && \
         printf '%s\n' "$tz" > "$TIMEZONE_FILE" 2>/dev/null; then
        log_info "Timezone set: $tz (timedated unavailable; /etc/localtime + /etc/timezone written)"
    else
        log_warn "Could not set timezone $tz (not running as root?)"
    fi
}

step_set_clock() {
    [[ "$NON_INTERACTIVE" -eq 0 ]] && wizard_screen "Clock: timezone, hardware clock, network time"
    log_step "Clock: timezone, hardware-clock convention, network time"

    local tz="$CUSTOM_TIMEZONE" current
    current="$(_current_timezone)"

    if [[ "$NON_INTERACTIVE" -eq 0 && -z "$tz" ]]; then
        printf "Timezone (Area/City, e.g. America/Denver) [%s]: " "$current"
        read_answer tz
        tz="${tz:-$current}"
    fi
    if [[ -n "$tz" && "$tz" != "$current" ]]; then
        if _valid_timezone "$tz"; then
            _apply_timezone "$tz"
        else
            log_warn "Unknown timezone '$tz' (not in $ZONEINFO_DIR) - keeping $current"
            tz="$current"
        fi
    else
        log_info "Timezone unchanged: $current"
    fi
    APPLIED_TIMEZONE="${tz:-$current}"

    local rtc_local="$RTC_LOCAL"
    if [[ "$NON_INTERACTIVE" -eq 0 && "$rtc_local" -eq 0 ]]; then
        local answer=""
        printf "Does this machine also run Windows, i.e. its hardware clock keeps LOCAL time? [y/N]: "
        read_answer answer
        [[ "$answer" == [yY] ]] && rtc_local=1   # not ${answer,,}: tests run under bash 3.2 too
    fi
    if [[ "$rtc_local" -eq 1 ]]; then
        if [[ "$DRY_RUN" -eq 1 ]]; then
            log_dry "timedatectl set-local-rtc 1 --adjust-system-clock"
        elif timedatectl set-local-rtc 1 --adjust-system-clock 2>/dev/null; then
            log_info "Hardware clock treated as local time; system clock re-read from it"
        else
            log_warn "Could not switch the hardware-clock convention (timedatectl set-local-rtc failed)"
        fi
    else
        log_info "Hardware clock treated as UTC (unchanged)"
    fi
    APPLIED_RTC_LOCAL="$rtc_local"

    local ntp="$ENABLE_NTP"
    if [[ "$NON_INTERACTIVE" -eq 0 && "$ntp" -eq 0 ]]; then
        local answer=""
        printf "Sync the clock from the internet once online (systemd-timesyncd)? [y/N]: "
        read_answer answer
        [[ "$answer" == [yY] ]] && ntp=1
    fi
    if [[ "$ntp" -eq 1 ]]; then
        if [[ "$DRY_RUN" -eq 1 ]]; then
            log_dry "timedatectl set-ntp true"
        elif timedatectl set-ntp true 2>/dev/null; then
            log_info "Network time sync enabled (systemd-timesyncd starts when a link is up)"
        else
            log_warn "Could not enable network time sync (timedatectl set-ntp failed)"
        fi
    else
        log_info "Network time sync stays off (enable later: sudo timedatectl set-ntp true)"
    fi
    APPLIED_NTP="$ntp"
}

# ---------------------------------------------------------------------------
# Step 3: Matrix admin registration (only when Synapse is already set up)
#
# @decision DEC-PHASE12-105
# @title The wizard no longer creates mesh keys, a wg0.conf, or an SSH
#   "one-shot" root key
# @status accepted
# @rationale Three removals, each a second authority or a leak:
#   - step_seed_ssh_admin (DEC-PHASE11-019) generated a root ed25519 key on
#     EVERY boot and wrote the private key AND its passphrase, mode 0644, to
#     /etc/motd.d and /etc/issue.d — agetty prints issue.d before login, so
#     anyone at the console could read a root credential, and every local uid
#     could read the motd copy (system P1-3, shell P1-3, security F6). It was
#     also dead: sshd ships PermitRootLogin no. Removed with the placeholder
#     files. The only SSH admin path is key-based login for the operator
#     account, over wg0 (firewall), with sshd started deliberately
#     (DEC-PHASE12-104). No secret is written to /etc/issue* or /etc/motd*.
#   - step_generate_wg_keys wrote three copies of a private key (privatekey,
#     mesh-private.key, inline in wg0.conf), the first two briefly 0644 under
#     the unit's 0022 umask (shell P2-1), and a wg0.conf at 10.100.0.x/24
#     that nothing uses while the mesh is 10.0.99.0/24 (shell P3-4, F17).
#     `orionx-mesh join` creates the one key it needs, under umask 077.
# ---------------------------------------------------------------------------

step_set_matrix_creds() {
    log_step "Matrix (Synapse) admin registration"

    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "register_new_matrix_user -c $MATRIX_CONF (only if Synapse is set up)"
        return 0
    fi

    if ! command -v register_new_matrix_user >/dev/null 2>&1 || [[ ! -f "$MATRIX_CONF" ]]; then
        log_info "Synapse is not set up on this deck - nothing to register (Cockpit > Comms > Set up as server)"
        return 0
    fi

    if [[ "$NON_INTERACTIVE" -eq 1 ]]; then
        log_info "Matrix user registration deferred (non-interactive mode)"
    else
        local confirm=""
        wizard_screen "Matrix admin"
        printf "Register Matrix admin user now? [y/N]: "
        # UX-14 / shell P3-5: this was the one prompt with no timeout — at EOF
        # under set -e it aborted the wizard before the completion flag.
        read_answer confirm
        if [[ "${confirm,,}" == "y" ]]; then
            register_new_matrix_user -c "$MATRIX_CONF" -a "http://127.0.0.1:8008" || \
                log_warn "Matrix user registration failed"
        fi
    fi
}

# ---------------------------------------------------------------------------
# Step 4: SSH posture
# ---------------------------------------------------------------------------

step_disable_ssh() {
    if [[ "$SKIP_SSH" -eq 0 ]]; then
        log_step "SSH daemon: not started at boot (start it with: sudo systemctl start ssh; reachable over the mesh only, key login for '$PRIMARY_USER')"
        return 0
    fi

    log_step "SSH stop requested via --skip-ssh"

    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "systemctl disable --now ssh"
    else
        if systemctl disable --now ssh 2>/dev/null; then
            log_info "SSH daemon stopped and disabled"
        else
            log_warn "Could not stop SSH (systemctl disable --now ssh failed)"
        fi
    fi
}

# ---------------------------------------------------------------------------
# Step 5: Write completion flag
# ---------------------------------------------------------------------------

write_flag_file() {
    local flag_dir
    flag_dir="$(dirname "$FLAG_FILE")"

    if [[ ! -d "$flag_dir" ]]; then
        mkdir -p "$flag_dir" 2>/dev/null || true
    fi

    printf "first-boot-wizard completed at %s\n" "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" > "$FLAG_FILE"
    log_info "Completion flag written: $FLAG_FILE"
}

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

print_summary() {
    local hostname_display="${APPLIED_HOSTNAME:-${CUSTOM_HOSTNAME:-<not set>}}"
    wizard_screen "Setup complete" final
    cat <<SUMMARY_EOF

=== Orion-X First-Boot Setup Complete ===

  Hostname:        $hostname_display
  Account:         $PRIMARY_USER
  sudo:            $(if [[ "$SUDO_POLICY" == "restricted" ]]; then echo "asks for the password, except listed Orion-X commands (sudo -l)"; else echo "no password asked (live-config default; a password set in this wizard restricts it)"; fi)
  Timezone:        ${APPLIED_TIMEZONE:-unchanged}
  Hardware clock:  $(if [[ "${APPLIED_RTC_LOCAL:-0}" -eq 1 ]]; then echo "local time (Windows dual-boot)"; else echo "UTC"; fi)
  Network time:    $(if [[ "${APPLIED_NTP:-0}" -eq 1 ]]; then echo "on (systemd-timesyncd)"; else echo "off (sudo timedatectl set-ntp true)"; fi)
  SSH daemon:      $(if [[ "$SKIP_SSH" -eq 1 ]]; then echo "stopped"; else echo "not started at boot (sudo systemctl start ssh)"; fi)
  Flag file:       $FLAG_FILE
  Dry-run mode:    $(if [[ "$DRY_RUN" -eq 1 ]]; then echo "yes"; else echo "no"; fi)

Node is ready for mesh enrollment. Run 'orionx-mesh join' to connect.

SUMMARY_EOF
    if [[ ${#WIZARD_WARNINGS[@]} -gt 0 ]]; then
        local w
        printf 'Warnings during setup (%s):\n' "${#WIZARD_WARNINGS[@]}"
        for w in "${WIZARD_WARNINGS[@]}"; do printf '  ! %s\n' "$w"; done
        printf '\n'
    fi
}

# ---------------------------------------------------------------------------
# Keep the summary on screen
#
# @decision DEC-PHASE13-105
# @title The wizard's summary stays on screen until Enter (or 30 s) with
#   kernel messages still held off tty1; console text is ASCII; a prompt that
#   times out ends its own line
# @status accepted
# @category BOOT
# @rationale QA of CI ISO 46328362422 on tty1:
#   - raw/b2-sum3/4/6.png: print_summary ran AFTER console_release, so within
#     about a second kernel and firewall lines covered the summary, and the
#     unit's exit (TTYReset/TTYVHangup) plus the display manager wiped it. The
#     redirect is now held through the summary and a "Press Enter to continue
#     (continues in 30 s)" pause, then released. 30 s is the same budget every
#     question has (DEC-PHASE12-106), so an unattended boot is 30 s longer.
#   - raw/w0-check.png: `read -t` that times out echoes no newline, so the
#     next [INFO] line was printed on the question's own line. read_answer()
#     ends the line whenever the read fails (bash 3.2 returns 1 for a timeout,
#     bash 4+ >128, so the code does not distinguish) and after every silent
#     read; every prompt goes through it (a unit test enforces that).
#   - The banner's em dash rendered as a filled block on the VT font. All text
#     the wizard prints is ASCII now (a unit test checks the source and a full
#     run's output), which also survives a console-setup font change.
#   - The "Setup complete" screen still said "Blank answer = default (after
#     30s)"; wizard_screen's `final` kind drops that hint.
# ---------------------------------------------------------------------------

summary_pause() {
    [[ "$NON_INTERACTIVE" -eq 1 ]] && return 0
    _on_tty || return 0
    local _ack=""
    printf 'Press Enter to continue (continues in %s s): ' "$PROMPT_TIMEOUT"
    read_answer _ack
}

# ---------------------------------------------------------------------------
# Interactive attention banner
#
# @decision DEC-PHASE11-043
# @title First-boot wizard must visibly announce "the boot paused — your turn"
# @status accepted
# @rationale The wizard runs on tty1 BEFORE the display manager. The operator
#   reported that its prompts were indistinguishable from ordinary boot log
#   spew — nothing signalled that the boot had PAUSED to wait for input. Clear
#   the screen and print a high-contrast Phoenix-colored banner so it is
#   unmistakable that the system is waiting on the operator. Gated on
#   interactive mode + a real TTY so --non-interactive/CI runs stay clean (no
#   escape sequences in captured output).
# ---------------------------------------------------------------------------

announce_interactive_start() {
    [[ "$NON_INTERACTIVE" -eq 1 ]] && return 0
    _on_tty || return 0

    local RED=$'\033[1;38;5;202m'   # Phoenix orange-red (256-color; VT-safe on tty1)
    local BOLD=$'\033[1m'
    local DIM=$'\033[2m'
    local RST=$'\033[0m'
    local rule
    rule="$(printf '%0.s=' {1..64})"

    _clear_screen
    printf '\n%s%s%s\n' "$RED" "$rule" "$RST"
    printf '%s        ORION-X  PHOENIX  -  FIRST-BOOT SETUP%s\n' "$RED$BOLD" "$RST"
    printf '%s%s%s\n\n' "$RED" "$rule" "$RST"
    printf '  %s>>>  The boot has PAUSED - this system needs your input.  <<<%s\n\n' "$BOLD" "$RST"
    printf '  Answer the prompts below to configure this node:\n'
    printf '    hostname, primary account + password, Wi-Fi (if no cable),\n'
    printf '    timezone, hardware-clock convention, network time sync\n\n'
    printf '  %sEach prompt auto-continues with its default after %ss if left blank.%s\n' \
        "$DIM" "$PROMPT_TIMEOUT" "$RST"
    printf '  %sTo boot without these questions: add orionx.wizard=0 to the kernel command line.%s\n' \
        "$DIM" "$RST"
    if [[ "$KMSG_HELD" -eq 1 ]]; then
        printf '  %sKernel and firewall messages are kept off this screen: Alt+F12 shows them,%s\n' "$DIM" "$RST"
        printf '  %sAlt+F1 comes back here. Full boot log: journalctl -b%s\n' "$DIM" "$RST"
    fi
    printf '\n'
    # Warnings raised before the banner (encrypted persistence not active,
    # DEC-PHASE13-104) were cleared off the screen with it: show them here,
    # above the first question. They are repeated in the summary.
    local w
    for w in "${WIZARD_PENDING[@]+"${WIZARD_PENDING[@]}"}"; do
        printf '  %s!! %s%s\n' "$RED$BOLD" "$w" "$RST"
    done
    [[ ${#WIZARD_PENDING[@]} -gt 0 ]] && printf '\n'
    WIZARD_PENDING=()
    WIZARD_SCREENS=0   # the first step prints under the banner; later ones redraw
}

# ---------------------------------------------------------------------------
# A clean screen for every question (DEC-PHASE13-080)
#
# The banner is the first screen and the first step prints under it. Every
# later step clears the screen and redraws a one-line header, so nothing that
# reached tty1 between two questions (a stray message, the previous step's
# chatter) sits above the next prompt. Warnings from the step that was just
# cleared away are re-printed under the header, and all of them are repeated
# in the summary, so clearing never hides one.
# Kernel messages are kept off tty1 by console_hold (kmsg-vt). Gated like the
# banner: interactive and a real terminal, so captured runs stay plain.
# ---------------------------------------------------------------------------

_on_tty() { [[ -t 1 ]]; }

# Home, clear, and drop the scrollback (CSI 3 J), so Shift+PgUp cannot bring
# old boot chatter back above a prompt. Plain ANSI: no terminfo lookup, which
# behaves differently per TERM (tty1 is TERM=linux).
_clear_screen() { printf '\033[H\033[2J\033[3J'; }

# The kernel redirect only means something on a Linux VT (tty1..tty63), not
# on a terminal emulator or ssh session where `sudo orionx-wizard` also runs.
_on_vt() { [[ -t 0 ]] && [[ "$(tty 2>/dev/null)" =~ ^/dev/tty[0-9]+$ ]]; }

wizard_screen() {
    [[ "$NON_INTERACTIVE" -eq 1 ]] && return 0
    _on_tty || return 0
    local title="$1" kind="${2:-question}" w
    local RED=$'\033[1;38;5;202m' BOLD=$'\033[1m' DIM=$'\033[2m' RST=$'\033[0m'
    WIZARD_SCREENS=$((WIZARD_SCREENS + 1))
    if [[ "$WIZARD_SCREENS" -gt 1 ]]; then
        _clear_screen
        printf '\n%sORION-X FIRST-BOOT SETUP%s  -  %s\n' "$RED$BOLD" "$RST" "$title"
        # The default-answer hint belongs to question screens only, not to the
        # summary (DEC-PHASE13-105).
        printf '%s' "$DIM"
        [[ "$kind" != "final" ]] && printf 'Blank answer = default (after %ss).  ' "$PROMPT_TIMEOUT"
        [[ "$KMSG_HELD" -eq 1 ]] && printf 'Boot messages: Alt+F12, back: Alt+F1.'
        printf '%s\n\n' "$RST"
        for w in "${WIZARD_PENDING[@]+"${WIZARD_PENDING[@]}"}"; do
            printf '  ! %s\n' "$w"
        done
        [[ ${#WIZARD_PENDING[@]} -gt 0 ]] && printf '\n'
    else
        printf '\n%s%s%s\n\n' "$BOLD" "$title" "$RST"
    fi
    WIZARD_PENDING=()
}

console_hold() {
    [[ "$NON_INTERACTIVE" -eq 1 ]] && return 0
    _on_vt || return 0
    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "$KMSG_VT_HELPER hold $KMSG_VT"
        KMSG_HELD=1
        return 0
    fi
    if [[ -x "$KMSG_VT_HELPER" ]] && "$KMSG_VT_HELPER" hold "$KMSG_VT" 2>/dev/null; then
        KMSG_HELD=1
    fi
}

console_release() {
    [[ "$KMSG_HELD" -eq 1 ]] || return 0
    KMSG_HELD=0
    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "$KMSG_VT_HELPER release"
        return 0
    fi
    "$KMSG_VT_HELPER" release >/dev/null 2>&1 || true
}

# ---------------------------------------------------------------------------
# UX-14 (DEC-PHASE12-106): `orionx.wizard=0` on the kernel command line runs
# the wizard with no prompts (same as --non-interactive): an unattended or
# headless boot on a hostile network should not wait at a text console.
# ---------------------------------------------------------------------------
cmdline_disables_prompts() {
    local tok
    local -a toks=()
    [[ -r "$CMDLINE_FILE" ]] || return 1
    read -r -a toks < "$CMDLINE_FILE" || true
    for tok in "${toks[@]+"${toks[@]}"}"; do
        [[ "$tok" == "orionx.wizard=0" ]] && return 0
    done
    return 1
}

# ---------------------------------------------------------------------------
# Encrypted persistence that was asked for but is not there (DEC-PHASE13-104)
#
# The "(encrypted persistence)" boot entry adds persistence-encryption=luks.
# When live-boot cannot open the volume (none found, wrong passphrase, the
# retry declined, or no cryptsetup in the initramfs, as in the QA'd image) it
# carries on AMNESIC and says nothing on screen. Nothing persisted means this
# wizard runs on that boot, so it is the place to say it, before the first
# question: the operator may rather reboot than configure a session that will
# be forgotten. The warning is repeated in the summary and sent to the
# journal. "Is persistence active" is tuning_lib.persistence_present(), the
# same test as the Cockpit's "survives reboot" line.
# ---------------------------------------------------------------------------

_cmdline_value() {  # _cmdline_value KEY -> value of the last KEY=... token
    local tok val=""
    local -a toks=()
    [[ -r "$CMDLINE_FILE" ]] || return 1
    read -r -a toks < "$CMDLINE_FILE" || true
    for tok in "${toks[@]+"${toks[@]}"}"; do
        [[ "$tok" == "$1="* ]] && val="${tok#*=}"
    done
    [[ -n "$val" ]] || return 1
    printf '%s\n' "$val"
}

_persistence_active() {  # exit 0 active, 1 not active, 2 cannot tell
    python3 -I -c '
import sys
sys.path.insert(0, sys.argv[1])
try:
    import tuning_lib
except Exception:
    sys.exit(2)
sys.exit(0 if tuning_lib.persistence_present(sys.argv[2])[0] else 1)
' "$AWARENESS_DIR" "$PERSISTENCE_ROOT" 2>/dev/null
}

check_requested_persistence() {
    local enc rc=0 msg
    enc="$(_cmdline_value persistence-encryption)" || return 0
    case ",$enc," in *,luks,*|*,lukslabel,*) ;; *) return 0 ;; esac
    _persistence_active || rc=$?
    case "$rc" in
        0) return 0 ;;
        1) msg="Encrypted persistence was requested (persistence-encryption=$enc) but no encrypted volume was unlocked. This session is AMNESIC: nothing you do will be kept. To use the volume, reboot, pick 'Orion-X Live (encrypted persistence)' and type its passphrase." ;;
        *) msg="Encrypted persistence was requested (persistence-encryption=$enc) but whether a volume is in use could not be checked ($AWARENESS_DIR/tuning_lib.py did not run). Check before relying on it: ls /run/live/persistence" ;;
    esac
    log_warn "$msg"
    if [[ "$DRY_RUN" -eq 1 ]]; then
        log_dry "logger -t orionx-first-boot -p user.warning <the warning above>"
    else
        logger -t orionx-first-boot -p user.warning "$msg" 2>/dev/null || true
    fi
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

main() {
    parse_args "$@"

    log_info "Orion-X First-Boot Setup Wizard v${VERSION}"

    # Idempotency: skip if already done
    if check_already_done; then
        return 0
    fi

    if [[ "$NON_INTERACTIVE" -eq 0 ]] && cmdline_disables_prompts; then
        NON_INTERACTIVE=1
        log_info "orionx.wizard=0 on the kernel command line - running without prompts"
    fi

    log_info "Starting first-boot configuration..."
    [[ "$DRY_RUN" -eq 1 ]] && log_info "Dry-run mode active - no system changes will be made"

    # Asked for encrypted persistence and did not get it? Say so first.
    check_requested_persistence

    # Kernel messages off tty1 while questions are asked; restored on any exit.
    trap console_release EXIT
    console_hold

    # Make it unmistakable that the boot has paused for the operator (tty1).
    announce_interactive_start

    # Operator onboarding first (hostname → account → Wi-Fi), then node provisioning.
    step_set_hostname
    step_set_user_credentials
    step_restrict_sudo
    step_setup_wifi
    step_set_clock
    step_set_matrix_creds
    step_disable_ssh
    write_flag_file
    # Summary first, while kernel messages are still held off tty1; release
    # only after the operator has had the chance to read it (DEC-PHASE13-105).
    print_summary
    summary_pause
    console_release
}

# Tests source this file for its functions (ORIONX_WIZARD_SOURCED=1).
if [[ "${ORIONX_WIZARD_SOURCED:-0}" == "1" ]]; then
    # shellcheck disable=SC2317
    return 0 2>/dev/null || true
fi

main "$@"
