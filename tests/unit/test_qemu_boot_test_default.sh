#!/usr/bin/env bash
# shellcheck shell=bash
#
# Unit tests for scripts/qemu-boot-test.sh — version-drift consolidation
#
# @decision DEC-PHASE9-015
# @title Unit assertions for glob-resolved ISO default (no rc-literal drift)
# @status accepted
# @rationale These tests fulfill the W9-1b iter-4 Evaluation Contract requirement
#   that scripts/qemu-boot-test.sh contains zero literal rc-version references in
#   functional (non-comment) lines, and that the glob-resolution default is wired
#   in. They also verify that test-iso-content-presence.sh header comment no longer
#   references the stale rc1 path, closing the cosmetic note raised in iter-1.
#
# Usage:
#   bash tests/unit/test_qemu_boot_test_default.sh
#
# Exit codes:
#   0  All tests passed
#   1  One or more tests failed

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

QEMU_SCRIPT="${REPO_ROOT}/scripts/qemu-boot-test.sh"
CONTENT_PRESENCE="${REPO_ROOT}/tests/integration/test-iso-content-presence.sh"

PASS=0
FAIL=0
ERRORS=()

pass() { PASS=$((PASS + 1)); echo "  PASS: $1"; }
fail() {
    FAIL=$((FAIL + 1))
    ERRORS+=("FAIL: $1")
    echo "  FAIL: $1"
}

# ---------------------------------------------------------------------------
# T1: No literal rc1 ISO name in functional lines of qemu-boot-test.sh.
#     Functional lines = lines that are not pure comments (# ...).
#     This catches regressions where someone adds back a hardcoded rc-string.
# ---------------------------------------------------------------------------
echo "T1: qemu-boot-test.sh has no literal rc1 ISO reference in functional lines"
# Strip comment-only lines (lines whose first non-space char is #), then search.
functional_rc1_hits="$(grep -n 'orionx-phoenix-edition-v2\.0\.0-rc1\.iso' "${QEMU_SCRIPT}" \
    | grep -v '^[0-9]*:[[:space:]]*#' || true)"
if [[ -z "${functional_rc1_hits}" ]]; then
    pass "T1: no rc1 literal in functional lines of qemu-boot-test.sh"
else
    fail "T1: rc1 literal found in functional lines of qemu-boot-test.sh: ${functional_rc1_hits}"
fi

# ---------------------------------------------------------------------------
# T2: glob-resolution pattern is present in qemu-boot-test.sh.
#     The find() call in main() must reference the wildcard ISO name pattern.
# ---------------------------------------------------------------------------
echo "T2: qemu-boot-test.sh contains glob-resolution pattern for ISO discovery"
if grep -q "orionx-phoenix-edition-\*\.iso" "${QEMU_SCRIPT}"; then
    pass "T2: glob pattern 'orionx-phoenix-edition-*.iso' found in qemu-boot-test.sh"
else
    fail "T2: glob pattern 'orionx-phoenix-edition-*.iso' NOT found in qemu-boot-test.sh"
fi

# ---------------------------------------------------------------------------
# T3: test-iso-content-presence.sh header comment no longer says rc1.
#     The iter-1 reviewer flagged this as a cosmetic note; fold it closed here.
# ---------------------------------------------------------------------------
echo "T3: test-iso-content-presence.sh header comment does not reference rc1"
if grep -q 'rc1\.iso' "${CONTENT_PRESENCE}"; then
    fail "T3: stale rc1 reference still present in test-iso-content-presence.sh header"
else
    pass "T3: no rc1 reference in test-iso-content-presence.sh"
fi

# ---------------------------------------------------------------------------
# T4: qemu-boot-test.sh passes bash -n (syntax check).
# ---------------------------------------------------------------------------
echo "T4: qemu-boot-test.sh passes bash -n syntax check"
if bash -n "${QEMU_SCRIPT}" 2>/dev/null; then
    pass "T4: bash -n clean"
else
    syntax_err="$(bash -n "${QEMU_SCRIPT}" 2>&1 || true)"
    fail "T4: bash -n reported errors: ${syntax_err}"
fi

# ---------------------------------------------------------------------------
# T5: qemu-boot-test.sh --help exits 0 and mentions the glob pattern.
#     This is the production-sequence test: the flag path must still work and
#     the help text must document the glob default so operators know the contract.
# ---------------------------------------------------------------------------
echo "T5: qemu-boot-test.sh --help prints glob pattern in usage text"
help_output="$(bash "${QEMU_SCRIPT}" --help 2>&1 || true)"
if echo "${help_output}" | grep -q 'orionx-phoenix-edition-\*\.iso'; then
    pass "T5: --help output contains glob pattern"
else
    fail "T5: --help output does NOT contain glob pattern; output snippet: $(echo "${help_output}" | grep -i iso | head -3 || true)"
fi

# ---------------------------------------------------------------------------
# T6: Compound-interaction — glob resolver falls back gracefully when output/
#     directory is absent (no live build required).  We run the script with
#     --dry-run pointed at a temp REPO_ROOT that has no output/ dir and verify
#     it exits 1 with [FAIL] ISO not found (not a bash error or unbound var).
# ---------------------------------------------------------------------------
echo "T6: glob resolver emits [FAIL] ISO not found when no ISO exists (no unbound-var crash)"
tmp_repo="$(mktemp -d)"
# Minimal repo skeleton: scripts/ dir so REPO_ROOT resolves correctly.
mkdir -p "${tmp_repo}/scripts"
cp "${QEMU_SCRIPT}" "${tmp_repo}/scripts/qemu-boot-test.sh"
dry_run_output="$(bash "${tmp_repo}/scripts/qemu-boot-test.sh" --dry-run --mode bios 2>&1 || true)"
if echo "${dry_run_output}" | grep -q '\[FAIL\].*ISO not found\|\[FAIL\] ISO not found'; then
    pass "T6: graceful [FAIL] ISO not found when no build exists"
elif echo "${dry_run_output}" | grep -q 'unbound variable\|bad substitution'; then
    fail "T6: script crashed with unbound-variable/substitution error: $(echo "${dry_run_output}" | tail -5)"
else
    # If QEMU isn't installed the failure message differs; accept any non-zero exit
    # that doesn't contain a bash error as a graceful failure.
    if echo "${dry_run_output}" | grep -q 'qemu-system-x86_64 not found\|\[FAIL\]'; then
        pass "T6: graceful failure (QEMU missing or ISO missing) — no crash"
    else
        fail "T6: unexpected output — neither graceful [FAIL] nor expected QEMU-missing message: $(echo "${dry_run_output}" | tail -5)"
    fi
fi
rm -rf "${tmp_repo}"

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
echo ""
echo "======================================="
echo "  qemu-boot-test default unit results"
echo "======================================="
echo "  PASS: ${PASS}"
echo "  FAIL: ${FAIL}"
if [[ ${#ERRORS[@]} -gt 0 ]]; then
    echo ""
    echo "Failures:"
    for e in "${ERRORS[@]}"; do
        echo "  ${e}"
    done
fi
# T-OVMF (DEC-PHASE13-037): the 4M firmware pair ships on Ubuntu 26.04 and
# Debian 13; the 2M names stay first so hosts with both keep their choice.
for p in "/usr/share/OVMF/OVMF_CODE.fd" "/usr/share/OVMF/OVMF_CODE_4M.fd"; do
    if grep -qF "\"$p\"" "${QEMU_SCRIPT}"; then pass "T-OVMF: code search list has $p"; else fail "T-OVMF: code search list lacks $p"; fi
done
for p in "/usr/share/OVMF/OVMF_VARS.fd" "/usr/share/OVMF/OVMF_VARS_4M.fd"; do
    if grep -qF "\"$p\"" "${QEMU_SCRIPT}"; then pass "T-OVMF: vars search list has $p"; else fail "T-OVMF: vars search list lacks $p"; fi
done
if awk '/^OVMF_SEARCH_PATHS=\(/{p=1} p&&/OVMF\/OVMF_CODE.fd"/&&!c{c=NR} p&&/OVMF\/OVMF_CODE_4M.fd"/&&!m{m=NR} /^\)/{if(p){p=0}} END{exit !(c && m && c<m)}' "${QEMU_SCRIPT}"; then
    pass "T-OVMF: 2M code image is searched before the 4M image"
else
    fail "T-OVMF: 2M code image must precede the 4M image in the search order"
fi
if grep -qE '^\s+runs-on: ubuntu-24\.04$' "${REPO_ROOT}/.github/workflows/qemu-test.yml"; then
    pass "T-OVMF: the QEMU gate runs on a pinned runner image (ubuntu-24.04, DEC-PHASE13-037)"
else
    fail "T-OVMF: qemu-test.yml must pin runs-on: ubuntu-24.04 (ubuntu-latest silently changed OS/QEMU/OVMF on 2026-11-02)"
fi
if grep -qE '^\s+runs-on: ubuntu-24\.04$' "${REPO_ROOT}/.github/workflows/release.yml"; then
    pass "T-OVMF: the release gate runs on the same pinned image as the QEMU gate (run 41575829468 failed on 26.04, DEC-PHASE13-037)"
else
    fail "T-OVMF: release.yml must pin runs-on: ubuntu-24.04 — its content-presence gate failed on ubuntu-latest=26.04 (tag run 41575829468)"
fi
if grep -qE 'runs-on: ubuntu-latest' "${REPO_ROOT}/.github/workflows/qemu-test.yml" "${REPO_ROOT}/.github/workflows/release.yml"; then
    fail "T-OVMF: no ISO-gating workflow may float on ubuntu-latest"
else
    pass "T-OVMF: neither ISO-gating workflow floats on ubuntu-latest"
fi

# T-WITNESS (DEC-PHASE13-122, #223): the QEMU gate boots with a clean ext4
# disk attached and fails if the boot changed it. These keep the gate wired.
_qy="${REPO_ROOT}/.github/workflows/qemu-test.yml"
_boot_inv="$(awk '/bash scripts\/qemu-boot-test.sh/{f=1} f{print} f&&/OVMF_FLAG}/{exit}' "${_qy}")"
if grep -q -- '--mode both' <<< "${_boot_inv}" && grep -q -- '--disk-witness' <<< "${_boot_inv}"; then
    pass "T-WITNESS: qemu-test.yml's BIOS+UEFI boot passes --disk-witness"
else
    fail "T-WITNESS: qemu-test.yml's BIOS+UEFI boot must pass --disk-witness (#223); got: ${_boot_inv}"
fi
if grep -qE 'apt-get install .*\be2fsprogs\b' "${_qy}"; then
    pass "T-WITNESS: qemu-test.yml installs e2fsprogs (mkfs.ext4, dumpe2fs)"
else
    fail "T-WITNESS: qemu-test.yml must install e2fsprogs for the disk witness"
fi
if grep -qF -- '--disk-witness' "${REPO_ROOT}/scripts/release/ci-local.sh"; then
    pass "T-WITNESS: ci-local.sh mirrors the gate's --disk-witness"
else
    fail "T-WITNESS: ci-local.sh must pass --disk-witness like qemu-test.yml"
fi
if grep -qF 'if=virtio,media=disk' "${QEMU_SCRIPT}" && grep -qF 'issue #223' "${QEMU_SCRIPT}" \
   && grep -qE "grep -E '\^\(Filesystem state\|Mount count\|Last mount time\|Last write time\)" "${QEMU_SCRIPT}"; then
    pass "T-WITNESS: harness attaches the witness as a writable virtio disk and compares mount count / last mount time"
else
    fail "T-WITNESS: harness witness attachment or superblock comparison missing"
fi
# Behaviour: the witness is read after QEMU exits, so --keep-running with it is refused.
tmp_repo="$(mktemp -d)"
mkdir -p "${tmp_repo}/scripts"
cp "${QEMU_SCRIPT}" "${tmp_repo}/scripts/qemu-boot-test.sh"
_kr_out="$(bash "${tmp_repo}/scripts/qemu-boot-test.sh" --dry-run --mode bios --disk-witness --keep-running 2>&1 || true)"
rm -rf "${tmp_repo}"
if grep -q 'disk-witness cannot be combined with --keep-running' <<< "${_kr_out}"; then
    pass "T-WITNESS: --disk-witness with --keep-running is refused in preflight"
else
    fail "T-WITNESS: --disk-witness --keep-running was not refused: $(tail -3 <<< "${_kr_out}")"
fi

echo "======================================="

if [[ ${FAIL} -gt 0 ]]; then
    exit 1
fi
exit 0
