"""
tests/unit/test_orionx_imager_persistence.py — orionx-imager's persistence volume.

Covers DEC-PHASE13-222: the imager adds MBR partition 3 after the image and
formats it ext4 'persistence' with persistence.conf '/ union', leaving the
image's own partition entries untouched, and refuses any layout it does not
recognise. The sector-0 fixture is the v3.5.0 ISO's MBR partition table
(entries copied byte for byte from orionx-phoenix-edition-v3.5.0.iso).

The end-to-end test runs the real elevated helper against a sparse file (a
regular file stands in for the block device; the helper is the same code)
and reads the result back with blkid and debugfs. It is skipped where
e2fsprogs is not installed (stock macOS).
"""
from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
IMAGER = ROOT / "scripts" / "orionx-imager"
sys.path.insert(0, str(IMAGER))

from lib import persistence as P  # noqa: E402

V350_ISO_BYTES = 2_659_762_176
V350_E1 = bytes.fromhex("80020100009ee0fc4000000020444f00")   # boot, type 0x00, 64 + 5194784
V350_E2 = bytes.fromhex("00feffffeffeffff3c020000001a0000")   # EFI 0xEF, 572 + 6656


def v350_sector0(bootcode: bytes = b"\xeb\x63" + b"\x90" * 444) -> bytes:
    return bootcode + V350_E1 + V350_E2 + b"\x00" * 32 + b"\x55\xaa"


def test_plan_starts_on_the_first_mib_after_the_image_and_runs_to_the_end():
    start, count = P.plan(V350_ISO_BYTES, 8 * 2**30)
    assert start == 5_195_776                      # what fdisk's default chose too
    assert start * 512 >= V350_ISO_BYTES and start % 2048 == 0
    assert start + count == 8 * 2**30 // 512


def test_plan_refuses_a_stick_with_less_than_a_gib_left():
    with pytest.raises(P.PersistenceError, match="too small"):
        P.plan(V350_ISO_BYTES, 3 * 2**30)


def test_plan_caps_at_the_mbr_limit():
    start, count = P.plan(V350_ISO_BYTES, 4 * 2**40)
    assert count == P.MBR_MAX_SECTORS


def test_entry_three_is_added_and_nothing_else_changes():
    old = v350_sector0()
    start, count = P.plan(V350_ISO_BYTES, 8 * 2**30)
    new = P.mbr_with_persistence(old, V350_ISO_BYTES, start, count)
    assert len(new) == 512
    assert new[:478] == old[:478]                  # boot code, entries 1 and 2
    assert new[494:] == old[494:]                  # entry 4 and the signature
    e3 = new[478:494]
    assert e3[0] == 0x00 and e3[4] == 0x83
    assert struct.unpack("<II", e3[8:16]) == (start, count)


@pytest.mark.parametrize("mutate,match", [
    (lambda s: s[:510] + b"\x00\x00", "no MBR signature"),
    (lambda s: s[:478] + b"\x00\x00\x00\x00\x83" + b"\x00" * 11 + s[494:], "entry 3 is already in use"),
    (lambda s: s[:450] + b"\xee" + s[451:], "protective-MBR GPT"),
])
def test_unknown_layouts_are_refused(mutate, match):
    with pytest.raises(P.PersistenceError, match=match):
        P.mbr_with_persistence(mutate(v350_sector0()), V350_ISO_BYTES, *P.plan(V350_ISO_BYTES, 8 * 2**30))


def test_a_partition_inside_the_image_is_refused():
    with pytest.raises(P.PersistenceError, match="overlap"):
        P.mbr_with_persistence(v350_sector0(), V350_ISO_BYTES, 4096, 10_000_000)


def test_mke2fs_command_formats_at_the_partition_offset_with_the_live_boot_label():
    cmd = P.mke2fs_command("/sbin/mke2fs", "/dev/sdz", 5_195_776, 2_000_000, "/r")
    assert cmd[0] == "/sbin/mke2fs"
    assert ["-t", "ext4"] == cmd[cmd.index("-t"):cmd.index("-t") + 2]
    assert cmd[cmd.index("-L") + 1] == "persistence"
    assert cmd[cmd.index("-d") + 1] == "/r"
    assert f"offset={5_195_776 * 512}" in cmd[cmd.index("-E") + 1]
    assert cmd[-2:] == ["/dev/sdz", f"{2_000_000 * 512 // 1024}k"]
    assert P.PERSISTENCE_CONF == "/ union\n"


def test_the_write_refuses_before_erasing_when_mke2fs_is_missing(monkeypatch, tmp_path):
    from lib import devices, writer
    iso = tmp_path / "x.iso"
    iso.write_bytes(b"\0" * 4096)
    monkeypatch.setattr(devices, "refuse_write", lambda t: None)
    monkeypatch.setattr(P, "find_mke2fs", lambda: None)
    called = []
    monkeypatch.setattr(writer, "_write_linux", lambda *a, **k: called.append(a))
    monkeypatch.setattr(writer, "_write_macos", lambda *a, **k: called.append(a))
    with pytest.raises(writer.WriteRefused, match="mke2fs not found"):
        writer.write_iso(iso, "/dev/sdz", persistence=True)
    assert not called


def test_the_write_refuses_before_erasing_when_the_stick_is_too_small(monkeypatch, tmp_path):
    from lib import devices, writer
    iso = tmp_path / "x.iso"
    iso.write_bytes(b"\0" * 4096)
    monkeypatch.setattr(devices, "refuse_write", lambda t: None)
    monkeypatch.setattr(P, "find_mke2fs", lambda: "/sbin/mke2fs")
    called = []
    monkeypatch.setattr(writer, "_write_linux", lambda *a, **k: called.append(a))
    monkeypatch.setattr(writer, "_write_macos", lambda *a, **k: called.append(a))
    with pytest.raises(writer.WriteRefused, match="too small"):
        writer.write_iso(iso, "/dev/sdz", persistence=True, device_bytes=512 * 2**20)
    assert not called


@pytest.mark.skipif(P.find_mke2fs() is None or shutil.which("debugfs") is None
                    or shutil.which("blkid") is None,
                    reason="needs e2fsprogs and blkid")
def test_the_elevated_helper_makes_a_volume_live_boot_accepts(tmp_path):
    iso_bytes = 8 * 2**20
    e1 = bytes([0x80, 0, 0, 0, 0x00, 0, 0, 0]) + struct.pack("<II", 64, iso_bytes // 512 - 64)
    stick = tmp_path / "stick.img"
    with open(stick, "wb") as fh:
        fh.write(b"\x90" * 446 + e1 + b"\x00" * 48 + b"\x55\xaa")
        fh.truncate(2 * 2**30)
    res = subprocess.run([sys.executable, str(IMAGER / "lib" / "persistence.py"), str(stick),
                          str(iso_bytes), P.find_mke2fs()], capture_output=True, text=True, check=False)
    assert res.returncode == 0, res.stderr
    assert res.stdout.strip().endswith("DONE") and "STEP partition 3" in res.stdout
    sector0 = stick.read_bytes()[:512]
    start, count = struct.unpack("<II", sector0[478 + 8:494])
    assert (start, count) == P.plan(iso_bytes, 2 * 2**30)
    assert sector0[446:462] == e1
    off = start * 512
    blk = subprocess.run(["blkid", "-p", "-O", str(off), "-o", "export", str(stick)],
                         capture_output=True, text=True, check=False).stdout
    assert "TYPE=ext4" in blk and "LABEL=persistence" in blk
    conf = subprocess.run(["debugfs", "-R", "cat /persistence.conf", f"{stick}?offset={off}"],
                          capture_output=True, text=True, check=False).stdout
    assert conf == "/ union\n"
    fsck = subprocess.run(["e2fsck", "-fn", f"{stick}?offset={off}"], capture_output=True, text=True, check=False)
    assert fsck.returncode == 0, fsck.stdout + fsck.stderr
    assert os.path.getsize(stick) == 2 * 2**30
