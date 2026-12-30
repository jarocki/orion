#!/usr/bin/env python3
"""readme_mix.py: lay R.A.I.N.'s sound under the README hero video.

    readme_mix.py <capture-dir> <timeline.json> <sound-dir> <out.wav>

<capture-dir> is a qemu_capture.py run of plan-readme.yaml (plan-run.log is
read from it), <timeline.json> is readme_timeline.py's report for the hero,
<sound-dir> is readme_sound.py's output (tones, Piper lines, manifest.json).

Each alert's tone is placed at the moment the plan published it, as
plan-run.log timed it (1 s resolution), mapped into the hero's timeline
through its segment (which must play at 1x). The Piper line follows the tone
after GAP seconds, as R.A.I.N. speaks only after the cue. GAP is not a
measurement: on a deck it is Piper's synthesis time, unmeasured on hardware
(#96), so the README caption does not quote it. Volume is R.A.I.N.'s default
(0.8); the mix is then loudness-normalised and the caption says so.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

GAP = 1.0
VOLUME = 0.8
LOG_RE = re.compile(r"^\[capture (\d\d:\d\d:\d\d)\] (.*)$")


def clock(hms: str) -> float:
    t = datetime.strptime(hms, "%H:%M:%S")
    return t.hour * 3600 + t.minute * 60 + t.second


def main(argv: list[str]) -> int:
    cap, tl, snd, out = Path(argv[1]), json.loads(Path(argv[2]).read_text()), Path(argv[3]), Path(argv[4])
    manifest = json.loads((snd / "manifest.json").read_text())
    scene_at: dict[str, float] = {}
    sent_at: dict[str, float] = {}
    for line in (cap / "plan-run.log").read_text().splitlines():
        m = LOG_RE.match(line)
        if not m:
            continue
        t, msg = clock(m.group(1)), m.group(2)
        if msg.startswith("scene -> "):
            scene_at.setdefault(msg[len("scene -> "):].strip(), t)
        else:
            lab = msg.split(":", 1)[0]
            if lab.startswith("EV") and ": send " in msg:
                sent_at.setdefault(lab, t)
    seg = next(s for s in tl["segments"] if "hero-alerts" in s["segment"].split("+"))
    if abs(seg["speed"] - 1) > 0.01:
        print("readme_mix: hero-alerts must play at 1x", file=sys.stderr)
        return 1
    # log clock -> capture t_rel, anchored on the hero-alerts scene change
    offset = tl["scene_first"]["hero-alerts"] - scene_at["hero-alerts"]
    inputs: list[str] = []
    chains: list[str] = []
    n = 0
    for m in manifest:
        if m["label"] not in sent_at:
            print(f"readme_mix: {m['label']} was never sent in this capture", file=sys.stderr)
            return 1
        t_rel = sent_at[m["label"]] + offset
        at = seg["out_start"] + (t_rel - seg["t_first"])
        tone = snd / m["tone"]
        tone_len = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(tone)]))
        for path, start in ((tone, at), (snd / m["speech"], at + tone_len + GAP)):
            inputs += ["-i", str(path)]
            chains.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,volume={VOLUME},"
                          f"adelay={int(start * 1000)}:all=1[a{n}]")
            n += 1
        print(f"{m['label']}: tone at {at:6.2f}s, line at {at + tone_len + GAP:6.2f}s  {m['text']}")
    mix = "".join(f"[a{i}]" for i in range(n))
    graph = ";".join(chains) + f";{mix}amix=inputs={n}:normalize=0,apad=whole_dur={tl['total']}," \
                               f"atrim=duration={tl['total']},loudnorm=I=-16:TP=-1.5[out]"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex", graph,
                    "-map", "[out]", "-ar", "48000", str(out)], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
