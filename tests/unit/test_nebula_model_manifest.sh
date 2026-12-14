#!/usr/bin/env bash
# shellcheck shell=bash
#
# Unit tests for iso/config/nebula-model-manifest.json
#
# @decision DEC-PHASE10-008
# @title test_nebula_model_manifest: validates the single model manifest authority
# @status accepted
# @rationale iso/config/nebula-model-manifest.json is the single source of truth
#   for the bundled model URL + SHA-256 + filename. Every downstream consumer
#   (stage_nebula_model, integrity.py) reads this file. These tests prove it is
#   structurally correct and contains all required fields.
#
# Usage: bash tests/unit/test_nebula_model_manifest.sh
# Exit:  0 all tests passed, 1 one or more failed

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
MANIFEST="$REPO_ROOT/iso/config/nebula-model-manifest.json"

PASS=0
FAIL=0
ERRORS=()

if [[ -t 1 ]]; then
    GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; NC=$'\033[0m'
else
    GREEN="" RED="" NC=""
fi

pass() { ((PASS+=1)); echo "${GREEN}  PASS${NC}: $1"; }
fail() {
    ((FAIL+=1))
    ERRORS+=("FAIL: $1${2:+ — $2}")
    echo "${RED}  FAIL${NC}: $1${2:+ — $2}"
}

echo "================================================================"
echo "test_nebula_model_manifest.sh — manifest structural tests (Qwen3.5-2B Q4_K_M, DEC-PHASE13-212)"
echo "Manifest: $MANIFEST"
echo "================================================================"
echo ""

# ===========================================================================
# T1: File existence and JSON parseability
# ===========================================================================
echo "[T1] Manifest file exists and parses as valid JSON"
if [[ -f "$MANIFEST" ]]; then
    pass "iso/config/nebula-model-manifest.json exists"
else
    fail "iso/config/nebula-model-manifest.json exists" \
         "Not found at $MANIFEST"
    echo "================================================================"
    echo "Results: $PASS passed, $FAIL failed"
    exit 1
fi

if python3 -c "import json; json.load(open('$MANIFEST'))" 2>/dev/null; then
    pass "manifest parses as valid JSON"
else
    fail "manifest parses as valid JSON" \
         "python3 json.load failed — malformed JSON in $MANIFEST"
    echo "================================================================"
    echo "Results: $PASS passed, $FAIL failed"
    exit 1
fi
echo ""

# ===========================================================================
# T2: Required keys present
# ===========================================================================
echo "[T2] Required keys present in manifest"
REQUIRED_KEYS=(
    "manifest_schema_version"
    "model_filename"
    "model_url_primary"
    "model_url_fallback"
    "model_sha256"
    "model_size_bytes"
    "model_quantization"
    "model_license"
)
for key in "${REQUIRED_KEYS[@]}"; do
    VALUE="$(python3 -c "import json,sys; d=json.load(open('$MANIFEST')); print(d.get('$key','__MISSING__'))" 2>/dev/null)"
    if [[ "$VALUE" != "__MISSING__" ]]; then
        pass "manifest contains required key: $key"
    else
        fail "manifest contains required key: $key" \
             "Key '$key' not found in $MANIFEST"
    fi
done
echo ""

# ===========================================================================
# T3: model_filename matches expected name (DEC-PHASE11-002 invariant)
# ===========================================================================
echo "[T3] model_filename is Qwen_Qwen3.5-2B-Q4_K_M.gguf (DEC-PHASE13-212)"
MODEL_FILENAME="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_filename'])" 2>/dev/null)"
EXPECTED_FILENAME="Qwen_Qwen3.5-2B-Q4_K_M.gguf"
if [[ "$MODEL_FILENAME" == "$EXPECTED_FILENAME" ]]; then
    pass "model_filename == $EXPECTED_FILENAME"
else
    fail "model_filename == $EXPECTED_FILENAME" \
         "Got: $MODEL_FILENAME (DEC-PHASE13-212 mandates Qwen3.5-2B Q4_K_M)"
fi
echo ""

# ===========================================================================
# T4: model_sha256 is a 64-char lowercase hex string (sentinel no longer accepted)
#     W11-2e: SHA is now pinned; TBD-VERIFY-AT-DOWNLOAD is a hard failure.
# ===========================================================================
echo "[T4] model_sha256 is 64-char lowercase hex (sentinel string rejected)"
SHA256="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_sha256'])" 2>/dev/null)"
SENTINEL="TBD-VERIFY-AT-DOWNLOAD"
if [[ "$SHA256" == "$SENTINEL" ]]; then
    fail "model_sha256 must be a pinned 64-char lowercase hex string" \
         "Got sentinel '$SENTINEL' — pin the real SHA-256 from CI build log (DEC-PHASE10-008, W11-2e, closes #67)"
elif [[ ${#SHA256} -eq 64 ]] && grep -qE '^[0-9a-f]{64}$' <<<"$SHA256"; then
    pass "model_sha256 is a 64-char lowercase hex string"
else
    fail "model_sha256 is 64-char lowercase hex" \
         "Got: '$SHA256' (len=${#SHA256}) — expected 64-char lowercase hex"
fi
echo ""

# ===========================================================================
# T4b: model_sha256 matches the specific pinned value from CI run 29305215942
#      (DEC-PHASE10-008, DEC-PHASE11-002; deterministic GGUF SHA, W11-2e)
# ===========================================================================
echo "[T4b] model_sha256 matches the file measured on the Mac and the deck (DEC-PHASE13-212)"
EXPECTED_SHA="57a1085840f497d764a7fc5d346922dbde961efb54cc792ea81d694fd846a1d8"
SHA256_B="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_sha256'])" 2>/dev/null)"
if [[ "$SHA256_B" == "$EXPECTED_SHA" ]]; then
    pass "model_sha256 == $EXPECTED_SHA (DEC-PHASE13-212)"
else
    fail "model_sha256 == expected pinned SHA" \
         "Got: '$SHA256_B' — expected '$EXPECTED_SHA' (bartowski commit 7d266954, DEC-PHASE13-212)"
fi
echo ""

# ===========================================================================
# T5: model_license is Apache-2.0, and its LICENSE + NOTICE are vendored in
#     the repo (DEC-PHASE13-212, #247; replaces the Qwen Research licence of
#     DEC-PHASE13-120). Apache-2.0 section 4 requires the licence text in
#     every redistributed copy; stage_nebula_model ships both files.
# ===========================================================================
echo "[T5] model_license is Apache-2.0; LICENSE + NOTICE vendored (DEC-PHASE13-212)"
mf() { python3 -c "import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2],''))" "$MANIFEST" "$1" 2>/dev/null; }
LICENSE="$(mf model_license)"
if [[ "$LICENSE" == "Apache-2.0" ]]; then
    pass "model_license == Apache-2.0"
else
    fail "model_license == Apache-2.0" "Got: $LICENSE (DEC-PHASE13-212)"
fi
LICENSE_URL="$(mf model_license_url)"
if [[ "$LICENSE_URL" == "https://huggingface.co/Qwen/Qwen3.5-2B/blob/main/LICENSE" ]]; then
    pass "model_license_url points at the upstream Qwen3.5-2B LICENSE"
else
    fail "model_license_url points at the upstream Qwen3.5-2B LICENSE" "Got: '$LICENSE_URL'"
fi
# The v3.2.0 research-only caveat must not survive the swap.
RESEARCH_FIELDS="$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(' '.join(k for k,v in d.items() if k!='_license_note' and 'research' in str(v).lower()))" "$MANIFEST")"
if [[ -z "$RESEARCH_FIELDS" ]]; then
    pass "no manifest field (other than _license_note) carries the research-only licence"
else
    fail "no manifest field (other than _license_note) carries the research-only licence" \
         "research mentioned in: $RESEARCH_FIELDS"
fi

# Upstream LICENSE as fetched 2026-12-13 from
# https://huggingface.co/Qwen/Qwen3.5-2B/raw/main/LICENSE
EXPECTED_LICENSE_SHA="bbedc3fda3305820b977265f01b8619d87570a6739de3a5582c3464840f1e57a"
LICENSE_DIR="$REPO_ROOT/$(mf model_license_dir)"
LICENSE_SHA_PIN="$(mf model_license_sha256)"
if [[ "$LICENSE_SHA_PIN" == "$EXPECTED_LICENSE_SHA" ]]; then
    pass "model_license_sha256 == $EXPECTED_LICENSE_SHA"
else
    fail "model_license_sha256 == $EXPECTED_LICENSE_SHA" "Got: '$LICENSE_SHA_PIN'"
fi
if [[ -f "$LICENSE_DIR/LICENSE" ]]; then
    LICENSE_FILE_SHA="$(python3 -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" "$LICENSE_DIR/LICENSE")"
    if [[ "$LICENSE_FILE_SHA" == "$EXPECTED_LICENSE_SHA" ]]; then
        pass "$(mf model_license_dir)/LICENSE is the verbatim upstream text (sha256 pinned)"
    else
        fail "$(mf model_license_dir)/LICENSE is the verbatim upstream text" \
             "sha256 $LICENSE_FILE_SHA != $EXPECTED_LICENSE_SHA — the licence must ship unmodified (stage_nebula_model refuses it)"
    fi
    if grep -q 'Apache License' "$LICENSE_DIR/LICENSE" && grep -q 'Version 2.0, January 2004' "$LICENSE_DIR/LICENSE"; then
        pass "LICENSE is the Apache License, Version 2.0"
    else
        fail "LICENSE is the Apache License, Version 2.0" "first line: $(head -2 "$LICENSE_DIR/LICENSE" | tail -1)"
    fi
else
    fail "model licence file exists" "Not found: $LICENSE_DIR/LICENSE"
fi
if [[ -f "$LICENSE_DIR/NOTICE" ]] && grep -q "57a1085840f497d764a7fc5d346922dbde961efb54cc792ea81d694fd846a1d8" "$LICENSE_DIR/NOTICE" \
   && grep -q "Apache License, Version 2.0" "$LICENSE_DIR/NOTICE"; then
    pass "NOTICE names the licence and the shipped file's SHA-256"
else
    fail "NOTICE names the licence and the shipped file's SHA-256" "Check $LICENSE_DIR/NOTICE"
fi
if [[ -d "$REPO_ROOT/docs/licenses/Qwen2.5-3B-Instruct" ]]; then
    fail "the Qwen Research LICENSE/NOTICE of the old model are gone" "docs/licenses/Qwen2.5-3B-Instruct still exists"
else
    pass "the Qwen Research LICENSE/NOTICE of the old model are gone"
fi
echo ""

# ===========================================================================
# T6: manifest_schema_version is 1
# ===========================================================================
echo "[T6] manifest_schema_version == 1"
SCHEMA_VER="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['manifest_schema_version'])" 2>/dev/null)"
if [[ "$SCHEMA_VER" == "1" ]]; then
    pass "manifest_schema_version == 1"
else
    fail "manifest_schema_version == 1" "Got: $SCHEMA_VER"
fi
echo ""

# ===========================================================================
# T7: model_url_primary and model_url_fallback are HTTPS HuggingFace URLs
# ===========================================================================
echo "[T7] model_url_primary and model_url_fallback are HuggingFace HTTPS URLs"
URL_PRIMARY="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_url_primary'])" 2>/dev/null)"
URL_FALLBACK="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_url_fallback'])" 2>/dev/null)"
for url_label_pair in "model_url_primary:$URL_PRIMARY" "model_url_fallback:$URL_FALLBACK"; do
    label="${url_label_pair%%:*}"
    url="${url_label_pair#*:}"
    if grep -qE '^https://huggingface.co/' <<<"$url"; then
        pass "$label is a HuggingFace HTTPS URL"
    else
        fail "$label is a HuggingFace HTTPS URL" "Got: $url"
    fi
    if grep -qi "qwen" <<<"$url"; then
        pass "$label URL references qwen model"
    else
        fail "$label URL references qwen model" "Got: $url — expected Qwen3.5-2B (DEC-PHASE13-212)"
    fi
done
echo ""

# ===========================================================================
# T8: model_size_bytes is a positive integer in the expected range
#     (~1.4 GB; accept 1.2–1.6 GB as valid range for Qwen3.5-2B Q4_K_M)
# ===========================================================================
echo "[T8] model_size_bytes is in expected range for Q4_K_M (~1.4 GB)"
SIZE_BYTES="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_size_bytes'])" 2>/dev/null)"
LOWER=1200000000   # ~1.1 GiB lower bound
UPPER=1600000000   # ~1.5 GiB upper bound
if python3 -c "assert $LOWER < $SIZE_BYTES < $UPPER" 2>/dev/null; then
    SIZE_GB="$(python3 -c "print(f'{$SIZE_BYTES/1024/1024/1024:.2f}')")"
    pass "model_size_bytes=$SIZE_BYTES (~${SIZE_GB} GB) is in expected range"
else
    fail "model_size_bytes in range [$LOWER, $UPPER]" \
         "Got: $SIZE_BYTES — unexpected size for Qwen3.5-2B Q4_K_M (DEC-PHASE13-212)"
fi
echo ""

# ===========================================================================
# T9: DEC decision references present in the manifest
# ===========================================================================
echo "[T9] DEC decision references present in manifest"
MANIFEST_TEXT="$(cat "$MANIFEST")"
for dec_ref in "DEC-PHASE11-002" "DEC-PHASE10-008"; do
    if grep -q "$dec_ref" <<<"$MANIFEST_TEXT"; then
        pass "manifest references $dec_ref"
    else
        fail "manifest references $dec_ref" \
             "Decision reference '$dec_ref' not found in $MANIFEST"
    fi
done
echo ""

# ===========================================================================
# T10: primary URL is the bartowski mirror pinned to a commit; the fallback
#      is the same repository's main branch (DEC-PHASE13-212: Qwen publishes
#      no Q4_K_M GGUF of Qwen3.5-2B, so there is no upstream fallback)
# ===========================================================================
echo "[T10] URL mirrors: bartowski pinned commit (primary), bartowski main (fallback)"
URL_PRIMARY="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_url_primary'])" 2>/dev/null)"
URL_FALLBACK="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_url_fallback'])" 2>/dev/null)"
if grep -q "bartowski" <<<"$URL_PRIMARY"; then
    pass "model_url_primary uses bartowski mirror (non-gated)"
else
    fail "model_url_primary uses bartowski mirror" \
         "Got: $URL_PRIMARY — expected bartowski/Qwen_Qwen3.5-2B-GGUF (DEC-PHASE13-212)"
fi
if grep -q "/resolve/7d26695454df6de5fbcce2e58681e62dae06ce43/" <<<"$URL_PRIMARY"; then
    pass "model_url_primary is pinned to bartowski commit 7d266954"
else
    fail "model_url_primary is pinned to bartowski commit 7d266954" "Got: $URL_PRIMARY"
fi
if grep -q "bartowski/Qwen_Qwen3.5-2B-GGUF/resolve/main/" <<<"$URL_FALLBACK"; then
    pass "model_url_fallback is the same repository's main branch (the SHA-256 check guards it)"
else
    fail "model_url_fallback is bartowski/Qwen_Qwen3.5-2B-GGUF main" "Got: $URL_FALLBACK"
fi
echo ""

# ===========================================================================
# T11: No Mistral or TheBloke references remain in any URL (model-swap guard)
# ===========================================================================
echo "[T11] No Mistral or TheBloke URL references remain in manifest (model-swap guard)"
if python3 -c "
import json, sys
d = json.load(open('$MANIFEST'))
urls = [d.get('model_url_primary',''), d.get('model_url_fallback','')]
for u in urls:
    if 'TheBloke' in u or 'mistral' in u.lower():
        sys.exit(1)
sys.exit(0)
" 2>/dev/null; then
    pass "No Mistral or TheBloke URL references in manifest (model-swap guard, DEC-PHASE11-002)"
else
    fail "No Mistral or TheBloke URL references in manifest" \
         "Mistral/TheBloke URLs must be replaced with Qwen2.5-3B-Instruct mirrors (DEC-PHASE11-002)"
fi
echo ""

# ===========================================================================
# Summary
# ===========================================================================
echo "================================================================"
echo "Results: $PASS passed, $FAIL failed"
if [[ ${#ERRORS[@]} -gt 0 ]]; then
    echo ""
    echo "Failures:"
    for err in "${ERRORS[@]}"; do echo "  $err"; done
fi
echo "================================================================"

[[ $FAIL -eq 0 ]]
