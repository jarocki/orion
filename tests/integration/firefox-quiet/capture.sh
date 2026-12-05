#!/bin/bash
# Runs INSIDE the container (test-firefox-quiet.sh). Opens the Workbench the
# way the deck does, leaves Firefox idle on it for $2 seconds, and captures
# every packet on eth0 (the only non-loopback interface).
#   $1 label   $2 seconds   $3 "current" | "baseline"
# baseline: /out/baseline-policies.json and the pre-fix launch (an empty
# profile, firefox-esr --no-remote --profile P URL).
set -u
L=$1; D=$2; M=$3; O=/out/$L; rm -rf "$O"; mkdir -p "$O"
R=/wt/iso/config/includes.chroot
if [ "$M" = baseline ]; then
  cp /out/baseline-policies.json /usr/lib/firefox-esr/distribution/policies.json
else
  cp "$R/usr/lib/firefox-esr/distribution/policies.json" /usr/lib/firefox-esr/distribution/
  cp "$R"/etc/firefox-esr/*.js /etc/firefox-esr/
fi
tcpdump -i eth0 -n -s 256 -w "$O/cap.pcap" >/dev/null 2>"$O/tcpdump.err" & TD=$!
sleep 1
Xvfb :99 -screen 0 1280x800x24 >/dev/null 2>&1 & XV=$!
export DISPLAY=:99 XDG_RUNTIME_DIR=/run/user/0
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
sleep 1
if [ "$M" = baseline ]; then
  python3 /wt/scripts/osint/osint_server.py --root "$R/opt/orionx/osint" --no-browser >"$O/server.log" 2>&1 &
  sleep 1
  mkdir -p "$XDG_RUNTIME_DIR/orionx-workbench"; chmod 700 "$XDG_RUNTIME_DIR/orionx-workbench"
  firefox-esr --no-remote --profile "$XDG_RUNTIME_DIR/orionx-workbench" http://127.0.0.1:8787/ >"$O/firefox.log" 2>&1 &
else
  python3 /wt/scripts/osint/osint_server.py --root "$R/opt/orionx/osint" >"$O/server.log" 2>&1 &
fi
sleep "$D"
du -sk "$XDG_RUNTIME_DIR/orionx-workbench" >"$O/profile-kib.txt" 2>&1
du -sh "$XDG_RUNTIME_DIR"/orionx-workbench/* 2>/dev/null | sort -h | tail -6 >"$O/profile-top.txt"
pkill -f firefox-esr; sleep 3; pkill -f osint_server; kill "$XV"
sleep 1; kill -INT "$TD"; wait "$TD" 2>/dev/null
{
  tcpdump -nr "$O/cap.pcap" 'udp port 53 and udp[10] & 0x80 = 0' 2>/dev/null \
    | grep -oE '(A|AAAA|HTTPS)\? [^ ]+' | awk '{print "dns", $2}'
  tcpdump -nr "$O/cap.pcap" 'tcp[tcpflags] & tcp-syn != 0 and tcp[tcpflags] & tcp-ack = 0' 2>/dev/null \
    | awk '{print "syn", $5}' | sed 's/:$//'
  tcpdump -nr "$O/cap.pcap" 'udp and not port 53 and src host '"$(hostname -i | awk '{print $1}')" 2>/dev/null \
    | awk '{print "udp", $5}' | sed 's/:$//'
} >"$O/flows.txt"
python3 - "$O/cap.pcap" >"$O/bytes.txt" <<'PY'
import struct, sys
d = open(sys.argv[1], "rb").read(); off = 24; n = tot = 0
while off + 16 <= len(d):
    _, _, incl, orig = struct.unpack("<IIII", d[off:off + 16]); off += 16 + incl; n += 1; tot += orig
print(n, tot)
PY
