#!/usr/bin/env bash
# make_readme_gifs.sh — turn a released ISO's recordings into the README's GIFs, stills and hero MP4.
#
#   tools/guided-demo/cinematic/make_readme_gifs.sh <tag> [scene,scene...]
#
# Needs the capture image from import-rootfs.sh (orionx-capture:<tag>), Docker
# with linux/amd64 emulation, ffmpeg, and python3 with pyyaml (set PYTHON= to pick one). Writes clips to
# tmp/video/readme-clips/ and GIFs to docs/media/readme/.
#
# @decision DEC-PHASE13-224
# @title README GIFs are recorded from the released ISO's own userspace
# @status accepted
# @rationale The README is the first thing an analyst sees, so its pictures
#   must show the shipped release, not a mock-up, and say how each was made.
#   * Cockpit, Attack Map and Vantage come from the ISO booting in QEMU
#     (qemu_capture.py, plan-readme.yaml): only a real boot runs systemd, so
#     only there do services show their real state. Frames are QMP
#     screendumps, timed from frames.csv; readme_timeline.py cuts them into
#     segments at stated speeds (the boot fast-forwarded, alerts at 1x).
#   * Terminal scenes come from the ISO squashfs imported as a container
#     (DEC-PHASE12-140, record_scenes.py, scenes-readme.yaml), where the
#     shipped programs run at usable speed. No Cockpit scene is taken from it:
#     without systemd its status panel would show running services as down.
#   * Sound cannot be recorded under TCG (run 6, 2026-12-29: a held-open guest
#     audio stream starved the guest; Piper misses R.A.I.N.'s 15 s synthesis
#     budget there and the deck would fall back to espeak-ng). So the hero
#     MP4's sound is rendered by the release's own R.A.I.N. code in the
#     container (readme_sound.py: shipped tones, template lines, Piper voice
#     from the shipped installer) and placed at the moments the plan published
#     each alert (readme_mix.py). The caption says it was added afterwards.
#   * Full resolution (2026-12-29, owner: "too blurry"): no downscaling, 256
#     colours, no dithering. GitHub's README column is ~900 CSS px, ~1800
#     device px on a high-density screen; 960 px GIFs were stretched 2x.
#   Alerts are staged with orionx-event in the real producers' field formats;
#   public sources are Censys scanner addresses from Censys's published
#   ranges, the rest synthetic (RFC 1918 training range, CGNAT, RFC 5737).
#   Captions say what was staged and every playback speed. GIFs are the only
#   moving pictures GitHub shows inline from repository files; the MP4 with
#   sound plays inline only from a GitHub upload (user-attachments).
set -euo pipefail
TAG="${1:?usage: make_readme_gifs.sh <tag> [scene,...]}"
ONLY="${2:-}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
CIN="$REPO/tools/guided-demo/cinematic"
CLIPS="$REPO/tmp/video/readme-clips"
OUT="$REPO/docs/media/readme"
NAME="orionx-readme"
die() { echo "make_readme_gifs: $*" >&2; exit 1; }

command -v ffmpeg >/dev/null || die "ffmpeg missing"
if [[ ${SKIP_RECORD:-0} != 1 ]]; then
    command -v docker >/dev/null || die "docker missing"
    docker image inspect "orionx-capture:$TAG" >/dev/null 2>&1 \
        || die "no image orionx-capture:$TAG; run import-rootfs.sh <iso> $TAG first"
fi
mkdir -p "$CLIPS" "$OUT"

if [[ ${SKIP_RECORD:-0} != 1 ]] && ! docker ps --format '{{.Names}}' | grep -qx "$NAME"; then
    docker rm -f "$NAME" >/dev/null 2>&1 || true
    docker run -d --name "$NAME" --platform linux/amd64 --cap-add NET_ADMIN --shm-size 1g \
        -v "$CIN:/cin:ro" -v "$CLIPS:/clips" "orionx-capture:$TAG" sleep infinity >/dev/null
    docker exec "$NAME" bash /cin/rootfs-session.sh | tail -1 | grep -qx SESSION-UP || die "desktop session did not come up"
    docker exec "$NAME" chmod 0777 /clips
    # Nebula's runtime, as nebula-runtime.service starts it on the deck.
    docker exec -d "$NAME" env HOME=/root OLLAMA_HOST=127.0.0.1:11434 OLLAMA_MODELS=/opt/orionx/nebula/models \
        OLLAMA_NO_CLOUD=1 OLLAMA_NOPRUNE=1 LLAMA_ARG_CACHE_RAM=512 \
        sh -c 'mkdir -p /var/log/orionx; exec /usr/local/bin/ollama serve >/var/log/orionx/ollama.capture.log 2>&1'
    for _ in $(seq 1 60); do
        docker exec "$NAME" sh -c 'curl -fsS http://127.0.0.1:11434/api/tags' >/dev/null 2>&1 && break
        sleep 2
    done
    docker exec "$NAME" sh -c 'curl -fsS http://127.0.0.1:11434/api/tags' | grep -q 'qwen3.5' \
        || die "Nebula runtime did not come up (see /var/log/orionx/ollama.capture.log in $NAME)"
    # Warm the model so the recorded answer shows answering, not loading.
    docker exec -u orionx-operator "$NAME" bash -lc 'nebula warmup' >/dev/null 2>&1 || true
fi

[[ ${SKIP_RECORD:-0} == 1 ]] || "${PYTHON:-python3}" "$CIN/record_scenes.py" --container "$NAME" --scenes "$CIN/scenes-readme.yaml" \
    --clips "$CLIPS" --out "$REPO/tmp/video/readme-frames" ${ONLY:+--only "$ONLY"}

# Media at the capture's own resolution (1920x1080): never scaled down, 256
# colours, no dithering (dithering crosshatches flat UI and text). GitHub's
# README column is about 900 CSS px, which is about 1800 device px on a
# high-density screen, so anything narrower is stretched and blurs. Waits are
# sped up; readme_timeline.py reports each segment's speed for the captions.
GIF_FPS="${GIF_FPS:-8}"
QDIR="${QEMU_OUT:-$REPO/tmp/video/qemu-readme}"
PY="${PYTHON:-python3}"
size() { printf '%-18s %6d KB\n' "$(basename "$1")" "$(( $(wc -c < "$1") / 1000 ))"; }
encode() {  # encode <input-args...> -- <filter> <out.gif>
    local -a in=(); while [[ $1 != -- ]]; do in+=("$1"); shift; done; shift
    local f="$1" out="$2" pal; pal="$CLIPS/$(basename "$2" .gif).palette.png"
    ffmpeg -loglevel error -y "${in[@]}" -vf "${f},palettegen=max_colors=256:stats_mode=diff" "$pal"
    ffmpeg -loglevel error -y "${in[@]}" -i "$pal" \
        -lavfi "${f}[x];[x][1:v]paletteuse=dither=none:diff_mode=rectangle" "$out"
    size "$out"
}
gif() {  # gif <scene> <start-s> <length-s> <speed>   (a container clip)
    local clip="$CLIPS/$1.mkv"
    [[ -f $clip ]] || { echo "skip $1: no clip"; return 0; }
    encode -i "$clip" -- "trim=start=$2:duration=$3,setpts=(PTS-STARTPTS)/$4,fps=$GIF_FPS" "$OUT/$1.gif"
}
timeline() {  # timeline <name> SEG...   -> $CLIPS/<name>.concat and .json (readme_timeline.py)
    local name="$1"; shift
    [[ -f $QDIR/frames.csv ]] || { echo "skip $name: no QEMU capture in $QDIR"; return 1; }
    "$PY" "$CIN/readme_timeline.py" "$QDIR" "$CLIPS/$name.concat" "$@" > "$CLIPS/$name.json" \
        || { echo "skip $name: $(cat "$CLIPS/$name.json")"; return 1; }
    "$PY" -c 'import json,sys; d=json.load(open(sys.argv[1])); [print("  %-28s %6.2fx  %5.1fs" % (s["segment"], s["speed"], s["out_len"])) for s in d["segments"]]' "$CLIPS/$name.json"
}
qgif() {  # qgif <name> SEG...   (QEMU screendumps)
    local name="$1"; shift
    timeline "$name" "$@" || return 0
    encode -f concat -safe 0 -i "$CLIPS/$name.concat" -- "fps=$GIF_FPS" "$OUT/$name.gif"
}
still() {  # still <scene> <out.png>   (the scene's last frame, full resolution)
    local f; f="$(awk -F, -v s="$1" '$2==s {x=$3} END {print x}' "$QDIR/frames.csv" 2>/dev/null)"
    [[ -n $f ]] || { echo "skip $2: no $1 frames"; return 0; }
    ffmpeg -loglevel error -y -i "$QDIR/frames/$f" -compression_level 9 "$OUT/$2"; size "$OUT/$2"
}
# hero_mp4 <name> SEG...: the GIF's sequence as H.264 + AAC, with R.A.I.N.'s
# sound for the staged alerts. Under TCG the guest cannot record its own sound
# (plan-readme.yaml), so readme_sound.py asks the release's own R.A.I.N. code,
# in the capture container, for each alert's tone and template line in the
# Piper voice (installed there by the shipped installer), and readme_mix.py
# places them at the moments the plan published each alert.
hero_mp4() {
    local name="$1"; shift
    timeline "$name" "$@" || return 0
    local snd="$CLIPS/sound"
    if [[ ! -s $snd/manifest.json ]]; then
        docker ps --format '{{.Names}}' | grep -qx "$NAME" || docker start "$NAME" >/dev/null \
            || { echo "skip $name.mp4: no capture container $NAME"; return 0; }
        docker exec "$NAME" sh -c 'command -v piper >/dev/null || /opt/orionx/optional/install-piper-voice.sh' >/dev/null \
            || die "Piper did not install in $NAME"
        docker exec "$NAME" python3 /cin/readme_sound.py /cin/plan-readme.yaml /clips/sound || die "readme_sound.py failed"
    fi
    "$PY" "$CIN/readme_mix.py" "$QDIR" "$CLIPS/$name.json" "$snd" "$CLIPS/$name.sound.wav" || die "readme_mix.py failed"
    ffmpeg -loglevel error -y -f concat -safe 0 -i "$CLIPS/$name.concat" -i "$CLIPS/$name.sound.wav" \
        -map 0:v -map 1:a -vf "fps=30,format=yuv420p" -shortest \
        -c:v libx264 -preset slow -crf 20 -c:a aac -b:a 160k -movflags +faststart "$OUT/$name.mp4"
    size "$OUT/$name.mp4"
}
want() { [[ -z $ONLY || ",$ONLY," == *",$1,"* ]]; }
want ask-nebula  && gif  ask-nebula "${NEBULA_START:-0}" "${NEBULA_LEN:-75}" "${NEBULA_SPEED:-2}"
want triage      && gif  triage 0 34 1.25
# The hero: the boot fast-forwarded, the Cockpit opening, then the alerts in real time.
HERO=('boot+x-desktop-wait=8' 'hero-open=6' 'hero-alerts:1')
want hero        && qgif hero "${HERO[@]}"
want hero        && hero_mp4 hero "${HERO[@]}"
want orion-tools && qgif orion-tools 'tools-install=14' 'tools-done+x-speech:1'
want attack-map  && still attack-map attack-map.png
want vantage     && still vantage-terrain vantage.png
echo "done: $OUT"
