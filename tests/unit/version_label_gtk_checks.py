"""The DJ deck's release label under a real GTK 3 main loop (#242, DEC-PHASE13-210).

Run by test_cockpit_gtk.sh with ORIONX_GTK_CHECK=version_label_gtk_checks.py
(from test_orionx_version.sh [5]). The label is orionx_version.tag(), its
hover starts with orionx_version.details(), and a click copies exactly
details(). With no version file it says unknown-build rather than vanishing.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
WORK = Path(tempfile.mkdtemp(prefix="orionx-ver-"))
os.environ["HOME"] = str(WORK)
os.environ["ORIONX_VERSION_FILE"] = str(WORK / "orionx-version")
(WORK / "orionx-version").write_text(
    "ISO_VERSION=dev-qemu-48994454131\nEDITION=Phoenix Edition\nGIT_DESCRIBE=c541482\n"
    "BUILD_TIMESTAMP=2026-12-12T09:10:11Z\nBUILD_ORIGIN=ci run 48994454131\n"
    "GIT_HEAD_SHA=c541482aa1b2\nGIT_HEAD_TITLE=feat(#242): one version reader (a=b)\n"
    "NEBULA_MODEL_TAG=qwen3.5:2b-instruct-q4_K_M\n", encoding="utf-8")
sys.path.insert(0, str(ROOT / "scripts"))

import gi  # noqa: E402
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

import orionx_version as OV  # noqa: E402

PASS = FAIL = 0
SHOTS = Path(os.environ["ORIONX_GTK_SHOTS"]) if os.environ.get("ORIONX_GTK_SHOTS") else None


def ck(cond, msg: str) -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS: {msg}", flush=True)
    else:
        FAIL += 1
        print(f"  FAIL: {msg}", flush=True)


def pump(seconds: float = 0.3) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(0.01)


def load_dj():
    path = str(ROOT / "scripts/music/orionx-dj")
    loader = importlib.machinery.SourceFileLoader("orionx_dj", path)
    spec = importlib.util.spec_from_loader("orionx_dj", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


print("[DJ deck: the release label (DEC-PHASE13-210)]", flush=True)
DJ = load_dj()
deck = DJ.DJDeck()
deck.show_all()
pump(0.8)
lab = deck.release_label
ck(lab.get_text() == OV.tag() == "dev-qemu-48994454131", f"the label is orionx_version.tag() ({lab.get_text()!r})")
tip = lab.get_tooltip_text() or ""
ck(tip.startswith(OV.details() + "\n") and "Click to copy" in tip and "ci run 48994454131" in tip,
   "its hover is orionx_version.details(), then how to copy it")
ck(lab.get_mapped() and lab.get_allocated_width() > 0, "the label is on screen")
title = [w for w in lab.get_parent().get_parent().get_children() if isinstance(w, Gtk.Label)]
ck(title and title[0].get_text().startswith("ORION-X"), "it shares the title row with ORION-X /// DJ DECK")
if SHOTS is not None:
    gw = deck.get_window()
    pb = Gdk.pixbuf_get_from_window(gw, 0, 0, gw.get_width(), gw.get_height())
    pb.savev(str(SHOTS / "dj-deck-version.png"), "png", [], [])
    print(f"  (screenshot {SHOTS / 'dj-deck-version.png'})", flush=True)
ev = Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
ev.button.button = 1
ev.button.window = lab.get_parent().get_window()
lab.get_parent().emit("button-press-event", ev)
pump(0.3)
clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()
ck(clip == OV.details(), f"a click copies exactly the details ({(clip or '')[:40]!r}…)")
ck(lab.get_text().endswith("· copied"), f"and says so ({lab.get_text()!r})")
deck.destroy()
pump(0.2)

os.environ["ORIONX_VERSION_FILE"] = str(WORK / "absent")
deck = DJ.DJDeck()
deck.show_all()
pump(0.5)
ck(deck.release_label.get_text() == "unknown-build", f"no version file: the label says unknown-build ({deck.release_label.get_text()!r})")
ck((deck.release_label.get_tooltip_text() or "").startswith("Orion-X: no "), "and its hover says why")

print(f"Results: {PASS} passed, {FAIL} failed", flush=True)
GLib.idle_add(lambda: None)
os._exit(1 if FAIL else 0)   # skip GTK teardown: it can hang under Xvfb
