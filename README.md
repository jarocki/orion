# Orion-X Phoenix Edition — Cyberdeck for the Good Guys

**Source version:** v3.5.0 (Nebula runs Qwen3.5-2B under Apache-2.0 and answers from an Orion handbook; Vantage joins the network page and the Attack Map; a User Guide desktop icon; the release tag on every UI; includes v3.0.1 through v3.2.0). **Latest ISO:** [v3.5.0](https://github.com/jarocki/orion/releases/tag/v3.5.0) — CI-built and gated from the tag, signed by the owner (2026-12-14), not yet booted on hardware; previous: [v3.2.0](https://github.com/jarocki/orion/releases/tag/v3.2.0) (2026-12-05, also not booted on hardware), [v3.1.6](https://github.com/jarocki/orion/releases/tag/v3.1.6) (2026-11-19, also not booted on hardware), [v3.1.5](https://github.com/jarocki/orion/releases/tag/v3.1.5) (2026-11-15, also not booted on hardware), [v3.1.4](https://github.com/jarocki/orion/releases/tag/v3.1.4) (2026-11-06, booted on an HP Pavilion 2026-11-06), [v3.1.3](https://github.com/jarocki/orion/releases/tag/v3.1.3) (2026-11-05, also not booted on hardware), [v3.1.2](https://github.com/jarocki/orion/releases/tag/v3.1.2) (2026-10-31, also not booted on hardware), [v3.1.0](https://github.com/jarocki/orion/releases/tag/v3.1.0) (booted on an HP Pavilion 2026-10-26) and [v3.0.0](https://github.com/jarocki/orion/releases/tag/v3.0.0).
**Base:** Debian 13 "trixie" live (kernel 6.12, Python 3.13, XFCE 4.20) | **Runtime:** Qwen3.5-2B (Apache-2.0)
**Previous line:** v2.1.0-bullseye-rain (final Debian 11 build, kept as a known-good fallback)

**In plain words:** Orion-X is a complete Linux system that you copy onto a USB
stick and start a computer from. It does not install anything on that computer
and leaves no files behind when you unplug it. It comes with the tools an
incident responder uses to look at a possibly compromised machine or network —
packet capture, memory and disk forensics, malware triage — plus a private AI
assistant that runs on the stick itself, encrypted team chat, and an alerting
"cockpit" that lets you hear and see suspicious activity. It works with no
internet connection at all.

In the project's own words: a **live, USB-bootable cyberdeck** for incident
responders working in contested network infrastructure — a locked-down,
forensic-first Linux environment with an AI copilot, mesh-encrypted team comms,
and a curated malware-analysis toolkit, with **Shields Up** posture levels
that raise active defenses as the situation demands.

Mission verbs: **monitor** / **detect** / **defend** / **triage** / **timeline**.

> **Tested hardware.** Orion-X v3.0.0 has been boot-tested on the Lenovo reference
> laptop (Intel Bay Trail, UEFI; 2026-10-18); v3.1.0 and v3.1.4 on an HP
> Pavilion (8 GB; 2026-10-26 and 2026-11-06); v3.1.5 to v3.5.0 in QEMU only
> (BIOS + UEFI). Other machines are untested, so
> please report anything confusing or broken via the
> [issue tracker](https://github.com/jarocki/orion/issues/new/choose). What it
> does **not** do: boot Apple-silicon Macs (x86-64 only), keep your changes
> between reboots unless you set up persistence, or update itself. See
> [Known issues](#known-issues).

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
[changelog](CHANGELOG.md) for the full list.

| LIVE at Tier 2, after an optional tool installed | Orion Tools: sensors, services, optional tools |
|---|---|
| [![Orion Cockpit LIVE tab at Tier 2](docs/images/cockpit-live.png)](docs/images/cockpit-live.png) | [![Orion Tools tab with sensor and service switches](docs/images/cockpit-tools.png)](docs/images/cockpit-tools.png) |

*The v3.2.0 release-branch image in QEMU (2026-11-28): real events, no demo feed. More in the [User Guide](docs/User_Guide.md#orion-cockpit).*

Earlier, v3.1.0 gave every Cockpit tab the LIVE look and the status strip, filled out the
Network tab (interfaces, protocol traffic, NetworkManager WireGuard VPNs,
bounded capture with a path into Wireshark), fixed the Workbench and Cockpit
icons, and stopped `orionx-logquery` waiting silently on a terminal. It also
carried the v3.0.2 security-review fixes in [PR #100](https://github.com/jarocki/orion/pull/100)
and [PR #101](https://github.com/jarocki/orion/pull/101), which moved event
publication behind a root-owned local socket broker and added RFC 5848 signed
logging. See the [review](docs/SECURITY_REVIEW_2026-10-24.md) and
[changelog](CHANGELOG.md) for scope, trust limits, and verification status.
The videos below show the v3.0.0 image, not later releases; the screenshots in the [User Guide](docs/User_Guide.md) are of v3.2.0.

[![Watch the Orion-X 3.0 release trailer](docs/media/orionx-trailer-v3.0.0-poster.png)](docs/media/orionx-trailer-v3.0.0.mp4)

**[Watch the v3.0.0 release trailer (3 min, 720p)](docs/media/orionx-trailer-v3.0.0.mp4)** ·
**[Captions](docs/media/orionx-trailer-v3.0.0.vtt)** ·
**[Transcript](docs/media/orionx-trailer-v3.0.0-transcript.md)** — the 1080p master is
attached to the release. Every boot, wizard and desktop frame is the v3.0.0 ISO booting in
QEMU; every application frame is the ISO's own userspace running (`tools/guided-demo/cinematic/`,
DEC-PHASE12-062…064, -140). The Cockpit's LIVE tab runs its built-in demo feed plus real events
published during the capture; the alert you hear spoken is the deck's own voice. Narration is
synthesised offline; the score is procedural.

[![Watch the Orion-X guided walkthrough](docs/media/orionx-guided-demo-v3.0.0-poster.png)](docs/media/orionx-guided-demo-v3.0.0.mp4)

**[Watch or download the guided walkthrough (about 3 min, 720p)](docs/media/orionx-guided-demo-v3.0.0.mp4)** ·
**[Captions](docs/media/orionx-guided-demo-v3.0.0.vtt)** ·
**[Read the transcript](docs/media/orionx-guided-demo-v3.0.0-transcript.md)**

Both videos are cut from the same footage of the v3.0.0 ISO by one pipeline
(`tools/guided-demo/cinematic/`): the boot, first-boot wizard and desktop are the ISO
booting in QEMU; every application frame is the ISO's own userspace running. The
Cockpit's LIVE tab shows its built-in demo feed plus real events published during the
capture, and the narration is synthesised offline. The earlier beta walkthrough
(`docs/media/orionx-guided-demo-v2.2.0-beta.*`) is kept as history.

---

## What's on the ISO

### Detection and Triage

- **YARA** — malware pattern matching; freshen rulesets via `sudo orionx-freshen-yara`
- **Port-scan detection** — `orionx-scanwatch` reads the firewall's own drop
  log and raises a Cockpit event (and an audible R.A.I.N. cue) when one host
  sweeps many ports. Runs by default, needs no rules and no network, and sends
  no packets, so it works at Tier 0. A wider second window also
  catches timing-evasive scans such as `nmap -T2`.
- **Suricata IDS** — network IDS with a curated ET-Open ruleset on the image
  (about 3,200 signatures, sized for a 2 GB deck). It is **off at Tier 0**:
  threat-posture Tier 1 or 2 starts it, as does **Start** on its tile in
  Cockpit → Orion Tools → Sensors. The full ET-Open feed is an opt-in
  (`sudo orionx-freshen-suricata`, needs a network and more RAM). Port-scan
  coverage at Tier 0 comes from `orionx-scanwatch` above.
- **capa** — capability detection for binaries (`/opt/orionx/venv/re/`)
- **ssdeep**, **hashdeep** (provides `md5deep`/`sha1deep`), **python3-pefile** —
  fuzzy hashing, recursive hashing, and PE parsing
- **volatility3** — memory forensics
- **Wireshark / tshark / tcpdump** — network capture and analysis
- **binwalk**, **strings** — carving and pattern extraction

**Not shipped on the Debian 13 image:** `radare2`, `bulk_extractor` and
`nikto` have no candidate package in Debian 13 and are not installed by any
other route. Earlier release text listed them; that text was wrong. Ghidra is
the supported reverse-engineering option and installs post-boot via
`sudo orionx-optional install ghidra`.

### AI Copilot — Nebula Runtime

- **Ollama 0.40.17** serving **Qwen3.5-2B Q4_K_M** locally (1.4 GB; on the
  reference deck's CPU the first word comes in ~14 s against 31 s for the
  Qwen2.5-3B it replaces, DEC-PHASE13-212). Apache-2.0 (see
  [License and Attribution](#license-and-attribution))
- **Integrity check** — the model blob ollama loads is SHA-256-verified at every
  boot by `nebula-integrity-check.service`; on mismatch the runtime is not started
  (DEC-PHASE10-009, DEC-PHASE12-016)
- **Listens on 127.0.0.1 only; AppArmor-confined** — `/usr/local/bin/ollama`
  runs under an AppArmor profile that limits what it can read and write
  (DEC-PHASE10-011), and `nebula-runtime.service` pins it to loopback at the
  kernel (`IPAddressDeny=any` + `IPAddressAllow=localhost`): the model never
  needs the internet and nothing on the deck sends your prompts anywhere
- **12 local MCP tools** — pcap/artifact analysis, OAST decoding,
  nuclei-template lookup, service status

### Team Comms (Mesh)

- **Matrix homeserver** (Synapse; installed over the network by `setup-matrix.sh`), reachable over the WireGuard mesh
- **matrix-commander** — CLI Matrix client at `/opt/orionx/venv/comms/`
- **Element desktop** — available via optional installer (see below)

### Optional Tools (installed after boot, over the network)

Tools too large or freshness-sensitive for the base ISO install after boot.
One manager handles all of them, from the Cockpit's **Orion Tools** tab or a
terminal:

```bash
orionx-optional status                 # every tool by group: installed, active, health
sudo orionx-optional install clamav    # needs network to the tool's download source
sudo orionx-optional uninstall clamav  # removes what that install added, nothing else
```

| Group | Tools (id) |
|---|---|
| Network & hunting | Zeek (`zeek`, also in the image; this is its recovery path), GeoIP labels for the attack map (`geoip`), DuckDB for `orionx-logquery` (`duckdb`) |
| Malware analysis | ClamAV (`clamav`), FLOSS (`floss`), TrID (`trid`), Ghidra with OpenJDK 21 (`ghidra`) |
| Team comms | Element desktop (`element`) |
| Deck: voice & peripherals | Piper natural voice for R.A.I.N. (`piper-voice`), Bluetooth (`bluetooth`, works offline from a cache on the ISO) |

Each install checks the tool works and records exactly what it added in
`/var/lib/orionx/optional/<id>.json`; uninstall removes only that, and refuses
if apt would take anything else with it. A download whose SHA-256 pin or
signing key does not match is refused and reported as critical. Every install
and uninstall is announced on the event bus. See the
[User Guide, §15](docs/User_Guide.md#15-optional-installers).

### Detection, Autonomy and Confinement

- **Threat posture is enforced, not just displayed** — `orionx-postured` applies
  the tier you select. Tier 0 starts nothing; Tier 1 starts Suricata and Zeek
  on every connected interface and publishes alerts with MITRE ATT&CK
  technique IDs; Tier 2 adds local-only decoys and canary files. Orion Tools
  can start or stop either sensor by hand until the tier is next changed. If a tier implies IDS coverage but Suricata has no
  threat rules, the deck says so loudly rather than watching nothing in silence.
- **Auto-healing** — `orionx-heald` executes the action classes you pre-approve
  in the Cockpit's **Settings → Engine** group (or `orionx-heal autonomy`), with a real undo for each, rollback timers, and a
  hash-chained audit ledger (`orionx-heal verify`). It fails closed: with no
  autonomy file it does nothing. It will not block your own address, loopback or
  the mesh.
- **Confined AI tooling** — the MCP tool server runs as its own user under
  AppArmor with no outbound network at all, so the local model can use forensic
  tools without those tools gaining a network path.

### Diagnostic Tool

- **`orionx-diag`** — 46-assertion self-check across 10 categories (identity,
  version-manifest, packages, files, systemd, python, nebula, branding, freshen,
  optional). Run it as `sudo orionx-diag`.
- `sudo orionx-diag --json` for machine-readable output
- `sudo orionx-diag --category <name>` for targeted probes
- See `docs/orionx-diag.md` for full reference.
- The v2.2.0-beta image lacked the tool (a build-staging bug, DEC-PHASE12-021).

### Cyberdeck Visual Identity

- **Plymouth**: Phoenix splash on boot (`orionx-phoenix` theme)
- **GRUB / isolinux**: plain, readable text menus (the graphical GRUB theme was retired after failing on hardware — DEC-PHASE11-044; the boot identity is the Plymouth splash)
- **Orion Cockpit**: live Cairo dashboard on the R.A.I.N. event bus, plus tabs for network, mesh, comms, awareness, Orion Tools and Nebula AI and a Settings drawer (`orionx-cockpit`; desktop icon and panel launcher); every Orion-X tool lives under the **Orion** application menu
- **LightDM greeter**: Orion-X-Greeter with Phoenix backdrop
- **XFCE GTK theme**: `Orion-X-Cyberdeck` (Adwaita-dark fork with Phoenix red-orange `#FF5722` accent)
- **Icons**: `Orion-X-Icons` (Papirus-Dark inheritance + 6 custom SVG icons)
- **Fonts**: **Hack** (MIT/Expat + Bitstream Vera) is the deck's monospace face (terminals, Cockpit); DejaVu Sans Mono also ships as a Debian dependency. No JetBrains fonts, per DEC-PHASE11-013. Iosevka is *not* shipped: no `fonts-iosevka` candidate exists in Debian 13 (#85)
- **MOTD** with ASCII wordmark on terminal login

---

## Quick Start

### 1. Get the ISO

**Latest ISO, v3.5.0 (2.66 GB):** GitHub caps release assets
at 2 GB per file, and every Debian 13 build so far has been 2.6 to 3.2 GB, so
the ISO is published as signed `.part-*` files (64 MiB each: forty for v3.5.0, forty-eight for v3.2.0 and v3.1.4 to v3.1.6; releases before v3.1.4 used 190 MiB parts) plus `SHA256SUMS`/`SHA512SUMS`
and `REASSEMBLE.txt` on the
[release page](https://github.com/jarocki/orion/releases/tag/v3.5.0).
Download all of them into one directory, then:

```bash
cat orionx-phoenix-edition-v3.5.0.iso.part-* > orionx-phoenix-edition-v3.5.0.iso
shasum -a 256 -c SHA256SUMS      # Linux: sha256sum -c SHA256SUMS
```

The v3.5.0 ISO hashes to `1e5ec3ca4a0d8b7faa915d5ca0874d02e6072e1d847715cdd3773fc13f7be062` (2,659,762,176 bytes).

**Verify the signature before you boot it.** Every release is signed with:

```
4CB08BD1D0B3281613DD15DB1DCCDF47FEEDEEEF   John Jarocki <john@jarocki.org>
```

```bash
gpg --recv-keys 4CB08BD1D0B3281613DD15DB1DCCDF47FEEDEEEF     # or import from a source you already trust
gpg --verify SHA256SUMS.asc SHA256SUMS
shasum -a 256 -c SHA256SUMS                  # Linux: sha256sum -c SHA256SUMS
```

Check that fingerprint against a source other than this page. A checksum on the
same page as the download proves only that the file matches what the page says.

The reassembled ISO must match its line in the signed `SHA256SUMS` (for v3.5.0,
the hash above). A single `.part-*` file is not bootable
on its own.

You need a **USB stick of 8 GB or more** (everything on it will be erased) and an
**x86-64 PC or laptop** that can boot from USB with **Secure Boot turned off**
(see [Before you boot](#2-boot-the-target-machine-from-usb)).

**Option A — Host imager tool (macOS / Linux; recommended):**

The imager is a small Python program in this repository (no installation):
clone or download the repo, then run it from a terminal. It downloads the
release — split `.part-*` releases are reassembled and verified automatically —
checks the SHA-256, refuses to write to your internal disk, and writes the stick.

```bash
git clone https://github.com/jarocki/orion.git && cd orion

# GUI
scripts/orionx-imager/orionx-imager

# CLI
scripts/orionx-imager/orionx-imager-cli.sh --list-devices
scripts/orionx-imager/orionx-imager-cli.sh --iso-release v3.0.0 --target /dev/disk4 --dry-run
scripts/orionx-imager/orionx-imager-cli.sh --iso-release v3.0.0 --target /dev/disk4

# Keep changes between boots: add a persistence volume on the rest of the stick
# (macOS needs `brew install e2fsprogs` once)
scripts/orionx-imager/orionx-imager-cli.sh --iso-release latest --target /dev/disk4 --persistence
```

`--iso-release latest` means the latest *stable* release (GitHub's rule), so
it skips pre-releases such as the v2.2.0-beta; add `--allow-prerelease` to
include them. Full reference:
[docs/orionx-imager.md](docs/orionx-imager.md). **Windows:** the imager does
not run on Windows yet — reassemble the parts with `copy /b` (see
`REASSEMBLE.txt`), check the hash with `Get-FileHash`, and write the ISO with
[Rufus](https://rufus.ie) in "DD image" mode.

**Option B — Manual dd (macOS / Linux):**

```bash
# macOS — find the stick's disk number with `diskutil list` (NOT disk0, that is your Mac)
diskutil list
diskutil unmountDisk /dev/disk4
sudo dd if=orionx-phoenix-edition-v3.0.0.iso of=/dev/rdisk4 bs=4m status=progress
diskutil eject /dev/disk4

# Linux — find the stick with `lsblk` (NOT sda/nvme0n1 if that is your system disk)
lsblk
sudo dd if=orionx-phoenix-edition-v3.0.0.iso of=/dev/sdX bs=4M status=progress conv=fsync
```

### 2. Boot the target machine from USB

**Before you boot:** in the machine's firmware settings, turn **Secure Boot
off** (the bootloader is unsigned) and allow booting from USB. On a
Windows laptop with BitLocker, have the recovery key at hand before you change
firmware settings — Windows may ask for it afterwards. Nothing on the internal
disk is touched by booting Orion-X unless you mount or image it yourself.

- Boot-menu key varies by maker: usually F12, F10, F9, Esc or Del at power-on
- The boot menu shows for **5 seconds**, then starts "Orion-X Live (persistence
  if set up)"; it also offers encrypted-persistence and amnesic entries
  (User Guide §3)
- **First boot:** a short text wizard runs on the console **before** the desktop
  and asks for a hostname (default `orionx-node`), the account name (default
  `orionx-operator`) and an optional password (blank keeps the default
  password, `live`), and Wi-Fi only if no wired network is found. Each question
  times out to its default after 30 s, so an unattended boot still completes
  (or pick **Orion-X Live (no questions)** in the boot menu).
- Then the desktop opens **automatically logged in** as that account. If you
  set a password in the wizard, `sudo` asks for it except for a short list of
  Orion-X commands (mesh, capture, self-check, rule refreshes, auto-healing
  approvals; `orionx-mesh` and the rule refreshes add `sudo` themselves when
  typed at a terminal); if you left it blank, `sudo` asks for no password, which means
  anything running as the operator can become root (see the User Guide, §3
  *The Live Account and Administrator Rights*). If you log out, the login
  screen asks for the password you set, or `live`.

### 3. Verify the boot

```bash
# Full self-check (run on the booted live system; without sudo the
# systemd checks are skipped)
sudo orionx-diag

# Targeted check
sudo orionx-diag --category identity
sudo orionx-diag --category nebula
```

Expected: all identity, manifest, packages, files, and systemd categories PASS.
For the v3.5.0 ISO, `grep ISO_VERSION= /etc/orionx-version` prints
`ISO_VERSION=v3.5.0`; every release prints its own tag.
See `docs/orionx-diag.md` for interpreting results.

---

## Development

```bash
make lint              # ShellCheck over scripts/ and tests/, ruff, Python syntax check
make test-unit         # every bash suite plus pytest; includes the decision-log check
make iso-build         # Full ISO build (runs test-unit first; wraps itself in Docker on macOS)
make docker-build      # Build the Debian Trixie container for ISO builds
# macOS: scripts/build-iso.sh delegates to debian:trixie-slim automatically;
# set ORIONX_VERSION=<tag> explicitly (git-describe resolves to the last tag).
make test-qemu-boot    # UEFI + BIOS QEMU boot smoke tests
```

CI pipelines: `.github/workflows/{lint,qemu-test,e2e-test,release}.yml`.

Contributor guide: [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md).

---

## Documentation

- [User Guide](docs/User_Guide.md) — Comprehensive operator manual
- [orionx-diag](docs/orionx-diag.md) — Diagnostic tool reference
- [orionx-imager](docs/orionx-imager.md) — Host-side USB writer reference
- [QEMU boot test](docs/qemu-boot-test.md) — Boot harness and the CI gates (in-guest checks, limits)
- [Release Process](docs/release-process.md) — rc-cut and hotfix cadence
- [Development Checklist](docs/DEVELOPMENT_CHECKLIST.md) — Contributor pre-commit gates
- [Architecture Decisions](MASTER_PLAN.md) — from Phase 12 on, the inline `@decision` blocks in the source are the authority and MASTER_PLAN.md's Decision Log is generated from them (`make decision-log`, DEC-PHASE13-045)

---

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

---

## Known issues

Open for v3.5.0 (each links to its tracking issue):

- **Waiting on a hardware boot:** narration latency on the reference deck
  ([#96](https://github.com/jarocki/orion/issues/96)), why an `apt install` on
  the live system disturbed other packages
  ([#121](https://github.com/jarocki/orion/issues/121)), and the v3.1.5 deck
  checks ([#188](https://github.com/jarocki/orion/issues/188)). Run
  `sudo /opt/orionx/optional/deck-check.sh` on the deck and attach its tarball;
  it collects the evidence for all three.
- **Idle RAM is about 1.1 GB** in the 2 GiB test VM once the desktop has
  finished starting; the budget is 1.25 GiB, and
  [#218](https://github.com/jarocki/orion/issues/218) tracks bringing it back
  under 1 GiB. On a 2 GB deck with no swap, loading the Nebula model (about
  1.5 GB since v3.5.0) next to the desktop leaves little room.
- **Passwordless administrator rights until a password is set**
  ([#203](https://github.com/jarocki/orion/issues/203)): a boot on which the
  wizard sets no password (left blank, or the no-questions entry) keeps
  live-config's password-free `sudo` and polkit; the wizard's summary says
  so. Setting a password restricts both (DEC-PHASE13-123).

Missing in v3.5.0, each planned for v3.6.0 (the User Guide's
[Known limitations in v3.5.0](docs/User_Guide.md#known-limitations-in-v350)
says more):

- **No screenshot tool** on the image; Print Screen does nothing
  ([#236](https://github.com/jarocki/orion/issues/236)).
- **No lock screen**, even when the wizard set a password
  ([#229](https://github.com/jarocki/orion/issues/229)).
- **No light theme** for bright environments
  ([#237](https://github.com/jarocki/orion/issues/237)).
- **Persistence is set up by hand**: a partition labelled `persistence` with
  a `persistence.conf`, made with `fdisk` and `mkfs` (User Guide §3). Since
  v3.2.0 a persistence image file is not searched for
  ([#223](https://github.com/jarocki/orion/issues/223)); one-step persistence
  from the Cockpit is [#225](https://github.com/jarocki/orion/issues/225).
- **No off-deck evidence archive** yet
  ([#238](https://github.com/jarocki/orion/issues/238)).
- **The Cockpit's text size is fixed**
  ([#230](https://github.com/jarocki/orion/issues/230)).

The hardware findings from the HP Pavilion boot of v3.1.0 (#119–#128) are
fixed in v3.1.1 and v3.1.5.

- **SSH is installed but not started at boot**
  ([#98](https://github.com/jarocki/orion/issues/98)). The old "SSH admin
  one-shot" credential was removed: it targeted an account SSH refuses. Start
  sshd deliberately with `sudo systemctl start ssh`; the firewall accepts port
  22 only over the mesh (`wg0`), key login only, for `orionx-operator`.
- **LAN mesh discovery is candidate-only without a team PSK.** A well-formed
  beacon is validated and held for five minutes, but is not added as a peer
  until the operator runs `sudo orionx-mesh candidates approve <VPN_IP>`.
  Installing the optional team PSK before joining permits automatic discovery;
  a pre-planned peer list remains the deterministic option (User Guide §5).
- **`radare2` and `fonts-iosevka` are not shipped** ([#85](https://github.com/jarocki/orion/issues/85), closed):
  Debian 13 has no candidate package for either. Ghidra installs post-boot via
  `sudo orionx-optional install ghidra`; Hack is the monospace font.
- **Hardware coverage:** boot-tested on two laptops (Lenovo Bay Trail: v3.0.0, 2026-10-18; HP Pavilion: v3.1.0, 2026-10-26, and v3.1.4, 2026-11-06) and in QEMU (BIOS + UEFI). v3.1.5, v3.1.6 and v3.2.0 are QEMU-gated but not yet booted on hardware. Other hardware is untested — reports welcome.
- **Deferred items and their decisions** (Zeek capture unit, TrID
  pins, MAC randomisation, exim4, firmware, mesh auto-peering, daemon user,
  duckdb/GeoIP pinning, the old demo recorder) are listed in the CHANGELOG under
  v3.0.0 "Known issues", each with its owner decision DEC-PHASE13-001 … 012 for
  a later patch line. Two of them are settled in v3.2.0: gomuks is removed
  (DEC-PHASE13-124, #206) and TrID's definitions are shape-checked rather
  than pinned (DEC-PHASE13-059).

---

## License and Attribution

Orion-X Phoenix Edition is distributed under **GPL-3.0**. Third-party components
carry their own licenses — see `manifest.json` for the full inventory.

Bundled model:
- Qwen3.5-2B, Nebula's model, is under the **Apache License, Version 2.0**.
  The licence and a NOTICE naming the shipped file's source and SHA-256 sit
  next to the model (`/opt/orionx/nebula/models/LICENSE`, `NOTICE`) and in
  `/usr/share/doc/orionx/licenses/Qwen3.5-2B/`; the repo copy is
  [docs/licenses/Qwen3.5-2B/](docs/licenses/Qwen3.5-2B/).
  v3.0.0 to v3.2.0 shipped Qwen2.5-3B-Instruct, which is under the Qwen
  Research License (research and evaluation use only, #224); v3.5.0
  replaces it (#247).

Key permissive dependencies:
- Hack font (MIT/Expat + Bitstream Vera, per Debian's fonts-hack copyright)
- ET-Open Suricata rules (BSD-2-Clause)
- YARA rules (licensing split documented in `/opt/orionx/yara/README.md`)

Explicitly **not** shipped: JetBrains software (per DEC-PHASE11-013 — community-developed fonts only).

---

## Support and feedback

- **Report a problem:** https://github.com/jarocki/orion/issues/new/choose
  (the bug-report and feedback templates tell you what to include)
- [docs/SUPPORT.md](docs/SUPPORT.md) — what to try first, what to send us, and
  how to get `orionx-diag` output off a live system that forgets everything
- [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md)
