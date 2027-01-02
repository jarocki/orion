#!/usr/bin/env bash
# test_cockpit_poller.sh — a Cockpit probe that is slow or stuck says so, and its
# result reaches GTK at default priority (#288, #289, DEC-PHASE13-227).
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
    PRIORITY_DEFAULT = 0
    PRIORITY_DEFAULT_IDLE = 200
    pending = []
    @staticmethod
    def timeout_add(ms, fn): return 1
    @staticmethod
    def idle_add(fn, *a, priority=200): _GLib.pending.append((fn, a, priority)); return 1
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
# DEC-PHASE13-227: results reach GTK at default priority. At idle priority a
# busy main loop never ran them, and every panel kept its first value.
bg.deliver(lambda *a: None, 1, 2)
check(_GLib.pending[-1][2] == _GLib.PRIORITY_DEFAULT, "deliver() queues at PRIORITY_DEFAULT, not idle")
import inspect, re
src = {n: open(f"{root}/scripts/cockpit_tabs/{n}").read()
       for n in ("helpers/background.py", "sections/optional.py", "sections/ir.py")}
check("deliver(_deliver, res, err)" in src["helpers/background.py"], "run_async hands its result over through deliver()")
bare = [n for n in ("sections/optional.py", "sections/ir.py")
        if re.search(r"GLib\.idle_add\((self\._(line|finished)|lambda: \(ux\.notify)", src[n])]
check(not bare, f"installer lines and tool toasts use deliver(), not idle_add ({bare})")
sys.stderr = sys.__stderr__
print("RESULT", "pass" if ok else "fail")
EOF
)"
while IFS= read -r line; do printf '  %s\n' "$line"; done <<<"$OUT"
grep -q '^RESULT pass$' <<<"$OUT" && { echo "  Results: all passed"; exit 0; }
echo "  Results: FAILED"; exit 1
