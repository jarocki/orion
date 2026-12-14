"""netpic_view — the Cockpit Network tab's words for the passive network picture (#93, #94).

The analysis is network_picture.collect() and the two probes are
gateway_probes, run through osint_server.run_active(): this module only turns
their dicts into lines, words and colours, the same way the Workbench's
network.js turns /api/network.json into a page. No GTK here, so it is tested
with fixtures (tests/unit/test_netpic_view.py).

@decision DEC-PHASE13-086
@title The Cockpit's Network tab carries the whole "This network" picture and
  its two probes, from the same modules the Workbench page reads
@status accepted
@rationale John (v3.2.0 candidate): "What did you do with all of the detail
  that was in 'This Network'???? ... I wanted you to integrate it into the
  Network tab of the cockpit." Nothing had been removed: the Workbench page
  and /api/network.json answered 200 at HEAD with the full picture. But the
  Cockpit carried only two headline lines on LIVE, and since #202 the first
  of them gives way to "N new hosts" whenever a host is new, and Orion Tools'
  "This network" tile opened the Workbench launcher instead of the page. So
  the detail lived one browser and two clicks away from where he looks. The
  Network tab now draws all of it: host count, local/internet split, Zeek and
  OUI state, protocol chatter (WPAD, NetBIOS/SMB, LLMNR, mDNS, LDAP, DHCP,
  SSDP/UPnP, IoT), the neighbour table with vendors, and the gateway and
  upstream probes. One source, three surfaces:
    - collect() here calls network_picture.collect(); it never reads
      `ip neigh`, a Zeek log or the OUI table itself, so the tab, LIVE and
      the page cannot disagree about what was seen (DEC-PHASE13-046);
    - a probe runs only from a button, through osint_server.run_active(), the
      function the page's POST runs, so the posture gate is the same
      outbound_verdict() (DEC-PHASE13-047): at Tier 2 or an unknown posture
      the upstream probe returns its refusal and transmits nothing. The tab
      also shows what that gate says NOW, before anything is pressed;
    - the Workbench page stays; the tab's "Open the page" opens it.
"""
# #232 / DEC-PHASE13-218: the page is now Vantage and the button "Open
# Vantage"; the names quoted in DEC-PHASE13-086 are the names of the time.
from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any, Callable

_SCRIPTS = Path(__file__).resolve().parents[2]
for _sub in ("awareness", "osint"):
    if str(_SCRIPTS / _sub) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / _sub))
import gateway_probes as GP  # noqa: E402  (describe()/EXTENSIONS only; transmitters run via osint_server)
import network_picture as NP  # noqa: E402  (DEC-PHASE13-046: the one reader)

from .optional_view import AMBER, CYAN, DIM, GREEN, OFF, RED  # noqa: E402

#: the page's look-back choices (network/index.html), in seconds
WINDOWS = ((300, "5 min"), (900, "15 min"), (3600, "1 hour"), (21600, "6 hours"))
SIGHTING_ORDER = ("wpad", "netbios", "llmnr", "mdns", "ldap", "dhcp", "ssdp", "iot")
#: sighting state -> (word, colour, level for tiles.LEVEL_COLOR)
SIGHT_LOOK = {"present": ("PRESENT", AMBER), "absent": ("ABSENT", GREEN), "unknown": ("UNKNOWN", OFF)}
ARP_COLUMNS = ("Address", "MAC", "Vendor (OUI)", "State", "Interface", "Notes")


def _server():
    """osint_server, imported on first use: the Cockpit does not pay for it at start."""
    import osint_server  # noqa: PLC0415
    return osint_server


def gate_now(server: Callable[[], Any] | None = None) -> dict:
    """What the upstream gate says right now (osint_server.current_outbound). Never raises."""
    try:
        return (server or _server)().current_outbound()
    except Exception as exc:  # noqa: BLE001 - shown, never hidden; fails closed like the gate
        return {"allowed": False, "state": "posture-unknown",
                "headline": f"the posture gate could not be read: {exc}", "remedy": ""}


def collect(window: float = NP.WINDOW_SECONDS, picture: Callable[..., dict] = NP.collect,
            gate: Callable[[], dict] | None = None) -> dict:
    """Worker thread: the picture and the gate. Reads only; transmits nothing."""
    return {"picture": picture(window=window), "gate": (gate or gate_now)()}


def run_probe(probe_id: str, server: Callable[[], Any] | None = None) -> dict:
    """The operator pressed a probe button: run it exactly as the page's POST does
    (osint_server.run_active: the gate first, then gateway_probes)."""
    endpoint = next(e["endpoint"] for e in GP.EXTENSIONS if e["id"] == probe_id)
    return (server or _server)().run_active(endpoint)


# ---------------------------------------------------------------- pure views

def _fmt_bytes(n: Any) -> str:
    if n is None:
        return "—"
    n = float(n)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TiB"


def _fmt_ts(ts: Any) -> str:
    return time.strftime("%H:%M:%S", time.localtime(float(ts))) if ts else "—"


def headline(pic: dict) -> str:
    s = pic.get("summary") or {}
    return f"{s.get('headline', '')} — {s.get('split_line', '')}"


def glance(pic: dict) -> list[dict]:
    """The at-a-glance tiles: [{'name','word','color','line'}]."""
    s = pic.get("summary") or {}
    h = pic.get("hosts") or {}
    win = s.get("window", "")
    zeek_hosts = "conn.log" in (h.get("sources") or [])
    hosts_line = (f"{h.get('from_neigh', 0)} from the neighbour table"
                  + (f", {h.get('zeek_only', 0)} only in Zeek conn.log ({win})" if zeek_hosts
                     else "; Zeek conn.log not available")
                  + f" · {s.get('label', NP.OBSERVED_LABEL)}. {h.get('neigh_note', '')}")
    out = [{"name": "Active hosts", "word": f"{s.get('hosts', 0)}{' (AT LEAST)' if s.get('lower_bound') else ''}",
            "color": CYAN, "line": hosts_line}]
    sp = pic.get("split") or {}
    if sp.get("available"):
        loc, inet = sp.get("local") or {}, sp.get("internet") or {}
        out.append({"name": "Local vs internet", "word": f"{sp['local_pct']:.0f}% / {sp['internet_pct']:.0f}%",
                    "color": GREEN,
                    "line": (f"by {sp.get('basis')} over {sp.get('conns')} connections in Zeek conn.log, {win}. "
                             f"local {_fmt_bytes(loc.get('bytes'))} in {loc.get('conns')} conns; internet "
                             f"{_fmt_bytes(inet.get('bytes'))} in {inet.get('conns')} conns. RFC 1918 "
                             "classification, not location.")})
    else:
        out.append({"name": "Local vs internet", "word": "UNKNOWN", "color": OFF,
                    "line": f"{sp.get('reason') or 'needs Zeek conn.log'} — not shown as 0/0."})
    z = pic.get("zeek") or {}
    ok = z.get("state") == "ok"
    out.append({"name": "Zeek", "word": str(z.get("state") or "unknown").upper(),
                "color": GREEN if ok else RED if z.get("state") == "unreadable"
                else DIM if z.get("state") == "not running" else AMBER,     # off on purpose at Tier 0: grey
                "line": (f"reading {', '.join(z.get('logs') or [])} in {', '.join(z.get('sources') or [z.get('dir', '')])}"
                         + (f". {z['reason']}" if z.get("reason") else "")) if ok else (z.get("reason") or "")})
    o = pic.get("oui") or {}
    out.append({"name": "OUI registry", "word": f"{o.get('entries', 0):,} PREFIXES" if o.get("source") else "NONE",
                "color": GREEN if o.get("source") else AMBER,
                "line": o.get("source") or f"{o.get('reason', '')} — sudo apt install ieee-data"})
    b = pic.get("bounded") or {}
    out.append({"name": "Engine", "word": f"{b.get('elapsed_ms', 0)} MS", "color": DIM,
                "line": (f"budget {b.get('budget_seconds')} s; host cap {(b.get('caps') or {}).get('hosts', '—')}; "
                         "log tails capped per file; reads only, sends nothing")})
    return out


def banners(pic: dict) -> list[tuple[str, str]]:
    """[(level 'error'|'warn'|'info', text)]: what is degraded and how to fix it."""
    out: list[tuple[str, str]] = []
    z = pic.get("zeek") or {}
    degraded = [k.replace("sightings.", "") for k in pic.get("degraded") or []]
    if z.get("state") == "not running" and z.get("sources"):
        # #222: a stopped sensor's leftover logs are history, not a live picture.
        out.append(("info", f"Zeek is not running: the rows below come from the logs it left in "
                    f"{', '.join(z['sources'])}; nothing newer is seen. Fix: raise the posture to Tier 1 "
                    "(Zeek runs at Tier 1 and 2), or Orion Tools → Sensors → Start."))
    elif z.get("state") != "ok":
        remedy = ("read the Zeek log directory as a user that can" if z.get("state") == "unreadable"
                  else "wait for its first logs; if this stays: journalctl -u 'orionx-zeek@*'"
                  if z.get("state") == "starting"
                  else "raise the posture to Tier 1 (Zeek runs at Tier 1 and 2), or Orion Tools → Sensors → Start"
                  if z.get("installed") else f"{NP.INSTALL_ZEEK}, or raise the posture to Tier 1")
        out.append(("error" if z.get("state") == "unreadable" else "info" if z.get("installed") else "warn",
                    f"Zeek is {z.get('state') or 'unavailable'}: this picture is neighbour table and OUI only. "
                    f"Shown as unknown, not as zero: {', '.join(degraded) or 'none'}. Fix: {remedy}."))
    elif degraded:
        out.append(("warn", f"Some Zeek logs are missing; rows marked unknown needed them: {', '.join(degraded)}."))
    if (pic.get("bounded") or {}).get("lower_bound"):
        out.append(("info", "Counts are a lower bound: "
                    + " ".join(r for r in pic.get("reasons") or [] if "lower bound" in r)))
    return out


def sightings(pic: dict) -> list[dict]:
    """Protocol chatter tiles in the page's order: [{'name','word','color','line','tip'}]."""
    s_all = pic.get("sightings") or {}
    win = (pic.get("summary") or {}).get("window", "")
    out = []
    for key in SIGHTING_ORDER:
        s = s_all.get(key)
        if not s:
            continue
        word, color = SIGHT_LOOK.get(s.get("state"), ("UNKNOWN", OFF))
        if s.get("state") == "unknown":
            line = f"needs Zeek {' or '.join(s.get('needs') or [])}"
        else:
            bits = [f"{s.get('count', 0)} record{'s' if s.get('count') != 1 else ''}"]
            if s.get("hosts"):
                bits.append("from " + ", ".join(s["hosts"]) + (" …" if s.get("hosts_truncated") else ""))
            bits.append(f"last {_fmt_ts(s.get('last_ts'))}" if s.get("state") == "present" else f"none in {win}")
            bits.append(", ".join(s.get("sources") or []) or "—")
            line = " · ".join(bits)
            if s.get("samples"):
                line += "\n" + ("seen: " if key != "dhcp" else "names: ") + " · ".join(s["samples"])
            if s.get("servers"):
                line += "\nserver(s): " + ", ".join(s["servers"])
        detail = (s.get("detail") or "") + (" [heuristic]" if s.get("heuristic") else "")
        out.append({"name": s.get("label") or key, "word": word, "color": color,
                    "line": line + ("\n" + detail if detail and s.get("state") != "unknown" else ""), "tip": detail})
    return out


def sighting_count(pic: dict) -> str:
    st = [((pic.get("sightings") or {}).get(k) or {}).get("state") for k in SIGHTING_ORDER]
    return " · ".join(f"{st.count(x)} {x}" for x in ("present", "absent", "unknown") if st.count(x))


def neighbours(pic: dict) -> tuple[str, list[tuple[str, ...]]]:
    """(summary line, rows for ARP_COLUMNS)."""
    arp = pic.get("arp") or {}
    rows = []
    for r in arp.get("rows") or []:
        notes = ", ".join(x for x in ("router flag" if r.get("router") else "",
                                      "randomised address" if r.get("random_mac") else "") if x)
        rows.append((r.get("ip", ""), r.get("mac", ""), r.get("vendor") or f"({r.get('vendor_note') or '—'})",
                     (r.get("state") or "—") + ("" if r.get("live") else " (not live)"), r.get("dev") or "—", notes))
    if rows:
        line = (f"{arp.get('count', len(rows))} entries, {arp.get('live', 0)} live · from {arp.get('source', 'ip neigh')}"
                + (f" · showing the first {len(rows)}" if arp.get("truncated") else "")
                + " · these age by the kernel's rules, not by the window")
    else:
        why = " ".join(r for r in pic.get("reasons") or [] if r.startswith("ip neigh"))
        line = "No neighbour entries with a hardware address. " + why
    return line, rows


def gate_line(verdict: dict) -> tuple[str, str]:
    """(text, colour): may the upstream probe transmit if pressed now?"""
    if verdict.get("allowed"):
        return f"posture gate now: allowed — {verdict.get('headline', '')}", GREEN
    return (f"posture gate now: REFUSED — {verdict.get('headline', '')}. Pressing shows the refusal and "
            "sends nothing.", AMBER if verdict.get("state") == "no-route" else RED)


def probe_card(idle: dict, entry: dict | None) -> dict:
    """{'title','label','what','sends','button','lines':[(kind, text)]} for one probe.

    kind: 'head' | 'claim' | 'kv' | 'warn' | 'error' | 'dim' | 'code'."""
    it = entry or idle
    lines: list[tuple[str, str]] = []
    if it.get("state") == "refused" and it.get("refusal"):
        r = it["refusal"]
        lines += [("error", r.get("headline") or "Refused"),
                  ("claim", f"{r.get('label', '')} · refused by orionx-osint's gate · {r.get('state', '')}")]
        for k, lab in (("what", "What was not sent"), ("so_what", "Why"), ("still_works", "Still works")):
            if r.get(k):
                lines.append(("kv", f"{lab}: {r[k]}"))
        if r.get("remedy"):
            lines.append(("code", r["remedy"]))
    elif it.get("state") not in (None, "idle") and it.get("result") is not None:
        lines.append(("dim", f"state: {it.get('state')} · {_fmt_ts(it.get('generated'))}"))
        lines += _gateway_lines(it) if idle.get("id") == "gateway" else _outbound_lines(it)
    return {"title": idle.get("label", idle.get("id")),
            "label": idle.get("claim_label") or idle.get("probe_label") or "",
            "what": idle.get("what", ""),
            "sends": f"Gated by {idle.get('gated_by', '—')}. Pressing sends: {idle.get('sends', '—')}",
            "button": idle.get("button", "Run") if not entry else "Run again", "lines": lines}


def _gateway_lines(it: dict) -> list[tuple[str, str]]:
    r = it.get("result") or {}
    claim = it.get("claim_label") or r.get("claim_label") or GP.GATEWAY_CLAIM_LABEL
    out: list[tuple[str, str]] = []
    if r.get("caution"):
        out.append(("warn", f"Transmitted at a raised posture: {r['caution']}"))
    if not r.get("answered"):
        out.append(("warn", f"The gateway did not answer. {r.get('note') or 'No SSDP answer.'}"))
    dv = r.get("device")
    if dv:
        out.append(("head", f"Identity — {claim}"))
        for k, lab in (("friendly_name", "Friendly name"), ("manufacturer", "Manufacturer"), ("model_name", "Model"),
                       ("model_number", "Model number"), ("model_description", "Description"),
                       ("server", "SSDP server"), ("peer", "Answered from"), ("location", "Description URL")):
            if dv.get(k):
                out.append(("kv", f"{lab}: {dv[k]}"))
    w = r.get("wan")
    if w:
        out.append(("head", f"WAN — {claim}"))
        if w.get("external_ip"):
            out.append(("kv", f"External IP: {w['external_ip']} ({w.get('external_ip_class')})"))
        for k, lab in (("access_type", "Access type"), ("link_status", "Link status"),
                       ("downstream_label", "Downstream rate"), ("upstream_label", "Upstream rate")):
            if w.get(k):
                out.append(("kv", f"{lab}: {w[k]}"))
    out += [("error", f"Not answered: {e}") for e in r.get("errors") or []]
    out += [("dim", f"Not followed: {s.get('location')} — {s.get('why')}") for s in r.get("skipped") or []]
    out.append(("dim", f"Sent ({r.get('elapsed_ms', 0)} ms):"))
    out += [("kv", f"Sent: {x}") for x in r.get("sent") or []]
    return out


def _outbound_lines(it: dict) -> list[tuple[str, str]]:
    r = it.get("result") or {}
    out: list[tuple[str, str]] = []
    d = r.get("dns")
    if d:
        out.append(("head", f"DNS — {d.get('verdict')}"))
        # #232: one label/value row per lookup, so each answer can be read and
        # copied on its own instead of one run-together sentence per name.
        for row in d.get("rows") or []:
            out.append(("kv", f"{row.get('name')} · system resolver: "
                              f"{', '.join(row.get('system') or []) or '—'} ({row.get('system_verdict')})"))
            out.append(("kv", f"{row.get('name')} · direct: "
                              f"{', '.join(row.get('direct') or []) or '—'} ({row.get('direct_verdict')})"))
        nx = d.get("nxdomain") or {}
        if nx:
            out.append(("kv", f"{nx.get('name')} (must not exist): {nx.get('verdict')}"))
    if r.get("captive"):
        out.append(("head", f"Captive portal — {r['captive'].get('verdict')} ({r['captive'].get('url')})"))
    p = r.get("ports")
    if p:
        out.append(("head", f"Ports — {p.get('verdict')}"))
        out += [("kv", f"{row.get('port')} {row.get('host')} ({row.get('service')}): {row.get('result')}")
                for row in p.get("rows") or []]
        if p.get("note"):
            out.append(("dim", p["note"]))
    out += [("error", e) for e in r.get("errors") or []]
    out.append(("dim", f"Sent ({r.get('elapsed_ms', 0)} ms): {r.get('sent') or ''}"))
    return out


def split_kv(text: str) -> tuple[str, str]:
    """(label, value) of a 'kv' line: split at the first ': ', so an IPv6
    value (colons, no space) stays whole. No separator: ('', text)."""
    label, sep, value = text.partition(": ")
    return (label, value) if sep else ("", text)


def footer(pic: dict) -> str:
    s = pic.get("summary") or {}
    return (f"generated {_fmt_ts(pic.get('generated'))} · window {s.get('window', '')} · {pic.get('label', '')} · "
            f"engine {(pic.get('bounded') or {}).get('elapsed_ms', '—')} ms · {pic.get('decision', '')} · "
            "data: scripts/awareness/network_picture.py (also LIVE's NETWORK panel and the Workbench page)")
