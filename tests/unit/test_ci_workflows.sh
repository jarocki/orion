#!/usr/bin/env bash
# test_ci_workflows.sh: the CI baseline every workflow keeps (DEC-PHASE13-128).
#   1. No job floats on ubuntu-latest (DEC-PHASE13-037 extended to all).
#   2. Every job has a timeout-minutes.
#   3. Every action is at or above the first major that runs on Node 24;
#      an action not in the table fails, so a new one gets reviewed.
#   4. lint, e2e and qemu cancel superseded runs except on develop;
#      release.yml never cancels.
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
WF="$REPO_ROOT/.github/workflows"
GREEN='\033[0;32m'; RED='\033[0;31m'; NC='\033[0m'
PASS=0; FAIL=0
pass() { PASS=$((PASS+1)); printf "  ${GREEN}PASS${NC}: %s\n" "$1"; }
fail() { FAIL=$((FAIL+1)); printf "  ${RED}FAIL${NC}: %s -- %s\n" "$1" "${2:-}"; }

# first Node 24 major of each action (action.yml `using: node24`, 2026-12-02)
min_major() {
    case "$1" in
        actions/checkout) echo 5 ;;
        actions/setup-python) echo 6 ;;
        actions/upload-artifact) echo 6 ;;
        actions/download-artifact) echo 6 ;;
        softprops/action-gh-release) echo 3 ;;
        crazy-max/ghaction-import-gpg) echo 7 ;;
        *) echo "" ;;
    esac
}

files=("$WF"/*.yml)
[[ ${#files[@]} -ge 4 ]] && pass "${#files[@]} workflows found" || fail "workflows" "found ${#files[@]}"

for f in "${files[@]}"; do
    n="$(basename "$f")"
    # 1. runner pinned
    if grep -qE '^[[:space:]]+runs-on:[[:space:]]*ubuntu-latest' "$f"; then
        fail "$n: runs-on ubuntu-latest" "pin an explicit image"
    else
        pass "$n: no job floats on ubuntu-latest"
    fi
    # 2. one timeout per job (jobs are the 2-space keys under jobs:)
    jobs="$(awk '/^jobs:/{on=1;next} on && /^[^[:space:]#]/{on=0} on && /^  [A-Za-z0-9_-]+:[[:space:]]*$/{c++} END{print c+0}' "$f")"
    tmo="$(grep -cE '^    timeout-minutes:[[:space:]]*[0-9]+' "$f")"
    [[ "$jobs" -ge 1 && "$jobs" -eq "$tmo" ]] && pass "$n: $jobs job(s), each with timeout-minutes" \
        || fail "$n: timeout-minutes" "$jobs job(s), $tmo timeout(s)"
    # 3. Node 24 actions
    while read -r ref; do
        a="${ref%@*}"; v="${ref##*@}"; maj="${v#v}"; maj="${maj%%.*}"
        m="$(min_major "$a")"
        if [[ -z "$m" ]]; then fail "$n: $ref" "not in the Node 24 table; check its action.yml and add it"
        elif [[ "$maj" =~ ^[0-9]+$ && "$maj" -ge "$m" ]]; then pass "$n: $ref (Node 24 from v$m)"
        else fail "$n: $ref" "below v$m, still Node 20"; fi
    done < <(grep -oE 'uses:[[:space:]]*[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[^[:space:]]+' "$f" | sed 's/uses:[[:space:]]*//' | sort -u)
    # 4. concurrency
    if [[ "$n" == release.yml ]]; then
        grep -qE '^[[:space:]]*cancel-in-progress:' "$f" \
            && fail "$n: cancel-in-progress" "a tag build must never be cancelled" \
            || pass "$n: never cancels"
    else
        if grep -qE '^concurrency:' "$f" \
            && grep -qF "cancel-in-progress: \${{ github.ref != 'refs/heads/develop' }}" "$f" \
            && grep -qF 'group: ${{ github.workflow }}-${{ github.event_name }}-${{ github.ref }}' "$f"; then
            pass "$n: cancels superseded runs per workflow/event/ref, never on develop"
        else
            fail "$n: concurrency" "missing or not the DEC-PHASE13-128 form"
        fi
    fi
done

printf "\n==========================================\n"
printf "  Results: %d passed, %d failed\n" "$PASS" "$FAIL"
printf "==========================================\n"
[[ $FAIL -eq 0 ]]
