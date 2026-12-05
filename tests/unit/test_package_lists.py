"""live-build reads our package lists through printf, so they must not carry
printf syntax.

CI run 46349272984 (commit 78d5064): a comment in orionx.list.chroot said
"(+1,175,994, +2.1%)". /usr/lib/live/build/chroot_package-lists line 43 uses
the expanded list as a printf FORMAT; it printed "printf: %): invalid
directive" and stopped there, so every package after that comment (64 of them,
python3-venv, firefox-esr and fail2ban among them) was silently left out and
the build failed later, in an unrelated-looking hook ("ensurepip is not
available"). Comments are not safe from this: they go through the same printf.
"""
from __future__ import annotations

from pathlib import Path

LISTS = Path(__file__).resolve().parents[2] / "iso" / "config" / "package-lists"


def _list_files():
    files = sorted(p for p in LISTS.iterdir() if p.is_file() and ".list" in p.name)
    assert files, f"no package lists under {LISTS}"
    return files


def test_no_printf_directive_or_escape_in_any_package_list():
    bad = []
    for path in _list_files():
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "%" in line or "\\" in line:
                bad.append(f"{path.name}:{n}: {line.strip()}")
    assert not bad, (
        "live-build passes package lists to printf as a format; '%' and '\\' "
        "(even in comments) truncate or corrupt the list:\n" + "\n".join(bad))


def test_packages_after_long_comment_blocks_are_still_listed():
    # The packages the truncated build lost; if one of them moves, update this.
    text = (LISTS / "orionx.list.chroot").read_text(encoding="utf-8")
    names = {l.strip() for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")}
    for pkg in ("cryptsetup-initramfs", "fail2ban", "firefox-esr", "python3-venv"):
        assert pkg in names, pkg
