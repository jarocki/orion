#!/usr/bin/env bash
# make_readme_gifs.sh — record the README's scenes from a released ISO and turn them into GIFs.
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
#   Two sources, chosen by what each can show truthfully:
#   * The Cockpit scenes come from the ISO booting in QEMU (qemu_capture.py,
#     plan-readme.yaml): only a real boot runs systemd, so only there do
#     NEBULA, FIREWALL and R.A.I.N. show their real state. Frames are QMP
#     screendumps (about 1-4 a second under TCG), timed from frames.csv.
#   * Terminal scenes come from the ISO squashfs imported as a container
#     (DEC-PHASE12-140, record_scenes.py, scenes-readme.yaml), where the
#     shipped programs run at usable speed. The container has no systemd, so
#     no Cockpit scene is taken from it: its status panel would show running
#     services as down. Nebula's runtime is started with the environment
#     nebula-runtime.service gives it, so the answer is the shipped model and
#     handbook answering.
#   Alerts are published with orionx-event from RFC 5737 addresses; captions
#   say what was staged and the playback speed. GIFs are the only moving
#   picture GitHub shows inline from repository files; MP4s stay as links.
set -euo pipefail
TAG="${1:?usage: make_readme_gifs.sh <tag> [scene,...]}"
ONLY="${2:-}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
CIN="$REPO/tools/guided-demo/cinematic"
CLIPS="$REPO/tmp/video/readme-clips"
OUT="$REPO/docs/media/readme"
NAME="orionx-readme"
die() { echo "make_readme_gifs: $*" >&2; exit 1; }

command -v docker >/dev/null || die "docker missing"
command -v ffmpeg >/dev/null || die "ffmpeg missing"
docker image inspect "orionx-capture:$TAG" >/dev/null 2>&1 \
    || die "no image orionx-capture:$TAG; run import-rootfs.sh <iso> $TAG first"
mkdir -p "$CLIPS" "$OUT"

if ! docker ps --format '{{.Names}}' | grep -qx "$NAME"; then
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

# GIF: 960 px wide, 10 fps, one palette per clip. Waits are sped up, and the
# README caption says by how much.
encode() {  # encode <input-args...> -- <filter> <out>
    local -a in=(); while [[ $1 != -- ]]; do in+=("$1"); shift; done; shift
    local f="$1" out="$2" pal; pal="$CLIPS/$(basename "$2" .gif).palette.png"
    ffmpeg -loglevel error -y "${in[@]}" -vf "$f,palettegen=max_colors=128:stats_mode=diff" "$pal"
    ffmpeg -loglevel error -y "${in[@]}" -i "$pal" \
        -lavfi "${f}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" "$out"
    printf '%-14s %6d KB\n' "$(basename "$out" .gif)" "$(( $(wc -c < "$out") / 1000 ))"
}
gif() {  # gif <scene> <start-s> <length-s> <speed>   (a container clip)
    local clip="$CLIPS/$1.mkv"
    [[ -f $clip ]] || { echo "skip $1: no clip"; return 0; }
    encode -i "$clip" -- "trim=start=$2:duration=$3,setpts=(PTS-STARTPTS)/$4,fps=10,scale=960:-1:flags=lanczos" "$OUT/$1.gif"
}
qgif() {  # qgif <scene> <speed>   (QEMU screendumps, timed from frames.csv)
    local dir="${QEMU_OUT:-$REPO/tmp/video/qemu-readme}" list="$CLIPS/$1.concat"
    [[ -f $dir/frames.csv ]] || { echo "skip $1: no QEMU capture"; return 0; }
    awk -F, -v s="$1" -v d="$dir/frames" -v sp="$2" '$2==s { if (n) printf "duration %.3f\n", ($1-t)/sp; printf "file '\''%s/%s'\''\n", d, $3; t=$1; n++ }
        END { if (n) printf "duration 1.0\nfile '\''%s/%s'\''\n", d, last } { if ($2==s) last=$3 }' "$dir/frames.csv" > "$list"
    [[ -s $list ]] || { echo "skip $1: no frames in the capture"; return 0; }
    encode -f concat -safe 0 -i "$list" -- "fps=10,scale=960:-1:flags=lanczos" "$OUT/$1.gif"
}
want() { [[ -z $ONLY || ",$ONLY," == *",$1,"* ]]; }
want ask-nebula    && gif  ask-nebula "${NEBULA_START:-0}" "${NEBULA_LEN:-75}" "${NEBULA_SPEED:-2}"
want triage        && gif  triage 0 34 1.25
want cockpit-alert && qgif cockpit-alert 1.5
want orion-tools   && qgif orion-tools 1
# vantage: under TCG, Firefox did not take the scroll or the click, so no GIF yet
echo "done: $OUT"
