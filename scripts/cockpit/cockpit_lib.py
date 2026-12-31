#!/usr/bin/env python3
"""cockpit_lib — pure, testable logic behind the Orion Cockpit.

The Cockpit (orionx-cockpit) is the operator's live "see" channel: where
R.A.I.N. lets you HEAR cyber activity, the Cockpit lets you SEE it — an event
stream, a threat-pressure gauge, a network sparkline and system status, drawn
with Cairo and animated. Everything that is not GTK/Cairo drawing lives here so
it can be unit-tested on any machine with no display and no gi:

  - event tailing (incremental JSONL tail of the R.A.I.N. event bus),
  - threat "pressure" (severity-weighted, exponentially decaying),
  - network throughput rates from /proc/net/dev,
  - sparkline scaling, formatting helpers, colour palette.

@decision DEC-PHASE12-007
@title Orion Cockpit — live visualisation of the event bus + system telemetry
@status accepted
@rationale Operator (2026-09-14): "this should feel like a cockpit where we can
  see and hear the cyber activity around us." R.A.I.N. (DEC-PHASE11-045) covers
  hearing; the Cockpit covers seeing, consuming the SAME event bus
  (/run/orionx/events.jsonl) so both channels agree, plus non-privileged host
  telemetry (/proc/net/dev, systemctl is-active, wg0 presence, threat posture).
  Drawing is Cairo in a Gtk.DrawingArea on a GLib timer (no threads, same rule
  as the Control Center); the logic is split into this dependency-free module
  so the maths is provable in CI. Kept cheap for Bay Trail hardware.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import re
import subprocess
import sys
import time
from collections import deque
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Palette — Phoenix identity. THE palette of every Cockpit surface.
#
# @decision DEC-PHASE13-094
# @category UX
# @title One palette and one state vocabulary: cockpit_lib.HEX and STATE_WORDS
# @status accepted
# @date 2026-11-29
# @rationale UI/UX review F10: LIVE drew with these RGB floats while the GTK
#   tabs each carried their own hex strings ("#ffb300" amber on Awareness,
#   "#ffb330" on Orion Tools, "#ff6a4a" vs "#ff5c40" red, "#9aa0a6" vs
#   "#8c99a8" grey), and the same state had different words (ONLINE, RUNNING,
#   ACTIVE; DOWN for a crash and for a mesh nobody joined). HEX below is the
#   one table: the Cairo floats are derived from it, GTK markup uses it
#   directly. STATE_WORDS gives every running thing and every installable
#   thing its word and colour from one place; a grey word (dim) is always
#   drawn with the OFF LED, so "stopped on purpose" looks the same on every
#   tab. The tier's wording has one source too (TIER_NAMES below).
# ---------------------------------------------------------------------------
HEX = {
    "ember": "#ff6a13",
    "cyan": "#33d9ff",
    "green": "#34ff9e",
    "amber": "#ffb330",
    "red": "#ff5c40",
    "dim": "#8c99a8",      # secondary text, and the word of a state that is off on purpose
    "off": "#3a4552",      # an LED that is off; never a word (2.0:1 on the page, F12)
    "text": "#d9d9d9",
}


def _rgb(hexcol: str) -> tuple[float, float, float]:
    return tuple(int(hexcol[i:i + 2], 16) / 255.0 for i in (1, 3, 5))  # type: ignore[return-value]


EMBER = _rgb(HEX["ember"])
EMBER_DIM = (0.78, 0.30, 0.09)
CYAN = _rgb(HEX["cyan"])
GREEN = _rgb(HEX["green"])
AMBER = _rgb(HEX["amber"])
RED = _rgb(HEX["red"])
DIM = _rgb(HEX["dim"])
OFF = _rgb(HEX["off"])
TEXT = _rgb(HEX["text"])
RGB = {name: _rgb(h) for name, h in HEX.items()}

# (word, colour name) for every state a Cockpit surface draws. "service" is
# anything that runs (a unit, a sensor, a daemon, the mesh); "install" is an
# optional tool. A dim word goes with the OFF LED (led_colour).
STATE_WORDS: dict[str, dict[str, tuple[str, str]]] = {
    "service": {
        "running": ("RUNNING", "green"),
        "starting": ("STARTING…", "amber"),
        "stopped": ("STOPPED", "dim"),         # stopped on purpose: not an alarm (DEC-PHASE13-075)
        "not_joined": ("NOT JOINED", "dim"),   # a mesh nobody joined is not a fault (F9)
        "down": ("DOWN", "red"),               # must run and does not (firewall, R.A.I.N.)
        "failed": ("FAILED", "red"),
        "unknown": ("UNKNOWN", "amber"),
        "reading": ("reading…", "dim"),        # before the first probe returns (#222)
    },
    "install": {
        "installed": ("INSTALLED", "green"),
        "not_installed": ("NOT INSTALLED", "dim"),
        "installing": ("INSTALLING {n}/{m}", "amber"),
        "failed": ("FAILED", "red"),
    },
}


def state_look(kind: str, state: str, **fmt: Any) -> tuple[str, str]:
    """(word, colour name) for a state; an unknown state is UNKNOWN amber, never green."""
    word, colour = STATE_WORDS.get(kind, {}).get(state, ("UNKNOWN", "amber"))
    return (word.format(**fmt) if fmt else word), colour


def led_colour(colour: str) -> str:
    """The LED colour that goes with a word colour: a dim (off-on-purpose) word has the OFF LED."""
    return "off" if colour == "dim" else colour


BG_TOP = (0.06, 0.07, 0.09)
BG_BOTTOM = (0.02, 0.02, 0.03)
GRID = (0.12, 0.16, 0.22)

SEVERITY_COLOR = {"info": DIM, "notice": CYAN, "warning": AMBER, "critical": RED}
SEVERITY_WEIGHT = {"info": 2.0, "notice": 8.0, "warning": 20.0, "critical": 40.0}
SEVERITIES = ("info", "notice", "warning", "critical")

EVENT_LOG = Path("/run/orionx/events.jsonl")
POSTURE_FILE = Path.home() / ".config" / "orionx" / "threat-posture"
# Runtime truth written by orionx-postured (DEC-PHASE12-024): what the tier is
# actually enforcing, as opposed to what it was set to. The distinction is the
# whole point — a tier can be selected while the IDS behind it carries no
# threat rules and therefore detects nothing.
POSTURE_STATUS_FILE = Path("/run/orionx/posture-status.json")
PRESSURE_HALF_LIFE = 60.0   # seconds for an event's contribution to halve


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------
def parse_event(line: str) -> dict[str, Any] | None:
    """Parse one JSONL bus line into a normalised event, or None if invalid."""
    line = line.strip()
    if not line:
        return None
    try:
        obj = json.loads(line)
    except ValueError:
        return None
    if not isinstance(obj, dict):
        return None
    sev = str(obj.get("severity", "notice")).lower().strip()
    if sev not in SEVERITY_WEIGHT:
        sev = "notice"
    try:
        ts = float(obj.get("ts", 0.0))
    except (TypeError, ValueError):
        ts = 0.0
    # Structured detail (DEC-PHASE12-029) rides through untruncated so the
    # drill-down view can show the source IP, signature, matching content and
    # triggering rule. The message is kept WHOLE here too: the stream row clips
    # it at draw time, the drill-down wraps all of it. Clipping at parse time
    # meant the drill-down could never show more than the stream (reference
    # deck, 2026-10-05).
    detail = obj.get("detail")
    if not isinstance(detail, dict):
        detail = {}
    return {
        "ts": ts,
        "severity": sev,
        "source": str(obj.get("source", "?"))[:24],
        "category": str(obj.get("category", ""))[:24],
        "message": str(obj.get("message", "")),
        "id": str(obj.get("id", ""))[:32],
        "detail": detail,
    }


class EventTail:
    """Incremental tail of the JSONL event bus.

    On first open it reads the last `backfill` events (so the cockpit is not
    empty at launch), then `poll()` returns only new events. Handles the file
    not existing yet and tmpfs rotation (inode change / truncation).
    """

    def __init__(self, path: Path = EVENT_LOG, backfill: int = 40, keep: int = 200) -> None:
        self.path = Path(path)
        self.keep = keep
        self.events: deque[dict[str, Any]] = deque(maxlen=keep)
        self._backfill = backfill
        self._fh = None
        self._inode = -1
        self._pos = 0
        # Events ever appended (F1): the paused stream counts what arrived
        # since it froze. The deque drops old events; this never goes down.
        self.seq = 0
        # @decision DEC-PHASE12-066
        # @title A bus line read before its writer finished is completed, not dropped
        # @status accepted
        # @rationale python.md P1-6: readline() can return a line with no
        #   trailing newline while a writer is mid-append; it failed to parse,
        #   _pos moved past it, and that event never reached the stream. Such
        #   a fragment is held here and prefixed to the next read.
        self._partial = ""

    def _open(self, from_start: bool = False) -> bool:
        try:
            st = self.path.stat()
        except OSError:
            return False
        try:
            fh = self.path.open("r", encoding="utf-8", errors="replace")
        except OSError:
            return False
        self._fh = fh
        self._inode = st.st_ino
        if from_start:
            # A rotated/recreated/truncated bus: everything in the NEW file
            # is unseen, so read it from the top (it used to be skipped).
            self._pos = 0
            return True
        # First open: backfill the last N events, then continue from EOF.
        try:
            lines = fh.readlines()
        except OSError:
            lines = []
        if lines and not lines[-1].endswith("\n"):
            self._partial = lines.pop()
        tail = lines[-self._backfill:] if self._backfill else []
        for ln in tail:
            ev = parse_event(ln)
            if ev:
                self.push(ev)
        self._pos = fh.tell()
        return True

    def push(self, ev: dict[str, Any]) -> None:
        """Append one event (the bus reader, and --demo)."""
        self.events.append(ev)
        self.seq += 1

    def poll(self) -> list[dict[str, Any]]:
        """Return events appended since the last poll (possibly empty)."""
        if self._fh is None and not self._open():
            return []
        # Rotation / recreation / truncation: reopen and read the new file from
        # the top. A deleted bus (stat fails) keeps the old handle until a new
        # file appears; the poll simply returns nothing meanwhile.
        try:
            st = self.path.stat()
            if st.st_ino != self._inode or st.st_size < self._pos:
                self._fh.close()
                self._fh = None
                self._partial = ""
                if not self._open(from_start=True):
                    return []
        except OSError:
            return []
        new: list[dict[str, Any]] = []
        try:
            while True:
                line = self._fh.readline()
                if not line:
                    break
                if not line.endswith("\n"):
                    self._partial += line      # writer is mid-line: finish it next poll
                    break
                line, self._partial = self._partial + line, ""
                ev = parse_event(line)
                if ev:
                    new.append(ev)
                    self.push(ev)
            self._pos = self._fh.tell()
        except OSError:
            pass
        return new


# Categories that describe the DECK's own condition rather than a threat to it
# (DEC-PHASE12-034). These are excluded from threat pressure.
#
# Observed on hardware: Suricata was failing to start, orionx-postured warned
# about it every 30s, and the gauge read "5.1 ELEVATED" on an idle machine with
# nothing attacking it. The deck was frightening itself with its own
# self-diagnosis. A threat gauge that rises because a service is unhealthy
# teaches the operator that the gauge means nothing, which is the one thing it
# cannot afford to teach.
#
# Health events still appear in the stream, still carry their severity, still
# sound the R.A.I.N. cue. They just do not count as threat, because they are
# not threat.
# MIRROR of rain_lib.STATUS_CATEGORIES — rain_lib is the single authority
# (DEC-PHASE12-040). A literal rather than an import, deliberately: the
# Cockpit is launched in several ways and an import with a fallback would let
# the two sets drift behind a silently successful fallback, which is the exact
# failure mode this constant exists to prevent. The invariant is enforced by
# test instead, where drift is loud: tests/unit/test_event_detail.sh asserts
# this equals rain_lib.STATUS_CATEGORIES exactly.
#
# Categories here describe the DECK's own condition rather than a threat to
# it, and are excluded from threat pressure. Observed before this existed:
# Suricata failing to start made orionx-postured warn every 30s and the gauge
# read "5.1 ELEVATED" on an idle machine — the deck frightening itself with
# its own self-diagnosis. Health events still appear in the stream and still
# sound the R.A.I.N. cue; they are simply not threat.
SELF_STATUS_CATEGORIES = frozenset({
    "health", "posture", "service", "tooling", "heal", "capture",
    "intel", "general",
})


def pressure(events, now: float, half_life: float = PRESSURE_HALF_LIFE) -> float:
    """Threat pressure 0..100: severity-weighted sum with exponential decay.

    Each event contributes weight * 0.5 ** (age / half_life). Deterministic and
    monotone in severity, so the gauge is explainable: a critical event 60s ago
    counts as 20, a warning right now counts as 20, etc. Clamped to 100.
    """
    total = 0.0
    for ev in events:
        if ev.get("category") in SELF_STATUS_CATEGORIES:
            continue
        # DEC-PHASE12-051: the deck's own traffic tripping a policy rule is
        # not threat pressure (it was: archive.ph from the deck read as HOSTILE).
        if (ev.get("detail") or {}).get("origin") == "self":
            continue
        age = max(0.0, now - float(ev.get("ts", now)))
        w = SEVERITY_WEIGHT.get(ev.get("severity", "notice"), 8.0)
        total += w * (0.5 ** (age / half_life))
    return max(0.0, min(100.0, total))


def pressure_color(p: float) -> tuple[float, float, float]:
    """Gauge colour by pressure band: green < 25, amber < 60, red otherwise."""
    if p < 25:
        return GREEN
    if p < 60:
        return AMBER
    return RED


def is_self_status(ev: dict[str, Any]) -> bool:
    """The deck describing itself (SELF_STATUS_CATEGORIES), not something happening to it."""
    return ev.get("category") in SELF_STATUS_CATEGORIES


# @decision DEC-PHASE13-091
# @category COCKPIT
# @title Only a threat flashes the deck; the deck's own warnings pulse the verdict pill once
# @status accepted
# @date 2026-11-29
# @rationale UI/UX review F2: the full-screen red flash fired for ANY warning
#   or critical, so a CPU crossing amber, Zeek reporting on itself, the
#   settings drawer's own "posture change requested" and orionx-postured's
#   "Tier 2 deception ARMED" (published as `deception`, the category real
#   decoy hits use, so it also counted toward THREAT PRESSURE) all looked like
#   an intrusion. The operator's own action set off the alarm. Now the flash
#   follows the same rule as pressure(): a self-status category or the deck's
#   own traffic (origin=self) never flashes; a self-status warning gives the
#   header's verdict pill one amber pulse instead. orionx-postured publishes
#   arming, disarming and the decoy firewall-opening failure as `posture`;
#   `deception` is kept for decoy and canary hits. R.A.I.N. is unchanged: it
#   still sounds warning+ of every category (rain_lib.default_config), so the
#   ARMED notice still plays a warning tone.
def flash_kind(ev: dict[str, Any]) -> str:
    """'flash' (threat, warning+), 'pulse' (the deck's own warning+), or '' (quiet)."""
    if ev.get("severity") not in ("warning", "critical"):
        return ""
    if is_self_status(ev) or (ev.get("detail") or {}).get("origin") == "self":
        return "pulse"
    return "flash"


# ---------------------------------------------------------------------------
# EVENT STREAM rows, filter and pause (UI/UX review F1, F13)
#
# @decision DEC-PHASE13-090
# @category COCKPIT
# @title The selected event is an event, not a row number; a selected,
#   opened or scrolled stream holds still
# @status accepted
# @date 2026-11-29
# @rationale UI/UX review F1: the selection was an index into the rows as
#   last drawn, which were rebuilt newest-first every frame. Each new event
#   shifted every row down one, so the drill-down changed under the analyst
#   and s/t squelched or tuned an event they had never read. StreamView keeps
#   the selection as a stable key (event_key) and, while a row is selected,
#   the detail is open or the stream is scrolled back, freezes the rows on
#   the events that were on screen; the title says "PAUSED · N new — Home
#   resumes". Detail, squelch and tune all read StreamView.selected().
#
# @decision DEC-PHASE13-095
# @category COCKPIT
# @title EVENT STREAM folds repeats into one row ×N, tags the deck's own
#   status SYS, and `f` shows threats only
# @status accepted
# @date 2026-11-29
# @rationale UI/UX review F13: on an idle deck the stream was the deck
#   talking to itself (four identical "Zeek ingest ACTIVE" rows), and the
#   title spent its room on the bus path. stream_rows() merges events with the
#   same severity, source, category and message within STREAM_MERGE_S of the group's
#   newest one into one row with a count; a self-status row is tagged SYS and
#   drawn dim; `f` hides SYS rows and the title counts what is hidden.
STREAM_MERGE_S = 900.0


def event_key(ev: dict[str, Any]) -> tuple:
    """A stable identity for one bus event: its id when it has one."""
    if ev.get("id"):
        return ("id", ev["id"])
    return ("ev", ev.get("ts"), ev.get("source"), ev.get("category"), ev.get("message"))


def stream_rows(events, threats_only: bool = False, merge_s: float = STREAM_MERGE_S) -> list[dict[str, Any]]:
    """EVENT STREAM rows, newest first: [{'ev', 'count', 'oldest_ts', 'sys', 'key'}].

    `ev` is the newest event of its group. Grouping depends only on the
    events, never on the clock, so a frozen snapshot always gives the same
    rows. With threats_only, self-status rows are left out.
    """
    rows: list[dict[str, Any]] = []
    open_groups: dict[tuple, dict[str, Any]] = {}
    for ev in reversed(list(events)):                 # newest first
        sys_row = is_self_status(ev)
        if threats_only and sys_row:
            continue
        # Severity is part of the identity: a repeat that escalates is a new row.
        gk = (ev.get("severity"), ev.get("source"), ev.get("category"), ev.get("message"))
        g = open_groups.get(gk)
        ts = float(ev.get("ts") or 0.0)
        if g is not None and float(g["ev"].get("ts") or 0.0) - ts <= merge_s:
            g["count"] += 1
            g["oldest_ts"] = ts
            continue
        g = {"ev": ev, "count": 1, "oldest_ts": ts, "sys": sys_row, "key": event_key(ev)}
        open_groups[gk] = g
        rows.append(g)
    return rows


def hidden_count(events) -> int:
    """Self-status events the threats-only filter hides."""
    return sum(1 for ev in events if is_self_status(ev))


class StreamView:
    """What EVENT STREAM shows, and what the operator has selected. Pure.

    The renderer calls rows() once per frame with the live buffer; keys and
    clicks call select()/move()/resume(). While paused() the rows come from
    the events that were on screen when the pause began, so nothing moves
    under a selected row, an open detail or a scrolled-back stream.
    """

    def __init__(self) -> None:
        self.threats_only = False
        self.scroll = 0                 # rows back from the newest (0 = live)
        self.drill = False              # detail overlay open
        self.sel_key: tuple | None = None
        self.visible = 0                # rows that fit, as last drawn
        self._last: tuple[list, int] = ([], 0)        # events + seq of the last live frame
        self._frozen: tuple[list, int] | None = None
        self._rows: list[dict[str, Any]] = []

    def paused(self) -> bool:
        return self.sel_key is not None or self.drill or self.scroll > 0

    def rows(self, events, seq: int) -> list[dict[str, Any]]:
        """The rows to draw this frame (all of them; the caller windows by scroll)."""
        if self.paused():
            if self._frozen is None:
                self._frozen = self._last
            evs = self._frozen[0]
        else:
            self._frozen = None
            evs = list(events)
            self._last = (evs, seq)
        self._rows = stream_rows(evs, self.threats_only)
        if self.sel_key is not None and self.index() is None:
            self.sel_key, self.drill = None, False     # its row left (filter): nothing selected
        maxoff = max(0, len(self._rows) - max(1, self.visible))
        self.scroll = max(0, min(self.scroll, maxoff))
        return self._rows

    def new_since_pause(self, seq: int) -> int:
        return max(0, seq - self._frozen[1]) if self._frozen is not None else 0

    def events_shown(self) -> list:
        return self._frozen[0] if self._frozen is not None else self._last[0]

    def index(self) -> int | None:
        for i, r in enumerate(self._rows):
            if r["key"] == self.sel_key:
                return i
        return None

    def selected(self) -> dict[str, Any] | None:
        i = self.index()
        return self._rows[i] if i is not None else None

    def freeze(self) -> None:
        """Pause on what is on screen now (before a selection changes the rows' source)."""
        if self._frozen is None:
            self._frozen = self._last
            self._rows = stream_rows(self._frozen[0], self.threats_only)

    def select_row(self, i: int) -> bool:
        """Select row i of the rows as last drawn (a click on the i-th visible row is scroll + i)."""
        self.freeze()
        if not 0 <= i < len(self._rows):
            return False
        self.sel_key = self._rows[i]["key"]
        return True

    def move(self, step: int) -> bool:
        """Up (-1) / Down (+1): the next row, keeping it on screen."""
        self.freeze()
        if not self._rows:
            return False
        i = self.index()
        i = min(self.scroll, len(self._rows) - 1) if i is None else (i + step) % len(self._rows)
        self.sel_key = self._rows[i]["key"]
        vis = max(1, self.visible)
        if i < self.scroll:
            self.scroll = i
        elif i >= self.scroll + vis:
            self.scroll = i - vis + 1
        return True

    def toggle_threats_only(self) -> None:
        self.threats_only = not self.threats_only
        src = self._frozen[0] if self._frozen is not None else self._last[0]
        self._rows = stream_rows(src, self.threats_only)
        if self.sel_key is not None and self.index() is None:
            self.sel_key, self.drill = None, False

    def resume(self) -> None:
        """Home: back to live — nothing selected, detail closed, scrolled to the newest."""
        self.sel_key, self.drill, self.scroll, self._frozen = None, False, 0, None


def stream_title(view: StreamView, seq: int) -> tuple[str, str]:
    """EVENT STREAM's title after its name: (what is shown and hidden, the pause notice or '')."""
    evs = view.events_shown()
    hid = hidden_count(evs)
    if view.threats_only:
        counts = f"threats only · {hid} self-status hidden (f: show all)"
    else:
        counts = f"{len(evs)} events · {hid} SYS (f: threats only)"
    paused = f"PAUSED · {view.new_since_pause(seq)} new — Home resumes" if view.paused() else ""
    return counts, paused


# #222: the SYSTEMS value before the first status probe has returned. Not
# False (that is DOWN/FAILED) and not None (UNKNOWN, amber): nothing has been
# read yet, so nothing is claimed. QA saw FIREWALL/MESH/R.A.I.N. DOWN and
# NEBULA FAILED in red for ~25 s at launch from the old False defaults.
READING = "reading"


def led_state(name: str, value: Any) -> str:
    """STATE_WORDS['service'] key for a SYSTEMS LED value (True, False, None, "stopped", "not_joined").

    False is FAILED for Nebula (systemd said failed, DEC-PHASE13-075) and DOWN
    for what must always run (the firewall, R.A.I.N.)."""
    if value is True:
        return "running"
    if value in ("stopped", "not_joined", READING):
        return str(value)
    if value is None:
        return "unknown"
    return "failed" if name == "NEBULA" else "down"


VERDICT_MIN_W = 300.0     # F11: the verdict pill is never narrower than this


def shortcuts(n_tabs: int) -> list[tuple[str, str]]:
    """Every Cockpit key, in the order the `?` overlay lists them (F20)."""
    return [
        ("?  or  F1", "this list"),
        ("F2", "Settings drawer (threat posture, R.A.I.N., engine); Esc closes it"),
        ("F3", "Attack Map (browser)"),
        ("F4", "Workbench (browser)"),
        ("F11", "fullscreen on / off"),
        (f"Alt+1 … Alt+{n_tabs}", "jump to a tab; Ctrl+PgUp/PgDn also switch"),
        ("Ctrl+Q", "quit the Cockpit (a stray q or Esc never does)"),
        ("Up / Down", "select an event (the stream pauses)"),
        ("Enter", "open the selected event's detail"),
        ("s / t", "in the detail: squelch 1 h / tune off for good"),
        ("PgUp / PgDn", "scroll the stream (in the detail: page)"),
        ("Home", "resume the live stream"),
        ("Esc", "close the detail, then deselect"),
        ("f", "threats only / everything"),
        ("a", "approve the waiting action (asks first)"),
        ("Tab", "next waiting action"),
    ]


# ---------------------------------------------------------------------------
# Network telemetry
# ---------------------------------------------------------------------------
def read_net_bytes(path: str = "/proc/net/dev") -> tuple[int, int]:
    """Total (rx_bytes, tx_bytes) across all non-loopback interfaces."""
    rx = tx = 0
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh.readlines()[2:]:
                if ":" not in line:
                    continue
                name, rest = line.split(":", 1)
                if name.strip() == "lo":
                    continue
                cols = rest.split()
                if len(cols) >= 9:
                    rx += int(cols[0])
                    tx += int(cols[8])
    except (OSError, ValueError):
        pass
    return rx, tx


class RateTracker:
    """Turn cumulative byte counters into per-second rates with a history."""

    def __init__(self, history: int = 90) -> None:
        self.rx_hist: deque[float] = deque([0.0] * history, maxlen=history)
        self.tx_hist: deque[float] = deque([0.0] * history, maxlen=history)
        self._last: tuple[int, int, float] | None = None
        self.rx_rate = 0.0
        self.tx_rate = 0.0

    def push(self, rx: int, tx: int, now: float) -> None:
        if self._last is not None:
            lrx, ltx, lt = self._last
            dt = max(1e-3, now - lt)
            self.rx_rate = max(0.0, (rx - lrx) / dt)
            self.tx_rate = max(0.0, (tx - ltx) / dt)
            self.rx_hist.append(self.rx_rate)
            self.tx_hist.append(self.tx_rate)
        self._last = (rx, tx, now)


def sparkline_points(values, x: float, y: float, w: float, h: float,
                     vmax: float | None = None) -> list[tuple[float, float]]:
    """Map a series onto a box (x, y, w, h); y grows downward (Cairo).

    Scales to `vmax` (or the series max, min 1.0 so a flat line sits at the
    bottom instead of dividing by zero). Returns [(px, py), ...] left→right.
    """
    vals = list(values)
    if not vals:
        return []
    top = vmax if vmax and vmax > 0 else max(max(vals), 1.0)
    n = len(vals)
    step = w / max(1, n - 1)
    pts = []
    for i, v in enumerate(vals):
        frac = min(1.0, max(0.0, v / top))
        pts.append((x + i * step, y + h - frac * h))
    return pts


def fmt_rate(bps: float) -> str:
    """Human-readable bytes/s: 0 B/s, 12.3 kB/s, 4.5 MB/s."""
    if bps < 1024:
        return f"{int(bps)} B/s"
    if bps < 1024 ** 2:
        return f"{bps / 1024:.1f} kB/s"
    return f"{bps / 1024 ** 2:.2f} MB/s"


def fmt_age(seconds: float) -> str:
    """Compact age: 3s, 4m, 2h."""
    s = max(0, int(seconds))
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m"
    return f"{s // 3600}h"


# ---------------------------------------------------------------------------
# System status (all non-privileged)
# ---------------------------------------------------------------------------
def service_active(unit: str) -> bool:
    """True if systemctl reports the unit active. Safe when systemctl is absent."""
    if shutil.which("systemctl") is None:
        return False
    try:
        out = subprocess.run(["systemctl", "is-active", unit],
                             capture_output=True, text=True, timeout=3)
        return out.stdout.strip() == "active"
    except (OSError, subprocess.SubprocessError):
        return False


def service_state(unit: str) -> str:
    """`systemctl is-active` verbatim: active, inactive, failed, activating, …;
    "unknown" when it cannot be asked.

    inactive after a clean stop and failed after a crash are different facts:
    `nebula stop` (DEC-PHASE13-070) leaves nebula-runtime inactive, and a
    service the operator stopped on purpose is not an alarm (DEC-PHASE13-075).
    """
    if shutil.which("systemctl") is None:
        return "unknown"
    try:
        out = subprocess.run(["systemctl", "is-active", unit],
                             capture_output=True, text=True, timeout=3, check=False)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def stopped_or_up(state: str):
    """SYSTEMS LED value: True up, "stopped" deliberately stopped, False down/failed.

    @decision DEC-PHASE13-075
    @title A service stopped on purpose is shown STOPPED, not DOWN
    @status accepted
    @rationale With `nebula stop` and the Orion Tools start/stop switches
      (DEC-PHASE13-070/073), stopping Nebula is an operator action. LIVE and
      Awareness drew it red "DOWN", the same as a crash, which teaches the
      operator to ignore red. systemd already tells the two apart: a clean
      stop leaves the unit "inactive", a crash leaves it "failed". Only
      "failed" (or anything else unexpected) is red.
    """
    if state == "active":
        return True
    return "stopped" if state == "inactive" else False


def process_running(name: str) -> bool:
    """True if a process whose cmdline contains `name` exists (pgrep -f)."""
    if shutil.which("pgrep") is None:
        return False
    try:
        out = subprocess.run(["pgrep", "-f", name], capture_output=True, text=True, timeout=3)
        return out.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def posture_tier(path: Path = POSTURE_FILE) -> str:
    """Current threat-posture tier id ('0','1','2'); '0' if unset."""
    try:
        v = Path(path).read_text(encoding="utf-8").strip()
        return v if v in ("0", "1", "2") else "0"
    except OSError:
        return "0"


# The tier's words, once (F10). TIER_LABEL is the long form the settings
# drawer, its toasts and the sensor tiles use (posture_data.TIER_LABEL is this
# dict); POSTURE_LABEL is the header pill's short form. orionx-postured runs as
# root without this module and keeps a literal copy, held equal by
# tests/unit/test_cockpit_ux_review.py.
TIER_NAMES = {"0": ("Passive", ""), "1": ("Active", " Monitoring"), "2": ("Deception", "")}
TIER_LABEL = {t: f"Tier {t} · {w}{rest}" for t, (w, rest) in TIER_NAMES.items()}
POSTURE_LABEL = {t: f"TIER {t} · {w.upper()}" for t, (w, _rest) in TIER_NAMES.items()}


def posture_status(path: Path = POSTURE_STATUS_FILE) -> dict[str, Any]:
    """Enforcement status from orionx-postured; {} if the daemon is not running."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def sensors_off_by_hand(status: dict[str, Any] | None) -> list[str]:
    """Sensors the operator stopped by hand (Orion Tools) under a tier that runs them (#222).

    orionx-postured publishes sensors.<name>.source "manual" and wanted False
    for a hand stop (DEC-PHASE13-073). At Tier 0 nothing runs, so nothing is
    "off by hand" there.
    """
    status = status or {}
    if str(status.get("tier", "0")) == "0":
        return []
    return [name for name, sn in sorted((status.get("sensors") or {}).items())
            if isinstance(sn, dict) and sn.get("source") == "manual" and not sn.get("wanted")]


def posture_badge(tier: str, status: dict[str, Any] | None = None) -> tuple[str, str]:
    """(label, state) for the header badge, where state is ok|warn|blind.

    'blind' is the honest answer for a tier that promises IDS coverage while
    Suricata has no threat rules: the badge must not read like everything is
    fine when nothing can be detected. 'warn' means the daemon that enforces
    the tier is not reporting at all, so the badge is a wish, not a fact, or
    (F3) Tier 2 is enforced without its decoys armed.
    """
    label = POSTURE_LABEL.get(tier, POSTURE_LABEL["0"])
    status = status or {}
    if tier == "0":
        return label, "ok"
    if not status:
        return label + "  ⚠ UNENFORCED", "warn"
    if status.get("ids_expected") and not status.get("rules_usable", False):
        return label + "  ⚠ NO IDS RULES", "blind"
    # DEC-PHASE13-110: while the daemon is applying the tier (its loop is
    # blocked in a start) or systemd says the engine is activating, the IDS
    # is STARTING, not DOWN; 'pending' is amber, never BLIND.
    if status.get("ids_expected") and not status.get("ids_active", False):
        if ids_starting(status):
            return label + "  … IDS STARTING", "pending"
        return label + "  ⚠ IDS DOWN", "warn"
    if tier == "2" and not status.get("deception_armed", False):
        if status.get("applying"):
            return label + "  … ARMING DECOYS", "pending"
        return label + "  ⚠ DECEPTION NOT ARMED", "warn"
    # #222: QA stopped a sensor by hand at Tier 1 and the pill still read
    # "TIER 1 · ACTIVE". A hand stop is a choice, not a fault (DEC-PHASE13-075):
    # amber, never red, and never BLIND.
    off = sensors_off_by_hand(dict(status, tier=tier))
    if off:
        return label + "  · " + " ".join(n.upper() for n in off) + " OFF", "pending"
    return label, "ok"


# @decision DEC-PHASE13-110
# @title A tier being applied reads STARTING, not IDS DOWN, and a warning toast
#   is withdrawn when its condition clears
# @status accepted
# @date 2026-11-29
# @category COCKPIT
# @rationale QA on the v3.2.0 candidate (QEMU, 1296c1b): right after selecting
#   Tier 1, Settings said "⚠ Tier 1 · Active Monitoring selected but IDS DOWN"
#   in red and toasted it; the toast was still up 2.5 min after Suricata was
#   capturing, because error toasts stay until dismissed (DEC-PHASE12-074).
#   orionx-postured publishes applying=true before its blocking start and
#   systemd says activating, so the deck knows the IDS is on its way up. The
#   badge now says "… IDS STARTING" (state pending: amber in the header, never
#   BLIND in the deck verdict; Tier 2's decoys "… ARMING DECOYS"), the
#   drawer's verdict stays pending so nothing is toasted until the result,
#   and when a warning the drawer did toast clears, ux.resolve() replaces it
#   with the resolved line if it is still on screen (and only logs it if a
#   newer toast is showing). IDS DOWN remains for a wanted IDS that is
#   neither applying nor activating: failed, or stopped behind the daemon.
def ids_starting(status: dict[str, Any] | None) -> bool:
    """Is Suricata on its way up rather than down? (DEC-PHASE13-110). Pure.

    True while orionx-postured is applying (it publishes applying=true before a
    blocking start) or while systemd reports suricata.service activating or
    reloading. Bounded: applying is bounded by posture_data.APPLY_STALE_AFTER
    and activating by the unit's own TimeoutStartSec, after which the state is
    failed and the badge says IDS DOWN."""
    status = status or {}
    if status.get("applying"):
        return True
    sn = ((status.get("sensors") or {}).get("suricata") or {})
    return isinstance(sn, dict) and str(sn.get("state") or "") in ("activating", "reloading")


_BADGE_WHY = {"UNENFORCED": "orionx-postured is not reporting: nothing enforces the tier",
              "NO IDS RULES": "IDS has no rules", "IDS DOWN": "IDS is not running",
              "DECEPTION NOT ARMED": "Tier 2 decoys are not armed"}
# The badge's words for a state that is on its way, not wrong (DEC-PHASE13-110).
_BADGE_MARKS = ("⚠", "…")


def _badge_tail(label: str) -> str:
    for mark in _BADGE_MARKS:
        if mark in label:
            return label.split(mark, 1)[-1].strip()
    return ""


def posture_header(requested: str, status: dict[str, Any] | None, fresh: bool,
                   request_state: str = "") -> dict[str, str]:
    """What the header's tier pill says (F3): the ENFORCED tier, never just the request.

    `requested` is the request file, `status` orionx-postured's status and
    `fresh` whether it is current (posture_data.is_fresh, the one staleness
    rule). `request_state` is posture_data.verdict()'s state for the request;
    "not-enforced" turns a pending request into a warning. Returns
    {'label', 'state' (ok|pending|warn|blind), 'enforced', 'requested', 'why'}:
    `why` is the BLIND verdict's detail, '' when the tier is fine.

    QEMU, 2026-11-29: with the daemon enforcing Tier 0 the pill read
    "TIER 1 · ACTIVE", because it drew the request file.
    """
    status = status or {}
    requested = requested if requested in POSTURE_LABEL else "0"
    have = str(status.get("tier", "")) if fresh else ""
    if have in POSTURE_LABEL:
        label, state = posture_badge(have, status)
        why = _BADGE_WHY.get(_badge_tail(label), "") if state in ("warn", "blind") else ""
        if requested != have:
            label = f"{label} → {requested} requested"
            if state in ("ok", "pending"):
                state = "warn" if request_state == "not-enforced" else "pending"
                if state == "warn":
                    why = f"Tier {requested} requested, not enforced"
        return {"label": label, "state": state, "enforced": have, "requested": requested, "why": why}
    # No current status: nothing confirms what is enforced. Tier 0 needs
    # nothing from the daemon; any other request is a wish (UNENFORCED).
    label, state = posture_badge(requested, {})
    why = _BADGE_WHY["UNENFORCED"] if state != "ok" else ""
    return {"label": label, "state": state, "enforced": "" if state != "ok" else requested,
            "requested": requested, "why": why}


def lerp(a: float, b: float, t: float) -> float:
    """Linear interpolation used for smooth needle/bar animation."""
    return a + (b - a) * max(0.0, min(1.0, t))


def now() -> float:
    return time.time()


__all__ = [
    "EMBER", "EMBER_DIM", "CYAN", "GREEN", "AMBER", "RED", "DIM", "BG_TOP", "BG_BOTTOM", "GRID",
    "SEVERITY_COLOR", "SEVERITY_WEIGHT", "SEVERITIES", "EVENT_LOG", "POSTURE_FILE",
    "parse_event", "EventTail", "pressure", "pressure_color", "read_net_bytes", "RateTracker",
    "sparkline_points", "fmt_rate", "fmt_age", "service_active", "process_running",
    "posture_tier", "POSTURE_LABEL", "TIER_LABEL", "POSTURE_STATUS_FILE", "posture_status",
    "posture_badge", "posture_header", "lerp", "now", "math", "HEX", "STATE_WORDS",
]

# ---------------------------------------------------------------------------
# Defensive / deceptive actions (DEC-PHASE12-029)
#
# The auto-healing engine (DEC-PHASE12-023) parks an action as "pending" when
# the operator set that action class to `confirm`. Until now the only way to
# see or approve one was `orionx-heal pending` / `orionx-heal confirm <id>` on
# a terminal — which means the deck could be holding a blocked-IP decision
# while the Cockpit, the thing the operator is actually watching, showed
# nothing about it. These readers put that state on the dashboard.
#
# Reading is best-effort and never raises. The chain itself is root:0600, so
# the Cockpit reads heald's world-readable snapshot (DEC-PHASE12-065).
# ---------------------------------------------------------------------------

# @decision DEC-PHASE12-065
# @title The Cockpit reads healing state ONLY from heald's published snapshot
# @status accepted
# @rationale QA round 1 (python.md P1-1, P1-2). The Cockpit replayed the
#   root:0600 hash chain itself. It could never open it as orionx-operator, and
#   when it could (tests) it matched `status == "active"`, a value the engine
#   never writes (it writes kind="applied"), so IN FORCE stayed empty while the
#   deck was blocking a host. A second replay of the chain is a second
#   authority. orionx-heald (root) now publishes /run/orionx/healing-status.json
#   (0644, atomic) from the engine's own replay; that is the only thing read
#   here. A missing, corrupt or stale (>30 s) snapshot is "state unknown —
#   orionx-heald not publishing", never an empty list: "nothing pending" and "I
#   could not look" must not look the same on a defensive dashboard.
HEAL_STATUS = Path(os.environ.get("ORIONX_HEALING_STATUS", "/run/orionx/healing-status.json"))
HEAL_STALE_AFTER = 30.0


def _f(v: Any) -> float | None:
    try:
        return None if v is None or isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        return None


def _heal_rec(r: Any, ts_key: str) -> dict[str, Any] | None:
    if not isinstance(r, dict) or not str(r.get("id", "")).strip():
        return None
    out = {"id": str(r["id"]), "action": str(r.get("action", "?")),
           "target": str(r.get("target", "?")), ts_key: _f(r.get(ts_key))}
    if ts_key == "applied_ts":
        out["expires_ts"] = _f(r.get("expires_ts"))
    return out


def healing_actions(path: Path = HEAL_STATUS, now: float | None = None,
                    stale_after: float = HEAL_STALE_AFTER) -> dict[str, Any]:
    """Healing state from orionx-heald's snapshot. Never raises.

    Returns {'readable', 'pending', 'active', 'reason', 'age', 'chain_ok'}.
    `readable` False means the panel must say "state unknown — <reason>".
    """
    now = time.time() if now is None else now
    out: dict[str, Any] = {"readable": False, "pending": [], "active": [],
                           "reason": "", "age": None, "chain_ok": None}
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        out["reason"] = f"orionx-heald not publishing ({path} missing)"
        return out
    except OSError as exc:
        out["reason"] = f"orionx-heald snapshot unreadable ({exc.strerror or exc})"
        return out
    except ValueError:
        out["reason"] = "orionx-heald snapshot is not valid JSON"
        return out
    if not isinstance(data, dict) or _f(data.get("ts")) is None:
        out["reason"] = "orionx-heald snapshot has no timestamp"
        return out
    age = max(0.0, now - float(data["ts"]))
    out["age"] = age
    out["chain_ok"] = data.get("chain_ok") if isinstance(data.get("chain_ok"), bool) else None
    if age > stale_after:
        out["reason"] = f"orionx-heald not publishing (snapshot {age:.0f} s old)"
        return out
    if data.get("error") and out["chain_ok"] is not True:
        out["reason"] = f"orionx-heald reports: {str(data['error'])[:100]}"
        return out
    if data.get("error"):
        # chain verified: the actions are real; carry heald's warning alongside (QA round 2, P3-1)
        out["warning"] = str(data["error"])[:100]
    pend = [x for x in (_heal_rec(r, "proposed_ts") for r in data.get("pending") or []) if x]
    act = [x for x in (_heal_rec(r, "applied_ts") for r in data.get("in_force") or []) if x]
    pend.sort(key=lambda r: r["proposed_ts"] or 0.0, reverse=True)
    act.sort(key=lambda r: r["applied_ts"] or 0.0, reverse=True)
    # DEC-PHASE13-041: suggestions and the consent heald acts on, from the same file.
    prop = [x for x in (_heal_proposal(r) for r in data.get("proposed") or []) if x]
    prop.sort(key=lambda r: r["ts"] or 0.0, reverse=True)
    aut = data.get("autonomy")
    out.update(readable=True, pending=pend, active=act, proposed=prop,
               proposed_window=_f(data.get("proposed_window")),
               autonomy=({str(k): str(v) for k, v in aut.items()} if isinstance(aut, dict) else None))
    return out


def _heal_proposal(r: Any) -> dict[str, Any] | None:
    if not isinstance(r, dict) or not str(r.get("action", "")).strip():
        return None
    try:
        count = max(1, int(r.get("count", 1)))
    except (TypeError, ValueError):
        count = 1
    return {"action": str(r["action"]), "target": str(r.get("target", "")),
            "ts": _f(r.get("ts")), "count": count, "level": str(r.get("level", "")),
            "reason": str(r.get("reason", ""))[:200],
            "event_id": str(r["event_id"]) if r.get("event_id") else None}


# ---------------------------------------------------------------------------
# Recent attack sources (#126, DEC-PHASE13-041) — pewpew_feed is the authority.
# The Attack Map and this pane aggregate the SAME bus events with the SAME
# function, so they cannot disagree about who is hitting the deck. The import
# has no fallback on purpose: scripts/osint sits beside scripts/cockpit both
# in the repo and at /opt/orionx/scripts on the image, and a silent fallback
# would be a second aggregation the day the path moved.
# ---------------------------------------------------------------------------
_OSINT_DIR = str(Path(__file__).resolve().parent.parent / "osint")
if _OSINT_DIR not in sys.path:
    sys.path.insert(0, _OSINT_DIR)
import pewpew_feed as _pewpew  # noqa: E402

SOURCES_MAX = 4
SOURCE_FIELDS = ("ip", "events", "last_seen", "max_severity", "detectors", "tools")


def attack_sources(events, now: float | None = None) -> dict[str, Any]:
    """The pane's SOURCES block: pewpew_feed.build_feed over the Cockpit's buffer.

    `events` are EventTail's parsed events; they are re-serialised to bus
    lines so build_feed reads exactly what it reads from the bus. Returns
    {'rows' (the first SOURCES_MAX sources, SOURCE_FIELDS only, in the feed's
    order), 'total', 'window', 'held' (events the buffer held)}.
    """
    events = list(events)
    feed = _pewpew.build_feed((json.dumps(e, default=str) for e in events),
                              now=time.time() if now is None else now)
    rows = [{k: s.get(k) for k in SOURCE_FIELDS} for s in feed["sources"][:SOURCES_MAX]]
    # "all" (#202): every source, compactly, for the active/new counts the
    # header verdict and the pane title show (rows stays the drawn subset).
    every = [{"ip": s.get("ip"), "last_seen": s.get("last_seen"), "events": s.get("events")}
             for s in feed["sources"]]
    return {"rows": rows, "total": len(feed["sources"]), "all": every,
            "window": float(feed["window_seconds"]), "held": len(events)}


def _mins(seconds: float | None) -> str:
    return f"{(seconds or 0) / 60:.0f} min"


def _source_line(s: dict[str, Any], now: float) -> str:
    sev = SEVERITY_TAG.get(str(s.get("max_severity")), "?")
    seen = fmt_age(now - float(s.get("last_seen") or now))
    who = ",".join(s.get("detectors") or []) or "?"
    tools = s.get("tools") or []
    return (f"{s.get('ip', '?')}  {sev}  {s.get('events', 0)} ev  {seen} ago  {who}"
            + (f" · {','.join(tools)}" if tools else ""))


def actions_pane(heal: dict[str, Any], sources: dict[str, Any] | None,
                 now: float | None = None) -> list[dict[str, str]]:
    """Every line of DEFENSIVE ACTIONS, in draw order (#126). Pure.

    Each row is {'kind', 'tone', 'label', 'text'}: kind is 'line', or
    'approve' (the renderer draws the APPROVE button for heal['pending'] there);
    tone is one of red/amber/text/dim; a non-empty label is drawn bold before
    the text. Healing rows come only from the heald snapshot (healing_actions),
    SOURCES rows only from attack_sources. The pane is never blank: each reason
    it has nothing to show is its own line.
    """
    now = time.time() if now is None else now
    rows: list[dict[str, str]] = []

    def add(text: str, tone: str = "text", label: str = "", kind: str = "line", tip: str = "") -> None:
        rows.append({"kind": kind, "tone": tone, "label": label, "text": text, "tip": tip})

    if not heal.get("readable", False):
        # "no pending actions" and "I could not look" must not look the same.
        add("state unknown — " + (heal.get("reason") or "no snapshot"), "amber")
        add("check: systemctl status orionx-heald  ·  sudo orionx-heal status", "dim")
    else:
        pend = heal.get("pending") or []
        act = heal.get("active") or []
        prop = heal.get("proposed") or []
        win = _mins(heal.get("proposed_window") or 1800.0)
        if heal.get("chain_ok") is False:
            add("⚠ audit chain does not verify — sudo orionx-heal verify", "red", kind="line")
        if pend:
            add("", "red", f"AWAITING APPROVAL ({len(pend)})")
            add("", "red", kind="approve")
        elif act or prop:
            add("nothing awaiting approval", "dim")
        for i, rec in enumerate(act):
            exp = rec.get("expires_ts")
            left = f"  (reverts in {fmt_age(exp - now)})" if exp and exp > now else ""
            add(f"{action_words(rec.get('action', '?'), rec.get('target', ''))}{left}", "text",
                f"IN FORCE ({len(act)}): " if i == 0 else "• ", tip=action_tip(rec))
        for i, rec in enumerate(prop):
            times = f" ×{rec['count']}" if rec.get("count", 1) > 1 else ""
            seen = fmt_age(now - rec["ts"]) + " ago" if rec.get("ts") else "?"
            add(f"{action_words(rec['action'], rec['target'])}{times}  · {seen}", "amber",
                f"SUGGESTED ({len(prop)}): " if i == 0 else "• ", tip=action_tip(rec))
            if i == 0:
                add(f"run: sudo orionx-heal run {rec['action']}"
                    + (f" --target {rec['target']}" if rec["target"] else ""), "dim")
        aut = heal.get("autonomy")
        all_off = isinstance(aut, dict) and bool(aut) and all(v == "off" for v in aut.values())
        if not (pend or act or prop):
            add("nothing awaiting approval, in force or suggested", "dim")
            if all_off:
                # #201: consent is set in the Settings drawer; the command is the writer.
                # Grey (F9): off is the shipped default, not a fault.
                add("autonomy is OFF for every action class — Settings (F2) → Engine, "
                    "or: orionx-heal autonomy CLASS propose", "dim")
            else:
                add(f"no bus event met a healing trigger in the last {win}", "dim")

    if sources is None:
        add("SOURCES: event buffer not read yet", "dim")
    elif not sources.get("rows"):
        add(f"SOURCES: no attributed source in the last {_mins(sources.get('window'))} "
            f"({sources.get('held', 0)} bus events held)", "dim")
    else:
        # Header on its own line: a source row is long enough without sharing it.
        add("", "text", f"SOURCES ({sources['total']}, last {_mins(sources.get('window'))})")
        for s in sources["rows"]:
            add(_source_line(s, now), "text", "• ")
        more = sources["total"] - len(sources["rows"])
        if more > 0:
            add(f"+{more} more — the Attack Map ↗ (in this pane's title) lists all", "dim")
    return rows


def tune_args(ev: dict[str, Any], mode: str) -> list[str] | None:
    """orionx-tune argv for this event, or None if it is not tunable. Pure.

    Only IDS events from an engine carry a sid or a Zeek note; anything else
    (a health warning, a scan from scanwatch) has nothing to tune. The source
    address is included so a squelch is as narrow as the evidence: this
    signature FROM THIS HOST, not this signature from everyone.
    """
    if mode not in ("squelch", "tune"):
        return None
    d = ev.get("detail") or {}
    src = str(ev.get("source", ""))
    args = ["orionx-tune", mode]
    if src == "suricata" or d.get("sid") is not None:
        sid = d.get("sid")
        if sid is None:
            m = re.search(r"\bsid:(\d+)\b", str(ev.get("message", "")))
            sid = int(m.group(1)) if m else None
        if sid is None:
            return None
        args += ["--sid", str(int(sid))]
        if d.get("signature"):
            args += ["--signature", str(d["signature"])[:120]]
    elif src == "zeek" and d.get("note"):
        args += ["--note", str(d["note"])]
    else:
        return None
    if d.get("src_ip"):
        args += ["--src", str(d["src_ip"])]
    args += ["--reason", "from the Cockpit drill-down"]
    return args


def tune_event(ev: dict[str, Any], mode: str) -> tuple[bool, str]:
    """Run orionx-tune for this event. Returns (ok, the CLI's own words), which
    include whether the rule survives a reboot (DEC-PHASE12-050)."""
    args = tune_args(ev, mode)
    if args is None:
        return False, "not tunable: no IDS signature or Zeek note on this event"
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=6.0, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"orionx-tune failed: {exc}"
    out = tune_message((r.stdout or "") + "\n" + (r.stderr or ""))
    return r.returncode == 0, out or f"orionx-tune exit {r.returncode}"


def tune_message(text: str) -> str:
    """orionx-tune's own lines, the reboot verdict FIRST (UX-10 / python.md P2-1).

    The lines used to be joined into one string and cut at 160 chars; the
    'survives reboot' verdict — the point of DEC-PHASE12-050 — started at
    char ~134 and was the part that got cut. Lines are kept, not joined.
    """
    lines = [" ".join(ln.split()) for ln in (text or "").splitlines() if ln.strip()]
    first = [ln for ln in lines if ln.lower().startswith("survives reboot")]
    return "\n".join(first + [ln for ln in lines if ln not in first])


# ---------------------------------------------------------------------------
# LIVE layout and text fitting (DEC-PHASE12-073) — pure, so the 1366x768
# reference deck can be proven in CI, not eyeballed.
# ---------------------------------------------------------------------------
# @decision DEC-PHASE12-073
# @title The LIVE tab is laid out by a pure function and every string is fitted to its box
# @status accepted
# @rationale ux.md UX-10/16..23: at 1366x768 the window was taller than the
#   screen, SYSTEMS labels fell 13 px below their panel, stream messages were
#   clipped mid-word at ~63 chars with no ellipsis, the header hostname could
#   overdraw the posture badge, the drill-down cut values at 74 chars, faded
#   rows fell to ~2.4:1 contrast and severity was colour-only. live_layout()
#   gives SYSTEMS a floor and lets the gauge absorb the rest; ellipsize()
#   measures with the real font (the caller passes cairo's text_extents); the
#   minimum font size is MIN_FONT; fade never drops below FADE_FLOOR; every
#   row carries a severity word.
MIN_FONT = 11.0
# F12 (UI/UX review): 0.6 took DIM text to 2.87:1 on the panel. Text fades to
# no less than 0.85 (5.0:1); the severity dot carries the age (DOT_FADE_FLOOR).
FADE_FLOOR = 0.85
DOT_FADE_FLOOR = 0.3
SEVERITY_TAG = {"info": "INFO", "notice": "NOTE", "warning": "WARN", "critical": "CRIT"}
SYSTEMS_MIN_H = 90


# The status strip above the tabs (#105, DEC-PHASE13-020). It used to be the
# top 58 px of the LIVE canvas, which is why no other tab had it.
HEADER_H = 58


TASKS_H = 34    # #202: the TASKS strip, only while something runs


def live_layout(W: float, H: float, pad: int = 16,
                deck_h: int = 118, tasks_h: int = 0) -> dict[str, tuple[float, float, float, float]]:
    """Panel rectangles (x, y, w, h) for a W x H LIVE drawing area.

    With tasks_h > 0 a full-width "tasks" strip sits on top and the panels
    below share what is left; with 0 the layout is exactly as before.
    """
    tasks = {}
    if tasks_h > 0:
        tasks = {"tasks": (pad, pad, W - 2 * pad, tasks_h)}
    body_y = pad + (tasks_h + pad if tasks_h > 0 else 0)
    body_h = max(0, H - pad - body_y)
    left_w = int(W * 0.58) - pad
    out = {
        "events": (pad, body_y, left_w, max(0, body_h - deck_h - pad)),
        "deck": (pad, body_y + body_h - deck_h, left_w, deck_h),
    }
    rx = pad + left_w + pad
    rw = W - rx - pad
    avail = max(0, body_h - pad * 3)
    a_h = int(avail * 0.36)   # #126: SUGGESTED + SOURCES joined the pane
    n_h = int(avail * 0.18)
    s_h = max(SYSTEMS_MIN_H, int(avail * 0.17))
    g_h = max(0, avail - a_h - n_h - s_h)
    y = body_y
    for name, h in (("actions", a_h), ("gauge", g_h), ("net", n_h), ("systems", s_h)):
        out[name] = (rx, y, rw, h)
        y += h + pad
    out.update(tasks)
    return out


# ---------------------------------------------------------------------------
# #124 — the Attack Map from the Cockpit.
# @decision DEC-PHASE13-026
# @category COCKPIT
# @title A click on THREAT PRESSURE or DEFENSIVE ACTIONS opens the Attack Map (orionx-osint --page pewpew), detached
# @status accepted
# @rationale The owner asked for the Attack Map inside the Cockpit, or at least
#   one click away. Embedding means WebKitGTK: a browser engine inside a Cairo
#   window that must stay thread-free and cheap on Bay Trail (module header).
#   The map already has a launcher that reuses a running osint server and
#   opens Firefox in its own profile (DEC-PHASE12-142); the Cockpit spawns
#   exactly that, in its own session so closing the Cockpit does not kill it.
#   Resolution is a pure function of the layout the frame was drawn with, so
#   clicks and pixels cannot disagree. The APPROVE button keeps precedence.
#
#   Decision Log entry as hand-written on 2026-10-27 (merged into this block
#   by #97, which made the block the authority): A click on THREAT PRESSURE or
#   DEFENSIVE ACTIONS opens the Attack Map by spawning `orionx-osint --page
#   pewpew` detached (`cockpit_lib.open_attack_map`); clicks resolve with the
#   pure `panel_at()` against the layout the frame was drawn with; APPROVE
#   keeps precedence. Not embedded. #124. Embedding needs WebKitGTK inside a
#   Cairo window that must stay thread-free and cheap on Bay Trail; the map
#   already has a launcher that reuses the running osint server and the
#   dedicated Firefox profile (DEC-PHASE12-142).
# ---------------------------------------------------------------------------
# F16 (UI/UX review): DEFENSIVE ACTIONS no longer opens the browser on a
# click anywhere in it (it hid the Cockpit under Firefox when the operator
# was reading the pane); its title carries an explicit "Attack Map ↗" link.
ATTACK_MAP_PANELS = ("gauge",)
ATTACK_MAP_LINK = "Attack Map ↗"
ATTACK_MAP_ARGV = ("orionx-osint", "--page", "pewpew")


def panel_at(lay: dict[str, tuple[float, float, float, float]],
             x: float, y: float) -> str | None:
    """Name of the live_layout() panel containing (x, y), or None."""
    for name, (px, py, pw, ph) in lay.items():
        if pw > 0 and ph > 0 and px <= x <= px + pw and py <= y <= py + ph:
            return name
    return None


def open_attack_map(spawn=subprocess.Popen, which=shutil.which) -> tuple[bool, str]:
    """Launch the Attack Map detached. Returns (ok, toast text)."""
    if not which(ATTACK_MAP_ARGV[0]):
        return False, f"\u2717 Attack Map: {ATTACK_MAP_ARGV[0]} is not installed on this deck"
    try:
        spawn(list(ATTACK_MAP_ARGV), stdout=subprocess.DEVNULL,
              stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as exc:
        return False, f"\u2717 Attack Map could not start: {exc}"
    return True, "opening the Attack Map in the browser\u2026"


def ellipsize(text: str, max_w: float, measure) -> str:
    """Longest prefix of `text` (+ '…') whose measured width fits `max_w`."""
    if measure(text) <= max_w:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if measure(text[:mid].rstrip() + "…") <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return (text[:lo].rstrip() + "…") if lo else ""


def fade_for(age: float, floor: float = FADE_FLOOR) -> float:
    """Row brightness by age; never below `floor` (age is in its own column)."""
    return max(floor, 1.0 - min(max(age, 0.0), 600.0) / 600.0 * (1.0 - floor))


def fit_host_ip(host: str, ip: str, max_w: float, measure) -> str:
    """'host · ip' fitted to max_w: the hostname is ellipsised first, the address last (F11)."""
    host, ip = str(host or ""), str(ip or "")
    full = " · ".join(x for x in (host, ip) if x)
    if measure(full) <= max_w or not (host and ip):
        return ellipsize(full, max_w, measure)
    tail = " · " + ip
    room = max_w - measure(tail)
    short = ellipsize(host, room, measure) if room > 0 else ""
    if short and short != "…":
        return short + tail
    return ellipsize(ip, max_w, measure)


def mesh_state(summary_state: str, wg_up: bool) -> str:
    """STATE_WORDS['service'] key for the mesh (F9): a mesh nobody joined is NOT JOINED (grey).

    mesh_data.mesh_summary's 'down' is "not joined"; no snapshot with no wg0
    is the same fact on a deck where the mesh was never set up. No snapshot
    while wg0 is up, or a stale one, is genuinely unknown.
    """
    if summary_state == "active":
        return "running"
    if summary_state == "down" or (summary_state == "no-snapshot" and not wg_up):
        return "not_joined"
    return "unknown"


def source_label(ev: dict[str, Any]) -> str:
    """The event row's source/category cell.

    `SELF ` prefixes the deck's own traffic (DEC-PHASE12-051) and the
    producer-named tool follows a middle dot (DEC-PHASE13-040), e.g.
    `suricata/ids·nmap`. One cell, so the row stays one line; the drill-down
    carries the confidence. No tool named means no suffix, not a guess.
    """
    d = ev.get("detail") or {}
    tag = "SELF " if d.get("origin") == "self" else ""
    tool = d.get("tool")
    suffix = f"·{tool}" if isinstance(tool, str) and tool else ""
    return f"{tag}{ev.get('source', '')}/{ev.get('category', '')}{suffix}"


def drill_rows(ev: dict[str, Any], chars: int) -> list[tuple[str, str]]:
    """Every (label, text) row of the drill-down, values wrapped — never cut (UX-19)."""
    import textwrap  # noqa: PLC0415
    chars = max(20, int(chars))
    rows: list[tuple[str, str]] = []
    for i, line in enumerate(textwrap.wrap(str(ev.get("message", "")), width=chars + 18) or [""]):
        rows.append(("message" if i == 0 else "", line))
    d = ev.get("detail") or {}
    order = ["src_ip", "dest_ip", "signature", "sid", "technique", "tool", "tool_conf",
             "scan_kind", "scan_order", "distinct_ports", "window_seconds", "protocols",
             "latest_dport", "detector", "evidence", "triggering_rule", "ports_seen"]
    for k in [k for k in order if k in d] + [k for k in sorted(d) if k not in order]:
        v = d[k]
        label = "full evidence" if k == "_full" else k.replace("_", " ")
        if isinstance(v, list):
            v = ", ".join(str(i) for i in v)
        for i, part in enumerate(textwrap.wrap(str(v), width=chars, break_long_words=True) or [""]):
            rows.append((label if i == 0 else "", part))
    return rows


# @decision DEC-PHASE13-225
# @category COCKPIT
# @title APPROVE confirms through `sudo -n /usr/bin/orionx-heal confirm ID`, the command the operator's sudoers already allows
# @status accepted
# @rationale #286: on the v3.5.0 ISO the Cockpit ran plain `orionx-heal
#   confirm <id>` as the operator. The ledger in /var/lib/orionx/healing is
#   root:0600, so the CLI saw an empty chain and every Approve answered "not
#   approved (no action … in the ledger) — run: sudo orionx-heal confirm …".
#   The button never worked. orionx-operator.sudoers.in already lists
#   `/usr/bin/orionx-heal ^confirm [0-9a-f]*$` without a password
#   (DEC-PHASE13-123), and before the wizard sets a password live-config's
#   NOPASSWD: ALL covers it, so the Cockpit asks sudo for exactly that line.
#   `-n` never prompts: a GUI has no terminal, and a hung sudo would hold the
#   worker thread. The id is checked against the same hex pattern first, so
#   the argv can only ever match the allowlisted form. If sudo still refuses
#   (an older sudoers drop-in, or a different account), the toast says so and
#   gives the command to run by hand, as before; a refusal is never reported
#   as an approval.
_ACTION_ID = re.compile(r"[0-9a-f]{4,64}")
HEAL_BIN = "/usr/bin/orionx-heal"


def approve_action(action_id: str, run=None) -> tuple[bool, str]:
    """Approve one pending action. Returns (ok, human-readable outcome).

    Privilege is the interesting case: the chain is root-owned and the Cockpit
    is not root, so it asks sudo, non-interactively, for the one allowlisted
    command (DEC-PHASE13-225). If that is refused we return the exact command
    for the operator to run rather than failing silently — an approval that
    quietly did nothing is indistinguishable from one that worked, and this
    button arms real defensive actions. `run` is injectable for tests.
    """
    aid = str(action_id).strip()
    if not aid:
        return False, "no action selected"
    if not _ACTION_ID.fullmatch(aid):
        return False, f"not approved: {aid[:40]!r} is not an action id"
    run = run or _sudo_heal
    rc, out = run(["confirm", aid])
    if rc == 0:
        return True, f"approved {aid}"
    if rc == 127:
        return False, "orionx-heal not found"
    text = (out or "").strip()
    if "password is required" in text or "a terminal is required" in text:
        why = "sudo needs your password"
    else:
        tail = text.splitlines()
        why = tail[-1][:80] if tail else f"exit {rc}"
    return False, f"not approved ({why}) — run: sudo orionx-heal confirm {aid}"


def _sudo_heal(args: list[str], timeout: float = 8.0) -> tuple[int, str]:
    """`sudo -n /usr/bin/orionx-heal ARGS`, returning (rc, combined output). Never raises."""
    if not os.path.exists(HEAL_BIN):
        return 127, ""
    try:
        r = subprocess.run(["sudo", "-n", HEAL_BIN, *args], capture_output=True,
                           text=True, timeout=timeout, check=False)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except FileNotFoundError:
        return 127, ""
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, str(exc)


# @decision DEC-PHASE13-093
# @category COCKPIT
# @title APPROVE asks first, in plain words, about the action it captured, and re-checks it is still pending
# @status accepted
# @date 2026-11-29
# @rationale UI/UX review F4: APPROVE? was one unconfirmed click or keypress
#   acting on pending[heal_sel], an index into a list heald's next snapshot
#   could reorder, so a press could approve a different action from the one
#   on screen. `a` or a click now opens a dialog that names the action in
#   plain language with its target and how long it lasts before it reverts
#   ("Approve: block all traffic from 10.0.2.2 for 1 h?"), the raw id in its
#   tooltip, and an extra warning when the target is the default gateway or
#   one of this deck's own addresses. The action id is captured when the
#   dialog opens; on Approve the worker re-reads heald's snapshot and confirms
#   only if that id is still pending. The pane's selection is an id too, so a
#   refresh cannot move it.
ACTION_PHRASE = {
    "block_ip": "block all traffic from {t}",
    "kill_process": "kill process {t}",
    "quarantine_file": "quarantine the file {t}",
    "isolate_node": "cut this deck off the network",
    "rotate_mesh_keys": "rotate this deck's mesh keys",
    "revoke_matrix_session": "revoke the Matrix session of {t}",
}


def fmt_span(seconds: float) -> str:
    """3600 -> '1 h', 1800 -> '30 min', 90 -> '2 min'."""
    s = max(0.0, float(seconds))
    if s >= 3600 and s % 3600 == 0:
        return f"{s / 3600:.0f} h"
    if s >= 3600:
        return f"{s / 3600:.1f} h"
    return f"{max(1.0, round(s / 60)):.0f} min"


def action_ttl(action: str) -> float | None:
    """How long heald will keep this action before reverting it: healing_lib's
    own ttl_for() over the operator's healing.json (the file heald reads).
    None when the healing module is not on this deck."""
    hdir = str(Path(__file__).resolve().parent.parent / "healing")
    if hdir not in sys.path:
        sys.path.insert(0, hdir)
    try:
        import healing_lib  # noqa: PLC0415
    except ImportError:
        return None
    return healing_lib.ttl_for(action, healing_lib.load_config())


# @decision DEC-PHASE13-113
# @title DEFENSIVE ACTIONS names an action in the approve dialog's words; the
#   engine's id is the tooltip
# @status accepted
# @date 2026-11-29
# @category COCKPIT
# @rationale QA on the v3.2.0 candidate: LIVE's DEFENSIVE ACTIONS still drew
#   "block_ip → 203.0.113.9" (IN FORCE, SUGGESTED, and the line above
#   APPROVE…) while the approve dialog (DEC-PHASE13-093) said "block all
#   traffic from 203.0.113.9". Both now come from action_words() over
#   ACTION_PHRASE, which names the instance (verb and target); the engine id
#   and the action id are the row's hover text (action_tip(), the dialog's
#   own tooltip). healing_lib's Playbook.label (F17) names the CLASS
#   ("Block an attacking address") for the Settings drawer's consent rows,
#   where there is no target; it is not reused here because a row is one
#   action against one target. The `run: sudo orionx-heal run …` line keeps
#   the id: it is a command to type.
def action_words(action: str, target: str = "") -> str:
    """'block all traffic from 203.0.113.9' for ('block_ip', '203.0.113.9'). Pure."""
    action, target = str(action or "?"), str(target or "")
    if target == "?":
        target = ""
    return ACTION_PHRASE.get(action, action.replace("_", " ") + (" {t}" if target else "")).format(
        t=target or "this host")


def action_tip(rec: dict[str, Any]) -> str:
    """The engine's words for one action, for a tooltip: 'block_ip → 203.0.113.9  ·  id p1'."""
    aid = str(rec.get("id") or "")
    return (f"{rec.get('action', '?')} → {rec.get('target') or '(no target)'}"
            + (f"  ·  id {aid}" if aid else ""))


def approve_prompt(rec: dict[str, Any], vitals: dict[str, Any] | None,
                   ttl: float | None) -> dict[str, Any]:
    """The approval dialog's words for one pending action. Pure.

    {'title', 'body', 'warnings': [lines], 'tooltip'}. `ttl` is action_ttl():
    0 means no automatic revert, None unknown.
    """
    action, target, aid = str(rec.get("action", "?")), str(rec.get("target", "")), str(rec.get("id", ""))
    what = action_words(action, target)
    span = ("" if ttl is None else f" for {fmt_span(ttl)}" if ttl > 0 else " with no automatic revert")
    v = vitals or {}
    mine = {a.split("/")[0] for it in (v.get("interfaces") or []) for a in (it.get("ipv4") or [])}
    if v.get("primary_ipv4"):
        mine.add(str(v["primary_ipv4"]))
    warnings = []
    if target and target == v.get("gateway"):
        warnings.append(f"⚠ {target} is this deck's default gateway: blocking it cuts the deck off the network.")
    if target and target in mine:
        warnings.append(f"⚠ {target} is this deck's own address.")
    if ttl and ttl > 0:
        body = (f"It reverts on its own after {fmt_span(ttl)}. Undo it sooner with: "
                f"sudo orionx-heal undo {aid}")
    elif ttl == 0:
        body = f"It does not revert on its own. Undo it with: sudo orionx-heal undo {aid}"
    else:
        body = f"Undo it with: sudo orionx-heal undo {aid}"
    return {"title": f"Approve: {what}{span}?", "body": body, "warnings": warnings,
            "tooltip": action_tip(rec)}


def approve_if_pending(action_id: str, read=None, approve=None) -> tuple[bool, str]:
    """Approve `action_id` only if heald's CURRENT snapshot still lists it as pending.

    The dialog captured the id when it opened; by the time the operator
    presses Approve the action may have lapsed, been confirmed elsewhere or
    been declined. Worker thread.
    """
    heal = (read or (lambda: healing_actions(HEAL_STATUS)))()
    approve = approve or approve_action
    if not heal.get("readable"):
        return False, f"not approved: cannot confirm {action_id} is still pending ({heal.get('reason') or 'no snapshot'})"
    if action_id not in {r.get("id") for r in heal.get("pending") or []}:
        return False, (f"not approved: {action_id} is no longer pending "
                       "(it lapsed, or was approved or declined elsewhere)")
    return approve(action_id)


# ---------------------------------------------------------------------------
# @decision DEC-PHASE13-064
# @category COCKPIT
# @title LIVE says where things are heading: a deck verdict on every tab, a TASKS strip while work runs, trends on pressure, sources and the network
# @status accepted
# @rationale #202 (owner, 2026-11-25): "When resources are running low or
#   attacks are high or tasks are progressing or adversaries or networks are
#   escalating ... all of this should be instantly observable and
#   understandable from the cyber deck cockpit — that is the POINT of a
#   cockpit." LIVE showed levels but not direction, nothing in progress, and
#   no single answer to "is the deck all right?". These pure functions turn
#   what the Cockpit already reads into that answer: Trend keeps 15 minutes
#   of samples (pressure, active sources, hosts) and gives the change; the
#   verdict is the worst of attack (HOSTILE pressure or a rising set of new
#   sources), resources (deck_vitals' table, DEC-PHASE13-063) and work in
#   progress; tasks_from() reads the live state files the workers already
#   write (orionx-optional), so the strip appears only while something runs
#   and costs LIVE no space otherwise. Nothing here publishes: the producers
#   do (DEC-PHASE13-057, -062, -063).
TREND_WINDOW = 900.0          # 15 minutes
TREND_STEP = 10.0             # one sample per 10 s


class Trend:
    """A bounded series of (t, value) with the change over TREND_WINDOW."""

    def __init__(self, window: float = TREND_WINDOW, step: float = TREND_STEP) -> None:
        self.window, self.step = window, step
        self.points: list[tuple[float, float]] = []

    def add(self, t: float, value: float) -> None:
        if self.points and t - self.points[-1][0] < self.step:
            self.points[-1] = (self.points[-1][0], value)     # within a step: keep the latest
        else:
            self.points.append((t, value))
        while self.points and t - self.points[0][0] > self.window:
            self.points.pop(0)

    def delta(self) -> float | None:
        """Latest minus the oldest sample in the window (None until 2 samples a minute apart)."""
        if len(self.points) < 2 or self.points[-1][0] - self.points[0][0] < 60:
            return None
        return self.points[-1][1] - self.points[0][1]

    def values(self) -> list[float]:
        return [v for _t, v in self.points]


def arrow(delta: float | None, dead: float = 0.5) -> str:
    if delta is None or abs(delta) < dead:
        return "→"                      # →
    return "↑" if delta > 0 else "↓"


def trend_text(delta: float | None, unit: str = "", dead: float = 0.5) -> str:
    """'↑ +31 in 15 min' / '→ steady' / '' (too little history)."""
    if delta is None:
        return ""
    if abs(delta) < dead:
        return "→ steady"
    return f"{arrow(delta)} {delta:+.0f}{unit} in 15 min"


def source_counts(rows: list[dict], first_seen: dict[str, float], now: float, window: float = TREND_WINDOW) -> dict:
    """Active sources and how many are new in the window; `first_seen` is updated in place."""
    active = [r for r in rows if r.get("ip") and (now - float(r.get("last_seen") or 0)) <= window]
    for r in active:
        first_seen.setdefault(r["ip"], now)
    new = [r for r in active if now - first_seen[r["ip"]] <= window]
    top = max(active, key=lambda r: r.get("events") or 0, default=None)
    return {"active": len(active), "new": len(new), "top": (top or {}).get("ip")}


def network_changes(hosts_now: set[str], hosts_seen: dict[str, float], gateway: str | None,
                    gw_state: dict, now: float, window: float = TREND_WINDOW) -> dict:
    """New hosts in the window and whether the default gateway changed (both updated in place)."""
    for h in hosts_now:
        hosts_seen.setdefault(h, now)
    baseline = gw_state.setdefault("started", now)
    new_hosts = sorted(h for h, t in hosts_seen.items() if now - t <= window and t > baseline)
    changed = None
    if gateway:
        prev = gw_state.get("gateway")
        if prev and prev != gateway:
            gw_state["changed_at"], gw_state["from"] = now, prev
        gw_state["gateway"] = gateway
    if gw_state.get("changed_at") and now - gw_state["changed_at"] <= window:
        changed = f"gateway {gw_state['from']} → {gw_state['gateway']}"
    return {"new_hosts": new_hosts, "gateway_change": changed}


def tasks_from(states: list[dict], now: float) -> list[dict]:
    """Running work from live state files: [{'name','step','n','m','frac'}]. A dead pid is not running."""
    out = []
    for s in states:
        if s.get("state") != "running":
            continue
        m = int(s.get("m") or 0)
        n = int(s.get("n") or 0)
        verb = {"install": "install", "uninstall": "remove"}.get(s.get("action"), s.get("action") or "task")
        out.append({"name": f"{verb} {s.get('id', '?')}", "step": s.get("line") or s.get("step") or "",
                    "n": n, "m": m, "frac": (n / m) if m else 0.0,
                    "age": max(0.0, now - float(s.get("started") or now))})
    return out


def _doing(task: dict) -> str:
    """'install clamav' -> 'installing clamav' (the verdict's words for work in progress)."""
    name = str(task.get("name") or "task")
    verb, _sp, rest = name.partition(" ")
    ing = {"install": "installing", "remove": "removing"}.get(verb)
    return f"{ing} {rest}" if ing and rest else name


def sensor_gaps(status: dict[str, Any] | None, fresh: bool) -> list[str]:
    """Sensors orionx-postured wants running that are not (F3): ['zeek failed'].

    A sensor that is starting, waiting for an interface (nothing to capture
    yet, F9) or being applied right now is not a gap; neither is anything a
    stale status says.
    """
    status = status or {}
    if not fresh or status.get("applying"):
        return []
    out = []
    for name, sn in sorted((status.get("sensors") or {}).items()):
        if not isinstance(sn, dict) or not sn.get("wanted") or not sn.get("capture_ifaces"):
            continue
        state = str(sn.get("state") or ("active" if sn.get("active") else "inactive"))
        if state not in ("active", "activating", "reloading"):
            out.append(f"{name} {'failed' if state == 'failed' else 'not running'}")
    return out


def deck_health(posture: dict[str, str] | None, status: dict[str, Any] | None, fresh: bool,
                systems: dict[str, Any] | None, heal: dict[str, Any] | None) -> dict[str, Any]:
    """The verdict's non-resource inputs (F3). Pure.

    {'blind': why the deck cannot see ('' when it can), 'degraded': [reasons],
    'approvals': actions waiting for the operator}. `posture` is
    posture_header()'s dict; `systems` the SYSTEMS LED values; `heal`
    healing_actions().
    """
    posture, systems, heal = posture or {}, systems or {}, heal or {}
    blind = posture.get("why", "") if posture.get("state") in ("warn", "blind") else ""
    degraded = sensor_gaps(status, fresh)
    if systems.get("FIREWALL") is False:
        degraded.append("firewall down")
    if heal.get("chain_ok") is False:
        degraded.append("healing audit chain does not verify")
    approvals = len(heal.get("pending") or []) if heal.get("readable") else 0
    off = [f"{n} stopped by hand" for n in sensors_off_by_hand(status)] if fresh else []
    return {"blind": blind, "degraded": degraded, "approvals": approvals, "off_by_hand": off}


# @decision DEC-PHASE13-092
# @category COCKPIT
# @title The deck verdict cannot say NOMINAL while the deck is blind, degraded or waiting for the operator
# @status accepted
# @date 2026-11-29
# @rationale UI/UX review F3: deck_verdict read pressure, resources and tasks
#   only, so an IDS with no rules, a failed sensor the tier wants, a stopped
#   firewall or an approval waiting all read NOMINAL in green. Precedence is
#   now UNDER ATTACK > BLIND (the posture pill is warn/blind: NO IDS RULES,
#   IDS DOWN, UNENFORCED, decoys not armed, a request not enforced; red, no
#   flash) > DEGRADED (a resource past red, a wanted sensor not running, the
#   firewall down, the healing chain broken) > ACTION NEEDED (amber, "1
#   approval waiting") > WATCH > BUSY > NOMINAL. A CPU past amber while a task
#   runs is the task, not a warning: BUSY "cpu 91% · installing clamav". The
#   header's tier pill shows the ENFORCED tier and a pending request as
#   "TIER 0 · PASSIVE → 1 requested" (posture_header).
#   Amended 2026-12-13 (#222): READING… (dim) sits above all of these until
#   the first status probe returns, outranked only by UNDER ATTACK; a sensor
#   stopped by hand under Tier 1/2 is WATCH ("zeek stopped by hand"), amber
#   in the tier pill, never BLIND or DEGRADED.
def deck_verdict(pressure_value: float, levels: dict[str, dict], sources: dict, tasks: list[dict],
                 pressure_delta: float | None = None,
                 health: dict[str, Any] | None = None) -> tuple[str, str, tuple[float, float, float]]:
    """(word, detail, colour): the one answer to 'is the deck all right?'."""
    health = health or {}
    red = [k for k, v in levels.items() if v.get("level") == "red"]
    amber = [k for k, v in levels.items() if v.get("level") == "amber"]
    # A task drives the CPU: that is the task, not a warning (F3), however
    # hard it drives it. QA (D14): an ordinary optional install read
    # NOMINAL → BUSY → DEGRADED (cpu 99%) because only amber was excused.
    # Memory, disk and battery past red stay DEGRADED: a task does not make
    # those safe.
    alarming_amber = [k for k in amber if not (tasks and k == "cpu")]
    red_alarm = [k for k in red if not (tasks and k == "cpu")]
    degraded = list(health.get("degraded") or [])
    approvals = int(health.get("approvals") or 0)
    parts = []
    under_attack = pressure_value >= 60 or (sources.get("new", 0) >= 2 and (pressure_delta or 0) > 10)
    if health.get("reading") and not under_attack:
        # #222: before the first status probe returns, an empty posture status
        # and unread SYSTEMS would say BLIND or DEGRADED ("firewall down")
        # about a deck nobody has looked at yet. Only an attack, which comes
        # from the event bus and not from the probe, outranks "reading".
        return "READING…", "first status read in progress", DIM
    if health.get("probe_stalled_s") and not under_attack:
        # #222: the first probe never returned. Say so (amber), but rank it
        # below an attack so a stalled probe cannot hide UNDER ATTACK.
        return "UNKNOWN", f"status probe has not returned in {health['probe_stalled_s']:.0f} s", AMBER
    if pressure_value >= 60 or (sources.get("new", 0) >= 2 and (pressure_delta or 0) > 10):
        word, col = "UNDER ATTACK", RED
        parts.append(f"threat {pressure_value:.0f}" + (f" ({pressure_delta:+.0f})" if pressure_delta else ""))
        if sources.get("active"):
            parts.append(f"{sources['active']} sources" + (f", {sources['new']} new" if sources.get("new") else ""))
    elif health.get("blind"):
        word, col = "BLIND", RED
        parts.append(health["blind"])
    elif red_alarm or degraded:
        word, col = "DEGRADED", RED
    elif approvals:
        word, col = "ACTION NEEDED", AMBER
    elif alarming_amber or pressure_value >= 25 or health.get("off_by_hand"):
        word, col = "WATCH", AMBER
    elif tasks:
        word, col = "BUSY", CYAN
    else:
        word, col = "NOMINAL", GREEN
    parts.extend(degraded)
    parts.extend(health.get("off_by_hand") or [])
    if approvals:
        parts.append(f"{approvals} approval{'s' if approvals != 1 else ''} waiting")
    if word != "UNDER ATTACK" and pressure_value >= 25:
        parts.append(f"threat {pressure_value:.0f}")
    for k in red + amber:
        pct = levels[k].get("pct")
        parts.append(f"{k} {pct:.0f}%" if k != "battery" else f"battery {100 - pct:.0f}% left")
    if tasks:
        parts.append(_doing(tasks[0]) + (f" +{len(tasks) - 1} more" if len(tasks) > 1 else ""))
    return word, " · ".join(parts), col


# Words that pulse the verdict pill: something is happening that needs eyes.
VERDICT_HOT = ("UNDER ATTACK", "DEGRADED")


def read_task_states(state_dir: str = "/run/orionx/optional") -> list[dict]:
    """Live state files the workers write (orionx-optional, #197), with a live pid only. Worker thread."""
    import glob as _glob  # noqa: PLC0415
    out = []
    for f in sorted(_glob.glob(os.path.join(state_dir, "*.json"))):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict) or d.get("state") != "running":
            continue
        try:
            os.kill(int(d.get("pid")), 0)
        except PermissionError:
            pass                              # root's process, alive
        except (OSError, ValueError, TypeError):
            continue
        d.setdefault("id", Path(f).stem)
        out.append(d)
    return out
