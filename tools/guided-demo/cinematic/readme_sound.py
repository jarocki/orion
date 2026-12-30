#!/usr/bin/env python3
"""readme_sound.py: what R.A.I.N. says for the README's staged alerts.

Runs INSIDE the release's capture container (import-rootfs.sh), after the
shipped installer has put Piper there (/opt/orionx/optional/install-piper-voice.sh):

    python3 /cin/readme_sound.py /cin/plan-readme.yaml /clips/sound

For every plan step labelled EVn it reads the orionx-event command the QEMU
plan sends, builds the event as the bus delivers it, and asks R.A.I.N.'s own
code what to play:
  * the tone: rain_lib._tone_path(severity), the shipped WAV;
  * the words: rain_speech.narration_for(event) with no model, i.e. the
    template line. On a deck, Nebula's first word takes 11-17 s against
    R.A.I.N.'s 6 s budget, so the template is what a deck says;
  * the voice: rain_speech.synthesize_piper with the installed voice.
Writes <label>.speech.wav per alert and manifest.json. Nothing is copied from
R.A.I.N.: if its template or voice changes, this follows.

Why not record the sound in QEMU: under TCG the guest cannot hold an audio
stream in real time (run 6, 2026-12-29), and Piper misses R.A.I.N.'s 15 s
synthesis budget there, so the deck would fall back to espeak-ng.
"""
from __future__ import annotations

import json
import shlex
import shutil
import sys
from pathlib import Path

import yaml

sys.path.insert(0, "/opt/orionx/scripts/rain")
import rain_lib  # noqa: E402  (the deck's own modules)
import rain_speech  # noqa: E402

# The plan's shell helpers: $M and $R are an em dash and a right arrow.
SUBST = {"$M": "—", "$R": "→"}


def parse_event(cmd: str) -> dict:
    """The first orionx-event command in a plan line, as the bus carries it."""
    first = cmd.split("; echo")[0].split("; sleep")[0]
    for k, v in SUBST.items():
        first = first.replace(k, v)
    argv = shlex.split(first)
    assert argv[0] == "orionx-event", argv[0]
    ev: dict = {"detail": {}}
    i = 1
    while i < len(argv):
        a = argv[i]
        if a in ("-s", "--severity"):
            ev["severity"] = argv[i + 1]; i += 2
        elif a == "--source":
            ev["source"] = argv[i + 1]; i += 2
        elif a in ("-c", "--category"):
            ev["category"] = argv[i + 1]; i += 2
        elif a in ("-d", "--detail"):
            ev["detail"] = json.loads(argv[i + 1]); i += 2
        else:
            ev["message"] = a; i += 1
    return ev


def main(argv: list[str]) -> int:
    plan, out = Path(argv[1]), Path(argv[2])
    out.mkdir(parents=True, exist_ok=True)
    voice = rain_speech.piper_voice()
    if not voice or not shutil.which("piper"):
        print("readme_sound: no Piper voice; run install-piper-voice.sh in the container first",
              file=sys.stderr)
        return 1
    manifest = []
    for step in yaml.safe_load(plan.read_text()):
        label = str(step.get("label", ""))
        if not (label.startswith("EV") and "send" in step):
            continue
        ev = parse_event(step["send"])
        text, provenance, reason = rain_speech.narration_for(ev)
        tone = rain_lib._tone_path(rain_lib.normalize_severity(ev["severity"]))
        wav = out / f"{label}.speech.wav"
        err = rain_speech.synthesize_piper(text, voice, str(wav))
        if err or not wav.is_file():
            print(f"readme_sound: {label}: piper failed: {err}", file=sys.stderr)
            return 1
        manifest.append({"label": label, "severity": ev["severity"], "text": text,
                         "provenance": provenance, "reason": reason, "tone": str(tone),
                         "speech": wav.name, "voice": Path(voice).name})
        print(f"{label} [{ev['severity']}] {text}")
    for m in manifest:  # the tones themselves, so the host can mix without the image
        src = Path(m["tone"])
        shutil.copyfile(src, out / src.name)
        m["tone"] = src.name
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
