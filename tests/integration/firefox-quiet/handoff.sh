#!/bin/bash
# Runs INSIDE the container (test-firefox-quiet.sh, DEC-PHASE13-117/118).
# Four Workbench launches under xfwm4 must leave one server, one Firefox, one
# Workbench tab, and Firefox the active window even when another window was
# on top. Exit 1 on any miss.
set -u
R=/wt/iso/config/includes.chroot
cp "$R/usr/lib/firefox-esr/distribution/policies.json" /usr/lib/firefox-esr/distribution/
cp "$R"/etc/firefox-esr/*.js /etc/firefox-esr/
Xvfb :99 -screen 0 1280x800x24 >/dev/null 2>&1 &
export DISPLAY=:99 XDG_RUNTIME_DIR=/run/user/0
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
sleep 1
eval "$(dbus-launch --sh-syntax)"
xfwm4 --compositor=off >/dev/null 2>&1 &
sleep 3
fails=0
ok() { if eval "$2"; then echo "  PASS: $1"; else echo "  FAIL: $1"; fails=$((fails + 1)); fi; }
# shellcheck disable=SC2329  # called from the eval inside ok()
active_pid() {
    local w
    w=$(xprop -root _NET_ACTIVE_WINDOW | sed 's/.*# \(0x[0-9a-f]*\).*/\1/')
    xprop -id "$w" _NET_WM_PID 2>/dev/null | awk '{print $NF}'
}
osint() { python3 /wt/scripts/osint/osint_server.py --root "$R/opt/orionx/osint" "$@"; }
osint >/dev/null 2>&1 &
sleep 15
FF=$(readlink "$XDG_RUNTIME_DIR/orionx-workbench/lock" | sed 's/.*+//')
for page in network pewpew ""; do
    xterm -T stand-in-for-the-Cockpit & sleep 3
    if [[ -n "$page" ]]; then osint --page "$page" >/dev/null; else osint >/dev/null; fi
    sleep 2
    ok "launch '${page:-workbench}': Firefox ($FF) is the active window, not the stand-in" '[[ "$(active_pid)" == "$FF" ]]'
done
sleep 17   # sessionstore writes every 15 s
ok "one orionx-osint server process" '[[ $(pgrep -fc "osint_server.py --root") -eq 1 ]]'
ok "one Firefox main process" '[[ $(pgrep -xc firefox-esr) -eq 1 ]]'
TABS=$(python3 -c '
import json, lz4.block
b = open("/run/user/0/orionx-workbench/sessionstore-backups/recovery.jsonlz4", "rb").read()
d = json.loads(lz4.block.decompress(b[8:]))
print(" ".join(t["entries"][t["index"] - 1]["url"] for w in d["windows"] for t in w["tabs"]))')
echo "  tabs: $TABS"
ok "four launches left one tab, on the last page asked for" '[[ "$TABS" == "http://127.0.0.1:8787/" ]]'
pkill -f firefox-esr
exit $(( fails > 0 ))
