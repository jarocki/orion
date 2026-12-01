"""Shared status tiles for the Orion Tools tab (DEC-PHASE13-074).

@decision DEC-PHASE13-074
@title Every list on Orion Tools is the same tile: status light, name, status
  word, one detail line, and the buttons that change that status
@status accepted
@rationale John (2026-11-27): Guided actions and On this deck should look like
  Optional tools, and every tool should show a status and the switches that
  apply to it (install/uninstall and/or start/stop). The optional-tools tile
  was the one design already proven on the deck (#199), so it moved here and
  every group on the tab is drawn by these three functions; a second copy of
  the tile in another section would drift from the first the next time either
  changed. Words and colours stay with each section's pure view helper
  (optional_view, posture_data.sensor_view, tools_data); this module only draws.

@decision DEC-PHASE13-084
@title Tiles are built once and updated in place, and every box on Orion Tools
  reports a size its text cannot change
@status accepted
@rationale John (v3.2.0 candidate, real deck): "The Installation frame on the
  Orion Tools tab ... resizes itself while an install is running and this is
  distracting." Measured causes, all in GTK's size negotiation: (1) a
  size_request is only a MINIMUM, and an ellipsized label still asks for its
  whole text as NATURAL width, so the 340 px detail panel grew with every
  installer line and squeezed the groups; (2) GtkFlowBox picks how many
  groups fit on a line from the widest child's natural width, so one long
  progress line on one tile flipped the whole tab from two columns to one and
  back; (3) the progress bar and the log were shown and hidden as work
  started and stopped, moving everything below; (4) every poll (2 s while
  installing) destroyed and rebuilt every tile, which also dropped focus,
  tooltips and clicks in flight. The rule now: Pinned reports a fixed width
  (and, when asked, a fixed height) whatever its text says; a group reports a
  fixed natural width; the detail panel reserves its bar and log at all
  times; update() changes a tile's words, light and buttons without
  replacing it, and callers rebuild only when the set of tools changes. A
  tile is selectable by mouse and keyboard (Tab to it, Enter or Space) and
  the selected one is highlighted.
"""
from __future__ import annotations

from html import escape as _esc
from typing import Callable

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk, Pango  # type: ignore[import]  # noqa: E402

from ..helpers import optional_view as V  # noqa: E402
from ..helpers import style  # noqa: E402  (selectable: no text caret, QA N7)

#: level -> light colour, shared by every section
LEVEL_COLOR = {"ok": V.GREEN, "info": V.CYAN, "warn": V.AMBER, "error": V.RED, "off": V.OFF}

Button = tuple  # (label, callback(), sensitive: bool, tooltip: str)

#: CSS classes (app.py styles them): the selected tile, the tile with keyboard focus
SELECTED = "orionx-tile-selected"
FOCUSED = "orionx-tile-focus"


class Pinned(Gtk.Box):
    """A box whose reported size does not follow its contents (DEC-PHASE13-084).

    width:     fixed minimum AND natural width (never less than the children need)
    nat_width: fixed natural width only (the minimum stays the children's)
    height:    fixed minimum and natural height, for any width
    Children that want more than the box has ellipsize or scroll; they cannot
    make the box, and so its neighbours, move. Sizes exclude the box's own
    border_width, which GTK adds outside these numbers (measured: a 340 px pin
    with a 10 px border reports 360).
    """

    def __init__(self, orientation=Gtk.Orientation.VERTICAL, spacing: int = 0, width: int | None = None,
                 nat_width: int | None = None, height: int | None = None) -> None:
        super().__init__(orientation=orientation, spacing=spacing)
        self.pin_width, self.pin_nat_width, self.pin_height = width, nat_width, height

    def do_get_preferred_width(self):
        m, n = Gtk.Box.do_get_preferred_width(self)
        if self.pin_width:
            w = max(m, self.pin_width)
            return w, w
        if self.pin_nat_width:
            return m, max(m, self.pin_nat_width)
        return m, n

    def _h(self, m: int, n: int):
        if self.pin_height:
            h = max(m, self.pin_height)
            return h, h
        return m, n

    def do_get_preferred_height(self):
        return self._h(*Gtk.Box.do_get_preferred_height(self))

    def do_get_preferred_height_for_width(self, width):
        return self._h(*Gtk.Box.do_get_preferred_height_for_width(self, width))

    def do_get_preferred_width_for_height(self, height):
        return self.do_get_preferred_width()


def flow() -> Gtk.FlowBox:
    """Groups side by side, two per line at the reference deck width."""
    fb = Gtk.FlowBox()
    fb.set_selection_mode(Gtk.SelectionMode.NONE)
    fb.set_min_children_per_line(1)
    fb.set_max_children_per_line(2)
    fb.set_column_spacing(10)
    fb.set_row_spacing(10)
    # Not homogeneous: a 1-tool group no longer reserves the height of a
    # 4-tool one (the empty boxes in the v3.2.0 screenshot).
    fb.set_homogeneous(False)
    fb.set_valign(Gtk.Align.START)
    return fb


def group(title: str, count: str) -> tuple[Gtk.Frame, Gtk.Box]:
    """A titled group frame; pack tiles into the returned box."""
    frame = Gtk.Frame()
    frame.set_valign(Gtk.Align.START)
    gb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    gb.set_border_width(8)
    head = Gtk.Label(xalign=0)
    head.set_markup(f'<span foreground="{V.CYAN}"><b>{_esc(title.upper())}</b></span>'
                    f'  <span foreground="{V.DIM}">{_esc(count)}</span>')
    gb.pack_start(head, False, False, 2)
    frame.add(gb)
    return frame, gb


def group_head(gb: Gtk.Box) -> Gtk.Label:
    """The title label of a box returned by group()."""
    return gb.get_children()[0]


def set_group_count(gb: Gtk.Box, title: str, count: str) -> None:
    """Change a group's count in place (the title row group() drew)."""
    group_head(gb).set_markup(f'<span foreground="{V.CYAN}"><b>{_esc(title.upper())}</b></span>'
                              f'  <span foreground="{V.DIM}">{_esc(count)}</span>')


def _name_markup(name: str, word: str, color: str) -> str:
    # The light may be unlit (OFF); the word beside it is always readable (F12).
    return f'<b>{_esc(name)}</b>  <span foreground="{V.word_color(color)}" size="small"><b>{_esc(word)}</b></span>'


def _line_markup(line: str) -> str:
    return f'<span foreground="{V.DIM}" size="small">{_esc(line)}</span>'


def tile(name: str, word: str, color: str, line: str, buttons: list[Button],
         tooltip: str = "", on_select: Callable[[], None] | None = None,
         wrap: bool = False) -> tuple[Gtk.Box, dict]:
    """One tool row. Returns (row, {'row','led','name','line','buttons','body'}).

    wrap=True lets the detail line wrap (and be selected for copying) instead
    of ellipsizing: for rows whose detail IS the content (the Network tab's
    protocol chatter), not for rows that sit in a flowing grid."""
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    led = Gtk.Label()
    led.set_markup(f'<span foreground="{color}" size="large">●</span>')
    texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    nl = Gtk.Label(xalign=0)
    nl.set_markup(_name_markup(name, word, color))
    nl.set_ellipsize(Pango.EllipsizeMode.END)
    ll = Gtk.Label(xalign=0)
    ll.set_markup(_line_markup(line))
    if wrap:
        ll.set_line_wrap(True)
        ll.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        style.selectable(ll, True)
        ll.set_max_width_chars(60)
    else:
        ll.set_ellipsize(Pango.EllipsizeMode.END)
    texts.pack_start(nl, False, False, 0)
    texts.pack_start(ll, False, False, 0)
    ev = Gtk.EventBox()
    ev.add(texts)
    if tooltip:
        ev.set_tooltip_text(tooltip)
    if on_select is not None:
        ev.connect("button-press-event", lambda *_a: (on_select(), True)[1])
        # Keyboard: Tab reaches the tile, Enter or Space selects it (F18).
        ev.set_can_focus(True)
        ev.connect("key-press-event", lambda _w, e: (on_select(), True)[1]
                   if Gdk.keyval_name(e.keyval) in ("Return", "KP_Enter", "space") else False)
        ev.connect("focus-in-event", lambda *_a: (row.get_style_context().add_class(FOCUSED), False)[1])
        ev.connect("focus-out-event", lambda *_a: (row.get_style_context().remove_class(FOCUSED), False)[1])
    row.pack_start(led, False, False, 0)
    row.pack_start(ev, True, True, 0)
    made = []
    for label, cb, sensitive, tip in reversed(buttons):
        b = Gtk.Button(label=label)
        b.get_style_context().add_class("orionx-tool")
        b.set_size_request(104 if len(buttons) == 1 else 84, -1)
        b.set_sensitive(bool(sensitive))
        if tip:
            b.set_tooltip_text(tip)
        if cb is not None:          # None: the caller connects its own handler
            b.connect("clicked", lambda _w, c=cb: c())
        row.pack_end(b, False, False, 0)
        made.insert(0, b)
    return row, {"row": row, "led": led, "name": nl, "line": ll, "buttons": made, "body": ev}


def update(w: dict, name: str, word: str, color: str, line: str,
           buttons: list[Button] | None = None, tooltip: str | None = None) -> None:
    """Change a tile made by tile() in place: words, light, button labels and states.

    Callbacks stay as tile() connected them; pass buttons in the same order and
    number (a callback in the tuple is ignored here). Widgets are not replaced,
    so focus, tooltips and a click in flight survive the refresh."""
    w["led"].set_markup(f'<span foreground="{color}" size="large">●</span>')
    w["name"].set_markup(_name_markup(name, word, color))
    w["line"].set_markup(_line_markup(line))
    if tooltip is not None:
        w["body"].set_tooltip_text(tooltip or None)
    for b, spec in zip(w["buttons"], buttons or []):
        label, _cb, sensitive, tip = spec
        if b.get_label() != label:
            b.set_label(label)
        b.set_sensitive(bool(sensitive))
        b.set_tooltip_text(tip or None)


def set_selected(w: dict, selected: bool) -> None:
    """Highlight (or not) the tile whose details are shown."""
    ctx = w["row"].get_style_context()
    (ctx.add_class if selected else ctx.remove_class)(SELECTED)
