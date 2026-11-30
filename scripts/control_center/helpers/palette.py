"""The Cockpit palette for control_center sections: a re-export, not a copy.

cockpit_lib.HEX is the one palette (DEC-PHASE13-094). Sections that only need
colours import them from here so they do not each repeat the sys.path set-up
that reaching scripts/cockpit needs.
"""
from __future__ import annotations

import sys
from pathlib import Path

_COCKPIT = str(Path(__file__).resolve().parents[2] / "cockpit")
if _COCKPIT not in sys.path:
    sys.path.insert(0, _COCKPIT)
import cockpit_lib as _L  # noqa: E402

HEX = _L.HEX
GREEN, AMBER, RED, DIM = (HEX[k] for k in ("green", "amber", "red", "dim"))
