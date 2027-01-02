"""background — keep blocking probes off the GTK main loop (DEC-PHASE12-068).

@decision DEC-PHASE12-068
@title Probes run in worker threads, results land via GLib.idle_add, hidden tabs do not poll
@status accepted
@rationale python.md P1-5 / P2-7 / P2-8, ux.md UX-28. Every tab polled on the
  GTK thread whether visible or not: about 390 synchronous forks a minute
  (systemctl, nmcli, ip, `nebula status --json`, matrix-commander with 12 s +
  15 s timeouts), so one slow probe froze the whole Cockpit, and opening it
  with an unreachable homeserver took over 30 s. The rule now:
    - `collect` (anything that forks, reads a slow file or may time out)
      runs in a daemon thread; `apply` (anything that touches a widget) runs
      on the main loop through GLib.idle_add. Widgets are never touched from
      a thread.
    - a Poller only collects while its owner widget is mapped, i.e. its tab is
      the visible one, and collects immediately when the tab is shown. A
      poller that must keep watching while hidden (Awareness service alerts)
      says so with run_hidden=True and receives visible=False so it can do
      the minimum.
    - one collection in flight per poller; a stalled probe skips ticks
      instead of stacking threads.
  Every subprocess a collector runs still carries a timeout.
  The old rule "no threads" (DEC-PHASE12-007) is superseded for the GTK
  tabs and the LIVE probes; drawing stays on the main loop.
"""
from __future__ import annotations

import sys
import threading
import time
from typing import Any, Callable, Optional

try:
    from gi.repository import GLib  # type: ignore[import]
except ImportError:  # pragma: no cover - test hosts without gi
    GLib = None  # type: ignore[assignment]


# @decision DEC-PHASE13-227
# @title A worker's result reaches the GTK thread at default priority, not idle
# @status accepted
# @rationale #288, #289. On a v3.5.0-derived build under emulation the header
#   tier pill stayed TIER 0 for more than 5 minutes after Tier 1 was enforced,
#   and Settings -> Engine showed block_ip "off" after it was set to confirm.
#   The data was right on disk. The Poller stall log added in #290 named every
#   collector as "still running after 31 s", including one whose work is a
#   single small JSON read. The time was spent waiting for delivery: results
#   were queued with GLib.idle_add at PRIORITY_DEFAULT_IDLE, and a Cockpit main
#   loop kept busy by its redraw and timer work on a slow CPU never reached
#   idle, so each Poller stayed busy and its panel kept its first value.
#   Patching this one call on the booted VM to PRIORITY_DEFAULT made the pill
#   follow a tier change in 13 s and the Engine list follow a consent change
#   within 20 s, with no further slow-probe lines logged. deliver() is the one
#   way a worker thread hands a result to GTK.
def deliver(fn: Callable[..., Any], *args: Any) -> None:
    """Queue fn(*args) on the GTK main loop at default priority (DEC-PHASE13-227)."""
    GLib.idle_add(fn, *args, priority=GLib.PRIORITY_DEFAULT)


def run_async(work: Callable[[], Any], done: Callable[[Any, Optional[BaseException]], None]) -> threading.Thread:
    """Run `work()` in a daemon thread; call `done(result, error)` on the main loop.

    `error` is the exception `work` raised (result is then None), so the
    caller can show the actual error instead of swallowing it.
    """
    def _deliver(res: Any, err: Optional[BaseException]) -> bool:
        done(res, err)
        return False

    def _thread() -> None:
        try:
            res, err = work(), None
        except Exception as exc:  # noqa: BLE001 - delivered to the caller, not hidden
            res, err = None, exc
        deliver(_deliver, res, err)

    t = threading.Thread(target=_thread, name="orionx-probe", daemon=True)
    t.start()
    return t


# #288/#289: on a v3.5.0 deck under load, the header's tier pill and the
# Engine list showed old values for minutes. A collection that does not return
# holds its poller (one in flight, by design), and nothing said so. These
# thresholds make a slow or stuck probe visible in the Cockpit's log (stderr),
# naming the collector, without changing what is drawn.
SLOW_COLLECT_S = 10.0
STALL_REPORT_S = 30.0


def _log(msg: str) -> None:
    try:
        sys.stderr.write(f"orionx-cockpit: {msg}\n")
        sys.stderr.flush()
    except (OSError, ValueError):
        pass


class Poller:
    """Collect in a thread every `interval_ms` while `owner` is visible; apply on the main loop."""

    instances: list = []     # introspection for tests/unit/cockpit_gtk_checks.py

    def __init__(self, owner: Any, interval_ms: int,
                 collect: Callable[[bool], Any],
                 apply: Callable[[Any, Optional[BaseException]], None],
                 run_hidden: bool = False) -> None:
        self.owner, self.collect, self.apply = owner, collect, apply
        self.run_hidden = run_hidden
        self.busy = False
        self.runs = 0
        self.started = 0.0
        self.stall_reported = False
        Poller.instances.append(self)
        GLib.timeout_add(interval_ms, self._tick)
        owner.connect("map", lambda *_a: self.kick())

    def visible(self) -> bool:
        return bool(self.owner.get_mapped())

    def kick(self) -> bool:
        """Start one collection now (unless one is already running)."""
        vis = self.visible()
        if self.busy:
            self._report_stall()
            return False
        if not (vis or self.run_hidden):
            return False
        self.busy = True
        self.runs += 1
        self.started = time.monotonic()
        self.stall_reported = False

        def _done(res: Any, err: Optional[BaseException]) -> None:
            took = time.monotonic() - self.started
            self.busy = False
            if took >= SLOW_COLLECT_S:
                _log(f"slow probe: {self.name()} took {took:.1f} s")
            self.apply(res, err)

        run_async(lambda: self.collect(vis), _done)
        return True

    def name(self) -> str:
        return getattr(self.collect, "__qualname__", None) or repr(self.collect)

    def _report_stall(self) -> None:
        """Say once, on stderr, that a collection has run too long (#288, #289)."""
        held = time.monotonic() - self.started
        if held >= STALL_REPORT_S and not self.stall_reported:
            self.stall_reported = True
            _log(f"probe stalled: {self.name()} still running after {held:.0f} s; "
                 "its panel shows the last result until it returns")

    def _tick(self) -> bool:
        self.kick()
        return True
