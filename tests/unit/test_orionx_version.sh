#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# test_orionx_version.sh — #242, DEC-PHASE13-208.
#
# /etc/orionx-version is the one authority for the release identity. This
# suite holds the rest of the system to it:
#   [1] the shell and Python readers give byte-identical output, including on
#       the real v3.2.0 file (a commit title with parentheses) and with no file;
#   [2] every orionx-* command the image puts on PATH answers --version with
#       the reader's line, and --version --verbose with the reader's details.
#       The list comes from the installers themselves (the hooks' command maps
#       and includes.chroot/usr/bin), not from a hand-kept copy, and a command
#       installed any other way fails the suite. Each command runs through a
#       symlink, as /usr/bin does, with a 20 s limit: --version must answer
#       before root checks, daemons or GTK imports;
#   [3] each build field reaches the image through all four places (wrapper
#       `docker run -e`, the inner export, the staged fragment, the 0700 heredoc);
#   [4] nothing shipped parses the file except the two readers and its writer.
# ---------------------------------------------------------------------------
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$(dirname "$SCRIPT_DIR")")"
PASS=0; FAIL=0
pass() { PASS=$((PASS+1)); echo "  PASS: $1"; }
fail() { FAIL=$((FAIL+1)); echo "  FAIL: $1 — ${2:-}"; }
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
SH_READER="$REPO_ROOT/scripts/orionx_version.sh"
PY_READER="$REPO_ROOT/scripts/orionx_version.py"

echo "[1] the two readers agree"
cat > "$WORK/full" <<'V'
ISO_VERSION=v3.5.0
EDITION=Phoenix Edition
GIT_DESCRIBE=v3.5.0
BUILD_TIMESTAMP=2026-12-20T04:05:06Z
BUILD_ORIGIN=ci run 123456
GIT_HEAD_SHA=0123456789ab
GIT_HEAD_TITLE=Merge release/v3.5.0 (DEC-PHASE13-208): a=b & 'quotes' $HOME `x`
NEBULA_MODEL_TAG=qwen3.5:2b-instruct-q4_K_M
V
cat > "$WORK/v320" <<'V'
ISO_VERSION=dev-qemu-47045734307
BUILD_TIMESTAMP=2026-12-03T05:59:08Z
GIT_HEAD_SHA=f1d0c1e58169
GIT_HEAD_TITLE=Merge fix/v3.2.0-mesh-config: join --config honoured, no silent discovery fallback (DEC-PHASE13-130)
PHASE_11_SLICES=W11-1,W11-2
V
for f in full v320 absent; do
    for a in "" "--verbose"; do
        sh_out="$(ORIONX_VERSION_FILE="$WORK/$f" bash -c '. "$1"; orionx_version_main orionx-t $2' _ "$SH_READER" "$a" 2>&1)"
        py_out="$(ORIONX_VERSION_FILE="$WORK/$f" python3 -I "$PY_READER" orionx-t $a 2>&1)"
        if [[ "$sh_out" == "$py_out" ]]; then pass "readers agree: $f ${a:-(line)}"
        else fail "readers differ: $f ${a:-(line)}" "$(diff <(echo "$sh_out") <(echo "$py_out") | head -4 | tr '\n' ' ')"; fi
    done
done
got="$(ORIONX_VERSION_FILE="$WORK/full" python3 -I "$PY_READER" orionx-t)"
[[ "$got" == "orionx-t v3.5.0 (0123456789ab, built 2026-12-20)" ]] && pass "line format: $got" || fail "line format" "$got"
got="$(ORIONX_VERSION_FILE="$WORK/full" python3 -I "$PY_READER" orionx-t --verbose | sed -n 5p)"
[[ "$got" == *"a=b & 'quotes' \$HOME \`x\`" ]] && pass "free-text title survives (split on the first =, never sourced)" || fail "title" "$got"

echo "[2] every orionx-* command on PATH answers --version"
python3 -I - "$REPO_ROOT" "$WORK" "$PY_READER" > "$WORK/cmds.out" 2>&1 <<'PY'
import glob, os, re, subprocess, sys
root, work, reader = sys.argv[1:4]
# live-build ships some hooks as symlinks into /usr/share/live; only our files count.
hooks = sorted(h for h in glob.glob(os.path.join(root, "iso/config/hooks/live/*.chroot")) if os.path.isfile(h))
cmds, problems = {}, []
for h in hooks:
    text = open(h, encoding="utf-8").read()
    dirs = dict(re.findall(r'^([A-Z_]+_DIR)="([^"$]+)"', text, re.M))
    for name, src in re.findall(r'\["(orionx-[a-z0-9-]+)"\]="([^"]+)"', text):
        src = re.sub(r"\$\{?([A-Z_]+_DIR)\}?", lambda m: dirs.get(m.group(1), m.group(0)), src)
        if not src.startswith("/opt/orionx/scripts/"):
            problems.append("%s: %s -> %s is not under /opt/orionx/scripts" % (os.path.basename(h), name, src)); continue
        cmds[name] = os.path.join(root, "scripts", src[len("/opt/orionx/scripts/"):])
    for m in re.finditer(r'ln -s\S*\s+\S+\s+"?/usr/(?:local/)?s?bin/(orionx-[a-z0-9-]+)', text):
        problems.append("%s installs %s outside a command map" % (os.path.basename(h), m.group(1)))
for d in ("usr/bin", "usr/local/bin", "usr/sbin"):
    for p in glob.glob(os.path.join(root, "iso/config/includes.chroot", d, "orionx-*")):
        cmds[os.path.basename(p)] = p
for p in problems: print("PROBLEM", p)
print("COUNT", len(cmds))
env = dict(os.environ, ORIONX_VERSION_FILE=os.path.join(work, "full"),
           ORIONX_SCRIPTS_DIR=os.path.join(root, "scripts"), HOME=os.path.join(work, "home"))
os.makedirs(env["HOME"], exist_ok=True)
bindir = os.path.join(work, "bin"); os.makedirs(bindir, exist_ok=True)
for name, src in sorted(cmds.items()):
    if not os.path.isfile(src):
        print("FAIL", name, "source missing:", src); continue
    link = os.path.join(bindir, name)
    if not os.path.lexists(link): os.symlink(src, link)
    for extra in ([], ["--verbose"]):
        want = subprocess.run([sys.executable, "-I", reader, name] + extra, env=env,
                              capture_output=True, text=True).stdout
        try:
            argv0 = [link]
            if not os.access(src, os.X_OK):   # git mode 644; 0700's chmod +x makes it executable on the image
                first = open(src, encoding="utf-8").readline()
                argv0 = first[2:].split() + [link] if first.startswith("#!") else [link]
            r = subprocess.run(argv0 + ["--version"] + extra, env=env, capture_output=True, text=True, timeout=20)
        except subprocess.TimeoutExpired:
            print("FAIL", name, "--version", *extra, "did not answer within 20 s"); continue
        except OSError as e:
            print("FAIL", name, "cannot run:", e); continue
        if r.returncode != 0 or r.stdout != want:
            print("FAIL", name, "--version", *extra, "rc=%d" % r.returncode, "got:", (r.stdout + r.stderr)[:160].replace("\n", " | "))
        else:
            print("PASS", name, "--version", *extra)
PY
n="$(sed -n 's/^COUNT //p' "$WORK/cmds.out")"
[[ "${n:-0}" -ge 24 ]] && pass "$n orionx-* commands found from the installers" || fail "command list" "found ${n:-0}, expected at least 24"
while IFS= read -r l; do
    case "$l" in
        PASS*) pass "${l#PASS }" ;;
        FAIL*|PROBLEM*) fail "${l#* }" "" ;;
        COUNT*) ;;
        *) fail "unexpected output" "$l" ;;
    esac
done < "$WORK/cmds.out"

echo "[3] each new build field travels all four places"
B="$REPO_ROOT/scripts/build-iso.sh"; H="$REPO_ROOT/iso/config/hooks/live/0700-orionx-setup.hook.chroot"
for k in GIT_DESCRIBE BUILD_ORIGIN; do
    grep -q -- "-e ORIONX_$k=" "$B" && pass "$k: macOS wrapper passes it" || fail "$k: wrapper" "no -e ORIONX_$k= in build-iso.sh"
    grep -qE "^(export )?ORIONX_$k=" "$B" && pass "$k: inner build derives it" || fail "$k: export" "no ORIONX_$k= assignment"
    sed -n '/cat > "\$stage_dir\/orionx-build-env"/,/^BUILDENV$/p' "$B" | grep -q "^ORIONX_$k=" \
        && pass "$k: staged into the build-env fragment" || fail "$k: fragment" "not in stage_build_env"
    sed -n '/cat > \/etc\/orionx-version/,/^VERSION_EOF$/p' "$H" | grep -q "^$k=" \
        && pass "$k: written into /etc/orionx-version" || fail "$k: 0700" "not in the heredoc"
done
keys="$(sed -n '/cat > \/etc\/orionx-version/,/^VERSION_EOF$/p' "$H" | sed -n 's/^\([A-Z_0-9]*\)=.*/\1/p' | sort | tr '\n' ' ')"
want="BUILD_ORIGIN BUILD_TIMESTAMP EDITION GIT_DESCRIBE GIT_HEAD_SHA GIT_HEAD_TITLE ISO_VERSION NEBULA_MODEL_TAG "
[[ "$keys" == "$want" ]] && pass "0700 writes exactly the keys the readers show" || fail "0700 keys" "got: $keys"
for wf in qemu-test.yml release.yml; do
    grep -q 'ORIONX_BUILD_ORIGIN=ci run ${{ github.run_id }}' "$REPO_ROOT/.github/workflows/$wf" \
        && pass "$wf passes the CI run id" || fail "$wf" "no ORIONX_BUILD_ORIGIN"
done

echo "[4] nothing shipped parses /etc/orionx-version but the readers"
hits="$(grep -rlE "\^ISO_VERSION=|s/\^ISO_VERSION=|startswith\(\"ISO_VERSION=\"\)|IFS='=' read" \
        "$REPO_ROOT/scripts" "$REPO_ROOT/iso/config/includes.chroot" "$REPO_ROOT/iso/config/hooks" 2>/dev/null \
        | grep -v -E "/orionx_version\.(sh|py)$" | sed "s#^$REPO_ROOT/##" || true)"
[[ -z "$hits" ]] && pass "no private parser of the version file" || fail "private parsers" "$(tr '\n' ' ' <<<"$hits")"

echo ""
echo "Results: $PASS passed, $FAIL failed"
[[ "$FAIL" -eq 0 ]]
