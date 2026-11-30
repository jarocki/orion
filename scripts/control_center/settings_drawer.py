"""
Orion Cockpit — the settings drawer: the environment controls, in one place (#95).

Threat posture, R.A.I.N. (tone, voice, narration, volume), display (theme)
and the DJ deck. It slides in from the right of the Cockpit on every tab
(the Settings button in the status row, or F2), so changing what the deck
enforces or sounds never means leaving what it shows.

Writers, one per file (tests/unit/test_settings_writers.sh enforces it):
  - ~/.config/orionx/threat-posture: posture_data.request_tier()
  - ~/.config/orionx/rain.json: rain_lib.save_config() (orionx-rain's own)
  - the theme: toggle-theme.sh, run in a visible terminal (its own report)
  - ~/.config/orionx/music.json: orionx_synth.save_config(), via the DJ deck
This module calls those; it writes no file itself.

The controls and their behaviour moved here unchanged from the Awareness and
Orion Tools tabs: selecting a tier is a request that only orionx-postured's
status confirms (DEC-PHASE12-070); a write that fails reverts the control and
says why (DEC-PHASE12-069); every R.A.I.N. save keeps the keys it does not own
(DEC-PHASE12-046).

@decision DEC-PHASE9-019
@title from __future__ import annotations required in all Phase 10 Python modules
@status accepted
"""
from __future__ import annotations

# @decision DEC-PHASE13-048
# @title Cockpit = the immediate environment, Workbench = the analyst's toolbox; one writer per settings file
# @status accepted
# @rationale Operator decision 2026-10-05 (#95). Three windows each owning a
#   slice of "settings" is how dual-authority bugs start, so every control has
#   one home, chosen by what it changes. A control that changes what this deck
#   enforces, sounds or shows (threat posture, R.A.I.N. tone and voice, the DJ
#   deck, the display theme) belongs to the Cockpit, in this drawer, because
#   the operator changes them while watching. A control that tunes a tool
#   (auto-healing consent, Nebula warm-up, optional installers) belongs to the
#   Workbench. Each settings file under ~/.config/orionx has exactly one
#   function that writes it; every surface that changes it calls that function
#   or runs the command that does. test_settings_writers.sh resolves the path
#   constants and fails when a file gains a second writer, or when a new
#   settings file appears without a declared writer.
#   Amended 2026-11-26 by the owner's #199-#201 request (no copy-a-command step):
#   optional tools (DEC-PHASE13-060) and the engine controls (DEC-PHASE13-062)
#   are Cockpit controls again, still through their one writer each; the
#   Workbench mirrors them read-only, so DEC-PHASE13-049's rule for the loopback
#   page is unchanged.

# @decision DEC-PHASE13-102
# @title The drawer has one way in per job: no second Workbench button, a
#   public way to open it at Threat posture, and a scrim the Cockpit lays under it
# @status accepted
# @date 2026-11-29
# @category UX
# @rationale UI/UX review F19 (P3): the drawer covered 380 px of the current
#   tab with nothing marking it as a layer, Esc toggled fullscreen instead of
#   closing it, and its "Open the Workbench" button duplicated the header's.
#   The duplicate is gone. build_scrim() gives the Cockpit a dim layer that
#   closes the drawer on a click; focus_posture() scrolls the drawer to
#   Threat posture and focuses the requested tier, for the header's tier pill
#   (F5). The key handler, the overlay and the drawer's open state are
#   orionx-cockpit's (Cockpit.show_settings), so Esc and the scrim's wiring
#   are made there; this module provides the parts and changes no state of
#   the Cockpit's. Engine classes are shown in plain words, the engine id in
#   the tooltip (F17).

import subprocess
import sys
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # type: ignore[import]  # noqa: E402

from .helpers import posture_data as P  # noqa: E402
from .helpers import settings_io as S  # noqa: E402
from .helpers import style, ux  # noqa: E402
from .helpers.background import Poller, run_async  # noqa: E402
from .helpers.tools_data import THEME_ARGV  # noqa: E402

_RAIN_DIR = Path(__file__).resolve().parents[1] / "rain"
if str(_RAIN_DIR) not in sys.path:
    sys.path.insert(0, str(_RAIN_DIR))
import rain_lib  # noqa: E402  (rain.json schema + save: the one authority)

_HEAL_DIR = Path(__file__).resolve().parents[1] / "healing"
if str(_HEAL_DIR) not in sys.path:
    sys.path.insert(0, str(_HEAL_DIR))
import engine_view as EV  # noqa: E402  (#201: engine state + the commands that change it)

WIDTH = 380            # px; fits beside LIVE's panels on the 1366 px reference deck
# DEC-PHASE13-094: the one palette (posture_data put scripts/cockpit on sys.path).
_GREEN = P.cockpit_lib.HEX["green"]
_AMBER = P.cockpit_lib.HEX["amber"]
_RED = P.cockpit_lib.HEX["red"]
_DIM = P.cockpit_lib.HEX["dim"]
_LEVEL_COLOR = {"ok": _GREEN, "info": _AMBER, "error": _RED}

# Tier id -> (label, description). Ids are what get persisted.
_TIERS = [
    ("0", P.TIER_LABEL["0"],
     "Quiet monitoring only — passive host/network observation, no active probing."),
    ("1", P.TIER_LABEL["1"],
     "IDS-style detection (Suricata + rules) with Nebula contextualising alerts."),
    ("2", P.TIER_LABEL["2"],
     "Decoy listeners, canary files and tarpits on this deck, on top of Tier 1. "
     "Asks first: the decoys answer anyone who can reach this deck."),
]


def _color(text: str, hexcol: str) -> str:
    return f'<span foreground="{hexcol}">{text}</span>'


def _label(text: str = "", markup: bool = False, selectable: bool = False) -> Gtk.Label:
    lbl = Gtk.Label()
    if markup:
        lbl.set_markup(text)
    else:
        lbl.set_text(text)
    lbl.set_halign(Gtk.Align.START)
    lbl.set_xalign(0.0)
    lbl.set_line_wrap(True)
    lbl.set_max_width_chars(44)
    style.selectable(lbl, selectable)
    return lbl


def rain_summary(cfg: dict) -> str:
    if not cfg.get("enabled"):
        return "R.A.I.N.: audible alerts OFF"
    parts = [f"alerts from {cfg.get('min_severity')}", f"volume {round(float(cfg.get('volume', 0)) * 100)}%"]
    if cfg.get("voice"):
        parts.append("voice cue on")
    if cfg.get("speech"):
        parts.append("narration on")
    return "R.A.I.N.: " + ", ".join(parts)


def rain_test_outcome(rc: int | None, stdout: str, stderr: str, err: str = "") -> tuple[bool, str]:
    """Plain-language result of `orionx-rain --test warning`. Pure."""
    last = (stderr or stdout or "").strip().splitlines()
    tail = last[-1][:140] if last else ""
    if err:
        return False, f"✗ R.A.I.N. test did not run: {err}"
    if rc == 0:
        return True, ("🔊 R.A.I.N. played the warning cue (orionx-rain exit 0). Heard nothing? "
                      "Check the volume, then: paplay /usr/share/orionx/rain/warning.wav")
    return False, f"✗ R.A.I.N. test failed (exit {rc})" + (f": {tail}" if tail else "")


class SettingsDrawer:
    """The drawer's content: a page box the Cockpit skins like a tab (DEC-PHASE13-019)."""

    TITLE = "Settings"

    def __init__(self) -> None:
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.box.get_style_context().add_class(style.PAGE)
        title = Gtk.Label(label=self.TITLE)
        title.get_style_context().add_class(style.PANEL_TITLE)
        title.set_halign(Gtk.Align.START)
        self.box.pack_start(title, False, False, 0)
        # F19: the "Open the Workbench" button that stood here duplicated the
        # header's Workbench button, which is on every tab.
        self.box.pack_start(_label(
            "What this deck enforces, sounds and shows, and what its engine may do on its "
            "own. Optional tools are on the Orion Tools tab. F2 or Esc closes this drawer."),
            False, False, 0)
        self.scroller: Gtk.ScrolledWindow | None = None   # set by build_drawer()
        self._build_posture()
        self._build_engine()
        self._build_rain()
        self._build_display()
        self._build_dj()
        # The tick re-reads postured's status (a cheap file read) and toasts the
        # verdict on a fresh request; it dies with the widget, so a destroyed
        # drawer cannot toast into whatever window owns the notifier next.
        self._tick_id = GLib.timeout_add(1000, self._posture_tick)
        self.box.connect("destroy", self._on_destroy)

    def _on_destroy(self, _w) -> None:
        if self._tick_id:
            GLib.source_remove(self._tick_id)
            self._tick_id = 0

    def _sep(self) -> None:
        self.box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 6)

    # ----------------------------------------------------------------- posture
    def _build_posture(self) -> None:
        self._sep()
        self._posture_heading = style.heading("<b>Threat posture</b>")
        self.box.pack_start(self._posture_heading, False, False, 2)
        current = P.load_request()
        self._requested = current
        try:
            self._requested_at = P.REQUEST_FILE.stat().st_mtime
        except OSError:
            self._requested_at = 0.0
        self._announced = True        # the startup state is not a fresh request
        self._warned = ""             # the error text toasted for this request, until it clears
        self._posture_status = _label(selectable=True)
        self._radios: dict[str, Gtk.RadioButton] = {}
        self._reverting = False
        group: Gtk.RadioButton | None = None
        for tier_id, label, desc in _TIERS:
            rb = Gtk.RadioButton.new_with_label_from_widget(group, label)
            if group is None:
                group = rb
            rb.set_tooltip_text(desc)
            if tier_id == current:
                rb.set_active(True)
            rb.connect("toggled", self._on_tier_toggled, tier_id)
            self._radios[tier_id] = rb
            self.box.pack_start(rb, False, False, 0)
        self.box.pack_start(self._posture_status, False, False, 4)
        self._show_posture()

    def _show_posture(self) -> dict:
        """Requested vs enforced, from postured's status file (cheap file read)."""
        v = P.verdict(self._requested, P.read_status(), self._requested_at, time.time())
        self._posture_status.set_markup(_color(GLib.markup_escape_text(v["text"]), _LEVEL_COLOR[v["level"]]))
        return v

    def _posture_tick(self) -> bool:
        v = self._show_posture()
        if not self._announced and v["state"] != "pending":
            self._announced = True
            self._warned = v["text"] if v["level"] == "error" else ""
            ux.notify(v["text"], v["level"])
        elif self._warned and v["state"] == "enforced":
            # DEC-PHASE13-110: the warning toasted for this request has cleared.
            # An error toast stays until dismissed, so it is withdrawn here
            # (replaced by the resolved line) rather than left to contradict
            # the header.
            ux.resolve(self._warned, f"{v['text']} (resolved)", ux.LEVEL_OK)
            self._warned = ""
        return True

    def focus_posture(self) -> None:
        """Show the Threat posture group at the top of the drawer and focus its
        selected tier (F5: the header's tier pill opens the drawer here).

        The caller opens the drawer first (Cockpit.show_settings(True)); this
        only scrolls and focuses, once GTK has allocated the drawer."""
        tries = {"n": 0}

        def _go() -> bool:
            tries["n"] += 1
            if not self._posture_heading.get_mapped() and tries["n"] < 20:
                return True              # the drawer is still sliding out; try again in 50 ms
            if self.scroller is not None:
                alloc = self._posture_heading.get_allocation()
                adj = self.scroller.get_vadjustment()
                adj.set_value(max(adj.get_lower(), min(alloc.y - 8, adj.get_upper() - adj.get_page_size())))
            self._radios[self._requested].grab_focus()
            return False
        GLib.timeout_add(50, _go)

    def _revert_tier(self) -> None:
        """Put the radio back on the tier actually requested; writes nothing."""
        self._reverting = True
        self._radios[self._requested].set_active(True)
        self._reverting = False

    def confirm_tier(self, tier_id: str, text: str) -> bool:
        """Overridable in tests; asks before a tier that changes what the deck exposes or detects."""
        return self._confirm(text)

    def _on_tier_toggled(self, rb: Gtk.RadioButton, tier_id: str) -> None:
        if not rb.get_active() or self._reverting or tier_id == self._requested:
            return
        # DEC-PHASE13-097: Tier 2 and Tier 0 ask first, whatever moved the
        # radio (a click, an arrow key, Space). Cancel writes nothing.
        question = P.tier_confirm(tier_id, P.up_ifaces())
        if question:
            # QA (N8): the radio stays on the tier in force while the question
            # is open; it moves only on Yes.
            self._revert_tier()
            if not self.confirm_tier(tier_id, question):
                ux.notify(f"Threat posture unchanged: still {P.TIER_LABEL[self._requested]}", ux.LEVEL_INFO)
                return
            self._reverting = True
            self._radios[tier_id].set_active(True)
            self._reverting = False
        ok, err = P.request_tier(tier_id)
        if not ok:
            # The request never reached postured: say so and put the control back.
            self._revert_tier()
            ux.notify(f"✗ Threat posture NOT changed — could not write {err}", ux.LEVEL_ERROR)
            return
        self._requested, self._requested_at, self._announced = tier_id, time.time(), False
        self._warned = ""
        label = P.TIER_LABEL[tier_id]
        ux.emit_event("warning" if tier_id == "2" else "notice", "posture", "posture",
                      f"Threat posture change requested: {label}")
        v = self._show_posture()
        ux.notify(f"{v['text']}  ·  {S.reboot_line()}", ux.LEVEL_INFO)

    # ----------------------------------------------------------------- R.A.I.N.
    def _build_rain(self) -> None:
        """Audible-alert controls; rain_lib owns rain.json's schema and its save."""
        self._sep()
        cfg = rain_lib.load_config()
        self.box.pack_start(style.heading("<b>Audible alerts · R.A.I.N.</b>"), False, False, 2)
        self.box.pack_start(_label(_color("Hear intrusions without watching the screen.", _DIM), markup=True),
                            False, False, 0)

        self._rain_enable = Gtk.CheckButton(label="Enable audible alerts")
        self._rain_enable.set_active(bool(cfg["enabled"]))
        self._rain_enable.connect("toggled", self._on_rain_changed)
        self.box.pack_start(self._rain_enable, False, False, 2)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.pack_start(Gtk.Label(label="Alert from severity:"), False, False, 0)
        self._rain_sev = Gtk.ComboBoxText()
        for sev in rain_lib.SEVERITIES:
            self._rain_sev.append(sev, sev.capitalize())
        self._rain_sev.set_active_id(cfg["min_severity"])
        self._rain_sev.connect("changed", self._on_rain_changed)
        row.pack_start(self._rain_sev, False, False, 0)
        self.box.pack_start(row, False, False, 2)

        vrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        vrow.pack_start(Gtk.Label(label="Volume:"), False, False, 0)
        self._rain_vol = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
        self._rain_vol.set_value(max(0, min(100, int(float(cfg["volume"]) * 100))))
        self._rain_vol.set_hexpand(True)
        self._rain_vol.set_draw_value(True)
        self._rain_vol.connect("value-changed", self._on_rain_changed)
        vrow.pack_start(self._rain_vol, True, True, 0)
        self.box.pack_start(vrow, False, False, 2)

        self._rain_voice = Gtk.CheckButton(label="Spoken voice cue")
        self._rain_voice.set_active(bool(cfg["voice"]))
        # UX-13: say how this differs from narration.
        self._rain_voice.set_tooltip_text(
            "Speak a short fixed phrase with each tone (for example \"Warning. Suspicious "
            "activity.\"). It never says what the alert was — that is narration.")
        self._rain_voice.connect("toggled", self._on_rain_changed)
        self.box.pack_start(self._rain_voice, False, False, 0)
        # DEC-PHASE12-046. Off by default and labelled with the consequence.
        self._rain_speech = Gtk.CheckButton(label="Narrate alerts aloud")
        self._rain_speech.set_active(bool(cfg.get("speech", False)))
        self._rain_speech.set_tooltip_text(
            "Speak a one-sentence description of the alert after the tone. "
            "Audible to everyone in the room — the tone is not."
        )
        self._rain_speech.connect("toggled", self._on_rain_changed)
        self.box.pack_start(self._rain_speech, False, False, 0)
        self._test_btn = Gtk.Button(label="Test alert")
        self._test_btn.set_halign(Gtk.Align.START)
        self._test_btn.connect("clicked", self._on_rain_test)
        self.box.pack_start(self._test_btn, False, False, 2)
        self._rain_timer = 0

    def _rain_cfg_from_widgets(self) -> dict:
        cfg = rain_lib.load_config()   # keeps every key these widgets do not own
        cfg.update({
            "enabled": self._rain_enable.get_active(),
            "min_severity": self._rain_sev.get_active_id() or "warning",
            "volume": round(self._rain_vol.get_value() / 100.0, 2),
            "voice": self._rain_voice.get_active(),
            "speech": self._rain_speech.get_active(),
        })
        return cfg

    def _save_rain(self) -> bool:
        cfg = self._rain_cfg_from_widgets()
        if rain_lib.save_config(cfg):
            ux.notify(f"✓ {rain_summary(cfg)} — {S.reboot_line()}", ux.LEVEL_OK)
            return True
        ux.notify(f"✗ R.A.I.N. settings NOT saved — could not write {rain_lib.CONFIG_FILE}", ux.LEVEL_ERROR)
        return False

    def _on_rain_changed(self, _widget: Gtk.Widget) -> None:
        """Persist after the slider settles (one toast, not one per step)."""
        if self._rain_timer:
            GLib.source_remove(self._rain_timer)

        def _fire() -> bool:
            self._rain_timer = 0
            self._save_rain()
            return False
        self._rain_timer = GLib.timeout_add(600, _fire)

    def _on_rain_test(self, _btn: Gtk.Button | None) -> None:
        """Play a sample cue; report what actually happened (UX-12)."""
        if self._rain_timer:
            GLib.source_remove(self._rain_timer)
            self._rain_timer = 0
        if not self._save_rain():
            return
        self._test_btn.set_sensitive(False)
        ux.notify("R.A.I.N. test: playing the warning cue…", ux.LEVEL_INFO)

        def _work():
            try:
                r = subprocess.run(["orionx-rain", "--test", "warning"], capture_output=True,
                                   text=True, timeout=8)
                return rain_test_outcome(r.returncode, r.stdout, r.stderr)
            except FileNotFoundError:
                return rain_test_outcome(None, "", "", "orionx-rain is not installed")
            except subprocess.TimeoutExpired:
                return rain_test_outcome(None, "", "", "orionx-rain did not finish within 8 s")

        def _done(res, err) -> None:
            self._test_btn.set_sensitive(True)
            ok, msg = res if err is None else (False, f"✗ R.A.I.N. test failed: {err}")
            ux.notify(msg, ux.LEVEL_INFO if ok else ux.LEVEL_ERROR)

        run_async(_work, _done)

    # ----------------------------------------------------------------- engine (#201)
    def _build_engine(self) -> None:
        """Auto-healing consent and Nebula warm-up, changed in place (DEC-PHASE13-062)."""
        self._sep()
        self.box.pack_start(style.heading("<b>Engine</b>"), False, False, 2)
        self.box.pack_start(_label(
            "What auto-healing may do without you, per action class. A class never set is off. "
            "Each change is announced on the event bus."), False, False, 0)
        self._engine_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.box.pack_start(self._engine_box, False, False, 0)
        grid = Gtk.Grid()
        grid.set_column_spacing(8)
        grid.set_row_spacing(4)
        self._engine_box.pack_start(grid, False, False, 0)
        self._consent: dict[str, Gtk.ComboBoxText] = {}
        self._consent_level: dict[str, str] = {}
        self._engine_quiet = False
        st = EV.engine_state()
        self._consent_label: dict[str, str] = {}
        for row, cls in enumerate(st["autonomy"]["classes"]):
            # F17: plain words on screen; the engine's id is in the tooltip,
            # where the operator finds it for `orionx-heal autonomy <class>`.
            self._consent_label[cls["id"]] = cls.get("label") or cls["id"]
            name = _label(self._consent_label[cls["id"]])
            name.set_tooltip_text(f"{cls['summary']}\n\nclass: {cls['id']}")
            name.set_hexpand(True)
            combo = Gtk.ComboBoxText()
            for lvl in st["autonomy"]["levels"]:
                combo.append(lvl, lvl)
            combo.set_tooltip_text("off · propose (suggest only) · confirm (ask first) · autonomous (act now)")
            combo.connect("changed", self._on_consent_changed, cls["id"])
            grid.attach(name, 0, row, 1, 1)
            grid.attach(combo, 1, row, 1, 1)
            self._consent[cls["id"]] = combo
        self._engine_box.pack_start(_label("<b>Nebula warm-up</b>", markup=True), False, False, 4)
        self._warm_status = _label("")
        self._engine_box.pack_start(self._warm_status, False, False, 0)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._warm_btn = Gtk.Button(label="Warm up now")
        self._warm_btn.get_style_context().add_class("orionx-tool")
        self._warm_btn.set_tooltip_text("Load the model into RAM now (nebula warmup), so the first answer is fast")
        self._warm_btn.connect("clicked", self._on_warm_now)
        row.pack_start(self._warm_btn, False, False, 0)
        row.pack_start(_label("at boot"), False, False, 0)
        self._warm_boot = Gtk.Switch()
        self._warm_boot.set_tooltip_text("systemctl enable|disable nebula-warmup.service (as root through polkit; the live account is not asked for a password)")
        self._warm_boot.connect("notify::active", self._on_warm_boot)
        row.pack_start(self._warm_boot, False, False, 0)
        self._engine_box.pack_start(row, False, False, 2)
        self._apply_engine(st, None)
        Poller(self._engine_box, 10000, lambda _vis: EV.engine_state(), self._apply_engine)

    def _apply_engine(self, st: dict | None, err) -> None:
        if err is not None or not st:
            self._warm_status.set_markup(_color(f"engine state unreadable: {err}", _RED))
            return
        self._engine_quiet = True     # these set_* calls are not the operator's
        try:
            for cls in st["autonomy"]["classes"]:
                self._consent_level[cls["id"]] = cls["level"]
                self._consent[cls["id"]].set_active_id(cls["level"])
            w = st["warmup"]
            self._warm_boot.set_active(bool(w["enabled_at_boot"]))
            last = time.strftime("%Y-%m-%d %H:%M", time.localtime(w["last_run"])) if w["last_run"] else "never"
            self._warm_status.set_text(f"at boot: {'ON' if w['enabled_at_boot'] else 'off'} · last run: {last}")
        finally:
            self._engine_quiet = False

    def _refresh_engine(self) -> None:
        run_async(lambda: EV.engine_state(), self._apply_engine)

    def _confirm(self, text: str) -> bool:
        top = self.box.get_toplevel()
        dlg = Gtk.MessageDialog(transient_for=top if isinstance(top, Gtk.Window) else None, modal=True,
                                message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.OK_CANCEL, text=text)
        resp = dlg.run()
        dlg.destroy()
        return resp == Gtk.ResponseType.OK

    def _on_consent_changed(self, combo: Gtk.ComboBoxText, cls: str) -> None:
        if self._engine_quiet:
            return
        new, old = combo.get_active_id(), self._consent_level.get(cls, "off")
        if not new or new == old:
            return
        if new == "autonomous" and not self.confirm_autonomous(cls):
            self._engine_quiet = True
            combo.set_active_id(old)
            self._engine_quiet = False
            return
        argv = EV.autonomy_argv(cls, new)

        def _work():
            r = subprocess.run(argv, capture_output=True, text=True, timeout=15, check=False)
            return r.returncode, (r.stderr or r.stdout).strip().splitlines()[-1:] or [""]

        def _done(res, err) -> None:
            rc, tail = res if err is None else (None, [str(err)])
            what = self._consent_label.get(cls, cls)
            if rc == 0:
                ux.notify(f"✓ auto-healing: {what}: {old} → {new}", ux.LEVEL_OK)
            else:
                ux.notify(f"✗ auto-healing consent NOT changed ({what}): {tail[0][:120]}", ux.LEVEL_ERROR)
            self._refresh_engine()

        run_async(_work, _done)

    def confirm_autonomous(self, cls: str) -> bool:
        """Overridable in tests; asks before a class may act without the operator."""
        what = self._consent_label.get(cls, cls)
        return self._confirm(f"Let auto-healing {what[:1].lower() + what[1:]} WITHOUT asking?\n\n"
                             "Autonomous actions happen as soon "
                             "as the engine decides; every one is logged and announced, and can be undone.")

    def _on_warm_now(self, _btn) -> None:
        self._warm_btn.set_sensitive(False)
        ux.notify("Nebula warm-up: loading the model (this can take a minute)…", ux.LEVEL_INFO)

        def _work():
            try:
                r = subprocess.run(EV.warmup_argv(), capture_output=True, text=True, timeout=300, check=False)
                return r.returncode, (r.stderr or r.stdout).strip()
            except FileNotFoundError:
                return None, "nebula is not on this deck"
            except subprocess.TimeoutExpired:
                return None, "nebula warmup did not finish within 5 min"

        def _done(res, err) -> None:
            self._warm_btn.set_sensitive(True)
            rc, out = res if err is None else (None, str(err))
            if rc == 0:
                ux.notify("✓ Nebula warm-up finished: the model is loaded", ux.LEVEL_OK)
            else:
                ux.notify(f"✗ Nebula warm-up failed: {out.splitlines()[-1][:120] if out else rc}", ux.LEVEL_ERROR)
                if rc is None:   # nebula never ran, so it published nothing; say it once here
                    ux.emit_event("warning", "cockpit", "service", f"Nebula warm-up not run: {out}")
            self._refresh_engine()

        run_async(_work, _done)

    def _on_warm_boot(self, sw: Gtk.Switch, _pspec) -> None:
        if self._engine_quiet:
            return
        on = sw.get_active()

        def _work():
            try:
                r = subprocess.run(EV.boot_argv(on), capture_output=True, text=True, timeout=120, check=False)
                return r.returncode, (r.stderr or "").strip()
            except (OSError, subprocess.SubprocessError) as exc:
                return 127, str(exc)

        def _done(res, err) -> None:
            rc, out = res if err is None else (127, str(err))
            sev, msg = EV.boot_event(on, rc)
            ux.emit_event(sev, "cockpit", "service", msg)
            ux.notify(("✓ " if rc == 0 else "✗ ") + msg + (f": {out[:100]}" if rc and out else ""),
                      ux.LEVEL_OK if rc == 0 else ux.LEVEL_ERROR)
            self._refresh_engine()

        run_async(_work, _done)

    # ----------------------------------------------------------------- display
    def _build_display(self) -> None:
        self._sep()
        self.box.pack_start(style.heading("<b>Display</b>"), False, False, 2)
        self.box.pack_start(_label(
            "Theme: amber ↔ green — wallpaper, GTK accent, window frames, terminal and prompt. "
            "The toggle shows its own report, then a new terminal in the new palette."), False, False, 0)
        btn = Gtk.Button(label="Toggle theme")
        btn.get_style_context().add_class("orionx-tool")
        btn.set_halign(Gtk.Align.START)
        btn.connect("clicked", lambda _b: ux.launch_in_terminal(
            THEME_ARGV, needs="toggle-theme.sh", friendly="Toggle Theme",
            title="Orion-X theme — toggle report", own_process=True,
            done_note="its report says what changed; a second window opens in the new palette"))
        self.box.pack_start(btn, False, False, 2)

    # ----------------------------------------------------------------- DJ deck
    def _build_dj(self) -> None:
        self._sep()
        self.box.pack_start(style.heading("<b>DJ deck</b>"), False, False, 2)
        self.box.pack_start(_label(
            "The generative music bed. It ducks for every R.A.I.N. alert; its faders and "
            "patterns live in the deck (~/.config/orionx/music.json)."), False, False, 0)
        btn = Gtk.Button(label="Open DJ Deck")
        btn.get_style_context().add_class("orionx-tool")
        btn.set_halign(Gtk.Align.START)
        btn.connect("clicked", lambda _b: ux.launch_detached(["orionx-dj"], friendly="DJ Deck"))
        self.box.pack_start(btn, False, False, 2)


def build_drawer() -> tuple[Gtk.Revealer, SettingsDrawer, Gtk.ScrolledWindow]:
    """(revealer, drawer, scroller): the drawer page in a vertical-only scroller, hidden."""
    drawer = SettingsDrawer()
    scrolled = Gtk.ScrolledWindow()
    drawer.scroller = scrolled
    scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scrolled.set_size_request(WIDTH, -1)
    scrolled.add(drawer.box)
    rev = Gtk.Revealer()
    rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_LEFT)
    rev.set_transition_duration(150)
    rev.add(scrolled)
    rev.set_reveal_child(False)
    return rev, drawer, scrolled


SCRIM_ALPHA = 0.45     # how much of the tab behind an open drawer is dimmed


def build_scrim(on_close) -> Gtk.EventBox:
    """A dim layer for the Cockpit to lay under the open drawer (UI/UX review F19).

    The drawer covers WIDTH px of the current tab with nothing marking it as
    a layer above the tab; a scrim says "this is on top; click outside to
    close". The Cockpit owns the overlay and the drawer's one state (its
    Settings button), so it adds this to its Gtk.Overlay before the drawer's
    revealer, shows it while the drawer is out, and passes a callback that
    closes the drawer. A click on the scrim calls `on_close()` and is not
    passed to the tab underneath. Hidden until shown; show_all() skips it."""
    eb = Gtk.EventBox()
    eb.set_visible_window(False)      # painted by _draw below, so the alpha blends over the tab

    def _draw(_w, cr) -> bool:
        cr.set_source_rgba(0.0, 0.0, 0.0, SCRIM_ALPHA)
        cr.paint()
        return False
    eb.connect("draw", _draw)
    eb.connect("button-press-event", lambda *_a: (on_close(), True)[1])
    eb.set_no_show_all(True)
    return eb
