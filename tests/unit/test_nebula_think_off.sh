#!/usr/bin/env bash
# test_nebula_think_off.sh — DEC-PHASE13-213 (#247)
#
# Qwen3.5-2B is a thinking model: without "think": false in the request it
# writes its reasoning into the answer and spends the token budget before it
# answers (measured 2026-12-13). Every caller that sends a prompt to the
# bundled model must set it. Also checks that chat.py's fallback tag is the
# manifest's ollama_model_tag (the manifest is the authority).
set -uo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PASS=0; FAIL=0
pass() { echo "  PASS: $1"; PASS=$((PASS + 1)); }
fail() { echo "  FAIL: $1"; [[ -n "${2:-}" ]] && echo "        $2"; FAIL=$((FAIL + 1)); }

echo "test_nebula_think_off.sh — every prompt to the bundled model sets think false (DEC-PHASE13-213)"

# file : pattern that must appear in the request body
check() {
    local rel="$1" pat="$2"
    if [[ ! -f "$REPO_ROOT/$rel" ]]; then
        fail "$rel exists" "missing"
    elif grep -qE "$pat" "$REPO_ROOT/$rel"; then
        pass "$rel sends think false"
    else
        fail "$rel sends think false" "no match for /$pat/"
    fi
}
check scripts/nebula/helpers/runtime_client.py '"think": False'
check scripts/nebula/warmup.py '"think": False'
check scripts/awareness/orionx-postured '"think": False'
check scripts/rain/rain_speech.py '"think": False'
check iso/config/includes.chroot/opt/orionx/optional/deck-check.sh '"think": False'

# Every file that POSTs a prompt to /api/chat or /api/generate must be in the
# list above (runtime_ctl.py only unloads with keep_alive 0, no prompt).
listed="scripts/nebula/helpers/runtime_client.py scripts/nebula/warmup.py scripts/awareness/orionx-postured scripts/rain/rain_speech.py iso/config/includes.chroot/opt/orionx/optional/deck-check.sh scripts/nebula/runtime_ctl.py"
while IFS= read -r f; do
    case " $listed " in
        *" $f "*) ;;
        *) fail "$f calls the model and is checked here" "add it to this test and send think false" ;;
    esac
done < <(cd "$REPO_ROOT" && git grep -lE '/api/(chat|generate)"' -- scripts iso/config/includes.chroot ':!*.md' 2>/dev/null \
          | grep -vE '/(godseye|cyberchef|pivotglass)/' || true)

# chat.py's fallback tag must equal the manifest's ollama_model_tag.
want="$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['ollama_model_tag'])" "$REPO_ROOT/iso/config/nebula-model-manifest.json")"
got="$(sed -nE 's/^_DEFAULT_MODEL = "([^"]+)".*/\1/p' "$REPO_ROOT/scripts/nebula/chat.py")"
if [[ -n "$want" && "$got" == "$want" ]]; then
    pass "chat.py _DEFAULT_MODEL == manifest ollama_model_tag ($want)"
else
    fail "chat.py _DEFAULT_MODEL == manifest ollama_model_tag" "chat.py: '$got', manifest: '$want'"
fi

echo "Results: $PASS passed, $FAIL failed"
[[ $FAIL -eq 0 ]]
