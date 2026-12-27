# Orion-X Phoenix Edition User Guide

Source version: **<!--orionx:release-->v3.5.0<!--/orionx:release-->** — Debian 13 "trixie", Python 3.13, Linux 6.12. On the deck, the rendered guide shows the exact build from `/etc/orionx-version`. The latest published ISO is v3.5.0 (CI-built and gated from the tag, signed by the owner, 2026-12-14); v3.1.4 is the latest one also booted on hardware (an HP Pavilion, 2026-11-06).

## Table of Contents

1. [Introduction](#1-introduction)
   - [About Orion-X Phoenix Edition](#about-orion-x-phoenix-edition)
   - [Key Features](#key-features)
   - [Use Cases](#use-cases)

2. [Getting Started](#2-getting-started)
   - [System Requirements](#system-requirements)
   - [Creating Bootable Media](#creating-bootable-media)
   - [Verifying the Download and the Boot](#verifying-the-download-and-the-boot)

3. [Booting and Initial Setup](#3-booting-and-initial-setup)
   - [Boot Menu and Boot Chain](#boot-menu-and-boot-chain)
   - [First-Boot Wizard](#first-boot-wizard)
   - [The Live Account and Administrator Rights](#the-live-account-and-administrator-rights)
   - [Persistence Options](#persistence-options)

4. [The Desktop](#4-the-desktop)
   - [Orion Application Menu](#orion-application-menu)
   - [Top Panel Widgets](#top-panel-widgets)
   - [Cockpit tabs and settings (formerly the Control Center)](#cockpit-tabs-and-settings-formerly-the-control-center)
   - [Where the Control Center's controls went](#where-the-control-centers-controls-went)

5. [Networking](#5-networking)
   - [Connecting to Local Networks](#connecting-to-local-networks)
   - [Setting Up WireGuard VPN](#setting-up-wireguard-vpn)
   - [WireGuard P2P Mesh](#wireguard-p2p-mesh)
   - [Firewall and Remote Access](#firewall-and-remote-access)
   - [Network Configuration Verification](#network-configuration-verification)

6. [Secure Communication](#6-secure-communication)
   - [Matrix Setup](#matrix-setup)
   - [Matrix Clients](#matrix-clients)
   - [Communication Best Practices](#communication-best-practices)

7. [Awareness: R.A.I.N. and the Orion Cockpit](#7-awareness-rain-and-the-orion-cockpit)
   - [R.A.I.N.: Real-time Audible Intrusion Notification](#rain-real-time-audible-intrusion-notification)
   - [The Event Bus](#the-event-bus)
   - [Orion Cockpit](#orion-cockpit)
   - [Orion Workbench (analyst toolbox)](#orion-workbench-analyst-toolbox)
   - [GODSEYE (globe)](#godseye-globe)
   - [DJ Deck (optional music)](#dj-deck-optional-music)

8. [Nebula AI](#8-nebula-ai)
   - [What Nebula knows](#what-nebula-knows)
   - [Using Nebula](#using-nebula)
   - [MCP Tools](#mcp-tools)
   - [go-roast: OAST Triage](#go-roast-oast-triage)
   - [Pivotglass: Adversary-Infrastructure Hunting](#pivotglass-adversary-infrastructure-hunting)

9. [Forensic Evidence Collection](#9-forensic-evidence-collection)
   - [Memory Acquisition](#memory-acquisition)
   - [Disk Imaging](#disk-imaging)
   - [Network Traffic Capture](#network-traffic-capture)
   - [Log Collection](#log-collection)
   - [Chain of Custody Documentation](#chain-of-custody-documentation)

10. [Artifact Analysis](#10-artifact-analysis)
    - [Using artifact-analyzer.py](#using-artifact-analyzerpy)
    - [Memory Analysis](#memory-analysis)
    - [Disk Analysis](#disk-analysis)
    - [Network Analysis](#network-analysis)
    - [Log Analysis](#log-analysis)
    - [Detection and Classification Tools](#detection-and-classification-tools)

11. [Timeline Generation](#11-timeline-generation)
    - [Using storyboard-gen.py](#using-storyboard-genpy)
    - [Working with Multiple Log Sources](#working-with-multiple-log-sources)
    - [Visualizing the Timeline](#visualizing-the-timeline)

12. [Data Management](#12-data-management)
    - [Local Storage Options](#local-storage-options)
    - [Uploading to Artifact Vault](#uploading-to-artifact-vault)
    - [Data Security Considerations](#data-security-considerations)

13. [Customization](#13-customization)
    - [Switching Visual Themes](#switching-visual-themes)
    - [Visual Identity](#visual-identity)
    - [Customizing Terminal Environment](#customizing-terminal-environment)
    - [Adding Custom Tools](#adding-custom-tools)

14. [Sample Data](#14-sample-data)
    - [Working with PCAP Samples](#working-with-pcap-samples)
    - [Memory Dump Analysis](#memory-dump-analysis)
    - [Firmware Analysis](#firmware-analysis)
    - [Log File Examples](#log-file-examples)

15. [Optional Installers](#15-optional-installers)

16. [Troubleshooting](#16-troubleshooting)
    - [Boot Issues](#boot-issues)
    - [Network Connectivity](#network-connectivity)
    - [VPN and Mesh Troubleshooting](#vpn-and-mesh-troubleshooting)
    - [Matrix Connection Issues](#matrix-connection-issues)
    - [R.A.I.N. and Nebula Issues](#rain-and-nebula-issues)
    - [Tool Execution Problems](#tool-execution-problems)

17. [Appendices](#17-appendices)
    - [Command Reference](#command-reference)
    - [File Locations](#file-locations)
    - [Keyboard Shortcuts](#keyboard-shortcuts)

## 1. Introduction

### About Orion-X Phoenix Edition

Orion-X Phoenix Edition is a complete Linux system on a USB stick for incident response and digital forensics. You start a computer from the stick instead of from its own disk; Orion-X runs entirely from memory, installs nothing, and leaves no files on that computer. It brings its own tools — network capture, memory and disk forensics, malware triage, encrypted team chat, an on-device AI assistant — and works without any internet connection.

The "Phoenix" name symbolizes the toolkit's ability to help organizations rise from the ashes of security incidents through effective investigation and response. This release is built on Debian 13 "trixie" with Python 3.13 and Linux 6.12. It brings an on-device AI assistant (Nebula), audible intrusion alerts (R.A.I.N.), the Orion Cockpit — a live dashboard whose tabs also hold the network, mesh, comms, awareness, tool and AI views, with a Settings drawer for posture, alerts and what the auto-healing engine may do — and a peer-to-peer WireGuard mesh.

**Known limits.** Orion-X v3.0.0 has been boot-tested on the Lenovo reference laptop (Intel Bay Trail, UEFI — 2026-10-18); v3.1.0 and v3.1.4 on an HP Pavilion (8 GB — 2026-10-26 and 2026-11-06); v3.1.5 to v3.5.0 in QEMU only, not yet on hardware. v3.0.1 and v3.0.2 were never built as ISOs. Other hardware is untested. Please report anything confusing or broken (see [Support](SUPPORT.md)).

- x86-64 PCs only (it does not boot Apple-silicon Macs); Secure Boot must be off.
- Nothing you change survives a reboot unless you set up [persistence](#persistence-options).
- It does not update itself: a new release means writing a new stick.
- `radare2` and `bulk_extractor` are not on the image (no Debian 13 package; issue #85); Ghidra installs after boot from the Cockpit's Orion Tools tab or with `sudo orionx-optional install ghidra` (§15).
- Until you set a password in the first-boot wizard, the operator account has administrator rights without a password prompt. Once you set one, `sudo` asks for it, except for a short list of Orion-X commands. Read [The Live Account and Administrator Rights](#the-live-account-and-administrator-rights) before you analyse anything hostile.
- `/etc/orionx-version` names the exact build. If yours says `ISO_VERSION=v2.2.0-trixie-dev9`, you are running the earlier v2.2.0-beta; CHANGELOG.md lists what changed since.

#### Known limitations in v3.5.0

These are missing or unfinished in this release. Each has an issue, and all are planned for v3.6.0.

- **No screenshot tool.** Nothing on the image takes a screenshot, and the Print Screen key does nothing ([#236](https://github.com/jarocki/orion/issues/236)).
- **No lock screen**, even after the first-boot wizard sets a password. The desktop never locks on idle or suspend, so do not leave a logged-in deck unattended ([#229](https://github.com/jarocki/orion/issues/229)).
- **No light theme.** The desktop, the Cockpit and the Workbench are dark only, which is hard to read in bright light; the theme toggle switches between two dark themes (amber and green) ([#237](https://github.com/jarocki/orion/issues/237)).
- **Persistence is set up by hand.** The persistence partition is created with `fdisk` and `mkfs` ([Persistence Options](#persistence-options)); one-step persistence from the Cockpit is planned ([#225](https://github.com/jarocki/orion/issues/225)).
- **No off-deck evidence archive.** Copy evidence off the deck yourself (§12); a command that sends organised archives off the deck is planned ([#238](https://github.com/jarocki/orion/issues/238)).
- **The Cockpit's text size is fixed.** There is no zoom or text-size control ([#230](https://github.com/jarocki/orion/issues/230)).

#### Words this guide uses

- **ISO / image** — the single file that contains the whole Orion-X system; you copy it onto a USB stick.
- **Live system** — an operating system that runs from removable media and memory instead of being installed.
- **Shields Up** — Orion-X's posture levels. The deck raises its active
  defenses as the situation demands, rather than assuming one fixed stance.
  Most capabilities work with no network connection, and the AI assistant
  never sends your data anywhere regardless of posture (DEC-006). Note we
  deliberately avoid the term *air-gapped*: almost nothing truly is, and
  believing otherwise is how people get caught out.
- **SHA-256 / hash** — a fingerprint of a file. If your copy's fingerprint matches the published one, the file is intact.
- **UEFI / BIOS / Secure Boot** — the computer's firmware and its start-up rules. Secure Boot must be off for Orion-X to start.
- **Deck** — an Orion-X machine (from "cyberdeck"). **Node** — the same thing, seen from the network.
- **Mesh** — several decks joined to each other over encrypted WireGuard links.
- **Event bus** — the file every Orion-X detector writes alerts to; R.A.I.N. and the Cockpit read it.
- **MCP tools** — the fixed set of local commands the Nebula assistant is allowed to run (MCP is the protocol it uses to call them).
- **Persistence** — keeping changes between reboots on an extra partition you add to the stick.
- **Terminal** — the window where you type commands. On the desktop: Applications → Terminal Emulator, or the terminal icon in the top panel.
- **sudo** — prefix that runs one command as the administrator ("root"). It asks for the account's password once the first-boot wizard has set one, except for a short list of Orion-X commands; before that it asks for none (§3, *The Live Account and Administrator Rights*).
- **Service** — a background program managed by `systemctl` (for example `nebula-runtime.service`, which runs the AI assistant).
- **IDS** — intrusion detection system; here, Suricata, which inspects network traffic against rule files.

### Key Features

- **Hardened Linux Environment**: Debian 13 "trixie" base, runs from memory with the stick's read-only image; optional encrypted persistence (§3)
- **R.A.I.N.**: Real-time Audible Intrusion Notification — hear intrusions without watching the screen
- **Orion Cockpit**: One window, designed for your 3 a.m. self — a live dashboard of the event stream, threat pressure, network activity and system status, plus tabs for network, mesh, comms, awareness, Orion Tools (the deck's tools, and optional ones it installs and removes in place) and Nebula AI, and a Settings drawer
- **Nebula AI**: On-device language model (ollama serving Qwen3.5-2B) with tool access through MCP. It answers on 127.0.0.1 only and needs no internet; see §8 for exactly what "local" covers
- **Secure Communication**: Matrix setup (client or homeserver) for encrypted team chat — the Matrix software itself is installed over the network (§6)
- **Private Networking**: WireGuard VPN and a peer-to-peer WireGuard mesh between Orion-X nodes
- **Comprehensive Forensic Tools**: Built-in utilities for memory acquisition, disk imaging, network analysis, detection (suricata, yara, capa) and OAST triage (go-roast)
- **Automated Analysis**: Custom scripts for rapid artifact processing and timeline generation
- **Optional tools**: ClamAV, Ghidra, Zeek, Element, a natural voice and more install after boot from the Cockpit, and uninstall cleanly (§15)
- **Sample Data Library**: Synthetic forensic samples on the image, public samples fetched on demand (§14)
- **Visual Distinction**: A terminal colour toggle (dark/amber and green) to tell operating contexts apart (§13)
- **Documentation**: This guide and reference materials accessible within the environment

### Use Cases

Orion-X Phoenix Edition is ideal for:

- **Security Incident Response**: Investigating suspected compromises or breaches
- **Digital Forensics**: Collecting and analyzing digital evidence
- **Malware Analysis**: Examining suspected malicious code in a controlled environment
- **Security Training**: Teaching incident response and forensic techniques
- **Penetration Testing**: As part of a security assessment toolkit
- **Emergency Response**: Quick deployment for urgent security situations

## 2. Getting Started

### System Requirements

To effectively run Orion-X Phoenix Edition, your system should meet these minimum requirements:

- **CPU**: 64-bit Intel/AMD processor (x86_64). Apple-silicon Macs and other ARM machines cannot boot it.
- **RAM**: 4GB minimum (8GB+ recommended for memory analysis; Nebula AI needs ~2.5 GB free to load its model)
- **Storage**: 8GB+ USB drive for bootable media — everything on it is erased
- **Boot Support**: UEFI or Legacy BIOS, with **Secure Boot disabled** (the bootloader is unsigned; the firmware shows "Invalid signature" or silently skips the stick otherwise)
- **Network**: Wired or wireless network adapter (optional — Orion-X works fully offline)

Before you change firmware settings on a **Windows laptop with BitLocker**, make sure you have the BitLocker recovery key (Microsoft account → Devices → Manage recovery keys): Windows may ask for it on the next Windows start after Secure Boot is toggled. Booting Orion-X does not read or modify the internal disk unless you mount or image it yourself; re-enable Secure Boot afterwards if your organisation requires it.

For intensive operations like memory analysis of large dumps or processing multiple disk images, we recommend:

- **RAM**: 16GB or more
- **CPU**: Multi-core processor
- **Storage**: Additional external storage for saving artifacts

### Creating Bootable Media

Before you can use Orion-X, you need to create bootable media (typically a USB drive). Release images follow the name pattern `orionx-phoenix-edition-<version>.iso`.

#### Downloading a release published in parts

GitHub limits release assets to 2 GB per file, so releases larger than that (every Debian 13 build so far has been 2.6 to 3.2 GB) are published as several `orionx-phoenix-edition-<version>.iso.part-*` files together with `SHA256SUMS` and `REASSEMBLE.txt`. Download every part listed in `SHA256SUMS` into the same directory and join them before writing anything to USB:

```bash
# Linux / macOS
cat orionx-phoenix-edition-<version>.iso.part-* > orionx-phoenix-edition-<version>.iso
sha256sum -c SHA256SUMS        # macOS: shasum -a 256 -c SHA256SUMS
```

```powershell
# Windows (PowerShell)
# list EVERY part from SHA256SUMS, in order (v3.5.0 has forty 64 MiB parts, part-aa … part-bn; v3.2.0 and v3.1.4 to v3.1.6 have forty-eight, part-aa … part-bv; earlier releases about seventeen 190 MiB parts)
cmd /c copy /b orionx-phoenix-edition-<version>.iso.part-aa + orionx-phoenix-edition-<version>.iso.part-ab + orionx-phoenix-edition-<version>.iso.part-ac + orionx-phoenix-edition-<version>.iso.part-ad + orionx-phoenix-edition-<version>.iso.part-ae + orionx-phoenix-edition-<version>.iso.part-af + orionx-phoenix-edition-<version>.iso.part-ag orionx-phoenix-edition-<version>.iso
Get-FileHash orionx-phoenix-edition-<version>.iso -Algorithm SHA256
```

Run these in the folder that holds the downloads (`cd ~/Downloads` first if that is where they are). The parts can be uneven (each is at most the release's part size, 64 MiB for v3.1.4 and 190 MiB before it, and the last one may be much smaller) — that is expected, not a truncated download. Windows Explorer counts in GiB, so it shows the joined file about 7% smaller than the size on the release page; it is the same file.

`SHA256SUMS` lists the whole ISO **and** each part, so a corrupted download can be identified and re-fetched individually: the check prints one `OK` line per file; re-download any file marked `FAILED` and run the check again. If you delete the parts after joining, the part lines report "No such file" — only the `.iso` line matters then. A single `.part-*` file is not bootable.

#### Recommended: orionx-imager

`orionx-imager` is the host-side USB writer for **macOS and Linux** (it does not run on Windows yet — Windows users follow the Rufus steps below). It lives in the repository (`git clone https://github.com/jarocki/orion.git`, then `scripts/orionx-imager/orionx-imager`), needs only Python 3, and downloads the release for you — releases published in parts are reassembled and verified automatically — checks the SHA-256, refuses to write to internal disks, asks for your password inside the app, and shows a byte-accurate progress bar while writing. `--iso-release latest` fetches the newest stable release; name a tag to pin one, for example `--iso-release v3.0.0`. See [orionx-imager.md](orionx-imager.md).

#### Alternative: dd (Linux)

1. Download the Orion-X Phoenix Edition ISO file
2. Open a terminal and identify your USB device:
   ```bash
   lsblk
   ```
3. Create bootable media (replace `/dev/sdX` with your device):
   ```bash
   sudo dd if=/path/to/orionx-phoenix-edition-<version>.iso of=/dev/sdX bs=4M status=progress conv=fsync
   ```

#### Alternative: Rufus or balenaEtcher (Windows)

1. Download every `.part-*` file plus `SHA256SUMS` and reassemble the ISO with `copy /b` as shown above; check the hash with `Get-FileHash` (PowerShell prints it in capital letters — only the letters and digits matter, not their case)
2. Download and install [Rufus](https://rufus.ie) (portable version is fine) or [balenaEtcher](https://www.balena.io/etcher/)
3. Insert your USB drive (8 GB or more; it will be erased)
4. In Rufus: **Device** = your USB stick (check the size matches), **Boot selection** = the reassembled `.iso`, leave **Partition scheme** and the other defaults as Rufus proposes, click **START**
5. When Rufus asks how to write the image, choose **"Write in DD Image mode"** — the "ISO Image mode" option does not boot Orion-X correctly
6. If Windows pops up "You need to format the disk … before you can use it", click **Cancel** — the stick is correct; Windows simply cannot read Linux partitions
7. Wait for READY, close Rufus, and eject the stick from the taskbar before unplugging

#### Alternative: dd (macOS)

1. Download the Orion-X Phoenix Edition ISO file
2. Open Terminal and identify your USB drive:
   ```bash
   diskutil list
   ```
3. Unmount the drive (replace `N` with your disk number):
   ```bash
   diskutil unmountDisk /dev/diskN
   ```
4. Create bootable media:
   ```bash
   sudo dd if=/path/to/orionx-phoenix-edition-<version>.iso of=/dev/rdiskN bs=1m
   ```
5. Eject the drive when complete:
   ```bash
   diskutil eject /dev/diskN
   ```

### Verifying the Download and the Boot

Nothing is installed on the computer — this checks the file you downloaded and the stick you booted.

1. Calculate the SHA-256 hash of the ISO before writing it to USB:
   ```bash
   # Linux
   sha256sum orionx-phoenix-edition-<version>.iso
   ```
   ```bash
   # macOS
   shasum -a 256 orionx-phoenix-edition-<version>.iso
   ```
   ```powershell
   # Windows (PowerShell) — prints the hash in capitals; case does not matter
   Get-FileHash orionx-phoenix-edition-<version>.iso -Algorithm SHA256
   ```

2. Compare the result with the hash on the release page and in `SHA256SUMS` (`orionx-imager` does this for you when it downloads the release). The v3.2.0 ISO hashes to `c6d14bbde1ce719131c47ad474c874c3a33e7800c327647c102190db21f206f4`; v3.1.6 to `37f84f91361f4c34b07bbf64dc9f621bf97e9db719b9e8088cf6897d26fa1532`; v3.1.5 to `caa73ccd21bd47ad0d820eaa3a42a1c8b187cbc6f1f82d56d67bee683f162a85`; v3.1.4 to `456f29326953eddd4cd573f81ab3c1b02dca7b6722a749aa60a114d9d8a3bbd9`; v3.1.3 to `4ee2a9a706395ae8f6a01ddce39f8a2c8c006005d911e4f1fd4ca5ee12095897`; v3.1.2 to `2718be02e596ddd5a5750252af5accc22865552b583dc0a0bd3a79c170b14d5c`; v3.1.0 to `38ca9d833e93e53fc6e9dd1bcab68207e2ce37d31d6d51702b67985f983ad6c5`; v3.0.0 to `c952ca5be03789208e39ef1807c1f09c1c15fb1f82c223272c8c3c2007332386`. Never carry a hash across releases.

3. After booting Orion-X, open a terminal and check the image identity:
   ```bash
   grep ISO_VERSION= /etc/orionx-version
   ```
   The v3.2.0 ISO prints `ISO_VERSION=v3.2.0`; v3.1.6 prints `ISO_VERSION=v3.1.6`; v3.1.5 prints `ISO_VERSION=v3.1.5`; v3.1.4 prints `ISO_VERSION=v3.1.4`; v3.1.3 prints `ISO_VERSION=v3.1.3`; v3.1.2 prints `ISO_VERSION=v3.1.2`; v3.1.0 prints `ISO_VERSION=v3.1.0`; v3.0.0 prints `ISO_VERSION=v3.0.0`. (The patch images print `ISO_VERSION=v3.0.1` and `ISO_VERSION=v3.0.2`.)

4. Run the built-in self-check: `sudo orionx-diag` (without `sudo` the systemd checks are skipped). See [orionx-diag.md](orionx-diag.md).

## 3. Booting and Initial Setup

### Boot Menu and Boot Chain

What you see depends on how your firmware boots the USB drive:

- **UEFI**: a GRUB menu over the Phoenix background.
- **Legacy BIOS**: the themed isolinux menu.

Both menus list the same five entries:

| Entry | What it does |
|---|---|
| **Orion-X Live (persistence if set up)** | The default; boots after a 5 s timeout. Uses an unencrypted persistence volume if the stick has one, otherwise forgets everything at power-off. |
| **Orion-X Live (encrypted persistence)** | Uses a LUKS-encrypted persistence volume and asks for its passphrase during boot. Unencrypted volumes are ignored. |
| **Orion-X Live (amnesic: no persistence)** | Never reads or writes a persistence volume, even if one is plugged in. For a clean session, or when a persistence volume is what stops the deck booting. |
| **Orion-X Live (no questions)** | Like the default, but the first-boot wizard takes every default without asking (`orionx.wizard=0`). |
| **Orion-X Live (failsafe)** | Minimal drivers and no splash, for hardware that will not boot otherwise. |

None of the persistence entries creates a persistence volume; that is a one-time manual step (*Persistence Options*, below). They find a volume by reading partition labels and mount only a partition labelled `persistence`; they never mount the computer's own disks to search for one.

After you choose an entry, the Plymouth **"Orion-X Phoenix"** splash is shown while the kernel and live system start. On the very first boot the splash is followed by the first-boot wizard on the console (next section); when it finishes, the desktop opens **already logged in** as the primary account. On later boots (persistence) the system goes straight to the desktop. The login screen appears only if you log out (there is no screen lock).

![Orion-X boot chain](images/orionx-boot-chain.svg)

*Figure: From power-on to desktop — firmware, boot menu, Plymouth splash, first-boot wizard, login screen.*

To edit kernel parameters for a single boot, press **e** in the GRUB menu (UEFI) or **Tab** in the isolinux menu (BIOS), append the parameters, and boot.

### First-Boot Wizard

Before the desktop appears, Orion-X pauses on the text console (tty1) and shows a full-screen banner: **"the boot has PAUSED — your input is needed."** This is the first-boot wizard, not a crash. It runs whenever its completion marker `/var/lib/orionx/.first-boot-done` is absent — on a plain (amnesic) stick that is **every boot**, because nothing is kept between boots; with persistence set up it runs once. The wizard asks, in order:

1. **Hostname** for this deck — press Enter for the default `orionx-node`
2. **Primary account** — the account name (default `orionx-operator`; if you change it, the live user is renamed, and autologin, `sudo`, polkit and Nebula's access to `~/Analysis` follow the new name) and a password. **Leave the password blank to keep the default password, `live`.** If you set a password, `sudo` asks for it from then on, except for the Orion-X commands listed in the next section; if you leave it blank, `sudo` asks for no password. The summary's `sudo:` line says which applies.
3. **Wi-Fi** — network name (SSID) and password, asked **only** when no wired link is detected
4. **Clock** — three short questions. **Timezone** as `Area/City` (for example `America/Denver`; Enter keeps UTC). **Does this machine also run Windows?** Answer `y` when the laptop dual-boots Windows: its hardware clock then keeps local time, and without this answer the deck reads it as UTC, shows a clock hours off and `apt install` fails with "Release file is not valid yet". The deck re-reads the clock at once and keeps writing it the way Windows expects. **Sync the clock from the internet?** `y` enables `systemd-timesyncd`, which corrects the clock within seconds of a link coming up. It is **off by default** so that the deck never reaches out on its own (§10); turn it on later with `sudo timedatectl set-ntp true`.

While the wizard asks its questions and while its summary is on screen, kernel messages (driver and AppArmor notices) are sent to the twelfth text console instead of the wizard's screen, so they cannot cover a prompt: press **Alt+F12** to read them and **Alt+F1** to return to the wizard. They come back to the visible screen when the wizard ends. Nothing is lost: `journalctl -b` (everything) and `journalctl -k -b` (kernel only) have every line, and the serial console still prints them. Firewall drops are not printed on any console at all; they go to the journal only (*Firewall and Remote Access*, §5). Each question after the first starts on a cleared screen; a warning from the previous question is repeated at the top, and the summary lists every warning. The summary stays on screen until you press **Enter** (or for 30 seconds); then the desktop starts.

If you booted **Orion-X Live (encrypted persistence)** and no encrypted volume was unlocked (none found, a wrong passphrase, or you declined the retry), the wizard's first screen says so in red, above the first question: the session is **amnesic** and nothing will be kept. The warning is repeated in the summary and written to the journal (`journalctl -t orionx-first-boot`). Reboot and pick the encrypted entry again to retry.

Every prompt auto-continues with its default after 30 seconds, and so does the summary, so an unattended boot still completes: about 4 minutes at the banner with a network cable plugged in, about 4½ without one (the Wi-Fi question is added). To skip the questions entirely, pick **"Orion-X Live (no questions)"** in the boot menu (it adds `orionx.wizard=0` to the kernel command line); the wizard then takes every default.

The wizard does **not** create mesh keys or any SSH credential. Mesh keys are made by `sudo orionx-mesh join` (§5), and SSH is off at boot (§5, *Remote access*). Matrix registration is skipped on the image (the Synapse server is not installed until you run `setup-matrix.sh --mode server`, §6).

You can re-run the wizard at any time:

```bash
sudo orionx-wizard
```

### The Live Account and Administrator Rights

Orion-X runs as one account, `orionx-operator` (or the name you gave the wizard), set up at boot by Debian's live-config:

- **Password:** `live`, unless you set another in the wizard.
- **Autologin:** the desktop logs in automatically on every boot. The password is asked only after you log out.
- **Administrator rights:** the account is an administrator (group `sudo`). What `sudo` asks depends on the wizard:
  - **You set a password in the wizard:** `sudo` asks for that password for every command (and then not again in that terminal for 15 minutes, sudo's default), except for the Orion-X commands below, which run without a prompt so that the Cockpit's buttons and the field routine stay one step. Desktop privilege requests (polkit: `pkexec`, installing or removing a tool from the Cockpit's Orion Tools tab, the Nebula warm-up **at boot** switch, `nebula stop` and `nebula start`) ask for the password too, in a dialog; for the Orion Tools installs polkit remembers it for about five minutes. Everyday actions in your own desktop session, such as joining a Wi-Fi network, mounting a USB stick or powering off, follow polkit's defaults and do not ask.
  - **You left the password blank, or booted "Orion-X Live (no questions)":** `sudo` never asks for a password and desktop privilege requests are approved automatically, as live-config sets up every Debian live system. The wizard's summary says `sudo: no password asked`, and the journal records it (`journalctl -t orionx-first-boot`).

The commands that never ask, exactly as you type them:

| Command | What it does |
|---|---|
| `sudo orionx-mesh join`, `leave`, `status`, `peers`, `candidates` (or `candidates list`), `psk status` | Mesh (§5) |
| `sudo orionx-capture start IFACE`, `stop IFACE`, `status`, `list` | Bounded packet capture with the default limits |
| `sudo orionx-diag` (with `--json`, `--verbose`, `--category NAME` if you like) | Self-check of the image |
| `sudo orionx-freshen-intel` (or `--status`), `sudo orionx-freshen-yara`, `sudo orionx-freshen-suricata` | Refresh threat intel, YARA and Suricata rules (network) |
| `sudo orionx-heal status`, `verify`, `pending`, `list`, `log`, `confirm ID`, `deny ID`, `undo ID` | Auto-healing (§4, *Auto-healing consent*) |

Anything else asks for the password, including these Orion-X commands with options the table does not show (`sudo orionx-capture start eth0 --duration 300`, `sudo orionx-capture export eth0`, `sudo orionx-mesh join --config FILE`, `sudo orionx-mesh psk install FILE`, `sudo orionx-mesh candidates approve IP`, `sudo orionx-heal run ...`), and `sudo orionx-optional`, `sudo setup-matrix.sh`, `sudo setup-wireguard.sh`, `sudo run-lynis.sh` (the Cockpit's audit button), the Cockpit's WireGuard import, `sudo orionx-wizard`, `systemctl`, `apt` and every other program. The Cockpit and menu entries that use `sudo` open a terminal, so the prompt appears there. `sudo -l` lists the rules in force. A command that sets a variable in front of the program (`sudo NAME=value orionx-freshen-suricata`) is refused for the listed commands; use `sudo env NAME=value ...`, which asks for the password.

**Four of these commands add `sudo` themselves** (v3.2.0, [#228](https://github.com/jarocki/orion/issues/228)). `orionx-mesh`, `orionx-freshen-intel`, `orionx-freshen-yara` and `orionx-freshen-suricata` need root. Typed at a terminal without `sudo`, each prints one line saying so and runs itself again through `sudo`. An invocation from the table above then asks for nothing; anything else (a mesh `join --config FILE`, for example) gets sudo's usual password prompt, the same as if you had typed `sudo`. Typing `sudo` yourself still works, and this guide keeps it in its examples. Without a terminal (timers, the Cockpit, scripts) they refuse as before, and `ORIONX_NO_AUTO_SUDO=1` turns the re-run off. If the wizard set no password, `sudo` asks for nothing either way.

The wizard writes these rules to `/etc/sudoers.d/zz-orionx-operator` for the account with uid 1000, whatever you named it; live-config's own `/etc/sudoers.d/live` is left in place and the later file overrides it. On a plain (amnesic) stick nothing is kept, so the wizard asks again on every boot and the rules apply only to boots on which you set a password. With persistence, the wizard runs once and the rules stay.

This is deliberate. Orion-X is a single-operator deck: the operator *is* the administrator. But be clear about what it means: **until you set a password, anything that runs as the operator can become root without asking**, and even after, the commands in the table run as root without asking. A malicious document, a browser exploit, or a malware sample you run in `~/Analysis` runs as you, can read everything you can, and once you type your password into a terminal it controls, has the machine, including any internal disk of the machine it is running on. Do not execute untrusted samples on the deck itself; analyse them statically, or detonate them in a separate, disposable machine. Do not hand the deck to a second person while it is unlocked.

![Login screen](images/login_screen.png)

*Figure: the login screen, which appears only after you log out (autologin skips it at boot): enter the account name and its password (`live` unless the wizard set another). From the v3.2.0 development image (CI run 45936482841) in QEMU at 1280×720, 2026-11-27.*

### Persistence Options

Orion-X runs in one of two ways, and the boot menu entry you pick decides which:

- **Amnesic**: the system runs from the read-only image plus RAM. Every change is lost at power-off and nothing is written to the stick or to the computer's disks. A stick written without a persistence volume is amnesic, whichever entry you pick.
- **Persistent**: changes (settings, collected evidence, installed tools, the first-boot wizard's answers) are kept on a **persistence volume**, a partition on the stick labelled `persistence` that holds a `persistence.conf` file. It can be encrypted with LUKS.

| Boot menu entry | No persistence volume | Unencrypted volume | Encrypted (LUKS) volume |
|---|---|---|---|
| **Orion-X Live (persistence if set up)** (default) | amnesic | used | ignored, amnesic |
| **Orion-X Live (encrypted persistence)** | amnesic | ignored, amnesic | used after you type the passphrase |
| **Orion-X Live (amnesic: no persistence)** | amnesic | ignored, amnesic | ignored, amnesic |

The default entry uses an unencrypted volume automatically; that is Debian live-boot's `persistence` option, which the default entry carries. The encrypted entry adds `persistence-encryption=luks`, which tells live-boot to look only for LUKS volumes and ask for the passphrase. The amnesic entry leaves `persistence` off the command line.

Every entry that carries `persistence` also carries `persistence-storage=filesystem`: live-boot identifies the volume by its `persistence` label alone, read with `blkid`, and mounts nothing else. So the amnesic promise above, that nothing is written to the computer's disks, holds whichever entry you boot; with a persistence entry, the only thing written is the persistence volume itself. Before v3.2.0 the default, *no questions* and *failsafe* entries left that option off, and live-boot mounted each of the computer's partitions read-write while searching, which updated their metadata (issue #223).

So persistence must be a **partition** labelled `persistence` with a `persistence.conf` in it. live-boot can also keep persistence in an image *file* on another filesystem, but finding one means mounting that filesystem, so Orion-X no longer looks for one, on the stick or on the computer's disks.

When a boot runs amnesic, the Cockpit's *survives reboot* line and `orionx-tune status` say so (`survives reboot: NO`).

**The simple way: let the imager make it.** When you write the stick, tick **Add a persistence volume** in `orionx-imager`, or add `--persistence` on its command line. After the image it adds a third partition on the rest of the stick, formats it ext4 with the label `persistence` and writes `persistence.conf`, so the default entry keeps your changes from the first boot. It needs e2fsprogs on the computer that writes the stick: on a Mac, `brew install e2fsprogs` once; Linux has it. The volume is unencrypted; for an encrypted one, write the stick without it and follow the steps below ([orionx-imager](orionx-imager.md#persistence-volume), DEC-PHASE13-222).

**By hand on the deck — advanced, skip this on your first boot.** Forgetting everything at power-off is the safe default, and the steps below repartition the very stick you booted from. Before you start, copy anything you want to keep to a second USB drive (§12).

A USB stick written with `dd`, or with `orionx-imager` without a persistence volume, contains **two** partitions (the live system and the EFI system partition). Persistence needs a **third** partition in the free space after the image. One-step persistence from the Cockpit, including keeping the session you are running and encryption, is planned ([#225](https://github.com/jarocki/orion/issues/225)).

To set up encrypted persistence:

1. Boot Orion-X normally
2. Find the stick and create a third partition in its free space. Run `lsblk` first: the stick is the small device (8–64 GB) that carries the two Orion-X partitions; the computer's own disk is the large one — do not touch it. Replace `/dev/sdX` with the USB device, not a partition:
   ```bash
   lsblk
   sudo fdisk /dev/sdX      # n (new), accept defaults to use the free space, w (write)
   lsblk /dev/sdX           # confirm the new partition, e.g. /dev/sdX3
   ```
3. Format it as an encrypted persistence volume:
   ```bash
   sudo cryptsetup luksFormat /dev/sdX3
   sudo cryptsetup luksOpen /dev/sdX3 orionx_persist
   sudo mkfs.ext4 -L persistence /dev/mapper/orionx_persist
   sudo mount /dev/mapper/orionx_persist /mnt
   echo "/ union" | sudo tee /mnt/persistence.conf
   sudo umount /mnt
   sudo cryptsetup luksClose orionx_persist
   ```
4. Reboot and pick **Orion-X Live (encrypted persistence)** in the boot menu. The menu waits 5 s, so press an arrow key as soon as it appears. You are asked for the passphrase during boot ("Please unlock disk /dev/sdX3"): on the boot splash, or as a text line on the screen when the machine has a serial port (the text then also appears on the serial console, and you can type it on either). The characters you type are not shown in clear. After a wrong passphrase live-boot asks "Retry? [Y/n]"; answering `n` boots without the volume, and the first-boot wizard then warns that the session is amnesic. The default entry does not look at encrypted volumes, so pick this entry on every boot you want the volume used. Note that this entry asks for the passphrase of **every** LUKS partition it finds, including one on the computer's own disk; answer `n` at its retry question to skip one that is not your persistence volume.

For an **unencrypted** persistence volume, skip the `cryptsetup` lines (`sudo mkfs.ext4 -L persistence /dev/sdX3`, then write `persistence.conf` to it) and reboot. The default entry uses it with no further steps.

The persistence partition does not appear as a desktop icon or in the file manager, encrypted or not, used or not: mounting it by hand behind live-boot's back, or unmounting it while it holds the running system's changes, would damage it. `lsblk`, `blkid` and `cryptsetup` still see it, so the steps above keep working. (An encrypted partition is hidden when it is on the stick the deck booted from; one on the computer's own disk is shown as usual.)

## 4. The Desktop

After login you land on the XFCE desktop with the Phoenix wallpaper and a top panel with live status widgets. Open the Orion Cockpit from its desktop icon, from the gauge icon next to the **Orion-X** menu button in the panel, or from Applications → **Orion** → **Orion Cockpit**. This guide has a desktop icon too, an open book named **Orion-X User Guide** (also Applications → **Orion** → **Orion-X User Guide**); it opens the copy on the image in your browser, with no network needed. The desktop icons open on the first double-click: XFCE 4.20 only runs a launcher it has marked trusted, and a small step at every login marks only launchers whose names and contents match the root-owned `/etc/skel/Desktop` copies (`orionx-trust-launchers --check` checks their checksum and execute permission). Added or modified launchers are left unchanged and require your approval, as XFCE intends. If the shipped reference is unavailable, automatic trust does nothing and `--check` exits 2.

![Orion-X desktop](images/desktop_screenshot.png)

*Figure: Orion-X desktop: the v3.2.0 development image (CI run 45936482841, the tree now on `develop` at `e33ccbd`) booted in QEMU at 1280×720, 2026-11-27. Top left, the **Orion-X** menu and the Cockpit launcher; top right, the status widgets (below).*

### Orion Application Menu

Applications → **Orion** (Phoenix icon) groups the Orion-X tools:

- **Orion Cockpit** — the live dashboard, its tabs (Network, Mesh, Comms, Awareness, Orion Tools, Nebula AI) and the **Settings** drawer
- **Orion-X Mesh — Status** — `sudo orionx-mesh status` in a terminal
- **Orion-X — Start Mesh**
- **Orion-X Matrix Setup**
- **Orion-X Matrix Comms (CLI)** — the `matrix-commander` terminal client
- **Orion-X Artifact Analyzer**
- **Orion-X Storyboard Generator**
- **Pivotglass**
- **Orion Workbench** — the analyst toolbox: local web tools and every Orion-X tool in one page (§7)
- **CyberChef (local)**
- **Orion-X Attack Map** — also one click away in the Cockpit: the **Attack Map** button (F3), the THREAT PRESSURE gauge, or the **Attack Map ↗** link in the DEFENSIVE ACTIONS title
- **GODSEYE (globe)** — opens the network preflight, not the globe (§7)
- **Orion-X DJ Deck** — optional music, off by default (§7)

### Top Panel Widgets

Left of the window list sit the **Orion-X** applications menu and the Orion Cockpit launcher (gauge icon). The status widgets on the right show:

| Widget | Meaning |
|---|---|
| ▲ *interface* | Active network interface; shows `▼ down` when offline |
| ◆ *N* peers | Live mesh peers from the root-written snapshot (`◆ 3 peers`); `◆ stale (N s)` when the snapshot timer is not refreshing; `— (no snapshot)` when the mesh is idle |
| ◎ *scans* | Number of scan / intrusion-detection events published to the event bus since boot (categories `ids`, `scan`, `recon`, `probe`, or sources `suricata`, `zeek`, `nucleotide`). `◎ 0` on a quiet deck is normal |
| ◉ *clients* | Number of other machines on the local network segment that have exchanged traffic with this deck (live entries in the ARP/neighbour table) |
| speaker | Volume and mute (click for the slider, scroll to adjust, middle-click to mute); the keyboard's volume keys do the same |
| battery | Charge level and time remaining, with a display-brightness slider in its menu; the keyboard's brightness keys adjust the backlight directly (v3.1.1 and later; on earlier ISOs neither worked) |

**Upgrading a persistent home from an earlier release.** v3.2.0 moved the four status widgets' programs to `/opt/orionx/scripts/cockpit_tabs/widgets/`. A home directory kept on a persistence volume from an earlier release still points its widgets at the old path, so they stop showing their readings. Copy the new settings in and restart the panel:

```bash
cp /etc/skel/.config/xfce4/panel/genmon-{4,5,6,7}.rc ~/.config/xfce4/panel/
xfce4-panel -r
```

### Cockpit tabs and settings (formerly the Control Center)

What used to be the separate Control Center window now lives inside the Orion Cockpit as tabs (press the tab strip on the left; `orionx-cockpit --tab mesh` opens one directly) and a **Settings** drawer. Every tab uses the LIVE look (dark grid, ember-framed panel, Hack type), and the status strip across the top, with hostname, address, threat posture and clock, stays in place whichever tab is open. **LIVE** is the dashboard. **Network** lists every interface with its state, addresses, live down/up rate, share of traffic and totals since boot, plus the default route and DNS servers. Under them, **Vantage** (the heading) carries the whole passive picture of the segment, the same one as the Workbench's [Vantage](#vantage-network-terrain-and-activity-explorer) page and read from the same module: the headline (hosts observed and the local/internet split), tiles for active hosts, local vs internet, Zeek, the OUI registry and the engine's own cost, every kind of protocol chatter (WPAD, NetBIOS/SMB, LLMNR, mDNS, LDAP, DHCP, SSDP/UPnP, IoT) with who was heard and what they asked, and a window selector (5 min to 6 h). **Neighbours (ARP / NDP)** is the neighbour table with the hardware vendor, sortable by any column and scrolling inside its box. **Gateway and upstream probes** has the page's two buttons, **Ask the gateway** and **Probe upstream**, with what each sends, and shows what the posture gate says *now*, before you press anything: at Tier 2 or an unknown posture it reads REFUSED and pressing shows the refusal and sends nothing. **Open Vantage** opens the Workbench's Vantage page, at the tab's window. It also shows TCP, UDP and ICMP packets per second for the whole deck; a protocol breakdown *per interface* needs a capture. It lists your NetworkManager VPN and WireGuard connections with Connect/Disconnect, and **Import WireGuard .conf…** adds a provider's config (Mullvad, Proton, IVPN and others offer one). The file name becomes the interface name, so it must be at most 15 characters; the tab suggests a rename when it is not. **Packet capture** starts, stops and copies bounded captures (see [Network Traffic Capture](#network-traffic-capture)). **Mesh** shows the WireGuard identity, every connected node with its endpoint, last handshake and traffic, rx/tx sparklines, and the mesh's own history from the event bus, with Start/Stop/Peers. It reads a snapshot that the mesh itself publishes as root every 10 s (`/run/orionx/mesh-status.json`) plus the kernel's own counters, so it needs no privilege and cannot disagree with `sudo orionx-mesh status`. **Comms** says where the Matrix homeserver is (this deck or a remote), its service state, which rooms and members this deck's login can see, which clients are installed (Matrix CLI, Element) with an Open button each — and an Install button for the ones that are not. Element may ask about a keyring on first start: the live session autologs in with no password to unlock one, so either set a keyring password when prompted or choose "Use no encryption" — on a RAM-only live deck both are reasonable. **Awareness** shows the live health rows (load, memory, disk, uptime, Nebula, network, mesh, firewall and its addresses, the next hop, DNS) and four trend sparklines (packets/s, CPU, memory, disk). **Orion Tools** (called IR Tools before) shows every tool as a tile with a status light, a status word, one line saying why, and the switches that apply to it. It has four parts, in this order. **Sensors & services**: Suricata and Zeek with **Start**, **Stop** and **Follow tier** (see [Threat posture and the sensors](#threat-posture-and-the-sensors)); the Nebula AI runtime with Start/Stop (the same as `nebula start`/`nebula stop`); and the Workbench server with Open/Stop. Every tile keeps the same buttons in the same places whatever its state: a button that does not apply is greyed, with the reason in its tooltip, so a second click never lands on a different action. The tiles re-read the deck every 2 seconds while the tab is open; a Nebula runtime that is starting reads STARTING… for as long as systemd says so (its first start checks the model, which takes minutes), however it was started. **Optional tools**: four groups, each tool with its state and an Install or Uninstall button that works in place (§15). Zeek, when it ships with the image (so it cannot be uninstalled here), is listed only under Sensors & services. **Guided actions**: Artifact Analyzer, Storyboard Generator, PCAP Analyzer, Lynis and Download Samples, each READY or MISSING with a Run button. At Tier 2, Download Samples reads ASKS FIRST in amber and asks before it downloads (see *At Tier 2* in §15). **On this deck**: the Workbench catalogue checked against this deck, in three groups (Workbench pages, Orion-X commands, base tools); a tool that is present is READY (IN THE IMAGE for a Debian package) with Open, Run, Help or Terminal, and one that is absent is listed as MISSING with its button disabled rather than left out. **Nebula AI** shows the runtime and model integrity, the **Ask Nebula** chat and the MCP tools. Two buttons beside **Settings**, on every tab, open the **Attack Map** (F3) and the **Workbench** (F4). Every tab uses the same words and colours for a state: RUNNING green; STOPPED and NOT JOINED grey (off on purpose, with a dark light); STARTING… and UNKNOWN amber; FAILED and DOWN red. On LIVE and Awareness, a Nebula runtime you stopped yourself is grey STOPPED (red FAILED means it crashed), a mesh you never joined is grey NOT JOINED, and an inactive firewall is red.

**Settings** (the **⚙ Settings** button at the top right, or **F2**, on every tab; `orionx-cockpit --settings` opens with it out) is a drawer over the right edge of the window with the controls that change what this deck enforces, sounds and shows:

- **Threat posture** — Tier 0 Passive, Tier 1 Active Monitoring, Tier 2 Deception. Choosing one writes a *request* (`~/.config/orionx/threat-posture`); the line under the tiers says *requested* until the deck confirms it is enforced, or says why it is not. The status strip's badge shows the same. Moving to **Tier 2** or **Tier 0** asks first, whether you clicked or used the arrow keys: Tier 2 says the decoys will answer anyone on the interfaces that are up and that the Workbench's off-deck links turn off; Tier 0 says Suricata and Zeek stop and nothing detects intrusions. **Cancel** leaves the tier as it was. Tier 1 asks nothing.
- **Engine** — what the deck's own engine may do (v3.2.0, #201): one selector per auto-healing action class, named in plain words (*Block an attacking address*, *Stop a process*, …; hover for the class id that `orionx-heal autonomy` takes), set to *off*, *propose*, *confirm* or *autonomous* (choosing *autonomous* asks first), and **Nebula warm-up**: **Warm up now** and an **at boot** switch, with when it last ran. Details under *Auto-healing consent* below.
- **Audible alerts · R.A.I.N.** — on/off, the severity alerts start from, volume, the spoken voice cue, narration, and **Test alert**, which plays the warning cue and reports what actually happened. Saved to `~/.config/orionx/rain.json` through R.A.I.N.'s own code (the same as `orionx-rain --speech on|off`).
- **Display** — **Toggle theme** (amber ↔ green; see [Switching Visual Themes](#switching-visual-themes)).
- **DJ deck** — **Open DJ Deck** (the generative music bed; it ducks for every alert).

![Cockpit Settings drawer](images/cockpit-settings.png)

*Figure: the Settings drawer (F2) over the Orion Tools tab: threat posture confirmed as **Tier 2 · Deception enforced by orionx-postured — deception armed**, and the Engine group with every action class off. Behind it, the Guided actions and On this deck groups. The header carries the Workbench and Attack Map buttons beside Settings. From the v3.2.0 release-branch image (CI run 46104893241) booted in QEMU at 1280×720, 2026-11-28, with the four files fixed after that build (`suricata_capture.py`, `sections/ir.py`, `app.py`, `nebula/runtime_ctl.py`) copied in; the release ISO is built with them.*

The **Workbench** button in the header opens the Workbench; its **Engine** cards show the same levels read-only. While it is out, the tab behind it is dimmed; **F2**, **Esc**, the Settings button or a click on the dimmed tab closes it. Optional tools are installed and removed on the **Orion Tools** tab (§15).

#### Threat posture and the sensors

`orionx-postured` is the one thing that starts and stops Suricata and Zeek. Tier 0 runs neither; Tier 1 and Tier 2 run both, on every network interface the kernel reports up (a connected Wi-Fi card or a cabled port), whether or not it is busy, plus any other interface that carries traffic. Tier 2 adds the local decoys and canary files. To run a sensor at Tier 0, or to stop one at Tier 1 or 2, use **Orion Tools → Sensors**: **Start** and **Stop** override the tier for that one sensor, and the tile says *started by you* or *stopped by you*. Choosing a tier again, or pressing **Follow tier**, hands both sensors back to the tier. The override is a request file (`~/.config/orionx/sensors`, one `suricata=on` or `zeek=off` per line) that `orionx-postured` reads every 2 seconds, so the tile shows RUNNING once the daemon has acted, not when you click. WAITING means the sensor should run but no interface is up yet; it starts when one is.

### Where the Control Center's controls went

v3.1.5 gave every control one home, chosen by what it changes (#95): the **Cockpit** is for seeing, hearing and changing the immediate environment; the **Workbench** is the analyst's toolbox. Each settings file has exactly one writer.

| Control | Before v3.1.5 | Now | Writes |
|---|---|---|---|
| Threat posture | Cockpit → Awareness | Cockpit → **Settings** | `~/.config/orionx/threat-posture` |
| Suricata / Zeek start/stop | `sudo systemctl` by hand | Cockpit → **Orion Tools** → Sensors (v3.2.0) | `~/.config/orionx/sensors` |
| R.A.I.N. alerts (tone, voice, narration, volume, test) | Cockpit → Awareness | Cockpit → **Settings** | `~/.config/orionx/rain.json` (also `orionx-rain --speech on\|off`) |
| Toggle Theme | Cockpit → Orion Tools | Cockpit → **Settings** → Display | the desktop theme (`toggle-theme.sh`) |
| DJ deck | Applications menu only | Cockpit → **Settings** (and the menu) | `~/.config/orionx/music.json` (the deck itself) |
| Auto-healing consent (the autonomy grid) | Cockpit → Auto-Healing tab | Cockpit → **Settings → Engine** since v3.2.0 (#201); the Workbench's **Engine** cards mirror it; in a terminal `orionx-heal autonomy` | `~/.config/orionx/autonomy.json` (only through `orionx-heal autonomy`) |
| Nebula warm-up | Cockpit → Nebula AI (**Warm up model**) | Cockpit → **Settings → Engine** since v3.2.0 (#201): **Warm up now** and an **at boot** switch; in a terminal `nebula warmup` | nothing (the boot-time switch is `systemctl enable nebula-warmup.service`) |
| Optional installers | Cockpit → Orion Tools and the Workbench | Cockpit → **Orion Tools** since v3.2.0 (#199); the Workbench's **Optional** section mirrors it read-only | `orionx-optional` (one install record per tool) |

The `orionx-control-center` launcher, which printed this map and opened each control's new home, was removed in v3.2.0 (#192): the Orion Cockpit menu entry opens the Cockpit, and every control above is reached from it.

**Auto-healing consent.** The Cockpit's **Settings** drawer (F2, on every tab) has an **Engine** group: one selector per action class (Block an attacking address `block_ip`, Stop a process `kill_process`, Quarantine a file `quarantine_file`, Cut this deck off the network `isolate_node`, Replace the mesh key `rotate_mesh_keys`, Revoke a Matrix login `revoke_matrix_session`) showing the level `orionx-heald` will use. Change it there; choosing *autonomous* asks first. Each change runs `orionx-heal autonomy`, the one writer, and is announced on the event bus (a class turned *autonomous* is a warning). The Workbench's **Engine** cards show the same levels read-only, with **Change in Cockpit**. From a terminal (as yourself, without `sudo`):

```bash
orionx-heal autonomy                     # every class, its level, and whether you set it
orionx-heal autonomy block_ip propose    # suggest only
orionx-heal autonomy block_ip confirm    # ask first (APPROVE… in the Cockpit)
orionx-heal autonomy --all off
```

A class you never set is **off** — that is what the engine does with it. (Before v3.1.5, opening the Cockpit quietly wrote *propose* for every unset class; nothing writes consent for you now.) Each change says whether it survives a reboot.

**What can propose a block.** `block_ip` is proposed only by *critical* events: a sustained port sweep (the firewall's scan detector), a Suricata signature attributed to a source, a nucleotide exploit-template match and, since v3.2.0, a Zeek notice whose source is the remote attacker (SSH or FTP password guessing, SQL injection from the attacker's side, Heartbleed). Zeek notes where the source may be this deck or a victim (SQL injection *victim*, intel hits) never propose a block.

**Refused bus events.** Any local process can write to the event bus, so `orionx-heald` acts only on events a root producer signed, recently, and only once. Everything else is dropped and counted: `orionx-heal status` ends with *Rejected bus events: N (unsigned …, bad_signature …, stale …, replay …)*, `orionx-postured`'s status carries the same counts, and the journal gets at most one line per reason every five minutes, so a flood of forged lines cannot fill it.

## 5. Networking

### Connecting to Local Networks

Orion-X supports both wired and wireless network connections. Interface names follow Debian's predictable scheme (for example `enp2s0` for wired and `wlp3s0` for wireless); check yours with `ip link`.

#### Wired Connection

1. Connect an Ethernet cable to your system
2. The connection should be established automatically
3. Verify with the ▲ interface widget in the top panel, or `nmcli connection show --active`

#### Wireless Connection

Wi-Fi may already be configured if the first-boot wizard asked for it. Otherwise:

1. Click the network icon in the top panel and select your wireless network, or use the terminal:
   ```bash
   nmcli device wifi list
   nmcli device wifi connect SSID password PASS
   ```
2. Confirm the connection:
   ```bash
   nmcli connection show --active
   ```

To verify your network connection:

```bash
ip a
ping -c 4 1.1.1.1
```

### Setting Up WireGuard VPN

Use this when your team runs a central WireGuard server. For direct node-to-node links without a server, use the [mesh](#wireguard-p2p-mesh) instead.

1. Open a terminal
2. Run the WireGuard setup script:
   ```bash
   sudo setup-wireguard.sh
   ```
3. Follow the prompts to configure the VPN:
   - Server endpoint (IP:Port)
   - Server public key
   - Your assigned client IP address
   - DNS settings (optional)
   - Allowed IPs (optional)

The script will:

1. Generate your client keys (public and private)
2. Create the WireGuard configuration
3. Activate the connection automatically

For manual control of your VPN connection:

- **Start VPN**: `sudo wg-quick up orionx`
- **Stop VPN**: `sudo wg-quick down orionx`
- **Check status**: `sudo wg show`

### WireGuard P2P Mesh

The mesh links Orion-X nodes directly over WireGuard (interface `wg0`) — every node peers with every other node, and no central server is required. Use the Cockpit's **Mesh** tab, the Orion menu entries **Orion-X Mesh — Status** / **Orion-X — Start Mesh**, or the CLI. Every `orionx-mesh` command needs root; typed at a terminal without `sudo`, it re-runs itself through `sudo` (§3), so the `sudo` below is optional there:

```bash
sudo orionx-mesh join                       # discover peers on the LAN and join
sudo orionx-mesh join --config peers.conf   # join a pre-planned mesh from a peer list
sudo orionx-mesh status                     # this node's mesh state
sudo orionx-mesh peers                      # connected peers
sudo orionx-mesh leave                      # tear down wg0 and leave the mesh
```

Add `--verbose` to any subcommand for detailed output. The ◆ widget in the top panel shows the current peer count.

**Keys.** `join` creates this deck's WireGuard keypair on first use (under `/etc/wireguard/`, mode 0600) — nothing is pre-generated on the image, so no two decks share a key. Join and leave print whether the result survives a reboot; on a stick without persistence it does not, and the deck says so.

**Beacons.** Decks find each other with a UDP beacon on port 55555. A beacon can only propose a peer as a single host address inside the mesh subnet and never changes an existing peer's addresses; malformed or out-of-range beacons are logged and dropped.

**LAN discovery authority.** Without a team PSK, discovery is unauthenticated, so a well-formed beacon is held only as a bounded, five-minute candidate. Review it with `sudo orionx-mesh candidates list` and approve a specific address with `sudo orionx-mesh candidates approve <VPN_IP>`. The approval is the authority that adds that key and endpoint. With the same team PSK installed on every deck *before* joining, valid beacons may be added automatically. On a hostile LAN, prefer the PSK or a peer list (`--config peers.conf`) rather than approving an identity you have not verified out of band.

**Optional team pre-shared key.** Public-key peering is the default and needs no setup. For a second layer, make one PSK on one deck, carry it to the others out of band (a USB stick), and install it on every deck **before** they join:

```bash
sudo orionx-mesh psk generate /media/usb/team.psk   # on ONE deck
sudo orionx-mesh psk install  /media/usb/team.psk   # on EVERY deck, before join
sudo orionx-mesh psk status                          # installed or not
sudo orionx-mesh psk remove                          # back to public-key-only
```

### Firewall and Remote Access

The firewall (`nftables`, table `orionx_firewall`, applied by `orionx-firewall.service`) drops inbound traffic by default and logs the drops; `orionx-scanwatch` reads that log to detect port sweeps. The log goes to the journal only (`journalctl -k -b | grep ORIONX-DROP`; it is never printed on the screen or the serial console) and is rate-limited: each sending address may log 25 drops per second (50 at once), all of them together 100 per second. Every packet is still dropped; `sudo nft list chain inet orionx_firewall input` shows how many on the last rule's counter. What it admits:

| Interface | Allowed in |
|---|---|
| any | established/related, DHCP replies, WireGuard `51820/udp`, mesh beacons `55555/udp` (rate-limited) |
| `wg0` only | ping, SSH `22/tcp`, Matrix `8008`/`8448/tcp` |
| LAN (`eth`/`wlan`) | nothing else — no SSH, no Matrix, no ICMP echo |

Restarting the firewall reloads only its own table, so blocks placed by Auto-Healing stay in force.

**SSH** is installed but **not started at boot**. To let a teammate in over the mesh:

```bash
sudo systemctl start ssh                      # on this deck; stop it again when done
# on the teammate's deck:
ssh orionx-operator@10.0.99.X                 # this deck's wg0 address (sudo orionx-mesh status)
```

Only key login is accepted (put the teammate's public key in `~/.ssh/authorized_keys`); password and root login are refused, and port 22 is reachable only over `wg0`.

![P2P mesh: every node peers directly; a relay is optional](images/orionx-mesh-topology.svg)

*Figure: P2P mesh topology — every node peers directly; a relay is optional.*

### Network Configuration Verification

To verify your network configuration:

1. Check interface status:
   ```bash
   ip a
   nmcli connection show --active
   ```

2. Verify DNS resolution:
   ```bash
   getent hosts example.com
   ```

3. Check VPN and mesh connectivity:
   ```bash
   sudo wg show
   sudo orionx-mesh status
   ```

4. Test connection to team infrastructure (replace `<host>` with the address of your evidence server, Matrix server, or another deck):
   ```bash
   ping -c 4 <host>
   ```

5. Trace a path (if `traceroute` is installed on this build):
   ```bash
   traceroute <host>
   ```

Orion-X makes **no outbound connection on its own**. A wired link is configured automatically when a cable is plugged in, and the wizard offers Wi-Fi when there is no cable, but nothing on the image phones home, checks for updates or syncs a clock over the internet unless you asked for it: network time sync (`systemd-timesyncd`) is installed but off until you say yes in the wizard or run `sudo timedatectl set-ntp true`. The commands that do reach out are the ones you run: `orionx-freshen-yara`, `orionx-freshen-suricata`, `download-samples.sh`, `nucleotide build`, `setup-matrix.sh`, the optional installers (§15), Pivotglass intelligence modules once you add API keys (§8), and `artifact-analyzer.py --upload` (§12). If you are investigating a compromised network, leave the cable out until you have decided the deck should be on it.

## 6. Secure Communication

### Matrix Setup

Orion-X uses Matrix — an open, end-to-end-encrypted chat system (think Slack or Signal, but a server your team can run itself) — for team communication. The setup script has two modes:

- **Client mode** — connect this deck to a Matrix server your team already runs.
- **Server mode** — run a Matrix homeserver (Synapse) on this deck for the team.

**Both modes need network access**: the Element desktop client (both modes) and Synapse (server mode) are not on the image; the script adds the vendor package repositories and installs them with `apt-get`. On a disconnected deck the script stops with an error. With one deck and no network there is nothing to talk to; `matrix-commander`, the terminal client, is the only Matrix piece on the image itself. In the default amnesic mode a server you set up disappears at power-off.

Run it from a terminal, naming the mode:

```bash
sudo setup-matrix.sh --mode client
sudo setup-matrix.sh --mode server
```

The bare command `sudo setup-matrix.sh` and the **Orion-X Matrix Setup** menu entry ask you to choose client or server. (On the old v2.2.0-beta image they exited with `ERROR: --mode is required`; pass the flag there.) Everything else is prompted for; `setup-matrix.sh --help` lists the flags for unattended use.

#### Client Mode Configuration

If connecting to an existing server:

1. Enter the Matrix homeserver URL (e.g., `https://matrix.example.org`)
2. Enter your Matrix user ID (`@username:server.org`)
3. Enter your password
4. The script installs Element (network) and configures it for that server

#### Server Mode Configuration

If setting up a local server:

1. Enter a server name for the Matrix homeserver (default `orionx.local`)
2. Create an admin username and password
3. The script will:
   - Check for root and a network route, then install Synapse and Element from their package repositories (apt keys are fingerprint-pinned)
   - Write one listener to `/etc/matrix-synapse/conf.d/orionx.yaml`: `http`, port `8008`, bound to `127.0.0.1` and this deck's `wg0` address (if joined). Open registration stays **off**; teammates get accounts from you.
   - Start the package's `matrix-synapse.service` (hardened by a systemd drop-in; there is no AppArmor profile for Synapse: the old one attached to a symlink and confined nothing, and a profile that matched the venv's interpreter would confine every Python program on the deck)
   - Register your admin user (the password is passed through a file, never on the command line)
   - Point Element at `http://127.0.0.1:8008`

   Teammates connect to `http://<this deck's wg0 address>:8008` — the Cockpit's **Comms** tab prints the exact URL from that listener. The firewall admits 8008 only over `wg0`.

### Matrix Clients

Two clients are available:

- **Orion-X Matrix Comms (CLI)** (Orion menu) — `matrix-commander`, a lightweight command-line client, present on the base image.
- **Element** — the graphical Matrix client. Element is **not** on the base ISO; it is an optional post-boot installer that needs network access (see [Optional Installers](#15-optional-installers)):
  ```bash
  sudo orionx-optional install element
  ```
  After installation, launch Element from the Applications menu or with `element-desktop`, log in, and join your team's incident response room.

Matrix features in Orion-X:

- End-to-end encryption for all messages
- File sharing (for small artifacts and screenshots)
- Room history for maintaining investigation context
- Direct messaging between team members
- Optional voice/video calls (if supported by the server and client)

### Communication Best Practices

When using Matrix for incident response:

1. **Create dedicated rooms** for each incident or investigation
2. **Use clear room names** that include case numbers or identifiers
3. **Invite only necessary team members** to maintain confidentiality
4. **Verify device keys** of all team members when possible
5. **Share sensitive information** only in encrypted chats
6. **Maintain a communication log** for handovers between shifts
7. **Set appropriate retention policies** for message history

## 7. Awareness: R.A.I.N. and the Orion Cockpit

Orion-X publishes everything noteworthy — detections, mesh changes, scan results, your own notes — to a single event bus. Two consumers read it: **R.A.I.N.** turns events into sound, and the **Orion Cockpit** turns them into a live picture.

![One event bus: R.A.I.N. hears it, the Cockpit shows it](images/orionx-event-bus.svg)

*Figure: One event bus — R.A.I.N. hears it, the Cockpit shows it.*

### R.A.I.N.: Real-time Audible Intrusion Notification

R.A.I.N. lets you hear intrusions without watching the screen. The `orionx-rain` daemon starts automatically with the desktop session, watches the event bus, and plays a tone for each event at or above your chosen severity. Tones escalate with severity, and cues are throttled: each severity has its own cooldown and no two cues are ever played less than 1.5 s apart.

Configure it in the Cockpit's **Settings** drawer (**F2** on any tab, or the **⚙ Settings** button) → **Audible alerts · R.A.I.N.** (enable, alert-from severity, volume, spoken voice cue, Test alert); the Awareness tab no longer holds these controls (see [Where the Control Center's controls went](#where-the-control-centers-controls-went)). Settings are stored in `~/.config/orionx/rain.json`.

From a terminal:

```bash
orionx-rain --test warning   # play a sample cue for the given severity
orionx-rain --oneshot        # play the most urgent pending event once, then exit
```

#### Spoken narration (off by default)

R.A.I.N. can speak a one-sentence description *after* the alert tone — for example "critical: port scan from 192.168.4.77, 900 ports in 11 seconds". It is off by default because speech is intelligible to everyone within earshot and a tone is not. Turn it on in the Cockpit → **Awareness** tab → **Narrate alerts aloud**, or with `orionx-rain --speech on`. Narration is bounded (6 s timeout, a queue of two, 20 s minimum gap, 24 words) and never delays the tone; when Nebula is reachable it writes the sentence, otherwise a template built from the event's own fields is spoken. `espeak-ng` ships on the image. For a natural voice run `sudo orionx-optional install piper-voice` (§15) — it is discovered automatically, nothing else changes. `orionx-rain --speech-status` reports the engine, synthesises one line and prints how long it took, Nebula reachability and the bounds; `orionx-rain --speech-test` narrates one synthetic alert end to end. Acronyms and symbols are spoken the way an operator says them (IDS as "I D S", `→` as "to", `10.0.0.5:22` as "… port 22"). If piper fails or hangs, the alert is spoken by `espeak-ng` instead and R.A.I.N. says so once on the event bus. On a live USB, piper (installed by pip into the RAM overlay) does not survive a reboot unless your persistence volume covers `/`; re-run the installer, it only fetches what is missing.

**Is the voice fast enough for this deck?** A narration that takes too long to synthesise is dropped as stale rather than spoken late (max age 20 s), so on a slow CPU a slow voice shows up as "sometimes silent". R.A.I.N. measures every synthesis (the daemon's own narrations, `--speech-test` and the status probe) and keeps the last 20, per session, in `$XDG_RUNTIME_DIR/orionx/speech-timing.json`. To time the engines on your hardware, run the test three times and then read the verdict:

```bash
orionx-rain --speech-test --all-engines   # run three times; prints one line per measurement:
# SPEECH_TIMING engine=piper voice=en_US-lessac-medium chars=65 synth_s=1.84 audio_s=4.10 ok=true line=full played=true
# SPEECH_TIMING engine=piper ... line=short played=false        (a one-word line: the fixed cost per utterance)
# SPEECH_TIMING engine=espeak-ng voice=- ... line=full played=false
# PIPER_VOICES present=en_US-lessac-medium active=en_US-lessac-medium medium=yes low=no
orionx-rain --speech-status                # ...then the summary:
#   synth history : 7 samples (1 probe, 6 test)  [/run/user/1000/orionx/speech-timing.json]
#   piper         : last synth 1.84s, median 1.90s over 4 ok samples  voice en_US-lessac-medium
#   espeak-ng     : last synth 0.21s, median 0.21s over 3 ok samples
#   verdict       : OK -- piper median 1.90s is inside TTS_TIMEOUT 15.0s and inside SPEECH_MAX_AGE_SECONDS 20.0s (model budget 6.0s + synth = 7.90s of the 20.0s shelf life)
#   stale drops   : 0  (narrations older than 20s are dropped, never spoken)
```

`--all-engines` only synthesises (nothing is played) and times piper and espeak-ng each on a one-word line and on the full narration, so the fixed per-utterance cost and the per-character cost are both visible. The verdict is `OK`, `TIGHT` (inside both budgets, but a slow Nebula answer plus this render would miss the shelf life) or `OVER BUDGET`; a non-zero stale-drop count with its ages is the direct evidence that narrations are being lost. If the verdict is not `OK` on your deck, the `SPEECH_TIMING` lines are what to paste into a report (issue #96 collects them for the reference hardware).

### The Event Bus

The live bus is a broker-owned JSON Lines file at `/run/orionx/events.jsonl`. Each line has the fields `ts`, `iso`, `severity`, `source`, `category`, `message`. Publishers send to the local `/run/orionx/events.sock` socket; only the root-owned `orionx-event-broker` writes the file. If the broker is unavailable, `orionx-event` exits nonzero rather than writing around it. Check `systemctl status orionx-event-broker` when publication fails.

Publish an event from any script or terminal with `orionx-event`:

```bash
orionx-event --severity warning --source myscan --category recon "port sweep from 10.0.0.9"
orionx-event -s critical -c malware --source yara "match: Emotet_loader in /tmp/x"
```

Severity is one of `info`, `notice`, `warning`, `critical` (short flags: `-s` for severity, `-c` for category). Events you publish are heard by R.A.I.N. and shown in the Cockpit like any other.

Detectors attach evidence as a `detail` object (`--detail '{...}'` on `orionx-event`; the line then also carries an `id`). Suricata and Zeek alerts from `orionx-postured` carry the source and destination address, protocol, signature (Zeek: the notice type), `sid`, the mapped ATT&CK technique and the engine; `orionx-scanwatch` port-scan events carry the source, the number of distinct ports, the window, the latest destination port, the ports seen and the nftables rule that produced the evidence. The broker keeps each line small: a detail that would not fit is written in full to `/run/orionx/details/<id>.json` and the line points at it with `_full`. The Cockpit drill-down shows this detail; so does `orionx-logquery`, which reads the bus as evidence. It lifts the address, port, protocol, signature, `sid`, technique and detector onto each record and follows `_full` sidecars, so IDS alerts and scans get the same treatment as HTTP requests: `orionx-logquery --report ids` lists what Suricata and Zeek alerted on per signature (sid, technique, detector, how many sources, which ports); `--report scans` lists who scanned this deck per source (which detectors saw it, how many ports, over what span); `--report ports` is the raw per-port sweep from the firewall drop log; `--focus <address> --report requests` is every event from one source; and `--report targeted` folds all of it into its targeted-versus-widespread verdict. `orionx-logquery --guide` walks through the rest. The report shows only what the detectors published: with no Suricata ruleset loaded (see §10, *suricata*) there are no Suricata rows to show. *Which tool* is scanning is also decided at the producer, once: `orionx-postured` and `orionx-scanwatch` run the same fingerprint (`tool_fingerprint`, DEC-PHASE13-040) over the Suricata signature text, the Zeek notice and the firewall scan's probe order and rate, and write `tool` with a `tool_conf` of `high` (the rule text names the tool), `medium` (a Zeek message names it; such text can echo what the scanner sent) or `low` (the behavioural profile — randomised port order at nmap's measured pace against the firewall's DROP policy). The patterns are the ones `intel-base.json` already uses for User-Agents, so a tool is added in one file. The Cockpit event row (`suricata/ids·nmap`) and drill-down, the Attack Map's source list (`tool: nmap`) and `--report ids` / `--report scans` all read that one field. When no pattern matches nothing is shown: unknown is reported as unknown, never guessed.

The broker also writes `/var/log/orionx/events.rfc5848.log`: RFC 5424 event messages, RFC 5848 `ssign-cert` Certificate Blocks and `ssign` Signature Blocks (SHA-256/OpenPGP DSA profile). It signs each accepted message, including desktop submissions, to make changes to the *record* detectable; that signature does **not** make a desktop submission a trusted sensor observation. The separate root-only bus HMAC is attached only when the socket peer is root, and only that attestation may authorize Auto-Healing or detector suppression. The signer certificate is `/var/lib/orionx/syslog-sign.crt`; its SHA-256 fingerprint appears in the broker journal at startup. Save that fingerprint outside this machine, then verify with `orionx-verify-event-log --fingerprint FINGERPRINT`. A fingerprint read only from the same possibly compromised machine is not an independent trust anchor. A deleted final portion of a local log cannot be detected without a separately saved final counter or remote collector, and the live overlay is not durable across a non-persistent reboot.

### Orion Cockpit

The Orion Cockpit (`orionx-cockpit`; also the desktop icon, the panel's gauge icon and Applications → **Orion** → **Orion Cockpit**) opens on its **LIVE** tab, a full-window live dashboard:

- **EVENT STREAM** — newest first, coloured by severity; the dot fades with age (the text stays readable). Identical events (same severity, source, category and message) within 15 minutes are one row with a count, **×4**, and the drill-down says when the first and the newest arrived. Rows where the deck reports on itself (health, posture, service, tooling and the other self-status categories) are tagged **SYS** and drawn dim; press **f** for threats only, and the title says how many it hides. The title counts the events held instead of naming the bus file. Selecting a row (click, or **Up**/**Down**), opening its detail or scrolling back **pauses** the stream: the rows hold still, the title says **PAUSED · N new — Home resumes**, and the detail, **s** and **t** always act on the event you selected, however many arrive. **Home** goes back to live. A warning or critical *threat* flashes the whole deck — the visual twin of the R.A.I.N. tone. The deck's own warnings (a CPU alarm, Zeek reporting on itself, a posture change you asked for, Tier 2 arming) do not flash it: they pulse the verdict pill once, in amber. R.A.I.N. still sounds every warning, whatever its category.
- **THREAT PRESSURE** gauge — severity-weighted with a 60 s half-life: **CALM** below 25, **ELEVATED** below 60, **HOSTILE** at 60 and above. Its title row shows where it is heading: the change over the last 15 minutes (**↑ +31 in 15 min**, red when it climbs fast; **→ steady**).
- **DEFENSIVE ACTIONS** — its title row counts the attack sources active in the last 15 minutes and how many of them are new (**3 active sources · 2 new ↑**, red while new ones arrive). Below it, what Auto-Healing is doing and who is hitting the deck, top to bottom: **AWAITING APPROVAL** (an action class set to *confirm*; click **APPROVE…** or press **a**, **Tab** for the next one. Either opens a dialog that says what the action does in plain words, to what, and for how long before it reverts — *Approve: block all traffic from 10.0.2.2 for 1 h?* — with an extra warning when the target is the default gateway or one of this deck's own addresses; the raw action and id are in its tooltip. Nothing is approved until you press **Approve**, and only if that same action is still waiting: if it lapsed or was answered elsewhere meanwhile, the Cockpit says so and approves nothing), **IN FORCE** (blocks and other actions applied, in the same words as the approval dialog — *block all traffic from 203.0.113.9* — with the time until they revert; hover a row for the engine's action name and id), **SUGGESTED** (actions the engine proposed in the last 30 minutes for a class set to *propose*, with how many times and the `sudo orionx-heal run …` command that carries one out), and **SOURCES** (the busiest attacking addresses in the last 15 minutes: severity, event count, when last seen, which detectors saw them and the scanning tool when one was named). The healing lines come only from the snapshot `orionx-heald` publishes (`/run/orionx/healing-status.json`); SOURCES is computed by the same code as the Attack Map, over the Cockpit's last 200 bus events, so the two agree. An empty pane says why, one reason per line: *state unknown — orionx-heald not publishing* (the daemon is not running, or its snapshot is more than 30 s old); *autonomy is OFF for every action class* (the default when `~/.config/orionx/autonomy.json` does not exist — set a class to *propose* in the Cockpit's **Settings → Engine** (F2), or `orionx-heal autonomy block_ip propose`); or *no bus event met a healing trigger in the last 30 min*. A blocked address needs a **critical** scan or IDS alert; a scan that stays at warning (fewer than 50 ports in 15 s, or 120 in 15 min) is listed under SOURCES, not proposed. Lines that do not fit are counted on the last line. **Attack Map ↗** in the pane's title opens the Attack Map; a click anywhere else in the pane does not.
- **NETWORK** — rx/tx sparkline, plus the passive network picture's two headline lines (a change takes the title row instead: **1 new host ↑** in amber for hosts first seen in the last 15 minutes, or the old and new default gateway in red when it changes): how many hosts this deck has observed (neighbour table, plus Zeek `conn.log` when Zeek is running) and the local/internet split of what it heard. The same lines, from the same module, head the Workbench's **Vantage** page (below).
- **SYSTEMS** LEDs — Nebula, Firewall, Mesh, R.A.I.N., each RUNNING, STOPPED, NOT JOINED, UNKNOWN, FAILED or DOWN in the colours above.
- **DECK** band (under the stream) — this machine: hostname, every interface's address, the default gateway, uptime, the battery when there is one, and CPU / memory / disk bars with the numbers written on them. Each bar carries two tick marks, amber and red: memory 80 % / 90 %, disk 85 % / 95 % (on a live stick `/` is RAM), CPU 85 % / 95 %. A bar past its amber mark turns amber; past red it turns red and flashes. The same table drives an alarm that does not need the Cockpit open: `orionx-postured` checks every 10 s and announces each crossing once on the event bus (warning at amber, critical at red, a notice when it is back to normal), so R.A.I.N. speaks it and the stream shows it. A level clears only 5 points below its mark, so a value hovering on the line does not repeat; CPU counts only after a full minute over the line; the battery (20 % / 10 % left) only when it is discharging.
- The status strip above the tabs (on every tab, not just LIVE) shows hostname and primary address (a long hostname is shortened first; the address is always shown), the **deck verdict**, the tier pill and the time; hover any of them for the whole text (the clock's tooltip has the date). The verdict is one word and why, the first that applies: **UNDER ATTACK** (pressure HOSTILE, or new sources arriving while pressure climbs; flashes); **BLIND** (red, does not flash: the deck cannot see what its tier promises — *IDS has no rules*, the IDS is not running, `orionx-postured` is not reporting, Tier 2's decoys are not armed, or a tier you requested is not enforced); **DEGRADED** (a resource past red — held the way the event-bus alarm holds it: CPU only after a full minute, and a level clears 5 points below its line, so one busy second does not flip the verdict — a sensor the tier wants that is not running, the firewall down, or a broken healing audit chain; flashes); **ACTION NEEDED** (amber: *1 approval waiting*); **WATCH** (a resource past amber, or pressure ELEVATED); **BUSY** while a task runs (a CPU past amber or red during an install is the install: *cpu 99% · installing clamav*); **NOMINAL**. Click the verdict to read it in full. The tier pill shows the tier `orionx-postured` is **enforcing**, not just the one you selected: neutral when all is well, amber while a request is on its way (**TIER 0 · PASSIVE → 1 requested**), red when the request is not enforced after 15 seconds or the tier is warned (**⚠ NO IDS RULES**, **⚠ IDS DOWN**, **⚠ UNENFORCED**, **⚠ DECEPTION NOT ARMED**). While `orionx-postured` is still starting the IDS it reads **… IDS STARTING** in amber, not IDS DOWN (Suricata's first start takes up to a minute); Settings says the same and toasts only the result. `orionx-postured` rewrites its status every 2 seconds; the Cockpit calls it not reporting after 20 seconds of silence. Click it to open **Settings** at Threat posture.
- **TASKS** strip — across the top of LIVE (an optional-tool install or removal today): each task's name, step n of m, what it is doing and a progress bar. It is always there, dim with *none running* when idle, so the panels below never jump when a task starts or ends.

![Orion Cockpit LIVE tab](images/cockpit-live.png)

*Figure: LIVE a minute after a ClamAV install finished, at Tier 2. The stream shows what this release changed, from real events: Suricata capturing on enp0s1 (confirmed by asking the engine), Zeek ingest active, Zeek stopped and Suricata started by hand from Orion Tools, the CPU alarm and its recovery, and ClamAV installed. SYSTEMS shows NEBULA online; THREAT PRESSURE is calm because nothing attacked the VM. From the v3.2.0 release-branch image (CI run 46104893241) booted in QEMU at 1280×720, 2026-11-28, with the four files fixed after that build (`suricata_capture.py`, `sections/ir.py`, `app.py`, `nebula/runtime_ctl.py`) copied in; the release ISO is built with them.*

Keys: press **?** on LIVE (or **F1** anywhere) for the list. **F2** (Settings; **Esc** closes it), **F3** (Attack Map), **F4** (Workbench), **F11** (fullscreen), **Alt+1** … **Alt+7** (the seven tabs) and **Ctrl+Q** (quit) work on any tab. The other keys act on the **LIVE** tab only (on the other tabs they go to the controls, so typing in a text field is safe): **Up**/**Down** select an event, **Enter** opens its detail, **Esc** closes the detail and then deselects (it never quits, nor does a stray **q**); **s** and **t** squelch or tune the event in an open drill-down (below); **Page Up**/**Page Down** scroll the stream; **Home** resumes it; **f** shows threats only; **a** approves the waiting action (after the dialog) and **Tab** moves to the next one. Flags: `--fullscreen` starts fullscreen; `--demo` feeds synthetic events for a demonstration; `--tab NAME` opens on a tab (`live`, `network`, `mesh`, `comms`, `awareness`, `tools`, `nebula`); `--settings` opens with the Settings drawer out; `--tab tools --focus ID` selects one optional tool.

**Tuning a false positive.** Open an IDS event (Suricata or Zeek) in the drill-down and press **s** to *squelch* that signature — from that source — for an hour, or **t** to *tune* it off and keep it. The outcome line states whether the rule **survives a reboot**: on a live USB without a persistence partition it does not, and the deck says so rather than letting you believe otherwise. `orionx-tune list` shows the rules, `orionx-tune remove <id>` restores an alert, `orionx-tune status` reports where the file is and whether it persists. Rules are applied by `orionx-postured` for both engines and derived into Suricata's threshold file, so the engine stops evaluating them too. **Who the bus trusts.** Any local program can submit to the socket, so R.A.I.N. and the Cockpit will hear and show an event you publish yourself with `orionx-event`. Its claimed `source` is not proof of origin. Auto-Healing is stricter: it acts only on events attested for root socket peers (postured, scanwatch, heald — the HMAC key lives in a root-only file); unsigned events cannot trigger actions. A spoofed alert that reaches a root producer's input (for example an IDS signature triggered on purpose) can still drive an autonomous block at that address, which is one reason autonomy is off by default. Events whose source is one of this deck's own addresses are tagged **SELF** — the deck did that, not an intruder — and they do not raise THREAT PRESSURE.

![Orion Cockpit layout](images/orionx-cockpit-layout.svg)

*Figure: Orion Cockpit layout.*

### Orion Workbench (analyst toolbox)

Applications → **Orion** → **Orion Workbench** (or `orionx-osint`; it used to be called the Investigation Surface) serves a launcher page on 127.0.0.1 (port 8787, walking forward if busy) that groups the deck's own tools with two vendored web tools: **CyberChef 11.5.0** (local; its 74 files are checksum-verified when the image is built; 23 incident-response recipes) and the **Orion-X Attack Map**, which draws what *this* deck has seen on the event bus. No GeoIP database ships, so sources that cannot be located are drawn in a labelled PUBLIC UNLOCATED sector, and the page says on every render that bearing and distance are layout, not location. The page also links `orionx-logquery`, Pivotglass, nucleotide, the analyzers, `orionx-capture`, the Cockpit, `storyboard-gen.py`, `orionx-diag`, `orionx-freshen-intel` and GODSEYE. Everything under *ON THIS DECK* works with no network. The strip under the title shows the deck's hostname, address, gateway, CPU, memory and disk — the same numbers as the Cockpit's DECK band, read from the same module, so the two can never disagree. `orionx-osint --check` reports what is present.

**Finding things on the page.** The search box searches every section (press <kbd>/</kbd> to jump to it from anywhere on the page; <kbd>Esc</kbd> clears it, and a second <kbd>Esc</kbd> clears the filters too). Under it, the **Show** row picks a section: *all*, *on deck*, *recipes*, *optional*, *engine* or *off-deck*. Picking one hides the others, so the section you chose sits right under the controls; the search box and the Show row stay at the top of the window while you scroll. The **Off-deck topic** row (*method*, *verify*, *geoloc*, *image/video*, *corporate*, *archive*, *infra*, *transport*, *people*, *malware*) narrows the off-deck links, the only section that has topics, so picking a topic also shows the off-deck section on its own. Every chip shows how many entries it would show under the current search (a dimmed chip has none). The line under the chips says what is shown, for example *Showing 5 entries in off-deck, topic method (of 55 off-deck). The other sections are hidden.*, and **clear filters** puts everything back. The strip's **geoip** chip reads *none (by design)* on a stock deck: no geolocation database ships, and the Attack Map explains what that means; hover the chip for the install command. CPU, memory and disk turn amber and red at the same lines as the Cockpit (memory 80/90 %, CPU and disk 85/95 %).

**Getting back.** Vantage, its full-size Activity view (the Attack Map) and the GODSEYE preflight each have **← Workbench** at the top left, before the title; it opens the Workbench home, and <kbd>Alt</kbd>+<kbd>←</kbd> does the same. Inside the GODSEYE globe it is on the Orion-X strip at the bottom, beside *dismiss*. CyberChef is the unmodified upstream build, so it has no such button; the Workbench opens it in the same tab, and the browser's Back returns.

The **Engine** section shows the settings of the deck's own tools, read-only: one card per auto-healing action class with the level `orionx-heald` will use (an unset class is *off*), and a **Nebula warm-up** card that says whether the warm-up runs at every boot and when it last ran. **Change in Cockpit** opens the Cockpit's Settings drawer, whose **Engine** group changes them (see [Where the Control Center's controls went](#where-the-control-centers-controls-went)).
#### Vantage: Network Terrain and Activity Explorer

Workbench → **Vantage** (or `orionx-osint --page network`; the Cockpit's Network tab has **Open Vantage**) is one page for the network this deck sits on. It used to be two Workbench tiles, *This network* and the *Attack Map*; the owner named the combined tool Vantage (#232). Its overview holds both, over one look-back window:

- **Terrain** — the passive picture described below: hosts, the local/internet split, protocol chatter, the neighbour table and the operator-initiated probes.
- **Activity** — the Attack Map, live from this deck's own event bus, embedded under the headline. **Activity full view ↗** in the header (or `orionx-osint --page pewpew`, the Cockpit's **Attack Map** button, F3) opens it at full size on its own page, `/pewpew/`, which links back to the Vantage overview. Changing the window on Vantage changes it for both parts.

Terrain shows what this deck has *passively* observed on the segment it is plugged into: the active host count, the local-vs-internet split of the traffic it heard, the neighbour (ARP/NDP) table with the hardware vendor from the IEEE OUI registry, and whether WPAD, NetBIOS/SMB, LLMNR, mDNS, LDAP, DHCP, SSDP/UPnP or IoT-looking chatter is present. The Cockpit's **Network** tab shows all of it too, with the same two probes (see [Cockpit tabs and settings](#cockpit-tabs-and-settings-formerly-the-control-center)), and LIVE's **NETWORK** panel carries the two headline lines. All three read `scripts/awareness/network_picture.py`, and a probe pressed in either place runs through the same posture gate, so they cannot disagree.

Read the labels literally. Every count is **observed by this deck** inside the window you pick (5 min to 6 h; the Cockpit uses 15 min): it is a sample of what spoke while the deck listened, not an inventory of the segment. Local vs internet is RFC 1918 classification of addresses, nothing more — there is no geolocation in the terrain or its data (the Activity part names a country for a public source only when the offline GeoIP database is installed, and otherwise labels it UNLOCATED). A vendor is a registry lookup of the 24-bit prefix; a randomised (locally administered) address has no vendor and the row says so. "IoT" is a heuristic from vendor prefixes and mDNS service names, labelled as such. Neighbour-table entries age by the kernel's rules, not by the window.

Zeek is optional. With it (Tier 1 or 2 starts the managed sensor; `sudo orionx-optional install zeek` installs it), the picture reads its `conn`, `dns`, `dhcp` and `ssdp` logs. Without it, the page falls back to the neighbour table and the OUI registry and names every degraded row: a sighting whose log was read and held nothing is **absent**; a sighting whose log is not available is **unknown**, never zero. Reads are bounded (tail-capped per log, 1.5 s budget for parsing the logs); when a cap bites, the counts are declared a lower bound, and when the time budget runs out before a log is read the row says *incomplete — time budget ran out after 1.5 s (read N of M conn.log lines)* rather than none. With Zeek installed but not running (Tier 0), the picture says so and how to start it, not that Zeek is absent. **Open Vantage** on the Cockpit's Network tab opens Vantage at the window the tab shows. Nothing in the passive picture transmits a frame.

**Gateway and upstream probes (active, operator-initiated).** Beneath the passive picture, under **Operator-initiated**, two buttons run the page's only active checks. Neither runs on page load or on a timer; each card says exactly what pressing it sends. **Ask the gateway** sends an SSDP M-SEARCH for a UPnP Internet Gateway Device on this segment only (multicast 239.255.255.250:1900, TTL 2, 2 s listen), fetches the device description from the address the gateway names (only if it is a local RFC 1918 / link-local address; anything else is listed as not followed), and asks it `GetExternalIPAddress` and `GetCommonLinkProperties`. Friendly name, manufacturer, model, external IP and link rates are shown labelled **reported by the gateway, not measured**: they are the router's claims about itself. If nothing answers, the card says the gateway did not answer, which is the absence of an answer and not evidence about the gateway (UPnP is often switched off). **Probe upstream** reaches the internet, so it is a **probe, posture-gated**: it passes the same check GODSEYE does, and at Tier 2, with an unknown posture or with no default route it does not run. The card shows the refusal instead: the posture, the hosts it would have contacted, what still works and the remedy. When allowed, it compares the system resolver with an unfiltered resolver reached directly (1.1.1.1, fallback 9.9.9.10) on three names with fixed, published addresses plus a name under `.invalid` that cannot exist; fetches `http://cp.cloudflare.com/generate_204` (anything but an empty 204 means a captive portal or interception); and tries one TCP connection each to ports 22, 53, 80, 443, 853 and 8080 on hosts known to listen there. A timeout while other ports connect is reported as possible blocking. When nothing connects at all, it says there may be no path out, not that ports are blocked.

### GODSEYE (globe)

GODSEYE (Apache-2.0, vendored at a pinned upstream commit under `/opt/orionx/osint/godseye/`) is a 3-D globe of live public feeds — aircraft, satellites, seismic events, weather, hazards. **It needs the internet.** It caches nothing, every layer is a live third-party request, and roughly fifteen of its feeds pass through public relays that see this deck's address and the exact question asked. So the menu entry opens a **preflight** page, not the globe: it names every layer that is dead in this build and every host the globe would contact (the full inventory is `/opt/orionx/osint/godseye/HOSTS.txt`). `orionx-osint` refuses to serve the globe at all — HTTP 503 with a page saying what is off, why it matters, what still works and the remedy — at a raised threat posture or when the deck has no default route. Layers that need upstream's Node backend or an API key are compiled out and say so; no credential ships in the image. If reaching out is appropriate, lower the posture in the Cockpit → **Settings** (F2) → **Threat posture**.

### DJ Deck (optional music)

**Orion-X DJ Deck** (`orionx-dj`, or `orionx-music` from a terminal) is a generative music bed for long shifts. It is **off by default by construction**: no service and no autostart entry exist, so it plays only when you open the DJ Deck or run `orionx-music play`. R.A.I.N. mutes it *before* every alert cue, so a tone is never covered, and a music failure can never affect the tone. `orionx-music status` reports what the audio path can do, `orionx-music render out.wav` works with no sound device, and settings live in `~/.config/orionx/music.json`.

## 8. Nebula AI

Nebula is Orion-X's on-device assistant: ollama serving **Qwen3.5-2B** (a 1.4 GB open-weight language model, stored in a compact "Q4_K_M" form), run by `nebula-runtime.service`. It answers questions, explains tool output, and can call a fixed set of local tools.

**Licence: Apache-2.0.** Alibaba Cloud's Qwen team publishes Qwen3.5-2B under the **Apache License, Version 2.0**, which allows use at work as well as at home. The licence and a NOTICE naming the exact file shipped (its source and SHA-256) are in `/opt/orionx/nebula/models/` and in [`/usr/share/doc/orionx/licenses/Qwen3.5-2B/`](licenses/Qwen3.5-2B/LICENSE) (upstream: <https://huggingface.co/Qwen/Qwen3.5-2B/blob/main/LICENSE>). Orion-X v3.0.0 to v3.2.0 shipped Qwen2.5-3B-Instruct, which is under the Qwen Research License (research and evaluation use only, [#224](https://github.com/jarocki/orion/issues/224)); v3.5.0 replaces it ([#247](https://github.com/jarocki/orion/issues/247)). On the reference deck the new model gives its first word in about 14 s instead of 31 s and loads in 1.5 GB instead of 2.2 GB.

**What "local" means here.** The model and everything you type stay on this machine: ollama listens on `127.0.0.1:11434` only, `nebula-runtime.service` pins it to loopback at the kernel (`IPAddressDeny=any`, `IPAddressAllow=localhost`), and its AppArmor profile confines what it can touch on disk (model files read-only, no writes to your home directory, no launching of system programs). Nebula never needs the internet. Network egress is **not** blocked by policy, though — on a disconnected deck nothing can leave; on a connected deck treat ollama like any other local service.

**When it starts.** `nebula-runtime.service` is enabled at boot, after `nebula-integrity-check.service` has verified the model's SHA-256 against `MANIFEST.sha256`. The model itself is loaded into memory on the first question (or when you warm it up: **Warm up now** in the Cockpit's **Settings → Engine**, or `nebula warmup`), which can take a few minutes on a 4 GB machine — a red or amber Nebula light before you have asked anything is normal.

### What Nebula knows

The model on its own knows general forensics, but nothing about Orion-X: measured on 2026-12-07, every candidate model answered 0 of 30 questions this guide answers, and invented commands instead. So Nebula answers Orion-X questions from the **Orion handbook**, an index of this guide built when the image is built:

- **Where it comes from.** `/opt/orionx/nebula/handbook.sqlite` is made from this guide (`/usr/share/doc/orionx/User_Guide.md`) by `scripts/nebula/handbook.py` during the ISO build. Every section becomes one or more passages, and every command in the [Command Reference](#command-reference) becomes its own passage together with the sentences of this guide that describe it. It is rebuilt on every build, never edited by hand, and read-only on the deck; it records which guide it was built from, and the image's content check fails if the two disagree.
- **How it is used.** For each question you ask (`nebula chat`, the Cockpit's **Ask Nebula** pane, `nebula ask`), Nebula looks up the three passages that best match your words and puts them in front of the model with an instruction: answer from them, copy commands exactly, name the section, and reply **"Not in the Orion handbook."** when they do not cover an Orion-X question. General forensics questions are still answered from the model's own knowledge. Three passages is a speed choice: on the reference deck reading them is most of the wait before the first word.
- **What it does not know.** Anything not in this guide: the `--help` text of the tools, your evidence, or what happened on this deck (for that, Nebula calls its [MCP tools](#mcp-tools)). It is a small model and can still be wrong; check a command against this guide before running it as root.
- **If the index is missing,** chat still works without it and says so: `nebula chat` prints a warning naming the reason.

To see what the handbook returns for a question, without the model: `python3 /opt/orionx/scripts/nebula/handbook.py search /opt/orionx/nebula/handbook.sqlite "your question"`.

### Using Nebula

From the Cockpit's **Nebula AI** tab: check runtime and integrity status, chat in the **Ask Nebula** pane, and see the MCP tools it can call. To preload the model, press **Warm up now** in the Cockpit's Settings drawer (F2 → Engine), or run `nebula warmup`; the **at boot** switch beside it does it at every boot. Each run's outcome is announced on the event bus. Good first questions: "What does this tshark output mean?" (paste it), or "Summarise ~/Analysis/pcaps/synthetic-sample.pcap" (Nebula calls `pcap_analyze` for you).

Start, stop or restart the runtime from a terminal. `nebula stop` unloads the model from memory first, then stops the runtime and the warm-up unit, and says how much memory came back; nothing restarts it until you run `nebula start` (or reboot):

```bash
nebula stop                                 # unload the model, stop the runtime
nebula start                                # start it again
systemctl status nebula-runtime.service
sudo systemctl restart nebula-runtime.service
```

From a terminal:

```bash
nebula status                  # runtime status (add --json for machine-readable)
nebula stop                    # unload the model from RAM and stop the runtime
nebula start                   # start the runtime again (load the model: nebula warmup)
nebula chat                    # interactive chat
nebula chat --session triage   # named session
nebula tools                   # list available MCP tools (add --json)
nebula tools --serve           # run the MCP tool server on stdio (for other clients)
```

### MCP Tools

Nebula reaches the system through an MCP tool server. The twelve tools available in this release:

`nebula_status`, `systemctl_status`, `list_connections`, `wg_show`, `tshark_summary`, `pcap_analyze`, `artifact_analyze`, `oast_extract`, `oast_decode`, `oast_analyze`, `nucleotide_lookup`, `nucleotide_fingerprint`

(`nebula tools` prints the current list with one-line descriptions.)

Every call is schema-validated, executed argv-only (no shell), subject to a timeout, and audited to `/var/log/orionx/nebula-mcp.log`.

![Nebula runs on-device; tools reach the model through MCP](images/orionx-nebula-mcp.svg)

*Figure: Nebula runs on-device; tools reach the model through MCP.*

### go-roast: OAST Triage

`roast` (go-roast, at `/usr/local/bin/roast`) works with Interactsh out-of-band application security testing (OAST) callback domains: it extracts them from logs, decodes the machine-id / pid / timestamp metadata they embed, and clusters them into campaigns.

```bash
roast extract -f /var/log/nginx/access.log -o table   # find OAST domains in a log
roast decode  -f domains.txt -o json                  # decode embedded metadata
roast analyze -f domains.txt -o csv                   # cluster into campaigns
cat access.log | roast extract                        # reads stdin when -f is omitted
roast mcp                                             # stdio MCP server
roast serve                                           # local web UI
```

Subcommands: `extract`, `decode`, `analyze` (input from stdin or `-f FILE`; output `-o json|csv|table`), `mcp`, `serve`. The same three analyses are exposed to Nebula as `oast_extract`, `oast_decode` and `oast_analyze`.

### Pivotglass: Adversary-Infrastructure Hunting

Pivotglass is an AI-augmented framework for hunting, pivoting on, and discovering adversary infrastructure, indicators and TTPs. It keeps every investigation in a workspace with evidence, provenance and a relationship graph, can export STIX 2, and — importantly for a deck that is often disconnected — ships a **complete offline learning investigation** that needs no API key, model, account or network.

Launch it from **Applications → Orion → Pivotglass**, or from a terminal:

```bash
ap            # local browser cockpit at http://127.0.0.1:8765 (same as: ap web)
ap tui        # full-screen terminal deck
ap basic      # direct use → set → run module console
ap --version
```

Your first investigation, fully offline — type this at the Pivotglass command prompt (the command box in the browser page that `ap` opens, or the `ap>` prompt of `ap basic` in a terminal):

```text
workspace learn first-case
```

The browser interface listens only on the local machine. (The tool is called `ap` after its package name, *adversary pursuit*; `pivotglass` runs the same launcher.) Workspaces and configuration live in `~/.ap/` (on the live system they do not survive a reboot — export what you need). Optional intelligence modules (VirusTotal, Shodan, GreyNoise, OTX, urlscan, crt.sh, …) activate when you add keys and have connectivity; nothing is required for local pivoting. Exposing Pivotglass hunts to Nebula as MCP tools is a planned follow-up.

## 9. Forensic Evidence Collection

Some third-party acquisition tools mentioned below may not be present on every Orion-X build. Check before you rely on one: `command -v avml dc3dd dcfldd ewfacquire`.

### Memory Acquisition

Memory acquisition is critical for capturing volatile system state. Orion-X includes several methods:

#### For Linux Target Systems

1. Use the AVML tool (may not be present on this build — check with `command -v avml`):
   ```bash
   sudo avml /path/to/output.raw
   ```

2. Use the LiME kernel module (for kernel-specific acquisition):
   ```bash
   sudo insmod lime.ko "path=/path/to/output.lime format=lime"
   ```

#### For Windows Target Systems

- Run DumpIt.exe or WinPmem from a USB drive on the target
- Copy the resulting memory dump to Orion-X for analysis with Volatility 3

#### Memory Acquisition Best Practices

- Always acquire memory before any other actions that might alter system state
- Document the system time and acquisition time for proper timeline correlation
- Use write blockers when possible to prevent accidental writes to evidence
- Verify integrity by calculating hash values immediately after acquisition

### Disk Imaging

To create forensic images of storage devices:

1. Identify the target disk:
   ```bash
   sudo fdisk -l
   ```

2. Create a bit-by-bit copy with dd:
   ```bash
   sudo dd if=/dev/sdX of=/path/to/image.dd bs=4M status=progress
   ```

3. For enhanced logging and verification, use dc3dd:
   ```bash
   sudo dc3dd if=/dev/sdX of=/path/to/image.dd hash=sha256 log=/path/to/acquisition.log hlog=/path/to/image.dd.hash
   ```

4. With dcfldd (may not be present on this build — check with `command -v dcfldd`):
   ```bash
   sudo dcfldd if=/dev/sdX of=/path/to/image.dd bs=4M hash=sha256 hashlog=/path/to/hash.log
   ```

5. For E01 format imaging, use ewfacquire (may not be present on this build — check with `command -v ewfacquire`):
   ```bash
   sudo ewfacquire -t /path/to/image.E01 /dev/sdX
   ```

### Network Traffic Capture

Network traffic capture can reveal communication patterns, malware command and control, and data exfiltration. Replace `IFACE` with your interface (e.g. `enp2s0` / `wlp3s0` — check `ip link`).

**The bounded way (recommended).** On the Cockpit's **Network** tab, **Start** next to an interface runs `sudo orionx-capture start IFACE` in a terminal. That starts a ring of capture files with a size cap *and* a time limit, announced on the event bus, so a capture can never fill the deck's memory. **Stop** ends it early. The capture files belong to root (`/var/lib/orionx/capture/IFACE/`): they are the deck's evidence. **Copy to ~/Captures** runs `sudo orionx-capture export IFACE`, which copies the newest file into your own `~/Captures` (mode 0600). It refuses, with the numbers, if your home directory cannot hold the copy; on a live USB your home directory is in RAM. **Open in Wireshark** then opens that copy as you, with no root. The same steps from a terminal:

```bash
sudo orionx-capture start IFACE          # bounded: --duration, --files, --max-file-mb
orionx-capture status                     # what is running and its limits
sudo orionx-capture stop IFACE
sudo orionx-capture export IFACE          # newest ring file -> ~/Captures/
wireshark -r ~/Captures/IFACE_*.pcapng
```

**By hand**, when you need tcpdump's filters directly:

1. List available network interfaces:
   ```bash
   ip link
   ```

2. Capture traffic with tcpdump:
   ```bash
   sudo tcpdump -i IFACE -w /path/to/capture.pcap
   ```

3. Apply filters to focus on specific traffic:
   ```bash
   # Capture HTTP traffic
   sudo tcpdump -i IFACE -w /path/to/http.pcap port 80 or port 443

   # Capture DNS traffic
   sudo tcpdump -i IFACE -w /path/to/dns.pcap port 53

   # Capture traffic to/from a specific host
   sudo tcpdump -i IFACE -w /path/to/host.pcap host 192.168.1.10
   ```

4. Use Wireshark for real-time traffic analysis:
   ```bash
   sudo wireshark
   ```

### Log Collection

System logs contain valuable forensic information:

1. Collect standard Linux logs:
   ```bash
   sudo tar czf /path/to/linux_logs.tar.gz /var/log
   ```

2. Extract Windows event logs:
   ```bash
   # Mount the Windows partition
   sudo mount /dev/sdXN /mnt

   # Copy event logs
   sudo cp /mnt/Windows/System32/winevt/Logs/*.evtx /path/to/windows_logs/
   ```

3. Collect application logs:
   ```bash
   # Web server logs
   sudo cp -r /var/www/logs /path/to/web_logs

   # Database logs
   sudo cp -r /var/lib/mysql/logs /path/to/db_logs
   ```

4. Create a timestamped log summary:
   ```bash
   sudo find /var/log -type f -exec ls -la {} \; > /path/to/log_inventory.txt
   ```

### Chain of Custody Documentation

Maintaining chain of custody is essential for evidence integrity:

1. Document each acquisition with:
   - Date and time of collection
   - System identifiers (hostname, serial number)
   - Evidence description
   - Hash values for verification
   - Names of personnel involved

2. `artifact-analyzer.py` writes a chain-of-custody document alongside every analysis run, so analyzing an artifact also records it:
   ```bash
   python3 /opt/orionx/scripts/artifact-analyzer.py /path/to/artifact -o /path/to/output_dir
   ```

3. For manual documentation, create custody forms:
   ```bash
   # Generate custody form template
   echo "CHAIN OF CUSTODY" > custody_form.txt
   echo "Date: $(date)" >> custody_form.txt
   echo "Evidence: [Description]" >> custody_form.txt
   echo "Hash: $(sha256sum /path/to/evidence)" >> custody_form.txt
   echo "Collector: [Name]" >> custody_form.txt
   ```

4. Store chain of custody documentation with the evidence it describes

## 10. Artifact Analysis

The Orion-X analysis scripts live in `/opt/orionx/scripts/` and are symlinked into `/usr/bin/`, so `artifact-analyzer.py`, `storyboard-gen.py` and `pcap-analyzer.py` can be run by name from any directory. The Cockpit's **Orion Tools** tab offers the artifact and PCAP analyzers with a file picker.

### Using artifact-analyzer.py

Orion-X includes a powerful artifact analysis automation tool:

1. Basic usage:
   ```bash
   artifact-analyzer.py /path/to/artifact_file -o /path/to/output_dir
   ```

2. With explicit artifact type specification:
   ```bash
   artifact-analyzer.py /path/to/artifact_file -t memory -o /path/to/output_dir
   ```

3. Uploading results to an artifact vault:
   ```bash
   artifact-analyzer.py /path/to/artifact_file --upload --vault-url https://vault.example.com --vault-token your_token
   ```

4. The script will:
   - Identify the artifact type if not specified (`-t` accepts `memory`, `disk`, `network`, `log`)
   - Generate a chain of custody document
   - Run appropriate analysis tools
   - Create summary reports
   - Optionally upload results

### Memory Analysis

For detailed memory analysis:

1. Using Volatility 3:
   ```bash
   # List available plugins
   vol -h

   # List running processes
   vol -f /path/to/memory.raw windows.pslist

   # Network connections
   vol -f /path/to/memory.raw windows.netscan

   # Command history
   vol -f /path/to/memory.raw windows.cmdline
   ```

2. Using the artifact analyzer (automates multiple plugins):
   ```bash
   artifact-analyzer.py /path/to/memory.raw -t memory
   ```

3. Review key indicators in memory:
   - Unusual processes or services
   - Suspicious network connections
   - Injected code or hidden DLLs
   - Evidence of credential theft
   - Registry artifacts in memory

### Disk Analysis

For analyzing disk images:

1. Using The Sleuth Kit tools:
   ```bash
   # List partitions
   mmls /path/to/disk.img

   # Browse filesystem (offset from mmls)
   fls -o 2048 /path/to/disk.img

   # Extract files
   icat -o 2048 /path/to/disk.img [inode] > extracted_file
   ```

2. Mount disk image for analysis:
   ```bash
   # Create a loopback device
   sudo losetup -f -P /path/to/disk.img

   # Find the assigned device
   losetup -a

   # Mount the partition
   sudo mount /dev/loop0p1 /mnt
   ```

3. Use automated analysis:
   ```bash
   artifact-analyzer.py /path/to/disk.img -t disk
   ```

4. Carve strings and patterns with `binwalk` or `strings` (`bulk_extractor` is **not** on the image):
   ```bash
   strings -n 8 /path/to/disk.img | grep -i -E "http://|https://|@" | head
   ```

### Network Analysis

For analyzing network captures:

1. Basic analysis with tshark:
   ```bash
   # Protocol hierarchy statistics
   tshark -r /path/to/capture.pcap -q -z io,phs

   # HTTP requests
   tshark -r /path/to/capture.pcap -Y "http.request" -T fields -e http.host -e http.request.uri

   # DNS queries
   tshark -r /path/to/capture.pcap -Y "dns" -T fields -e dns.qry.name
   ```

2. Using Wireshark for visual analysis:
   ```bash
   wireshark /path/to/capture.pcap
   ```

3. Quick triage with the Orion-X PCAP analyzer (also in the Cockpit's Orion Tools tab and as the Nebula tool `pcap_analyze`):
   ```bash
   pcap-analyzer.py --help
   pcap-analyzer.py /path/to/capture.pcap
   ```

4. Using Zeek for protocol analysis (`zeek` and `zeek-cut` are on the image, installed under `/opt/zeek`). Zeek writes one log per protocol (`conn.log`, `dns.log`, `http.log`, …) into the current directory: At threat-posture Tier 1 and above the deck runs Zeek itself: `orionx-postured` starts `orionx-zeek@<iface>` on every interface that is up or carries traffic and its logs land in `/var/log/zeek/<iface>/` (rotated hourly into `archive/`, kept under 64 MB and 24 h per interface); at Tier 0 nothing runs Zeek until you press **Start** on its tile in Orion Tools → Sensors, or run it yourself.
   ```bash
   mkdir zeek-out && cd zeek-out
   zeek -r /path/to/capture.pcap
   zeek-cut id.orig_h id.resp_h id.resp_p < conn.log | sort | uniq -c | sort -rn | head
   ```

5. Automated network analysis:
   ```bash
   artifact-analyzer.py /path/to/capture.pcap -t network
   ```

### Log Analysis

For analyzing log files:

1. Basic analysis with Unix tools:
   ```bash
   # Search for errors
   grep -i "error\|fail\|critical" /path/to/logfile.log

   # Extract timestamps with context
   grep -A 2 -B 2 "2023-01-01" /path/to/logfile.log
   ```

2. Using the log analyzer component:
   ```bash
   artifact-analyzer.py /path/to/logfile.log -t log
   ```

3. Windows event log analysis with evtxexport (may not be present on this build — check with `command -v evtxexport`):
   ```bash
   # Convert to XML for easier parsing
   evtxexport /path/to/Security.evtx > security.xml

   # Search for specific event IDs
   grep -A 10 -B 2 "EventID>4624" security.xml
   ```

4. Timeline creation from logs:
   ```bash
   storyboard-gen.py -i /path/to/logs/ -o timeline.html
   ```

### Detection and Classification Tools

- **suricata** — network intrusion detection system. **A curated ET-Open ruleset ships on the image** at `/var/lib/suricata/rules/suricata.rules`: about 3,200 signatures — the ET-Open `scan`, `attack_response`, `exploit`, `dos`, `shellcode` and `current_events` categories plus Debian's protocol-event rules — chosen so Suricata fits a 2 GB deck. The set is vendored into the Orion-X source tree and refreshed by a reviewed commit (upstream publishes one rolling daily tarball), so a given release always carries the same rules; the upstream tarball's SHA-256 and date, the category list, signature count, the count the engine loaded at build time and the licence (BSD) are recorded in `/var/lib/suricata/rules/orionx-rules.provenance.txt`. The service is installed but held back until the enable file exists; threat-posture Tier 1, or **Start** on the Suricata tile in Orion Tools → Sensors, creates it and starts the engine for you. By hand (outside `orionx-postured`, which will not stop it again until the tier or the tile asks it to):
  ```bash
  sudo touch /var/lib/suricata/orionx-enabled      # allow the service to start
  sudo systemctl start suricata                    # live monitoring; alerts: sudo journalctl -u suricata -f
  sudo journalctl -u suricata -b | grep 'rules successfully loaded'   # confirm the shipped set loaded
  ```
  The **full** ET-Open feed (~52,000 signatures, including the large `malware` and `web_specific_apps` sets) is an opt-in that needs network access and several hundred MB more RAM — it exhausted a 2 GB deck, which is why it is not the default:
  ```bash
  sudo orionx-freshen-suricata                     # network: REPLACES the shipped subset with the full feed
  ```
  Or run it once over a capture file instead of live traffic (the shipped rules apply):
  ```bash
  sudo suricata -r /path/to/capture.pcap -l /path/to/output_dir
  ```
  Alerts land in `/var/log/suricata/` (`fast.log`, `eve.json`) and the journal. At threat-posture Tier 1 and above, `orionx-postured` tails `eve.json` and publishes each alert to the event bus (with its MITRE ATT&CK technique where one is mapped), so R.A.I.N. sounds it and the Cockpit shows it. Tier 1 also starts Zeek (`orionx-zeek@<iface>`, one instance per interface that is up or carries traffic, logs in `/var/log/zeek/<iface>/`) and ingests its `notice.log`, `weird.log` and `conn.log`; the Zeek sensor never makes an outbound connection of its own.
- **yara** — pattern matching against files, disk images and memory dumps. **No rules ship on the image**: `/opt/orionx/yara/` holds only a README and a lock file until you fetch rulesets (network). Scanning takes a rules *file* first, then the target:
  ```bash
  sudo orionx-freshen-yara                         # network: git-clones four rulesets into /opt/orionx/yara/rules-*/
  ls /opt/orionx/yara/                             # rules-yara-rules/ rules-reversinglabs/ rules-binaryalert-managed/ rules-didierstevens/
  yara -r /opt/orionx/yara/rules-yara-rules/index.yar /path/to/suspect_dir
  ```
  `-r` recurses into the target directory. `index.yar` is the Yara-Rules project's aggregate file (it `include`s the whole set); any single `.yar` file under a `rules-*/` directory works the same way. See `/opt/orionx/yara/README.md` for the ruleset sources and licences.
- **capa** — identifies capabilities in executables. It runs from its own Python virtual environment:
  ```bash
  /opt/orionx/venv/re/bin/capa /path/to/sample.exe
  ```
- **roast** — OAST callback-domain triage; see [go-roast](#go-roast-oast-triage).
- **nucleotide** — attributes observed HTTP requests to the *Nuclei* scanner templates that produced them, grades each match (`weak` / `medium` / `strong`), and builds portable threat-actor behaviour fingerprints. A lookup table covering the full nuclei-templates catalogue is built into the image at `/opt/orionx/nucleotide/lookup.json`, with matching Snort/Suricata rules under `/opt/orionx/nucleotide/snort/`, so attribution works offline.

  Attribute one or more URLs (arguments or stdin):
  ```bash
  nucleotide lookup /opt/orionx/nucleotide/lookup.json https://victim.example/wp-content/plugins/akismet/readme.txt
  ```
  Stream a web log into the event bus — every UNIQUE attribution becomes an event, so R.A.I.N. sounds it and the Cockpit shows it (`--dry-run` prints instead of publishing):
  ```bash
  awk '{print $7}' /var/log/nginx/access.log | orionx-nucleotide-watch --min-quality medium
  ```
  Fingerprint an actor from a batch of observed events, then compare or match against a saved fingerprint:
  ```bash
  nucleotide fingerprint events.jsonl --lookup /opt/orionx/nucleotide/lookup.json --actor-id case-2026-001 --out actor.yml
  nucleotide compare ref-actor.yml actor.yml
  ```
  Rebuild the lookup table when you have network access: `nucleotide build --out /opt/orionx/nucleotide/lookup.json`. Nebula can call it too, via the `nucleotide_lookup` and `nucleotide_fingerprint` MCP tools.

## 11. Timeline Generation

### Using storyboard-gen.py

Orion-X includes a tool for creating chronological timelines from multiple sources:

1. Basic usage:
   ```bash
   storyboard-gen.py -i /path/to/logs/ -o timeline.html
   ```

2. Specifying case information:
   ```bash
   storyboard-gen.py -i /path/to/logs/ -o timeline.html -c "Ransomware Incident" -id "CASE-2025-001" -a "Investigator Name"
   ```

3. Generating a text report instead of HTML:
   ```bash
   storyboard-gen.py -i /path/to/logs/ -o timeline.txt -f text
   ```

### Working with Multiple Log Sources

To combine multiple log sources into a coherent timeline:

1. Collect logs from various sources:
   - Web server logs
   - Authentication logs
   - Firewall logs
   - Application logs
   - Windows event logs

2. Place them in a common directory structure:
   ```text
   /case/logs/
   ├── web/
   │   ├── access.log
   │   └── error.log
   ├── firewall/
   │   └── fw.log
   ├── windows/
   │   ├── security.evtx
   │   └── system.evtx
   └── auth.log
   ```

3. Generate a comprehensive timeline:
   ```bash
   storyboard-gen.py -i /case/logs/ -o /case/timeline.html
   ```

4. The storyboard generator will:
   - Parse plain-text, CSV, JSON and XML logs automatically (each file becomes a *source*)
   - Extract timestamps and normalize them
   - Deduce a severity (info / warning / error / critical) from keywords or a severity column
   - Sort events chronologically

### Visualizing the Timeline

The output is a **static** report — there is nothing to click, sort or search in it, which also means it opens anywhere and prints cleanly:

1. HTML (`-o timeline.html`): a case header (name, ID, analyst, date range, event count) followed by every event in time order, each row showing time, source file and description, colour-coded by severity. Open it in Firefox (`firefox timeline.html`) and use **Print → Save to PDF** for reporting.

2. Text (`-f text -o timeline.txt`): the same content as plain text, for pasting into a Matrix room or a ticket.

3. To narrow the view, narrow the input: point `-i` at a sub-directory or a single file, or pre-filter with `grep` into a working directory and run the generator on that.

4. Export the underlying events for other tools by keeping your normalized logs alongside the report; the generator does not write CSV itself.

## 12. Data Management

### Local Storage Options

For managing collected evidence and analysis results:

1. External storage devices:
   ```bash
   # List available devices
   sudo fdisk -l

   # Mount an external drive (lsblk shows it; the laptop's own disk is the large one — leave it alone)
   sudo mkdir -p /mnt/external
   sudo mount /dev/sdX1 /mnt/external

   # Copy evidence to external storage, then unmount before you shut down
   cp -r /path/to/evidence/ /mnt/external/
   sudo umount /mnt/external
   ```
   In the default amnesic mode this is the **only** way anything survives power-off — analysis output, `~/Analysis/`, Pivotglass workspaces in `~/.ap/`, and any logs you want to attach to a bug report.

2. RAM disk for temporary storage:
   ```bash
   # Create a RAM disk (1GB)
   sudo mkdir -p /mnt/ramdisk
   sudo mount -t tmpfs -o size=1024m tmpfs /mnt/ramdisk
   ```

3. Encrypted containers for sensitive data:
   ```bash
   # Create a 1GB encrypted container
   dd if=/dev/urandom of=/path/to/container.img bs=1M count=1024
   sudo cryptsetup luksFormat /path/to/container.img
   sudo cryptsetup luksOpen /path/to/container.img secure_data
   sudo mkfs.ext4 /dev/mapper/secure_data
   sudo mount /dev/mapper/secure_data /mnt/secure
   ```

### Uploading to Artifact Vault

An "artifact vault" is whatever central evidence server your team runs; Orion-X does not ship one, and nothing is uploaded unless you pass `--upload`. The analyzer takes the vault address and token from two environment variables (or the `--vault-url` / `--vault-token` flags); there is no configuration file.

1. Configure the vault connection for this terminal session:
   ```bash
   export ORIONX_VAULT_URL="https://vault.example.com"
   export ORIONX_VAULT_TOKEN="your_vault_token"
   ```

2. Upload after analysis:
   ```bash
   artifact-analyzer.py /path/to/artifact --upload
   ```
   Note: in this release the analyzer validates the settings and logs the upload target, but the transfer itself is a stub — use the `curl` form below (or your vault's own client) to actually move data.

3. Manual upload with curl:
   ```bash
   # Upload a file to the vault API
   curl -X POST -H "Authorization: Bearer $ORIONX_VAULT_TOKEN" \
        -F "file=@/path/to/evidence.dd" \
        -F "metadata={\"case\":\"CASE-2025-001\",\"type\":\"disk\",\"hash\":\"$(sha256sum /path/to/evidence.dd | cut -d' ' -f1)\"}" \
        "$ORIONX_VAULT_URL/api/artifacts/upload"
   ```

### Data Security Considerations

When handling forensic data:

1. Sanitize destination media:
   ```bash
   # Securely wipe a device
   sudo dd if=/dev/urandom of=/dev/sdX bs=4M status=progress
   ```

2. Verify data integrity with hashes:
   ```bash
   # Generate hash before transfer
   sha256sum /path/to/evidence.dd > evidence.dd.sha256

   # Verify after transfer
   sha256sum -c evidence.dd.sha256
   ```

3. Encrypt sensitive data during transfer:
   ```bash
   # Create encrypted archive
   tar czf - /path/to/evidence/ | gpg -c > evidence.tar.gz.gpg
   ```

4. Implement secure deletion when needed:
   ```bash
   # Securely delete files
   shred -u /path/to/sensitive_file
   ```

5. Maintain backup copies of critical evidence
6. Document all data handling in chain of custody records

## 13. Customization

### Switching Visual Themes

Orion-X has two desktop themes for different operational contexts, and switching changes five things at once: the wallpaper (Phoenix amber ↔ cyan Neon phoenix), the GTK accent colour (selections, progress bars, suggested buttons), the window frames, the terminal palette and transparency, and the bash prompt colour.

1. Using the theme toggle script (also **Toggle theme** in the Cockpit's **Settings** drawer, under Display):
   ```bash
   toggle-theme.sh
   ```

2. The script will:
   - Switch between the dark/amber and green themes (remembered in `~/.orionx_theme`)
   - Set the GTK theme, window-frame theme and compositor opacity, and read each back from xfconf
   - Write the xfce4-terminal palette and the bash prompt accent, and set the theme's wallpaper on every backdrop xfdesktop registered
   - Report every item as OK or FAILED with the remedy; `toggle-theme.sh --status` repeats the check later
   - **Already-open terminal windows keep their old colours** — xfce4-terminal reads its settings only when a window is created. The Cockpit's Toggle theme button opens a new terminal for you, showing the report; from a shell, open a new window.

3. Theme use guidelines:
   - Dark/amber scheme: Default for normal operations
   - Green scheme: Typically used for secure or root operations
   - Visual distinction helps prevent accidental execution of commands in the wrong context

### Visual Identity

Orion-X ships with a coherent visual identity across the boot chain and desktop:

- **Plymouth splash** — "Orion-X Phoenix" theme on kernel handoff
- **Boot menu** — plain, readable GRUB menu on UEFI; themed isolinux menu on BIOS
- **Login screen** — LightDM greeter with the Phoenix backdrop, Hack 11 font (seen only after you log out)
- **XFCE desktop** — `Orion-X-Cyberdeck` GTK theme (Adwaita-dark fork with Phoenix red-orange `#FF5722` accent)
- **Icons** — `Orion-X-Icons` (Papirus-Dark inheritance)
- **Fonts** — Hack (MIT/Expat + Bitstream Vera licence) throughout; UI monospace Hack 11
- **Terminal** — xfce4-terminal defaults to Hack 12, dark background, Phoenix accent selection
- **MOTD** — ASCII wordmark on login

### Customizing Terminal Environment

You can customize the terminal for your workflow:

1. Edit your bash configuration:
   ```bash
   nano ~/.bashrc
   ```

2. Add custom aliases for common commands:
   ```bash
   # Add to ~/.bashrc
   alias ll='ls -la'
   alias memcheck='free -h'
   alias netcheck='ip a && ping -c 4 1.1.1.1'
   ```

3. Create custom functions:
   ```bash
   # Add to ~/.bashrc
   function analyze() {
     artifact-analyzer.py "$1" -o "./analysis_results"
   }
   ```

4. Set custom environment variables:
   ```bash
   # Add to ~/.bashrc
   export CASE_ID="CASE-2025-001"
   export INVESTIGATOR="Your Name"
   ```

5. Source the updated configuration:
   ```bash
   source ~/.bashrc
   ```

### Adding Custom Tools

You can extend Orion-X with additional tools:

1. Install additional packages. Prefer the [optional installers](#15-optional-installers) under `/opt/orionx/optional/` when one exists: each goes through the shared `orionx_apt_install` helper (root and network checked first, non-interactive, a clear error when offline). For a package no installer covers, read the plan before you accept it:
   ```bash
   sudo apt-get update                 # the image ships no package lists; the `update` command does this and shows the upgrade plan without applying it
   apt-get -s install package-name     # simulation: shows exactly what would be installed or changed
   sudo apt-get install package-name
   ```
   Keep in mind what you are installing into: on a live stick `/` is a RAM-backed overlay, so anything you install is gone at the next reboot unless a [persistence](#persistence-options) volume covers `/`, and every package upgraded in the running session replaces libraries under the desktop you are using. `sudo apt-get upgrade` is therefore a deliberate step, never part of a routine refresh. Display brightness needs no extra package: `xfce4-power-manager` ships since v3.1.1 and owns the Fn keys and `/sys/class/backlight`, so `brightnessctl` is unnecessary. If an install changes more than you expected, do not keep experimenting — run `sudo /opt/orionx/optional/apt-evidence.sh` (read-only; it bundles `/var/log/apt/history.log`, the simulations and the apt sources into `~/orionx-apt-evidence-<date>.tar.gz`) and attach the tarball to an issue.

2. Install Python packages (Debian 13 marks the system Python as externally managed, so use a virtual environment):
   ```bash
   python3 -m venv ~/venv
   ~/venv/bin/pip install package-name
   ```

3. Download and compile tools:
   ```bash
   git clone https://github.com/example/tool.git
   cd tool
   make
   sudo make install
   ```

4. Add custom scripts to your path:
   ```bash
   mkdir -p ~/bin
   cp your-script.sh ~/bin/
   chmod +x ~/bin/your-script.sh

   # Add to ~/.bashrc
   export PATH="$HOME/bin:$PATH"
   ```

5. Create desktop shortcuts for frequently used tools:
   ```bash
   # Create a .desktop file
   cat > ~/Desktop/custom-tool.desktop << EOF
   [Desktop Entry]
   Name=Custom Tool
   Comment=Description of your tool
   Exec=/path/to/your-tool
   Icon=utilities-terminal
   Terminal=false
   Type=Application
   Categories=Utility;
   EOF

   chmod +x ~/Desktop/custom-tool.desktop
   ```

6. Publish results to the event bus so R.A.I.N. and the Cockpit pick them up:
   ```bash
   orionx-event -s notice --source my-tool -c custom "scan of $TARGET finished"
   ```

## 14. Sample Data

The image ships a small set of **synthetic** samples — generated data with recognisable artefacts, not real evidence — in four sub-directories. The originals live under `/opt/orionx/data/samples/` (with a `SHA256SUMS`), and a working copy is placed in your home directory at first login:

```text
~/Analysis/
├── pcaps/      synthetic-sample.pcap, apt_malware_traffic.pcap
├── memory/     synthetic-mini.raw
├── logs/       synthetic-syslog.log, synthetic-events.csv, synthetic-events.json, synthetic-events.xml
└── firmware/   synthetic-firmware.bin
```

Each sub-directory has a `README.txt`; its **SYNTHETIC SAMPLES** section describes the files that ship (the older entries above it list public datasets that are *not* on the image). Work in `~/Analysis/` (it is yours to modify; in amnesic mode it is recreated fresh at every boot). **Public** samples are not on the image: `download-samples.sh` fetches them over the network into the directory you name with `--samples-dir`, and `--offline` writes a few extra synthetic placeholders there instead:

```bash
download-samples.sh --help
download-samples.sh --samples-dir ~/Analysis/public            # network: maccdc2012_sample.pcap, dns_local_lookup.pcap
download-samples.sh --offline --samples-dir ~/Analysis/extra   # no network: synthetic-traffic.pcap, synthetic-memdump.raw,
                                                               #   synthetic-web-access.log, mini_sample_SYNTHETIC.raw
```

The files named in those two comments exist **only** after you run the command; the examples below use what is on the image.

### Working with PCAP Samples

1. Location of sample PCAPs:
   ```text
   ~/Analysis/pcaps/          (originals: /opt/orionx/data/samples/pcaps/)
   ```
   Files: `synthetic-sample.pcap`, `apt_malware_traffic.pcap`

2. Analyzing sample PCAPs:
   ```bash
   # Using Wireshark
   wireshark ~/Analysis/pcaps/apt_malware_traffic.pcap

   # Using tshark
   tshark -r ~/Analysis/pcaps/apt_malware_traffic.pcap -Y "http"

   # Using the Orion-X PCAP analyzer
   pcap-analyzer.py ~/Analysis/pcaps/synthetic-sample.pcap
   ```

3. Extracting files from PCAPs:
   ```bash
   # Extract all HTTP objects
   tshark -r ~/Analysis/pcaps/apt_malware_traffic.pcap --export-objects http,./extracted_files
   ```

4. Practice exercises:
   - Identify malicious domains and IPs
   - Extract payloads and analyze them
   - Reconstruct the attack timeline
   - Identify lateral movement attempts

### Memory Dump Analysis

1. Location of memory dumps:
   ```text
   ~/Analysis/memory/         (originals: /opt/orionx/data/samples/memory/)
   ```
   File: `synthetic-mini.raw` — 1 KB: a PE (`MZ`) header followed by a repeated text pattern. It exercises the parsers and the analyzer; it is not a memory image, so Volatility's OS plugins find no kernel in it and stop with an "unsatisfied requirement" message.

2. Analyzing memory dumps:
   ```bash
   # Confirm the tools see the sample
   strings ~/Analysis/memory/synthetic-mini.raw | head -3
   vol -f ~/Analysis/memory/synthetic-mini.raw banners.Banners   # runs; finds no OS banner in synthetic data

   # Using the artifact analyzer
   artifact-analyzer.py ~/Analysis/memory/synthetic-mini.raw -t memory
   ```
   With a real dump: `vol -f memory.raw windows.info`, then `windows.pslist`, `windows.netscan`, `windows.cmdline` (§10).

3. Practice exercises (with a real dump from a lab machine):
   - Find hidden or injected processes
   - Analyze network connections
   - Extract authentication artifacts
   - Recover browser history from memory
   - Identify persistence mechanisms

### Firmware Analysis

1. Location of firmware samples:
   ```text
   ~/Analysis/firmware/       (originals: /opt/orionx/data/samples/firmware/)
   ```
   File: `synthetic-firmware.bin`

2. Basic firmware analysis:
   ```bash
   cd ~/Analysis/firmware

   # Identify firmware components
   binwalk synthetic-firmware.bin

   # Extract firmware contents
   binwalk -e synthetic-firmware.bin
   ```

3. Explore the extracted contents:
   ```bash
   cd _synthetic-firmware.bin.extracted
   ls -la
   ```

4. Practice exercises:
   - Locate hardcoded credentials
   - Identify outdated libraries with vulnerabilities
   - Find insecure configuration defaults
   - Examine startup scripts for security issues

### Log File Examples

1. Location of log samples:
   ```text
   ~/Analysis/logs/           (originals: /opt/orionx/data/samples/logs/)
   ```
   Files: `synthetic-syslog.log` (15 lines of Linux syslog: SSH accepts and failures, firewall blocks, cron, mesh and Matrix entries) and `synthetic-events.csv`, `synthetic-events.json`, `synthetic-events.xml` (the same seven events in each of the three structured formats the storyboard generator parses).

2. Analyzing various log types:
   ```bash
   # SSH brute-force in syslog
   grep -i "failed\|failure\|invalid user" ~/Analysis/logs/synthetic-syslog.log

   # Structured events
   head ~/Analysis/logs/synthetic-events.csv

   # Automated log analysis
   artifact-analyzer.py ~/Analysis/logs/synthetic-syslog.log -t log
   ```

3. Creating timelines from logs:
   ```bash
   # Generate one timeline from all four log files
   storyboard-gen.py -i ~/Analysis/logs/ -o ~/Analysis/attack_timeline.html
   ```

4. Practice exercises:
   - Identify attacker IP addresses and techniques
   - Trace the progression of an attack
   - Correlate events across multiple log sources
   - Extract indicators of compromise

## 15. Optional Installers

Some tools that would bloat the base ISO or need network access install after
boot. One command manages all of them, `orionx-optional` (DEC-PHASE13-057):

```bash
orionx-optional status                 # every tool, by group: installed, active, health, version
orionx-optional status --resolve       # also look up each download host (sends DNS queries)
sudo orionx-optional install clamav    # install one (needs network to its download source)
sudo orionx-optional uninstall clamav  # remove what that install added, and nothing else
```

`status` sends nothing on the network: it reports "online" from the routing table alone, so the Cockpit and the Workbench can poll it without announcing the deck. The download host is looked up only when you install, or when you ask with `--resolve`; a host that does not resolve is reported then.

The tools, grouped by what they are for:

| Group | Tool (id) | What it is | Size |
|---|---|---|---|
| Network & hunting | Zeek (`zeek`) | Network security monitor; also ships in the image, so this is the recovery path if that install failed | ~180 MB |
| | GeoIP (`geoip`) | DB-IP Lite country + ASN labels for the attack map | ~22 MB |
| | DuckDB (`duckdb`) | Faster engine for `orionx-logquery` on large captures | ~50 MB |
| Malware analysis | ClamAV (`clamav`) | Signature scanner with freshclam | ~250 MB |
| | FLOSS (`floss`) | Mandiant's obfuscated-string extractor | ~15 MB |
| | TrID (`trid`) | File type identification by binary signature | ~5 MB |
| | Ghidra (`ghidra`) | NSA reverse-engineering suite (pulls OpenJDK 21) | ~420 MB + JDK |
| Team comms | Element (`element`) | Matrix desktop client (matrix-commander, the CLI client, ships in the image) | ~200 MB |
| Deck: voice & peripherals | Piper voice (`piper-voice`) | Natural voice for R.A.I.N. narration (SHA-256-pinned model; the installer synthesises audio to prove it works) | ~63 MB model, >150 MB with onnxruntime |
| | Bluetooth (`bluetooth`) | bluez + blueman: turns the radio on, starts `bluetooth.service`; installs from a cache in the ISO when offline. Off again: `sudo rfkill block bluetooth` | ~10 MB |

**Status** needs no root. For each tool it reports one state: *not installed*
(with *needs network* and the reason when the download source is
unreachable), *working* (an install or uninstall in progress, step n of 5),
*installed*, *active* (its service is running: Zeek sensors, freshclam,
Bluetooth), *degraded* (installed but a health check fails: for example ClamAV
signatures older than 14 days, a GeoIP database older than two months), or
*failed* (the last install failed; the reason is the installer's first error
line, the log is named). `--json` gives the same for scripts.

**Install** checks the network first, records what is on the deck, runs the
tool's installer, checks the tool works, and writes down exactly what was
added (Debian packages, pip packages, files) in
`/var/lib/orionx/optional/<id>.json`. **Uninstall** removes only what that
record lists. It first asks apt what the removal would take and refuses if
that includes anything the install did not add. A tool that shipped in the
image, or was installed some other way, has no record and is never removed.
One action runs at a time; each one's full output is kept in
`/var/log/orionx/optional/`.

Every install and uninstall publishes to the event bus, so R.A.I.N. and the
Cockpit hear it: a start, then success or failure with the reason. A download
whose SHA-256 pin or repository signing key does not match is refused and
reported as **critical**, because that is what tampering looks like.

**In the Cockpit** (Orion Tools tab, top), the same tools appear grouped, one
tile each: a light and one word for its state (green ACTIVE or INSTALLED, amber
DEGRADED or a pulsing INSTALLING n/5, red FAILED, dark NOT INSTALLED), one line
saying why (the failing health check, the error, *needs network*, *shipped with
the image*), and the one button that state allows: **Install**, **Uninstall**,
**Retry** or **Details**. The action runs as root through polkit, with no
terminal. Until the first-boot wizard sets a password, polkit approves it
without asking (live-config's rule grants the live account every polkit
action). Once a password is set, polkit asks for it and remembers it for
about five minutes (see
[The Live Account and Administrator Rights](#the-live-account-and-administrator-rights)).
Cancelling that prompt changes nothing. Click a tile (or
Tab to it and press Enter) to select it; it is highlighted and the panel on the
right shows it: its state, its **Install**/**Uninstall**, **Pop out** and **Dismiss** buttons (at the top, so they are on screen at 1280×720), a progress bar, the step, the installer's live output
(*no output yet* before there is any), how the last run ended and the log file.
The panel keeps one size while an install runs, so nothing on the tab moves as
lines arrive. **Dismiss** hides it; the install keeps running and its tile and
LIVE's TASKS strip still show it, and clicking the tile brings the panel back
with the log so far. **Pop out** opens the same run in its own window (the same
log, not a copy); closing that window does not stop the install. A failed run's
message stays in the panel, in full in its tooltip, after you dismiss it and
after the toast is gone; every toast is also in `~/.cache/orionx/cockpit.log`.
Uninstall asks first and says how much it will remove. `orionx-cockpit --tab tools --focus <id>` opens it on one tool.

**At Tier 2.** The Workbench turns its off-deck links off at Tier 2, because reaching out from a network you have declared hostile tells that network the deck is there. Installs do the same thing, so at Tier 2 the line above the tools turns amber (*Tier 2: installs contact deb.debian.org from this network (asks first)*), and **Install**, **Retry** and **Download Samples** ask before they reach out, naming the host the installer contacts. They are not blocked: answer **OK** and the install runs. Below Tier 2 nothing extra is asked.

![Orion Tools tab](images/cockpit-tools.png)

*Figure: the top of Orion Tools at Tier 2: Sensors (Suricata and Zeek RUNNING on enp0s1 *by Tier 2 · Deception*, each with the one switch that applies), Services (the Nebula runtime RUNNING, the Workbench server STOPPED with Open), then the optional tools with ClamAV just installed and ACTIVE in the panel on the right. Zeek's Uninstall is greyed because it ships with the image (since this picture, a shipped Zeek is listed only under Sensors & services). From the v3.2.0 release-branch image (CI run 46104893241) booted in QEMU at 1280×720, 2026-11-28, with the four files fixed after that build (`suricata_capture.py`, `sections/ir.py`, `app.py`, `nebula/runtime_ctl.py`) copied in; the release ISO is built with them.*

![Orion Tools: guided actions and on this deck](images/cockpit-tools-deck.png)

*Figure: further down the same tab: Guided actions (5 of 5 ready, each with Run; Download Samples says it will download because the deck is online) and On this deck, the Workbench catalogue checked against the deck, here its Workbench pages group with Open. A tool missing from the deck would be listed as MISSING with its button disabled. From the v3.2.0 release-branch image (CI run 46104893241) booted in QEMU at 1280×720, 2026-11-28, with the four files fixed after that build (`suricata_capture.py`, `sections/ir.py`, `app.py`, `nebula/runtime_ctl.py`) copied in; the release ISO is built with them.*

The Orion Workbench's **Optional** section shows the same state, grouped the
same way, read-only: the web page never installs anything (a page on 127.0.0.1
is reachable by any browser tab). Its **Manage in Cockpit** button opens the
Cockpit on that tool.

The same directory holds one diagnostic, not an installer: `sudo /opt/orionx/optional/apt-evidence.sh` collects what apt did and would do on this deck (`/var/log/apt/history.log` and `term.log`, `apt-get -s install` and `apt-get -s upgrade` simulations, `apt-cache policy`, packages not in the `ii` state, the overlay's free space, the sources) into `~/orionx-apt-evidence-<date>.tar.gz`. It changes nothing — every apt call it makes is a simulation — and prints the tarball path last. Run it when a package install behaved unexpectedly and attach the tarball to the issue.

A second diagnostic, `sudo /opt/orionx/optional/deck-check.sh`, is the hardware boot test in one command: it records the versions, boot timing, the session checks the CI boot makes, the Nebula model answering one question (this loads the model for a few minutes), AppArmor denials, the narration timing test (it speaks three times; `--no-audio` skips it), the Cockpit's sources, Suricata memory, the log reports and the apt evidence, into `~/orionx-deck-check-<date>.tar.gz`. Since v3.5.0 it also judges the release: each change that needs a booted deck (the version on every tool, the User Guide icon, the Nebula model and its licence, the Orion handbook and Nebula's answers from it, the prompt-cache cap, Vantage, the Suricata start check, failed units, AppArmor denials, persistence) gets a line saying PASS, FAIL or SKIP with its reason, in `VERDICTS.txt` and at the end of the run; the exit code is 3 when any check failed. `--checks-only` runs just those checks (a few minutes), `--expect v3.5.0` fails unless the deck runs that release, and `--online` adds the YARA rules refresh, which needs the network. Persistence takes two runs: the first records the boot in `~/.local/state/orionx/deck-check-boots.log`; reboot with the same entry and run it again, and that record surviving is the PASS. The record also notes the boot entry and its boot time, so one run on each entry compares a persistence boot with an amnesic one. Nebula's answers are a sample from the model, so that check passes at two of three handbook answers plus the refusal, and it is skipped if the runtime is stopped: the script never starts it. Apart from `--online` and that one-line record, it installs, starts, stops and deletes nothing. `CHECK-BY-EYE.txt` in the bundle lists what only a person can check.

## 16. Troubleshooting

### Boot Issues

**A password box appears over the Phoenix wallpaper**: no screen lock ships, so this is the login screen after a logout, not a failed autologin. The password is the one you set in the wizard, or `live` (set by live-config). (Builds before rc6 also shipped the `light-locker` screen lock, which showed the same box after idle.)

If you encounter problems booting Orion-X:

1. **USB not recognized as bootable**
   - Verify the ISO was written correctly to the USB (`orionx-imager` verifies the download hash for you)
   - Try recreating the bootable media with a different tool
   - Check BIOS/UEFI settings for boot order and USB boot support
   - Try a different USB port (preferably USB 2.0)

2. **Black screen after boot selection**
   - Try the **Orion-X Live (failsafe)** entry
   - Add kernel parameters: press **e** in the GRUB menu (UEFI) or **Tab** in the isolinux menu (BIOS) and add `nomodeset` or `acpi=off`
   - Check if your GPU is compatible with the included drivers

3. **System freezes during boot**
   - Try the **Orion-X Live (failsafe)** entry to use minimal drivers
   - Add `noapic` or `irqpoll` kernel parameters
   - Disable hardware in BIOS/UEFI that might be causing conflicts

4. **Boot appears to stop at a text banner**
   - That is the first-boot wizard waiting for input on tty1 ("the boot has PAUSED — your input is needed"). Answer the prompts, or wait: each prompt continues with its default after 30 s. On an amnesic stick it appears at every boot (§3).

5. **The computer starts Windows (or its own system) again, or shows "Invalid signature"**
   - Secure Boot is on. This release cannot boot with Secure Boot enabled — disable it in the firmware settings (Windows 11: Settings → System → Recovery → Advanced startup → Restart now → Troubleshoot → UEFI Firmware Settings), then choose the USB stick from the boot menu ("Use a device" on the same screen). Have your BitLocker recovery key to hand first (§2).
   - Some laptops also need "Fast Boot" / "Fast Startup" turned off before the F-key boot menu appears.

6. **I cannot SSH into the deck**
   - SSH is installed but not started at boot, and the firewall accepts port 22 only over the mesh (`wg0`). On the deck: `sudo systemctl start ssh`; from a teammate's deck: `ssh orionx-operator@<this deck's 10.0.99.x address>` with a key you put in `~/.ssh/authorized_keys`. Password login and root login are refused.

### Network Connectivity

For network connection issues (replace `IFACE` with your interface, e.g. `enp2s0` / `wlp3s0` — check `ip link`):

1. **Wired network not working**
   - Check physical connection (cable and port LEDs)
   - Verify interface status:
     ```bash
     ip a
     nmcli device status
     ```
   - Try forcing a connection:
     ```bash
     sudo nmcli device connect IFACE
     ```
   - Check for hardware blocking:
     ```bash
     sudo rfkill list
     ```

2. **Wireless network not working**
   - Verify wireless hardware is detected:
     ```bash
     lspci | grep -i -E "wireless|network"
     nmcli device status
     ```
   - Scan for networks:
     ```bash
     nmcli device wifi list
     ```
   - Connect:
     ```bash
     nmcli device wifi connect SSID password PASS
     ```
   - Confirm the active connection:
     ```bash
     nmcli connection show --active
     ```
   - Re-run the first-boot wizard to reconfigure Wi-Fi interactively: `sudo orionx-wizard`

3. **DNS resolution issues**
   - Test DNS resolution:
     ```bash
     getent hosts example.com
     ```
   - Check current DNS configuration:
     ```bash
     cat /etc/resolv.conf
     ```
   - Set alternative DNS servers for the active connection (NetworkManager owns `/etc/resolv.conf`; editing it directly is overwritten):
     ```bash
     nmcli connection modify "CONNECTION NAME" ipv4.dns 1.1.1.1
     nmcli connection up "CONNECTION NAME"
     ```

### VPN and Mesh Troubleshooting

If experiencing VPN or mesh connection issues:

1. **WireGuard connection fails**
   - Check WireGuard configuration:
     ```bash
     cat /etc/wireguard/orionx.conf
     ```
   - Verify server endpoint is reachable:
     ```bash
     ping -c 4 <server-ip>
     ```
   - Ensure the local interface is up:
     ```bash
     ip a
     ```
   - See the tunnel state and any errors directly (the setup script brings the tunnel up with `wg-quick` in the foreground, so there is no systemd unit or journal to read — re-running the command shows the error):
     ```bash
     sudo wg show orionx
     sudo wg-quick down orionx; sudo wg-quick up orionx
     ```

2. **VPN connected but no traffic**
   - Verify routing table:
     ```bash
     ip route
     ```
   - Check firewall rules:
     ```bash
     sudo nft list ruleset
     ```
   - Test connection to internal resources:
     ```bash
     ping -c 4 <internal-resource-ip>
     ```
   - Verify DNS resolution through VPN:
     ```bash
     getent hosts internal.example.com
     ```

3. **Lost connection to VPN**
   - Restart the VPN connection:
     ```bash
     sudo wg-quick down orionx
     sudo wg-quick up orionx
     ```
   - Regenerate the configuration:
     ```bash
     sudo setup-wireguard.sh
     ```
   - Check for network changes that might affect connection

4. **Mesh shows no peers**
   - Check this node's state and the `wg0` interface:
     ```bash
     sudo orionx-mesh status --verbose
     sudo wg show wg0
     ```
   - Make sure the peers are on the same LAN (auto-discovery) or listed in your `peers.conf`
   - Leave and re-join:
     ```bash
     sudo orionx-mesh leave
     sudo orionx-mesh join --verbose
     ```

### Matrix Connection Issues

For problems with Matrix communication:

1. **Cannot connect to Matrix server**
   - Check if the server is reachable:
     ```bash
     curl -I <matrix-server-url>
     ```
   - Look for SSL/TLS certificate issues:
     ```bash
     curl -vI <matrix-server-url>
     ```

2. **Authentication failures**
   - Verify your Matrix ID and password
   - Check for typing errors in your user ID
   - Re-run the setup script:
     ```bash
     sudo setup-matrix.sh --mode client
     ```
   - If you installed Element and want a clean client state:
     ```bash
     rm -rf ~/.config/Element
     ```

3. **Local Matrix server issues**
   - Check server status:
     ```bash
     sudo systemctl status matrix-synapse
     ```
   - Review server logs:
     ```bash
     sudo journalctl -u matrix-synapse
     ```
   - Restart the service:
     ```bash
     sudo systemctl restart matrix-synapse
     ```

### R.A.I.N. and Nebula Issues

1. **No sound from R.A.I.N.**
   - Confirm audible alerts are enabled and the volume is up in the Cockpit's **Settings** drawer (F2) → Audible alerts · R.A.I.N.
   - Check the alert-from severity: events below it are silent by design (default: Warning)
   - Play a test cue:
     ```bash
     orionx-rain --test warning
     ```
   - Confirm events are actually arriving on the bus:
     ```bash
     tail -f /run/orionx/events.jsonl
     orionx-event -s warning --source manual -c test "R.A.I.N. check"
     ```

2. **Nebula not responding, or the Nebula light is red/amber**
   - Before your first question the model is not loaded yet — that is normal. Run `nebula warmup` (or **Warm up now** in the Cockpit's Settings → Engine) and allow a few minutes on a 4 GB machine.
   - Check the runtime:
     ```bash
     nebula status
     systemctl status nebula-runtime.service
     ```
   - Restart it:
     ```bash
     sudo systemctl restart nebula-runtime.service
     ```
   - If the runtime refuses to start, check the boot-time integrity gate. A failure here means the model on the stick does not match its manifest — a corrupt write (re-image the stick) or, on a stick that left your control, tampering:
     ```bash
     systemctl status nebula-integrity-check.service
     sudo tail /var/log/orionx/nebula-integrity.log
     ```
   - Review tool-call audit entries:
     ```bash
     sudo tail /var/log/orionx/nebula-mcp.log
     ```

**No spoken narration (the tone plays, nothing is said).** Run `orionx-rain --speech-status`; it names each gap and its remedy. Narration is off by default (`orionx-rain --speech on`); with no TTS engine the deck is tone-only (`sudo apt-get install -y espeak-ng`); if Nebula is not answering, a built-in phrasing is spoken anyway. If narration is *sometimes* silent, look at the `stale drops` and `verdict` lines of the same report: a voice that is too slow for the CPU is dropped rather than spoken late. Time it with `orionx-rain --speech-test --all-engines` (see *Spoken narration*).

### Tool Execution Problems

When experiencing issues with specific tools:

1. **Command not found errors**
   - Verify the tool is installed:
     ```bash
     command -v [command]
     ```
   - Check if the tool is in your PATH:
     ```bash
     echo $PATH
     ```
   - Orion-X scripts live in `/opt/orionx/scripts/` and are symlinked into `/usr/bin/`; try the full path:
     ```bash
     /opt/orionx/scripts/[script]
     ```
   - Third-party tools that are not on this build may be available as [optional installers](#15-optional-installers)

2. **Permission denied errors**
   - Try running with sudo:
     ```bash
     sudo [command]
     ```
   - Check file permissions:
     ```bash
     ls -la [file-or-directory]
     ```
   - Ensure scripts are executable:
     ```bash
     chmod +x [script-file]
     ```

3. **Python script errors**
   - Check Python version (Orion-X ships Python 3.13 on Debian 13 "trixie"):
     ```bash
     python3 --version
     ```
   - Verify required packages are installed:
     ```bash
     pip3 list | grep [package-name]
     ```
   - Look for syntax errors in custom scripts:
     ```bash
     python3 -m py_compile [script-file]
     ```

4. **Disk space issues**
   - Check available space:
     ```bash
     df -h
     ```
   - Find large files:
     ```bash
     sudo find / -type f -size +100M
     ```
   - Remove only files you created (for example old analysis output). Do **not** clear `/tmp` wholesale: on the live system it is RAM-backed and holds session state for running tools.
     ```bash
     rm -rf ~/Analysis/results/old-run
     ```

## 17. Appendices

### Command Reference

Quick reference for commonly used commands:

```text
# System Information
uname -a                       # System and kernel information
grep ISO_VERSION= /etc/orionx-version   # Orion-X release
orionx-diag --version --verbose       # release, commit and build (any orionx-* command, v3.5.0 on)
lsblk                          # List block devices
df -h                          # Disk usage
free -h                        # Memory usage
lspci                          # List PCI devices
ip a                           # Network interfaces

# Orion-X Desktop
orionx-cockpit [--fullscreen] [--demo] [--tab NAME] [--settings]   # Orion Cockpit (NAME: live network mesh comms awareness tools nebula)
sudo orionx-wizard             # Re-run the first-boot wizard
orionx-optional status [--json] [--resolve]  # Optional tools by group: installed, active, health (no root; --resolve sends DNS)
sudo orionx-optional install|uninstall ID    # Install one, or remove only what its install added (§15)

# Auto-Healing
orionx-heal status             # Consent levels, chain health, actions in force, rejected bus events
orionx-heal autonomy [CLASS LEVEL | --all LEVEL]   # Consent per class: off, propose, confirm, autonomous
orionx-heal pending            # Actions awaiting confirmation
sudo orionx-heal run PLAYBOOK [--target X]   # Carry out an action by hand (the SUGGESTED line gives it)
orionx-heal verify | log [-n N]   # Check / tail the audit chain

# Awareness (R.A.I.N. / event bus)
orionx-event -s SEV --source NAME -c CAT "msg"   # Publish an event
orionx-rain --test warning     # Play a sample alert cue
orionx-rain --oneshot          # Play the most urgent pending event once
orionx-rain --speech on|off    # Spoken narration after the cue (off by default)
orionx-rain --speech-status    # Narration engine, Nebula reachability, bounds, synth timing verdict
orionx-rain --speech-test [--all-engines]   # Narrate one synthetic alert; time piper and espeak-ng
orionx-osint [--page NAME]                       # Open the Workbench (one server per operator; reuses it)
orionx-osint --status [--json] | --stop | --new  # Workbench server state / stop it / force a new one
orionx-tune squelch --sid N [--src IP] [--ttl S]   # Silence an IDS signature for a while
orionx-tune tune --sid N | --note Zeek::Note       # Keep it off (says if it survives reboot)
orionx-tune list | remove ID | status
orionx-osint [--page godseye]  # Orion Workbench / GODSEYE preflight
orionx-music status|play|render out.wav   # Optional music bed (off by default)
tail -f /run/orionx/events.jsonl   # Watch the event bus

# Nebula AI
nebula status [--json]         # Runtime status
nebula chat [--session NAME]   # Chat with Nebula
nebula tools [--json|--serve]  # List MCP tools / run MCP server
nebula warmup                  # Load the model now, so the first answer is fast
nebula stop                    # Unload the model and stop the runtime (frees its RAM)
nebula start                   # Start the runtime again

# Networking
sudo setup-wireguard.sh        # Configure WireGuard VPN (central server)
wg show                        # Show WireGuard status
sudo orionx-mesh join          # Join the P2P mesh (LAN discovery)
sudo orionx-mesh status | peers   # Mesh state / peers
sudo orionx-mesh leave         # Leave the mesh
nmcli device wifi list         # Scan Wi-Fi
nmcli connection show --active # Active connections
ping -c 4 example.com          # Test connectivity
getent hosts example.com       # DNS lookup
curl -I example.com            # HTTP header request

# Forensic Acquisition
dd if=/dev/sdX of=disk.img     # Create disk image
dc3dd if=/dev/sdX of=disk.img hash=sha256 hlog=disk.hash   # Image with hash log
tcpdump -i IFACE -w capture.pcap   # Capture network traffic

# Analysis Tools
vol -f memory.raw windows.info # Volatility 3
mmls disk.img                  # List partitions
fls -o 2048 disk.img           # List files in filesystem
tshark -r capture.pcap         # Analyze network capture
pcap-analyzer.py capture.pcap  # Orion-X PCAP triage
suricata -r capture.pcap -l out/   # IDS over a capture with the shipped ET-Open subset (§10)
yara -r /opt/orionx/yara/rules-yara-rules/index.yar DIR   # YARA scan (after orionx-freshen-yara)
/opt/orionx/venv/re/bin/capa sample.exe   # Capability analysis
roast extract -f access.log -o table      # OAST domain extraction
grep -i "error" logfile.log    # Search log files

# Orion-X Scripts
sudo setup-matrix.sh --mode client|server   # Set up Matrix communication (network)
toggle-theme.sh                # Switch terminal colour scheme
run-lynis.sh                   # Run Lynis host security audit
artifact-analyzer.py           # Automated artifact analysis
storyboard-gen.py              # Create event timeline
download-samples.sh --samples-dir DIR   # Fetch public sample data (network)
sudo orionx-freshen-suricata   # Replace the shipped Suricata subset with the FULL ET-Open feed (network; needs RAM)
sudo orionx-freshen-yara       # Fetch YARA rulesets (network)
sudo orionx-diag [--json]      # Self-check of this image
sudo /opt/orionx/optional/deck-check.sh [--no-audio] [--checks-only] [--expect TAG] [--online]   # Hardware boot test: evidence tarball + PASS/FAIL verdicts (§15)
sudo /opt/orionx/optional/apt-evidence.sh   # What apt did and would do (read-only), as a tarball

# File Operations
sha256sum file                 # Calculate SHA-256 hash
mount /dev/sdX1 /mnt           # Mount a filesystem
umount /mnt                    # Unmount a filesystem
tar czf archive.tar.gz dir/    # Create compressed archive
cryptsetup luksOpen file enc   # Open encrypted container
```

### File Locations

Important file locations within Orion-X:

```text
# System Files
/etc/orionx-version            # Release identity (ISO_VERSION=...)
/etc/wireguard/                # WireGuard VPN configuration
/etc/matrix-synapse/           # Matrix server configuration
/var/log/                      # System logs
/var/log/orionx/               # Orion-X specific logs
/var/log/orionx/nebula-mcp.log # Nebula MCP tool-call audit
/run/orionx/events.jsonl       # Event bus (append-only JSON lines)
/run/orionx/mesh-status.json   # Mesh snapshot the Cockpit reads (root writes it every 10 s)
/var/lib/suricata/orionx-threshold.config   # Suricata thresholds derived from orionx-tune rules

# Orion-X Files
/opt/orionx/scripts/           # Orion-X scripts (symlinked into /usr/bin/)
/opt/orionx/theme/             # Theme assets (wallpapers, etc.)
/opt/orionx/data/samples/      # Sample data originals (pcaps/ memory/ logs/ firmware/)
/opt/orionx/yara/              # YARA README + lockfile; rules-*/ after orionx-freshen-yara
/var/lib/suricata/rules/       # Suricata rules: shipped ET-Open subset + orionx-rules.provenance.txt (full feed after orionx-freshen-suricata)
/opt/orionx/nucleotide/        # nucleotide lookup table + Snort rules
/opt/orionx/venv/re/           # Python venv for RE tools (capa)
/opt/orionx/optional/          # Optional post-boot installers
/usr/local/bin/roast           # go-roast binary
/usr/share/doc/orionx/         # Documentation (this guide, README, CHANGELOG)
/usr/share/doc/orionx/User_Guide.html   # This guide, rendered (open with firefox)

# User Files (in the primary account's home)
~/.bashrc                      # Bash configuration
~/.config/                     # Application configurations
~/.config/orionx/threat-posture   # Threat posture tier
~/.config/orionx/sensors          # Suricata/Zeek started or stopped by hand (cleared by a tier change)
~/.config/orionx/rain.json     # R.A.I.N. settings
~/.config/orionx/autonomy.json # Auto-healing consent (orionx-heal autonomy)
~/.config/orionx/tuning.json   # orionx-tune squelch/tune rules
~/.orionx_theme                # Current terminal colour scheme
~/Analysis/                    # Working copy of the sample data
~/.ap/                         # Pivotglass workspaces
~/Desktop/                     # Desktop shortcuts
```

### Keyboard Shortcuts

Keyboard shortcuts for improved efficiency:

```text
# Terminal Shortcuts
Ctrl+Shift+T                   # New terminal tab
Ctrl+C                         # Interrupt current command
Ctrl+L                         # Clear terminal screen
Ctrl+R                         # Search command history
Tab                            # Auto-complete command or path
!!                             # Repeat last command
Ctrl+A/E                       # Move to start/end of line

# Desktop Environment
Alt+Tab                        # Switch between windows
Alt+F4                         # Close current window
(no screen lock)               # The desktop does not lock (issue #76); a lock screen is planned (#229)
(no screenshot key)            # No screenshot tool on the image yet (#236)
Alt+F2                         # Run command dialog
Ctrl+Alt+Arrow                 # Switch workspace

# Orion Cockpit (all but F-keys, Alt+N and Ctrl+Q act on the LIVE tab only)
? or F1                        # This list, in the Cockpit
F2                             # Settings drawer (any tab); Esc closes it
F3                             # Attack Map (any tab)
F4                             # Workbench (any tab)
F11                            # Toggle fullscreen (any tab)
Alt+1 … Alt+7                  # Jump to a tab; Ctrl+PgUp/PgDn also switch tabs
Ctrl+Q                         # Quit the Cockpit (a stray q or Esc never does)
Up / Down                      # Select an event (the stream pauses)
Enter                          # Open the selected event's detail
s / t                          # Squelch / tune the event in the open drill-down
PgUp / PgDn                    # Scroll the event stream (in the detail: page)
Home                           # Resume the live stream
Esc                            # Close the drill-down, then deselect
f                              # Threats only / everything
a                              # Approve the waiting action (asks first)
Tab                            # Next waiting action

# Text Editors
Ctrl+S                         # Save file
Ctrl+O                         # Open file
Ctrl+F                         # Find text
Ctrl+G                         # Go to line
Ctrl+Z                         # Undo action
Ctrl+Shift+Z/Ctrl+Y            # Redo action

# Wireshark
Ctrl+/                         # Apply display filter
Ctrl+. / Ctrl+,                # Go to next/previous packet
Ctrl+B                         # Start/stop capture
Ctrl+E                         # Export packet dissections
```

---

This User Guide describes Orion-X Phoenix Edition <!--orionx:release-->v3.5.0<!--/orionx:release--> source (Debian 13 "trixie"); the latest published ISO is v3.5.0, built and gated by CI from the tag and signed by the owner, and v3.1.4 is the latest ISO that also passed a hardware boot (an HP Pavilion, 2026-11-06) (CHANGELOG, *ISO identity*). For further assistance or to report issues, see [SUPPORT.md](SUPPORT.md) or consult the project repository.
