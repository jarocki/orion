# Orion-X — a cyberdeck for the good guys

**You're defending against attackers who already use AI. Orion-X gives you a copilot of your own.**

![Orion-X booting, the Cockpit opening, and three alerts arriving on its LIVE board](docs/media/readme/hero.gif)

<sub>The released v3.5.0 ISO booted in QEMU at 1920×1080: the boot at 45× speed,
the Cockpit opening at 20×, then the alerts in real time.
**[Watch it with sound](docs/media/readme/hero.mp4)**: R.A.I.N.'s tones, and what
it says with narration turned on (off by default) in the Piper voice. The three alerts were staged with `orionx-event`,
the channel Suricata, Zeek and the port-scan watcher publish on, in their real
formats. The scanner is a Censys address from
[Censys's published scanning ranges](https://docs.censys.com/docs/opt-out-of-data-collection);
the rest are a made-up private LAN, a carrier-grade NAT address and
documentation addresses. The sound was added afterwards from the deck's own
tone files and Piper voice, speaking the lines R.A.I.N. writes for these
alerts: under emulation the guest's audio can't be recorded reliably. Each
tone is placed when its alert reached the board; each spoken line starts one
second after its tone, an assumed gap, since on a deck it starts when Piper
has finished synthesising it.</sub>

Orion-X is a complete incident-response workstation on a USB stick. Boot an
x86-64 laptop from it (Secure Boot off) and you get a hardened Linux desktop
with forensics, network sensors, an alerting cockpit that **speaks** to you,
encrypted team comms and a private AI analyst that runs on the stick itself.
It needs no cloud, no account and no network, and it writes nothing to the
laptop's own disk.

**Version:** v3.5.0 · [Download (signed)](https://github.com/jarocki/orion/releases/tag/v3.5.0) ·
[User Guide](docs/User_Guide.md) · [What's on the ISO](docs/whats-on-the-iso.md) ·
[Changelog](CHANGELOG.md)

---

## Why this exists

This isn't a forecast any more. In November 2025 Anthropic reported
disrupting an espionage campaign in which AI did an estimated
[80–90% of the work](https://www.anthropic.com/news/disrupting-AI-espionage)
against roughly thirty targets, with humans stepping in "only sporadically".
In January 2025 Google's threat-intelligence group found that generative AI let
attackers
[move faster and at higher volume](https://cloud.google.com/blog/topics/threat-intelligence/adversarial-misuse-generative-ai).
By [November 2025](https://cloud.google.com/blog/topics/threat-intelligence/threat-actor-usage-of-ai-tools)
it reported state-sponsored groups using it "to enhance all stages of their
operations", and AI-enabled malware in active use.

The defender's side hasn't caught up. You still walk into a compromised network
with a laptop, a dozen tools you have to remember the flags for, a wiki you
can't reach because the network is the problem, and nobody watching the wire
while you work.

Orion-X is built for the analyst who is already good at this and wants the
machine to carry its share:

- **It watches while you work.** Port scans, IDS alerts and Zeek notices land
  on one live board, and R.A.I.N. plays a tone for each one (or reads it out,
  if you turn narration on), so you hear the sweep start while your eyes are
  in a hex dump.
- **It answers in the field.** Nebula is a local language model that has read
  this deck's own manual. Ask "how do I get YARA rules on this thing?" and it
  gives you the exact command and where the rules land. It runs offline, and
  your questions never leave the stick.
- **It acts only on what you approve.** You choose the action classes it may
  take, such as blocking a host, and each one has a real undo and an audit
  trail with a hash chain. Without your approval it does nothing.
- **It leaves nothing behind.** It's a live system: nothing is written to the
  host's disk unless you mount it yourself. If you want your notes to survive a
  reboot, add a persistence volume to the stick (User Guide §3).

It won't do your job for you. It's a deck for people who already know the job
and want the machine to carry part of the load.

---

## A shift on the deck

Every picture below is the released v3.5.0 ISO running. Each caption says how
it was recorded and what, if anything, was staged.

### 1. Something touches your network. You hear it.

The Cockpit's **LIVE** board (at the top of this page) puts the whole deck in one sentence: NOMINAL, BUSY,
WATCH, DEGRADED or UNDER ATTACK. Underneath it you see threat pressure, attack
sources and the change over the last 15 minutes. When something lands
(Suricata, Zeek, the port-scan watcher, a canary file), the board shows it and
R.A.I.N. sounds a tone that rises with severity. Turn on narration and it also
reads a one-line description aloud; that is off by default, because a spoken
alert carries further than a tone. IDS alerts carry their MITRE ATT&CK
technique IDs.

**What it saves you:** tailing four logs in four terminals. Port-scan
detection runs from boot, at Tier 0. It needs no rules and no
network, sends no packets, and still catches slow scans such as `nmap -T2`.

### 2. You forget a flag. Ask.

![Nebula answering a question about YARA rules in a terminal](docs/media/readme/ask-nebula.gif)

<sub>v3.5.0's own programs, recorded in a container on a Mac: `nebula chat` with
the shipped model and handbook. The answer is shown whole and unedited,
including its last sentence, which strays to Suricata's rule records. Played at
3.5× speed, because the model is slower under x86 emulation on a Mac than on
real hardware; on our HP test laptop the first word comes after 11 to 17 s.</sub>

Nebula runs **Qwen3.5-2B** (Apache-2.0) on the deck's own CPU. For each
question it pulls the three best-matching passages from the Orion handbook,
which is built from the User Guide, and is told to answer from them, copy
commands exactly, and say **"Not in the Orion handbook."** when they don't
cover an Orion-X question.

**Measured on our HP Pavilion test laptop** (v3.5.0, December 2026):

- **24 of 30** questions about the deck answered correctly from the handbook.
  It isn't perfect: check what it tells you before you run it.
- A made-up command (`nebula model set`) refused as not in the handbook.
- The first word after 14 s (median), and 11 to 17 s in the deck checks.

It listens on loopback only, runs under AppArmor, and the model's SHA-256 is
checked at every boot.

**What it saves you:** a browser and a search engine you may not have, on a
network you don't trust.

### 3. See who is talking to whom

![The Attack Map: six alert sources placed by classification, three of them labelled with country and network](docs/media/readme/attack-map.png)

<sub>The Attack Map a few minutes after the alerts above, plus four more staged
the same way: two more Censys scanners, a lateral SMB probe inside the private
LAN and a scan from a documentation address. Each source sits in its sector (private, carrier-grade NAT, public,
reserved) and carries its worst severity, its event count, its ports and which
sensor saw it. The country and network labels come from the optional GeoIP
database, installed in the Orion Tools clip below.
IP Geolocation by [DB-IP](https://db-ip.com) (CC BY 4.0).
v3.5.0 in QEMU, 1920×1080.</sub>

![Vantage: the headline cards above the Activity map and its source list](docs/media/readme/vantage.png)

<sub>Vantage on the same boot. Zeek is off at Tier 0, so the cards say what
that leaves out ("needs Zeek conn.log") instead of showing zeros.</sub>

**Vantage** (Network Terrain & Activity Explorer) is a passive picture of the
segment you're plugged into. **Terrain** lists the hosts in the neighbour
table with their hardware vendors and, when Zeek runs, what they said over
DNS, DHCP and the rest. **Activity** is the Attack Map: the sources in this
deck's own alerts, placed by classification and labelled UNLOCATED rather than
guessed at. Nothing in it transmits a frame or loads from the internet. It
runs in the Orion Workbench, a local web toolbox that also carries
CyberChef.

### 4. Raise the shields when the situation calls for it

![The Orion Tools tab with sensors, services and optional tools](docs/media/readme/orion-tools.gif)

<sub>v3.5.0 booted in QEMU: GeoIP labels and the Piper voice installed by their
Install buttons, with the live log beside them. The installs are sped up 8×;
the finished tab plays in real time. The voice model is checked against a
pinned SHA-256 sum; the GeoIP data changes monthly, so it can't be pinned, and
the installer checks only that the database opens.</sub>

Threat posture is enforced, not just displayed:

- **Tier 0:** starts nothing extra.
- **Tier 1:** starts Suricata (about 3,200 ET-Open signatures, sized for a
  2 GB deck) and Zeek on every connected interface.
- **Tier 2:** adds local-only decoys and canary files.

Heavier tools such as Ghidra, ClamAV, FLOSS, TrID and Element install from the
**Orion Tools** tab when you need them. An uninstall removes exactly what the
install added.

### 5. Do the actual forensics

![tshark finding a beacon and decoding DNS exfiltration in three commands](docs/media/readme/triage.gif)

<sub>The training capture that ships on the stick (`~/Analysis/pcaps`): a host
beaconing to one address for nine minutes, and a message smuggled out in DNS
names. Three commands find both. v3.5.0's own programs, recorded in a container
on a Mac; sped up 1.25×.</sub>

The usual kit is on the stick, ready to use:

- **Packets:** Wireshark and tshark.
- **Memory:** Volatility 3.
- **Malware:** YARA and capa, plus `binwalk` for firmware.
- **Speed:** go-roast, nucleotide, Pivotglass, `orionx-logquery`.
- **Training data:** sample captures, memory images, logs and firmware in
  `~/Analysis`, so you can practise on the deck before you need it.

[The full inventory](docs/whats-on-the-iso.md) lists every tool and what each
one is for.

### 6. Bring your team

Two or more decks form an encrypted **WireGuard mesh**, with Matrix chat over
it. Peers on the LAN are only *candidates* until you approve them, unless your
team shares a pre-set key.

---

## Built to be trusted

- **Signed releases.** Every ISO is signed by the maintainer's key
  (`4CB0 8BD1 D0B3 2816 13DD  15DB 1DCC DF47 FEED EEEF`), and the imager checks
  the hashes before it writes anything.
- **Offline by design.** The model, the handbook, the guide, the Workbench and
  the Attack Map all work with the cable pulled.
- **Confined.** The AI runtime is pinned to loopback at the kernel and runs
  under AppArmor. Nebula's tool server has no network path at all.
- **Tested on real hardware, and honest about it.** v3.5.0 was checked on our
  HP test laptop with a deck check that gives PASS, FAIL or SKIP for each
  change. Of its nine v3.5.0 checks, eight passed on both boots, and the
  Suricata start check failed on one
  ([#222](https://github.com/jarocki/orion/issues/222)). Persistence passed
  across a reboot. Everything that failed is under
  [Known issues](#known-issues).
- **Open source.** GPL-3.0. The model is Apache-2.0 and ships with its licence.

---

## Get it running

You need a **USB stick of 8 GB or more** (it will be erased) and an **x86-64
PC or laptop** that can boot from USB with **Secure Boot turned off**.

### 1. Write the stick

The imager downloads the release, puts the split files back together,
verifies them, refuses to touch your internal disk and writes the stick. It
runs on macOS and Linux, with nothing to install:

```bash
git clone https://github.com/jarocki/orion.git && cd orion

scripts/orionx-imager/orionx-imager            # GUI

# or the CLI:
scripts/orionx-imager/orionx-imager-cli.sh --list-devices
scripts/orionx-imager/orionx-imager-cli.sh --iso-release latest --target /dev/disk4 --dry-run
scripts/orionx-imager/orionx-imager-cli.sh --iso-release latest --target /dev/disk4
```

To keep your work between boots, add a persistence volume to the stick after
writing it, as User Guide §3 explains. (The imager adds it for you from the
next release; it is on the `develop` branch now.)

Full reference: [docs/orionx-imager.md](docs/orionx-imager.md).
**Windows:** the imager doesn't run there yet. Download the parts by hand (below),
join them with `copy /b` (see `REASSEMBLE.txt`), check the hash with
`Get-FileHash`, and write the ISO with [Rufus](https://rufus.ie) in "DD image"
mode.

<details>
<summary><b>Download and verify by hand</b></summary>

GitHub caps release files at 2 GB, so the 2.66 GB ISO is published as forty
signed 64 MiB `.part-*` files, plus `SHA256SUMS`, `SHA512SUMS` and
`REASSEMBLE.txt`, on the
[release page](https://github.com/jarocki/orion/releases/tag/v3.5.0).
Download them all into one directory, then:

```bash
cat orionx-phoenix-edition-v3.5.0.iso.part-* > orionx-phoenix-edition-v3.5.0.iso
gpg --recv-keys 4CB08BD1D0B3281613DD15DB1DCCDF47FEEDEEEF     # or import from a source you already trust
gpg --verify SHA256SUMS.asc SHA256SUMS
shasum -a 256 -c SHA256SUMS                                  # Linux: sha256sum -c SHA256SUMS
```

The v3.5.0 ISO hashes to
`1e5ec3ca4a0d8b7faa915d5ca0874d02e6072e1d847715cdd3773fc13f7be062`
(2,659,762,176 bytes). The signing key is:

```
4CB08BD1D0B3281613DD15DB1DCCDF47FEEDEEEF   John Jarocki <john@jarocki.org>
```

Check that fingerprint against a source other than this page. A checksum on
the same page as the download proves only that the file matches what the page
says. A single `.part-*` file won't boot on its own.

Then write it with `dd`:

```bash
# macOS: find the stick with `diskutil list` (NOT disk0, that is your Mac)
diskutil unmountDisk /dev/disk4
sudo dd if=orionx-phoenix-edition-v3.5.0.iso of=/dev/rdisk4 bs=4m status=progress
diskutil eject /dev/disk4

# Linux: find the stick with `lsblk` (NOT your system disk)
sudo dd if=orionx-phoenix-edition-v3.5.0.iso of=/dev/sdX bs=4M status=progress conv=fsync
```

</details>

### 2. Boot it

- **Firmware settings:** turn **Secure Boot off** (the bootloader is unsigned)
  and allow booting from USB. If the machine has BitLocker, have the recovery
  key at hand first.
- **Boot menu:** the key is usually F12, F10, F9, Esc or Del at power-on. The
  Orion-X menu waits 5 seconds, then starts "Orion-X Live (persistence if set
  up)". It also offers encrypted-persistence and amnesic entries.
- **First boot:** a short text wizard asks for a hostname, an account name and
  an optional password (blank keeps the default, `live`). It asks about Wi-Fi
  only if it finds no wired network. Every question times out to its default
  after 30 s, so an unattended boot still finishes.
- **Desktop:** it logs in automatically. Set a password in the wizard if
  anyone else could touch the machine (see [Known issues](#known-issues)).

### 3. Check it

```bash
sudo orionx-diag                      # 46 self-checks across 10 categories
sudo orionx-diag --category nebula    # just one category
```

All identity, manifest, packages, files and systemd checks should PASS. See
[docs/orionx-diag.md](docs/orionx-diag.md) for what each one means. To collect
evidence for a bug report, run `sudo /opt/orionx/optional/deck-check.sh` and
attach the tarball it writes.

Then open the **Orion** menu (top left), start the **Cockpit**, and ask Nebula
something.

---

## Known issues

Open in v3.5.0, each linked to its tracking issue:

- **Persistence boots are slower than they should be.** On every boot after the
  first, the splash waits 25 s for a unit that waits on it
  ([#279](https://github.com/jarocki/orion/issues/279)). Separately, the model
  integrity check re-reads the 1.4 GB model off the stick on every boot, about
  3 minutes from a USB stick
  ([#280](https://github.com/jarocki/orion/issues/280)). The desktop doesn't
  wait for that check, but Nebula does.
- **AppArmor logs denials** from the AI runtime on every start (it reads `/` and
  tries a name lookup). Nebula works, but the deck check counts them
  ([#281](https://github.com/jarocki/orion/issues/281)).
- **A false "could NOT be verified" Suricata warning** can appear when Suricata
  starts slowly on a busy stick
  ([#222](https://github.com/jarocki/orion/issues/222)).
- **Administrator rights need no password until you set one**
  ([#203](https://github.com/jarocki/orion/issues/203)). If the wizard sets
  none (left blank, or the no-questions entry), `sudo` and polkit ask for
  nothing. The wizard's summary says so.
- **Idle RAM is about 1.1 GB** on a 2 GiB machine
  ([#218](https://github.com/jarocki/orion/issues/218)). Loading the model
  (about 1.5 GB) on a 2 GB deck with no swap leaves little room.
- **Missing, planned for v3.6.0:**
  - a screenshot tool ([#236](https://github.com/jarocki/orion/issues/236));
  - a lock screen ([#229](https://github.com/jarocki/orion/issues/229));
  - a light theme ([#237](https://github.com/jarocki/orion/issues/237));
  - an off-deck evidence archive
    ([#238](https://github.com/jarocki/orion/issues/238));
  - Cockpit text size ([#230](https://github.com/jarocki/orion/issues/230));
  - persistence set up from the deck itself
    ([#225](https://github.com/jarocki/orion/issues/225)). Until then, make
    the volume by hand as User Guide §3 explains; the imager's `--persistence`
    option, which makes it when it writes the stick, ships in the next
    release.
- **Still waiting on hardware evidence:** narration latency
  ([#96](https://github.com/jarocki/orion/issues/96)), an `apt install` that
  disturbed other packages ([#121](https://github.com/jarocki/orion/issues/121))
  and the v3.1.5 deck checks
  ([#188](https://github.com/jarocki/orion/issues/188)).
- **SSH is installed but not started at boot**
  ([#98](https://github.com/jarocki/orion/issues/98)). Start it deliberately
  with `sudo systemctl start ssh`. The firewall accepts port 22 only over the
  mesh (`wg0`), with key login only, for `orionx-operator`.
- **New mesh peers need your approval.** Without a team pre-shared key, a peer
  found on the LAN stays a candidate until you run
  `sudo orionx-mesh candidates approve <VPN_IP>` (User Guide §5).
- **`radare2` and `fonts-iosevka` are not shipped**
  ([#85](https://github.com/jarocki/orion/issues/85), closed): Debian 13 has no
  package for either. Install Ghidra with
  `sudo orionx-optional install ghidra`; the monospace font is Hack.
- **Hardware coverage:**
  - v3.5.0 boot-tested on an HP Pavilion (December 2026, with the deck check);
  - v3.0.0 on a Lenovo with an Intel Bay Trail CPU;
  - every release in QEMU (BIOS and UEFI).
  - It doesn't boot Apple-silicon Macs (x86-64 only). Other hardware is
    untested, and [reports are welcome](https://github.com/jarocki/orion/issues/new/choose).

Older deferred items and their decisions are in the
[changelog](CHANGELOG.md) under v3.0.0's "Known issues".

---

## Go deeper

- [User Guide](docs/User_Guide.md): the operator's manual. It's also on the
  deck: double-click the **User Guide** icon.
- [What's on the ISO](docs/whats-on-the-iso.md): every tool, every service,
  and how detection, auto-healing and confinement work.
- [orionx-diag](docs/orionx-diag.md) and [orionx-imager](docs/orionx-imager.md)
  references.
- [Support](docs/SUPPORT.md): what to try first, and how to get diagnostics off
  a machine that forgets everything when it's unplugged.
- [Project history](docs/history.md): earlier release notes and the v3.0.0
  trailer and walkthrough videos.

### Build it yourself

```bash
make lint              # ShellCheck, ruff, Python syntax
make test-unit         # every bash suite plus pytest, including the decision-log check
make iso-build         # full ISO build (runs test-unit first; wraps itself in Docker on macOS)
make test-qemu-boot    # UEFI + BIOS QEMU boot smoke tests
```

CI: `.github/workflows/{lint,qemu-test,e2e-test,release}.yml`. Contributing:
[docs/CONTRIBUTING.md](docs/CONTRIBUTING.md). Release process:
[docs/release-process.md](docs/release-process.md). From Phase 12 on, the
architecture decisions live as `@decision` blocks in the source, and
[MASTER_PLAN.md](MASTER_PLAN.md)'s Decision Log is generated from them.

---

## License and Attribution

Orion-X Phoenix Edition is distributed under **GPL-3.0**. Third-party components
carry their own licences; `manifest.json` lists them all.

- **Qwen3.5-2B**, Nebula's model, is under the **Apache License, Version 2.0**.
  The licence and a NOTICE naming the shipped file's source and SHA-256 sit
  next to the model (`/opt/orionx/nebula/models/LICENSE`, `NOTICE`) and in
  `/usr/share/doc/orionx/licenses/Qwen3.5-2B/`. The repo copy is
  [docs/licenses/Qwen3.5-2B/](docs/licenses/Qwen3.5-2B/). v3.0.0 to v3.2.0
  shipped Qwen2.5-3B-Instruct, under the Qwen Research License (research and
  evaluation use only, #224); v3.5.0 replaced it (#247).
- Hack font (MIT/Expat + Bitstream Vera), ET-Open Suricata rules
  (BSD-2-Clause), YARA rules (licensing split documented in
  `/opt/orionx/yara/README.md`).
- Explicitly **not** shipped: JetBrains software (DEC-PHASE11-013; community
  fonts only).

## Support and feedback

- **Report a problem or tell us how it went:**
  https://github.com/jarocki/orion/issues/new/choose
- [docs/SUPPORT.md](docs/SUPPORT.md) ·
  [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md)
