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
echo "test_nebula_model_manifest.sh — W11-1 manifest structural tests (Qwen2.5-3B-Instruct Q4_K_M)"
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
echo "[T3] model_filename is Qwen2.5-3B-Instruct-Q4_K_M.gguf (DEC-PHASE11-002)"
MODEL_FILENAME="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_filename'])" 2>/dev/null)"
EXPECTED_FILENAME="Qwen2.5-3B-Instruct-Q4_K_M.gguf"
if [[ "$MODEL_FILENAME" == "$EXPECTED_FILENAME" ]]; then
    pass "model_filename == $EXPECTED_FILENAME"
else
    fail "model_filename == $EXPECTED_FILENAME" \
         "Got: $MODEL_FILENAME (DEC-PHASE11-002 mandates Qwen2.5-3B-Instruct Q4_K_M)"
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
elif [[ ${#SHA256} -eq 64 ]] && echo "$SHA256" | grep -qE '^[0-9a-f]{64}$'; then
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
echo "[T4b] model_sha256 matches pinned CI SHA from build run 29305215942"
EXPECTED_SHA="9c9f56a391a3abbd5b89d0245bf6106081bcc3173119d4229235dd9d23253f94"
SHA256_B="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_sha256'])" 2>/dev/null)"
if [[ "$SHA256_B" == "$EXPECTED_SHA" ]]; then
    pass "model_sha256 == $EXPECTED_SHA (CI run 29305215942, DEC-PHASE10-008)"
else
    fail "model_sha256 == expected pinned SHA" \
         "Got: '$SHA256_B' — expected '$EXPECTED_SHA' (from CI build log run 29305215942)"
fi
echo ""

# ===========================================================================
# T5: model_license is the Qwen Research licence, and its LICENSE + NOTICE are
#     vendored in the repo (DEC-PHASE13-120, #224). Qwen2.5-3B-Instruct is NOT
#     Apache-2.0: research and evaluation use only, and section 3 of the
#     agreement requires both files in every redistributed copy.
# ===========================================================================
echo "[T5] model_license is Qwen-Research; LICENSE + NOTICE vendored (DEC-PHASE13-120)"
mf() { python3 -c "import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2],''))" "$MANIFEST" "$1" 2>/dev/null; }
LICENSE="$(mf model_license)"
if [[ "$LICENSE" == "Qwen-Research" ]]; then
    pass "model_license == Qwen-Research"
else
    fail "model_license == Qwen-Research" \
         "Got: $LICENSE — Qwen2.5-3B-Instruct is under the Qwen RESEARCH LICENSE AGREEMENT, not Apache-2.0 (DEC-PHASE13-120)"
fi
LICENSE_URL="$(mf model_license_url)"
if [[ "$LICENSE_URL" == "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE" ]]; then
    pass "model_license_url points at the upstream Qwen2.5-3B-Instruct LICENSE"
else
    fail "model_license_url points at the upstream Qwen2.5-3B-Instruct LICENSE" "Got: '$LICENSE_URL'"
fi
# _license_note may name Apache-2.0 to say the model is NOT under it; no
# other field may mention it.
APACHE_FIELDS="$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(' '.join(k for k,v in d.items() if k!='_license_note' and 'apache' in str(v).lower()))" "$MANIFEST")"
if [[ -z "$APACHE_FIELDS" ]]; then
    pass "no manifest field (other than _license_note) claims Apache for the model"
else
    fail "no manifest field (other than _license_note) claims Apache for the model" \
         "Apache mentioned in: $APACHE_FIELDS"
fi

# Upstream LICENSE as fetched 2026-11-30 from
# https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/raw/main/LICENSE
EXPECTED_LICENSE_SHA="ef52482bb785733093dc9a2e8edd8e764c77d12d8e9d8f10a80c9b547d32d0f9"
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
    if head -1 "$LICENSE_DIR/LICENSE" | grep -qx 'Qwen RESEARCH LICENSE AGREEMENT'; then
        pass "LICENSE is the Qwen RESEARCH LICENSE AGREEMENT"
    else
        fail "LICENSE is the Qwen RESEARCH LICENSE AGREEMENT" "first line: $(head -1 "$LICENSE_DIR/LICENSE")"
    fi
else
    fail "model licence file exists" "Not found: $LICENSE_DIR/LICENSE"
fi
EXPECTED_NOTICE="Qwen is licensed under the Qwen RESEARCH LICENSE AGREEMENT, Copyright (c) Alibaba Cloud. All Rights Reserved."
if [[ -f "$LICENSE_DIR/NOTICE" ]]; then
    if [[ "$(cat "$LICENSE_DIR/NOTICE")" == "$EXPECTED_NOTICE" ]]; then
        pass "NOTICE carries exactly the section 3c attribution sentence"
    else
        fail "NOTICE carries exactly the section 3c attribution sentence" \
             "Got: '$(cat "$LICENSE_DIR/NOTICE")'"
    fi
else
    fail "model NOTICE file exists" "Not found: $LICENSE_DIR/NOTICE"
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
    if echo "$url" | grep -qE '^https://huggingface.co/'; then
        pass "$label is a HuggingFace HTTPS URL"
    else
        fail "$label is a HuggingFace HTTPS URL" "Got: $url"
    fi
    if echo "$url" | grep -qi "qwen"; then
        pass "$label URL references qwen model"
    else
        fail "$label URL references qwen model" "Got: $url — expected Qwen2.5-3B-Instruct (DEC-PHASE11-002)"
    fi
done
echo ""

# ===========================================================================
# T8: model_size_bytes is a positive integer in the expected range
#     (~1.9 GB; accept 1.5–2.5 GB as valid range for Qwen2.5-3B Q4_K_M)
# ===========================================================================
echo "[T8] model_size_bytes is in expected range for Q4_K_M (~1.9 GB)"
SIZE_BYTES="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_size_bytes'])" 2>/dev/null)"
LOWER=1500000000   # ~1.4 GB lower bound
UPPER=2500000000   # ~2.3 GB upper bound
if python3 -c "assert $LOWER < $SIZE_BYTES < $UPPER" 2>/dev/null; then
    SIZE_GB="$(python3 -c "print(f'{$SIZE_BYTES/1024/1024/1024:.2f}')")"
    pass "model_size_bytes=$SIZE_BYTES (~${SIZE_GB} GB) is in expected range"
else
    fail "model_size_bytes in range [$LOWER, $UPPER]" \
         "Got: $SIZE_BYTES — unexpected size for Qwen2.5-3B Q4_K_M (DEC-PHASE11-002)"
fi
echo ""

# ===========================================================================
# T9: DEC decision references present in the manifest
# ===========================================================================
echo "[T9] DEC decision references present in manifest"
MANIFEST_TEXT="$(cat "$MANIFEST")"
for dec_ref in "DEC-PHASE11-002" "DEC-PHASE10-008"; do
    if echo "$MANIFEST_TEXT" | grep -q "$dec_ref"; then
        pass "manifest references $dec_ref"
    else
        fail "manifest references $dec_ref" \
             "Decision reference '$dec_ref' not found in $MANIFEST"
    fi
done
echo ""

# ===========================================================================
# T10: primary URL is bartowski mirror, fallback is Qwen upstream mirror
#      (DEC-PHASE11-002: bartowski primary / Qwen team upstream fallback)
# ===========================================================================
echo "[T10] URL mirrors are non-gated bartowski (primary) and Qwen upstream (fallback)"
URL_PRIMARY="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_url_primary'])" 2>/dev/null)"
URL_FALLBACK="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['model_url_fallback'])" 2>/dev/null)"
if echo "$URL_PRIMARY" | grep -q "bartowski"; then
    pass "model_url_primary uses bartowski mirror (non-gated)"
else
    fail "model_url_primary uses bartowski mirror" \
         "Got: $URL_PRIMARY — expected bartowski/Qwen2.5-3B-Instruct-GGUF (DEC-PHASE11-002)"
fi
if echo "$URL_FALLBACK" | grep -qi "Qwen/Qwen"; then
    pass "model_url_fallback uses Qwen upstream mirror (non-gated)"
else
    fail "model_url_fallback uses Qwen upstream mirror" \
         "Got: $URL_FALLBACK — expected Qwen/Qwen2.5-3B-Instruct-GGUF upstream (DEC-PHASE11-002)"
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
