#!/usr/bin/env bash
# shellcheck shell=bash
# @decision DEC-PHASE11-005
# @title Orion-X YARA ruleset freshen script
# @status accepted
# @rationale Post-boot script to git clone/pull upstream YARA rulesets per DEC-PHASE11-005.
#            Operators run this once post-boot (or periodically) to update rulesets before
#            scanning. Layer A skeleton: rulesets are NOT committed at build time (that is
#            Layer B / W11-4b). This script is the operator's mechanism to populate the
#            rules-*/ directories under /opt/orionx/yara/.
#
# Usage:
#   sudo orionx-freshen-yara
#
# Reads ruleset metadata from /opt/orionx/yara/LOCKFILE.json via python3 (jq may
# not be installed). After each git clone/pull, update LOCKFILE.json commit_sha
# fields manually if you require reproducibility.

# --version answers before anything else runs (#242, DEC-PHASE13-208).
if [ "${1:-}" = "--version" ]; then
    # shellcheck source=/dev/null
    . "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/orionx_version.sh" || exit 1
    orionx_version_main orionx-freshen-yara "${@:2}"; exit 0
fi

set -euo pipefail

YARA_DIR="/opt/orionx/yara"
LOCKFILE="$YARA_DIR/LOCKFILE.json"

# name|repo|branch, one line per ruleset in the lockfile. The path is argv,
# not interpolated into the program. -I: this runs as root without a password
# (DEC-PHASE13-123); the caller's working directory must not be on sys.path.
lockfile_rulesets() {
    python3 -I - "$1" <<'PYEOF'
import json, sys
with open(sys.argv[1]) as f:
    d = json.load(f)
for name, meta in d.get("rulesets", {}).items():
    print(f"{name}|{meta['repo']}|{meta.get('branch', 'master')}")
PYEOF
}

# Clone or update one ruleset into <dest>. Returns git's status on failure.
# Called from an `if`, where set -e does not apply, so every step is chained.
# FETCH_HEAD, not origin/<branch>: a --depth 1 --branch clone is single-branch,
# so a branch changed in the lockfile never appears as origin/<branch>.
freshen_one() {
    local repo="$1" branch="$2" dest="$3"
    if [[ -d "$dest/.git" ]]; then
        git -C "$dest" fetch --depth 1 "$repo" "$branch" &&
            git -C "$dest" reset --hard FETCH_HEAD
    else
        git clone --depth 1 --branch "$branch" "$repo" "$dest"
    fi
}

# #241 (DEC-PHASE13-217): one ruleset that fails (an upstream renamed its
# branch: reversinglabs has develop, not master) no longer stops the others.
# Each ruleset is reported OK or FAILED; returns 1 if any failed.
# Args: lockfile yara_dir
freshen_all() {
    local lockfile="$1" dir="$2" repos line name repo branch rc
    local -a ok=() failed=()
    repos="$(lockfile_rulesets "$lockfile")" || {
        echo "ERROR: could not read the rulesets from $lockfile" >&2; return 1; }
    while IFS= read -r line; do
        [[ -n "$line" ]] || continue
        IFS='|' read -r name repo branch <<< "$line"
        echo "[orionx-freshen-yara] $name from $repo (branch: $branch)"
        if freshen_one "$repo" "$branch" "$dir/rules-$name"; then
            ok+=("$name")
        else
            rc=$?
            failed+=("$name")
            echo "[orionx-freshen-yara] $name FAILED (git rc=$rc); continuing with the others" >&2
        fi
    done <<< "$repos"
    echo "[orionx-freshen-yara] Summary:"
    local n
    for n in "${ok[@]+"${ok[@]}"}"; do echo "  OK      $n"; done
    for n in "${failed[@]+"${failed[@]}"}"; do echo "  FAILED  $n"; done
    if (( ${#failed[@]} )); then
        echo "[orionx-freshen-yara] ${#failed[@]} of $(( ${#ok[@]} + ${#failed[@]} )) rulesets failed; the rest were updated." >&2
        return 1
    fi
    echo "[orionx-freshen-yara] Complete. Update LOCKFILE.json with resolved SHAs manually if reproducibility needed."
}

main() {
    # Not root, at a terminal: re-run through sudo instead of refusing (DEC-PHASE13-127).
    if [[ $EUID -ne 0 && -t 0 && -t 2 && "${ORIONX_NO_AUTO_SUDO:-0}" != 1 ]] && command -v sudo >/dev/null 2>&1; then
        _self=/usr/bin/orionx-freshen-yara; [[ -x "$_self" ]] || _self="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
        echo "orionx-freshen-yara needs root; running it with sudo (no password for the allowlisted Orion-X commands)." >&2
        exec sudo "$_self" "$@"
    fi
    if [[ $EUID -ne 0 ]]; then
        echo "ERROR: orionx-freshen-yara requires root (writes to /opt/orionx/yara/)" >&2
        exit 1
    fi

    # Network check (R2 mitigation) — refuse cleanly on air-gap
    if ! getent hosts github.com >/dev/null 2>&1; then
        echo "ERROR: orionx-freshen-yara requires network access (github.com unreachable)" >&2
        echo "       Orion-X is designed for air-gap operation. Run this on a network-connected node only." >&2
        exit 1
    fi

    if [[ ! -f "$LOCKFILE" ]]; then
        echo "ERROR: LOCKFILE.json not found at $LOCKFILE" >&2
        exit 1
    fi

    echo "[orionx-freshen-yara] Updating YARA rulesets to $YARA_DIR"
    freshen_all "$LOCKFILE" "$YARA_DIR"
}

# Sourcing (tests/unit/test_freshen_yara.sh) defines the functions only.
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi
