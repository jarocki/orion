#!/usr/bin/env bash
# test_cockpit_poller.sh — a Cockpit probe that is slow or stuck says so (#288, #289).
#
# The Poller keeps one collection in flight. On a loaded v3.5.0 deck the
# header's tier pill and the Engine list kept old values for minutes, and
# nothing recorded which probe held them. These checks drive the real Poller
# with a stub GLib and a fake clock: no GTK, no display.
set -uo pipefail
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${PYTHON:-python3}"

OUT="$("$PY" - "$REPO_ROOT" <<'EOF' 2>&1
import io, sys, types
root = sys.argv[1]
sys.path.insert(0, root + "/scripts")

gi = types.ModuleType("gi"); repo = types.ModuleType("gi.repository")
class _GLib:
    pending = []
    @staticmethod
    def timeout_add(ms, fn): return 1
    @staticmethod
    def idle_add(fn, *a): _GLib.pending.append((fn, a)); return 1
repo.GLib = _GLib; gi.repository = repo
sys.modules["gi"] = gi; sys.modules["gi.repository"] = repo

from cockpit_tabs.helpers import background as bg

clock = [1000.0]
bg.time.monotonic = lambda: clock[0]
err = io.StringIO(); sys.stderr = err

class Owner:
    def get_mapped(self): return True
    def connect(self, *a): pass

started = []
def run_async(work, done):          # do not run the work: the probe "hangs"
    started.append(done)
bg.run_async = run_async

def collect_posture(vis): return {}
seen = []
p = bg.Poller(Owner(), 5000, collect_posture, lambda r, e: seen.append(r))

ok = True
def check(cond, label):
    global ok
    print(("ok   " if cond else "FAIL ") + label)
    ok = ok and cond

check(p.kick() is True and p.busy, "first tick starts a collection")
clock[0] += 5;  p.kick()
check("stalled" not in err.getvalue(), "5 s in: no stall report yet")
clock[0] += 30; p.kick(); p.kick()
log = err.getvalue()
check(log.count("probe stalled") == 1 and "collect_posture" in log,
      f"after 35 s: one stall report naming the collector ({log.strip()!r})")
clock[0] += 3
started[0]({"tier": "1"}, None)     # the probe finally returns
check(not p.busy and seen == [{"tier": "1"}], "the late result is still applied")
check("slow probe: collect_posture took 38.0 s" in err.getvalue(), "a slow collection is logged with its duration")
err.truncate(0); err.seek(0)
check(p.kick() is True, "the next tick starts a fresh collection")
clock[0] += 2
started[1]({}, None)
check(err.getvalue() == "", "a fast collection logs nothing")
sys.stderr = sys.__stderr__
print("RESULT", "pass" if ok else "fail")
EOF
)"
while IFS= read -r line; do printf '  %s\n' "$line"; done <<<"$OUT"
grep -q '^RESULT pass$' <<<"$OUT" && { echo "  Results: all passed"; exit 0; }
echo "  Results: FAILED"; exit 1
