"""
Orion-X Control Center — GTK Application + main window.

Tab authority for the Orion Cockpit (DEC-PHASE12-053):
  LIVE (Cockpit), Network, Mesh, Comms, Awareness, Orion Tools, Nebula AI
plus the settings drawer (settings_drawer.py). The orionx-control-center
launcher and its map of moved controls (moved.py) were removed in #192; the
where-it-went table lives in the User Guide.

The window carries three "works like magic" affordances added in W11-15:
  - a HeaderBar with the operator-facing tagline ("Designed for your 3am self"),
  - a bottom toast bar that reports the result of every action in plain
    language (wired to helpers.ux.notify via set_notifier), and
  - a light dark-cyberdeck CSS accent (phoenix orange / scanner green) applied
    at APPLICATION priority so it layers over — not fights — the system theme.

@decision DEC-PHASE10-005
@title Control Center ships ahead of Phase 10 Nebula AI; placeholder
       sections define the plug-in surfaces for W10-1 through W10-6.
@status accepted
@rationale Phase 9 W9-2 locks the UI surface that Phase 10 slices plug
  into.  The six sections (Network, Mesh, Comms, Awareness, IR, Nebula)
  plus the Auto-Healing tab are the contractually-checked plug-in surfaces.
  Nebula runtime code (ollama, llama.cpp, model staging) is explicitly
  out of scope for W9-2 (see DEC-PHASE10-005) — no AI inference code
  lives in this file.

@decision DEC-PHASE11-030
@title Control Center UX polish: header, toast feedback, dark accent
@status accepted
@rationale Operator directive 2026-09-09 ("work LIKE MAGIC ... designed for my
  3am self").  app.py owns the window chrome and registers the single toast
  sink (helpers.ux.set_notifier) that every section reports through; sections
  never touch the window directly.  CSS is applied at
  STYLE_PROVIDER_PRIORITY_APPLICATION so it accents rather than replaces the
  Orion-X-Cyberdeck GTK theme.

@decision DEC-PHASE9-019
@title Bullseye Python 3.9 + PEP-563 (from __future__ import annotations)
@status accepted
@rationale All shipped Python in Phase 9 / Phase 10 must use
  `from __future__ import annotations` as the first import.  This
  guarantees forward-compatible annotation evaluation under Python 3.9
  (Debian Bullseye default) and enables ruff PEP-563 enforcement
  (DEC-PHASE9-020).

@decision DEC-PHASE9-020
@title ruff check enforced on all new Python in Phase 9+
@status accepted
@rationale Static lint catches style and correctness issues before CI.
  All new .py files must pass `ruff check` locally before commit.  The
  unit test suite asserts this invariant mechanically.

@decision DEC-PHASE12-053
@title The Orion Cockpit is the one tabbed window; this module is the tab authority
@status accepted
@rationale Operator decision 2026-10-05/06: the Cockpit is for seeing, hearing
  and changing the immediate environment, and these tabs ARE that. Two windows
  with overlapping concerns was the drift. So: SECTIONS below is the single
  list of tabs; the Cockpit builds its notebook from it (LIVE first, then
  these); the CSS, tab labels and toast bar live here and are imported by the
  Cockpit. There is no second window class to drift against, and since #192
  no launcher either: the Orion Cockpit menu entry opens it.
"""
from __future__ import annotations

import time
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # type: ignore[import]  # noqa: E402

from .helpers import style  # noqa: E402
from .sections import awareness, comms, ir, mesh, nebula, network  # noqa: E402

# Dark-cyberdeck accent — layered OVER the system theme, not a full replacement.
#
# @decision DEC-PHASE12-008
# @title Futuristic "deck" theming pass for the Control Center
# @status accepted
# @rationale Operator (2026-09-14): the desktop lacks "pizzaz" and should feel
#   like a futuristic cockpit. GTK3 CSS gives us gradients, glow (box-/text-
#   shadow), transitions and @keyframes, so the accent layer now carries the
#   Phoenix identity: an ember-glow header, a pulsing tagline, neon-edged tool
#   buttons that light on hover, and an accent-lit active tab. Every property
#   used is GTK 3.22+; anything a theme lacks is ignored with a warning, never a
#   crash. Kept as an overlay so the system theme still supplies base widgets.
#
# DEC-PHASE13-019: the headerbar, pulsing-tagline and Cockpit-launcher rules
# went with the Control Center window they styled (DEC-PHASE12-053 left them
# selecting nothing). The page rules below finish what LIVE starts: the
# Cockpit paints each page's gradient, grid and ember frame in Cairo, and these
# give the widgets on it LIVE's font, title glow and dividers.
_CSS = b"""
/* --- tab pages: LIVE's type and accents on the painted page --- */
.orionx-page, .orionx-page label, .orionx-page button, .orionx-page entry,
.orionx-page treeview, .orionx-page textview { font-family: Hack, monospace; }
.orionx-page label { color: #c6ccd4; }
.orionx-page scrolledwindow, .orionx-page viewport { background: transparent; }
.orionx-page label.orionx-panel-title {
    color: #ff6a13; font-weight: bold; letter-spacing: 1px;
    text-shadow: 0 0 6px rgba(255,106,19,0.75);
}
.orionx-page label.orionx-heading {
    color: #ff6a13; font-weight: bold; letter-spacing: 1px;
    text-shadow: 0 0 5px rgba(255,106,19,0.55);
}
.orionx-page separator { background: rgba(255,106,19,0.35); min-height: 1px; min-width: 1px; }
/* --- vertical tabs: accent-lit active tab --- */
notebook > header { background: #0f1116; }
notebook > header tab { padding: 8px 10px; color: #9aa0a6; border-left: 3px solid transparent; }
notebook > header tab:checked {
    color: #ffb15c; border-left: 3px solid #ff6a13;
    background: rgba(255,106,19,0.08);
    box-shadow: inset 8px 0 12px -10px rgba(255,106,19,0.9);
}
notebook > header tab:hover { color: #e6e6e6; }
/* --- tool buttons: neon edge that lights on hover --- */
button.orionx-tool {
    padding: 9px 12px;
    border: 1px solid rgba(255,120,30,0.30); border-radius: 4px;
    background: rgba(20,22,28,0.92); color: #e6e6e6;
    transition: all 150ms ease;
}
button.orionx-tool:hover {
    border-color: #ff6a13; color: #ffffff;
    box-shadow: 0 0 10px rgba(255,106,19,0.5), inset 0 0 6px rgba(255,106,19,0.15);
}
/* the status strip's three buttons (F11): compact, so the header keeps the host and address at 1280 px */
box.orionx-strip button.orionx-tool { padding: 6px 8px; }
button.orionx-tool:disabled { color: #5b6470; border-color: rgba(140,153,168,0.18); background: rgba(14,16,20,0.80); }
/* The page-wide label colour (.orionx-page label) out-ranked the line above for
   the label INSIDE a button, so a disabled button looked live on every tab
   (seen on the v3.2.0 image: Zeek's disabled Uninstall). */
.orionx-page button.orionx-tool:disabled label { color: #5b6470; }
/* --- optional tools: the live installer log (#199) --- */
textview.orionx-log, textview.orionx-log text { background-color: #07090c; color: #9fb0c0; }
/* --- tiles: the one whose details are shown, and keyboard focus (DEC-PHASE13-084) --- */
.orionx-page box.orionx-tile-selected { background-color: rgba(255,106,19,0.12); box-shadow: inset 3px 0 0 #ff6a13; }
.orionx-page box.orionx-tile-focus { box-shadow: inset 0 0 0 1px rgba(51,217,255,0.85); }
.orionx-page box.orionx-tile-selected.orionx-tile-focus { box-shadow: inset 3px 0 0 #ff6a13, inset 0 0 0 1px rgba(51,217,255,0.85); }
/* --- tables and bars on the dark page: the system theme drew them white (Network neighbours, Mesh nodes) --- */
.orionx-page treeview.view { background-color: rgba(7,9,12,0.92); color: #c6ccd4; }
.orionx-page treeview.view:selected { background-color: rgba(255,106,19,0.35); color: #ffffff; }
.orionx-page treeview.view header button { background: #0f1116; color: #9aa0a6; border-color: rgba(255,106,19,0.25); }
.orionx-page progressbar text { color: #c6ccd4; }
/* --- an install popped out of Orion Tools (DEC-PHASE13-085) --- */
window.orionx-popout { background-color: #0b0d12; }
/* --- toasts --- */
box.orionx-toast-holder { background-color: #0f1116; border-top: 1px solid rgba(255,106,19,0.45); }
.orionx-toast { padding: 8px 12px; border-radius: 5px; font-family: monospace; }
.orionx-toast.ok    { background-color: rgba(52,255,158,0.16);  color: #34ff9e; box-shadow: 0 0 8px rgba(52,255,158,0.25); }
.orionx-toast.error { background-color: rgba(255,80,40,0.18);   color: #ff8a5a; box-shadow: 0 0 8px rgba(255,80,40,0.30); }
.orionx-toast.info  { background-color: rgba(150,180,230,0.14); color: #cfe0ff; }
"""


# (key, tab label, icon, builder) — the ONE list of tabs. The Cockpit prepends LIVE.
SECTIONS = [
    ("network", "Network", "network-workgroup-symbolic", network.build_section),
    ("mesh", "Mesh", "network-vpn-symbolic", mesh.build_section),
    ("comms", "Comms", "user-available-symbolic", comms.build_section),
    ("awareness", "Awareness", "security-high-symbolic", awareness.build_section),
    ("tools", "Orion Tools", "applications-utilities-symbolic", ir.build_section),
    ("nebula", "Nebula AI", "system-run-symbolic", nebula.build_section),
]
TAB_KEYS = ["live"] + [k for k, _l, _i, _b in SECTIONS]


def install_css() -> None:
    """Apply the dark-cyberdeck accent at APPLICATION priority (idempotent enough)."""
    screen = Gdk.Screen.get_default()
    if screen is None:
        return
    provider = Gtk.CssProvider()
    provider.load_from_data(_CSS)
    Gtk.StyleContext.add_provider_for_screen(screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def tab_label(text: str, icon_name: str) -> Gtk.Widget:
    """Icon + text tab label (vertical tabs on the left)."""
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    box.pack_start(Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.MENU), False, False, 0)
    box.pack_start(Gtk.Label(label=text), False, False, 0)
    box.show_all()
    return box


def append_sections(notebook: Gtk.Notebook) -> dict[str, int]:
    """Build every section and append it as a tab. Returns {key: page_index}."""
    pages: dict[str, int] = {}
    for key, label, icon, builder in SECTIONS:
        # UX-45: the tab's name is the page's title, from this one list.
        # Sections no longer title themselves ("Situational Awareness" under
        # an "Awareness" tab, "Comms (Matrix)" under "Comms").
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        page.get_style_context().add_class(style.PAGE)
        title = Gtk.Label(label=label)
        title.get_style_context().add_class(style.PANEL_TITLE)
        title.set_halign(Gtk.Align.START)
        title.set_margin_start(12)
        title.set_margin_top(10)
        page.pack_start(title, False, False, 0)
        page.pack_start(builder(), True, True, 0)
        scrolled = Gtk.ScrolledWindow()
        # Horizontal NEVER: content wraps to the window instead of hiding
        # past the right edge on a 1366-wide screen.
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.add(page)
        pages[key] = notebook.append_page(scrolled, tab_label(label, icon))
    return pages


TOAST_LOG = Path.home() / ".cache" / "orionx" / "cockpit.log"


class ToastBar(Gtk.Revealer):
    """The single toast sink for the whole Cockpit, LIVE included (helpers.ux.set_notifier).

    @decision DEC-PHASE12-074
    @title One toast system: wrapped, selectable, errors stay until dismissed, every message logged
    @status accepted
    @rationale ux.md UX-37 / UX-10. LIVE drew its own amber Cairo toast (one
      line, cut at 160 chars, drawn past its 620 px box) while the tabs used
      this bar; both vanished after 6 s, so an error toast could not be
      re-read. Now LIVE reports here too. The label wraps (multi-line
      outcomes such as orionx-tune's, reboot verdict first), errors stay up
      until dismissed or replaced, and every message is appended to
      ~/.cache/orionx/cockpit.log with a timestamp so it can be found again.
    """

    def __init__(self, log_path: Path | None = None) -> None:
        super().__init__()
        self.log_path = log_path or TOAST_LOG
        self._label = Gtk.Label(label="")
        self._label.set_halign(Gtk.Align.START)
        self._label.set_xalign(0.0)
        self._label.set_line_wrap(True)
        style.selectable(self._label, True)
        self._label.get_style_context().add_class("orionx-toast")
        close = Gtk.Button(label="✕")
        close.set_relief(Gtk.ReliefStyle.NONE)
        close.set_tooltip_text(f"Dismiss — every message is also in {self.log_path}")
        close.connect("clicked", lambda _b: self._hide())
        holder = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        holder.set_border_width(6)
        # The Cockpit lays this over the bottom of the window (F7d), so it is
        # opaque: the page under it must not show through the words.
        holder.get_style_context().add_class("orionx-toast-holder")
        holder.pack_start(self._label, True, True, 0)
        holder.pack_start(close, False, False, 0)
        self.set_transition_type(Gtk.RevealerTransitionType.SLIDE_UP)
        self.add(holder)
        self.set_reveal_child(False)
        self._timer = 0

    def _log(self, message: str, level: str) -> None:
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as fh:
                fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {level.upper():5} {message}\n")
        except OSError as exc:
            print(f"orionx-cockpit: cannot log toast to {self.log_path}: {exc}", file=sys.stderr)

    def notify(self, message: str, level: str) -> None:
        level = level if level in ("ok", "error", "info") else "info"
        self._log(message, level)
        self._label.set_text(message)
        ctx = self._label.get_style_context()
        for cls in ("ok", "error", "info"):
            ctx.remove_class(cls)
        ctx.add_class(level)
        self.set_reveal_child(True)
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        if level != "error":
            self._timer = GLib.timeout_add_seconds(8, self._hide)

    def resolve(self, previous: str, message: str, level: str = "ok") -> None:
        """Replace `previous` with `message` only while `previous` is what the
        bar shows; otherwise just log `message` (DEC-PHASE13-110)."""
        if self.get_reveal_child() and self._label.get_text() == previous:
            self.notify(message, level)
        else:
            self._log(message, level if level in ("ok", "error", "info") else "info")

    def _hide(self) -> bool:
        self.set_reveal_child(False)
        self._timer = 0
        return False
