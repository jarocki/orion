#!/usr/bin/env bash
# shellcheck shell=bash
#
# kmsg-vt (DEC-PHASE13-080): kernel console messages go to tty12 while the
# first-boot wizard asks its questions, and come back when it is done.
#
# No CI host (and no macOS laptop) has a Linux VT, so the kernel boundary is
# stood in for: the TIOCLINUX call is replaced by a fake that keeps the
# kernel's one redirect value, and the "VT" is a regular file. Everything
# else (the CLI, the saved state, the header/footer written to the VT, the
# error paths) is the shipped code. One case runs the REAL ioctl against a
# regular file to prove a failure is reported and leaves no state behind.
# What still needs a real boot: that the ioctl numbers are right and the
# kernel moves the firewall lines off tty1 (see the report / QA checklist).
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
HELPER="$REPO_ROOT/iso/config/includes.chroot/usr/lib/orionx/kmsg-vt"
SCRATCH="$REPO_ROOT/tmp/test_kmsg_vt_$$"
mkdir -p "$SCRATCH"; trap 'rm -rf "$SCRATCH"' EXIT
PASS=0; FAIL=0
pass(){ PASS=$((PASS+1)); echo "  PASS: $1"; }
fail(){ FAIL=$((FAIL+1)); echo "  FAIL: $1${2:+ — $2}"; }

echo "=== kmsg-vt: kernel messages off the wizard's screen (DEC-PHASE13-080) ==="

[[ -x "$HELPER" ]] && pass "kmsg-vt is executable" || fail "kmsg-vt is executable" "$HELPER"
head -1 "$HELPER" | grep -qx '#!/usr/bin/python3 -I' && pass "shebang runs python3 isolated (-I)" || fail "shebang" "$(head -1 "$HELPER")"

out="$(PYTHONDONTWRITEBYTECODE=1 python3 -I - "$HELPER" "$SCRATCH" <<'PY' 2>&1
import importlib.machinery, importlib.util, os, sys
from pathlib import Path
helper, scratch = sys.argv[1], Path(sys.argv[2])
os.environ["ORIONX_KMSG_VT_DEV_FMT"] = str(scratch / "tty{n}")
os.environ["ORIONX_KMSG_VT_STATE"] = str(scratch / "run" / "kmsg-vt.saved")
loader = importlib.machinery.SourceFileLoader("kmsg_vt", helper)
spec = importlib.util.spec_from_loader("kmsg_vt", loader)
K = importlib.util.module_from_spec(spec); loader.exec_module(K)

kernel = {"redirect": 0}
calls = []
def fake_ioctl(fd, sub, arg=0):
    calls.append((sub, arg))
    if sub == K.TIOCL_GETKMSGREDIRECT:
        return kernel["redirect"]
    if sub == K.TIOCL_SETKMSGREDIRECT:
        kernel["redirect"] = arg
        return 0
    raise OSError(22, "bad subcode")
real_ioctl = K._ioctl
K._ioctl = fake_ioctl

def ck(cond, msg):
    print(("ok " if cond else "NOT ") + msg)

for n in (0, 1, 12):
    (scratch / f"tty{n}").write_text("")
state = scratch / "run" / "kmsg-vt.saved"

ck(K.TIOCLINUX == 0x541C and K.TIOCL_SETKMSGREDIRECT == 11 and K.TIOCL_GETKMSGREDIRECT == 17,
   "ioctl numbers are TIOCLINUX 0x541C, SET 11, GET 17 (include/uapi/linux/tiocl.h)")
ck(K.main(["hold"]) == 0 and kernel["redirect"] == 12, "hold (default) points the kernel at VT 12")
ck(state.read_text().split() == ["0", "12"], "hold saves the previous redirect (0) and the VT used")
tty12 = (scratch / "tty12").read_text()
ck("kernel messages" in tty12 and "Alt+F1" in tty12 and "journalctl -b" in tty12,
   "hold writes a header on tty12 that says what it is and how to get back")
ck(K.main(["hold"]) == 0 and state.read_text().split() == ["0", "12"],
   "a second hold keeps the ORIGINAL previous value, not its own 12")
ck(K.main(["release"]) == 0 and kernel["redirect"] == 0, "release restores the previous redirect (0 = visible screen)")
ck(not state.exists(), "release removes the saved state")
ck("setup finished" in (scratch / "tty12").read_text(), "release leaves a footer on tty12")
ck(K.main(["release"]) == 0 and kernel["redirect"] == 0, "release with nothing held is a no-op, exit 0")

kernel["redirect"] = 5
ck(K.main(["hold", "12"]) == 0 and K.main(["release"]) == 0 and kernel["redirect"] == 5,
   "a redirect someone else set (5) is what release puts back")
kernel["redirect"] = 0

for bad in (["hold", "0"], ["hold", "64"], ["hold", "x"], ["frob"]):
    ck(K.main(bad) == 2 and kernel["redirect"] == 0 and not state.exists(),
       f"refused with exit 2, nothing changed: {' '.join(bad)}")

(scratch / "tty12").unlink()
ck(K.main(["hold"]) == 1 and not state.exists() and kernel["redirect"] == 0,
   "missing VT device: exit 1, no state, kernel untouched")
(scratch / "tty12").write_text("")

def failing_set(fd, sub, arg=0):
    if sub == K.TIOCL_SETKMSGREDIRECT:
        raise OSError(1, "Operation not permitted")
    return fake_ioctl(fd, sub, arg)
K._ioctl = failing_set
ck(K.main(["hold"]) == 1 and not state.exists(), "SET refused (EPERM): exit 1 and the saved state is rolled back")

K._ioctl = real_ioctl
ck(K.main(["hold"]) == 1 and not state.exists(),
   "the REAL ioctl on a non-VT fails cleanly: exit 1, no state left")
ck(K.main(["status"]) == 1, "status on a non-VT reports failure (exit 1)")
PY
)"
while IFS= read -r line; do
    case "$line" in
        "ok "*) pass "${line#ok }" ;;
        "NOT "*) fail "${line#NOT }" ;;
        *) [[ -n "$line" ]] && echo "    | $line" ;;
    esac
done <<< "$out"
[[ "$out" == *"ok "* ]] || fail "python harness ran" "$out"

# CLI as shipped (no fakes): bad input exits 2 and never touches /dev.
python3 -I "$HELPER" hold 99 >/dev/null 2>&1; rc=$?
[[ $rc -eq 2 ]] && pass "CLI: hold 99 exits 2 before opening any device" || fail "CLI: hold 99" "rc=$rc"
python3 -I "$HELPER" --help | grep -q 'kmsg-vt hold \[VT\]' && pass "CLI: --help prints usage" || fail "CLI: --help"

echo ""
echo "Results: $PASS passed, $FAIL failed"
[[ $FAIL -eq 0 ]]
