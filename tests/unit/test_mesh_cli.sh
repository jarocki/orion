#!/usr/bin/env bash
# shellcheck shell=bash
#
# Unit tests for Orion-X Phase 3 mesh CLI skeleton (orionx-mesh).
#
# Tests verify:
# - CLI script exists and is executable
# - ShellCheck passes on all mesh scripts
# - Help output matches expected format
# - Subcommand routing works correctly
# - Root check is present (tested via grep, not by running as root)
# - Status command shows "Mesh: inactive" when no mesh is active
# - Unknown commands produce error + usage and exit non-zero
# - Global flags are parsed (--help, --verbose, --config)
# - mesh-lib.sh stub exists and is ShellCheck clean
#
# Production sequence: An incident responder boots Orion-X, opens a terminal,
# and runs `orionx-mesh status` to check if a mesh is active, then
# `orionx-mesh join` to create or join one. These tests exercise that
# real-world sequence.
#
# Usage: bash tests/unit/test_mesh_cli.sh
#   Run from the repository root (or the worktree root).

set -euo pipefail

# Resolve script directory to find repo root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

CLI_SCRIPT="$REPO_ROOT/scripts/mesh/orionx-mesh"
MESH_LIB="$REPO_ROOT/scripts/mesh/mesh-lib.sh"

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

run_cli() {
    # Run CLI with root check bypassed for testing
    ORIONX_SKIP_ROOT_CHECK=1 bash "$CLI_SCRIPT" "$@" 2>&1
}


section() {
    echo ""
    echo "--- $1 ---"
}

# ===========================================================================
# File existence and permissions
# ===========================================================================
section "File Structure"

if [[ -f "$CLI_SCRIPT" ]]; then
    pass "CLI script exists"
else
    fail "CLI script exists" "Not found at $CLI_SCRIPT"
fi

if [[ -x "$CLI_SCRIPT" ]]; then
    pass "CLI script is executable"
else
    fail "CLI script is executable" "chmod +x $CLI_SCRIPT"
fi

if head -1 "$CLI_SCRIPT" 2>/dev/null | grep -q '#!/usr/bin/env bash'; then
    pass "CLI script has bash shebang"
else
    fail "CLI script has bash shebang" "Expected #!/usr/bin/env bash"
fi

if [[ -f "$MESH_LIB" ]]; then
    pass "mesh-lib.sh exists"
else
    fail "mesh-lib.sh exists" "Not found at $MESH_LIB"
fi

if grep -q 'set -euo pipefail' "$CLI_SCRIPT" 2>/dev/null; then
    pass "CLI has strict mode (set -euo pipefail)"
else
    fail "CLI has strict mode" "Missing 'set -euo pipefail'"
fi

if grep -q '# shellcheck shell=bash' "$CLI_SCRIPT" 2>/dev/null; then
    pass "CLI has shellcheck directive"
else
    fail "CLI has shellcheck directive" "Missing '# shellcheck shell=bash'"
fi

if grep -q '@decision DEC-MESH-004' "$CLI_SCRIPT" 2>/dev/null; then
    pass "CLI has @decision DEC-MESH-004"
else
    fail "CLI has @decision DEC-MESH-004" "Missing annotation"
fi

if grep -q 'mesh-lib.sh' "$CLI_SCRIPT" 2>/dev/null; then
    pass "CLI sources mesh-lib.sh"
else
    fail "CLI sources mesh-lib.sh" "No reference to mesh-lib.sh"
fi

# ===========================================================================
# ShellCheck
# ===========================================================================
section "ShellCheck"

if command -v shellcheck &>/dev/null; then
    if shellcheck "$CLI_SCRIPT" 2>&1; then
        pass "ShellCheck passes on orionx-mesh"
    else
        fail "ShellCheck passes on orionx-mesh" "See errors above"
    fi

    if shellcheck "$MESH_LIB" 2>&1; then
        pass "ShellCheck passes on mesh-lib.sh"
    else
        fail "ShellCheck passes on mesh-lib.sh" "See errors above"
    fi
else
    skip "ShellCheck" "shellcheck not installed"
fi

# ===========================================================================
# Help / Usage output
# ===========================================================================
section "Help Output"

output=$(run_cli help)
rc=$?
if [[ $rc -eq 0 ]]; then
    pass "'help' exits 0"
else
    fail "'help' exits 0" "Exit code: $rc"
fi

if grep -q 'Usage: orionx-mesh' <<<"$output"; then
    pass "'help' shows usage"
else
    fail "'help' shows usage" "Missing 'Usage: orionx-mesh'"
fi

output=$(ORIONX_SKIP_ROOT_CHECK=1 bash "$CLI_SCRIPT" --help 2>&1)
rc=$?
if [[ $rc -eq 0 ]] && grep -q 'Usage: orionx-mesh' <<<"$output"; then
    pass "'--help' flag works"
else
    fail "'--help' flag works" "rc=$rc output=$output"
fi

output=$(ORIONX_SKIP_ROOT_CHECK=1 bash "$CLI_SCRIPT" -h 2>&1)
rc=$?
if [[ $rc -eq 0 ]] && grep -q 'Usage: orionx-mesh' <<<"$output"; then
    pass "'-h' flag works"
else
    fail "'-h' flag works" "rc=$rc output=$output"
fi

output=$(ORIONX_SKIP_ROOT_CHECK=1 bash "$CLI_SCRIPT" 2>&1)
rc=$?
if [[ $rc -eq 0 ]] && grep -q 'Usage: orionx-mesh' <<<"$output"; then
    pass "No args shows usage"
else
    fail "No args shows usage" "rc=$rc"
fi

# The banner takes the version from /etc/orionx-version (one authority); with no
# manifest on the test host it must say unknown-build, never a hard-coded release.
output=$(run_cli help)
if grep -qE '^Orion-X Mesh Networking Tool (v[0-9][^ ]*|unknown-build)$' <<<"$output" && ! grep -q 'v2.0.0' <<<"$output"; then
    pass "Help banner shows the image version (or unknown-build), not a hard-coded v2.0.0"
else
    fail "Help banner version" "$(echo "$output" | head -1)"
fi

for cmd in join status peers candidates leave help; do
    if grep -q "$cmd" <<<"$output"; then
        pass "Help lists '$cmd' command"
    else
        fail "Help lists '$cmd' command" "Missing from help output"
    fi
done

for opt in '--config' '--verbose' '--help'; do
    if echo "$output" | grep -q -- "$opt"; then
        pass "Help lists '$opt' option"
    else
        fail "Help lists '$opt' option" "Missing from help output"
    fi
done

if grep -q 'Examples:' <<<"$output"; then
    pass "Help has examples section"
else
    fail "Help has examples section" "Missing 'Examples:'"
fi

# ===========================================================================
# Subcommand routing
# ===========================================================================
section "Subcommand Routing"

output=$(run_cli status)
rc=$?
if [[ $rc -eq 0 ]]; then
    pass "'status' exits 0"
else
    fail "'status' exits 0" "Exit code: $rc"
fi

if grep -qi 'inactive' <<<"$output"; then
    pass "'status' shows inactive"
else
    fail "'status' shows inactive" "Output: $output"
fi

# A no-PSK candidate queue is operator-visible through the real CLI.  The
# target image has util-linux flock; provide its minimal success behaviour on
# development hosts such as macOS so this remains an offline unit test.
candidate_tmp="$(mktemp -d)"
mkdir -p "$candidate_tmp/bin" "$candidate_tmp/run"
printf '#!/usr/bin/env bash\nexit 0\n' > "$candidate_tmp/bin/flock"
chmod +x "$candidate_tmp/bin/flock"
output="$(PATH="$candidate_tmp/bin:$PATH" MESH_RUNTIME_DIR="$candidate_tmp/run" \
    MESH_CANDIDATE_FILE="$candidate_tmp/run/candidates.tsv" run_cli candidates list)"
if grep -q 'No pending mesh candidates' <<<"$output"; then
    pass "'candidates list' routes to the bounded approval queue"
else
    fail "'candidates list' routes to the bounded approval queue" "Output: $output"
fi
rm -rf "$candidate_tmp"

# join now attempts real WireGuard setup; without WG it fails gracefully
set +e
output=$(run_cli join)
rc=$?
set -e
if [[ $rc -ne 0 ]]; then
    pass "'join' fails gracefully without WireGuard"
else
    fail "'join' fails gracefully without WireGuard" "Exit code was 0 (expected non-zero)"
fi

if grep -qi 'error\|permission denied' <<<"$output"; then
    pass "'join' shows error message"
else
    fail "'join' shows error message" "Output: $output"
fi

output=$(run_cli leave)
rc=$?
if [[ $rc -eq 0 ]]; then
    pass "'leave' exits 0 (stub)"
else
    fail "'leave' exits 0 (stub)" "Exit code: $rc"
fi

if grep -qi 'not in a mesh' <<<"$output"; then
    pass "'leave' shows not-in-mesh message"
else
    fail "'leave' shows not-in-mesh message" "Output: $output"
fi

# peers with no active mesh should exit non-zero
set +e
output=$(ORIONX_SKIP_ROOT_CHECK=1 bash "$CLI_SCRIPT" peers 2>&1)
rc=$?
set -e
if [[ $rc -ne 0 ]]; then
    pass "'peers' exits non-zero when no mesh"
else
    fail "'peers' exits non-zero when no mesh" "Exit code was 0"
fi

if grep -qi 'not in a mesh\|not active' <<<"$output"; then
    pass "'peers' shows 'not in a mesh' message"
else
    fail "'peers' shows 'not in a mesh' message" "Output: $output"
fi

# Unknown command
set +e
output=$(ORIONX_SKIP_ROOT_CHECK=1 bash "$CLI_SCRIPT" unknown-cmd 2>&1)
rc=$?
set -e
if [[ $rc -ne 0 ]]; then
    pass "Unknown command exits non-zero"
else
    fail "Unknown command exits non-zero" "Exit code was 0"
fi

if grep -qi 'unknown\|unknown-cmd' <<<"$output"; then
    pass "Unknown command shows error"
else
    fail "Unknown command shows error" "Output: $output"
fi

if grep -q 'Usage:' <<<"$output"; then
    pass "Unknown command shows usage"
else
    fail "Unknown command shows usage" "Missing Usage: in output"
fi

# ===========================================================================
# Global flags
# ===========================================================================
section "Global Flags"

output=$(ORIONX_SKIP_ROOT_CHECK=1 bash "$CLI_SCRIPT" --verbose status 2>&1)
rc=$?
if [[ $rc -eq 0 ]]; then
    pass "'--verbose status' accepted"
else
    fail "'--verbose status' accepted" "Exit: $rc Output: $output"
fi

output=$(ORIONX_SKIP_ROOT_CHECK=1 bash "$CLI_SCRIPT" -v status 2>&1)
rc=$?
if [[ $rc -eq 0 ]]; then
    pass "'-v status' accepted"
else
    fail "'-v status' accepted" "Exit: $rc Output: $output"
fi

output=$(ORIONX_SKIP_ROOT_CHECK=1 bash "$CLI_SCRIPT" --config /tmp/test.conf status 2>&1)
rc=$?
if [[ $rc -eq 0 ]]; then
    pass "'--config <file> status' accepted"
else
    fail "'--config <file> status' accepted" "Exit: $rc Output: $output"
fi

output=$(ORIONX_SKIP_ROOT_CHECK=1 bash "$CLI_SCRIPT" --help status 2>&1)
rc=$?
if [[ $rc -eq 0 ]] && grep -q 'Usage:' <<<"$output"; then
    pass "'--help status' shows help instead of running status"
else
    fail "'--help status' shows help" "Exit: $rc Output: $output"
fi

# ===========================================================================
# Root check (structural)
# ===========================================================================
section "Root Check"

if grep -q 'EUID' "$CLI_SCRIPT" 2>/dev/null || grep -q 'id -u' "$CLI_SCRIPT" 2>/dev/null; then
    pass "Root check present (EUID or id -u)"
else
    fail "Root check present" "Missing EUID/id -u check"
fi

if grep -q 'ORIONX_SKIP_ROOT_CHECK' "$CLI_SCRIPT" 2>/dev/null; then
    pass "Test bypass env var present"
else
    fail "Test bypass env var present" "Missing ORIONX_SKIP_ROOT_CHECK"
fi

# ===========================================================================
# Production sequence: responder workflow
# ===========================================================================
section "Production Sequence"

# --- DEC-PHASE13-130: join --config is honoured; an unreadable config stops ---
# A copy of the CLI beside the real mesh-lib.sh and a STUB mesh-join.sh that
# only reports which config mesh_join received, so routing is tested exactly.
mkdir -p "$REPO_ROOT/tmp"; CFG_T="$(mktemp -d "$REPO_ROOT/tmp/mesh-cfg.XXXXXX")"
cp "$CLI_SCRIPT" "$CFG_T/orionx-mesh"
cp "$(dirname "$CLI_SCRIPT")/mesh-lib.sh" "$CFG_T/"
printf 'mesh_join() { echo "STUB mesh_join config=[$1]"; }\n' > "$CFG_T/mesh-join.sh"
printf 'peer1 AAAA= 10.66.0.2 192.0.2.2 51820\n' > "$CFG_T/peers.conf"
cfg_run() { ORIONX_SKIP_ROOT_CHECK=1 bash "$CFG_T/orionx-mesh" "$@" 2>&1; }

rc=0; out="$(cfg_run join --config "$CFG_T/peers.conf")" || rc=$?
if [[ $rc -eq 0 ]] && grep -qF "STUB mesh_join config=[$CFG_T/peers.conf]" <<<"$out"; then
    pass "join --config FILE (documented order) reaches mesh_join with the file"
else fail "join --config FILE" "rc=$rc $out"; fi
rc=0; out="$(cfg_run --config "$CFG_T/peers.conf" join)" || rc=$?
if [[ $rc -eq 0 ]] && grep -qF "STUB mesh_join config=[$CFG_T/peers.conf]" <<<"$out"; then
    pass "--config FILE join (global order) still works"
else fail "--config FILE join" "rc=$rc $out"; fi
rc=0; out="$(cfg_run join)" || rc=$?
if [[ $rc -eq 0 ]] && grep -qF "STUB mesh_join config=[]" <<<"$out"; then
    pass "bare join is discovery mode (empty config)"
else fail "bare join" "rc=$rc $out"; fi
# shellcheck disable=SC2086  # $order is word-split on purpose (two argument orders)
for order in "join --config $CFG_T/missing.conf" "--config $CFG_T/missing.conf join"; do
    rc=0; out="$(cfg_run $order)" || rc=$?
    if [[ $rc -ne 0 ]] && ! grep -q "STUB mesh_join" <<<"$out" && grep -q "not falling back to discovery" <<<"$out"; then
        pass "missing config ($order): refused before mesh_join, no discovery fallback"
    else fail "missing config ($order)" "rc=$rc $out"; fi
done
rc=0; out="$(cfg_run join --config "$CFG_T")" || rc=$?
[[ $rc -ne 0 ]] && ! grep -q "STUB mesh_join" <<<"$out" && pass "a directory as config is refused" || fail "directory config" "rc=$rc $out"
rc=0; out="$(cfg_run join --config)" || rc=$?
[[ $rc -ne 0 ]] && grep -q "requires a file argument" <<<"$out" && pass "join --config with no file is refused" || fail "join --config (no file)" "rc=$rc $out"
rc=0; out="$(cfg_run join peers.conf)" || rc=$?
[[ $rc -ne 0 ]] && ! grep -q "STUB mesh_join" <<<"$out" && grep -q "unknown argument" <<<"$out" \
    && pass "join with a stray argument is refused" || fail "join stray argument" "rc=$rc $out"
rm -rf "$CFG_T"

# Full workflow: status → help → join → status
# join now attempts real WireGuard setup and fails without it (non-zero exit)
r1=$(run_cli status); rc1=$?
r2=$(run_cli help); rc2=$?
set +e
_r3=$(run_cli join); rc3=$?
set -e
r4=$(run_cli status); rc4=$?

if [[ $rc1 -eq 0 ]] && echo "$r1" | grep -qi 'inactive' \
   && [[ $rc2 -eq 0 ]] && echo "$r2" | grep -q 'join' \
   && [[ $rc3 -ne 0 ]]  \
   && [[ $rc4 -eq 0 ]] && grep -qi 'inactive' <<<"$r4"; then
    pass "Responder workflow: status→help→join(fail-no-WG)→status"
else
    fail "Responder workflow" "rc1=$rc1 rc2=$rc2 rc3=$rc3 rc4=$rc4"
fi

# Typo recovery: bad cmd → help displayed → correct cmd (join fails without WG but routes correctly)
set +e
r1=$(ORIONX_SKIP_ROOT_CHECK=1 bash "$CLI_SCRIPT" joinn 2>&1); rc1=$?
r2=$(run_cli join); rc2=$?
set -e
if [[ $rc1 -ne 0 ]] && echo "$r1" | grep -q 'Usage:' \
   && [[ $rc2 -ne 0 ]]; then
    pass "Typo recovery: bad cmd→usage→correct cmd(routes to join)"
else
    fail "Typo recovery" "rc1=$rc1 rc2=$rc2"
fi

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
