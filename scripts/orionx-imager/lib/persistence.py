#!/usr/bin/env python3
"""
lib/persistence.py — add the Orion-X persistence volume after the image.

Two halves, one module:
  * pure functions (plan, mbr_with_persistence, mke2fs_command, find_mke2fs)
    that the unprivileged imager uses to check a write before it starts and
    that the unit tests drive on plain files;
  * main(), run under sudo right after raw_write.py has copied the image:
    it adds MBR partition 3 and formats it.

Usage (elevated):  persistence.py <target_device> <iso_bytes> <mke2fs_path>
Output: one 'STEP <text>' line per stage, then 'DONE'. Nonzero exit + stderr
on failure.

@decision DEC-PHASE13-222
@title orionx-imager adds the persistence volume as MBR partition 3 after the image, formatted ext4 by e2fsprogs on the host
@status accepted
@rationale The owner booted v3.5.0, could not make the guide's manual fdisk
  steps work, and asked for persistence to be offered by the imager
  (2026-12-15); he chose host-side formatting over a deck-side first boot.
  The v3.5.0 image is an isohybrid with an MBR whose entry 1 (type 0x00,
  boot flag) spans the image and entry 2 (0xEF) is the EFI partition, plus a
  GPT that is not referenced by a protective 0xEE entry. Linux fdisk, GRUB
  and firmware that honour the MBR read it as a dos label, so the volume is
  added there: entry 3, type 0x83, from the first 1 MiB boundary after the
  image to the end of the stick (capped at the 32-bit MBR limit). Entries 1
  and 2 and both GPT copies are left byte-for-byte unchanged, so BIOS and
  UEFI boot exactly as from a plain write. The filesystem is ext4 labelled
  'persistence' with persistence.conf '/ union', which is what live-boot's
  'persistence persistence-storage=filesystem' entries look for
  (User Guide, Persistence Options). It is made with mke2fs -E offset= on
  the whole device, so no partition node or kernel re-read is needed, which
  is what lets the same code run on macOS (Homebrew e2fsprogs) and Linux.
  Unencrypted only: macOS has no LUKS tooling; an encrypted volume stays a
  deck-side step (#225). Refuses any layout it does not recognise rather than
  guessing.
"""
from __future__ import annotations

import fcntl
import os
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
from typing import Optional

SECTOR = 512
ALIGN_SECTORS = 2048            # 1 MiB
MIN_BYTES = 1 << 30             # refuse a volume smaller than 1 GiB
MBR_MAX_SECTORS = 0xFFFFFFFF    # 32-bit LBA fields: 2 TiB
LABEL = "persistence"
PERSISTENCE_CONF = "/ union\n"
LINUX_TYPE = 0x83
_ENTRY_OFF = 446
_ENTRY_LEN = 16

# Where e2fsprogs' mke2fs lives: Linux system paths, then Homebrew's keg-only
# formula on Apple silicon and Intel Macs (`brew install e2fsprogs`).
MKE2FS_CANDIDATES = (
    "/usr/sbin/mke2fs",
    "/sbin/mke2fs",
    "/opt/homebrew/opt/e2fsprogs/sbin/mke2fs",
    "/usr/local/opt/e2fsprogs/sbin/mke2fs",
)


class PersistenceError(RuntimeError):
    """The persistence volume cannot be added; nothing past the image was changed."""


def find_mke2fs() -> Optional[str]:
    found = shutil.which("mke2fs")
    if found:
        return found
    for cand in MKE2FS_CANDIDATES:
        if os.access(cand, os.X_OK):
            return cand
    return None


def mke2fs_missing_hint() -> str:
    if platform.system() == "Darwin":
        return ("The persistence volume is formatted with e2fsprogs, which macOS does not ship.\n"
                "Install it once with:  brew install e2fsprogs")
    return "Install e2fsprogs (Debian/Ubuntu: sudo apt install e2fsprogs)."


def plan(iso_bytes: int, device_bytes: int, min_bytes: int = MIN_BYTES) -> tuple[int, int]:
    """(start_sector, sector_count) of the persistence partition: from the
    first 1 MiB boundary after the image to the end of the device."""
    if iso_bytes <= 0 or device_bytes <= 0:
        raise PersistenceError("image and device sizes must be positive")
    iso_end = -(-iso_bytes // SECTOR)                       # first sector after the image
    start = -(-iso_end // ALIGN_SECTORS) * ALIGN_SECTORS
    dev_sectors = device_bytes // SECTOR
    count = min(dev_sectors - start, MBR_MAX_SECTORS)
    if start > MBR_MAX_SECTORS or count * SECTOR < min_bytes:
        free = max(0, (dev_sectors - start) * SECTOR)
        raise PersistenceError(
            f"the stick is too small for a persistence volume: {free / 2**30:.2f} GiB would be "
            f"left after the {iso_bytes / 1e9:.2f} GB image, and at least "
            f"{min_bytes / 2**30:.0f} GiB is needed")
    return start, count


def _entries(sector0: bytes) -> list[tuple[int, int, int, int]]:
    """(boot_flag, type, start, count) for the four MBR entries."""
    out = []
    for i in range(4):
        e = sector0[_ENTRY_OFF + i * _ENTRY_LEN:_ENTRY_OFF + (i + 1) * _ENTRY_LEN]
        start, count = struct.unpack("<II", e[8:16])
        out.append((e[0], e[4], start, count))
    return out


def mbr_with_persistence(sector0: bytes, iso_bytes: int, start: int, count: int) -> bytes:
    """Return sector 0 with entry 3 set to the persistence partition.

    Refuses (PersistenceError) unless the sector is the isohybrid layout the
    Orion-X ISO writes: valid signature, no protective GPT entry, entries 3
    and 4 empty, and every existing entry inside the image."""
    if len(sector0) != SECTOR or sector0[510:512] != b"\x55\xaa":
        raise PersistenceError("sector 0 has no MBR signature; the image did not write as expected")
    entries = _entries(sector0)
    iso_end = -(-iso_bytes // SECTOR)
    for n, (_boot, typ, s, c) in enumerate(entries, 1):
        raw = sector0[_ENTRY_OFF + (n - 1) * _ENTRY_LEN:_ENTRY_OFF + n * _ENTRY_LEN]
        if n >= 3:
            if raw != b"\x00" * _ENTRY_LEN:
                raise PersistenceError(f"MBR entry {n} is already in use; refusing to overwrite it")
            continue
        if typ == 0xEE:
            raise PersistenceError("the stick has a protective-MBR GPT layout, not the Orion-X "
                                   "isohybrid layout; refusing to edit it")
        if c and s + c > iso_end:
            raise PersistenceError(f"MBR entry {n} ends past the image; refusing to add a partition")
    if start < iso_end or start + count > (1 << 32):
        raise PersistenceError("persistence partition would overlap the image or exceed the MBR limit")
    entry = bytes([0x00, 0xFE, 0xFF, 0xFF, LINUX_TYPE, 0xFE, 0xFF, 0xFF]) + struct.pack("<II", start, count)
    off = _ENTRY_OFF + 2 * _ENTRY_LEN
    return sector0[:off] + entry + sector0[off + _ENTRY_LEN:]


def mke2fs_command(mke2fs: str, target: str, start: int, count: int, root_dir: str) -> list[str]:
    """ext4 labelled 'persistence', populated from *root_dir*, written at the
    partition's byte offset inside the whole-device node."""
    return [mke2fs, "-q", "-F", "-t", "ext4", "-L", LABEL, "-d", root_dir,
            "-E", f"offset={start * SECTOR},nodiscard",
            target, f"{count * SECTOR // 1024}k"]


# ---------------------------------------------------------------------------
# Elevated half
# ---------------------------------------------------------------------------

_DKIOCGETBLOCKSIZE = 0x40046418
_DKIOCGETBLOCKCOUNT = 0x40086419


def device_bytes(fd: int) -> int:
    """Size of the open device (or file) behind *fd*."""
    if platform.system() == "Darwin":
        try:
            bs = struct.unpack("<I", fcntl.ioctl(fd, _DKIOCGETBLOCKSIZE, b"\0" * 4))[0]
            bc = struct.unpack("<Q", fcntl.ioctl(fd, _DKIOCGETBLOCKCOUNT, b"\0" * 8))[0]
            if bs and bc:
                return bs * bc
        except OSError:
            pass                                             # a regular file: fall through
    return os.lseek(fd, 0, os.SEEK_END)


def _step(msg: str) -> None:
    sys.stdout.write(f"STEP {msg}\n")
    sys.stdout.flush()


def add_persistence(target: str, iso_bytes: int, mke2fs: str) -> None:
    # macOS: sector 0 through the raw node (aligned 512-byte I/O); mke2fs on
    # the buffered block node, which accepts its unaligned writes.
    raw = target.replace("/dev/disk", "/dev/rdisk") if platform.system() == "Darwin" else target
    fd = os.open(raw, os.O_RDWR)
    try:
        size = device_bytes(fd)
        start, count = plan(iso_bytes, size)
        _step(f"partition 3: sectors {start}..{start + count - 1} ({count * SECTOR / 1e9:.2f} GB)")
        old = os.pread(fd, SECTOR, 0)
        new = mbr_with_persistence(old, iso_bytes, start, count)
        os.pwrite(fd, new, 0)
        os.fsync(fd)
        if os.pread(fd, SECTOR, 0) != new:
            raise PersistenceError("sector 0 did not read back as written")
    finally:
        os.close(fd)
    _step("formatting ext4 'persistence' with persistence.conf '/ union'")
    with tempfile.TemporaryDirectory() as root_dir:
        os.chmod(root_dir, 0o755)
        conf = os.path.join(root_dir, "persistence.conf")
        with open(conf, "w") as fh:
            fh.write(PERSISTENCE_CONF)
        os.chmod(conf, 0o644)
        res = subprocess.run(mke2fs_command(mke2fs, target, start, count, root_dir),
                             capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise PersistenceError(f"mke2fs exited {res.returncode}: {(res.stderr or res.stdout).strip()[-600:]}")
    if platform.system() == "Linux" and target.startswith("/dev/"):
        subprocess.run(["blockdev", "--rereadpt", target], capture_output=True, check=False)   # best effort


def main() -> int:
    if len(sys.argv) != 4:
        sys.stderr.write("usage: persistence.py <target_device> <iso_bytes> <mke2fs_path>\n")
        return 2
    target, iso_bytes, mke2fs = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    try:
        add_persistence(target, iso_bytes, mke2fs)
    except (PersistenceError, OSError) as exc:
        sys.stderr.write(f"persistence: {exc}\n")
        return 1
    sys.stdout.write("DONE\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
