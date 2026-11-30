"""Optional tools on the Cockpit's Tools tab (#199, DEC-PHASE13-060).

Grouped status tiles plus a detail panel with live progress and log. Every
word and colour comes from helpers/optional_view.py; status comes from
`orionx-optional status --json` in a worker thread while the tab is visible
(DEC-PHASE12-068); install/uninstall run `pkexec orionx-optional ACTION ID`
in a worker thread whose output reaches widgets only through GLib.idle_add.

@decision DEC-PHASE13-085
@title The install panel is a fixed-size window onto a run: Dismiss hides it,
  Pop out moves it to its own window, and neither touches the run
@status accepted
@rationale John (v3.2.0 candidate): "Make it a fixed size while running and
  add a dismiss and popout button." The panel is a view; the run is the
  pkexec child and the live state file orionx-optional writes, which the
  tool's tile and LIVE's TASKS strip read on their own. So:
    - the panel is Pinned at DETAIL_W x DETAIL_H and always holds the same
      rows (bar, step, log or "no output yet", outcome, log path, buttons),
      so no progress line, log line or outcome can resize it
      (DEC-PHASE13-084 for the mechanism);
    - Dismiss hides the panel; the run, its log buffer and its outcome stay,
      and clicking (or Enter on) the tool's tile shows them again;
    - Pop out opens the same run in its own window, on the SAME text buffer
      (one log, two views), and hides the panel; closing that window only
      drops the view;
    - the outcome of the last run of each tool is kept in full (wrapped,
      selectable, and in its tooltip) so a failure stays readable after the
      toast and after Dismiss; the toast is still logged (DEC-PHASE12-074).
  Nothing is shown until a tool is selected: an empty "Select a tool" frame
  took 340 px from the groups for nothing (F18).

@decision DEC-PHASE13-101
@title The run panel's buttons are at its top and the panel scrolls into view
  when it opens; the step line never repeats the log
@status accepted
@date 2026-11-29
@category UX
@rationale UI/UX review F18 (remainder), measured in the GTK checks: at
  1366x701 the panel started 473 px down the tab and its buttons sat at its
  foot, below the fold, and at 1280 px Sensors and Services stacked (their
  groups asked for their longest line) and pushed it lower still; Dismiss
  was at y=695 under the 40 px toast. Now Install / Pop out / Dismiss sit
  under the title, Sensors and Services report the optional groups' fixed
  natural width so they stay side by side (Dismiss at y=544 at 1280x720),
  and opening the panel from a tile further down scrolls the tab just
  enough to show its top. The step line was the log's last line drawn a
  second time ("preflight ok" twice): while the log is shown it is blank.
  DEC-PHASE13-085's fixed size is unchanged; only the order inside it moved.

QA on the v3.2.0 candidate (DEC-PHASE13-112, the same rule as the sensor
tiles: nothing moves under the operator). Opening the panel flipped the
tool grid from two columns to one and Dismiss flipped it back (Malware
Analysis moved from (716,212) to (164,363)): the panel's column is now
reserved whether or not a tool is selected, with one line saying what goes
there. Rows inside the panel jumped (progress bar y 336→319, log top
372→360→352) as the blurb and the outcome wrapped to one, two or three
lines: both have a fixed three-line height now. Each tool keeps its own log
buffer for the session (bounded at LOG_LINES), so GeoIP's log is still there
after TrID has run. The panel draws no "Details" button (it IS the
details). When a run ends the panel and tiles are re-read until a status
collected after the end arrives, so "✓ ClamAV installed" is never shown
beside INSTALLING 3/5.
"""
from __future__ import annotations

import subprocess
import threading
import time
from html import escape as _esc

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # type: ignore[import]  # noqa: E402

from ..helpers import optional_view as V  # noqa: E402
from ..helpers import posture_data as PD  # noqa: E402  (DEC-PHASE13-098: the Workbench's posture gate)
from ..helpers import style, ux  # noqa: E402
from ..helpers.background import Poller  # noqa: E402
from . import tiles as TL  # noqa: E402  (DEC-PHASE13-074: one tile for every list on the tab)

POLL_MS = 15000          # idle refresh while the tab is visible
POLL_BUSY_MS = 2000      # while an action runs (ours or one started elsewhere)
LOG_LINES = 400
DETAIL_W = 340           # px: the detail panel's width, fixed (DEC-PHASE13-085)
DETAIL_H = 470           # px: its height whenever it is shown
SLOT_SLACK = 2           # px: the frame's 1 px border each side, outside DETAIL_W
GROUP_NAT_W = 400        # px: the natural width every group reports (DEC-PHASE13-084)
LABEL_CHARS = 36         # the widest any one-line label in the panel may ask to be
NO_OUTPUT = "no output yet"
TOP_ROOM = 60            # px kept below the panel's buttons when it is scrolled into view (the toast sits there)

#: `orionx-cockpit --tab tools --focus ID` (the Workbench's "Manage in Cockpit", #200)
FOCUS: str | None = None


def collect(_visible: bool = True) -> dict:
    """Worker thread: `orionx-optional status --json`, plus whether the posture
    has off-deck contact off (status['offdeck'], DEC-PHASE13-098)."""
    d = V.collect()
    if "error" in d:
        return d
    return dict(d, offdeck=PD.offdeck_caution(PD.read_offdeck_posture()))


def _lines_box(label: Gtk.Label, lines: int) -> Gtk.Widget:
    """`label` in a box exactly `lines` lines tall in the label's own font, so
    a one-line and a three-line text leave everything below where it was."""
    box = TL.Pinned(Gtk.Orientation.VERTICAL, height=lines * 17)

    def measure(*_a) -> None:
        h = label.create_pango_layout("\n".join(["Xg"] * lines)).get_pixel_size()[1]
        if h > 0 and h != box.pin_height:
            box.pin_height = h
            box.queue_resize()
    label.connect("realize", measure)
    label.connect("style-updated", measure)
    box.pack_start(label, False, False, 0)
    return box


def _one_paragraph(text: str) -> str:
    """Lines joined with ' · ': Pango's line limit (set_lines) is per paragraph,
    so a text with newlines would outgrow its fixed box. The tooltip keeps them."""
    return " · ".join(ln.strip() for ln in str(text).splitlines() if ln.strip())


def _one_line(ellipsize=Pango.EllipsizeMode.END, selectable: bool = False) -> Gtk.Label:
    lab = Gtk.Label(xalign=0)
    lab.set_ellipsize(ellipsize)
    lab.set_max_width_chars(LABEL_CHARS)
    style.selectable(lab, selectable)
    return lab


class OptionalPanel:
    """The widget tree plus its state; `box` is what the Tools tab packs."""

    def __init__(self) -> None:
        self.status: dict = {}
        self.selected: str | None = FOCUS
        self.detail_open = FOCUS is not None
        self.running: dict | None = None      # {'id','action','name','result'} for the action this Cockpit started
        self._bufs: dict[str, Gtk.TextBuffer] = {}   # tid -> its log from this Cockpit, this session
        self._finished_at = 0.0               # monotonic time the last run ended (re-read until newer)
        self._views_cache: dict | None = None
        self._shown_for: str | None = None    # whose details the panel last opened on
        self.prog: dict | None = None         # {'tid','frac','text','step'}: the run this Cockpit started last
        self.outcomes: dict[str, tuple[str, str]] = {}   # tid -> (full outcome text, level), last run here
        self.popout: dict | None = None       # the Pop out window's widgets and the tool it shows
        self.tiles: dict[str, dict] = {}
        self._groups: dict[str, Gtk.Box] = {}
        self._tile_sig: tuple | None = None
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.box.pack_start(style.heading("<b>Optional tools</b>"), False, False, 2)

        # Everything in the header can shrink: the tab scrolls vertically only, so a
        # label that cannot ellipsize or wrap would widen the whole Cockpit past
        # the 1366 px reference deck.
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        self.net = Gtk.Label(label="network: checking…", xalign=0)
        self.summary = Gtk.Label(label="", xalign=0)
        for lab in (self.net, self.summary):
            lab.set_ellipsize(Pango.EllipsizeMode.END)
            lab.set_width_chars(20)
        top.pack_start(self.net, True, True, 0)
        top.pack_start(self.summary, True, True, 0)
        self.box.pack_start(top, False, False, 0)
        note = Gtk.Label(xalign=0)
        note.set_line_wrap(True)
        # Measured on the v3.2.0 image: live-config's polkit rule approves every
        # action for the live account, so no password is asked (DEC-PHASE13-058;
        # issue #203 tracks whether it should). The issue number is not for the screen (F17).
        note.set_markup(f'<span foreground="{V.DIM}" size="small">runs as root through polkit; '
                        'the live account is approved without a password</span>')
        self.box.pack_start(note, False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.groups = TL.flow()
        body.pack_start(self.groups, True, True, 0)
        # The panel's column is reserved even with no tool selected, so opening
        # and dismissing it never reflows the grid (QA, v3.2.0 candidate).
        # DETAIL_W plus room for the frame's own border, so showing the frame
        # cannot widen the slot by a pixel either.
        slot = TL.Pinned(Gtk.Orientation.VERTICAL, width=DETAIL_W + SLOT_SLACK)
        slot.pack_start(self._build_detail(), False, False, 0)
        self._placeholder = Gtk.Label(xalign=0)
        self._placeholder.set_line_wrap(True)
        self._placeholder.set_max_width_chars(LABEL_CHARS)
        self._placeholder.set_markup(f'<span foreground="{V.DIM}" size="small">Select a tool for its details, '
                                     "progress and log.</span>")
        slot.pack_start(self._placeholder, False, False, 6)
        body.pack_start(slot, False, False, 0)
        self.box.pack_start(body, False, False, 0)

        self.error = Gtk.Label(xalign=0)
        self.error.set_line_wrap(True)
        self.box.pack_start(self.error, False, False, 0)

        self._pulse_on = True
        self.poller = Poller(self.box, POLL_MS, lambda vis: dict(collect(vis), _t0=time.monotonic()), self._apply)
        GLib.timeout_add(POLL_BUSY_MS, self._busy_tick)
        GLib.timeout_add(600, self._pulse_tick)

    # ---------------------------------------------------------------- detail
    def _build_detail(self) -> Gtk.Widget:
        frame = Gtk.Frame()
        frame.set_valign(Gtk.Align.START)
        pad = 10                # GTK adds a border OUTSIDE what Pinned reports
        v = TL.Pinned(Gtk.Orientation.VERTICAL, spacing=6, width=DETAIL_W - 2 * pad, height=DETAIL_H - 2 * pad)
        v.set_border_width(pad)
        self.d_title = _one_line()
        self.d_state = _one_line()
        self.d_blurb = Gtk.Label(xalign=0)
        self.d_blurb.set_line_wrap(True)
        self.d_blurb.set_lines(3)
        self.d_blurb.set_ellipsize(Pango.EllipsizeMode.END)
        self.d_blurb.set_max_width_chars(LABEL_CHARS)
        blurb_box = _lines_box(self.d_blurb, 3)
        self.d_bar = Gtk.ProgressBar()
        self.d_bar.set_show_text(True)
        self.d_bar.set_ellipsize(Pango.EllipsizeMode.END)
        self.d_step = _one_line()
        self.d_log = Gtk.TextView()
        self.d_log.set_editable(False)
        self.d_log.set_cursor_visible(False)
        self.d_log.set_monospace(True)
        # WORD_CHAR: break at spaces, and inside a word only when it is longer
        # than the line. CHAR split "trixie" as "tr-ixie" (Pango hyphenates a
        # break inside a word; GTK 3's text view cannot turn that off).
        self.d_log.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.d_log.get_style_context().add_class("orionx-log")
        sw = Gtk.ScrolledWindow()
        sw.set_size_request(-1, 120)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(self.d_log)
        self.d_logwin = sw
        # The log's place is reserved: before there is output it says so (F7b).
        self.d_noout = Gtk.Label(label=NO_OUTPUT)
        self.d_noout.set_line_wrap(True)
        self.d_noout.set_max_width_chars(LABEL_CHARS)
        self.d_logstack = Gtk.Stack()
        self.d_logstack.add_named(sw, "log")
        self.d_logstack.add_named(self.d_noout, "empty")
        self.d_outcome = Gtk.Label(xalign=0)
        self.d_outcome.set_line_wrap(True)
        self.d_outcome.set_lines(3)
        self.d_outcome.set_ellipsize(Pango.EllipsizeMode.END)
        self.d_outcome.set_max_width_chars(LABEL_CHARS)
        style.selectable(self.d_outcome, True)
        outcome_box = _lines_box(self.d_outcome, 3)
        self.d_logpath = _one_line(Pango.EllipsizeMode.START, selectable=True)
        self.d_button = Gtk.Button(label="")
        self.d_button.connect("clicked", lambda _w: self._on_button(self.selected))
        self.d_popout = Gtk.Button(label="Pop out")
        self.d_popout.set_tooltip_text("Show this run in its own window; closing it does not stop the run")
        self.d_popout.connect("clicked", lambda _w: self.pop_out())
        self.d_dismiss = Gtk.Button(label="Dismiss")
        self.d_dismiss.set_tooltip_text("Hide this panel; a running action keeps running and its tile shows it")
        self.d_dismiss.connect("clicked", lambda _w: self.dismiss())
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        for b in (self.d_button, self.d_popout, self.d_dismiss):
            b.get_style_context().add_class("orionx-tool")
        row.pack_start(self.d_button, True, True, 0)
        row.pack_end(self.d_dismiss, False, False, 0)
        row.pack_end(self.d_popout, False, False, 0)
        # The buttons sit under the title, not at the foot: at 1280x720 the
        # panel's lower half is below the fold, and Dismiss / Pop out must be
        # reachable without scrolling the page (F18).
        for w in (self.d_title, self.d_state, row, blurb_box, self.d_bar, self.d_step, self.d_logstack,
                  outcome_box, self.d_logpath):
            v.pack_start(w, w is self.d_logstack, w is self.d_logstack, 0)
        frame.add(v)
        # Hidden until a tool is selected (F18); show_all() on the tab skips it.
        frame.set_no_show_all(True)
        v.show_all()
        self._detail_frame = frame
        return frame

    def _progress(self, tid: str, t: dict) -> tuple[float, str, str]:
        """(fraction, bar text, step line) for tool `tid`, from whichever source knows."""
        if self.prog and self.prog["tid"] == tid:
            return self.prog["frac"], self.prog["text"], self.prog["step"]
        p = t.get("progress") or {}
        if t.get("state") == "working":
            frac = min(1.0, (p.get("n") or 0) / p["m"]) if p.get("m") else 0.0
            verb = "installing" if p.get("action") == "install" else "removing"
            return frac, f"{verb} {p.get('n', '?')}/{p.get('m', '?')} {p.get('step', '')}", p.get("line") or ""
        return 0.0, "no action running", ""

    def _paint(self, view: dict, tid: str) -> None:
        """Fill one view (the panel or the Pop out window) for tool `tid`."""
        t = self._tool(tid) or {"id": tid, "name": tid, "state": ""}
        look = V.tile(t)
        view["title"].set_markup(f"<b>{_esc(t.get('name', tid))}</b>")
        view["state"].set_markup(f'<span foreground="{V.word_color(look["color"])}"><b>{_esc(look["word"])}</b></span>'
                                 + (f"  {_esc(t.get('version'))}" if t.get("version") else ""))
        frac, text, step = self._progress(tid, t)
        view["bar"].set_fraction(frac)
        view["bar"].set_text(text)
        if not step and t.get("state") != "working":
            # The reason, when there is one; never the version a second time (F18).
            step = t.get("reason") or ("" if t.get("state") in ("installed", "active") else t.get("install_reason") or "")
        buf = self._bufs.get(tid)
        mine = buf is not None and buf.get_char_count() > 0
        if mine and view["log"].get_buffer() is not buf:
            view["log"].set_buffer(buf)
        if mine and self.prog and self.prog["tid"] == tid and step == self.prog["step"]:
            # The step line is the log's last line, and the log is right below it:
            # one copy is enough (F18: "preflight ok" was shown twice).
            step = ""
        view["step"].set_text(step)
        view["step"].set_tooltip_text(step or None)
        view["stack"].set_visible_child_name("log" if mine else "empty")
        if not mine:
            prog = t.get("progress") or {}
            view["noout"].set_text(NO_OUTPUT if (self.running and self.running["id"] == tid) else
                                   f"running elsewhere; its log is {prog.get('log')}" if prog.get("log") else
                                   "no output from this Cockpit for this tool")
        out = self.outcomes.get(tid)
        if out:
            col = {"ok": V.GREEN, "error": V.RED}.get(out[1], V.CYAN)
            shown = out[0] if view is not self._views_cache else _one_paragraph(out[0])
            view["outcome"].set_markup(f'<span foreground="{col}">{_esc(shown)}</span>')
            view["outcome"].set_tooltip_text(out[0])
        else:
            view["outcome"].set_text("")
            view["outcome"].set_tooltip_text(None)
        last = t.get("last") or {}
        logp = ((t.get("progress") or {}).get("log") if t.get("state") == "working" else last.get("log")) or ""
        view["logpath"].set_text(f"log: {logp}" if logp else "")

    def _views(self) -> dict:
        if self._views_cache is None:
            self._views_cache = self._make_views()
        return self._views_cache

    def _make_views(self) -> dict:
        return {"title": self.d_title, "state": self.d_state, "bar": self.d_bar, "step": self.d_step,
                "stack": self.d_logstack, "noout": self.d_noout, "outcome": self.d_outcome,
                "logpath": self.d_logpath, "log": self.d_log}

    def _show_detail(self) -> None:
        self._paint_popout()
        t = self._tool(self.selected) if self.selected else None
        for tid, w in self.tiles.items():
            TL.set_selected(w, tid == self.selected and self.detail_open)
        if t is None or not self.detail_open:
            self._detail_frame.hide()
            self._placeholder.show()
            return
        self._placeholder.hide()
        self._paint(self._views(), t["id"])
        look = V.tile(t)
        blurb = t.get("blurb") or ""
        if t.get("size") and t.get("state") in ("not_installed", "failed"):
            blurb += f"\nSize: {t['size']}"          # F18: not for a tool that is already here
        self.d_blurb.set_text(_one_paragraph(blurb))
        self.d_blurb.set_tooltip_text(blurb or None)
        # The panel is the details: its own "Details" button did nothing (QA).
        self.d_button.set_visible(bool(look["button"]) and look["action"] is not None)
        self.d_button.set_label(look["button"])
        self.d_button.set_sensitive(look["enabled"] and not (self.running and look["action"]))
        self.d_button.set_tooltip_text(look["tip"] or None)
        opening = not self._detail_frame.get_visible() or self._shown_for != t["id"]
        self._shown_for = t["id"]
        self._detail_frame.show()
        if opening:
            GLib.idle_add(self._into_view)

    def _into_view(self) -> bool:
        """Scroll the tab just enough that the panel's top (title, state and
        its buttons) is on screen: it sits at the top of the optional tools,
        so a tile clicked lower down could open it out of sight (F18)."""
        sw = self.box.get_ancestor(Gtk.ScrolledWindow)
        if sw is None or not self._detail_frame.get_mapped():
            return False
        content = sw.get_child()
        if isinstance(content, Gtk.Viewport):
            content = content.get_child()    # coordinates in the scrolled content, not the visible area
        pos = self._detail_frame.translate_coordinates(content, 0, 0) if content is not None else None
        if pos is None:
            return False
        adj = sw.get_vadjustment()
        top = pos[1]
        need = self.d_button.get_parent().translate_coordinates(self._detail_frame, 0, 0)
        bottom = top + (need[1] if need else 0) + self.d_button.get_allocated_height() + TOP_ROOM
        if top < adj.get_value():
            adj.set_value(max(adj.get_lower(), top - 8))
        elif bottom > adj.get_value() + adj.get_page_size():
            adj.set_value(min(adj.get_upper() - adj.get_page_size(), bottom - adj.get_page_size()))
        return False

    def dismiss(self) -> None:
        """Hide the panel. A run keeps running; its tile and LIVE's TASKS strip still show it."""
        self.detail_open = False
        self._show_detail()

    # ---------------------------------------------------------------- pop out
    def pop_out(self) -> None:
        """The selected tool's run in its own window; closing it never stops the run."""
        tid = self.selected
        if tid is None:
            return
        if self.popout is not None:
            self.popout["tid"] = tid
            self._paint_popout()
            self.popout["win"].present()
            self.dismiss()
            return
        t = self._tool(tid) or {}
        win = Gtk.Window(title=f"{t.get('name', tid)} — Orion Tools")
        win.set_default_size(720, 460)
        top = self.box.get_toplevel()
        if isinstance(top, Gtk.Window) and top.is_toplevel():
            win.set_transient_for(top)
        win.get_style_context().add_class("orionx-popout")
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        v.set_border_width(12)
        v.get_style_context().add_class(style.PAGE)
        view = {"win": win, "tid": tid, "title": Gtk.Label(xalign=0), "state": Gtk.Label(xalign=0),
                "bar": Gtk.ProgressBar(), "step": Gtk.Label(xalign=0), "noout": Gtk.Label(label=NO_OUTPUT),
                "outcome": Gtk.Label(xalign=0), "logpath": Gtk.Label(xalign=0), "stack": Gtk.Stack()}
        view["bar"].set_show_text(True)
        view["bar"].set_ellipsize(Pango.EllipsizeMode.END)
        view["step"].set_ellipsize(Pango.EllipsizeMode.END)
        view["outcome"].set_line_wrap(True)
        style.selectable(view["outcome"], True)
        style.selectable(view["logpath"], True)
        view["logpath"].set_ellipsize(Pango.EllipsizeMode.START)
        log = Gtk.TextView(buffer=self._buf(tid))     # one log per tool, shown in both views
        log.set_editable(False)
        log.set_cursor_visible(False)
        log.set_monospace(True)
        log.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        log.get_style_context().add_class("orionx-log")
        sw = Gtk.ScrolledWindow()
        sw.add(log)
        view["log"] = log
        view["stack"].add_named(sw, "log")
        view["stack"].add_named(view["noout"], "empty")
        note = Gtk.Label(xalign=0)
        note.set_line_wrap(True)
        note.set_markup(f'<span foreground="{V.DIM}" size="small">Closing this window does not stop the '
                        "action. Its state stays on the tool's tile and in LIVE's TASKS strip.</span>")
        for w in (view["title"], view["state"], view["bar"], view["step"], view["stack"], view["outcome"],
                  view["logpath"], note):
            v.pack_start(w, w is view["stack"], w is view["stack"], 0)
        win.add(v)
        win.connect("destroy", lambda *_a: self._popout_closed(win))
        self.popout = view
        win.show_all()
        self._paint_popout()
        self.dismiss()           # the run moved out; the tiles get the panel's room

    def _popout_closed(self, win) -> None:
        if self.popout is not None and self.popout["win"] is win:
            self.popout = None

    def _paint_popout(self) -> None:
        if self.popout is not None:
            self._paint(self.popout, self.popout["tid"])

    # ---------------------------------------------------------------- tiles
    def _tool(self, tid: str | None) -> dict | None:
        return next((t for t in self.status.get("tools") or [] if t.get("id") == tid), None)

    def _apply(self, d: dict | None, err) -> None:
        if err is not None or not d or "error" in d:
            self.error.set_markup(f'<span foreground="{V.RED}">optional tools: {_esc(str(err or (d or {}).get("error", "no reply")))}</span>')
            return
        self.error.set_text("")
        if self._finished_at and d.get("_t0", 0.0) < self._finished_at:
            # Collected before the last run ended: it still says "working".
            # Draw it, and read again at once (QA: INSTALLING 3/5 beside
            # "✓ ClamAV installed" until the next 15 s poll).
            GLib.idle_add(lambda: (self.poller.kick(), False)[1])
        text, color = V.network_line(d)        # from every tool, listed or not
        d = V.listed_status(d)
        self.status = d
        self.net.set_markup(f'<span foreground="{color}">● {_esc(text)}</span>')
        self.net.set_tooltip_text(text)       # the whole line, when the row ellipsizes it
        self.summary.set_text(V.summary_line(d))
        groups = V.grouped(d)
        sig = tuple((g["id"], tuple(t["id"] for t in tools)) for g, tools in groups)
        if sig != self._tile_sig:
            # The set of tools changed: build once. Otherwise update in place (F7c).
            for ch in self.groups.get_children():
                self.groups.remove(ch)
            self.tiles, self._groups = {}, {}
            for g, tools in groups:
                frame, gb = TL.group(g["name"], "")
                for t in tools:
                    gb.pack_start(self._tile(t), False, False, 0)
                pin = TL.Pinned(nat_width=GROUP_NAT_W)
                pin.pack_start(frame, True, True, 0)
                self.groups.add(pin)
                self._groups[g["id"]] = gb
            self._tile_sig = sig
            self.groups.show_all()
        for g, tools in groups:
            ready = sum(1 for t in tools if t.get("state") in ("installed", "active"))
            TL.set_group_count(self._groups[g["id"]], g["name"], f"{ready} of {len(tools)} ready")
            for t in tools:
                self._update_tile(t)
        if self.selected is None and FOCUS:
            self.selected, self.detail_open = FOCUS, True
        self._show_detail()

    def _buttons(self, look: dict, tid: str) -> list:
        return [(look["button"], lambda i=tid: self._on_button(i),
                 look["enabled"] and not (self.running and look["action"]), look["tip"])]

    def _tile(self, t: dict) -> Gtk.Widget:
        look = V.tile(t)
        tid = t["id"]
        row, w = TL.tile(t.get("name", tid), look["word"], look["color"], look["line"], self._buttons(look, tid),
                         tooltip=look["line"], on_select=lambda i=tid: self._select(i))
        self.tiles[tid] = dict(w, button=w["buttons"][0], look=look)
        return row

    def _update_tile(self, t: dict) -> None:
        w = self.tiles[t["id"]]
        look = V.tile(t)
        w["look"] = look
        TL.update(w, t.get("name", t["id"]), look["word"], look["color"], look["line"],
                  self._buttons(look, t["id"]), tooltip=look["line"])
        if look["pulse"] and not self._pulse_on:
            # Keep a pulsing light in its phase: a poll landing in the dark
            # half lit it, so it skipped a beat (and the next tick did nothing).
            w["led"].set_markup(f'<span foreground="{V.OFF}" size="large">●</span>')

    def _select(self, tid: str) -> bool:
        self.selected = tid
        self.detail_open = True
        self._show_detail()
        return True

    def _pulse_tick(self) -> bool:
        self._pulse_on = not self._pulse_on
        for tid, w in self.tiles.items():
            if w["look"]["pulse"]:
                color = w["look"]["color"] if self._pulse_on else V.OFF
                w["led"].set_markup(f'<span foreground="{color}" size="large">●</span>')
        return True

    def _busy_tick(self) -> bool:
        busy = self.running or any(t.get("state") == "working" for t in self.status.get("tools") or [])
        if busy:
            self.poller.kick()
        return True

    # ---------------------------------------------------------------- actions
    def _on_button(self, tid: str | None) -> None:
        t = self._tool(tid)
        if t is None:
            return
        look = V.tile(t)
        self.selected, self.detail_open = tid, True
        if look["action"] is None:          # Details
            self._show_detail()
            return
        if self.running:
            ux.notify(f"wait: {self.running['id']} {self.running['action']} is still running", ux.LEVEL_INFO)
            return
        if look["action"] == "uninstall" and not self._confirm(V.confirm_text(t)):
            return
        caution = str(self.status.get("offdeck") or "")
        if look["action"] == "install" and caution and not self._confirm(V.offdeck_confirm_text(t, caution)):
            # DEC-PHASE13-098: asked, not blocked. A "no" changes nothing.
            ux.notify(f"{t.get('name', tid)}: install not started ({caution})", ux.LEVEL_INFO)
            return
        self.start(t, look["action"])

    def _confirm(self, text: str) -> bool:
        top = self.box.get_toplevel()
        dlg = Gtk.MessageDialog(transient_for=top if isinstance(top, Gtk.Window) else None, modal=True, message_type=Gtk.MessageType.QUESTION,
                                buttons=Gtk.ButtonsType.OK_CANCEL, text=text)
        resp = dlg.run()
        dlg.destroy()
        return resp == Gtk.ResponseType.OK

    def start(self, t: dict, action: str, argv: list[str] | None = None) -> None:
        """Run the action; argv is injectable for tests (default: pkexec the pinned helper)."""
        argv = argv or V.action_argv(action, t["id"])
        self.running = {"id": t["id"], "action": action, "name": t.get("name", t["id"]), "result": None}
        self._buf(t["id"]).set_text("")
        self.d_log.set_buffer(self._buf(t["id"]))
        self.prog = {"tid": t["id"], "frac": 0.0, "text": f"{action}: waiting for authentication…", "step": ""}
        self.outcomes.pop(t["id"], None)
        if self.popout is None:
            self.selected, self.detail_open = t["id"], True     # you watch what you started
        self._refresh_buttons()
        ux.notify(f"{t.get('name', t['id'])}: {action} started (authenticate when asked)", ux.LEVEL_INFO)
        threading.Thread(target=self._worker, args=(argv,), daemon=True, name="orionx-optional").start()

    def _worker(self, argv: list[str]) -> None:
        try:
            proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, text=True, errors="replace")
        except OSError as exc:
            GLib.idle_add(self._finished, 127, f"cannot start {argv[0]}: {exc}")
            return
        assert proc.stdout is not None
        for line in proc.stdout:
            GLib.idle_add(self._line, line)
        GLib.idle_add(self._finished, proc.wait(), "")

    def _line(self, line: str) -> bool:
        kind = V.parse_line(line)
        if kind[0] == "progress":
            _k, n, m, label = kind
            self.prog.update(frac=min(1.0, n / m), text=f"{n}/{m} {label}")
        elif kind[0] == "result":
            self.running["result"] = kind
        else:
            if kind[1].strip():
                self.prog["step"] = kind[1][:160]
            buf = self._buf(self.running["id"] if self.running else "?")
            buf.insert(buf.get_end_iter(), kind[1] + "\n")
            if buf.get_line_count() > LOG_LINES:
                buf.delete(buf.get_start_iter(), buf.get_iter_at_line(buf.get_line_count() - LOG_LINES))
            for tv in [self.d_log] + ([self.popout["log"]] if self.popout else []):
                if tv.get_buffer() is buf:
                    tv.scroll_to_iter(buf.get_end_iter(), 0.0, False, 0, 0)
        self._show_detail()
        return False

    def _finished(self, rc: int, err: str) -> bool:
        r = self.running or {}
        text, level, ran = V.outcome(r.get("name", "?"), r.get("action", "?"), rc, r.get("result"))
        if err:
            text, level = f"✗ {err}", ux.LEVEL_ERROR
        ux.notify(text, level)
        if not ran and not err:
            # the helper never ran: nothing changed, so no failure event; one info line for the record
            ux.emit_event("info", "cockpit", "tooling", text)
        if self.prog is not None:
            self.prog["text"] = text[:80]
        if r.get("id"):
            self.outcomes[r["id"]] = (text, level)     # kept in full: Dismiss and the toast do not lose it
        self.running = None
        self._finished_at = time.monotonic()
        self._refresh_buttons()
        self.poller.kick()
        return False

    def _buf(self, tid: str) -> Gtk.TextBuffer:
        """Tool `tid`'s log buffer for this session (created empty on first use)."""
        if tid not in self._bufs:
            self._bufs[tid] = Gtk.TextBuffer()
        return self._bufs[tid]

    def _refresh_buttons(self) -> None:
        for w in self.tiles.values():
            w["button"].set_sensitive(w["look"]["enabled"] and not (self.running and w["look"]["action"]))
        self._show_detail()


def build() -> OptionalPanel:
    return OptionalPanel()
