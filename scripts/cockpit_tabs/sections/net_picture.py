"""The passive network picture and its two probes, on the Cockpit's Network tab (DEC-PHASE13-086).

Words come from helpers/netpic_view.py, which reads network_picture.collect()
(the reader LIVE's NETWORK panel and the Workbench's Vantage page use)
in a worker thread while the tab is visible (DEC-PHASE12-068). The two probes
run only from their buttons, in a worker thread, through the same
osint_server.run_active() the page's POST runs (DEC-PHASE13-047). Tiles are
the Orion Tools tile (DEC-PHASE13-074), built once and updated in place
(DEC-PHASE13-084).
"""
from __future__ import annotations

from html import escape as _esc

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk, Pango  # type: ignore[import]  # noqa: E402

from ..helpers import netpic_view as N  # noqa: E402
from ..helpers import style, ux  # noqa: E402
from ..helpers.background import Poller, run_async  # noqa: E402
from . import tiles as TL  # noqa: E402

POLL_MS = 10000          # the page's poll; LIVE reads the same module every 5 s
GROUP_NAT_W = 470        # px: natural width of each group, so a long line cannot flip the columns
ARP_H = 210              # px: the neighbour table scrolls inside this
KIND_COLOR = {"head": N.CYAN, "claim": N.AMBER, "kv": "#c6ccd4", "warn": N.AMBER, "error": N.RED,
              "dim": N.DIM, "code": N.GREEN}
LEVEL_COLOR = {"error": N.RED, "warn": N.AMBER, "info": N.CYAN}
KV_LABEL_CHARS = 24      # the label column of a probe result row (#232)

# @decision DEC-PHASE13-218
# @category UX
# @date 2026-12-13
# @title The network page is Vantage, "Network Terrain & Activity Explorer",
#   and one tool: its overview holds the network picture and the Attack Map
# @status accepted
# @rationale The owner, 2026-12-13, on #232: the "This Network" page is
#   renamed "Vantage", subtitle "Network Terrain & Activity Explorer", and the
#   tool should "combine the current Attack Map and the This Network details
#   page into one tool", "with the same elements, just rearranged visually to
#   make them fit together". ("Argus Panoptes" stays the separate geo/OSINT
#   tool.) One name everywhere: the page's title and h1, the single Workbench
#   tile (links.json "network"; the separate Attack Map tile is gone), this
#   tab's heading and its button, "Open Vantage" (the deck test's complaint:
#   "Open the page" was ambiguous). The combine, first step: /network/ keeps
#   its URL and becomes Vantage's overview, the terrain sections with the
#   Attack Map embedded as its Activity part (/pewpew/?embed=1, same origin,
#   no external resource), following Vantage's look-back window. /pewpew/
#   still serves on its own as the full-size Activity view, so
#   `orionx-osint --page pewpew`, F3 and THREAT PRESSURE keep working, and it
#   links back to the overview. The owner's longer design (Geographic,
#   Topological, Activity, Temporal and Investigative perspectives as layout
#   presets over shared components, with shared selection, filters and time
#   range, and pivots to Argus Panoptes and R.A.I.N.) is a follow-up issue;
#   cross-highlighting an address between the two parts waits for it, because
#   the iframe boundary makes it a postMessage protocol rather than a shared
#   selection. Same issue: the upstream probe's results were run-together
#   sentences; each is now its own label/value row with a copy button.
PAGE_BUTTON = "Open Vantage"   # #232 / DEC-PHASE13-218: the page's one name


def _text(markup: str = "", selectable: bool = True) -> Gtk.Label:
    lab = Gtk.Label(xalign=0)
    lab.set_markup(markup)
    lab.set_line_wrap(True)
    lab.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    style.selectable(lab, selectable)
    return lab


def _dim(text: str) -> str:
    return f'<span foreground="{N.DIM}" size="small">{_esc(text)}</span>'


def copy_text(text: str, what: str = "") -> str:
    """Put `text` on the clipboard and say so (#232: every IP/host row is copyable)."""
    Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)
    ux.notify(f"copied {what + ': ' if what else ''}{text}", ux.LEVEL_INFO)
    return text


def kv_row(text: str, colour: str) -> Gtk.Box:
    """#232: one probe result as a label/value row with its own copy button.

    The owner on the deck: the upstream filtering and blocking card was
    "difficult to read (the text is somewhat run-together)". Each line is now
    a dim label column, the value in monospace (selectable), and "copy",
    which copies the value alone."""
    label, value = N.split_kv(text)
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    row.set_margin_top(2)
    row.set_margin_bottom(2)
    lab = _text(_dim(label), selectable=False)
    lab.set_width_chars(KV_LABEL_CHARS)
    lab.set_max_width_chars(KV_LABEL_CHARS)
    lab.set_valign(Gtk.Align.START)
    row.pack_start(lab, False, False, 0)
    val = _text(f'<span foreground="{colour}" font_family="monospace">{_esc(value)}</span>')
    val.set_valign(Gtk.Align.START)
    row.pack_start(val, True, True, 0)
    btn = Gtk.Button(label="copy")
    btn.set_relief(Gtk.ReliefStyle.NONE)
    btn.set_valign(Gtk.Align.START)
    btn.set_tooltip_text(f"Copy {value!s}")
    btn.connect("clicked", lambda _b: copy_text(value, label))
    row.pack_end(btn, False, False, 0)
    return row


def _clear(box: Gtk.Container) -> None:
    for ch in box.get_children():
        box.remove(ch)


class NetPicturePanel:
    """`box` holds three headed parts: Vantage (the terrain), Neighbours, Gateway and upstream probes."""

    def __init__(self) -> None:
        self.window = N.NP.WINDOW_SECONDS
        self.picture: dict = {}
        self.gate: dict = {}
        self.entries: dict[str, dict] = {}     # probe id -> its last finished entry
        self.probe_running: set[str] = set()
        self.glance_tiles: dict[str, dict] = {}
        self.sight_tiles: dict[str, dict] = {}
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        # --- Vantage: the terrain (#232, DEC-PHASE13-218) ----------------------
        self.box.pack_start(style.heading("<b>Vantage</b>"), False, False, 2)
        ctl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ctl.pack_start(_text(_dim("passive: what this deck heard on the segment it is plugged into; nothing "
                                  "here transmits. Every count is observed by this deck, in the window; "
                                  "no geolocation."), selectable=False), True, True, 0)
        ctl.pack_start(Gtk.Label(label="window"), False, False, 0)
        self.win_combo = Gtk.ComboBoxText()
        for secs, label in N.WINDOWS:
            self.win_combo.append(str(secs), label)
        self.win_combo.set_active_id(str(int(self.window)))
        self.win_combo.set_valign(Gtk.Align.CENTER)
        self.win_combo.connect("changed", self._on_window)
        ctl.pack_start(self.win_combo, False, False, 0)
        page_btn = Gtk.Button(label=PAGE_BUTTON)
        page_btn.get_style_context().add_class("orionx-tool")
        page_btn.set_tooltip_text("Vantage, the Network Terrain & Activity Explorer: this picture and the "
                                  "Attack Map on one Workbench page (orionx-osint --page network)")
        page_btn.set_valign(Gtk.Align.CENTER)
        page_btn.connect("clicked", lambda _b: ux.launch_detached(["orionx-osint", "--page", "network",
                                                                    "--network-window", str(int(self.window))],
                                                                   needs="orionx-osint",
                                                                   friendly="Vantage in the Workbench"))
        ctl.pack_start(page_btn, False, False, 0)
        self.box.pack_start(ctl, False, False, 0)
        self.headline = _text(_dim("reading the network picture…"))
        self.box.pack_start(self.headline, False, False, 0)
        self.banners = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.box.pack_start(self.banners, False, False, 0)
        flow = TL.flow()
        self._glance_frame, self._glance_gb = TL.group("At a glance", "")
        self._sight_frame, self._sight_gb = TL.group("Protocol chatter", "")
        for frame in (self._glance_frame, self._sight_frame):
            pin = TL.Pinned(nat_width=GROUP_NAT_W)
            pin.pack_start(frame, True, True, 0)
            flow.add(pin)
        self.box.pack_start(flow, False, False, 2)

        # --- Neighbours -------------------------------------------------------
        self.box.pack_start(style.heading("<b>Neighbours (ARP / NDP)</b>"), False, False, 2)
        self.arp_line = _text(_dim("…"))
        self.box.pack_start(self.arp_line, False, False, 0)
        self.arp_store = Gtk.ListStore(*([str] * len(N.ARP_COLUMNS)))
        self.arp_tree = Gtk.TreeView(model=self.arp_store)
        for i, col in enumerate(N.ARP_COLUMNS):
            c = Gtk.TreeViewColumn(col, Gtk.CellRendererText(), text=i)
            c.set_sort_column_id(i)
            c.set_resizable(True)
            self.arp_tree.append_column(c)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.set_size_request(-1, ARP_H)
        sw.add(self.arp_tree)
        self.box.pack_start(sw, False, False, 0)

        # --- Gateway and upstream probes --------------------------------------
        self.box.pack_start(style.heading("<b>Gateway and upstream probes</b>"), False, False, 2)
        self.box.pack_start(_text(_dim(
            "Active checks, kept apart from the passive picture because they are not passive. Each runs only "
            "when you press its button, and says what it sent. Gateway identity transmits on this segment "
            f"only; every value it shows is {N.GP.GATEWAY_CLAIM_LABEL}. The upstream probe reaches the "
            "internet and passes the same posture gate as GODSEYE first."), selectable=False), False, False, 0)
        self.gate_label = _text(_dim("posture gate: reading…"))
        self.box.pack_start(self.gate_label, False, False, 0)
        pflow = TL.flow()
        self.cards: dict[str, dict] = {}
        for idle in N.GP.describe():
            frame, gb = TL.group(idle["label"], idle.get("claim_label") or idle.get("probe_label") or "")
            card = {"idle": idle, "gb": gb, "what": _text(_dim(idle.get("what", ""))), "sends": _text(""),
                    "button": Gtk.Button(label=idle["button"]),
                    "result": Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)}
            card["button"].get_style_context().add_class("orionx-tool")
            card["button"].set_halign(Gtk.Align.START)
            card["button"].connect("clicked", lambda _b, pid=idle["id"]: self.run_probe(pid))
            for key in ("what", "sends", "button", "result"):
                gb.pack_start(card[key], False, False, 0)
            pin = TL.Pinned(nat_width=GROUP_NAT_W)
            pin.pack_start(frame, True, True, 0)
            pflow.add(pin)
            self.cards[idle["id"]] = card
            self._draw_card(idle["id"])
        self.box.pack_start(pflow, False, False, 2)
        self.footer = _text("")
        self.box.pack_start(self.footer, False, False, 4)

        self.poller = Poller(self.box, POLL_MS, lambda _vis: N.collect(self.window), self._apply)

    # ---------------------------------------------------------------- polling
    def _on_window(self, combo) -> None:
        self.window = float(combo.get_active_id() or N.NP.WINDOW_SECONDS)
        self.poller.kick()

    def _apply(self, d: dict | None, err) -> None:
        if err is not None or not d:
            self.headline.set_markup(f'<span foreground="{N.RED}">Could not read the network picture: '
                                     f'{_esc(str(err))}. Nothing is shown rather than a stale picture.</span>')
            return
        self.picture, self.gate = d["picture"], d["gate"]
        pic = self.picture
        self.headline.set_markup(_esc(N.headline(pic)))
        _clear(self.banners)
        for level, text in N.banners(pic):
            self.banners.pack_start(_text(f'<span foreground="{LEVEL_COLOR[level]}">{_esc(text)}</span>'),
                                    False, False, 0)
        self.banners.show_all()
        self._tiles(self._glance_gb, self.glance_tiles, N.glance(pic))
        TL.set_group_count(self._glance_gb, "At a glance", (pic.get("summary") or {}).get("window", ""))
        self._tiles(self._sight_gb, self.sight_tiles, N.sightings(pic))
        TL.set_group_count(self._sight_gb, "Protocol chatter", N.sighting_count(pic))
        line, rows = N.neighbours(pic)
        self.arp_line.set_markup(_dim(line))
        self.arp_store.clear()
        for r in rows:
            self.arp_store.append(list(r))
        text, colour = N.gate_line(self.gate)
        self.gate_label.set_markup(f'<span foreground="{colour}">{_esc(text)}</span>')
        footer = N.footer(pic)
        reasons = pic.get("reasons") or []
        self.footer.set_markup(_dim(footer + ("\n" + "\n".join(f"· {r}" for r in reasons) if reasons else "")))

    def _tiles(self, gb: Gtk.Box, made: dict, views: list[dict]) -> None:
        """Build each tile once (keyed by name), then update it in place (DEC-PHASE13-084)."""
        for v in views:
            if v["name"] not in made:
                row, w = TL.tile(v["name"], v["word"], v["color"], v["line"], [], tooltip=v.get("tip", ""),
                                 wrap=True)
                gb.pack_start(row, False, False, 0)
                row.show_all()
                made[v["name"]] = w
            else:
                TL.update(made[v["name"]], v["name"], v["word"], v["color"], v["line"], tooltip=v.get("tip", ""))

    # ---------------------------------------------------------------- probes
    def run_probe(self, pid: str) -> None:
        """The button: run one probe in a worker thread; the gate decides inside run_active()."""
        if pid in self.probe_running:
            return
        self.probe_running.add(pid)
        self._draw_card(pid)

        def _done(entry, err) -> None:
            self.probe_running.discard(pid)
            if err is not None:
                idle = self.cards[pid]["idle"]
                entry = dict(idle, state="error", result={"errors": [f"{type(err).__name__}: {err}"], "sent": []})
            self.entries[pid] = entry
            self._draw_card(pid)
            ux.notify(f"{self.cards[pid]['idle']['label']}: {entry.get('state')}",
                      ux.LEVEL_ERROR if entry.get("state") == "error" else ux.LEVEL_INFO)
        run_async(lambda: N.run_probe(pid), _done)

    def _draw_card(self, pid: str) -> None:
        card = self.cards[pid]
        view = N.probe_card(card["idle"], self.entries.get(pid))
        card["sends"].set_markup(_dim(view["sends"]))
        running = pid in self.probe_running
        card["button"].set_label("running…" if running else view["button"])
        card["button"].set_sensitive(not running)
        _clear(card["result"])
        for kind, text in view["lines"]:
            if kind == "kv":
                card["result"].pack_start(kv_row(text, KIND_COLOR[kind]), False, False, 0)
                continue
            if kind == "head":
                text_w = _text(f'<span foreground="{KIND_COLOR[kind]}"><b>{_esc(text)}</b></span>')
                text_w.set_margin_top(8)
                card["result"].pack_start(text_w, False, False, 0)
                continue
            font = ' font_family="monospace"' if kind == "code" else ""
            card["result"].pack_start(_text(f'<span foreground="{KIND_COLOR[kind]}"{font}>{_esc(text)}</span>'),
                                      False, False, 0)
        card["result"].show_all()


def build() -> NetPicturePanel:
    return NetPicturePanel()
