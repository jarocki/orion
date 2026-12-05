#!/usr/bin/env bash
# shellcheck shell=bash
#
# DEC-PHASE13-108: persistence volumes are hidden from udisks (no desktop
# icons for the stick's persistence partitions, QA raw/u1-desktop.png).
# Tests the udev rule's matches and /usr/lib/orionx/live-medium-sibling
# against a fake sysfs and mount table. udev itself is not run here;
# `udevadm verify` is, when the host has it.
#
# Usage: bash tests/unit/test_hide_persistence.sh

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
RULES="$REPO_ROOT/iso/config/includes.chroot/etc/udev/rules.d/80-orionx-hide-persistence.rules"
HELPER="$REPO_ROOT/iso/config/includes.chroot/usr/lib/orionx/live-medium-sibling"
PASS=0; FAIL=0
pass() { PASS=$((PASS + 1)); echo "  PASS: $1"; }
fail() { FAIL=$((FAIL + 1)); echo "  FAIL: $1"; [[ -n "${2:-}" ]] && echo "        $2"; return 0; }

echo "=== DEC-PHASE13-108: hide persistence volumes from udisks ==="

RULE_LINES="$(grep -v '^[[:space:]]*#' "$RULES" | sed '/^[[:space:]]*$/d')"
printf '%s\n' "$RULE_LINES" | grep -qx 'ENV{ID_FS_LABEL}=="persistence", ENV{UDISKS_IGNORE}="1"' \
    && pass "filesystem (or LUKS2 header) label 'persistence' -> UDISKS_IGNORE=1" || fail "label rule" "$RULE_LINES"
printf '%s\n' "$RULE_LINES" | grep -qx 'ENV{ID_PART_ENTRY_NAME}=="persistence", ENV{UDISKS_IGNORE}="1"' \
    && pass "GPT partition name 'persistence' -> UDISKS_IGNORE=1" || fail "GPT name rule" "$RULE_LINES"
printf '%s\n' "$RULE_LINES" | grep -qx 'ENV{DEVTYPE}=="partition", ENV{ID_FS_TYPE}=="crypto_LUKS", IMPORT{program}="/usr/lib/orionx/live-medium-sibling %k"' \
    && pass "crypto_LUKS partitions are passed to live-medium-sibling" || fail "LUKS rule" "$RULE_LINES"
printf '%s\n' "$RULE_LINES" | grep -q 'ACTION=="remove", GOTO="orionx_persistence_end"' && printf '%s\n' "$RULE_LINES" | grep -qx 'LABEL="orionx_persistence_end"' \
    && pass "remove events skip the rules (GOTO/LABEL pair)" || fail "GOTO/LABEL"
[[ "$(printf '%s\n' "$RULE_LINES" | grep -c 'UDISKS_IGNORE')" -eq 2 ]] \
    && pass "nothing else sets UDISKS_IGNORE (an internal disk is never hidden by label-less rules)" || fail "unexpected UDISKS_IGNORE rules"
[[ -x "$HELPER" ]] && pass "live-medium-sibling is executable" || fail "helper not executable"
if command -v shellcheck >/dev/null 2>&1; then
    shellcheck -s sh "$HELPER" && pass "live-medium-sibling passes shellcheck (sh)" || fail "shellcheck"
fi
if command -v udevadm >/dev/null 2>&1 && udevadm verify --help >/dev/null 2>&1; then
    udevadm verify "$RULES" >/dev/null 2>&1 && pass "udevadm verify accepts the rules file" || fail "udevadm verify" "$(udevadm verify "$RULES" 2>&1)"
else
    echo "  SKIP: udevadm verify (not on this host; run in a trixie container)"
fi

# Fake sysfs: sdb is the stick (sdb1 = image, sdb2 = EFI, sdb3 = persistence),
# sda is the computer's disk (sda2 = its own LUKS partition), nvme0n1p3 too.
T="$REPO_ROOT/tmp/test_hide_persistence_$$"
rm -rf "$T"; mkdir -p "$T/sys/class/block"
mkpart() {  # disk part
    mkdir -p "$T/sys/devices/pci0/block/$1/$2"; : > "$T/sys/devices/pci0/block/$1/$2/partition"
    ln -s "../../devices/pci0/block/$1/$2" "$T/sys/class/block/$2"
}
mkdir -p "$T/sys/devices/pci0/block/sdb" "$T/sys/devices/pci0/block/sda" "$T/sys/devices/pci0/block/nvme0n1" "$T/sys/devices/pci0/block/sr0"
ln -s ../../devices/pci0/block/sdb "$T/sys/class/block/sdb"; ln -s ../../devices/pci0/block/sr0 "$T/sys/class/block/sr0"
for p in sdb1 sdb2 sdb3; do mkpart sdb $p; done; mkpart sda sda2; mkpart nvme0n1 nvme0n1p3
printf '/dev/sdb1 /run/live/medium iso9660 ro,noatime 0 0\nproc /proc proc rw 0 0\n' > "$T/mounts-usb"
printf '/dev/sr0 /run/live/medium iso9660 ro,noatime 0 0\n' > "$T/mounts-cd"
printf 'proc /proc proc rw 0 0\n' > "$T/mounts-none"
run() { ORIONX_SYSFS="$T/sys" ORIONX_MOUNTS="$T/$1" sh "$HELPER" "$2"; }
[[ "$(run mounts-usb sdb3)" == "UDISKS_IGNORE=1" ]] && pass "LUKS partition on the live stick (sdb3, image on sdb1) -> hidden" || fail "stick LUKS partition" "$(run mounts-usb sdb3)"
[[ -z "$(run mounts-usb sda2)" ]] && pass "LUKS partition on the computer's disk (sda2) -> shown" || fail "internal disk hidden"
[[ -z "$(run mounts-usb nvme0n1p3)" ]] && pass "LUKS partition on an NVMe disk -> shown" || fail "nvme hidden"
[[ -z "$(run mounts-usb sdb1)" ]] && pass "the image partition itself is not reported" || fail "medium partition reported"
[[ -z "$(run mounts-cd sdb3)" ]] && pass "CD/virtual-CD boot (medium sr0, no partitions) -> nothing hidden" || fail "cd boot"
[[ -z "$(run mounts-none sdb3)" ]] && pass "no /run/live/medium mounted -> nothing hidden" || fail "no medium"
[[ -z "$(run mounts-usb nosuchdev)" && -z "$(run mounts-usb '')" ]] && pass "unknown or empty device name -> nothing, exit 0" || fail "bad input"
rm -rf "$T"

echo ""
echo "Results: $PASS passed, $FAIL failed"
[[ $FAIL -eq 0 ]]
