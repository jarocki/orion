#!/usr/bin/env bash
# shellcheck shell=bash disable=SC2015  # `test && pass || fail`: pass() always returns 0
# ---------------------------------------------------------------------------
# test_workbench_controls.sh — every Workbench control does what it says
#                              (DEC-PHASE13-088, DEC-PHASE13-089)
#
# The owner, on a real deck: "there are filter buttons that don't seem to do
# anything" and "'[Surface]' makes no sense". The chips did filter, but only
# the off-deck grid, ~5,300 px below them; nothing in this repo noticed,
# because nothing ever clicked one. This suite clicks them:
#   1. tests/unit/lib/check_workbench_dom.mjs runs the shipped app.js against
#      the shipped index.html and catalogue in a DOM stub, clicks every chip
#      and asserts that what is on screen changed (sections hidden, cards
#      counted, aria-pressed, focus kept, status line, empty state, Esc, "/",
#      the 15 s refresh leaving cards alone, vitals colours from deck_vitals).
#   2. Mutation: the same harness on a copy of app.js with the section-hiding
#      line removed (the shipped bug's shape) must fail.
#   3. Every sub-page goes home the same way: it loads /nav.js, keeps no back
#      link of its own, and says nothing about a "surface".
#   4. No decision id or test path in text an operator reads.
#   5. Every local href/src on a Workbench page resolves to a shipped file.
#   6. /api/status.json grades CPU/mem/disk with deck_vitals (one threshold
#      table for the Workbench strip and the Cockpit).
#
# Usage: bash tests/unit/test_workbench_controls.sh
# ---------------------------------------------------------------------------
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
GREEN='\033[0;32m'; RED='\033[0;31m'; NC='\033[0m'
PASS=0; FAIL=0
pass() { PASS=$((PASS+1)); printf "  ${GREEN}PASS${NC}: %s\n" "$1"; }
fail() { FAIL=$((FAIL+1)); printf "  ${RED}FAIL${NC}: %s — %s\n" "$1" "${2:-}"; }
section() { printf "\n[%s]\n" "$1"; }
export PYTHONDONTWRITEBYTECODE=1

WEB="$REPO_ROOT/iso/config/includes.chroot/opt/orionx/osint"
HARNESS="$SCRIPT_DIR/lib/check_workbench_dom.mjs"
TMP="$REPO_ROOT/tmp/test_workbench_controls.$$"
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT

# ---------------------------------------------------------------------------
section "1. app.js in a DOM stub: every chip changes the page"
# ---------------------------------------------------------------------------
if command -v node >/dev/null 2>&1; then
    if node "$HARNESS" "$WEB" >"$TMP/dom.log" 2>&1; then
        pass "check_workbench_dom.mjs: $(grep -c '^  ok ' "$TMP/dom.log") checks ok on the shipped page"
    else
        sed 's/^/    /' "$TMP/dom.log"
        fail "check_workbench_dom.mjs" "$(grep -c '^  BAD' "$TMP/dom.log") check(s) BAD (above)"
    fi

    section "2. mutation: chips that only filter the bottom grid must be caught"
    mkdir -p "$TMP/mut"
    cp "$WEB/index.html" "$WEB/links.json" "$WEB/recipes.json" "$TMP/mut/"
    grep -v 'document.getElementById(sec\[2\]).hidden' "$WEB/app.js" > "$TMP/mut/app.js"
    if cmp -s "$TMP/mut/app.js" "$WEB/app.js"; then
        fail "mutation applied" "the section-hiding line was not found in app.js"
    elif node "$HARNESS" "$TMP/mut" >"$TMP/mut.log" 2>&1; then
        fail "mutation caught" "the harness passed on an app.js whose chips hide nothing"
    else
        pass "mutation caught: $(grep -c '^  BAD' "$TMP/mut.log") check(s) go red when chips stop hiding sections"
    fi
else
    pass "node not installed on this host (DOM checks skipped; CI runs them)"
fi

# ---------------------------------------------------------------------------
section "3. one way home from every sub-page"
# ---------------------------------------------------------------------------
if python3 - "$WEB" <<'PY'
import re, sys, pathlib
web = pathlib.Path(sys.argv[1])
ok = True
def ck(cond, msg):
    global ok
    print(("  ok   " if cond else "  BAD  ") + msg)
    ok = ok and cond
def visible(html):
    html = re.sub(r"<!--.*?-->|<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    return re.sub(r"<[^>]+>", " ", html)
nav = (web / "nav.js").read_text(encoding="utf-8")
ck('a.href = "/"' in nav and "Workbench" in nav and "ArrowLeft" in nav,
   "nav.js draws '← Workbench' to / and binds Alt+Left")
for page in ("pewpew/index.html", "network/index.html", "godseye/index.html"):
    html = (web / page).read_text(encoding="utf-8")
    ck('<script src="/nav.js"></script>' in html, f"{page} loads /nav.js")
    ck(not re.search(r'<a\b[^>]*href="(\.\./|/)"', html), f"{page} keeps no back link of its own")
    ck(not re.search(r"\bsurface\b", visible(html), re.I), f"{page} says nothing about a 'surface'")
for js in ("pewpew/map.js", "network/network.js", "godseye/gate.js", "app.js"):
    strings = re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', (web / js).read_text(encoding="utf-8"))
    ck(not any(re.search(r"\bsurface\b", s, re.I) for s in strings), f"{js}: no 'surface' in a string")
ov = (web / "godseye/overlay.js").read_text(encoding="utf-8")
ck(ov.count('.href = "/";') >= 2 and ov.count("← Workbench") >= 2,
   "the GODSEYE overlay links home on its strip and on its curtain")
sys.exit(0 if ok else 1)
PY
then pass "every sub-page: '← Workbench' via nav.js, no stray back link, no 'surface'"
else fail "way home" "see output above"; fi

# ---------------------------------------------------------------------------
section "4. no decision ids or test paths in operator-facing text"
# ---------------------------------------------------------------------------
if python3 - "$WEB" <<'PY'
import json, re, sys, pathlib
web = pathlib.Path(sys.argv[1])
JARGON = re.compile(r"DEC-[A-Z]+\d*-\d{3}|tests/(unit|integration)/")
bad = []
html = (web / "index.html").read_text(encoding="utf-8")
text = re.sub(r"<!--.*?-->|<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
bad += ["index.html: " + m.group(0) for m in JARGON.finditer(re.sub(r"<[^>]+>", " ", text))]
for js in ("app.js", "nav.js", "version.js", "pewpew/map.js", "godseye/gate.js", "godseye/overlay.js"):
    src = re.sub(r"/\*.*?\*/", " ", (web / js).read_text(encoding="utf-8"), flags=re.S)
    src = re.sub(r"^\s*//.*$|\s//\s.*$", " ", src, flags=re.M)
    for s in re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', src):
        bad += [f"{js}: {s[:60]!r}" for _ in JARGON.finditer(s)]
links = json.loads((web / "links.json").read_text(encoding="utf-8"))
for key in ("local", "installable", "online"):
    for e in links.get(key, []):
        for f in ("name", "blurb", "note", "caution", "command"):
            if JARGON.search(str(e.get(f, ""))):
                bad.append(f"links.json {key}/{e.get('id', e.get('name'))}.{f}")
print("\n".join("  offender " + b for b in bad) or "  none")
sys.exit(1 if bad else 0)
PY
then pass "no DEC-… id or tests/ path in any text an operator reads"
else fail "operator-facing jargon" "see offenders above"; fi

# ---------------------------------------------------------------------------
section "5. no dead local links"
# ---------------------------------------------------------------------------
if python3 - "$WEB" <<'PY'
import json, re, sys, pathlib, posixpath
web = pathlib.Path(sys.argv[1])
bad, seen = [], 0
def resolves(base_dir, ref):
    ref = ref.split("#", 1)[0].split("?", 1)[0]
    if not ref or re.match(r"^(https?:|mailto:|data:|javascript:)", ref):
        return True
    p = posixpath.normpath(ref.lstrip("/")) if ref.startswith("/") else posixpath.normpath(posixpath.join(base_dir, ref))
    t = web / p
    return (t / "index.html").is_file() if (ref.endswith("/") or t.is_dir()) else t.is_file()
for page in ("index.html", "pewpew/index.html", "network/index.html", "godseye/index.html"):
    html = (web / page).read_text(encoding="utf-8")
    for ref in re.findall(r'\b(?:href|src)="([^"]+)"', re.sub(r"<!--.*?-->", "", html, flags=re.S)):
        seen += 1
        if not resolves(posixpath.dirname(page), ref):
            bad.append(f"{page}: {ref}")
for js, base in (("app.js", ""), ("godseye/gate.js", "godseye"), ("godseye/overlay.js", "godseye/app"), ("nav.js", "")):
    for ref in re.findall(r'\.href = "([^"]+)"', (web / js).read_text(encoding="utf-8")):
        seen += 1
        if not resolves(base, ref):
            bad.append(f"{js}: {ref}")
for e in json.loads((web / "links.json").read_text(encoding="utf-8"))["local"]:
    if e.get("kind") == "page":
        seen += 1
        if not resolves("", e["launch"]):
            bad.append(f"links.json local/{e['id']}: {e['launch']}")
print(f"  {seen} local references checked")
print("\n".join("  dead " + b for b in bad) or "  none dead")
sys.exit(1 if bad else 0)
PY
then pass "every local href/src and page launch resolves to a shipped file"
else fail "dead local links" "see output above"; fi

# ---------------------------------------------------------------------------
section "6. status.json carries deck_vitals' own grades for the strip"
# ---------------------------------------------------------------------------
if ORIONX_PROC_ROUTE=/dev/null ORIONX_PROC_ROUTE6=/dev/null ORIONX_POSTURE_STATUS="$TMP/none.json" \
   ORIONX_EVENT_LOG="$TMP/none.jsonl" ORIONX_OPTIONAL_HELPER="$TMP/no-helper" \
   python3 - "$REPO_ROOT/scripts/osint" "$REPO_ROOT/scripts/awareness" <<'PY'
import sys
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2])
import osint_server as S, deck_vitals as V
d = S.build_status()["deck"]
lv = d.get("levels") or {}
want = V.resource_levels(d)
ok = set(lv) >= {"cpu", "mem", "disk"} and all(lv[k]["level"] == want[k]["level"] for k in ("cpu", "mem", "disk"))
print("  levels:", {k: lv.get(k, {}).get("level") for k in ("cpu", "mem", "disk")})
sys.exit(0 if ok else 1)
PY
then pass "status.json deck.levels = deck_vitals.resource_levels (the Cockpit's table)"
else fail "deck.levels in status.json" "missing or not deck_vitals' grades"; fi

section "lint"
if bash -n "${BASH_SOURCE[0]}"; then pass "bash -n: $(basename "${BASH_SOURCE[0]}")"
else fail "bash -n" "syntax"; fi
if command -v node >/dev/null 2>&1; then
    for f in "$WEB/app.js" "$WEB/nav.js" "$WEB/version.js" "$WEB/godseye/overlay.js" "$WEB/godseye/gate.js" "$WEB/pewpew/map.js"; do
        if node --check "$f" 2>"$TMP/nc.log"; then pass "node --check: ${f#"$WEB"/}"
        else fail "node --check: ${f#"$WEB"/}" "$(head -3 "$TMP/nc.log")"; fi
    done
fi

printf "\n%d passed, %d failed\n" "$PASS" "$FAIL"
[[ $FAIL -eq 0 ]]
