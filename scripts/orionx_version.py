"""Orion-X version reader for Python tools (#242, DEC-PHASE13-208).

/etc/orionx-version is the one authority for the release identity; hook 0700 is
its only writer. This module is the one Python parser of it, and
scripts/orionx_version.sh is the one shell parser. Every tool's --version and
every Orion-X window read through one of the two; none parses the file itself.
tests/unit/test_orionx_version.sh holds the two readers to byte-identical
output, so a change here needs the same change there.

Each line is split on its first "=". GIT_HEAD_TITLE is free text.
ORIONX_VERSION_FILE overrides the path for tests; on the deck it is unset.

Standard library only, Python 3.9 compatible, safe to import under python3 -I.
Tools answer --version before importing anything heavy:

    import sys
    if sys.argv[1:2] == ["--version"]:
        sys.path.insert(0, "<the scripts directory>")
        import orionx_version
        sys.exit(orionx_version.main("orionx-dj", sys.argv[2:]))
"""

import os
import sys

DEFAULT_PATH = "/etc/orionx-version"


def path():
    return os.environ.get("ORIONX_VERSION_FILE") or DEFAULT_PATH


def read(file_path=None):
    """KEY -> value for every KEY=VALUE line; {} if the file is unreadable."""
    data = {}
    try:
        with open(file_path or path(), encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                line = raw.rstrip("\n")
                if "=" in line:
                    key, value = line.split("=", 1)
                    data.setdefault(key, value)
    except OSError:
        return {}
    return data


def tag(data=None):
    data = read() if data is None else data
    return data.get("ISO_VERSION") or "unknown-build"


def line(tool, data=None, file_path=None):
    """'TOOL <tag> (<sha>, built <date>)', the one-line --version answer."""
    fp = file_path or path()
    if data is None:
        if not os.access(fp, os.R_OK):
            return "%s unknown-build (no %s: not running on an Orion-X image)" % (tool, fp)
        data = read(fp)
    built = data.get("BUILD_TIMESTAMP", "").split("T", 1)[0]
    return "%s %s (%s, built %s)" % (tool, tag(data), data.get("GIT_HEAD_SHA") or "unknown", built)


# @decision DEC-PHASE13-210
# @category UX
# @date 2026-12-12
# @title Every Orion-X window and Workbench page shows the release tag; its
#   hover is orionx_version.details() and a click copies exactly that text (#242)
# @status accepted
# @rationale Claude, implementing #242's UI half (owner request 2026-12-04,
#   DEC-PHASE13-133). The label is tag(), "unknown-build" off an Orion-X image,
#   so the label never disappears. The hover and the copied text come from
#   details(), the block --version --verbose prints, so a window, a page and a
#   terminal cannot disagree. The Cockpit draws the tag beside ORION-X in the
#   status strip, which every tab shares; the DJ deck puts it beside its title.
#   The Workbench pages get it from GET /api/version.json on osint_server, which
#   calls this module, and one shared script, /version.js, draws it beside each
#   page's h1: the Workbench home, This network, the Attack Map and the
#   GODSEYE preflight. Vendored pages (CyberChef, the GODSEYE globe bundle,
#   pivotglass) are not Orion-X's to edit; the globe's label goes on Argus
#   instead (DEC-PHASE13-209). The Cockpit puts the tag under ORION-X, not
#   beside it, because qemu-test's dev-qemu-<run id> tag beside it pushed the
#   address out of the 1280 px strip (DEC-PHASE13-096).
#   tests/unit/test_orionx_version.sh lists the windows and first-party pages
#   from the source, so a new one without the label fails.
def details(data=None, file_path=None):
    """The block behind the UI hover and --version --verbose."""
    fp = file_path or path()
    if data is None:
        if not os.access(fp, os.R_OK):
            return "Orion-X: no %s (not running on an Orion-X image)" % fp
        data = read(fp)

    def get(key):
        return data.get(key) or "unknown"

    return "\n".join([
        "Orion-X %s %s" % (data.get("EDITION") or "Phoenix Edition", tag(data)),
        "  Release:  %s" % tag(data),
        "  Source:   %s" % get("GIT_DESCRIBE"),
        "  Commit:   %s %s" % (get("GIT_HEAD_SHA"), get("GIT_HEAD_TITLE")),
        "  Built:    %s (%s)" % (get("BUILD_TIMESTAMP"), get("BUILD_ORIGIN")),
        "  Nebula:   %s" % get("NEBULA_MODEL_TAG"),
        "  From:     %s" % fp,
    ])


def main(tool, argv=()):
    """Print the --version answer; --verbose adds the details. Returns 0."""
    print(line(tool))
    if "--verbose" in argv or "-v" in argv:
        print(details())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "orionx", sys.argv[2:]))
