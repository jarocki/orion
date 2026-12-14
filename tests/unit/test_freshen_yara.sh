#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# test_freshen_yara.sh — orionx-freshen-yara fetches every ruleset it can and
# reports each one (#241, DEC-PHASE13-217).
#
# The defect: LOCKFILE.json pinned reversinglabs-yara-rules to `master`, which
# that repository no longer has (its HEAD is develop), and the script ran its
# clones under set -e, so `fatal: Remote branch master not found` (rc=128)
# stopped every ruleset after it. This suite sources the script's functions
# and runs them with a stub git on PATH that fails one repository the way
# GitHub did, then asserts the others were still fetched, the failure is named,
# and the exit status says something failed.
#
# Not covered here: a real root run against GitHub (needs the network and a
# booted deck).
# ---------------------------------------------------------------------------
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$(dirname "$SCRIPT_DIR")")"
PASS=0; FAIL=0
pass() { PASS=$((PASS+1)); echo "  PASS: $1"; }
fail() { FAIL=$((FAIL+1)); echo "  FAIL: $1 — ${2:-}"; }

FRESHEN="$REPO_ROOT/scripts/orionx-freshen-yara.sh"
SHIPPED_LOCK="$REPO_ROOT/iso/config/includes.chroot/opt/orionx/yara/LOCKFILE.json"
mkdir -p "$REPO_ROOT/tmp"
WORK="$(mktemp -d "$REPO_ROOT/tmp/freshen-yara-test.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

echo "[orionx-freshen-yara (#241, DEC-PHASE13-217)]"
bash -n "$FRESHEN" && pass "bash -n clean" || fail "bash -n clean"

# The shipped lockfile pins the branch each upstream actually has. Checked
# 2026-12-13 with `git ls-remote --symref <repo> HEAD`: reversinglabs is
# refs/heads/develop; the other three are master.
branch_of() {
    python3 -I - "$SHIPPED_LOCK" "$1" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))["rulesets"][sys.argv[2]]["branch"])
PY
}
[[ "$(branch_of reversinglabs)" == "develop" ]] && pass "LOCKFILE pins reversinglabs to develop" \
    || fail "LOCKFILE pins reversinglabs to develop" "got $(branch_of reversinglabs)"

# Sourcing must define the functions without running main (root, network).
# shellcheck source=/dev/null
if source "$FRESHEN" && declare -F freshen_all >/dev/null; then
    pass "sourcing defines the functions without running main"
else
    fail "sourcing is side-effect free" "main ran, or freshen_all undefined"; exit 1
fi
set +e   # the sourced script turned on errexit; this suite counts failures itself

# Stub git: logs every call; fails any repository whose URL is listed in
# $WORK/bad the way GitHub does for a missing branch; otherwise "clones".
BIN="$WORK/bin"; mkdir -p "$BIN"
cat > "$BIN/git" <<'EOF'
#!/bin/bash
echo "$*" >> "$WORK/git.log"
for a in "$@"; do
    if grep -qxF -- "$a" "$WORK/bad" 2>/dev/null; then
        echo "fatal: Remote branch master not found in upstream origin" >&2; exit 128
    fi
done
if [[ "$1" == clone ]]; then mkdir -p "${*: -1}/.git"; fi
exit 0
EOF
chmod +x "$BIN/git"
export WORK

DIR="$WORK/yara"; mkdir -p "$DIR"
cp "$SHIPPED_LOCK" "$WORK/LOCKFILE.json"
echo "https://github.com/reversinglabs/reversinglabs-yara-rules" > "$WORK/bad"

OUT="$(PATH="$BIN:$PATH" freshen_all "$WORK/LOCKFILE.json" "$DIR" 2>&1)"; RC=$?
[[ $RC -ne 0 ]] && pass "one failed ruleset makes the run exit non-zero ($RC)" \
    || fail "non-zero exit when a ruleset fails" "rc=0; output: $OUT"
for n in yara-rules binaryalert-managed didierstevens; do
    if [[ -d "$DIR/rules-$n/.git" ]] && grep -qE "^  OK +$n$" <<<"$OUT"; then
        pass "$n still fetched and reported OK after reversinglabs failed"
    else fail "$n fetched despite the earlier failure" "$OUT"; fi
done
grep -qE "^  FAILED +reversinglabs$" <<<"$OUT" && pass "reversinglabs reported FAILED in the summary" \
    || fail "reversinglabs reported FAILED" "$OUT"
grep -q "reversinglabs FAILED (git rc=128)" <<<"$OUT" && pass "the failure carries git's status (128)" \
    || fail "failure carries git's rc" "$OUT"
grep -q "Complete\." <<<"$OUT" && fail "no 'Complete.' when a ruleset failed" "$OUT" \
    || pass "no 'Complete.' when a ruleset failed"
grep -q -- "--branch develop https://github.com/reversinglabs" "$WORK/git.log" \
    && pass "reversinglabs is cloned from develop" || fail "reversinglabs branch" "$(cat "$WORK/git.log")"

# All good: exit 0 and Complete. Existing clones are updated in place from the
# lockfile's branch (FETCH_HEAD, so a changed branch name still resolves).
: > "$WORK/bad"; : > "$WORK/git.log"
OUT="$(PATH="$BIN:$PATH" freshen_all "$WORK/LOCKFILE.json" "$DIR" 2>&1)"; RC=$?
[[ $RC -eq 0 ]] && grep -q "Complete\." <<<"$OUT" && pass "every ruleset OK: exit 0 and Complete." \
    || fail "all OK exits 0" "rc=$RC; $OUT"
grep -q -- "-C $DIR/rules-yara-rules fetch --depth 1 https://github.com/Yara-Rules/rules master" "$WORK/git.log" \
    && grep -q -- "-C $DIR/rules-yara-rules reset --hard FETCH_HEAD" "$WORK/git.log" \
    && pass "an existing clone is fetched from the lockfile's repo and branch, then reset to FETCH_HEAD" \
    || fail "update in place" "$(cat "$WORK/git.log")"

# An unreadable lockfile fails loudly, not as an empty success.
echo '{' > "$WORK/broken.json"
OUT="$(PATH="$BIN:$PATH" freshen_all "$WORK/broken.json" "$DIR" 2>&1)"; RC=$?
[[ $RC -ne 0 ]] && grep -q "could not read the rulesets" <<<"$OUT" && pass "a broken lockfile fails loudly" \
    || fail "broken lockfile fails" "rc=$RC; $OUT"

echo
echo "Results: $PASS passed, $FAIL failed"
[[ $FAIL -eq 0 ]]
