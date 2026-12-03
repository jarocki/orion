#!/usr/bin/env bash
# test_operator_elevate.sh: allowlisted root commands re-run themselves
# through sudo at a terminal instead of refusing (DEC-PHASE13-127, #228).
#
#   A. Authority: every command on the sudoers allowlist
#      (scripts/security/orionx-operator.sudoers.in) whose script refuses to
#      run without root carries the elevation snippet, and no script outside
#      the allowlist does.
#   B. The copies are identical apart from the command name (and
#      orionx-freshen-intel's --no-root guard).
#   C. Behaviour, with a stub sudo first on PATH and a real pty
#      (python3 pty.spawn): at a terminal the script execs
#      `sudo <path> <args>`; without a terminal, or with
#      ORIONX_NO_AUTO_SUDO=1, it refuses as before and never calls sudo.
#      Skipped when the suite itself runs as root (the snippet never fires).
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
GREEN='\033[0;32m'; RED='\033[0;31m'; YELLOW='\033[0;33m'; NC='\033[0m'
PASS=0; FAIL=0; SKIP=0
pass() { PASS=$((PASS+1)); printf "  ${GREEN}PASS${NC}: %s\n" "$1"; }
fail() { FAIL=$((FAIL+1)); printf "  ${RED}FAIL${NC}: %s -- %s\n" "$1" "${2:-}"; }
skip() { SKIP=$((SKIP+1)); printf "  ${YELLOW}SKIP${NC}: %s -- %s\n" "$1" "${2:-}"; }
section() { printf "\n[%s]\n" "$1"; }

TEMPLATE="$REPO_ROOT/scripts/security/orionx-operator.sudoers.in"
HOOK0700="$REPO_ROOT/iso/config/hooks/live/0700-orionx-setup.hook.chroot"
SNIP_HEAD='# Not root, at a terminal: re-run through sudo instead of refusing (DEC-PHASE13-127).'

mkdir -p "$REPO_ROOT/tmp"
WORK="$(mktemp -d "$REPO_ROOT/tmp/operator-elevate.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

# name -> repo path, from the 0700 hook's /usr/bin map
src_of() {
    local p
    p="$(sed -n "s|^[[:space:]]*\[\"$1\"\]=\"/opt/orionx/\(.*\)\"|\1|p" "$HOOK0700" | head -1)"
    [[ -n "$p" ]] && printf '%s/%s\n' "$REPO_ROOT" "$p"
}
# the six-line snippet of a script, indent stripped, name -> NAME
snippet_of() {
    awk -v h="$SNIP_HEAD" '{ l=$0; sub(/^[ \t]+/, "", l) }
        l==h { on=1 } on { print l } on && l=="fi" { exit }' "$1" \
        | sed -e "s/$2/NAME/g" -e 's/\$REQUIRE_ROOT -eq 1 && //'
}

section "A. the allowlist is the authority"
NAMES=()
while IFS= read -r n; do NAMES+=("$n"); done < <(grep -oE '/usr/bin/orionx-[a-z-]+' "$TEMPLATE" | sed 's|/usr/bin/||' | sort -u)
[[ ${#NAMES[@]} -ge 5 ]] && pass "allowlist names read from the template (${#NAMES[@]}: ${NAMES[*]})" \
    || fail "allowlist names" "found ${#NAMES[@]}"
ELEVATING=()
for n in "${NAMES[@]}"; do
    f="$(src_of "$n")"
    if [[ -z "$f" || ! -f "$f" ]]; then fail "$n: source script" "not in the 0700 /usr/bin map"; continue; fi
    refuses=0; grep -qE 'requires root' "$f" && refuses=1
    has=0; grep -qF "$SNIP_HEAD" "$f" && has=1
    if [[ $refuses -eq 1 && $has -eq 0 ]]; then
        fail "$n refuses non-root but does not elevate" "${f#"$REPO_ROOT"/}"
    elif [[ $has -eq 1 ]]; then
        pass "$n elevates (${f#"$REPO_ROOT"/})"; ELEVATING+=("$n")
    else
        pass "$n does not refuse non-root, so it needs no elevation"
    fi
done
stray="$(grep -rlF "$SNIP_HEAD" "$REPO_ROOT/scripts" "$REPO_ROOT/iso/config/includes.chroot" 2>/dev/null \
    | while read -r f; do
        ok=0; for n in ${ELEVATING[@]+"${ELEVATING[@]}"}; do [[ "$f" == "$(src_of "$n")" ]] && ok=1; done
        [[ $ok -eq 1 ]] || echo "${f#"$REPO_ROOT"/}"
      done)"
[[ -z "$stray" ]] && pass "no script outside the allowlist elevates" || fail "elevation outside the allowlist" "$stray"
[[ ${#ELEVATING[@]} -eq 4 ]] && pass "four commands elevate (mesh, freshen-intel/-yara/-suricata)" \
    || fail "expected 4 elevating commands" "${ELEVATING[*]}"

section "B. the copies match"
ref=""
for n in "${ELEVATING[@]}"; do
    s="$(snippet_of "$(src_of "$n")" "$n")"
    [[ "$(printf '%s\n' "$s" | wc -l | tr -d ' ')" -eq 6 ]] || { fail "$n snippet is not 6 lines" "$s"; continue; }
    grep -qF 'exec sudo "$_self" "$@"' <<<"$s" || fail "$n snippet does not exec sudo with its arguments"
    grep -qF '_self=/usr/bin/NAME' <<<"$s" || fail "$n snippet does not exec the /usr/bin name"
    if [[ -z "$ref" ]]; then ref="$s"; pass "$n: reference copy"
    elif [[ "$s" == "$ref" ]]; then pass "$n: identical to the reference"
    else fail "$n differs" "$(diff <(printf '%s\n' "$ref") <(printf '%s\n' "$s"))"; fi
done
intel="$(src_of orionx-freshen-intel)"
grep -A1 -F "$SNIP_HEAD" "$intel" | grep -qF '$REQUIRE_ROOT -eq 1 && $EUID -ne 0' \
    && pass "orionx-freshen-intel elevates only when it needs root (--no-root, --status stay user)" \
    || fail "orionx-freshen-intel guard" "no REQUIRE_ROOT in its condition"

section "C. behaviour (stub sudo, real pty)"
if [[ "$(id -u)" -eq 0 ]]; then
    skip "behaviour" "the suite runs as root; the snippet never fires as root"
elif ! python3 -c 'import pty' 2>/dev/null; then
    skip "behaviour" "python3 pty unavailable"
else
    mkdir -p "$WORK/bin"
    printf '#!/bin/sh\necho "SUDO-STUB $*"\nexit 0\n' > "$WORK/bin/sudo"; chmod +x "$WORK/bin/sudo"
    at_tty() { PATH="$WORK/bin:$PATH" python3 -c 'import pty,sys; sys.exit(pty.spawn(sys.argv[1:]) >> 8)' "$@" </dev/null 2>&1 | tr -d '\r'; }
    for n in "${ELEVATING[@]}"; do
        f="$(src_of "$n")"; a=""; [[ "$n" == orionx-mesh ]] && a=status
        # shellcheck disable=SC2086  # a is one word or empty
        out="$(at_tty bash "$f" $a)"
        if grep -qE "^SUDO-STUB (/usr/bin/$n|.*/${f##*/})( $a)?\$" <<<"$out" \
            && grep -qF "$n needs root; running it with sudo" <<<"$out"; then
            pass "$n at a terminal: says so and execs sudo${a:+ with '$a'}"
        else
            fail "$n at a terminal" "$out"
        fi
        # shellcheck disable=SC2086
        out="$(ORIONX_NO_AUTO_SUDO=1 at_tty bash "$f" $a)"
        if ! grep -q SUDO-STUB <<<"$out" && grep -qiE 'requires root' <<<"$out"; then
            pass "$n with ORIONX_NO_AUTO_SUDO=1: refuses, no sudo"
        else
            fail "$n with ORIONX_NO_AUTO_SUDO=1" "$out"
        fi
        # shellcheck disable=SC2086
        out="$(PATH="$WORK/bin:$PATH" bash "$f" $a </dev/null 2>&1)"; rc=$?
        if [[ $rc -ne 0 ]] && ! grep -q SUDO-STUB <<<"$out" && grep -qiE 'requires root' <<<"$out"; then
            pass "$n without a terminal: refuses (exit $rc), no sudo"
        else
            fail "$n without a terminal" "rc=$rc $out"
        fi
    done
fi

printf "\n==========================================\n"
printf "  Results: %d passed, %d failed, %d skipped\n" "$PASS" "$FAIL" "$SKIP"
printf "==========================================\n"
[[ $FAIL -eq 0 ]]
