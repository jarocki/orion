"""
The Orion Cockpit's tab sections, their helpers and the panel widgets.

This package ships under scripts/cockpit_tabs/ and is staged into the
ISO at /opt/orionx/scripts/cockpit_tabs/ by stage_application_content()
in scripts/build-iso.sh (no build-script changes required — the existing
rsync of scripts/ handles it automatically).

No entry point of its own since #192: scripts/cockpit/orionx-cockpit imports
cockpit_tabs.app (SECTIONS, the tab authority) and builds the window.

@decision DEC-PHASE13-126
@title The Cockpit's tab package is `cockpit_tabs`; the Control Center's
  package name is retired in v3.2.0
@status accepted
@date 2026-11-30
@category COCKPIT
@rationale Owner decision 2026-11-30 ("Rename in v3.2.0"), closing the item
  left open under Phase 13 in MASTER_PLAN.md. The Control Center's demotion
  ends in this release: its window went in DEC-PHASE12-053, v3.1.5 moved
  each of its controls to one home (#95, DEC-PHASE13-048/049; environment
  controls to the Cockpit settings drawer), and v3.2.0 removed the
  orionx-control-center launcher and its menu entry (#192). What
  was left in scripts/control_center/ was the Cockpit's tab sections, their
  helpers and the four XFCE panel widgets, under a name that pointed readers
  at a surface that no longer exists. Renaming it in the release that
  finished the demotion retires the last use of the name. The change is
  mechanical: `git mv`, every import, path and test updated, no behaviour
  change. The image path follows (/opt/orionx/scripts/cockpit_tabs/; the
  build stages scripts/ wholesale, so no build step names the package), and
  so do the genmon commands hook 0100 seeds into /etc/skel. No compatibility
  link is kept at the old path: a second path to one package is a second
  authority. The one cost: a home directory carried over on a persistence
  volume from v3.1.x keeps ~/.config/xfce4/panel/genmon-4..7.rc pointing at
  the old path, so its panel widgets go blank until those four files are
  copied again from /etc/skel/.config/xfce4/panel/ (then `xfce4-panel -r`);
  a fresh stick or a new account is unaffected.
"""
from __future__ import annotations
