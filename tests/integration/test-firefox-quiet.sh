#!/usr/bin/env bash
# shellcheck shell=bash
#
# Does Firefox ESR, as the deck configures it, stay off the network on its own?
# (QA D2 on the 1296c1b ISO; DEC-PHASE13-116, DEC-PHASE13-118)
#
# Needs Docker and internet access for the image build; not part of
# `make test-unit`. It runs debian:trixie's firefox-esr with this tree's
# policies.json, /etc/firefox-esr/*.js and the real Workbench launcher, then:
#   1. asks Firefox over Marionette whether every policy is active and every
#      pref is at its value and locked (verify_prefs.py);
#   2. opens the Workbench (scripts/osint/osint_server.py, which prepares the
#      profile and launches Firefox), leaves it idle for SECONDS, and captures
#      every packet on the container's only non-loopback interface. PASS
#      needs zero DNS queries, zero outbound TCP SYNs and zero outbound UDP;
#   3. launches the Workbench four times under xfwm4 with another window on
#      top each time: one server, one Firefox, one tab, Firefox active
#      (handoff.sh).
#
# Usage: bash tests/integration/test-firefox-quiet.sh [SECONDS]   (default 300)
#        BASELINE_REV=13b3d0c bash tests/integration/test-firefox-quiet.sh
#          — also measures that revision's policies.json with the pre-fix
#            launch (an empty profile), for a before/after comparison.
# Output: tmp/firefox-quiet/<label>/ (pcap, flows.txt, bytes.txt, profile size).

set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
H="$ROOT/tests/integration/firefox-quiet"
OUT="$ROOT/tmp/firefox-quiet"
SECONDS_IDLE="${1:-300}"
IMAGE="orionx-firefox-quiet:trixie"
mkdir -p "$OUT"

command -v docker >/dev/null || { echo "SKIP: docker not available"; exit 0; }
echo "== building $IMAGE"
docker build -q -t "$IMAGE" "$H" >/dev/null || { echo "FAIL: image build"; exit 1; }
docker run --rm "$IMAGE" dpkg-query -W -f='firefox-esr ${Version}\n' firefox-esr

RUN=(docker run --rm --shm-size=1g --cap-add NET_RAW --cap-add NET_ADMIN
     -v "$ROOT:/wt:ro" -v "$OUT:/out" "$IMAGE")
fails=0

echo "== 1. policies and prefs as Firefox reports them"
"${RUN[@]}" sh -c 'cp /wt/iso/config/includes.chroot/usr/lib/firefox-esr/distribution/policies.json /usr/lib/firefox-esr/distribution/ &&
  cp /wt/iso/config/includes.chroot/etc/firefox-esr/*.js /etc/firefox-esr/ &&
  mkdir -p -m 700 /run/user/0 && python3 /wt/tests/integration/firefox-quiet/verify_prefs.py' || fails=$((fails + 1))

report() {   # label
    local d="$OUT/$1" dns syn udp
    dns=$(grep -c '^dns ' "$d/flows.txt"); syn=$(grep -c '^syn ' "$d/flows.txt"); udp=$(grep -c '^udp ' "$d/flows.txt")
    read -r pkts bytes <"$d/bytes.txt"
    echo "   $1: ${SECONDS_IDLE}s idle — DNS queries $dns, outbound TCP SYN $syn, outbound UDP $udp," \
         "$pkts packets / $bytes bytes on eth0, profile $(awk '{print $1}' "$d/profile-kib.txt") KiB"
    awk '{print $2}' "$d/flows.txt" | sort | uniq -c | sort -rn | sed 's/^/      /' | head -20
    [[ $dns -eq 0 && $syn -eq 0 && $udp -eq 0 ]]
}

if [[ -n "${BASELINE_REV:-}" ]]; then
    echo "== baseline: $BASELINE_REV policies.json, pre-fix launch"
    git -C "$ROOT" show "$BASELINE_REV:iso/config/includes.chroot/usr/lib/firefox-esr/distribution/policies.json" \
        >"$OUT/baseline-policies.json" || { echo "FAIL: no policies.json at $BASELINE_REV"; exit 1; }
    "${RUN[@]}" /wt/tests/integration/firefox-quiet/capture.sh baseline "$SECONDS_IDLE" baseline
    report baseline || true
fi

echo "== 2. this tree: Workbench open and idle"
"${RUN[@]}" /wt/tests/integration/firefox-quiet/capture.sh current "$SECONDS_IDLE" current
if report current; then echo "PASS: no outbound connection attempts"; else echo "FAIL: Firefox reached out"; fails=$((fails + 1)); fi

echo "== 3. four launches: one server, one Firefox, one tab, Firefox raised (xfwm4)"
"${RUN[@]}" /wt/tests/integration/firefox-quiet/handoff.sh || fails=$((fails + 1))

[[ $fails -eq 0 ]] && { echo "Results: all checks passed"; exit 0; }
echo "Results: $fails check(s) failed"; exit 1
