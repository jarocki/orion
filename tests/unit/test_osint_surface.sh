#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# test_osint_surface.sh — OSINT / investigation surface (DEC-PHASE12-043)
#
# Three things ship here and each has a way of lying:
#
#   * a launcher page can list a tool that is not on the image, or offer an
#     off-deck link as though clicking it would work;
#   * a vendored CyberChef can be a different build from the one whose
#     provenance is recorded beside it;
#   * an attack map can invent a position for an address it cannot locate,
#     which on an incident-response deck is worse than drawing nothing.
#
# The last one is the point of this file. The invariant is mutation-tested:
# the no-coordinates rule is deliberately broken in a copy of the adapter and
# the assertion must go red. A test that passes on broken code is a false
# assurance, and this project has shipped several (docs/RESILIENCE.md).
# ---------------------------------------------------------------------------
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$(dirname "$SCRIPT_DIR")")"

GREEN='\033[0;32m'; RED='\033[0;31m'; NC='\033[0m'
PASS=0; FAIL=0
pass() { PASS=$((PASS+1)); printf "  ${GREEN}PASS${NC}: %s\n" "$1"; }
fail() { FAIL=$((FAIL+1)); printf "  ${RED}FAIL${NC}: %s — %s\n" "$1" "${2:-}"; }
section() { printf "\n[%s]\n" "$1"; }

CH="$REPO_ROOT/iso/config/includes.chroot"
WEB="$CH/opt/orionx/osint"
SRC="$REPO_ROOT/scripts/osint"
HOOK="$REPO_ROOT/iso/config/hooks/live/0710-osint-surface.hook.chroot"
TMP="$REPO_ROOT/tmp/test_osint_surface.$$"
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT

if command -v sha256sum >/dev/null 2>&1; then SHACHECK="sha256sum -c --quiet"
else SHACHECK="shasum -a 256 -c --status"; fi

section "Structure"
for f in "$WEB/index.html" "$WEB/app.js" "$WEB/links.json" "$WEB/recipes.json" \
         "$WEB/GEOIP.txt" "$WEB/cyberchef/index.html" "$WEB/cyberchef/LICENSE" \
         "$WEB/cyberchef/PROVENANCE.txt" "$WEB/cyberchef/MANIFEST.sha256" \
         "$WEB/pewpew/index.html" "$WEB/pewpew/map.js" "$WEB/pewpew/pew.mp3" \
         "$WEB/pewpew/PROVENANCE.txt" "$WEB/pewpew/LICENSE.ipew" \
         "$WEB/network/index.html" "$WEB/network/network.js" \
         "$SRC/osint_server.py" "$SRC/pewpew_feed.py" \
         "$REPO_ROOT/scripts/awareness/network_picture.py" "$REPO_ROOT/scripts/awareness/zeek_logs.py" \
         "$REPO_ROOT/scripts/awareness/gateway_probes.py" \
         "$CH/usr/bin/orionx-osint" \
         "$CH/opt/orionx/optional/install-geoip.sh" "$HOOK"; do
    if [[ -f "$f" ]]; then pass "ships: ${f#"$REPO_ROOT"/}"
    else fail "ships: ${f#"$REPO_ROOT"/}" "missing"; fi
done
[[ -x "$CH/usr/bin/orionx-osint" ]] && pass "/usr/bin/orionx-osint is executable" || fail "/usr/bin/orionx-osint executable"
[[ -x "$CH/opt/orionx/optional/install-geoip.sh" ]] && pass "install-geoip.sh is executable" || fail "install-geoip.sh executable"
[[ -x "$HOOK" ]] && pass "0710 hook is executable" || fail "0710 hook executable"
for f in "$SRC/pewpew_feed.py" "$SRC/osint_server.py" "$HOOK" \
         "$CH/opt/orionx/optional/install-geoip.sh" "$CH/usr/bin/orionx-osint"; do
    if grep -q '@decision DEC-PHASE12-043' "$f"; then pass "decision annotation: $(basename "$f")"
    else fail "decision annotation: $(basename "$f")" "missing @decision DEC-PHASE12-043"; fi
done

section "Launcher page is valid, self-contained HTML"
if python3 - "$WEB/index.html" "$WEB/pewpew/index.html" "$WEB/network/index.html" <<'PY'
import sys
from html.parser import HTMLParser

VOID = {"area","base","br","col","embed","hr","img","input","link","meta",
        "param","source","track","wbr"}
ok = True

class Check(HTMLParser):
    def __init__(self, name):
        super().__init__(convert_charrefs=True)
        self.name = name; self.stack = []; self.errors = []
        self.external = []; self.has_title = False; self.has_charset = False
        self.has_viewport = False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in VOID:
            self.stack.append(tag)
        if tag == "title":
            self.has_title = True
        if tag == "meta":
            if "charset" in a:
                self.has_charset = True
            if a.get("name") == "viewport":
                self.has_viewport = True
        for key in ("src", "href"):
            v = a.get(key) or ""
            if v.startswith(("http://", "https://", "//")):
                self.external.append(tag + " " + key + "=" + v)
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in self.stack and tag not in VOID:
            self.stack.pop()
    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.errors.append("stray </%s>" % tag); return
        if self.stack[-1] != tag:
            if tag in self.stack:
                while self.stack and self.stack[-1] != tag:
                    self.errors.append("unclosed <%s> before </%s>"
                                       % (self.stack.pop(), tag))
            else:
                self.errors.append("stray </%s>" % tag); return
        self.stack.pop()

for path in sys.argv[1:]:
    text = open(path, encoding="utf-8").read()
    p = Check(path)
    p.feed(text); p.close()
    name = path.rsplit("/", 2)[-1]
    def bad(msg):
        global ok
        print("  BAD  %s: %s" % (name, msg)); ok = False
    if not text.lstrip().lower().startswith("<!doctype html>"):
        bad("no <!DOCTYPE html>")
    if '<html lang=' not in text:
        bad("no lang on <html>")
    if not p.has_title: bad("no <title>")
    if not p.has_charset: bad("no <meta charset>")
    if not p.has_viewport: bad("no viewport meta")
    if p.errors: bad("; ".join(p.errors[:4]))
    if p.stack: bad("unclosed at EOF: " + ",".join(p.stack))
    # A page on an offline deck that reaches out to render itself is a page
    # that announces the deck. There must be nothing external at all.
    if p.external: bad("external resource(s): " + "; ".join(p.external[:3]))
    if not p.errors and not p.stack and not p.external:
        print("  ok   %s: well-formed, self-contained" % name)
sys.exit(0 if ok else 1)
PY
then pass "launcher and map pages parse clean and reference nothing external"
else fail "launcher/map HTML validity" "see output above"; fi

for js in "$WEB/app.js" "$WEB/pewpew/map.js" "$WEB/network/network.js"; do
    if grep -nE "https?://[a-z]" "$js" | grep -vE "^\s*[0-9]+:\s*\*|creativecommons|db-ip\.com|github\.com/hrbrmstr" >/dev/null; then
        fail "no network URLs in $(basename "$js")" "$(grep -nE 'https?://[a-z]' "$js" | head -2)"
    else
        pass "no network URLs in $(basename "$js") (comments/attribution aside)"
    fi
done
# #128: the source list shows the producer-named tool next to the detectors.
if grep -q 's\.tools' "$WEB/pewpew/map.js" && grep -q 'tool: ' "$WEB/pewpew/map.js"; then
    pass "map.js lists sources[*].tools beside 'seen by' (DEC-PHASE13-040)"
else fail "map.js lists sources[*].tools" "no s.tools / 'tool: ' in map.js"; fi

# #94 / DEC-PHASE13-047: the two honesty labels are on the rendered page (the
# static lede states them; network.js draws them again from the API entries).
for lbl in "reported by the gateway, not measured" "probe, posture-gated"; do
    if grep -q "$lbl" "$WEB/network/index.html" && grep -q "\"$lbl\"" "$REPO_ROOT/scripts/awareness/gateway_probes.py" \
       && grep -q 'claim_label || idle.probe_label' "$WEB/network/network.js"; then
        pass "Vantage carries \"$lbl\" (page text + API-driven card label)"
    else fail "page label: $lbl" "missing from network/index.html, gateway_probes.py or network.js"; fi
done

section "Catalogue: every local entry points at something that actually ships"
if python3 - "$REPO_ROOT" <<'PY'
import json, os, re, sys
root = sys.argv[1]
web = os.path.join(root, "iso/config/includes.chroot/opt/orionx/osint")
chroot = os.path.join(root, "iso/config/includes.chroot")
pkglist = open(os.path.join(root, "iso/config/package-lists/orionx.list.chroot"),
               encoding="utf-8").read().splitlines()
packages = {ln.strip() for ln in pkglist
            if ln.strip() and not ln.strip().startswith("#")}
data = json.load(open(os.path.join(web, "links.json"), encoding="utf-8"))
ok = True

def bad(msg):
    global ok
    print("  BAD  " + msg); ok = False

def resolve(rp):
    """Map a runtime path on the booted deck back to the file in this repo.

    This is the whole point of the section: the catalogue claims a tool is on
    the image, and the only honest way to check that from here is to find the
    thing the build will stage.
    """
    if rp.startswith("pkg:"):
        name = rp[4:]
        return ("package", name in packages, name)
    if rp.startswith("/opt/orionx/scripts/"):
        return ("file", os.path.exists(
            os.path.join(root, "scripts", rp[len("/opt/orionx/scripts/"):])), rp)
    if rp.startswith("/opt/orionx/"):
        return ("file", os.path.exists(
            os.path.join(chroot, "opt/orionx", rp[len("/opt/orionx/"):])), rp)
    if rp.startswith("/usr/bin/"):
        return ("file", os.path.exists(os.path.join(chroot, rp.lstrip("/"))), rp)
    return ("unknown", False, rp)

local = data.get("local") or []
if len(local) < 10:
    bad("only %d local entries; the launcher is meant to be the deck's index" % len(local))
seen = set()
for item in local:
    for key in ("id", "name", "category", "blurb", "runtime_path", "kind"):
        if not item.get(key):
            bad("local entry %r missing %s" % (item.get("name"), key))
    if item.get("id") in seen:
        bad("duplicate local id %r" % item.get("id"))
    seen.add(item.get("id"))
    kind, found, what = resolve(item.get("runtime_path", ""))
    if kind == "unknown":
        bad("local %r: runtime_path %r is not a path this test can verify"
            % (item["name"], item.get("runtime_path")))
    elif not found:
        bad("local %r: %s %r does NOT ship" % (item["name"], kind, what))
    if item["kind"] == "page" and not item.get("launch"):
        bad("local %r is a page with no launch path" % item["name"])
    if item["kind"] == "command" and not item.get("command"):
        bad("local %r is a command with no command" % item["name"])
print("  ok   %d local entries, all resolved to a shipped file or package" % len(local))

inst = data.get("installable") or []
for item in inst:
    kind, found, what = resolve(item.get("runtime_path", ""))
    if not found:
        bad("installable %r: %r does NOT ship" % (item.get("name"), what))
    cmd = item.get("command", "")
    # #197: one helper installs every optional tool (records it, publishes it)
    if cmd != "sudo orionx-optional install %s" % item.get("id"):
        bad("installable %r: command %r is not 'sudo orionx-optional install <id>'"
            % (item.get("name"), cmd))
print("  ok   %d installable entries, each a real installer behind 'sudo orionx-optional install <id>'"
      % len(inst))

online = data.get("online") or []
if len(online) < 25:
    bad("only %d online entries" % len(online))
urls = set()
cats = set()
for item in online:
    for key in ("name", "url", "category", "note", "verified"):
        if not item.get(key):
            bad("online entry %r missing %s" % (item.get("name"), key))
    u = item.get("url", "")
    if not u.startswith("https://"):
        bad("online %r is not https: %s" % (item.get("name"), u))
    if u in urls:
        bad("duplicate online URL %s" % u)
    urls.add(u)
    cats.add(item.get("category"))
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(item.get("verified"))):
        bad("online %r has no ISO verification date" % item.get("name"))
need = {"methodology", "verification", "geolocation", "image-video-forensics",
        "corporate-records", "archives", "infrastructure", "malware-intel"}
missing = need - cats
if missing:
    bad("online catalogue has no entries for: " + ", ".join(sorted(missing)))
if not any("bellingcat" in i["url"] for i in online):
    bad("no Bellingcat resource in the catalogue")
print("  ok   %d online entries across %d categories, all https, all dated"
      % (len(online), len(cats)))
sys.exit(0 if ok else 1)
PY
then pass "links.json: local entries ship, installables are real, online entries are well-formed"
else fail "links.json integrity" "see output above"; fi

section "CyberChef: the vendored build is the one that was pinned"
CCDIR="$WEB/cyberchef"
if grep -q 'SHA-256:   f6478925d3eaa16ec08626a85f5b85eed10d531a5e18700615fed7ecb024cccf' "$CCDIR/PROVENANCE.txt"; then
    pass "PROVENANCE records the upstream release-zip SHA-256"
else fail "PROVENANCE records the upstream zip SHA-256" "pin missing or changed"; fi
if grep -q 'Release:   v11.5.0' "$CCDIR/PROVENANCE.txt"; then pass "PROVENANCE pins v11.5.0"
else fail "PROVENANCE pins a version"; fi
if grep -q 'License:   Apache-2.0' "$CCDIR/PROVENANCE.txt" && head -5 "$CCDIR/LICENSE" | grep -q 'Apache License'; then
    pass "licence recorded as Apache-2.0 and the text ships"
else fail "CyberChef licence" "PROVENANCE/LICENSE mismatch"; fi
MANIFEST_N="$(wc -l < "$CCDIR/MANIFEST.sha256" | tr -d ' ')"
TREE_N="$(find "$CCDIR" -type f ! -name MANIFEST.sha256 ! -name PROVENANCE.txt | wc -l | tr -d ' ')"
if [[ "$MANIFEST_N" == "$TREE_N" ]]; then
    pass "MANIFEST.sha256 covers every vendored file ($MANIFEST_N)"
else fail "MANIFEST covers the tree" "manifest $MANIFEST_N vs tree $TREE_N — a file was added or removed without re-pinning"; fi
if (cd "$CCDIR" && $SHACHECK MANIFEST.sha256 >/dev/null 2>&1); then
    pass "all $MANIFEST_N vendored CyberChef files match their recorded checksums"
else
    fail "vendored CyberChef checksums" "$(cd "$CCDIR" && $SHACHECK MANIFEST.sha256 2>&1 | head -3)"
fi
# Mutation: corrupt one byte in a copy and prove the check notices.
cp -R "$CCDIR" "$TMP/cc-mut" 2>/dev/null
printf 'x' >> "$TMP/cc-mut/assets/main.css"
if (cd "$TMP/cc-mut" && $SHACHECK MANIFEST.sha256 >/dev/null 2>&1); then
    fail "checksum check is load-bearing" "a corrupted file still verified"
else
    pass "mutation: one appended byte in assets/main.css fails the manifest check"
fi
if grep -q 'sha256sum -c' "$HOOK"; then pass "0710 hook verifies the manifest at build time"
else fail "0710 verifies the manifest"; fi
if grep -q 'exit 1' "$HOOK"; then pass "0710 fails the build rather than shipping a dead menu entry"
else fail "0710 fails the build on a missing component"; fi
if find "$CCDIR" -name '*.gz' -o -name '*.br' | grep -q .; then
    fail "pre-compressed duplicates removed" "$(find "$CCDIR" \( -name '*.gz' -o -name '*.br' \) | wc -l) remain"
else pass "pre-compressed .gz/.br duplicates removed (unreachable over http.server)"; fi

section "CyberChef recipes: every operation exists in the shipped build"
if python3 - "$WEB" <<'PY'
import base64, json, os, re, sys
web = sys.argv[1]
recipes = json.load(open(os.path.join(web, "recipes.json"), encoding="utf-8"))
main = open(os.path.join(web, "cyberchef/assets/main.js"),
            encoding="utf-8", errors="replace").read()
ops = set(re.findall(r'"([^"\\]{2,60})":\{"module":"[A-Za-z0-9]+","description"', main))


def op_names(recipe):
    """Top-level operation names from a CyberChef recipe fragment.

    A regex cannot do this: Decode_text('UTF-16LE (1200)') has a parenthesis
    inside a quoted argument, and a naive scan reads "16LE" as an operation.
    Walk it instead, tracking quote and paren depth.
    """
    out, buf, depth, quote = [], "", 0, None
    for ch in recipe:
        if quote:
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            quote = ch
            continue
        if ch == "(":
            if depth == 0 and buf.strip():
                out.append(buf.strip().replace("_", " "))
            depth += 1
            buf = ""
            continue
        if ch == ")":
            depth = max(0, depth - 1)
            buf = ""
            continue
        if depth == 0:
            buf += ch
    return out

if len(ops) < 300:
    print("  BAD  only %d operations parsed out of the build" % len(ops)); sys.exit(1)
ok = True
for r in recipes["recipes"]:
    for key in ("id", "name", "group", "recipe", "why"):
        if not r.get(key):
            print("  BAD  recipe %r missing %s" % (r.get("id"), key)); ok = False
    for name in op_names(r["recipe"]):
        if name not in ops:
            print("  BAD  recipe %r uses operation %r, which is not in CyberChef "
                  "11.5.0 — it would load as an empty recipe" % (r["id"], name))
            ok = False
# CyberChef refuses a recipe whose parentheses do not balance outside quotes
# (Utils._validatePrettyRecipe in the shipped bundle). Reimplemented here
# because a recipe that fails it loads as an EMPTY recipe with no error the
# operator would notice — the quietest possible way for this feature to be
# decoration.
def validates(recipe):
    i = 0
    while i < len(recipe):
        j = recipe.find("(", i)
        if j == -1 or j == i:
            return False
        i = j + 1
        quoted = escaped = closed = False
        while i < len(recipe):
            ch = recipe[i]
            if quoted:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == "'":
                    quoted = False
            elif ch == "'":
                quoted = True
            elif ch == ")":
                closed = True
                i += 1
                break
            i += 1
        if not closed or quoted or escaped:
            return False
    return True


for r in recipes["recipes"]:
    if not validates(r["recipe"]):
        print("  BAD  recipe %r would be rejected by CyberChef's own "
              "validator and load as an empty recipe" % r["id"])
        ok = False

# The worked examples must actually work, or "fully configured" is decoration.
import gzip, zlib
checks = {
    "b64-gunzip": lambda s: gzip.decompress(base64.b64decode(s)),
    "magic":      lambda s: gzip.decompress(base64.b64decode(s)),
    "b64-inflate": lambda s: zlib.decompressobj(-15).decompress(base64.b64decode(s)),
    "ps-encodedcommand": lambda s: base64.b64decode(s).decode("utf-16-le"),
}
by_id = {r["id"]: r for r in recipes["recipes"]}
for rid, fn in checks.items():
    if rid not in by_id:
        print("  BAD  expected recipe %r is missing" % rid); ok = False; continue
    try:
        out = fn(by_id[rid]["input"])
        if not out:
            raise ValueError("empty")
    except Exception as exc:                                    # noqa: BLE001
        print("  BAD  recipe %r ships an example its own chain cannot decode: %s"
              % (rid, exc))
        ok = False
if ok:
    print("  ok   %d recipes, all operations present in the shipped build, "
          "worked examples decode" % len(recipes["recipes"]))
sys.exit(0 if ok else 1)
PY
then pass "recipes reference only operations CyberChef 11.5.0 actually has"
else fail "CyberChef recipes" "see output above"; fi

section "IPew provenance"
if grep -q 'CC BY-SA 4.0' "$WEB/pewpew/PROVENANCE.txt" && grep -q '76606906acf346b81b8d1671f70ad97c1b443172' "$WEB/pewpew/PROVENANCE.txt"; then
    pass "IPew pinned by commit with its CC BY-SA 4.0 licence recorded"
else fail "IPew provenance" "no pinned commit or no licence"; fi
if command -v sha256sum >/dev/null 2>&1; then
    PEWSHA="$(sha256sum "$WEB/pewpew/pew.mp3" | cut -d' ' -f1)"
else PEWSHA="$(shasum -a 256 "$WEB/pewpew/pew.mp3" | cut -d' ' -f1)"; fi
if grep -q "$PEWSHA" "$WEB/pewpew/PROVENANCE.txt"; then
    pass "vendored pew.mp3 matches the SHA-256 in its provenance"
else fail "pew.mp3 checksum" "on disk $PEWSHA is not recorded in PROVENANCE.txt"; fi

section "Map adapter: real bus fixtures, including scanwatch detail"
cat > "$TMP/bus.jsonl" <<'BUS'
{"ts": 1000.0, "iso": "x", "severity": "critical", "source": "firewall", "category": "scan", "message": "port scan from 8.8.4.4 — 42 ports in 9.6s", "id": "aa11", "detail": {"src_ip": "8.8.4.4", "distinct_ports": 42, "window_seconds": 9.6, "protocols": "tcp", "latest_dport": 445, "ports_seen": [22, 80, 445], "detector": "orionx-scanwatch", "evidence": "nftables drop log", "triggering_rule": "log prefix \"[ORIONX-DROP] \" drop  (inet orionx_firewall/input)", "scan_kind": "port scan"}}
{"ts": 1010.0, "iso": "x", "severity": "warning", "source": "firewall", "category": "scan", "message": "slow port scan from 192.168.4.77", "detail": {"src_ip": "192.168.4.77", "distinct_ports": 18, "protocols": "tcp/udp", "latest_dport": 22, "detector": "orionx-scanwatch", "scan_kind": "slow port scan"}}
{"ts": 1020.0, "iso": "x", "severity": "warning", "source": "suricata", "category": "ids", "message": "ET SCAN Potential SSH Scan", "detail": {"src": "100.100.5.9", "sid": 2001219, "dport": 22}}
{"ts": 1030.0, "iso": "x", "severity": "notice", "source": "zeek", "category": "alert", "message": "weird: bad_TCP_checksum", "detail": {"src_ip": "203.0.113.9"}}
{"ts": 1040.0, "iso": "x", "severity": "notice", "source": "postured", "category": "health", "message": "Suricata is running with no threat rules"}
{"ts": 1050.0, "iso": "x", "severity": "info", "source": "firewall", "category": "scan", "message": "drop", "detail": {"src_ip": "not-an-address", "distinct_ports": 3}}
{ this line is not json
BUS
if python3 - "$SRC" "$TMP/bus.jsonl" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import pewpew_feed as F
ok = True
def check(cond, label):
    global ok
    print(("  ok   " if cond else "  BAD  ") + label)
    ok = ok and bool(cond)

lines = open(sys.argv[2], encoding="utf-8").read().splitlines()
feed = F.build_feed(lines, now=1100.0, window=900.0)
by = {s["ip"]: s for s in feed["sources"]}

check(feed["counts"]["events_parsed"] == 6, "6 well-formed events parsed (%d)" % feed["counts"]["events_parsed"])
check(feed["counts"]["malformed_lines"] == 1, "the malformed line is counted, not crashed on")
check(feed["unattributed"] == 2,
      "the health event (no detail) and the event with an unparseable src_ip "
      "are both counted as unattributable rather than dropped (%d)"
      % feed["unattributed"])
check(set(by) == {"8.8.4.4", "192.168.4.77", "100.100.5.9", "203.0.113.9"},
      "four sources, and 'not-an-address' is rejected -> %s" % sorted(by))

s = by["8.8.4.4"]
check(s["distinct_ports"] == 42, "scanwatch detail.distinct_ports read (%s)" % s["distinct_ports"])
check(s["protocols"] == ["tcp"], "scanwatch detail.protocols read (%s)" % s["protocols"])
check("orionx-scanwatch" in s["detectors"], "scanwatch detail.detector read")
check("port scan" in s["kinds"], "scanwatch detail.scan_kind read")
check(s["max_severity"] == "critical", "severity carried through")
check(by["192.168.4.77"]["protocols"] == ["tcp", "udp"],
      "scanwatch's slash-joined protocols (\"tcp/udp\") split correctly -> %s"
      % by["192.168.4.77"]["protocols"])
check(by["100.100.5.9"]["events"] == 1, "suricata 'src' key is read as well as 'src_ip'")

check(by["8.8.4.4"]["scope"] == "public", "8.8.4.4 is public")
check(by["192.168.4.77"]["scope"] == "private", "192.168.4.77 is RFC1918 private")
check(by["100.100.5.9"]["scope"] == "cgnat", "100.100.5.9 is CGNAT, not private")
check(by["203.0.113.9"]["scope"] == "reserved",
      "203.0.113.9 is RFC5737 documentation space -> reserved, not 'private'")

check(feed["sources"][0]["ip"] == "8.8.4.4", "most severe source sorts first")
check(len(feed["tracers"]) == 4,
      "one tracer per ATTRIBUTABLE event, and none for the other two (%d)"
      % len(feed["tracers"]))
check(all(t["ts"] <= 1100.0 for t in feed["tracers"]), "no tracer from the future")

# A message string full of addresses must not become a source: only
# structured detail is trusted.
msgonly = ['{"ts": 1000.0, "severity": "warning", "source": "x", "category": "scan",'
           ' "message": "blocked 203.0.113.9 reaching 10.0.0.1"}']
check(F.build_feed(msgonly, now=1001.0)["counts"]["sources"] == 0,
      "addresses in a message string are NOT scraped into sources")

# Bounded, like ScanTracker: a spoofed flood must not grow the feed forever.
flood = ['{"ts": 1000.0, "severity": "info", "source": "f", "category": "scan",'
         ' "message": "d", "detail": {"src_ip": "10.%d.%d.%d"}}' % (i // 65536 % 250, i // 256 % 250, i % 250)
         for i in range(400)]
big = F.build_feed(flood, now=1001.0)
check(big["counts"]["sources"] == F.MAX_SOURCES,
      "source table is bounded at %d (%d)" % (F.MAX_SOURCES, big["counts"]["sources"]))
check(big["counts"]["sources_capped"] and big["counts"]["sources_dropped"] > 0,
      "the truncation is reported rather than silently showing a sample")

# Window: anything older than the look-back is excluded.
narrow = F.build_feed(lines, now=1100.0, window=90.0)
check(narrow["counts"]["sources"] == 3 and
      "8.8.4.4" not in {s["ip"] for s in narrow["sources"]},
      "a 90s look-back drops the 100s-old source and keeps the rest (%d left)"
      % narrow["counts"]["sources"])

# #126 (DEC-PHASE13-041): the Cockpit's DEFENSIVE ACTIONS > SOURCES is this
# feed over the Cockpit's own EventTail buffer; same fixture, same answer.
import os
sys.path.insert(0, os.path.join(os.path.dirname(sys.argv[1]), "cockpit"))
import cockpit_lib as L
tail = L.EventTail(sys.argv[2], backfill=200); tail.poll()
cock = L.attack_sources(tail.events, now=1100.0)
check(cock["rows"] == [{k: s[k] for k in L.SOURCE_FIELDS} for s in feed["sources"][:L.SOURCES_MAX]]
      and cock["total"] == feed["counts"]["sources"] and cock["window"] == feed["window_seconds"],
      "Cockpit SOURCES rows equal build_feed's sources for the same bus (%d of %d)" % (len(cock["rows"]), cock["total"]))
check(L._pewpew is F or L._pewpew.__file__ == F.__file__, "the Cockpit imports this very module, not a copy")
sys.exit(0 if ok else 1)
PY
then pass "adapter parses real bus fixtures including scanwatch detail"
else fail "adapter parsing" "see output above"; fi

# Drift invariant, by effect rather than by grep: build a detail blob with
# orionx-scanwatch's OWN build_detail(), push it through the bus format, and
# require the adapter to read every field back. A hand-written fixture cannot
# catch the case this is here for — scanwatch joins protocols with "/" and an
# adapter that split only on "," turned "tcp/udp" into one nonsense label
# (found exactly this way, 2026-10-03).
if python3 - "$SRC" "$REPO_ROOT/scripts/rain/orionx-scanwatch" <<'PY'
import json, sys
from importlib.machinery import SourceFileLoader

sys.path.insert(0, sys.argv[1])
import pewpew_feed as F
sw = SourceFileLoader("sw", sys.argv[2]).load_module()

ok = True
def check(cond, label):
    global ok
    print(("  ok   " if cond else "  BAD  ") + label)
    ok = ok and bool(cond)

tracker = sw.ScanTracker()
alerts = [a for a in (tracker.observe(1000.0 + i / 4.3, "8.8.4.4", 20 + i,
                                      "tcp" if i % 2 else "udp")
                      for i in range(60)) if a]
check(bool(alerts), "scanwatch produced an alert to derive a detail from")
detail = sw.build_detail(alerts[-1])
event = {"ts": 2000.0, "severity": alerts[-1]["severity"], "source": "firewall",
         "category": "scan", "message": sw.format_message(alerts[-1]),
         "detail": detail}
feed = F.build_feed([json.dumps(event)], now=2001.0)
check(feed["counts"]["sources"] == 1, "the adapter accepts scanwatch's own detail")
s = feed["sources"][0]
check(s["ip"] == detail["src_ip"], "src_ip round-trips")
check(s["distinct_ports"] == detail["distinct_ports"],
      "distinct_ports round-trips (%s)" % s["distinct_ports"])
check(sorted(s["protocols"]) == ["tcp", "udp"],
      "scanwatch's %r is read as %r, not one label"
      % (detail["protocols"], s["protocols"]))
check(detail["detector"] in s["detectors"], "detector round-trips")
check(detail["scan_kind"] in s["kinds"], "scan_kind round-trips")
# #128: the map lists the producer's detail.tool and never fingerprints itself.
check(s["tools"] == [] and "tool" not in detail,
      "a 20..79 sequential sweep names no tool, so the source lists none (no guess)")
feed2 = F.build_feed([json.dumps(dict(event, detail=dict(detail, tool="nmap", tool_conf="low")))], now=2001.0)
check(feed2["sources"][0]["tools"] == ["nmap"], "sources[*].tools aggregates detail.tool like detectors")
check(not any("nmap" in str(v).lower() for k, v in vars(F).items() if k.isupper() and isinstance(v, (str, tuple, list, dict))),
      "pewpew_feed carries no tool pattern of its own (one authority: tool_fingerprint)")
check(s["location"]["located"] is False,
      "and it is still unlocated, because nothing told the map where it is")
sys.exit(0 if ok else 1)
PY
then pass "scanwatch's own build_detail() feeds the map with nothing lost"
else fail "scanwatch -> map detail round-trip" "see output above"; fi

section "THE INVARIANT: an unlocatable address is never given a position"
cat > "$TMP/invariant.py" <<'PY'
"""Assert the no-invented-coordinates rule against a given pewpew_feed module.

Run as: invariant.py <dir containing pewpew_feed.py>
Exit 0 if the rule holds, 1 if it is violated. The mutation test below runs
this against a deliberately broken copy and requires exit 1.
"""
import json
import sys

sys.path.insert(0, sys.argv[1])
import pewpew_feed as F                                        # noqa: E402

COORD_KEYS = ("lat", "lon", "latitude", "longitude", "coords", "coordinates",
              "x", "y", "position", "centroid", "geo_point")
ok = True


def check(cond, label):
    global ok
    print(("    ok   " if cond else "    VIOLATION  ") + label)
    ok = ok and bool(cond)


def no_coords(blob, label):
    text = json.dumps(blob)
    loaded = json.loads(text)

    def walk(node, path):
        global ok
        if isinstance(node, dict):
            for k, v in node.items():
                if k.lower() in COORD_KEYS:
                    print("    VIOLATION  %s: coordinate key %r at %s = %r"
                          % (label, k, path, v))
                    ok = False
                walk(v, path + "." + k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, "%s[%d]" % (path, i))
    walk(loaded, "$")


# 1. No database at all.
for ip in ("8.8.4.4", "1.1.1.1", "2606:4700::1111"):
    loc = F.locate(ip, reader=None)
    check(loc["located"] is False, "%s with no database -> located False" % ip)
    check(loc.get("reason") == "no-geoip-database", "%s names why" % ip)
    check(bool(loc.get("remedy")), "%s names the remedy" % ip)
    no_coords(loc, "locate(%s, no db)" % ip)

# 2. Non-routable addresses are a complete answer, not a degraded one.
for ip, why in (("192.168.4.77", "address-is-private"),
                ("127.0.0.1", "address-is-loopback"),
                ("100.100.5.9", "address-is-cgnat"),
                ("203.0.113.9", "address-is-reserved")):
    loc = F.locate(ip, reader=None)
    check(loc["located"] is False and loc.get("reason") == why,
          "%s -> %s" % (ip, why))
    no_coords(loc, "locate(%s)" % ip)


class Reader:
    """A database that answers for one address and shrugs at the rest."""

    def __init__(self, known):
        self.known = known

    def country(self, ip):
        return self.known.get(ip)


# 3. The database answers: a label, and still no coordinates. Note the record
#    deliberately CONTAINS a lat/lon, as real MaxMind-format city records do.
rec = {"country": {"iso_code": "DE", "names": {"en": "Germany"}},
       "location": {"latitude": 51.2993, "longitude": 9.491}}
loc = F.locate("8.8.4.4", reader=Reader({"8.8.4.4": rec}))
check(loc["located"] is True, "a real answer sets located True")
check(loc.get("country") == "DE", "country code carried")
check(loc.get("country_name") == "Germany", "country name carried")
no_coords(loc, "locate(8.8.4.4, db with lat/lon in the record)")

# 4. The database answers "I do not know". That is unlocated, distinctly.
loc = F.locate("1.1.1.1", reader=Reader({}))
check(loc["located"] is False and loc.get("reason") == "not-in-geoip-database",
      "a database gap is distinguished from an absent database")
no_coords(loc, "locate(gap)")


class Broken:
    def country(self, ip):
        raise RuntimeError("truncated mmdb")


loc = F.locate("1.1.1.1", reader=Broken())
check(loc["located"] is False and loc.get("reason") == "geoip-lookup-failed",
      "a corrupt database reports failure rather than looking unlocated")
no_coords(loc, "locate(corrupt db)")

# 5. The whole feed, end to end, with and without a database.
lines = ['{"ts": 1000.0, "severity": "warning", "source": "firewall",'
         ' "category": "scan", "message": "scan",'
         ' "detail": {"src_ip": "%s", "distinct_ports": 9}}' % ip
         for ip in ("8.8.4.4", "1.1.1.1", "192.168.4.77")]
feed = F.build_feed(lines, now=1001.0)
no_coords(feed, "whole feed, no database")
check(feed["counts"]["located"] == 0 and feed["counts"]["unlocated"] == 3,
      "feed counts 0 located / 3 unlocated with no database")
check(all(s["location"]["located"] is False for s in feed["sources"]),
      "every source is explicitly marked unlocated")

feed = F.build_feed(lines, now=1001.0, reader=Reader({"8.8.4.4": rec}))
no_coords(feed, "whole feed, partial database")
check(feed["counts"]["located"] == 1 and feed["counts"]["unlocated"] == 2,
      "feed counts 1 located / 2 unlocated with a partial database")
for s in feed["sources"]:
    if not s["location"]["located"]:
        check(bool(s["location"].get("reason")),
              "%s carries a reason for being unlocated" % s["ip"])

sys.exit(0 if ok else 1)
PY
if python3 "$TMP/invariant.py" "$SRC"; then
    pass "no address is ever given a coordinate it was not told"
else
    fail "no-invented-coordinates invariant" "see violations above"
fi

section "Mutation: break the rule deliberately and the suite must go red"
mutate() {   # <label> <sed expression>
    local label="$1" expr="$2" dir="$TMP/mut"
    rm -rf "$dir"; mkdir -p "$dir"
    sed "$expr" "$SRC/pewpew_feed.py" > "$dir/pewpew_feed.py"
    if cmp -s "$dir/pewpew_feed.py" "$SRC/pewpew_feed.py"; then
        fail "mutation applied: $label" "sed changed nothing — the mutation test is vacuous"
        return
    fi
    if python3 "$TMP/invariant.py" "$dir" >"$TMP/mut.log" 2>&1; then
        fail "mutation caught: $label" "the invariant check PASSED on broken code"
    else
        pass "mutation caught: $label"
    fi
}
# M1: the unlocated shape itself starts carrying coordinates.
mutate "_unlocated() returns located=true with 0,0" \
       's/"located": False, "reason": reason/"located": True, "lat": 0.0, "lon": 0.0, "reason": reason/'
# M2: a "harmless" fallback when no database is installed.
mutate "locate() invents a position when no database is installed" \
       's/return _unlocated("no-geoip-database")/return {"located": True, "country": "XX", "latitude": 0.0, "longitude": 0.0}/'
# M3: the classic one — the database shrugs, so the code uses a centroid.
mutate "locate() falls back to a country centroid on a database gap" \
       's/return _unlocated("not-in-geoip-database")/return {"located": True, "country": "XX", "coordinates": [0.0, 0.0]}/'
# M4: private addresses are quietly treated as geolocatable.
mutate "a corrupt database is reported as a position instead of a failure" \
       's/return _unlocated("geoip-lookup-failed")/return {"located": True, "country": "XX", "lat": 1.0, "lon": 1.0}/'
if python3 "$TMP/invariant.py" "$SRC" >/dev/null 2>&1; then
    pass "the unmutated adapter still passes (the mutations were the only break)"
else
    fail "unmutated adapter" "something above left the source modified"
fi

section "Server honesty: it fails closed, and every refusal names a remedy"
cat > "$TMP/honesty.py" <<'PY'
import json
import sys

sys.path.insert(0, sys.argv[1])
import osint_server as S                                       # noqa: E402

ok = True


def check(cond, label):
    global ok
    print(("    ok   " if cond else "    BAD  ") + label)
    ok = ok and bool(cond)


ROUTE4 = ("Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\n"
          "eth0\t00000000\t0104A8C0\t0003\t0\t0\t100\t00000000\n"
          "eth0\t0004A8C0\t00000000\t0001\t0\t0\t100\t00FFFFFF\n")
NOROUTE4 = ("Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\n"
            "eth0\t0004A8C0\t00000000\t0001\t0\t0\t100\t00FFFFFF\n")

r = S.read_default_route(ROUTE4)
check(r["default_route"] is True and r["interface"] == "eth0",
      "a default route in /proc/net/route is found (%s)" % r)
check(S.read_default_route(NOROUTE4)["default_route"] is False,
      "no default route is reported as none")
check(S.read_default_route("")["default_route"] is False,
      "an empty /proc/net/route is not read as 'connected'")
check("online" not in json.dumps(r),
      "the key is default_route, not 'online' — a route is not reachability")

for text, why in ((None, "missing"), ("", "empty"), ("{garbage", "corrupt"),
                  ('{"tier": "9"}', "unknown tier"), ('{}', "no tier")):
    p = S.read_posture(text)
    check(p["known"] is False and p["outbound_allowed"] is False,
          "%s posture -> unknown, outbound refused (fail closed)" % why)
    check(bool(p["reason"]), "%s posture names why" % why)

p0 = S.read_posture('{"tier": "0", "label": "Tier 0 \\u00b7 Passive"}')
check(p0["known"] and p0["tier"] == "0" and p0["outbound_allowed"] is True,
      "Tier 0 allows outbound")
p1 = S.read_posture('{"tier": "1", "label": "Tier 1"}')
check(p1["outbound_allowed"] is True, "Tier 1 allows outbound")
p2 = S.read_posture('{"tier": "2", "label": "Tier 2 \\u00b7 Deception"}')
check(p2["known"] and p2["outbound_allowed"] is False,
      "Tier 2 (Deception) refuses outbound — decoys are live on a hostile network")

up = {"default_route": True, "interface": "eth0"}
down = {"default_route": False, "interface": None}

v = S.outbound_verdict(p0, up)
check(v["allowed"] is True and v["state"] == "ok", "Tier 0 + route -> links live")
check("not proof" in v["detail"],
      "even the happy path refuses to claim the internet is reachable")

for posture, route, state in ((p2, up, "shields-up"),
                              (p0, down, "no-route"),
                              (S.read_posture(None), up, "posture-unknown"),
                              (S.read_posture(None), down, "posture-unknown")):
    v = S.outbound_verdict(posture, route)
    check(v["allowed"] is False and v["state"] == state,
          "%s -> refused (%s)" % (state, v["state"]))
    # Rule 8: what is not working, the consequence, and the exact remedy.
    check(bool(v["headline"]) and bool(v["detail"]) and bool(v["remedy"]),
          "%s refusal names headline, consequence and remedy" % state)

from pathlib import Path                                        # noqa: E402
g = S.geoip_state(Path("/nonexistent/country.mmdb"), Path("/nonexistent/asn.mmdb"))
check(g["available"] is False, "absent GeoIP reports unavailable")
check(bool(g["reason"]) and bool(g["remedy"]), "absent GeoIP names why and the fix")
check("CC BY 4.0" in g["license"], "the DB-IP attribution requirement is carried in the status")
sys.exit(0 if ok else 1)
PY
if python3 "$TMP/honesty.py" "$SRC"; then
    pass "posture/route/outbound logic fails closed and always names a remedy"
else
    fail "server honesty" "see output above"
fi

rm -rf "$TMP/mut2"; mkdir -p "$TMP/mut2"
cp "$SRC/pewpew_feed.py" "$TMP/mut2/"
sed 's/return {"allowed": False, "state": "posture-unknown",/return {"allowed": True, "state": "posture-unknown",/' \
    "$SRC/osint_server.py" > "$TMP/mut2/osint_server.py"
if cmp -s "$TMP/mut2/osint_server.py" "$SRC/osint_server.py"; then
    fail "mutation applied: unknown posture fails open" "sed changed nothing"
elif python3 "$TMP/honesty.py" "$TMP/mut2" >/dev/null 2>&1; then
    fail "mutation caught: unknown posture fails open" "the honesty check PASSED on broken code"
else
    pass "mutation caught: unknown posture would fail OPEN and enable off-deck links"
fi

section "End to end: the server actually serves all three pages"
cat > "$TMP/posture.json" <<'PJ'
{"tier": "0", "label": "Tier 0 · Passive", "ids_expected": false}
PJ
# The adapter fixture above uses fixed timestamps on purpose (a pure function
# deserves a deterministic input). The server reads the real clock, so the
# HTTP fixture is the same events rebased onto now.
python3 - "$TMP/bus.jsonl" "$TMP/live-bus.jsonl" <<'REBASE'
import json, sys, time
now = time.time()
src = [json.loads(ln) for ln in open(sys.argv[1], encoding="utf-8")
       if ln.strip().startswith("{") and "not json" not in ln]
base = max(e["ts"] for e in src)
with open(sys.argv[2], "w", encoding="utf-8") as out:
    for e in src:
        # Gaps scaled x10 so the narrow-window check below has room:
        # orionx-osint clamps the look-back to a 60s minimum on purpose.
        e["ts"] = now - (base - e["ts"]) * 10.0 - 5.0
        out.write(json.dumps(e) + "\n")
    out.write("{ this line is not json\n")
REBASE

# #93: the network picture's Zeek fixtures, rebased onto now the same way, so
# the served counts can be asserted (the engine filters to the window).
mkdir -p "$TMP/zeek"
python3 - "$REPO_ROOT/tests/fixtures/zeek/network_picture" "$TMP/zeek" <<'REBASE'
import sys, time
from pathlib import Path
src, dst = Path(sys.argv[1]), Path(sys.argv[2])
now = time.time()
BASE = 1790658600.0          # the fixtures' "now" (tests/fixtures/zeek/network_picture/README.md)
for log in src.glob("*.log"):
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line:
            out.append(line); continue
        ts, _, rest = line.partition("\t")
        out.append("%.6f\t%s" % (now - (BASE - float(ts)), rest))
    (dst / log.name).write_text("\n".join(out) + "\n", encoding="utf-8")
REBASE
E2E_PORT=$(( 8900 + ($$ % 90) ))
# #95: the Workbench shows the consent heald reads; one class set, the rest absent.
printf '{"block_ip": "confirm"}\n' > "$TMP/autonomy.json"
# #200: status.optional is orionx-optional's own answer (fixture catalogue), and
# "Manage in Cockpit" only launches the Cockpit (a stub that records its argv).
mkdir -p "$TMP/optroot" "$TMP/obin"
cp "$WEB/links.json" "$TMP/optroot/links.json"
printf '#!/bin/sh\necho "$*" >> "%s/cockpit-args"\n' "$TMP" > "$TMP/obin/orionx-cockpit"; chmod +x "$TMP/obin/orionx-cockpit"
(
  PATH="$TMP/obin:$PATH" ORIONX_OPTIONAL_ROOT="$TMP/optroot" \
  ORIONX_AUTONOMY_FILE="$TMP/autonomy.json" ORIONX_WARMUP_WANTS="$TMP/no-such-wants" \
  ORIONX_EVENT_LOG="$TMP/live-bus.jsonl" \
  ORIONX_POSTURE_STATUS="$TMP/posture.json" \
  ORIONX_ZEEK_LOG_DIR="$TMP/zeek" ORIONX_OUI_PATH="$REPO_ROOT/tests/fixtures/oui/oui.txt" \
  ORIONX_PROC_ROUTE="/dev/null" ORIONX_PROC_ROUTE6="/dev/null" \
  python3 "$SRC/osint_server.py" --root "$WEB" --port "$E2E_PORT" \
          --no-browser >"$TMP/srv.log" 2>&1
) &
E2E_PID=$!
for _ in $(seq 1 40); do grep -q "serving" "$TMP/srv.log" 2>/dev/null && break; sleep 0.25; done
E2E_URL="$(sed -n 's|.*at \(http://127.0.0.1:[0-9]*\)/.*|\1|p' "$TMP/srv.log" | head -1)"
if [[ -n "$E2E_URL" ]]; then pass "server bound loopback at $E2E_URL"
else fail "server bound" "$(head -5 "$TMP/srv.log")"; fi
if grep -q "loopback only" "$TMP/srv.log"; then pass "server states it is loopback-only"
else fail "loopback-only statement"; fi

if [[ -n "$E2E_URL" ]] && python3 - "$E2E_URL" <<'PY'
import json, sys, urllib.error, urllib.request
base = sys.argv[1]
ok = True
def check(cond, label):
    global ok
    print(("    ok   " if cond else "    BAD  ") + label)
    ok = ok and bool(cond)

def get(path):
    with urllib.request.urlopen(base + path, timeout=10) as r:
        return r.status, r.headers.get("Content-Type", ""), r.read()

for path, needle in (("/", b"Workbench"),
                     ("/app.js", b"DEC-PHASE12-043"),
                     ("/links.json", b"bellingcat"),
                     ("/recipes.json", b"Defang"),
                     ("/cyberchef/", b"CyberChef"),
                     ("/cyberchef/assets/main.js", b"module"),
                     ("/pewpew/", b"Attack Map"),
                     ("/pewpew/map.js", b"SCOPE_SECTORS"),
                     ("/pewpew/pew.mp3", b"")):
    try:
        status, ctype, body = get(path)
    except Exception as exc:                                   # noqa: BLE001
        check(False, "%s -> %s" % (path, exc)); continue
    check(status == 200 and (not needle or needle.lower() in body.lower()),
          "%s -> 200, %d bytes" % (path, len(body)))

status, ctype, body = get("/api/status.json")
st = json.loads(body)
check(status == 200 and ctype.startswith("application/json"), "/api/status.json is JSON")
check(st["posture"]["tier"] == "0" and st["posture"]["known"] is True,
      "status reports the posture it was given")
check(st["route"]["default_route"] is False,
      "an empty /proc/net/route yields default_route false")
check(st["outbound"]["allowed"] is False and st["outbound"]["state"] == "no-route",
      "with no route the server refuses to enable off-deck links")
check(bool(st["outbound"]["remedy"]), "the refusal carries a remedy")
check("deck" in st and "hostname" in st["deck"] and "cpu_pct" in st["deck"] and "interfaces" in st["deck"],
      "status carries deck vitals from the shared module (DEC-PHASE12-049)")
_ls, _lc, _lb = get("/links.json")
links = json.loads(_lb)
_ids = [i["id"] for i in links["installable"]]
check(all(k in _ids for k in ("piper-voice", "element")) and "gomuks" not in _ids, "every optional installer is offered; gomuks is not (DEC-PHASE13-124)")
check(all(("probe" in i) for i in links["installable"]), "every optional entry declares its installed-probe")
check(all(i["probe"] for i in links["installable"] if i["id"] != "geoip"), "every probe is non-empty except geoip (answered by the server's own state)")
_opt = st.get("optional") or {}
check("error" not in _opt and [t["id"] for t in _opt.get("tools", [])] == _ids,
      "status.optional is orionx-optional's answer for exactly the offered tools (DEC-PHASE13-061) %s" % _opt.get("error", ""))
check(len(_opt.get("groups", [])) == 4 and all(t["state"] and t["group"] for t in _opt.get("tools", [])),
      "every tool has a state and one of the four groups")
eng = st.get("engine") or {}
_cls = {c["id"]: c for c in (eng.get("autonomy") or {}).get("classes", [])}
check(list(_cls) == ["block_ip", "kill_process", "quarantine_file", "isolate_node", "rotate_mesh_keys",
                     "revoke_matrix_session"], "status.engine lists every playbook class, registry order (#95)")
check(_cls.get("block_ip", {}).get("level") == "confirm" and _cls["block_ip"]["set"] is True,
      "a class in autonomy.json shows the level heald reads")
check(all(c["level"] == "off" and c["set"] is False for k, c in _cls.items() if k != "block_ip"),
      "an absent class shows off (not set), as heald treats it")
check(eng.get("autonomy", {}).get("command") == "orionx-heal autonomy <class> <level>",
      "the change is a command for the terminal; the page has no write path")
check(eng.get("warmup", {}).get("enabled_at_boot") is False and eng["warmup"]["now"] == "nebula warmup",
      "Nebula warm-up: on demand, with the command (#95)")

status, ctype, body = get("/api/pewpew.json?window=900")
feed = json.loads(body)
check(feed["bus_readable"] is True, "the fixture bus is read over HTTP")
check(feed["counts"]["sources"] == 4, "4 sources served (%d)" % feed["counts"]["sources"])
raw = body.decode("utf-8")
for key in ('"lat"', '"lon"', '"latitude"', '"longitude"', '"coordinates"'):
    check(key not in raw, "served feed contains no %s key" % key)
check('"located": false' in raw.replace(", ", ", ") or '"located":false' in raw,
      "served feed marks sources unlocated explicitly")

status, _, body = get("/api/pewpew.json?window=300")
narrow = json.loads(body)
check(narrow["counts"]["sources"] == 1,
      "the window query parameter is honoured: 300s leaves %d of the 4 sources"
      % narrow["counts"]["sources"])
status, _, body = get("/api/pewpew.json?window=1")
check(json.loads(body)["window_seconds"] == 60.0,
      "an absurd window is clamped, not obeyed")

# #93 / DEC-PHASE13-046: Vantage (#232) and its API over loopback; its Activity
# part is the Attack Map, embedded from /pewpew/?embed=1, which still serves.
for path, needle in (("/network/", b"Vantage</h1>"), ("/network/", b'src="/pewpew/?embed=1"'),
                     ("/pewpew/?embed=1", b"Vantage overview"), ("/network/network.js", b"api/network.json")):
    status, ctype, body = get(path)
    check(status == 200 and needle in body, "%s -> 200, %d bytes" % (path, len(body)))
status, ctype, body = get("/api/network.json?window=900")
pic = json.loads(body)
check(status == 200 and ctype.startswith("application/json") and pic["decision"] == "DEC-PHASE13-046",
      "/api/network.json is JSON from network_picture (DEC-PHASE13-046)")
check(pic["label"] == "observed by this deck" and pic["summary"]["headline"].endswith("observed by this deck"),
      "every served count carries the label (%r)" % pic["summary"]["headline"])
check(pic["zeek"]["state"] == "ok" and pic["split"]["available"] is True,
      "the rebased Zeek fixtures are discovered via ORIONX_ZEEK_LOG_DIR and the split is available")
S = pic["sightings"]
check(all(S[k]["state"] == "present" for k in ("wpad", "netbios", "llmnr", "mdns", "ldap", "dhcp", "ssdp")),
      "every sighting class is served present from the fixtures (%s)" % {k: S[k]["state"] for k in S})
check(pic["degraded"] == [], "nothing degraded with all four logs present")
raw = body.decode("utf-8")
for key in ('"lat"', '"lon"', '"latitude"', '"longitude"', '"coordinates"', '"country"'):
    check(key not in raw, "served picture contains no %s key" % key)
status, _, body = get("/api/network.json?window=1")
check(json.loads(body)["window_seconds"] == 60.0, "the picture's window is clamped too")
# #94: the active entries are served idle; the outbound POST at "no route" is the
# refusal (no packet can leave this test: /proc/net/route is /dev/null).
check([a["id"] for a in pic["active"]] == ["gateway", "outbound"] and all(a["state"] == "idle" for a in pic["active"]),
      "/api/network.json serves both #94 entries idle (nothing ran on GET)")
def post(path, headers=None):
    req = urllib.request.Request(base + path, data=b"", method="POST", headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())
st_, j = post("/api/network/outbound", {"X-Orionx-Operator": "1"})
check(st_ == 200 and j["state"] == "refused" and j["refusal"]["state"] == "no-route" and j["refusal"]["remedy"],
      "POST /api/network/outbound with no default route -> refusal with a remedy, nothing sent")
st_, j = post("/api/network/outbound")
check(st_ == 403 and j["error"] == "not-operator-initiated", "a POST without the button's header is 403")
st_, j = post("/api/status.json", {"X-Orionx-Operator": "1"})
check(st_ == 405, "no other route accepts POST")
def post_json(path, payload, headers):
    req = urllib.request.Request(base + path, data=json.dumps(payload).encode(), method="POST",
                                 headers=dict(headers, **{"Content-Type": "application/json"}))
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())
st_, j = post_json("/api/optional/open", {"id": "zeek"}, {})
check(st_ == 403 and j["error"] == "not-operator-initiated", "#200: opening the Cockpit needs the button's header")
st_, j = post_json("/api/optional/open", {"id": "../../bin/sh"}, {"X-Orionx-Operator": "1"})
check(st_ == 400 and j["error"] == "unknown-tool", "#200: an id outside the catalogue is refused")
st_, j = post_json("/api/optional/open", {"id": "zeek"}, {"X-Orionx-Operator": "1"})
check(st_ == 200 and j == {"ok": True, "opened": "zeek"}, "#200: Manage in Cockpit opens the Cockpit on that tool")
st_, j = post_json("/api/cockpit/settings", {}, {})
check(st_ == 403, "#201: opening the Cockpit's Settings needs the button's header too")
st_, j = post_json("/api/cockpit/settings", {}, {"X-Orionx-Operator": "1"})
check(st_ == 200 and j == {"ok": True, "opened": "settings"}, "#201: Change in Cockpit opens the Settings drawer")
sys.exit(0 if ok else 1)
PY
then pass "all three pages, both APIs and the vendored assets serve over loopback"
else fail "end-to-end serve" "see output above"; fi
kill "$E2E_PID" 2>/dev/null; wait "$E2E_PID" 2>/dev/null

section "Wiring: menu, desktop launcher, hook, package list"
APPS="$CH/usr/share/applications"
for d in orionx-osint orionx-cyberchef orionx-attack-map; do
    f="$APPS/$d.desktop"
    if [[ -f "$f" ]] && grep -q '^Categories=X-Orion;$' "$f"; then
        pass "$d.desktop is in the Orion menu group (Categories=X-Orion;)"
    else fail "$d.desktop Categories" "missing or not X-Orion"; fi
    if grep -q '^Exec=/usr/bin/orionx-osint' "$f" 2>/dev/null; then
        pass "$d.desktop launches the shipped entrypoint"
    else fail "$d.desktop Exec" "does not launch /usr/bin/orionx-osint"; fi
done
if grep -q -- '--page cyberchef' "$APPS/orionx-cyberchef.desktop" && \
   grep -q -- '--page pewpew' "$APPS/orionx-attack-map.desktop"; then
    pass "the CyberChef and map entries open their own page directly"
else fail "page-specific .desktop Exec flags"; fi
if grep -q 'etc/skel/Desktop' "$HOOK" && grep -q 'chmod 0755 "\$SKEL' "$HOOK"; then
    pass "0710 derives an executable desktop launcher into /etc/skel/Desktop"
else fail "desktop launcher" "0710 does not derive /etc/skel/Desktop/orionx-osint.desktop"; fi
if [[ -e "$CH/etc/skel/Desktop/orionx-osint.desktop" ]]; then
    fail "desktop launcher is derived, not duplicated" \
         "a second copy is checked in; it will drift from the menu entry"
else
    pass "desktop launcher is derived at build time, not a checked-in duplicate"
fi
if grep -qE 'ln -sf.*/usr/bin/' "$HOOK"; then
    fail "single authority: 0710 does not create /usr/bin symlinks" \
         "0700-orionx-setup owns PATH symlinks"
else
    pass "single authority: 0710 creates no /usr/bin symlink (0700 owns those)"
fi
if printf '%s\n%s\n%s\n' 0700-orionx-setup.hook.chroot 0710-osint-surface.hook.chroot 0800-orionx-branding.hook.chroot | sort -c 2>/dev/null; then
    pass "0710 sorts after 0700 and before 0800"
else fail "hook ordering"; fi
if grep -qx 'python3-maxminddb' "$REPO_ROOT/iso/config/package-lists/orionx.list.chroot"; then
    pass "python3-maxminddb (the reader) is on the image; the database is not"
else fail "python3-maxminddb in the package list"; fi

section "No drift between the authorities"
if python3 - "$REPO_ROOT" <<'PY'
import json, os, re, sys
root = sys.argv[1]
sys.path.insert(0, os.path.join(root, "scripts/osint"))
sys.path.insert(0, os.path.join(root, "scripts/rain"))
import pewpew_feed as F                                        # noqa: E402
import rain_lib                                                # noqa: E402
web = os.path.join(root, "iso/config/includes.chroot/opt/orionx/osint")
inst = open(os.path.join(root, "iso/config/includes.chroot/opt/orionx/optional/install-geoip.sh"),
            encoding="utf-8").read()
prov = open(os.path.join(web, "cyberchef/PROVENANCE.txt"), encoding="utf-8").read()
recipes = json.load(open(os.path.join(web, "recipes.json"), encoding="utf-8"))
links = json.load(open(os.path.join(web, "links.json"), encoding="utf-8"))
geotxt = open(os.path.join(web, "GEOIP.txt"), encoding="utf-8").read()
ok = True
def check(cond, label):
    global ok
    print(("  ok   " if cond else "  BAD  ") + label)
    ok = ok and bool(cond)

check(F.EVENT_LOG == str(rain_lib.EVENT_LOG),
      "the map reads the same bus rain_lib declares (%s)" % F.EVENT_LOG)
check(F.SEVERITIES == rain_lib.SEVERITIES,
      "severity vocabulary matches rain_lib exactly")
check(os.path.dirname(F.GEOIP_COUNTRY_DB) in inst,
      "install-geoip.sh writes where the adapter looks (%s)" % F.GEOIP_DIR)
check(os.path.basename(F.GEOIP_COUNTRY_DB) in inst,
      "the country database filename matches")
check(os.path.basename(F.GEOIP_ASN_DB) in inst, "the ASN database filename matches")
check(F.GEOIP_REMEDY.split()[-1] in inst or "install-geoip.sh" in F.GEOIP_REMEDY,
      "the remedy string names the installer that exists")
check(F.GEOIP_REMEDY in geotxt, "GEOIP.txt quotes the same remedy command")
geo_entry = [i for i in links["installable"] if i["id"] == "geoip"]
check(bool(geo_entry) and geo_entry[0]["command"] == F.GEOIP_REMEDY,
      "links.json offers the same command the adapter tells people to run")
m = re.search(r"Release:\s+v([0-9.]+)", prov)
check(bool(m) and recipes["cyberchef_version"] == m.group(1),
      "recipes.json and PROVENANCE agree on the CyberChef version")
app = open(os.path.join(web, "app.js"), encoding="utf-8").read()
check(("CyberChef " + recipes["cyberchef_version"]) in app,
      "the launcher footer states the version that is actually vendored")
cc = [i for i in links["local"] if i["id"] == "cyberchef"]
check(bool(cc) and recipes["cyberchef_version"] in cc[0]["name"],
      "links.json names the vendored CyberChef version")
check("CC BY 4.0" in inst and "db-ip.com" in inst,
      "the installer carries the DB-IP attribution the licence requires")
check("creativecommons.org/licenses/by/4.0" in inst or "CC BY 4.0" in inst,
      "CC BY 4.0 is named in the installer")
sys.exit(0 if ok else 1)
PY
then pass "no drift between adapter, installer, catalogue, provenance and rain_lib"
else fail "drift between authorities" "see output above"; fi

section "Lint"
if command -v ruff >/dev/null 2>&1; then
    if ruff check --select E4,E7,E9,F --no-cache "$SRC" "$CH/usr/bin/orionx-osint" >"$TMP/ruff.log" 2>&1; then
        pass "ruff check --select E4,E7,E9,F clean"
    else fail "ruff check" "$(head -5 "$TMP/ruff.log")"; fi
else
    pass "ruff not installed on this host (skipped)"
fi
for f in "$HOOK" "$CH/opt/orionx/optional/install-geoip.sh" "${BASH_SOURCE[0]}"; do
    if bash -n "$f" 2>"$TMP/bashn.log"; then pass "bash -n: $(basename "$f")"
    else fail "bash -n: $(basename "$f")" "$(head -3 "$TMP/bashn.log")"; fi
done
if command -v shellcheck >/dev/null 2>&1; then
    if shellcheck -S warning "$HOOK" "$CH/opt/orionx/optional/install-geoip.sh" "${BASH_SOURCE[0]}" >"$TMP/sc.log" 2>&1; then
        pass "shellcheck -S warning clean"
    else fail "shellcheck -S warning" "$(head -8 "$TMP/sc.log")"; fi
else
    pass "shellcheck not installed on this host (skipped)"
fi
if python3 -c "import ast,sys; [ast.parse(open(p,encoding='utf-8').read()) for p in sys.argv[1:]]" \
     "$SRC/pewpew_feed.py" "$SRC/osint_server.py" "$CH/usr/bin/orionx-osint"; then
    pass "python sources parse"
else fail "python sources parse"; fi

# DEC-PHASE13-061 (#200): the mirror caches the helper's answer, reports its
# failures, and the open route launches only the Cockpit, only for catalogue ids.
if python3 - "$SRC" <<'PY'
import json, sys
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1]); import osint_server as O
def ck(c, m):
    print(("  ok   " if c else "  FAIL ") + m)
    if not c: raise SystemExit(1)
calls = []
def run(argv, **k):
    calls.append(argv)
    return SimpleNamespace(returncode=0, stdout=json.dumps({"groups": [], "tools": [{"id": "zeek"}]}), stderr="")
clock = [1000.0]
O._OPT_CACHE.update(at=0.0, data=None)
a = O.optional_status(run=run, now=lambda: clock[0])
b = O.optional_status(run=run, now=lambda: clock[0] + 5)
ck(a == b and len(calls) == 1 and calls[0][-2:] == ["status", "--json"], "one helper call per 15 s, cached between")
clock[0] += 20
O.optional_status(run=run, now=lambda: clock[0])
ck(len(calls) == 2, "after 15 s it asks again")
O._OPT_CACHE.update(at=0.0, data=None)
bad = O.optional_status(run=lambda argv, **k: SimpleNamespace(returncode=2, stdout="", stderr="catalogue invalid"),
                        now=lambda: 0.0)
ck("exited 2: catalogue invalid" in bad["error"], "a failing helper is reported, not hidden")
O._OPT_CACHE.update(at=0.0, data=None)
spawned = []
O.shutil.which = lambda n: "/usr/bin/" + n
code, body = O.open_cockpit("zeek", ["zeek", "geoip"], popen=lambda argv, **k: spawned.append((argv, k)))
ck(code == 200 and spawned[0][0] == ["/usr/bin/orionx-cockpit", "--tab", "tools", "--focus", "zeek"]
   and spawned[0][1].get("start_new_session"), "opens the Cockpit on the tool, detached")
code, body = O.open_cockpit("rm -rf /", ["zeek"], popen=lambda argv, **k: spawned.append(argv))
ck(code == 400 and len(spawned) == 1, "an id outside the catalogue launches nothing")
O.shutil.which = lambda n: None
ck(O.open_cockpit("zeek", ["zeek"])[0] == 503, "no orionx-cockpit -> 503 with the reason")
PY
then pass "optional mirror and open route (DEC-PHASE13-061)"; else fail "optional mirror" "see output above"; fi

section "#94: both POST endpoints end to end against fakes, every blocked tier refused"
# DEC-PHASE13-047. In-process server; gateway_probes' transmitters replaced by
# tests/fixtures/gateway/fakes.py, the posture and route read from real files
# through the real current_outbound() -> outbound_verdict() path.
if PYTHONDONTWRITEBYTECODE=1 python3 - "$SRC" "$WEB" "$REPO_ROOT/scripts/awareness" "$REPO_ROOT/tests/fixtures/gateway" "$TMP" <<'PY'
import sys, json, threading, http.client
from pathlib import Path
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[3]); sys.path.insert(0, sys.argv[4])
import osint_server as S, gateway_probes as GP, fakes
def ck(c, m):
    print(("  ok   " if c else "  FAIL ") + m)
    if not c: raise SystemExit(1)
tmp = Path(sys.argv[5])
route = tmp / "route94"; posture = tmp / "posture94.json"
route.write_text("Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\nwlan0\t00000000\t0104A8C0\t0003\t0\t0\t600\t00000000\n")
S.PROC_ROUTE, S.PROC_ROUTE6, S.POSTURE_STATUS = route, tmp / "none6", posture
log = fakes.install(GP)
S.WEB_ROOT = Path(sys.argv[2])
httpd, port = S.bind(Path(sys.argv[2]), 18100 + (id(log) % 500))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
def post(path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.request("POST", path, body=b"", headers={"Host": "127.0.0.1:%d" % port, "X-Orionx-Operator": "1",
                                               "Origin": "http://127.0.0.1:%d" % port})
    r = c.getresponse(); b = r.read(); c.close()
    return r.status, json.loads(b)

posture.write_text('{"tier": "0", "label": "Tier 0 · Passive"}')
st, g = post("/api/network/gateway")
ck(st == 200 and g["id"] == "gateway" and g["state"] == "done", f"Tier 0: POST /api/network/gateway -> done ({st})")
ck(g["result"]["device"]["manufacturer"] == "NETGEAR" and g["result"]["wan"]["external_ip"] == "100.72.14.9"
   and g["result"]["wan"]["claim_label"] == "reported by the gateway, not measured", "identity + WAN served, labelled as the gateway's claims")
del log[:]
st, o = post("/api/network/outbound")
ck(st == 200 and o["state"] == "done" and o["result"]["label"] == "probe, posture-gated", f"Tier 0 + route: POST /api/network/outbound runs ({o['state']})")
ck(o["result"]["dns"]["verdict"].startswith("no filtering") and o["result"]["captive"]["verdict"].startswith("none seen")
   and "possible blocking: 8080" in o["result"]["ports"]["verdict"], f"fake upstream verdicts served ({o['result']['ports']['verdict']})")
ck({x[0] for x in log} == {"dns-system", "dns-direct", "captive", "tcp"}, "all three probes went through the (fake) transmitters")

for tier in S.OUTBOUND_BLOCKED_TIERS:
    label = "Tier %s · Deception" % tier
    posture.write_text(json.dumps({"tier": tier, "label": label}))
    del log[:]
    st, r = post("/api/network/outbound")
    ck(st == 200 and r["state"] == "refused" and label in r["refusal"]["headline"] and r["refusal"]["remedy"] == S.POSTURE_REMEDY,
       f"tier {tier}: POST /api/network/outbound -> GODSEYE-style refusal naming {label!r}")
    ck(log == [], f"tier {tier}: no outbound transmitter called")
    st, g = post("/api/network/gateway")
    ck(st == 200 and g["state"] == "done" and label in g["result"].get("caution", ""),
       f"tier {tier}: the local gateway check still runs and says it transmitted at {label!r}")
posture.write_text("{garbage")
del log[:]
st, r = post("/api/network/outbound")
ck(r["state"] == "refused" and r["refusal"]["state"] == "posture-unknown" and log == [], "corrupt posture file -> refused, fail closed, nothing sent")
httpd.shutdown(); httpd.server_close()
PY
then pass "#94 POST endpoints: gateway claims served, outbound runs at Tier 0, refused on every blocked tier and on unknown posture"
else fail "#94 POST endpoints" "see output above"; fi

section "QA round 1: Host/Origin allowlist, cheap static serving, one server per operator"
# security F3 (DEC-PHASE12-086), python P2-2, UX-25 (DEC-PHASE12-087). Executes the real server.
if PYTHONDONTWRITEBYTECODE=1 python3 - "$SRC" "$WEB" <<'PY'
import sys, threading, http.client
sys.path.insert(0, sys.argv[1]); import osint_server as S
from pathlib import Path
def ck(c, m):
    print(("  ok   " if c else "  FAIL ") + m)
    if not c: raise SystemExit(1)
P = 8787
ck(S.request_allowed("127.0.0.1:8787", None, None, P)[0], "loopback Host accepted")
ck(S.request_allowed("localhost:8787", "http://localhost:8787", "same-origin", P)[0], "localhost + same Origin accepted")
ck(S.request_allowed("[::1]:8787", None, None, P)[0], "[::1] accepted")
for host, origin, site, label in (("evil.example:8787", None, None, "rebinding Host"),
                                  ("127.0.0.1:8787", "http://evil.example:8787", None, "foreign Origin"),
                                  ("127.0.0.1:8787", "null", None, "null Origin"),
                                  ("127.0.0.1:8787", None, "cross-site", "Sec-Fetch-Site cross-site"),
                                  ("127.0.0.1:9999", None, None, "another port"),
                                  ("", None, None, "no Host")):
    ok, why = S.request_allowed(host, origin, site, P)
    ck(not ok and why, f"refused: {label} ({why})")
# live, in-process: count the expensive calls
calls = {"status": 0, "outbound": 0}
real_bs, real_co = S.build_status, S.current_outbound
S.build_status = lambda: (calls.__setitem__("status", calls["status"] + 1), real_bs())[1]
S.current_outbound = lambda: (calls.__setitem__("outbound", calls["outbound"] + 1), real_co())[1]
S.WEB_ROOT = Path(sys.argv[2])
httpd, port = S.bind(Path(sys.argv[2]), 18700 + (id(calls) % 500))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
def get(path, host=None, origin=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    h = {"Host": host or "127.0.0.1:%d" % port}
    if origin: h["Origin"] = origin
    c.request("GET", path, headers=h); r = c.getresponse(); body = r.read(); c.close()
    return r.status, r.getheader("X-Content-Type-Options"), body
st, nos, body = get("/api/pewpew.json", host="evil.example:%d" % port)
ck(st == 403 and b"refused" in body , f"DNS-rebinding Host gets 403 for the alert feed ({st})")
st, _, _ = get("/api/status.json", origin="http://evil.example")
ck(st == 403, "cross-origin Origin gets 403")
st, nos, _ = get("/api/status.json")
ck(st == 200 and nos == "nosniff", "loopback request served, with X-Content-Type-Options: nosniff")
calls.update(status=0, outbound=0)
for f in ("/app.js", "/links.json", "/cyberchef/", "/pewpew/map.js", "/godseye/app/assets/index-CzhDypiF.css"):
    st, nos, _ = get(f)
    ck(st == 200 and nos == "nosniff", f"static {f} -> 200")
ck(calls == {"status": 0, "outbound": 0}, f"static files cost no status/vitals/posture reads (P2-2): {calls}")
get("/godseye/app/")
ck(calls["outbound"] == 1 and calls["status"] == 0, f"the GODSEYE entry document asks the posture gate once, without vitals: {calls}")
httpd.shutdown(); httpd.server_close()
ck("Control Center" not in S.POSTURE_REMEDY and "orionx-cockpit --settings" in S.POSTURE_REMEDY, "remedy names the Cockpit settings drawer (UX-06, #95)")
PY
then pass "Workbench request hardening + cheap static serving"; else fail "Workbench request hardening" "see output above"; fi

# One server per operator: second launch reuses, --status says so, --stop stops.
SI="$TMP/single"; mkdir -p "$SI"
SI_PORT=$(( 9300 + ($$ % 90) ))
( XDG_RUNTIME_DIR="$SI" ORIONX_PROC_ROUTE=/dev/null ORIONX_PROC_ROUTE6=/dev/null \
  python3 "$SRC/osint_server.py" --root "$WEB" --port "$SI_PORT" --no-browser >"$SI/first.log" 2>&1 ) &
SI_PID=$!
for _ in $(seq 1 40); do [[ -s "$SI/orionx-osint.port" ]] && break; sleep 0.25; done
SECOND="$(XDG_RUNTIME_DIR="$SI" python3 "$SRC/osint_server.py" --root "$WEB" --port "$SI_PORT" --no-browser 2>&1)"
grep -q "already serving on :$SI_PORT" <<<"$SECOND" && pass "a second launch reuses the running server (no new port)" || fail "single instance" "$SECOND"
STJ="$(XDG_RUNTIME_DIR="$SI" python3 "$SRC/osint_server.py" --root "$WEB" --status --json 2>&1)"
python3 -c 'import json,sys; d=json.loads(sys.argv[1]); sys.exit(0 if d["running"] and d["port"]==int(sys.argv[2]) else 1)' "$STJ" "$SI_PORT" \
  && pass "--status --json reports the live server ($STJ)" || fail "--status --json" "$STJ"
STOP="$(XDG_RUNTIME_DIR="$SI" python3 "$SRC/osint_server.py" --root "$WEB" --stop 2>&1)"
grep -q "stopped" <<<"$STOP" && pass "--stop stops it ($STOP)" || fail "--stop" "$STOP"
wait "$SI_PID" 2>/dev/null
XDG_RUNTIME_DIR="$SI" python3 "$SRC/osint_server.py" --root "$WEB" --status >"$SI/st.out" 2>&1; RC=$?
[[ $RC -eq 3 ]] && grep -q "not running" "$SI/st.out" && [[ ! -e "$SI/orionx-osint.port" ]] \
  && pass "after --stop: status says not running (rc 3) and the state file is gone" || fail "after stop" "rc=$RC $(cat "$SI/st.out"); $(ls "$SI")"
# godseye_hosts: a mismatching inventory fails without --check too (P2-10)
mkdir -p "$TMP/gh/app"; echo 'fetch("https://new.example.org/x")' > "$TMP/gh/app/a.js"; printf 'x\n' > "$TMP/gh/HOSTS.txt"
python3 "$SRC/godseye_hosts.py" --root "$TMP/gh" >/dev/null 2>&1; RC=$?
[[ $RC -eq 1 ]] && pass "godseye_hosts: a stale inventory exits 1 in default mode" || fail "godseye_hosts default mode" "rc=$RC"

printf "\n===========================================\n"
# DEC-PHASE12-142: the Workbench opens in its own Firefox profile (tmpfs), never the OSINT one
BA="$(cd "$REPO_ROOT/scripts/osint" && PYTHONDONTWRITEBYTECODE=1 python3 -c '
import osint_server as S
a = S.browser_argv("http://127.0.0.1:8765/", which=lambda n: "/usr/bin/firefox-esr" if n == "firefox-esr" else None, runtime_dir="/run/user/1000")
assert a == ["/usr/bin/firefox-esr", "--profile", "/run/user/1000/orionx-workbench", "http://127.0.0.1:8765/"], a  # DEC-PHASE13-118: no --no-remote
assert S.browser_argv("u", which=lambda n: None) == ["xdg-open", "u"]
print("ok")' 2>&1)"
[[ "$BA" == ok ]] && pass "Workbench opens firefox-esr with its own --profile under XDG_RUNTIME_DIR (xdg-open fallback)" || fail "workbench browser profile" "$BA"
printf "  Results: ${GREEN}%s passed${NC}, ${RED}%s failed${NC}\n" "$PASS" "$FAIL"
printf "===========================================\n"
[[ $FAIL -gt 0 ]] && exit 1
exit 0
