"""
The Orion Cockpit's tab sections, their helpers and the panel widgets.

This package ships under scripts/cockpit_tabs/ and is staged into the
ISO at /opt/orionx/scripts/cockpit_tabs/ by stage_application_content()
in scripts/build-iso.sh (no build-script changes required — the existing
rsync of scripts/ handles it automatically).

No entry point of its own since #192: scripts/cockpit/orionx-cockpit imports
cockpit_tabs.app (SECTIONS, the tab authority) and builds the window.
"""
from __future__ import annotations
