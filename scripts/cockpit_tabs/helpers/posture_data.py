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
# DEC-PHASE13-109: orionx-postured rewrites the status at the end of every
# poll and publishes that cadence as `publish_every` (its POLL_SECONDS, 2 s).
# The status is stale after STALE_BEATS missed beats plus STALE_MARGIN for a
# slow poll (a loaded deck, a slow `systemctl is-active`): 20 s at 2 s.
PUBLISH_EVERY_DEFAULT = 2.0   # a status without the field: orionx-postured's shipped poll
STALE_BEATS = 5
STALE_MARGIN = 10.0
STALE_AFTER = STALE_BEATS * PUBLISH_EVERY_DEFAULT + STALE_MARGIN
# ...except while it is starting or stopping an engine, when its loop is
# blocked and the last status says "applying" (DEC-PHASE13-077). A start
# took 38 s in QEMU (config test, then rule loading); past this, silence is
# a hang, not a start.
APPLY_STALE_AFTER = 180.0


def stale_after(status: dict[str, Any]) -> float:
    """Seconds after its `ts` that this status stops describing the deck.

    THE staleness rule (DEC-PHASE13-109): the Cockpit header and verdict, the
    Settings drawer, the sensor tiles and the Network tab's capture state all
    ask this. Derived from the cadence the daemon itself publishes, clamped so
    a corrupt field cannot make a dead daemon look alive for long."""
    if status.get("applying"):
        return APPLY_STALE_AFTER
    try:
        every = float(status.get("publish_every") or PUBLISH_EVERY_DEFAULT)
    except (TypeError, ValueError):
        every = PUBLISH_EVERY_DEFAULT
    every = min(max(every, 0.5), 30.0)
    return STALE_BEATS * every + STALE_MARGIN


def status_age(status: dict[str, Any], now: float) -> float | None:
    """now - status['ts'], or None when the status has no usable timestamp."""
    try:
        ts = float(status.get("ts", 0) or 0)
    except (TypeError, ValueError, AttributeError):
        return None
    return (now - ts) if ts else None


def is_fresh(status: dict[str, Any], now: float) -> bool:
    """Is orionx-postured's status current enough to describe the deck?"""
    if not isinstance(status, dict) or not status:
        return False
    age = status_age(status, now)
    return age is not None and age <= stale_after(status)


CONFIRM_WITHIN = 15.0    # how long a request may stay unconfirmed before we say so
TIER_LABEL = cockpit_lib.TIER_LABEL   # one source for the tier's words (DEC-PHASE13-094)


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
        if badge == "pending":
            # DEC-PHASE13-110: the daemon took the request and is starting
            # the engine. Not a fault, and not yet a result to announce.
            why = label.split("…", 1)[-1].strip().lower()
            return {"state": "pending", "level": "info",
                    "text": f"{want}: {why}… — the deck is applying it"}
        if badge == "ok":
            extra = ""
            if requested == "2":
                extra = " — deception armed" if status.get("deception_armed") else " — deception NOT armed (check: journalctl -u orionx-postured)"
                if not status.get("deception_armed"):
                    return {"state": "degraded", "level": "error", "text": f"⚠ {want} enforced{extra}"}
            return {"state": "enforced", "level": "ok", "text": f"✓ {want} enforced{extra}"}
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
                "text": f"requested {want} — waiting for the deck to confirm…"}
    if not fresh:
        why = "not running" if not status else f"not publishing (status {now - ts:.0f} s old)"
        return {"state": "not-enforced", "level": "error",
                "text": f"✗ {want} NOT enforced: orionx-postured {why} — sudo systemctl start orionx-postured"}
    return {"state": "not-enforced", "level": "error",
            "text": f"✗ {want} NOT enforced: orionx-postured still reports "
                    f"{TIER_LABEL.get(have, 'Tier ' + have)} after {waited:.0f} s — journalctl -u orionx-postured"}


# @decision DEC-PHASE13-097
# @title Leaving Tier 1 asks first, and says what the deck stops or starts doing
# @status accepted
# @date 2026-11-29
# @category UX
# @rationale UI/UX review F5 (P1): the threat posture was one radio click, or
#   one arrow key, with immediate effect. Tier 2 opens decoy listeners on a
#   network that may be hostile and turns the Workbench's off-deck links off;
#   Tier 0 stops Suricata and Zeek, so nothing detects intrusions. Both now
#   ask first, in one sentence each, naming the interfaces the decoys would
#   answer on (the decoy firewall rule has no interface match, so every
#   interface that is up). Tier 1 is the default working posture and asks
#   nothing. The question is asked whatever moved the radio (mouse, arrow
#   keys, Space), and a cancel puts the radio back through the drawer's
#   existing revert path, so nothing is written. The words live here, beside
#   TIER_LABEL, so they are unit-tested; the Tier 2 sentence claims the
#   Workbench links turn off only because osint_server.OUTBOUND_BLOCKED_TIERS
#   says so, and a test holds the two together.
TIER_CONFIRM = {
    "0": ("Suricata and Zeek stop; nothing detects intrusions until you raise the tier again."),
    "2": ("Decoys will answer anyone on {ifaces}; Workbench off-deck links turn off."),
}


def up_ifaces(root: Path = Path("/sys/class/net")) -> list[str]:
    """Interfaces that are up (or a tunnel reporting 'unknown'), loopback excluded."""
    out = []
    try:
        names = sorted(p.name for p in Path(root).iterdir())
    except OSError:
        return out
    for name in names:
        if name == "lo":
            continue
        try:
            state = (Path(root) / name / "operstate").read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if state in ("up", "unknown"):
            out.append(name)
    return out


def tier_confirm(tier: str, ifaces: list[str] | None = None) -> str:
    """The question to ask before requesting `tier`, or '' when none is needed. Pure."""
    text = TIER_CONFIRM.get(tier)
    if not text:
        return ""
    names = list(ifaces or [])
    where = (" and ".join(names) if len(names) <= 2 else ", ".join(names[:-1]) + " and " + names[-1]) \
        if names else "every network this deck joins"
    return f"Switch to {TIER_LABEL[tier]}?\n\n" + text.format(ifaces=where)


# @decision DEC-PHASE13-098
# @title At a tier whose Workbench links are off, the Cockpit's downloads say
#   so and ask first, through the Workbench's own posture gate
# @status accepted
# @date 2026-11-29
# @category UX
# @rationale UI/UX review F6 (P2): at Tier 2 the Workbench disabled its
#   off-deck links ("announces this deck to that network") while the Cockpit
#   said "network online: installs allowed" in green, installed from
#   deb.debian.org and showed Download Samples READY. One deck, two answers.
#   The Cockpit now asks the same gate (osint_server.read_posture and
#   OUTBOUND_BLOCKED_TIERS over posture-status.json, what the daemon
#   enforces): when that gate has links off for a known tier, the install
#   line turns amber and names the consequence, and Install, Retry and
#   Download Samples ask before they reach out. Owner decision: warn and
#   ask, never block. Installing is sometimes exactly what a responder on a
#   hostile network needs, and the operator is the one who decides. An
#   unknown posture is not a warning here (the Workbench fails closed on it;
#   an install is an explicit act the operator just asked for).
def offdeck_caution(posture: dict[str, Any]) -> str:
    """The tier label whose posture has off-deck contact off, or ''. Pure.

    `posture` is osint_server.read_posture() output (the Workbench gate)."""
    if posture.get("known") and not posture.get("outbound_allowed"):
        tier = str(posture.get("tier"))
        return TIER_LABEL.get(tier, f"Tier {tier}")
    return ""


def read_offdeck_posture(path: Path = STATUS_FILE) -> dict[str, Any]:
    """osint_server.read_posture over the status file; {} when that gate cannot be loaded."""
    osint = Path(__file__).resolve().parents[2] / "osint"
    if str(osint) not in sys.path:
        sys.path.insert(0, str(osint))
    try:
        import osint_server  # noqa: PLC0415  (the Workbench's gate; imported only when asked)
    except Exception:  # noqa: BLE001 - Orion Tools reports the import failure itself (ir.py)
        return {}
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        text = None
    return osint_server.read_posture(text)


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
    "asked-start":     ("STARTING…", "warn", "start requested {ago} — waiting for the deck to apply it; {now}"),
    "asked-stop":      ("STOPPING…", "warn", "stop requested {ago} — waiting for the deck to apply it; {now}"),
    "asked-follow":    ("PENDING", "warn", "return to {tier} requested {ago} — waiting for the deck to apply it; {now}"),
    "tier-start":      ("STARTING…", "warn", "{what} requested {ago} — waiting for the deck to apply it; {now}"),
    "tier-stop":       ("STOPPING…", "warn", "{what} requested {ago} — waiting for the deck to apply it; {now}"),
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
    "stopped":         ("STOPPED", "off", "{who}"),       # off on purpose: grey word, OFF light (DEC-PHASE13-094)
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
