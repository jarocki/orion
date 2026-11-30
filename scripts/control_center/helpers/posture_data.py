"""posture_data — what the threat-posture control may honestly say (DEC-PHASE12-070).

@decision DEC-PHASE12-070
@title Selecting a tier is a request; only orionx-postured's status confirms enforcement
@status accepted
@rationale ux.md UX-01 (P0). Clicking a tier wrote ~/.config/orionx/threat-posture
  (ignoring write failures) and toasted "✓ Threat posture set" / "Tier 2
  Deception armed — opt-in assets active". Enforcement is done later, as root,
  by orionx-postured, which may be down or running an IDS with no rules. The
  toast now says "requested" and the Awareness tab re-reads
  /run/orionx/posture-status.json until it confirms the requested tier (with
  the same NO IDS RULES / IDS DOWN / UNENFORCED wording as the Cockpit badge,
  cockpit_lib.posture_badge), or until it is clear nothing is enforcing it.
  Pure: the tab feeds it the status dict and the clock.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cockpit"))
import cockpit_lib  # noqa: E402  (posture_badge, POSTURE_STATUS_FILE: one wording, one file)

STATUS_FILE = cockpit_lib.POSTURE_STATUS_FILE
# The REQUEST file: user-writable, read by orionx-postured and the status strip.
REQUEST_FILE = cockpit_lib.POSTURE_FILE
# DEC-PHASE13-073: manual sensor start/stop, read by orionx-postured beside
# the request file. One `name=on|off` per line; absent = follow the tier.
SENSORS_FILE = REQUEST_FILE.parent / "sensors"
SENSOR_NAMES = ("suricata", "zeek")
STALE_AFTER = 30.0       # postured rewrites the file every poll (2 s)
# ...except while it is starting or stopping an engine, when its loop is
# blocked and the last status says "applying" (DEC-PHASE13-077). A start
# took 38 s in QEMU (config test, then rule loading); past this, silence is
# a hang, not a start.
APPLY_STALE_AFTER = 180.0


def is_fresh(status: dict[str, Any], now: float) -> bool:
    """Is orionx-postured's status current enough to describe the deck?"""
    try:
        age = now - float(status.get("ts", 0) or 0)
    except (TypeError, ValueError, AttributeError):
        return False
    if not status or not status.get("ts"):
        return False
    return age <= (APPLY_STALE_AFTER if status.get("applying") else STALE_AFTER)
CONFIRM_WITHIN = 15.0    # how long a request may stay unconfirmed before we say so
TIER_LABEL = {"0": "Tier 0 · Passive", "1": "Tier 1 · Active Monitoring", "2": "Tier 2 · Deception"}


def read_status(path: Path = STATUS_FILE) -> dict[str, Any]:
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def reader_mismatch(status: dict[str, Any], home: Path | None = None) -> str:
    """'' when orionx-postured reads requests from the home this Cockpit writes
    to, else one sentence saying where it reads them (DEC-PHASE13-077).

    The daemon publishes status['operator'] = {user, uid, home, sensors_file};
    a status without it (an older daemon) is not evidence of a mismatch."""
    op = status.get("operator") if isinstance(status, dict) else None
    if not isinstance(op, dict):
        return ""
    mine = Path(home) if home is not None else REQUEST_FILE.parents[2]
    theirs = str(op.get("home") or "")
    if not theirs:
        return (f"orionx-postured finds no operator account (uid {op.get('uid', 1000)}) "
                "to read requests from")
    try:
        same = Path(theirs).resolve() == mine.resolve()
    except OSError:
        same = Path(theirs) == mine
    if same:
        return ""
    return (f"orionx-postured reads requests from {theirs} (the operator, "
            f"{op.get('user') or 'uid ' + str(op.get('uid', 1000))}), not from {mine}")


def verdict(requested: str, status: dict[str, Any], requested_at: float, now: float,
            home: Path | None = None) -> dict[str, Any]:
    """{'state': pending|enforced|degraded|not-enforced, 'level': ok|info|error, 'text': str}."""
    want = TIER_LABEL.get(requested, f"Tier {requested}")
    try:
        ts = float(status.get("ts", 0) or 0)
    except (TypeError, ValueError):
        ts = 0.0
    fresh = is_fresh(status, now)
    waited = now - requested_at
    have = str(status.get("tier", "")) if fresh else ""
    if fresh and have == requested and ts >= requested_at - 1.0:
        label, badge = cockpit_lib.posture_badge(requested, status)
        if badge == "ok":
            extra = ""
            if requested == "2":
                extra = " — deception armed" if status.get("deception_armed") else " — deception NOT armed (check: journalctl -u orionx-postured)"
                if not status.get("deception_armed"):
                    return {"state": "degraded", "level": "error", "text": f"⚠ {want} enforced{extra}"}
            return {"state": "enforced", "level": "ok", "text": f"✓ {want} enforced by orionx-postured{extra}"}
        why = label.split("⚠", 1)[-1].strip()
        return {"state": "degraded", "level": "error",
                "text": f"⚠ {want} selected but {why} — journalctl -u orionx-postured"}
    elsewhere = reader_mismatch(status, home) if fresh else ""
    if elsewhere:
        # DEC-PHASE13-077: waiting would never end; say why at once.
        return {"state": "not-enforced", "level": "error",
                "text": f"✗ {want} NOT enforced: {elsewhere}"}
    if waited < CONFIRM_WITHIN:
        return {"state": "pending", "level": "info",
                "text": f"requested {want} — waiting for orionx-postured to confirm…"}
    if not fresh:
        why = "not running" if not status else f"not publishing (status {now - ts:.0f} s old)"
        return {"state": "not-enforced", "level": "error",
                "text": f"✗ {want} NOT enforced: orionx-postured {why} — sudo systemctl start orionx-postured"}
    return {"state": "not-enforced", "level": "error",
            "text": f"✗ {want} NOT enforced: orionx-postured still reports "
                    f"{TIER_LABEL.get(have, 'Tier ' + have)} after {waited:.0f} s — journalctl -u orionx-postured"}


def load_request(path: Path = REQUEST_FILE) -> str:
    """The tier the operator last requested ('0' when unset or unreadable)."""
    try:
        val = Path(path).read_text(encoding="utf-8").strip()
        return val if val in TIER_LABEL else "0"
    except OSError:
        return "0"


def request_tier(tier: str, path: Path = REQUEST_FILE) -> tuple[bool, str]:
    """THE writer of the threat-posture request file (#95, DEC-PHASE13-048).

    Moved here from the Awareness tab when the control moved to the Cockpit
    settings drawer, so the write is one function a GTK-free test can call.
    Returns settings_io's (ok, error text); a refused tier writes nothing.
    """
    if tier not in TIER_LABEL:
        return False, f"{path}: unknown tier {tier!r} (one of {', '.join(TIER_LABEL)})"
    from . import settings_io  # noqa: PLC0415  (imports tuning_lib; keep verdict() import-light)
    # DEC-PHASE13-073: a deliberate tier change puts both sensors back under
    # the tier. Cleared first, so the daemon never applies the new tier with
    # an override that belonged to the old one for longer than one poll.
    sensors = Path(path).parent / SENSORS_FILE.name
    try:
        sensors.unlink()
    except FileNotFoundError:
        pass
    except OSError as exc:
        return False, f"{sensors}: {exc.strerror or exc}"
    return settings_io.atomic_write_text(Path(path), tier + "\n")


def load_sensor_overrides(path: Path = SENSORS_FILE) -> dict[str, bool]:
    """The operator's manual sensor state, parsed the way orionx-postured parses it."""
    out: dict[str, bool] = {}
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return out
    for line in text.splitlines():
        name, sep, val = line.strip().partition("=")
        if sep and name.strip() in SENSOR_NAMES and val.strip().lower() in ("on", "off"):
            out[name.strip()] = val.strip().lower() == "on"
    return out


def request_sensor(name: str, state: bool | None, path: Path = SENSORS_FILE) -> tuple[bool, str]:
    """THE writer of the sensors file: start (True), stop (False) or follow the tier (None)."""
    if name not in SENSOR_NAMES:
        return False, f"{path}: unknown sensor {name!r} (one of {', '.join(SENSOR_NAMES)})"
    from . import settings_io  # noqa: PLC0415
    cur = load_sensor_overrides(path)
    if state is None:
        cur.pop(name, None)
    else:
        cur[name] = bool(state)
    if not cur:
        try:
            Path(path).unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            return False, f"{path}: {exc.strerror or exc}"
        return True, ""
    text = "".join(f"{n}={'on' if cur[n] else 'off'}\n" for n in SENSOR_NAMES if n in cur)
    return settings_io.atomic_write_text(Path(path), text)


def request_time(path: Path = SENSORS_FILE, posture: Path = REQUEST_FILE) -> float:
    """When the operator last asked for something that moves a sensor: the
    newest mtime of the sensors file and the tier request. The sensors file is
    deleted when nothing is overridden, so its directory's mtime stands in
    for it then (the deletion is a directory change). 0.0 when none exists."""
    times = []
    for p in ((Path(path) if Path(path).exists() else Path(path).parent), Path(posture)):
        try:
            times.append(p.stat().st_mtime)
        except OSError:
            continue
    return max(times, default=0.0)


# How long a sensor may take to reach the state it was asked for before the
# tile stops saying STARTING…/STOPPING… and says it failed. orionx-postured
# applies a request within one 2 s poll; the rest is the engine's own start
# (Suricata's config test, then rule loading).
SENSOR_DEADLINE = 45.0

# @decision DEC-PHASE13-077
# @title A sensor tile reports the operator's request and the daemon's state
#   separately, from ONE table, and never draws a request the daemon has not
#   applied as done
# @status accepted
# @date 2026-11-29
# @category UX
# @rationale John on the v3.2.0 deck (2026-11-29): Start on Suricata/Zeek said
#   "stopped by you · Follow tier returns it to Tier 0 · Passive". The tile
#   took "manual" from the LOCAL request file and "wanted" from
#   orionx-postured's status, then joined clauses: the daemon was reading
#   another home (the account had been renamed, DEC-PHASE13-076), reported
#   wanted=False, and the join produced a stop nobody asked for. Now
#   sensor_phase() names exactly one phase from (daemon fresh?, request
#   refused / read elsewhere / not yet applied, wanted, unit state, no
#   interface, time since the request), and SENSOR_PHASES gives each phase its
#   whole word, colour and line: nothing is concatenated. "By you" comes from
#   the DAEMON's source=manual, never from the local file. A request the
#   daemon has not applied is STARTING…/STOPPING…/PENDING (amber, the asked
#   button disabled) for CONFIRM_WITHIN, then NOT APPLIED; refused and
#   read-elsewhere are said at once with the daemon's reason. An applied start
#   is STARTING… while systemd says activating or for SENSOR_DEADLINE, then
#   FAILED with the unit to read (UI/UX review F8: "DOWN — starting, or
#   failed" was one red word for two states). WAITING for an interface is
#   amber, not red (F9): nothing is wrong, there is nothing to capture yet.
_WHO = {("manual", True): "started by you", ("manual", False): "stopped by you"}
SENSOR_PHASES: dict[str, tuple[str, str, str]] = {
    # phase: (word, level, line). Fields: who, tier, ifaces, what, ago, now,
    # refused, elsewhere, state, unit.
    "unknown":         ("UNKNOWN", "warn", "orionx-postured is not reporting — journalctl -u orionx-postured"),
    "refused":         ("REFUSED", "error", "your {what} request was refused by orionx-postured: {refused}; {now}"),
    "elsewhere":       ("NOT APPLIED", "error", "your {what} request is not applied: {elsewhere}; {now}"),
    "asked-start":     ("STARTING…", "warn", "start requested {ago} — waiting for orionx-postured; {now}"),
    "asked-stop":      ("STOPPING…", "warn", "stop requested {ago} — waiting for orionx-postured; {now}"),
    "asked-follow":    ("PENDING", "warn", "return to {tier} requested {ago} — waiting for orionx-postured; {now}"),
    "tier-start":      ("STARTING…", "warn", "{what} requested {ago} — waiting for orionx-postured; {now}"),
    "tier-stop":       ("STOPPING…", "warn", "{what} requested {ago} — waiting for orionx-postured; {now}"),
    "tier-elsewhere":  ("NOT APPLIED", "error", "your {what} request is not applied: {elsewhere}; {now}"),
    "tier-unapplied":  ("NOT APPLIED", "error", "{what} requested {ago}, orionx-postured has not applied it; {now} "
                                                "— journalctl -u orionx-postured"),
    "unapplied":       ("NOT APPLIED", "error", "{what} requested {ago}, orionx-postured has not applied it; {now} "
                                                "— journalctl -u orionx-postured"),
    "running":         ("RUNNING", "ok", "on {ifaces} · {who}"),
    "waiting":         ("WAITING", "warn", "{who}; no network interface is up — it starts when one is"),
    "starting":        ("STARTING…", "warn", "{who}; starting on {ifaces} ({ago})"),
    "failed":          ("FAILED", "error", "{who}, but not running ({state}) — journalctl -u {unit}"),
    "stopping":        ("STOPPING…", "warn", "{who}; stopping ({ago})"),
    "still-running":   ("STILL RUNNING", "error", "{who}, but still running on {ifaces} — journalctl -u orionx-postured"),
    "stopped":         ("STOPPED", "info", "{who}"),
}
# The phases whose LED pulses: something was asked and is still under way.
PULSING = frozenset({"asked-start", "asked-stop", "asked-follow", "tier-start", "tier-stop", "starting", "stopping"})
_ASKED = {True: "start", False: "stop", None: "follow the tier"}


def _ago(now: float, then: float) -> str:
    return f"{max(0.0, now - then):.0f} s ago" if then else "just now"


def sensor_phase(name: str, status: dict[str, Any], now: float, asked: bool | None,
                 requested_at: float = 0.0, home: Path | None = None,
                 requested_tier: str | None = None) -> str:
    """Which SENSOR_PHASES row describes this sensor right now. Pure."""
    fresh = is_fresh(status, now)
    sensors = (status.get("sensors") or {}) if fresh else {}
    s = sensors.get(name) or {}
    if not s:
        return "unknown"
    manual, wanted = s.get("source") == "manual", bool(s.get("wanted"))
    waited = (now - requested_at) if requested_at else 0.0
    if (asked is None and requested_tier in TIER_LABEL and requested_tier != str(status.get("tier"))
            and (requested_tier in ("1", "2")) != wanted):
        # A tier change that moves this sensor, not yet applied (F8).
        if reader_mismatch(status, home):
            return "tier-elsewhere"
        if waited < CONFIRM_WITHIN:
            return "tier-start" if requested_tier in ("1", "2") else "tier-stop"
        return "tier-unapplied"
    if not ((not manual) if asked is None else (manual and wanted == asked)):
        if asked is not None and sensors.get("overrides_refused"):
            return "refused"
        if reader_mismatch(status, home):
            return "elsewhere"
        if waited < CONFIRM_WITHIN:
            return "asked-" + {True: "start", False: "stop", None: "follow"}[asked]
        return "unapplied"
    state = str(s.get("state") or ("active" if s.get("active") else "inactive"))
    if wanted:
        if state == "active":
            return "running"
        if not s.get("capture_ifaces"):
            return "waiting"
        if state in ("activating", "reloading") or (state != "failed" and waited < SENSOR_DEADLINE):
            return "starting"
        return "failed"
    if state in ("active", "deactivating", "activating"):
        return "stopping" if (state == "deactivating" or waited < SENSOR_DEADLINE) else "still-running"
    return "stopped"


def sensor_view(name: str, status: dict[str, Any], now: float, overrides: dict[str, bool] | None = None,
                requested_at: float = 0.0, home: Path | None = None,
                requested_tier: str | None = None) -> dict[str, Any]:
    """Status word, colour key, detail line and buttons for one sensor tile
    (DEC-PHASE13-077).

    {'phase','word','level','line','label','pulse','start','stop','follow','busy',
    'follow_tip'}: level is ok|warn|info|error; start/stop/follow say which
    buttons are shown; `busy` names the one shown but disabled (the action
    already asked for and under way), or ''.
    """
    label = "Suricata" if name == "suricata" else "Zeek"
    asked = (overrides or {}).get(name)          # True / False / None (= follow the tier)
    phase = sensor_phase(name, status, now, asked, requested_at, home, requested_tier)
    tier_asked = phase.startswith("tier-")
    word, level, template = SENSOR_PHASES[phase]
    s = ((status.get("sensors") or {}).get(name) or {}) if phase != "unknown" else {}
    manual, wanted, active = s.get("source") == "manual", bool(s.get("wanted")), bool(s.get("active"))
    tier = TIER_LABEL.get(str(status.get("tier")), "the tier") if phase != "unknown" else "the tier"
    ifaces = list(s.get("capture_ifaces") or [])
    line = template.format(
        who=_WHO.get(("manual" if manual else "tier", wanted), f"by {tier}"),
        tier=tier, ifaces=", ".join(ifaces) or "no interface",
        what=TIER_LABEL[requested_tier] if tier_asked else _ASKED[asked],
        ago=_ago(now, requested_at),
        now=(f"currently {'running' if active else 'stopped'}; your earlier {'Start' if wanted else 'Stop'} still applies"
             if manual else f"currently {'running' if active else 'stopped'} by {tier}"),
        refused=str((status.get("sensors") or {}).get("overrides_refused") or ""),
        elsewhere=reader_mismatch(status, home), state=str(s.get("state") or "inactive"),
        # The engine's own journal, and postured's: its config preflight can
        # refuse a start before systemd is ever asked (capture_preflight).
        unit=("suricata" if name == "suricata" else
              (f"orionx-zeek@{ifaces[0]}" if len(ifaces) == 1 else "'orionx-zeek@*'")) + " -u orionx-postured")
    if phase == "unknown":
        shown = {"start": True, "stop": True, "follow": asked is not None}
        busy = ""
    elif phase in ("refused", "elsewhere", "asked-start", "asked-stop", "asked-follow", "unapplied"):
        # The operator's request is what the buttons answer to.
        shown = {"start": True, "stop": True, "follow": True}
        busy = _ASKED[asked].split()[0] if asked is not None else "follow"
        if phase in ("refused", "elsewhere", "unapplied"):
            # Nothing is under way: asking again changes nothing, so the asked
            # button is hidden rather than drawn busy.
            shown[busy], busy = False, ""
        if asked is None:
            shown["follow"] = busy == "follow"
    else:
        shown = {"start": not wanted, "stop": wanted, "follow": manual}
        busy = {"starting": "start", "stopping": "stop"}.get(phase, "")
        if busy == "start":
            shown["start"] = True
        elif busy == "stop":
            shown["stop"] = True
    return {"phase": phase, "word": word, "level": level, "line": line, "label": label,
            "pulse": phase in PULSING, "busy": busy, **shown,
            "follow_tip": f"Let the threat-posture tier ({tier}) decide {label} again"}
