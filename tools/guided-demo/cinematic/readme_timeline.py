#!/usr/bin/env python3
"""readme_timeline.py: cut QEMU capture frames into one timed sequence.

    readme_timeline.py <capture-dir> <out.concat> SEG [SEG ...]

SEG is SCENE[+SCENE...]:SPEED or SCENE[+SCENE...]=SECONDS. A segment plays the
named scenes' frames in capture order, either SPEED times faster than they
were captured, or fitted into SECONDS. Writes an ffmpeg concat list (each
frame shown until the next one was captured, divided by the speed) and
prints JSON with, per segment, its start in the output, its output length,
its capture span (first and last t_rel) and the speed used. The README
captions quote these speeds, so they come from here, not from a guess.

frames.csv (qemu_capture.py) has no header: t_rel,scene,file.
"""
from __future__ import annotations

import csv
import json
import struct
import subprocess
import sys
from pathlib import Path

W, H = 1920, 1080


def png_size(path: Path) -> tuple[int, int]:
    with open(path, "rb") as fh:
        head = fh.read(24)
    return struct.unpack(">II", head[16:24])


def frame(cap: Path, out: Path, name: str) -> Path:
    """The frame as the encoder should read it. Firmware and boot-loader screens
    come out of QEMU at 640x480 or 1280x800 before the desktop sets 1920x1080,
    and ffmpeg's concat input cannot change size mid-stream, so those few are
    letterboxed onto WxH (never scaled up) into a directory next to the list."""
    src = (cap / "frames" / name).resolve()
    if png_size(src) == (W, H):
        return src
    dst = out.parent / (out.stem + ".norm") / name
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-vf",
                        f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1", str(dst)], check=True)
    return dst


def main(argv: list[str]) -> int:
    if len(argv) < 4:
        print(__doc__, file=sys.stderr)
        return 2
    cap, out, segs = Path(argv[1]), Path(argv[2]), argv[3:]
    rows = [(float(t), s, f) for t, s, f in csv.reader(open(cap / "frames.csv"))]
    lines: list[str] = []
    report: list[dict] = []
    clock = 0.0
    last_file = None
    for seg in segs:
        fit = "=" in seg
        names, val = seg.split("=" if fit else ":", 1)
        scenes = set(names.split("+"))
        idx = [i for i, r in enumerate(rows) if r[1] in scenes]
        if not idx:
            print(f"readme_timeline: no frames for {names}", file=sys.stderr)
            return 1
        # Each frame lasts until the next captured frame (whatever its scene);
        # the last frame of the capture gets a nominal half second.
        spans = []
        for i in idx:
            nxt = rows[i + 1][0] if i + 1 < len(rows) else rows[i][0] + 0.5
            spans.append((rows[i][2], max(nxt - rows[i][0], 0.01)))
        captured = sum(d for _, d in spans)
        speed = captured / float(val) if fit else float(val)
        start = clock
        for f, d in spans:
            lines.append(f"file '{frame(cap, out, f)}'")
            lines.append(f"duration {d / speed:.4f}")
            clock += d / speed
            last_file = f
        report.append({"segment": names, "speed": round(speed, 2), "out_start": round(start, 3),
                       "out_len": round(clock - start, 3), "t_first": rows[idx[0]][0],
                       "t_last": rows[idx[-1]][0]})
    assert last_file is not None  # every segment had frames (checked above)
    lines.append(f"file '{frame(cap, out, last_file)}'")  # concat demuxer: last entry repeated
    out.write_text("\n".join(lines) + "\n")
    first = {}
    for t, s, _ in rows:
        first.setdefault(s, t)
    print(json.dumps({"total": round(clock, 3), "segments": report, "scene_first": first}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
