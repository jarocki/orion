#!/usr/bin/env python3
"""osint_server — the Orion Workbench (analyst toolbox), served on loopback.

This module is the single authority for the server. /usr/bin/orionx-osint is
a three-line entrypoint that imports main() from here, following the
nebula-mcp precedent (DEC-PHASE12-025): hook 0700 owns PATH symlinks and is
not edited by this slice, so the entrypoint ships as a real file via
includes.chroot rather than as a second symlink authority.

@decision DEC-PHASE12-043
@canonical
@title Local OSINT surface: launcher page, vendored CyberChef, local pew-pew map
@status accepted
@rationale Three things on this deck are web pages that must work with no
  network: the OSINT launcher, the vendored CyberChef, and the pew-pew map.
  None of them can be opened as file://. CyberChef constructs Web Workers and
  browsers refuse to do that from a file:// origin; the launcher and the map
  fetch their data as JSON and file:// fetch is blocked by the same-origin
  rules. So they need an origin, and the smallest honest one is a stdlib
  http.server bound to 127.0.0.1 that the operator starts and stops.

  It binds loopback only, never 0.0.0.0 — this is a deck that boots on
  networks someone already believes are compromised, and an attack map
  serving the deck's own detection history to the LAN would be a gift.

  It also answers two questions the pages cannot answer from inside the
  browser: what threat posture the deck is in, and whether there is a
  default route at all. Both decide whether an off-deck link may be offered,
  and both are read from local state — this process never reaches out to
  the network to find out whether the network is there.

@decision DEC-PHASE12-045
@canonical
@title GODSEYE on Orion-X: vendored static globe, posture-gated at the server
@status accepted
@rationale GODSEYE (VrushankPatel/godseye, Apache-2.0) is a CesiumJS globe
  whose every layer is a live third-party API. It is vendored here as a
  pre-built static bundle under /opt/orionx/osint/godseye/app and served by
  THIS server, because standing up a second loopback server would mean a
  second answer to "may this deck reach out right now" — and that question
  already has exactly one authority here: outbound_verdict().

  The gate is enforced where the bytes are handed over, not only in the
  page's JavaScript. A browser-side check is a courtesy; a server that
  refuses to serve the document is a control. At a blocked posture, or with
  no default route, a request for the globe returns 503 and a page that says
  what is not working, what the consequence is, what still works, and the
  command that changes it (docs/RESILIENCE.md rule 8).

  The five /api/ routes upstream serves from its Node backend answer 501
  with a named reason rather than a bare 404, because a 404 renders in
  GODSEYE as an empty layer, and an empty layer on this deck reads as
  "nothing is there" — which is a lie. Orion-X runs no Node at runtime.
"""

from __future__ import annotations

import argparse
import fcntl
import http.client
import http.server
import json
import signal
import os
import socketserver
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pewpew_feed  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "awareness"))
import deck_vitals  # noqa: E402  (DEC-PHASE12-049: same hostname/IP/vitals as the Cockpit)
import gateway_probes  # noqa: E402  (DEC-PHASE13-047: the two operator-initiated probes behind POST, #94)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "healing"))
import network_picture  # noqa: E402  (DEC-PHASE13-046: the same picture the Cockpit NETWORK panel draws, #93)
import workbench_browser  # noqa: E402  (DEC-PHASE13-118: the Workbench's Firefox profile and window)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import orionx_version  # noqa: E402  (DEC-PHASE13-210: the release label on every Workbench page)

# --- Where things are -------------------------------------------------------
DEFAULT_ROOT = Path(os.environ.get("ORIONX_OSINT_ROOT", "/opt/orionx/osint"))
WEB_ROOT = DEFAULT_ROOT        # set from --root in main(); build_status() reads links.json here
BUS = Path(os.environ.get("ORIONX_EVENT_LOG", pewpew_feed.EVENT_LOG))
POSTURE_STATUS = Path(os.environ.get("ORIONX_POSTURE_STATUS",
                                     "/run/orionx/posture-status.json"))
PROC_ROUTE = Path(os.environ.get("ORIONX_PROC_ROUTE", "/proc/net/route"))
PROC_ROUTE6 = Path(os.environ.get("ORIONX_PROC_ROUTE6", "/proc/net/ipv6_route"))

HOST = "127.0.0.1"
DEFAULT_PORT = 8787
PORT_TRIES = 8

# UX-06: the remedy names the surface that exists on this image.
POSTURE_REMEDY = ("Lower the posture in Orion Cockpit -> Settings -> Threat "
                  "posture (or: orionx-cockpit --settings) if reaching "
                  "out is appropriate.")

# @decision DEC-PHASE12-086
# @title The Workbench answers only requests addressed to loopback by name
# @status accepted
# @rationale QA round 1 (security F3). Binding 127.0.0.1 does not stop DNS
#   rebinding: a page the operator opens while researching an adversary can
#   rebind its own name to 127.0.0.1 and read /api/pewpew.json (what the IDS
#   sees, the deck's addresses, its posture). Every request must carry a Host
#   of 127.0.0.1, localhost or [::1] (with this server's port), and any Origin
#   it carries must be one of those same origins; Sec-Fetch-Site cross-site is
#   refused. Anything else gets 403 and a sentence saying why. Same allowlist
#   idea as Pivotglass (pivotglass/web/server.py _host_allowed). Every
#   response also carries X-Content-Type-Options: nosniff.
LOOPBACK_NAMES = ("127.0.0.1", "localhost", "[::1]")


def request_allowed(host: str | None, origin: str | None, fetch_site: str | None,
                    port: int) -> tuple[bool, str]:
    """Pure: may a request with these headers be answered? (ok, why-not)."""
    allowed = {"%s:%d" % (name, port) for name in LOOPBACK_NAMES}
    h = (host or "").strip().lower()
    if h not in allowed:
        return False, "Host %r is not this deck's loopback address" % (host or "")
    if (fetch_site or "").strip().lower() == "cross-site":
        return False, "cross-site request"
    o = (origin or "").strip().lower()
    if o and o != "null" and o not in {"http://" + a for a in allowed}:
        return False, "Origin %r is not this Workbench" % origin
    if o == "null":
        return False, "opaque (null) Origin"
    return True, ""

# Tier 2 is Deception: decoys are live on a network the operator has declared
# hostile. Reaching out to a public OSINT site from that network announces
# this deck to it. The launcher honours this; it is declared here, once.
OUTBOUND_BLOCKED_TIERS = ("2",)

# Bus reads are bounded. The spool is tmpfs and normally small, but a flood
# must not make this handler allocate the whole thing.
BUS_TAIL_BYTES = 2 * 1024 * 1024

# --- GODSEYE (DEC-PHASE12-045) ---------------------------------------------
# The vendored bundle lives under the OSINT web root, so it inherits this
# server's loopback binding and this server's posture authority.
GODSEYE_APP_PREFIX = "/godseye/app"

# Upstream GODSEYE proxies these through a Node service. Orion-X runs no Node
# at runtime, so they do not exist here. They answer 501 and name themselves;
# the alternative is a 404 the application draws as an empty layer.
GODSEYE_BACKEND_ROUTES = (
    ("/api/flights", "Aircraft via the upstream backend proxy"),
    ("/api/cctv/", "CCTV source index and frame grabs"),
    ("/api/radio/", "Radio station list and click-through"),
    ("/api/traffic/", "Traffic flow tiles and status"),
    ("/api/overpass", "OpenStreetMap Overpass queries"),
)


# ===========================================================================
# PURE: what the deck can honestly say about itself
# ===========================================================================

def read_default_route(text4: str, text6: str = "") -> dict[str, object]:
    """Is there a default route? Parsed from /proc, never probed over the wire.

    This answers "is this deck plugged into anything", which is NOT the same
    as "the internet is reachable". The UI must not claim the stronger thing,
    so the key is called `default_route`, not `online`.
    """
    iface = None
    for line in str(text4).splitlines()[1:]:
        fields = line.split()
        # Iface Destination Gateway Flags RefCnt Use Metric Mask ...
        if len(fields) >= 8 and fields[1] == "00000000":
            iface = fields[0]
            break
    v6 = False
    for line in str(text6).splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[0] == "0" * 32 and fields[1] == "00":
            v6 = True
            break
    return {"default_route": bool(iface) or v6,
            "interface": iface, "ipv6_default": v6}


def read_posture(text: str | None) -> dict[str, object]:
    """Tier + label from posture-status.json, fail-closed.

    Unreadable, missing or corrupt means posture UNKNOWN — and unknown
    blocks outbound links. The alternative (assume Tier 0, open the links)
    would mean a parse error silently lowers the deck's shields.
    """
    if not text:
        return {"tier": None, "label": "unknown",
                "known": False, "reason": "posture-status.json not readable",
                "outbound_allowed": False}
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return {"tier": None, "label": "unknown", "known": False,
                "reason": "posture-status.json is not valid JSON",
                "outbound_allowed": False}
    tier = str(data.get("tier", "")).strip()
    if tier not in ("0", "1", "2"):
        return {"tier": None, "label": "unknown", "known": False,
                "reason": "posture-status.json has no recognised tier",
                "outbound_allowed": False}
    return {
        "tier": tier,
        "label": str(data.get("label") or "Tier " + tier),
        "known": True,
        "reason": "",
        "outbound_allowed": tier not in OUTBOUND_BLOCKED_TIERS,
    }


def outbound_verdict(posture: dict, route: dict) -> dict[str, object]:
    """May the launcher offer a clickable off-deck link right now?

    Fail-closed and single-authority: the page asks this, it does not decide
    it. Every refusal names the consequence and the remedy, because a greyed
    link with no sentence beside it is the silent degradation this project
    keeps paying for (docs/RESILIENCE.md rule 8).
    """
    if not posture.get("known"):
        return {"allowed": False, "state": "posture-unknown",
                "headline": "Threat posture unknown — off-deck links disabled",
                "detail": str(posture.get("reason") or "posture state unavailable"),
                "remedy": "systemctl status orionx-postured  "
                          "# then re-open this page"}
    if not posture.get("outbound_allowed"):
        return {"allowed": False, "state": "shields-up",
                "headline": "%s — off-deck links disabled" % posture["label"],
                "detail": "Decoys are live on a network you have declared "
                          "hostile. Opening a public OSINT site from here "
                          "announces this deck to that network, and to the "
                          "site. The links stay listed so you can copy them "
                          "to a machine that should be making the request.",
                "remedy": POSTURE_REMEDY}
    if not route.get("default_route"):
        return {"allowed": False, "state": "no-route",
                "headline": "No default route — off-deck links unreachable",
                "detail": "Nothing on this list that needs the internet will "
                          "load. Everything under LOCAL TOOLS still works: "
                          "this deck does its own analysis.",
                "remedy": "nmcli device status   # or: ip route"}
    return {"allowed": True, "state": "ok",
            "headline": "Link present via %s" % (route.get("interface") or "default route"),
            "detail": "A default route exists. That is not proof the internet "
                      "is reachable — only that this deck has somewhere to "
                      "send packets.",
            "remedy": ""}


def godseye_backend_route(path: str) -> str | None:
    """Name the upstream Node route this request is asking for, or None.

    Pure. The point of naming it is that the refusal can name it too: an
    operator who sees "Aircraft via the upstream backend proxy — not served"
    knows which layer went quiet and why, which a 404 never tells them.
    """
    for prefix, label in GODSEYE_BACKEND_ROUTES:
        if path == prefix.rstrip("/") or path.startswith(prefix):
            return label
    return None


def godseye_gated(path: str) -> bool:
    """Is `path` one of the GODSEYE entry documents the posture gate governs?
    Pure. The handler asks this FIRST, so a static asset never pays for the
    posture/route reads (python P2-2: build_status, with a 0.15 s vitals
    sample and subprocesses, used to run for every file served)."""
    if not (path == GODSEYE_APP_PREFIX or path.startswith(GODSEYE_APP_PREFIX + "/")):
        return False
    return path.endswith("/") or path.endswith(".html") or path == GODSEYE_APP_PREFIX


def godseye_gate(path: str, outbound: dict) -> dict[str, object] | None:
    """May this request for the GODSEYE document be served? None = yes.

    Pure, and deliberately the ONLY place the question is answered for this
    bundle. It governs the entry documents, not every asset: without
    index.html the application never boots, and gating 400 static chunks
    would mean re-reading /proc and the posture file four hundred times to
    reach the same conclusion.

    GODSEYE has no offline mode. Its base imagery, its terrain and every one
    of its layers is a live third-party request. Served with no route it
    draws a featureless dark ellipsoid; served at a raised posture it
    announces this deck to several dozen hosts. Both are refusals here, and
    each says which.
    """
    if not godseye_gated(path):
        return None
    if outbound.get("allowed"):
        return None

    state = str(outbound.get("state") or "blocked")
    if state == "no-route":
        return {
            "state": state,
            "headline": "No default route — GODSEYE has nothing to draw",
            "what": "Every layer in GODSEYE is a live internet API, and so is "
                    "the map underneath them. With no route the globe would "
                    "render as a featureless dark sphere with no imagery, no "
                    "aircraft, no satellites and no seismic events.",
            "so_what": "That empty globe is indistinguishable from a quiet "
                       "world. It is not evidence that nothing is happening; "
                       "it is evidence that this deck asked nobody.",
            "still_works": "Everything under ON THIS DECK in the investigation "
                           "surface: CyberChef, the artifact tools, the "
                           "R.A.I.N. attack map of what THIS deck has seen.",
            "remedy": str(outbound.get("remedy") or "nmcli device status   # or: ip route"),
        }
    if state == "shields-up":
        return {
            "state": state,
            "headline": str(outbound.get("headline")
                            or "Raised posture — GODSEYE will not be served"),
            "what": "GODSEYE cannot be opened without contacting dozens of "
                    "third-party hosts, and roughly fifteen of its feeds go "
                    "through anonymous public relays (api.allorigins.win, "
                    "r.jina.ai) that see this deck's address and the exact "
                    "question being asked.",
            "so_what": "On a network you have declared hostile, that is an "
                       "announcement of this deck and of what it is looking "
                       "for. Decoys are live; this would undo them.",
            "still_works": "The whole local Workbench. The host "
                           "list is readable offline at "
                           "/opt/orionx/osint/godseye/HOSTS.txt.",
            "remedy": str(outbound.get("remedy") or POSTURE_REMEDY),
        }
    return {
        "state": state,
        "headline": str(outbound.get("headline")
                        or "Deck status unknown — GODSEYE will not be served"),
        "what": "This server could not establish what threat posture the deck "
                "is in. " + str(outbound.get("detail") or ""),
        "so_what": "Serving a page that reaches out to dozens of third "
                   "parties on an unknown posture is a decision this deck is "
                   "not entitled to make on your behalf. It fails closed.",
        "still_works": "The whole local Workbench.",
        "remedy": str(outbound.get("remedy")
                      or "systemctl status orionx-postured"),
    }


def godseye_refusal_html(refusal: dict) -> str:
    """The refusal page itself. Pure, self-contained, no external resource."""
    def esc(value: object) -> str:
        return (str(value).replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;"))
    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>GODSEYE not served</title><style>"
        "body{background:#0b0d11;color:#e6e8ec;font-family:system-ui,sans-serif;"
        "margin:0;padding:48px 20px;line-height:1.55}"
        "main{max-width:760px;margin:0 auto}"
        "h1{font-size:1.25rem;letter-spacing:.04em;color:#ff5f56;margin:0 0 4px}"
        "p.state{font-family:ui-monospace,monospace;font-size:.78rem;"
        "color:#6b7280;letter-spacing:.14em;text-transform:uppercase;margin:0 0 20px}"
        "h2{font-size:.78rem;letter-spacing:.18em;text-transform:uppercase;"
        "color:#ff6a13;margin:22px 0 4px}"
        "p{margin:0;color:#9aa0a6}"
        "code{display:block;margin-top:8px;background:#0a0c10;border:1px solid #242a35;"
        "border-radius:6px;padding:10px 12px;color:#ffb15c;font-size:.84rem;"
        "white-space:pre-wrap;overflow-x:auto}"
        "a{color:#7ab8ff}</style></head><body><main>"
        "<h1>" + esc(refusal.get("headline")) + "</h1>"
        "<p class=\"state\">GODSEYE &middot; refused by orionx-osint &middot; "
        + esc(refusal.get("state")) + "</p>"
        "<h2>What is not working</h2><p>" + esc(refusal.get("what")) + "</p>"
        "<h2>Why that matters</h2><p>" + esc(refusal.get("so_what")) + "</p>"
        "<h2>What still works</h2><p>" + esc(refusal.get("still_works")) + "</p>"
        "<h2>Remedy</h2><code>" + esc(refusal.get("remedy")) + "</code>"
        "<h2>Before you open it</h2><p>Read "
        "<a href=\"/godseye/HOSTS.txt\">/opt/orionx/osint/godseye/HOSTS.txt</a> "
        "&mdash; every host this bundle can contact, generated from the bytes "
        "that ship.</p>"
        "<p style=\"margin-top:26px\"><a href=\"/godseye/\">&larr; back to the "
        "GODSEYE preflight</a> &middot; <a href=\"/\">Workbench</a></p>"
        "</main></body></html>\n")


def geoip_state(country_db: Path, asn_db: Path) -> dict[str, object]:
    """Presence of the optional geolocation databases, re-asked every request."""
    have_reader = True
    try:
        import maxminddb  # noqa: F401
    except ImportError:
        have_reader = False
    country = country_db.is_file()
    return {
        "available": bool(country and have_reader),
        "country_db": str(country_db),
        "country_db_present": country,
        "asn_db": str(asn_db),
        "asn_db_present": asn_db.is_file(),
        "reader_installed": have_reader,
        "reason": ("" if (country and have_reader) else
                   ("python3-maxminddb is not installed" if not have_reader
                    else "no country database at " + str(country_db))),
        "remedy": pewpew_feed.GEOIP_REMEDY,
        "license": "DB-IP Lite, CC BY 4.0 — see /opt/orionx/osint/GEOIP.txt",
    }


# ===========================================================================
# IMPURE: reading the deck
# ===========================================================================

def _read(path: Path, limit: int | None = None) -> str | None:
    try:
        if limit is None:
            return path.read_text(encoding="utf-8", errors="replace")
        with path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(0, size - limit))
            data = handle.read()
        if limit and len(data) == limit:
            data = data.split(b"\n", 1)[-1]      # drop the partial first line
        return data.decode("utf-8", errors="replace")
    except OSError:
        return None


#: Why each optional GeoIP database failed to open on the last attempt
#: (path -> error). Surfaced in the pew-pew feed so "no geolocation" says why.
GEOIP_OPEN_ERRORS: dict[str, str] = {}


def open_geoip():
    """Open the optional databases, or return (None, None). Never raises."""
    try:
        import maxminddb
    except ImportError:
        return None, None
    country = asn = None
    GEOIP_OPEN_ERRORS.clear()
    for path, slot in ((pewpew_feed.GEOIP_COUNTRY_DB, "country"),
                       (pewpew_feed.GEOIP_ASN_DB, "asn")):
        if not Path(path).is_file():
            continue
        try:
            reader = maxminddb.open_database(path)
        except Exception as exc:                           # noqa: BLE001 - any reader fault
            GEOIP_OPEN_ERRORS[str(path)] = repr(exc)[:200]
            continue
        if slot == "country":
            country = _CountryShim(reader)
        else:
            asn = _AsnShim(reader)
    return country, asn


class _CountryShim:
    """Adapts maxminddb's raw .get() to the .country() locate() expects."""

    def __init__(self, reader):
        self._reader = reader

    def country(self, ip: str):
        return self._reader.get(ip)


class _AsnShim:
    def __init__(self, reader):
        self._reader = reader

    def asn(self, ip: str):
        return self._reader.get(ip)


def load_installable(root: Path) -> list[dict]:
    """links.json's installable entries, or [] on any failure. Never raises."""
    try:
        data = json.loads((Path(root) / "links.json").read_text(encoding="utf-8"))
        items = data.get("installable", [])
        return [i for i in items if isinstance(i, dict) and i.get("id")]
    except (OSError, ValueError, AttributeError):
        return []


# @decision DEC-PHASE12-052
# @title Optional features are listed on the Workbench with their
#   real state, taken from each installer's own idempotence probe
# @status superseded
# @date 2026-10-05
# @rationale v2.2.0-rc6: the Workbench's Optional section was
#   missing Piper voice, Element and gomuks, and said nothing about
#   whether an installer had been run. /api/status.json now reports
#   installed / not installed from the installer's own probe
#   (optional_state() is pure: installed only from evidence), an entry
#   without evidence is shown as unknown rather than claimed, and the
#   Piper card states what the voice costs and that espeak-ng speaks
#   without it.
#   Superseded 2026-11-26 by DEC-PHASE13-061 (#200): the state now comes from
#   orionx-optional, and optional_state() is gone.
# @decision DEC-PHASE13-049
# @title The Control Center is a launcher that names where each control went; its controls moved, nothing stays as a fallback
# @status accepted
# @rationale #95, under DEC-PHASE13-048. Its window went in DEC-PHASE12-053, but
#   its sections stayed as Cockpit tabs and kept being the only writers of
#   several settings, with tool controls among them. Each control now has one
#   home: posture, R.A.I.N., the theme and the DJ deck in the Cockpit settings
#   drawer; the autonomy grid and Nebula warm-up in the Workbench's Engine
#   section; the optional installers in the Workbench's Optional section, which
#   already had them. The Workbench page stays read-only and hands over the
#   command (orionx-heal autonomy, nebula warmup): a loopback page that could
#   grant "autonomous" to kill_process is a target for any tab that reaches
#   127.0.0.1, and a terminal is where the Workbench already runs things. The
#   superseded code went in the same change: the Auto-Healing tab (which also
#   wrote "propose" for every unset class whenever the Cockpit was built, so
#   opening a window granted consent), the Awareness tab's posture and R.A.I.N.
#   block, the Nebula tab's warm-up button and the Orion Tools tab's installer
#   grid and theme button. Keeping any of them "as a fallback" would leave two
#   writers for one file, which is the bug this exists to remove.
#   `orionx-control-center` stays one release, as a launcher: `--tab KEY`
#   opens a tab, or a moved control's new home after saying where it went;
#   `--where` prints MOVED. Then it can go with its menu entry.
#
#   Moved here 2026-11-26 from control_center/moved.py when the orionx-control-center
#   launcher was removed (#192). Its rule for this loopback page stands;
#   the controls it moved to the Workbench returned to the Cockpit in
#   #199-#201 (DEC-PHASE13-060..062), and the page mirrors them read-only.

# @decision DEC-PHASE13-061
# @category OSINT
# @title The Workbench mirrors orionx-optional read-only and hands management to the Cockpit
# @status accepted
# @rationale #200. The Workbench computed its own optional-tool state
#   (optional_state(), from file probes) while #197 made `orionx-optional
#   status` the authority: two answers to one question drift. The status now
#   carries the helper's own JSON (groups, state, reason, version), cached for
#   15 s because the helper resolves each download host. The page stays
#   read-only (DEC-PHASE13-049: a loopback page that runs root actions is a
#   target for any tab that reaches 127.0.0.1). Its one action, "Manage in
#   Cockpit", is a POST that only opens `orionx-cockpit --tab tools --focus ID`
#   as this user, behind the same guards as the probes (#94): loopback Host and
#   Origin, the X-Orionx-Operator header, and an ID from the catalogue.
#   Installing, removing and the password prompt stay in the Cockpit.
OPTIONAL_HELPER = Path(os.environ.get("ORIONX_OPTIONAL_HELPER", "/opt/orionx/scripts/optional/orionx-optional"))
OPTIONAL_TTL = 15.0
_OPT_CACHE: dict = {"at": 0.0, "data": None}
_OPT_LOCK = threading.Lock()


def _optional_helper() -> Path:
    if OPTIONAL_HELPER.exists():
        return OPTIONAL_HELPER
    return Path(__file__).resolve().parents[1] / "optional" / "orionx-optional"   # a checkout


def optional_status(run=subprocess.run, now=time.time) -> dict:
    """`orionx-optional status --json`, cached OPTIONAL_TTL s; {'error': why} on failure. Never raises."""
    with _OPT_LOCK:
        if _OPT_CACHE["data"] is not None and now() - _OPT_CACHE["at"] < OPTIONAL_TTL:
            return _OPT_CACHE["data"]
    helper = _optional_helper()
    try:
        r = run([sys.executable, str(helper), "status", "--json"], capture_output=True, text=True,
                timeout=30, check=False)
        if r.returncode != 0:
            data = {"error": "orionx-optional status exited %d: %s" % (r.returncode, (r.stderr or "").strip()[:200])}
        else:
            data = json.loads(r.stdout)
            if not isinstance(data, dict) or "tools" not in data:
                data = {"error": "orionx-optional status returned no tool list"}
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        data = {"error": "could not ask orionx-optional (%s): %s" % (helper, exc)}
    with _OPT_LOCK:
        _OPT_CACHE.update(at=now(), data=data)
    return data


def _launch_cockpit(args: list[str], popen) -> tuple[int, dict]:
    exe = shutil.which("orionx-cockpit")
    if not exe:
        return 503, {"error": "cockpit-missing", "detail": "orionx-cockpit is not on PATH on this deck"}
    try:
        popen([exe] + args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
              stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as exc:
        return 500, {"error": "cockpit-failed", "detail": str(exc)}
    return 200, {"ok": True}


def open_cockpit(tool_id: str, ids: list[str], popen=subprocess.Popen) -> tuple[int, dict]:
    """(http status, body) for POST /api/optional/open: open the Cockpit on one tool."""
    if tool_id not in ids:
        return 400, {"error": "unknown-tool", "detail": "not an optional tool id: %r" % (tool_id,)}
    code, body = _launch_cockpit(["--tab", "tools", "--focus", tool_id], popen)
    return code, (dict(body, opened=tool_id) if code == 200 else body)


def open_cockpit_settings(popen=subprocess.Popen) -> tuple[int, dict]:
    """POST /api/cockpit/settings (#201): open the Cockpit with its Settings drawer (Engine) out."""
    code, body = _launch_cockpit(["--settings"], popen)
    return code, (dict(body, opened="settings") if code == 200 else body)


def current_outbound() -> dict:
    """outbound_verdict from the two local reads only (no vitals, no GeoIP):
    what the GODSEYE gate needs, and nothing it does not."""
    route = read_default_route(_read(PROC_ROUTE) or "", _read(PROC_ROUTE6) or "")
    return outbound_verdict(read_posture(_read(POSTURE_STATUS)), route)


# --- Operator-initiated probes (#94, DEC-PHASE13-047) -----------------------
# The only two routes on this server that transmit anything. POST only (a GET,
# a prefetch or a page load can never trigger them), and only with the
# X-Orionx-Operator header the page's button sends: a custom header forces a
# CORS preflight this server never answers, so a cross-site form cannot fire
# a probe even before request_allowed() refuses its Origin. One probe at a
# time, server-wide. Both pass the SAME outbound_verdict() the GODSEYE gate
# uses: Part B refuses on it, Part A only records it (the segment is local).
ACTIVE_ROUTES = ("/api/network/gateway", "/api/network/outbound")
OPERATOR_HEADER = "X-Orionx-Operator"
OPEN_ROUTE = "/api/optional/open"   # #200: opens the Cockpit as this user; never installs
SETTINGS_ROUTE = "/api/cockpit/settings"   # #201: opens the Cockpit's Settings drawer; never writes consent
OPEN_ROUTES = (OPEN_ROUTE, SETTINGS_ROUTE)
_PROBE_LOCK = threading.Lock()


def run_active(path: str) -> dict:
    """Run the probe a POST to `path` asks for, gated by the current posture."""
    verdict = current_outbound()
    if path == "/api/network/outbound":
        return gateway_probes.run_outbound(verdict)
    return gateway_probes.run_gateway(verdict)
# #201 (DEC-PHASE13-062): the engine state is computed once, in healing/engine_view.py,
# for this page's read-only cards and the Cockpit's controls.
from engine_view import WARMUP_LOG, WARMUP_WANTS, engine_state  # noqa: E402,F401


def build_status() -> dict:
    route = read_default_route(_read(PROC_ROUTE) or "", _read(PROC_ROUTE6) or "")
    posture = read_posture(_read(POSTURE_STATUS))
    geo = geoip_state(Path(pewpew_feed.GEOIP_COUNTRY_DB),
                      Path(pewpew_feed.GEOIP_ASN_DB))
    bus_present = BUS.is_file()
    deck = deck_vitals.collect(sample=0.15)
    # The Workbench strip colours CPU/mem/disk from deck_vitals' own grades
    # (THRESHOLDS, the table the Cockpit uses), never from lines of its own.
    deck["levels"] = deck_vitals.resource_levels(deck)
    return {
        "schema": 1,
        "generated": time.time(),
        "decision": "DEC-PHASE12-043",
        "route": route,
        "posture": posture,
        "outbound": outbound_verdict(posture, route),
        "deck": deck,
        "geoip": geo,
        "server": {"pid": os.getpid(), "root": str(WEB_ROOT)},
        # DEC-PHASE13-061 (#200): the helper's own answer, not a second probe
        # (supersedes DEC-PHASE12-052's optional_state()).
        "optional": optional_status(),
        # #95: tool controls that used to be Cockpit tabs (DEC-PHASE13-049).
        "engine": engine_state(),
        "bus": {
            "path": str(BUS),
            "present": bus_present,
            "reason": "" if bus_present else (
                "the R.A.I.N. event bus does not exist yet. It is created by "
                "the first detector that publishes; on a quiet deck that is "
                "normal, and the map will stay empty until something happens."),
            "remedy": "" if bus_present else "systemctl status orionx-scanwatch orionx-postured",
        },
    }


def build_pewpew(window: float) -> dict:
    country, asn = open_geoip()
    text = _read(BUS, BUS_TAIL_BYTES)
    geo = geoip_state(Path(pewpew_feed.GEOIP_COUNTRY_DB),
                      Path(pewpew_feed.GEOIP_ASN_DB))
    if text is None:
        feed = pewpew_feed.build_feed([], window=window, geoip_state=geo)
        feed["bus_readable"] = False
        feed["bus_path"] = str(BUS)
        return feed
    if GEOIP_OPEN_ERRORS:
        geo = dict(geo, open_errors=dict(GEOIP_OPEN_ERRORS))
    feed = pewpew_feed.build_feed(text.splitlines(), window=window,
                                  reader=country, asn_reader=asn,
                                  geoip_state=geo)
    feed["bus_readable"] = True
    feed["bus_path"] = str(BUS)
    return feed


# ===========================================================================
# The server
# ===========================================================================

class Handler(http.server.SimpleHTTPRequestHandler):
    """Static files from the web root, plus two JSON endpoints."""

    server_version = "orionx-osint"
    sys_version = ""
    window = pewpew_feed.DEFAULT_WINDOW_SECONDS

    def log_message(self, fmt, *args):           # noqa: A003
        if os.environ.get("ORIONX_OSINT_VERBOSE"):
            sys.stderr.write("[orionx-osint] " + (fmt % args) + "\n")

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _refuse_foreign(self) -> bool:
        """DEC-PHASE12-086: 403 anything not addressed to loopback by name."""
        ok, why = request_allowed(self.headers.get("Host"), self.headers.get("Origin"),
                                  self.headers.get("Sec-Fetch-Site"),
                                  self.server.server_address[1])
        if ok:
            return False
        body = ("403 refused: %s. The Orion Workbench answers only "
                "http://127.0.0.1:%d/ (or localhost) opened on this deck; a "
                "page that rebinds another name to this address cannot read "
                "it.\n" % (why, self.server.server_address[1])).encode("utf-8")
        self.send_response(403)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        return True

    def do_HEAD(self):                           # noqa: N802
        if self._refuse_foreign():
            return
        super().do_HEAD()

    def _json(self, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json_status(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _html_status(self, code: int, html: str) -> None:
        body = html.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _window(self) -> float:
        """Look-back from ?window=, clamped. An unbounded window would let a
        page ask this handler to parse the whole spool on every poll."""
        _, _, query = self.path.partition("?")
        for part in query.split("&"):
            key, _, value = part.partition("=")
            if key == "window":
                try:
                    return max(60.0, min(86400.0, float(value)))
                except ValueError:
                    break
        return self.window

    def _network_window(self) -> float:
        """?window= for /api/network.json, clamped by the engine's own rule so the
        page and the Cockpit (which uses the engine default) agree on the bounds."""
        _, _, query = self.path.partition("?")
        for part in query.split("&"):
            key, _, value = part.partition("=")
            if key == "window":
                return network_picture.clamp_window(value)
        return network_picture.WINDOW_SECONDS

    def do_GET(self):                            # noqa: N802
        if self._refuse_foreign():
            return
        path = self.path.split("?", 1)[0]
        if path == "/api/whoami.json":
            # DEC-PHASE13-117: constant-time identity, no sampling, no subprocess.
            self._json({"decision": "DEC-PHASE12-043", "pid": os.getpid(),
                        "port": self.server.server_address[1], "root": str(WEB_ROOT)})
            return
        if path == "/api/status.json":
            self._json(build_status())
            return
        if path == "/api/version.json":
            # DEC-PHASE13-210: /version.js draws the tag; the hover and the
            # copied text are details(), the same block --version --verbose prints.
            self._json({"tag": orionx_version.tag(), "details": orionx_version.details()})
            return
        if path == "/api/pewpew.json":
            self._json(build_pewpew(self._window()))
            return
        if path == "/api/network.json":
            # #93: the whole passive picture, from the module the Cockpit reads.
            # The engine clamps the window itself; the page's selector passes it.
            self._json(network_picture.collect(window=self._network_window()))
            return

        # GODSEYE's Node backend does not exist on this deck (DEC-PHASE12-045).
        label = godseye_backend_route(path)
        if label is not None:
            self._json_status(501, {
                "error": "no-node-backend",
                "route": path,
                "layer": label,
                "detail": "Orion-X runs no Node at runtime, so the upstream "
                          "GODSEYE backend that proxies this route is not "
                          "installed. This layer cannot work on this deck, "
                          "with or without a network.",
                "remedy": "See section F of /opt/orionx/osint/godseye/HOSTS.txt",
            })
            return

        refusal = godseye_gate(path, current_outbound()) if godseye_gated(path) else None
        if refusal is not None:
            self._html_status(503, godseye_refusal_html(refusal))
            return

        super().do_GET()

    def do_POST(self):                           # noqa: N802
        """#94: the two operator-initiated probes; #200: open the Cockpit on one
        optional tool. Nothing else accepts POST."""
        if self._refuse_foreign():
            return
        path = self.path.split("?", 1)[0]
        try:
            length = min(int(self.headers.get("Content-Length") or 0), 4096)
        except ValueError:
            length = 0
        body = self.rfile.read(length) if length else b""
        if path not in ACTIVE_ROUTES and path not in OPEN_ROUTES:
            self._json_status(405, {"error": "method-not-allowed", "route": path,
                                    "detail": "Only %s accept POST." % ", ".join(ACTIVE_ROUTES + OPEN_ROUTES)})
            return
        if self.headers.get(OPERATOR_HEADER) != "1":
            self._json_status(403, {"error": "not-operator-initiated", "route": path,
                                    "detail": "Probes run only from Vantage's buttons "
                                              "(header %s: 1)." % OPERATOR_HEADER})
            return
        if path == SETTINGS_ROUTE:
            code, payload = open_cockpit_settings()
            self._json_status(code, payload)
            return
        if path == OPEN_ROUTE:
            try:
                tool_id = str(json.loads(body.decode("utf-8") or "{}").get("id", ""))
            except (ValueError, AttributeError, UnicodeDecodeError):
                tool_id = ""
            code, payload = open_cockpit(tool_id, [i["id"] for i in load_installable(WEB_ROOT)])
            self._json_status(code, payload)
            return
        if not _PROBE_LOCK.acquire(blocking=False):
            self._json_status(409, {"error": "probe-running", "route": path,
                                    "detail": "Another probe is still running; this one was not started."})
            return
        try:
            entry = run_active(path)
        finally:
            _PROBE_LOCK.release()
        self._json(entry)


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def bind(root: Path, port: int, tries: int = PORT_TRIES):
    """Bind loopback, walking forward if the port is taken. Loopback only."""
    def factory(*args, **kwargs):
        return Handler(*args, directory=str(root), **kwargs)

    last = None
    for offset in range(max(1, tries)):
        try:
            return Server((HOST, port + offset), factory), port + offset
        except OSError as exc:
            last = exc
    raise SystemExit(
        "[orionx-osint] could not bind %s on ports %d-%d: %s\n"
        "               Another copy may already be running: try "
        "`ss -lntp | grep 87` and open the port it names."
        % (HOST, port, port + tries - 1, last))


# ===========================================================================
# One server per operator (UX-25, QA D3)
# ===========================================================================
# @decision DEC-PHASE12-087
# @title One Workbench server per operator, discoverable, reused, stoppable
# @status superseded
# @rationale QA round 1 (UX-25). Every menu launch and every Cockpit "Run"
#   bound a NEW server on the next port (8787..8794); the ninth died silently
#   and nothing said how many were running or how to stop them. Now a running
#   server records "port pid" in $XDG_RUNTIME_DIR/orionx-osint.port; a launch
#   first asks that port whether it is really this server (GET
#   /api/status.json, pid must match) and, if so, just opens the page there.
#   `orionx-osint --status` says what is serving; `--stop` stops it. A stale
#   file (server gone) is ignored and replaced. Superseded by
#   DEC-PHASE13-117: the HTTP probe was the liveness test, and it failed.
#
# @decision DEC-PHASE13-117
# @title The single-instance authority is a kernel lock held for the server's lifetime, not an HTTP probe
# @status accepted
# @supersedes DEC-PHASE12-087
# @rationale QA on the 1296c1b ISO (D3): servers on 8787, 8788 and 8789 all
#   alive, each from a launch made while the previous one was serving, and the
#   Orion Tools tile flapping RUNNING/STOPPED, once "not running" while two
#   servers answered. Liveness was "does GET /api/status.json answer within
#   1 s with my pid": that endpoint samples CPU for 0.15 s and, every 15 s,
#   runs `orionx-optional status --json` in a subprocess, so on a busy VM a
#   live server missed the deadline, the launch concluded "nobody is serving"
#   and bound the next port — and the state file then named only the newest
#   server. Two simultaneous launches could also both pass the probe check.
#   Now the server holds an exclusive flock on
#   $XDG_RUNTIME_DIR/orionx-osint.lock from before it binds until it exits
#   (the kernel drops it on any death, so it cannot go stale). A launch that
#   cannot take the lock is, by construction, not the first: it waits (up to
#   10 s) for the holder to publish "port pid" in orionx-osint.port and hands
#   the page to it. `--status` decides running / starting / stopped from the
#   lock and the pid alone — no HTTP on the liveness path, so a slow server
#   is "running", never "stopped" — and reports separately whether the
#   cheap GET /api/whoami.json answered. The lock file is opened O_CLOEXEC so
#   Firefox, spawned by the server, never inherits it. `--new` and `--once`
#   take no lock and record nothing: an extra server on request is still
#   possible, but it can never be mistaken for the operator's one.

LIVE_WAIT_SECONDS = 10.0
# --status exit codes: 0 running, 3 stopped (tools_data's contract), 4 starting.
STATUS_RC = {"running": 0, "stopped": 3, "starting": 4}


def state_file() -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or "/run/user/%d" % os.getuid()
    if not Path(base).is_dir():
        base = str(Path.home() / ".cache")
    return Path(base) / "orionx-osint.port"


def lock_file(state: Path | None = None) -> Path:
    return (state or state_file()).with_name("orionx-osint.lock")


def take_lock(path: Path) -> int | None:
    """An fd holding the exclusive single-instance lock, or None if another
    process holds it. OSError (unwritable runtime dir) propagates."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    return fd


def lock_held(path: Path) -> bool:
    """True when some process holds the lock. Takes and drops it otherwise —
    a launcher that collides with that instant retries (claim_or_find)."""
    try:
        fd = take_lock(path)
    except OSError:
        return False
    if fd is None:
        return True
    os.close(fd)
    return False


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def read_state(path: Path | None = None) -> tuple[int, int] | None:
    try:
        port_s, pid_s = (path or state_file()).read_text(encoding="utf-8").split()[:2]
        return int(port_s), int(pid_s)
    except (OSError, ValueError):
        return None


def server_state(path: Path | None = None) -> dict:
    """{"state": running|starting|stopped, "port", "pid"} from the lock and the
    state file only. No HTTP: a busy server is still a running one."""
    path = path or state_file()
    for attempt in range(3):
        if not lock_held(lock_file(path)):
            return {"state": "stopped", "port": None, "pid": None}
        rec = read_state(path)
        if rec is not None and _pid_alive(rec[1]):
            return {"state": "running", "port": rec[0], "pid": rec[1]}
        # Held but unpublished: a server between lock and bind, or another
        # status check holding the lock for an instant. Look again briefly.
        if attempt < 2:
            time.sleep(0.05)
    return {"state": "starting", "port": None, "pid": None}


def probe_server(port: int, timeout: float = 1.0) -> dict | None:
    """What GET /api/whoami.json on this loopback port says, or None.
    Informational only (--status "answering", --stop's wait); never liveness."""
    try:
        conn = http.client.HTTPConnection(HOST, port, timeout=timeout)
        conn.request("GET", "/api/whoami.json", headers={"Host": "%s:%d" % (HOST, port)})
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        if resp.status != 200:
            return None
        obj = json.loads(data.decode("utf-8"))
        return obj if isinstance(obj, dict) and obj.get("decision") == "DEC-PHASE12-043" else None
    except (OSError, ValueError, http.client.HTTPException):
        return None


def running_server(path: Path | None = None) -> dict | None:
    """{"port", "pid"} of the operator's server when it is running, else None."""
    st = server_state(path)
    return {"port": st["port"], "pid": st["pid"]} if st["state"] == "running" else None


def claim_or_find(path: Path | None = None, wait: float = LIVE_WAIT_SECONDS,
                  sleep=time.sleep, clock=time.monotonic) -> tuple[int | None, dict | None]:
    """(lock fd, None) when this process is to be the server; (None, live)
    when one is already serving; (None, None) when a holder never published
    a port within `wait` seconds."""
    path = path or state_file()
    deadline = clock() + wait
    while True:
        fd = take_lock(lock_file(path))
        if fd is not None:
            return fd, None
        rec = read_state(path)
        if rec is not None and _pid_alive(rec[1]):
            return None, {"port": rec[0], "pid": rec[1]}
        if clock() >= deadline:
            return None, None
        sleep(0.1)


def record_server(port: int, path: Path | None = None) -> Path | None:
    path = path or state_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".%d.tmp" % os.getpid())
        tmp.write_text("%d %d\n" % (port, os.getpid()), encoding="utf-8")
        os.replace(tmp, path)
        return path
    except OSError as exc:
        print("[orionx-osint] cannot record %s (%s); other launches will wait "
              "for it and then give up" % (path, exc), flush=True)
        return None


def forget_server(path: Path | None) -> None:
    if path is None:
        return
    try:
        if path.read_text(encoding="utf-8").split()[1] == str(os.getpid()):
            path.unlink()
    except (OSError, IndexError):
        pass


def page_url(port: int, page: str, network_window: float | None = None) -> str:
    url = "http://%s:%d/%s" % (HOST, port, {"cyberchef": "cyberchef/",
                                            "pewpew": "pewpew/",
                                            "godseye": "godseye/",
                                            "network": "network/"}.get(page, ""))
    # QA (v3.2.0 candidate): the Cockpit's page button (now "Open Vantage") at 1 hour opened the
    # page at 15 min. The page reads ?window= and selects it (network.js boot()).
    if page == "network" and network_window:
        url += "?window=%d" % int(network_picture.clamp_window(network_window))
    return url


# ===========================================================================
# Self-check — the Check stage of plan/do/check/repair
# ===========================================================================

def check_root(root: Path) -> list[tuple[str, bool, str, str]]:
    """(label, ok, detail, remedy) for every piece the surface claims to have.

    Build-time success is not runtime truth (rule 2), so this re-reads the
    filesystem rather than trusting that the hook ran. `orionx-osint --check`
    is what an operator runs when a page looks wrong, and what orionx-diag
    can call later.
    """
    rows: list[tuple[str, bool, str, str]] = []

    def row(label, ok, detail="", remedy=""):
        rows.append((label, bool(ok), detail, remedy))

    row("web root", root.is_dir(), str(root),
        "reinstall the ISO content: /opt/orionx/osint is staged from "
        "iso/config/includes.chroot")
    index = root / "index.html"
    row("launcher page", index.is_file(), str(index), "")

    catalogue = root / "links.json"
    if not catalogue.is_file():
        row("link catalogue", False, str(catalogue),
            "the launcher renders nothing without it")
    else:
        try:
            data = json.loads(catalogue.read_text(encoding="utf-8"))
            row("link catalogue", True,
                "%d local, %d installable, %d online"
                % (len(data.get("local") or []),
                   len(data.get("installable") or []),
                   len(data.get("online") or [])), "")
        except (OSError, ValueError) as exc:
            row("link catalogue", False, "unparseable: %s" % exc,
                "fix or restore /opt/orionx/osint/links.json")

    chef = root / "cyberchef" / "index.html"
    row("CyberChef", chef.is_file(), str(chef),
        "the launcher's CyberChef entry will 404")
    manifest = root / "cyberchef" / "MANIFEST.sha256"
    row("CyberChef manifest", manifest.is_file(), str(manifest),
        "cannot verify the vendored build without it")

    recipes = root / "recipes.json"
    if recipes.is_file():
        try:
            n = len(json.loads(recipes.read_text(encoding="utf-8")).get("recipes") or [])
            row("CyberChef IR recipes", n > 0, "%d recipes" % n, "")
        except (OSError, ValueError) as exc:
            row("CyberChef IR recipes", False, "unparseable: %s" % exc, "")
    else:
        row("CyberChef IR recipes", False, str(recipes), "")

    # #232 / DEC-PHASE13-218: Vantage embeds this as its Activity part.
    row("Vantage Activity (Attack Map)", (root / "pewpew" / "index.html").is_file(),
        str(root / "pewpew" / "index.html"), "")
    # #93: the passive network picture. The page is required; Zeek is not.
    row("Vantage page", (root / "network" / "index.html").is_file(),
        str(root / "network" / "index.html"), "")

    # GODSEYE (DEC-PHASE12-045). Required: if the menu offers it, it ships.
    gs = root / "godseye"
    row("GODSEYE preflight", (gs / "index.html").is_file(),
        str(gs / "index.html"),
        "the menu entry would open nothing")
    row("GODSEYE bundle", (gs / "app" / "index.html").is_file(),
        str(gs / "app" / "index.html"),
        "re-vendor per /opt/orionx/osint/godseye/PROVENANCE.txt")
    row("GODSEYE host list", (gs / "HOSTS.txt").is_file(), str(gs / "HOSTS.txt"),
        "an operator cannot see what the globe would contact")
    row("GODSEYE manifest", (gs / "MANIFEST.sha256").is_file(),
        str(gs / "MANIFEST.sha256"),
        "cannot verify the vendored bundle without it")

    status = build_status()
    row("event bus", status["bus"]["present"], status["bus"]["path"],
        status["bus"]["remedy"])
    row("threat posture", status["posture"]["known"],
        str(status["posture"]["label"]), str(status["posture"]["reason"]))
    row("GeoIP (optional)", status["geoip"]["available"],
        status["geoip"]["reason"] or str(status["geoip"]["country_db"]),
        "" if status["geoip"]["available"] else status["geoip"]["remedy"])
    return rows


def run_check(root: Path) -> int:
    rows = check_root(root)
    width = max(len(r[0]) for r in rows)
    # Only the pieces that are supposed to be on every deck can fail the
    # exit code. GeoIP and the bus are legitimately absent on a healthy deck,
    # so they report but do not fail — a check that cries wolf gets ignored.
    optional = {"GeoIP (optional)", "event bus", "threat posture"}
    bad = 0
    print("orionx-osint self-check  (DEC-PHASE12-043)")
    print("-" * (width + 46))
    for label, ok, detail, remedy in rows:
        mark = " ok " if ok else ("note" if label in optional else "MISS")
        if not ok and label not in optional:
            bad += 1
        print("[%s] %-*s  %s" % (mark, width, label, detail))
        if not ok and remedy:
            print("       %-*s  -> %s" % (width, "", remedy))
    print("-" * (width + 46))
    if bad:
        print("%d required component(s) missing. The launcher will show gaps, "
              "not pretend." % bad)
    else:
        print("All required components present.")
    return 1 if bad else 0


# ===========================================================================
# Entry point
# ===========================================================================

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="orionx-osint",
        description="Serve the Orion-X OSINT launcher, CyberChef and the "
                    "pew-pew attack map on 127.0.0.1.")
    parser.add_argument("--root", default=str(DEFAULT_ROOT),
                        help="web root (default: %(default)s)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help="loopback port, walks forward if busy "
                             "(default: %(default)s)")
    parser.add_argument("--page", default="",
                        choices=("", "cyberchef", "pewpew", "godseye", "network"),
                        help="open this page instead of the launcher")
    parser.add_argument("--window", type=float,
                        default=pewpew_feed.DEFAULT_WINDOW_SECONDS,
                        help="map look-back in seconds (default: %(default)s)")
    parser.add_argument("--network-window", type=float, default=None, metavar="SECONDS",
                        help="with --page network: open the page at this look-back window")
    parser.add_argument("--no-browser", action="store_true",
                        help="serve without launching a browser")
    parser.add_argument("--check", action="store_true",
                        help="report what is present and exit")
    parser.add_argument("--once", action="store_true",
                        help="handle a single request then exit (tests)")
    parser.add_argument("--status", action="store_true",
                        help="say whether a Workbench server is running, and where")
    parser.add_argument("--stop", action="store_true",
                        help="stop the running Workbench server")
    parser.add_argument("--json", action="store_true",
                        help="with --status: one JSON object (for the Cockpit)")
    parser.add_argument("--new", action="store_true",
                        help="start another server even if one is running")
    args = parser.parse_args(argv)

    root = Path(args.root)
    global WEB_ROOT
    WEB_ROOT = root
    if args.check:
        return run_check(root)

    if args.status or args.stop:
        st = server_state()
        if args.status:
            who = probe_server(st["port"]) if st["state"] == "running" else None
            if args.json:
                print(json.dumps({
                    "running": st["state"] == "running",
                    "state": st["state"],
                    "port": st["port"],
                    "pid": st["pid"],
                    "url": page_url(st["port"], "") if st["port"] else None,
                    "answering": (who is not None) if st["state"] == "running" else None,
                    "root": (who or {}).get("root", ""),
                    "state_file": str(state_file()),
                    "lock_file": str(lock_file()),
                }))
            elif st["state"] == "running":
                print("Workbench: serving on :%d (pid %d) — %s%s   stop: orionx-osint --stop"
                      % (st["port"], st["pid"], page_url(st["port"], ""),
                         "" if who else "  (busy: did not answer within 1 s)"))
            elif st["state"] == "starting":
                print("Workbench: starting (lock held, no port published yet)")
            else:
                print("Workbench: not running   start: orionx-osint")
            return STATUS_RC[st["state"]]
        if st["state"] != "running":
            print("Workbench: not running; nothing to stop" if st["state"] == "stopped"
                  else "Workbench: still starting; try again in a moment")
            return 0 if st["state"] == "stopped" else 1
        try:
            os.kill(st["pid"], signal.SIGTERM)
        except OSError as exc:
            print("Workbench: cannot stop pid %d: %s" % (st["pid"], exc))
            return 1
        for _ in range(30):
            if not lock_held(lock_file()):
                print("Workbench: stopped (was :%d, pid %d)" % (st["port"], st["pid"]))
                return 0
            time.sleep(0.1)
        print("Workbench: pid %d did not stop within 3 s" % st["pid"])
        return 1

    lock_fd = None
    if not args.once and not args.new:
        try:
            lock_fd, live = claim_or_find()
        except OSError as exc:
            live = None
            print("[orionx-osint] cannot take the single-instance lock %s (%s); "
                  "serving without it" % (lock_file(), exc), flush=True)
        else:
            if live is not None:
                url = page_url(live["port"], args.page, args.network_window)
                print("[orionx-osint] already serving on :%d (pid %d); opening %s"
                      % (live["port"], live["pid"], url), flush=True)
                print("[orionx-osint] stop it with: orionx-osint --stop", flush=True)
                if not args.no_browser:
                    _open_browser(url)
                return 0
            if lock_fd is None:
                print("[orionx-osint] another orionx-osint holds %s but published no "
                      "port within %.0f s. See `orionx-osint --status`."
                      % (lock_file(), LIVE_WAIT_SECONDS), flush=True)
                return 1

    if not (root / "index.html").is_file():
        sys.stderr.write(
            "[orionx-osint] no launcher page at %s\n"
            "               The OSINT surface is not installed on this deck. "
            "Nothing else here will work.\n"
            "               Run `orionx-osint --check` for the full list.\n"
            % (root / "index.html"))
        return 1

    Handler.window = args.window
    httpd, port = bind(root, args.port)
    url = page_url(port, args.page, args.network_window)
    # Publish the port the moment it is bound: a launch waiting on the lock
    # should not also wait for the self-check below (it runs build_status).
    # --new / --once servers are not the operator's one: they took no lock
    # and publish no port (DEC-PHASE13-117).
    recorded = record_server(port) if lock_fd is not None else None
    # flush=True throughout: stdout is block-buffered when this is piped to a
    # log, and a server whose "I am up" line only appears after it exits is a
    # server nobody can tell has started.
    print("[orionx-osint] serving %s at %s" % (root, url), flush=True)
    print("[orionx-osint] loopback only — nothing on the network can reach this.",
          flush=True)
    for label, ok, detail, remedy in check_root(root):
        if not ok:
            print("[orionx-osint] DEGRADED: %s — %s%s"
                  % (label, detail, ("  -> " + remedy) if remedy else ""), flush=True)
    print("[orionx-osint] Ctrl-C to stop.", flush=True)

    if args.once:
        # ThreadingMixIn hands the request to a thread and returns, so a plain
        # handle_request() + server_close() races the handler and the client
        # sees a closed connection. Tell the mixin to join on close.
        httpd.daemon_threads = False
        httpd.block_on_close = True
        httpd.handle_request()
        httpd.server_close()
        return 0

    signal.signal(signal.SIGTERM, _sigterm)     # --stop: clean exit, state file removed
    if not args.no_browser:
        threading.Thread(target=_open_browser, args=(url,), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[orionx-osint] stopped.", flush=True)
    finally:
        httpd.server_close()
        forget_server(recorded)
    return 0


def _sigterm(_signum, _frame):
    raise KeyboardInterrupt


def browser_argv(url: str, which=shutil.which, runtime_dir: str | None = None) -> list[str]:
    """How to open the Workbench. Pure.

    @decision DEC-PHASE12-142
    @title The Workbench opens in its own Firefox profile, never the OSINT one
    @status accepted
    @rationale Security F16/F3: the Workbench serves this deck's own alert
      stream to the browser; opening it in the same profile the operator uses
      to look at adversary pages gave a hostile page a same-browser path to
      it (DNS rebinding was one). A dedicated profile under XDG_RUNTIME_DIR
      (tmpfs on the deck, gone at reboot) keeps the two worlds apart without
      touching the operator's browsing profile. xdg-open stays as the
      fallback when firefox-esr is not installed. How that profile is
      prepared and why --no-remote went: DEC-PHASE13-118.
    """
    ff = which("firefox-esr") or which("firefox")
    if ff:
        return workbench_browser.firefox_argv(ff, workbench_browser.profile_dir(runtime_dir), url)
    return ["xdg-open", url]


def _open_browser(url: str) -> None:
    argv = browser_argv(url)
    try:
        if argv[0] != "xdg-open":
            profile = argv[argv.index("--profile") + 1]
            owner = workbench_browser.prepare_profile(profile)
            proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    start_new_session=True)
            if owner is None:
                # A new Firefox: its own pid owns the window once it maps.
                owner = proc.pid
            else:
                # Handed off to the running Workbench: the client exits at once.
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
            workbench_browser.raise_window(owner)
            return
        if subprocess.call(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
            return
    except OSError:
        pass
    try:
        webbrowser.open(url)
    except Exception:                                      # noqa: BLE001
        print("[orionx-osint] could not open a browser; go to %s yourself." % url)


if __name__ == "__main__":
    sys.exit(main())
