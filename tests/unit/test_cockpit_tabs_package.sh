#!/usr/bin/env bash
# shellcheck shell=bash
#
# Unit tests for scripts/cockpit_tabs/, the Cockpit's tab package (renamed from the
# W9-2 Control Center package in v3.2.0; see its __init__.py)
#
# Validates structural and content properties of the cockpit_tabs Python
# package without requiring a GTK display, a running ISO, or chroot access.
#
# @decision DEC-PHASE9-019
# @title Bullseye Python 3.9 + PEP-563 test gate
# @status accepted
# @rationale Every new .py file must start with `from __future__ import
#   annotations` as the first import.  This test asserts that invariant
#   mechanically so regressions are caught before CI.
#
# @decision DEC-PHASE9-020
# @title ruff check --select E4,E7,E9,F enforced on all new Python in Phase 9+
# @status accepted
# @rationale ruff is invoked here when available; the test skips gracefully
#   when ruff is absent so macOS dev machines without ruff stay unblocked,
#   but CI (which has ruff) will fail on any lint regression.
#
# @decision DEC-PHASE10-005
# @title Control Center ships ahead of Phase 10 Nebula AI; placeholder
#        sections define the plug-in surfaces for W10-1 through W10-6.
# @status accepted
# @rationale The W10 plug-in surfaces are implemented; the old placeholder
#   marker assertions ("coming in W10-2/3", "lands in W10-6") were tautological
#   (they only kept comments alive) and were removed in QA round 1 (P3-2).
#
# Production sequence:
#   1. stage_application_content rsyncs scripts/ → includes.chroot/opt/orionx/scripts/
#   2. live-build copies includes.chroot/ into the chroot filesystem
#   3. orionx-cockpit imports cockpit_tabs.app (SECTIONS) and builds its tabs
#   (#192 removed the orionx-control-center launcher; the Cockpit is the window)
#
# Usage: bash tests/unit/test_cockpit_tabs_package.sh

set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

CC_DIR="$REPO_ROOT/scripts/cockpit_tabs"
ENTRY="$CC_DIR/orionx-control-center"

# ---------------------------------------------------------------------------
# Test counters (((VAR+=1)) avoids set -e firing on zero-result arithmetic)
# ---------------------------------------------------------------------------
PASS=0
FAIL=0
SKIP=0

if [[ -t 1 ]]; then
    RED=$'\033[0;31m'
    GREEN=$'\033[0;32m'
    YELLOW=$'\033[0;33m'
    NC=$'\033[0m'
else
    RED="" GREEN="" YELLOW="" NC=""
fi

pass() { ((PASS+=1)); echo "${GREEN}  PASS${NC}: $1"; }
fail() {
    ((FAIL+=1))
    echo "${RED}  FAIL${NC}: $1"
    [[ -n "${2:-}" ]] && echo "        $2"
}
skip() { ((SKIP+=1)); echo "${YELLOW}  SKIP${NC}: $1 — $2"; }
section() { echo ""; echo "--- $1 ---"; }

echo "=== W9-2: Control Center — Structural Unit Tests ==="

# ===========================================================================
# 1. #192: the orionx-control-center launcher is gone
# ===========================================================================
section "No launcher: orionx-control-center and moved.py are gone (#192)"

if [[ ! -e "$ENTRY" && ! -e "$CC_DIR/moved.py" ]]; then
    pass "orionx-control-center and moved.py removed"
else
    fail "launcher removed" "orionx-control-center or moved.py is back"
fi

# ===========================================================================
# 2. Python compile check on entry script and every .py in cockpit_tabs/
# ===========================================================================
section "Python syntax check (ast.parse — writes no bytecode into scripts/)"

# release-tests F-23: py_compile ignores PYTHONDONTWRITEBYTECODE and left
# __pycache__ in the tree that build-iso stages into the image.
_parse() { python3 -c 'import ast,sys; ast.parse(open(sys.argv[1]).read(), sys.argv[1])' "$1"; }

while IFS= read -r -d '' pyfile; do
    relpath="${pyfile#"$REPO_ROOT/"}"
    if _parse "$pyfile" 2>&1; then
        pass "syntax: $relpath"
    else
        fail "syntax: $relpath"
    fi
done < <(find "$CC_DIR" -name "*.py" -print0 | sort -z)

# ===========================================================================
# 3. from __future__ import annotations — first import in EVERY .py
#    (DEC-PHASE9-019 hard invariant)
# ===========================================================================
section "from __future__ import annotations (DEC-PHASE9-019)"

check_annotations() {
    local file="$1"
    local relpath="${file#"$REPO_ROOT/"}"
    # Strip the shebang line (if any) and blank/comment lines, then check
    # whether the first import-looking line is `from __future__ import annotations`.
    local first_import
    first_import="$(grep -v '^\s*#' "$file" | grep -v '^\s*$' | grep -E '^\s*(import |from )' | head -n1)"
    if [[ "$first_import" == *"from __future__ import annotations"* ]]; then
        pass "__future__ annotations first: $relpath"
    else
        fail "__future__ annotations first: $relpath" \
             "Expected 'from __future__ import annotations' but got: $first_import"
    fi
}

while IFS= read -r -d '' pyfile; do
    check_annotations "$pyfile"
done < <(find "$CC_DIR" -name "*.py" -print0 | sort -z)

# ===========================================================================
# 4. (#192: the launcher's --help/--version went with it)
# ===========================================================================
section "no retired names in user-visible strings (UX-40, P3-1)"
# Every string an operator can see (all non-docstring string constants in the
# Cockpit and its tabs) avoids the retired names. Docstrings and comments are
# internal history and may keep them.
if python3 - "$REPO_ROOT" <<'PY'
import ast, pathlib, re, sys
root = pathlib.Path(sys.argv[1])
files = sorted((root/"scripts/cockpit_tabs").rglob("*.py")) + [
         root/"scripts/cockpit/orionx-cockpit", root/"scripts/cockpit/cockpit_lib.py"]
bad = []
rx = re.compile(r"control center|\bIR Tools\b|investigation surface|situational awareness", re.I)
for f in files:
    tree = ast.parse(f.read_text(), str(f))
    docs = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body \
           and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            docs.add(id(n.body[0].value))
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and rx.search(n.value):
            bad.append(f"{f.relative_to(root)}:{n.lineno}: {n.value[:60]!r}")
print("\n".join("  offender " + b for b in bad) or "  none")
sys.exit(1 if bad else 0)
PY
then
    pass "no retired surface name in any user-visible string"
else
    fail "retired names in user-visible strings" "see offenders above"
fi

# ===========================================================================
# 5. Nebula section: W10-1 live-status integration (DEC-PHASE10-005)
#    W10-1 replaces the placeholder with live status from scripts/nebula/
#    (DEC-PHASE10-005 plug-in surface now active).
# ===========================================================================
section "Nebula live-status integration (DEC-PHASE10-005)"

NEBULA_PY="$CC_DIR/sections/nebula.py"
if [[ -f "$NEBULA_PY" ]]; then
    # W10-1 replaces the placeholder with live status from scripts/nebula/status.py
    # (DEC-PHASE10-005 plug-in surface now active). Assert the live-status
    # function/pattern is present rather than the W9-2 placeholder.
    # grep -q "get_runtime_status\|runtime_client\|nebula_status\|_read_nebula_status"
    if grep -q "_read_nebula_status\|get_runtime_status\|runtime_client\|nebula_status" "$NEBULA_PY"; then
        pass "nebula.py contains live-status integration (_read_nebula_status / runtime hook)"
    else
        fail "nebula.py contains live-status integration" \
             "Expected _read_nebula_status or equivalent live-status function (DEC-PHASE10-005)"
    fi
else
    fail "sections/nebula.py exists" "Not found: $NEBULA_PY"
fi

# ===========================================================================
# 7. Six sections discoverable (directory listing of sections/)
# ===========================================================================
section "6 sections discoverable in sections/"

SECTIONS_DIR="$CC_DIR/sections"
EXPECTED_SECTIONS=(
    "network.py"
    "mesh.py"
    "comms.py"
    "awareness.py"
    "ir.py"
    "nebula.py"
)

for sec in "${EXPECTED_SECTIONS[@]}"; do
    if [[ -f "$SECTIONS_DIR/$sec" ]]; then
        pass "section present: $sec"
    else
        fail "section present: $sec" "Not found: $SECTIONS_DIR/$sec"
    fi
done

# #95 (DEC-PHASE13-049): the Auto-Healing tab moved to the Workbench; its module
# and its writer went in the same change (no fallback copy).
if [[ ! -e "$SECTIONS_DIR/auto_healing.py" ]] && ! grep -rq 'auto_healing' "$CC_DIR" "$REPO_ROOT/scripts/cockpit"; then
    pass "no Auto-Healing tab module and nothing imports one (consent is the Workbench's)"
else
    fail "Auto-Healing tab removed" "auto_healing.py or a reference to it is still in scripts/cockpit_tabs or scripts/cockpit"
fi

# ===========================================================================
# 8. No third-party imports (stdlib + gi.repository only)
#    Scan for any `import X` or `from X import` where X is not in the
#    allowed set (stdlib names or 'gi').
# ===========================================================================
section "No third-party imports (stdlib + gi.repository only)"

_ALLOWED_PREFIXES="(os|sys|subprocess|shutil|typing|argparse|gi|__future__|cockpit_tabs|\\.\\.)"

_found_violation=0
while IFS= read -r -d '' pyfile; do
    # Extract import lines, strip comments and blank lines
    while IFS= read -r line; do
        # Normalise and extract the top-level module name
        if [[ "$line" =~ ^from[[:space:]]+([a-zA-Z_][a-zA-Z0-9_.]*) ]]; then
            module="${BASH_REMATCH[1]}"
        elif [[ "$line" =~ ^import[[:space:]]+([a-zA-Z_][a-zA-Z0-9_.]*) ]]; then
            module="${BASH_REMATCH[1]}"
        else
            continue
        fi
        # Relative imports (start with dot) are always internal — allowed
        if [[ "$line" == from\ .* ]]; then
            continue
        fi
        top="${module%%.*}"
        # Check against allowed prefixes.
        # W10-1 adds JSON parsing (status.py output), logging (audit), and
        # pathlib (cross-platform paths) — all stdlib. (DEC-PHASE10-005)
        # W11-15 adds shutil (which() preflight in helpers/ux.py) — stdlib. (DEC-PHASE11-030)
        # The stdlib is asked, not listed: a hand-kept regex failed six times on
        # 2026-10-06 for re/shlex/time/collections (all stdlib). In-repo sibling
        # modules under scripts/ are ours, not third-party (DEC-PHASE12-053).
        if ! [[ "$top" =~ ^(gi|__future__|cockpit_tabs|deck_vitals|osint_server|pewpew_feed|tuning_lib|cockpit_lib|rain_lib|engine_view|network_picture|gateway_probes|runtime_ctl)$ ]] \
           && ! python3 -c 'import sys; raise SystemExit(0 if sys.argv[1] in sys.stdlib_module_names else 1)' "$top"; then
            fail "no third-party import: ${pyfile#"$REPO_ROOT/"} imports '$top'" \
                 "Only stdlib + gi.repository allowed in shipped Python"
            _found_violation=1
        fi
    done < <(grep -E '^\s*(import |from )' "$pyfile" | grep -v '^\s*#')
done < <(find "$CC_DIR" -name "*.py" -print0 | sort -z)

if [[ "$_found_violation" -eq 0 ]]; then
    pass "no third-party imports found in scripts/cockpit_tabs/"
fi

# ===========================================================================
# 9. @decision DEC-PHASE10-005 annotation present in app.py
# ===========================================================================
section "@decision DEC-PHASE10-005 in app.py"

APP_PY="$CC_DIR/app.py"
if [[ -f "$APP_PY" ]]; then
    if grep -q "DEC-PHASE10-005" "$APP_PY"; then
        pass "@decision DEC-PHASE10-005 present in app.py"
    else
        fail "@decision DEC-PHASE10-005 present in app.py" \
             "Required decision annotation missing from app.py module docstring"
    fi
else
    fail "app.py exists" "Not found: $APP_PY"
fi

# ===========================================================================
# 10. ruff check --select E4,E7,E9,F (DEC-PHASE9-020) — skip gracefully when ruff not installed
# ===========================================================================
section "ruff check --select E4,E7,E9,F (DEC-PHASE9-020)"

if command -v ruff >/dev/null 2>&1; then
    if ruff check --select E4,E7,E9,F "$CC_DIR/" 2>&1; then   # pinned rule set: CI installs the latest ruff
        pass "ruff check --select E4,E7,E9,F scripts/cockpit_tabs/ passes clean"
    else
        fail "ruff check --select E4,E7,E9,F scripts/cockpit_tabs/ passes clean" \
             "Fix all ruff errors before committing (DEC-PHASE9-020)"
    fi
else
    skip "ruff check" "ruff not installed — install with: pip3 install ruff"
fi

# ===========================================================================
# 11. Compound-interaction: production sequence coherence
#     Verify that the package is wired consistently end-to-end:
#     a) app.py imports all 6 sections (the Auto-Healing tab went with #95)
#     b) (#192: the launcher entry point is gone)
#     c) helpers package is importable from sections (relative imports)
#     d) widgets directory exists with 4 scripts
# ===========================================================================
section "Compound-interaction: package wiring coherence"

# a) app.py imports all section modules
if grep -q "from .sections import" "$APP_PY" 2>/dev/null; then
    IMPORTS_LINE="$(grep 'from .sections import' "$APP_PY")"
    for sec_mod in network mesh comms awareness ir nebula; do
        if [[ "$IMPORTS_LINE" == *"$sec_mod"* ]]; then
            pass "app.py imports section module: $sec_mod"
        else
            fail "app.py imports section module: $sec_mod" \
                 "Section module not in app.py import line: $IMPORTS_LINE"
        fi
    done
else
    fail "app.py has 'from .sections import' line"
fi


# c) helpers __init__.py exists (importable package marker)
if [[ -f "$CC_DIR/helpers/__init__.py" ]]; then
    pass "helpers/__init__.py present (package marker)"
else
    fail "helpers/__init__.py present (package marker)"
fi

# d) 4 widget scripts present
WIDGETS_DIR="$CC_DIR/widgets"
EXPECTED_WIDGETS=(
    "net-status.py"
    "mesh-status.py"
    "clients-count.py"
    "scans-count.py"
)
for w in "${EXPECTED_WIDGETS[@]}"; do
    if [[ -f "$WIDGETS_DIR/$w" ]]; then
        pass "widget present: $w"
    else
        fail "widget present: $w" "Not found: $WIDGETS_DIR/$w"
    fi
done

# ===========================================================================
# e) The panel scan counter counts scans, not the deck's own status
#    (DEC-PHASE12-039)
#
# This is an EFFECT test: it builds a real event-bus file and asserts the
# number the operator sees in the panel. "The widget contains the string
# health" would pass on a widget that ignored it.
# ===========================================================================
if python3 - "$WIDGETS_DIR" "$REPO_ROOT/scripts/cockpit/cockpit_lib.py" <<'PY'
import importlib.util, json, sys, tempfile
from pathlib import Path

widgets, cockpit_lib_path = sys.argv[1], sys.argv[2]

spec = importlib.util.spec_from_file_location("scans_count", Path(widgets) / "scans-count.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

# --- the authority invariant: the mirrored set must equal cockpit_lib's ---
# The authority is rain_lib.STATUS_CATEGORIES (DEC-PHASE12-040). Load it
# properly rather than exec'ing a single source line — the previous extractor
# assumed the constant fitted on one line and broke the moment it did not,
# which is a test failing for a reason unrelated to the behaviour it guards.
import importlib.machinery as _im
_rl = _im.SourceFileLoader("rain_lib", "scripts/rain/rain_lib.py").load_module()
_cl = _im.SourceFileLoader("cockpit_lib", cockpit_lib_path).load_module()
authority = set(_rl.STATUS_CATEGORIES)
assert set(_cl.SELF_STATUS_CATEGORIES) == authority, (
    f"cockpit_lib {set(_cl.SELF_STATUS_CATEGORIES)} != rain_lib {authority}")
assert authority == set(m._SELF_STATUS_CATEGORIES), (
    f"widget mirror {m._SELF_STATUS_CATEGORIES} != authority {authority}")

# --- pure predicate ---
assert m.is_scan_event("ids", "suricata") is True,  "a real IDS alert must count"
assert m.is_scan_event("scan", "firewall") is True, "a firewall scan must count"
# Self-status never counts, including from a detector source (the latent hole).
assert m.is_scan_event("health", "zeek") is False,  "zeek health is not a scan"
assert m.is_scan_event("tooling", "suricata") is False
assert m.is_scan_event("posture", "nucleotide") is False
assert m.is_scan_event("service", "suricata") is False
assert m.is_scan_event("IDS", "SURICATA") is True,  "matching must be case-insensitive"

# --- effect: the number the panel renders, from a real bus file ---
bus = Path(tempfile.mkdtemp()) / "events.jsonl"
rows = [
    {"ts": 1, "severity": "critical", "source": "suricata", "category": "ids",
     "message": "ET SCAN nmap"},                                   # counts
    {"ts": 2, "severity": "warning",  "source": "firewall", "category": "scan",
     "message": "port sweep"},                                     # counts
    {"ts": 3, "severity": "critical", "source": "postured", "category": "health",
     "message": "Suricata will not stay running"},                 # must NOT
    {"ts": 4, "severity": "warning",  "source": "zeek", "category": "health",
     "message": "zeek ingest down"},                               # must NOT
    {"ts": 5, "severity": "warning",  "source": "installer", "category": "tooling",
     "message": "zeek install failed"},                            # must NOT
]
bus.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
n = m.count_scans(bus)
assert n == 2, f"panel would show {n} scans; only 2 of 5 events are scans"

# A bus that does not exist is 0, not a crash and not a placeholder.
assert m.count_scans(Path("/nonexistent/events.jsonl")) == 0
print("ok")
PY
then
    pass "scan counter excludes self-status; mirrors cockpit_lib authority (DEC-PHASE12-039)"
else
    fail "scan counter self-status exclusion" "assertion failed — see output above"
fi

# ===========================================================================
# Summary
# ===========================================================================
echo ""
echo "==========================================="
TOTAL=$(( PASS + FAIL + SKIP ))
echo "Results: $PASS passed, $FAIL failed, $SKIP skipped (total: $TOTAL)"
echo "==========================================="

if [[ $FAIL -gt 0 ]]; then
    exit 1
fi
exit 0
