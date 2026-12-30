# Orion-X project history

Release notes and status that used to sit at the top of the README, moved here word for word on 2026-12-27 when the README was rewritten for operators. CHANGELOG.md remains the complete record.

## Release summaries from the README (as of v3.5.0)

The version line as it read before the rewrite:

**Source version:** v3.5.0 (Nebula runs Qwen3.5-2B under Apache-2.0 and answers from an Orion handbook; Vantage joins the network page and the Attack Map; a User Guide desktop icon; the release tag on every UI; includes v3.0.1 through v3.2.0). **Latest ISO:** [v3.5.0](https://github.com/jarocki/orion/releases/tag/v3.5.0) — CI-built and gated from the tag, signed by the owner (2026-12-14), not yet booted on hardware; previous: [v3.2.0](https://github.com/jarocki/orion/releases/tag/v3.2.0) (2026-12-05, also not booted on hardware), [v3.1.6](https://github.com/jarocki/orion/releases/tag/v3.1.6) (2026-11-19, also not booted on hardware), [v3.1.5](https://github.com/jarocki/orion/releases/tag/v3.1.5) (2026-11-15, also not booted on hardware), [v3.1.4](https://github.com/jarocki/orion/releases/tag/v3.1.4) (2026-11-06, booted on an HP Pavilion 2026-11-06), [v3.1.3](https://github.com/jarocki/orion/releases/tag/v3.1.3) (2026-11-05, also not booted on hardware), [v3.1.2](https://github.com/jarocki/orion/releases/tag/v3.1.2) (2026-10-31, also not booted on hardware), [v3.1.0](https://github.com/jarocki/orion/releases/tag/v3.1.0) (booted on an HP Pavilion 2026-10-26) and [v3.0.0](https://github.com/jarocki/orion/releases/tag/v3.0.0).

**Base:** Debian 13 "trixie" live (kernel 6.12, Python 3.13, XFCE 4.20) | **Runtime:** Qwen3.5-2B (Apache-2.0)

**Previous line:** v2.1.0-bullseye-rain (final Debian 11 build, kept as a known-good fallback)

v3.5.0 gives Nebula a model you may use at work and the knowledge to answer
questions about Orion-X. Qwen3.5-2B (Apache-2.0) replaces Qwen2.5-3B, whose
licence allowed research and evaluation only, and Nebula answers from an Orion
handbook built from this guide; on the reference deck the first word comes in
about 14 s instead of 31 s. The network page becomes **Vantage** (Network
Terrain & Activity Explorer), with the Attack Map inside it, and the User Guide
has its own desktop icon.

v3.2.0 makes the Cockpit the place to manage the deck. Its **Orion Tools** tab
installs and removes the optional tools in place, with a live progress bar and
an uninstall that removes only what the install added (`orionx-optional`, one
manager for all of them); the Workbench mirrors that state read-only. The
**Settings** drawer gains an **Engine** group: auto-healing consent per action
class and Nebula warm-up. LIVE shows where things are heading: the deck
verdict (NOMINAL, BUSY, WATCH, DEGRADED, UNDER ATTACK), a TASKS strip while
something runs, resource alarms with amber and red marks that R.A.I.N. also
speaks, and the 15-minute change in threat pressure and attack sources.
Every tool on Orion Tools now shows its status and the switches that apply to
it; Suricata and Zeek get Start/Stop beside the tier, and they run on any
connected interface rather than waiting for traffic. `nebula stop` frees the
model's memory, and two header buttons open the Attack Map and the Workbench
from every tab.
Ollama moves to 0.40.17 with the model store kept read-only. Refused bus
events are now counted, and critical Zeek notices from an attacker can propose
a block. The QEMU job's in-guest checks had delivered no result for weeks;
they run again as gates and now check the desktop session too. See the
[changelog](../CHANGELOG.md) for the full list.

| LIVE at Tier 2, after an optional tool installed | Orion Tools: sensors, services, optional tools |
|---|---|
| [![Orion Cockpit LIVE tab at Tier 2](images/cockpit-live.png)](images/cockpit-live.png) | [![Orion Tools tab with sensor and service switches](images/cockpit-tools.png)](images/cockpit-tools.png) |

*The v3.2.0 release-branch image in QEMU (2026-11-28): real events, no demo feed. More in the [User Guide](User_Guide.md#orion-cockpit).*

Earlier, v3.1.0 gave every Cockpit tab the LIVE look and the status strip, filled out the
Network tab (interfaces, protocol traffic, NetworkManager WireGuard VPNs,
bounded capture with a path into Wireshark), fixed the Workbench and Cockpit
icons, and stopped `orionx-logquery` waiting silently on a terminal. It also
carried the v3.0.2 security-review fixes in [PR #100](https://github.com/jarocki/orion/pull/100)
and [PR #101](https://github.com/jarocki/orion/pull/101), which moved event
publication behind a root-owned local socket broker and added RFC 5848 signed
logging. See the [review](SECURITY_REVIEW_2026-10-24.md) and
[changelog](../CHANGELOG.md) for scope, trust limits, and verification status.
The videos below show the v3.0.0 image, not later releases; the screenshots in the [User Guide](User_Guide.md) are of v3.2.0.

[![Watch the Orion-X 3.0 release trailer](media/orionx-trailer-v3.0.0-poster.png)](media/orionx-trailer-v3.0.0.mp4)

**[Watch the v3.0.0 release trailer (3 min, 720p)](media/orionx-trailer-v3.0.0.mp4)** ·
**[Captions](media/orionx-trailer-v3.0.0.vtt)** ·
**[Transcript](media/orionx-trailer-v3.0.0-transcript.md)** — the 1080p master is
attached to the release. Every boot, wizard and desktop frame is the v3.0.0 ISO booting in
QEMU; every application frame is the ISO's own userspace running (`tools/guided-demo/cinematic/`,
DEC-PHASE12-062…064, -140). The Cockpit's LIVE tab runs its built-in demo feed plus real events
published during the capture; the alert you hear spoken is the deck's own voice. Narration is
synthesised offline; the score is procedural.

[![Watch the Orion-X guided walkthrough](media/orionx-guided-demo-v3.0.0-poster.png)](media/orionx-guided-demo-v3.0.0.mp4)

**[Watch or download the guided walkthrough (about 3 min, 720p)](media/orionx-guided-demo-v3.0.0.mp4)** ·
**[Captions](media/orionx-guided-demo-v3.0.0.vtt)** ·
**[Read the transcript](media/orionx-guided-demo-v3.0.0-transcript.md)**

Both videos are cut from the same footage of the v3.0.0 ISO by one pipeline
(`tools/guided-demo/cinematic/`): the boot, first-boot wizard and desktop are the ISO
booting in QEMU; every application frame is the ISO's own userspace running. The
Cockpit's LIVE tab shows its built-in demo feed plus real events published during the
capture, and the narration is synthesised offline. The earlier beta walkthrough
(`docs/media/orionx-guided-demo-v2.2.0-beta.*`) is kept as history.


## Phase 11 Status

16 slices landed on develop (2026-07-19 arc). This table is a **historical
record of the Bullseye line** — it says what each slice set out to do, not what
the current Trixie image contains. Where the two differ (radare2 and Iosevka in
particular), "What's on the ISO" above is authoritative.

| Slice | What |
|---|---|
| W11-1 | Nebula Qwen2.5-3B model swap (−2.5 GB) |
| W11-2 | Debloat (14 packages removed) + bootloader single-authority generator |
| W11-2b | SC2001 shellcheck hotfix |
| W11-2c | CI content-presence 4-failure hotfix |
| W11-2d | CI structural rewrite (16f) |
| W11-2e | Qwen SHA256 pin (closes #67) |
| W11-2f | XFCE screen lock disable (closes #76) |
| W11-9a | Plymouth + GRUB + isolinux + LightDM boot chain branding |
| W11-9a2 | GRUB theme activation in generator (closes #74) |
| W11-9b | Desktop branding (GTK/icons/fonts) + R6 root-cause fix (DEC-PHASE11-014) |
| W11-3 | RE toolkit Layer A (radare2, ssdeep, md5deep, pefile, capa) |
| W11-4 | YARA rulesets skeleton + orionx-freshen-yara |
| W11-5 | matrix-commander pip venv + comms skeleton |
| W11-6 | Suricata IDS Layer A (lazy-start + orionx-freshen-suricata) |
| W11-7 | ClamAV dropped from base ISO to optional installer |
| W11-8 | Optional installer framework (shared lib + 6 stubs) |
| W11-11 | `orionx-diag` in-ISO diagnostic tool (current: 46 assertions — see `docs/orionx-diag.md`) |
| W11-12 | `orionx-imager` host-side USB writer (GUI + CLI, macOS/Linux) |

**Phase 12 (Trixie line, v2.2.0-beta):** base flip to Debian 13, Orion Cockpit,
Orion menu, R.A.I.N., go-roast, nucleotide, Pivotglass, User Guide rewrite,
image trim 6.63 GB → 3.09 GB (DEC-PHASE12-001 … -017).
**v2.2.0-rc5:** the Orion Workbench (then called the investigation surface: CyberChef, attack map, GODSEYE globe),
DJ Deck, R.A.I.N. spoken narration, `orionx-logquery`, Cockpit drill-down and
APPROVE, Zeek ingest; root-cause fixes to mesh self-heal, Nebula start-up
timeout, boot graphics, Suricata capture, AppArmor and nebula-mcp
(DEC-PHASE12-018 … -046).

Later release candidates (rc6 – rc9) folded the Control Center into the
Cockpit's tabs, renamed the investigation surface to the Orion Workbench, and
fixed what the reference-deck boots found; CHANGELOG.md has the detail.

**Next:** move the language model out of the ISO into its own release asset so
the ISO itself fits GitHub's 2 GB single-asset limit (~1.2 GB projected);
imager-created persistence partition.

**ISO size:** 3.09 GB (v2.2.0-beta), 3.13 GB (rc5 – rc9 builds); target <2 GB
without the bundled model.
