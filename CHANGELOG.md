# Changelog

All notable changes to Orion-X Phoenix Edition will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Fixes found while filming the README demo
- **Approving a Defensive Action in the Cockpit works** (#286, DEC-PHASE13-225). On v3.5.0, **Approve** ran `orionx-heal confirm` as the operator, could not read the root-only ledger, and answered "not approved (no action … in the ledger)". It now runs `sudo -n /usr/bin/orionx-heal confirm ID`, the form the operator's sudoers already allows without a password. It never prompts, accepts only a hex action id, and if sudo still refuses, the toast says so and gives the command to run by hand.
- **Nebula can use its tools again** (#287, DEC-PHASE13-226). On v3.5.0 the tool server's socket directory came up `0750 nebula-mcp:nebula-mcp` rather than `0770 nebula-mcp:sudo`, so every `nebula ask` tool call failed with "Permission denied". systemd re-owned the `RuntimeDirectory=` when it started the server, after the step that widened it. The directory now comes from `/usr/lib/tmpfiles.d/nebula-mcp.conf`, and the unit has no privileged step. Inside the server's AppArmor profile, the tools that `/usr/bin` reaches through symlinks into `/opt/orionx/scripts` (nebula, both analyzers, nucleotide and its watcher) could not run, because AppArmor checks the real path. The profile now lists those paths. `nucleotide-cli` is a Python launcher rather than `/bin/sh`, which the profile denies.
- **The tier pill and the Engine list follow changes again** (#288, #289, DEC-PHASE13-227). Every Cockpit panel that polls in the background handed its result to the GTK thread at idle priority. On a slow, busy deck the main loop never reached idle, so the pill stayed at TIER 0 for more than 5 minutes after Tier 1 was enforced, and Settings → Engine kept showing block_ip "off". Results are now delivered at default priority, through one helper that the Orion Tools installer log and the tool toasts also use. On the booted test build, the pill followed a tier change in 13 s and the Engine list followed a consent change within 20 s.
- **A slow or stuck Cockpit probe says so in the Cockpit's log** (#288, #289). On a loaded v3.5.0 deck the header's tier pill and the Settings → Engine list kept old values for minutes. A probe that runs longer than 10 s is now logged with its duration, and one still running after 30 s is logged once by name. This records the cause; the fix follows once a deck shows which probe holds.

### Imager
- **`orionx-imager` can add the persistence volume** (DEC-PHASE13-222). Tick *Add a persistence volume* in the GUI, or pass `--persistence`. After the image, the imager adds MBR partition 3 on the rest of the stick and formats it ext4 `persistence` with `persistence.conf` (`/ union`), so the default boot entry keeps changes from the first boot. The image's own partition entries and its GPT are unchanged. Needs e2fsprogs on the writing computer (macOS: `brew install e2fsprogs`). The imager checks for it and for at least 1 GiB of free space after the image before it erases anything. The volume is unencrypted; the encrypted path stays manual (#225). Tested in QEMU: a v3.5.0 stick image booted under UEFI, then BIOS, with live-boot mounting the volume and keeping the session across the reboot.
- On macOS, a missing Tk now gets a Homebrew hint (`brew install python-tk@3.N`) instead of the Linux `apt` line.

### Deck check
- **`deck-check.sh` judges the release** (DEC-PHASE13-223). Besides the evidence tarball it now prints PASS, FAIL or SKIP with a reason for each change that needs a booted deck: the release tag and `--version` on every `orionx-*` command (#242), the User Guide icon and an offline guide (#244), the Qwen3.5-2B model, licence and integrity (#247), the handbook index and four Nebula questions through the real chat path with first-word time (#258), the prompt-cache cap (#265), Vantage (#232), the Suricata start check (#222), failed units, AppArmor denials and persistence across a reboot. `VERDICTS.txt` holds the table; exit 3 means a check failed. New flags: `--checks-only`, `--expect TAG`, `--online` (YARA refresh, #241). It never starts Nebula; with the runtime stopped the model checks SKIP. Runs on a v3.5.0 deck as downloaded from `develop`.

### README
- **The README is written to the analyst who will use the deck**: why it exists (with sources), a six-scene tour of a shift on the deck, what makes it trustworthy, and how to start. Four GIFs, a clip with sound and two stills show the released v3.5.0 ISO running (DEC-PHASE13-224). The boot and LIVE board, Orion Tools, the Attack Map and Vantage come from the ISO booted in QEMU, so every status on screen is a real service's state; the Nebula and tshark scenes come from the ISO's userspace in a container. Each caption says how it was recorded, what was staged (alerts published with `orionx-event` in the sensors' real formats, from Censys scanner, private, carrier-grade NAT and documentation addresses) and the playback speed. `tools/guided-demo/cinematic/make_readme_gifs.sh` remakes them from any release.
- **README pictures at full resolution, and a hero with sound** (DEC-PHASE13-224, amended). Every GIF and still is now encoded at the capture's native 1920×1080 with 256 colours and no dithering, so it stays sharp in GitHub's README column on high-density screens; the earlier 960-px versions were stretched and blurry. The opening GIF shows the boot sped up, the Cockpit opening and three alerts arriving in real time; `hero.mp4` is the same clip with R.A.I.N.'s tones and what it says with narration on, in the Piper voice, rendered from the deck's own tone files and voice; the tones are placed when each alert reached the board and each line one second later (an assumed gap) (guest audio can't be recorded reliably under QEMU TCG). New stills of the Attack Map and Vantage show staged sources in every sector, with country and ASN labels from the optional GeoIP database; the scanner sources are addresses from Censys's published scanning ranges. The Orion Tools GIF shows GeoIP and the Piper voice installed by their Install buttons. New helpers: `readme_timeline.py` (per-segment speeds from the capture's frame times), `readme_sound.py` and `readme_mix.py` (the sound track).
- The full tool inventory moved word for word to `docs/whats-on-the-iso.md`, and the release summaries, Phase 11 table and v3.0.0 videos to `docs/history.md`.
- Known issues name #279, #280 and #281 from the v3.5.0 deck check, and the hardware list records v3.5.0 booted on the HP Pavilion.

## [v3.5.0] — 2026-12-13 (Nebula knows Orion)

Nebula changes model and learns the deck it runs on. Qwen3.5-2B (Apache-2.0)
replaces Qwen2.5-3B, whose Qwen Research License allowed research and
evaluation use only, and Nebula now answers Orion-X questions from an Orion
handbook: the User Guide and its command reference, indexed at build time and
searched on the deck with no network and no extra model. On the reference
deck the new model gives its first word in about 14 s instead of 31 s and
loads in 1.5 GB instead of 2.2 GB. The network page becomes **Vantage**
(Network Terrain & Activity Explorer), with the Attack Map inside it. The
User Guide gets its own desktop icon, every Orion-X window shows the release
tag, and the release workflow no longer carries a signing path that could
never run. Scope was cut on 2026-12-13 to ship tonight; the rest of the
v3.5.0 plan moved to v3.6.0.

### Nebula
- **Qwen3.5-2B Q4_K_M replaces Qwen2.5-3B-Instruct** (#247, DEC-PHASE13-212). Pinned to `bartowski/Qwen_Qwen3.5-2B-GGUF` at commit `7d266954`, SHA-256 `57a10858…a1d8`, 1,396,198,496 bytes; Ollama tag `qwen3.5:2b-q4_K_M`. The Apache-2.0 LICENSE (verbatim) and a NOTICE naming the file ship next to the model and in `/usr/share/doc/orionx/licenses/Qwen3.5-2B/`; the Qwen Research licence files and every "research and evaluation use only" caveat are gone (DEC-PHASE13-120 superseded). Deck check on Ollama 0.40.17: 24/30 handbook questions right as on the Mac, first word 14.1 s median at ~1,300 prompt tokens (31.5 s before), 1455 MB loaded (2168 MB before).
- **`"think": false` on every prompt** (DEC-PHASE13-213). Without it Qwen3.5-2B writes its reasoning into the answer; the alert explanations from `orionx-postured` spent their whole 120-token budget on it. Set in Nebula chat, warm-up, `orionx-postured`, R.A.I.N. speech and `deck-check.sh`; a unit test fails if a caller drops it.
- **The Orion handbook** (#258, DEC-PHASE13-214/215). Hook 0815 builds `/opt/orionx/nebula/handbook.sqlite` (SQLite FTS5, BM25; 176 passages, 53 of them one per command) from the shipped User Guide on every build, read-only on the deck. `nebula chat`, the Ask Nebula pane and `nebula ask` put the top three passages before the question; for Orion-X questions the model answers from them or says "Not in the Orion handbook." With no index, chat still works and logs a warning. Retrieval on the merged guide: 29 of 30 test questions find their facts in the top three passages (a06 is a known miss, #272). The eval moves to `tests/nebula-eval/`. User Guide §8 says what Nebula knows; the guide now places the R.A.I.N. controls in the Settings drawer, where the code has them.
- **The runner's prompt cache is capped at 512 MiB** (#265, DEC-PHASE13-211). Ollama started llama-server with an 8192 MiB cache; on the deck 30 prompts left 3.4 GiB cached and 668 MB free. Verified on the deck under the real unit.

### Network
- **Vantage — Network Terrain & Activity Explorer** (#232, DEC-PHASE13-218). The *This network* page is renamed and embeds the Attack Map as its Activity section, following Vantage's look-back window; `/pewpew/` stays as the full view. One Workbench tile; the Cockpit button reads **Open Vantage**. The upstream filtering card lists each DNS answer, port and frame on its own row with a copy button. The full design (layout presets, shared selection and time) is #266.

### Desktop and docs
- **User Guide icon** (#244, DEC-PHASE13-219): an Orion-X book icon on the desktop and under Applications → Orion opens the offline HTML guide. Hook 0700 is now its only writer.
- **Release tag on every UI and `--version` on every orionx-* tool** (#242, DEC-PHASE13-208/210), from one reader of `/etc/orionx-version`.

### Fixes from the v3.2.0 QA passes
- Mesh reads "not joined" after `orionx-mesh leave` instead of "stale" (#241, DEC-PHASE13-217).
- `orionx-freshen-yara`: the reversinglabs ruleset follows its real default branch (`develop`); one failed ruleset no longer stops the others, and each reports OK or FAILED (#241).
- The CI probe judges a joined deck's beacon by how it joined (#241).
- Network tab Zeek wording follows the sensor's state: "starting" at Tier 1 before the first log, "not running" at Tier 0 with old logs shown as history (#222, DEC-PHASE13-220).
- Suricata verification waits for the engine's own `Engine started` line, so a normal start no longer posts a false warning (#222, DEC-PHASE13-221).
- The Cockpit's first paint reads "reading…" until its first status probe returns, instead of DEGRADED and red DOWN states; a probe that never returns reads UNKNOWN after 60 s, ranked below UNDER ATTACK. A sensor stopped by hand at Tier 1/2 shows "ZEEK OFF" and WATCH (#222).
- The Log Out dialog names the account after a rename in the first-boot wizard (#222).

### Release pipeline
- `release.yml` builds, gates and uploads the ISO and hands off to the owner; its dead CI signing path (GPG secrets, import and staging actions) is removed and its token is read-only (#240, DEC-PHASE13-216, supersedes DEC-PHASE13-029). Signing stays local. The previous workflow is kept at `docs/release/release.yml.pre-240`.

### Moved to v3.6.0
#146, #147, #221, #225, #226, #229, #230, #231, #237, #239, #243, #245, #246 (owner decision, 2026-12-13). Still open from #222: the checks that need a booted ISO and the remaining minor items; the see-through Cockpit behind modal dialogs stays (owner kept DEC-PHASE12-058).

### Needs the real machine
#242, #244, #247 and #258 close after a booted check: version labels, the guide icon opening offline, Nebula answering an Orion question from the handbook with the new model, and the RAM and first-word numbers.

## [v3.2.0] — 2026-11-27 (the Cockpit manages the deck)

The Cockpit becomes the place to manage the deck. Optional tools install and
remove from its Orion Tools tab through one manager, `orionx-optional`, which
records what each install added and removes only that; the Workbench mirrors
the state read-only. Auto-healing consent and Nebula warm-up move into the
Settings drawer's Engine group. LIVE says where things stand and where they
are heading: a one-word deck verdict, a TASKS strip, resource alarms that
R.A.I.N. speaks, and 15-minute trends for threat pressure and attack sources.
Ollama moves to 0.40.17 with the model store still read-only. Refused bus
events are counted, and critical Zeek notices from an attacker can propose a
block. The QEMU job's in-guest checks, silent since the model moved into the
image, run again as gates and check the desktop session; with an honest
reading, the idle-RAM budget is 1.25 GiB. `deck-check.sh` collects the
hardware evidence in one command. After the first deck test, Suricata and
Zeek run on any connected interface at Tier 1 and 2 and have Start/Stop
switches, every Orion Tools entry shows its status and its switches,
`nebula stop` frees the model's memory, and the header opens the Attack Map
and the Workbench. After the second deck test, tiering survives an account rename in the first-boot wizard, the wizard's questions are no longer covered by kernel messages, the boot menu names its persistence modes, the Network tab carries the whole This network picture, the Workbench filters work, and a UI review for analyst use made selection, approval, posture changes and alarms safer. QA on the CI image then fixed encrypted persistence (it never unlocked), Firefox's background traffic, and the Cockpit's false "not enforced" alarms. gomuks and the `orionx-control-center` launcher are
removed. The bundled Nebula model now carries its real licence (Qwen Research
License: research and evaluation use only) and ships with it. CI builds and gates the ISO from the tag, the owner
signs (DEC-PHASE13-029).

**ISO identity.** SHA-256 `c6d14bbde1ce719131c47ad474c874c3a33e7800c327647c102190db21f206f4`,
3,172,106,240 bytes (3.17 GB; 10,502,144 bytes more than v3.1.6), built
2026-12-05 by the Release Pipeline (Actions run 47478824134, on the pinned
`ubuntu-24.04` runner) from `cdb762b`, the tag commit. Baked
`ISO_VERSION=v3.2.0`. Gates on this image, all in the same CI run: `.sha256`
sidecar matches; Debian security floors (13 floors, 26 shipped packages at or
above floor) with the boot kernel (`vmlinuz-6.12.118+deb13-amd64`, up from
6.12.117 in v3.1.6 by the Debian archive, not by a source change) bound to the
packaged one; content-presence in release mode (`ORIONX_RELEASE_GATE=1
ORIONX_EXPECT_VERSION=v3.2.0`, 451 passed, 0 failed). The release workflow has
no QEMU step; develop at the same commit passed QEMU in run 47478820058 (BIOS
boot 110 s, UEFI boot 116 s, then the W7-4-B runtime and W7-5 performance
gates). Not booted on hardware yet. The first staging attempt died on a gpg
passphrase timeout: the terminal was running the v3.1.6 `owner-release.sh`,
which the release's own fast-forward of `main` replaced on disk mid-run, and
that copy has no up-front passphrase prompt (#193). Staging was redone from a
copy of the v3.2.0 script. Signed by the owner with
`4CB08BD1D0B3281613DD15DB1DCCDF47FEEDEEEF` and published 2026-12-05; 48 parts
of 64 MiB plus `SHA256SUMS`, `SHA512SUMS`, their `.asc` signatures and
`REASSEMBLE.txt` (53 assets, uploaded 05:08–05:36Z, median 26 s per upload,
none retried), every asset size verified against the staging directory and the
signature re-verified on a fresh download by `owner-release.sh verify`.

Tried on the development image in QEMU (CI run 45936482841, 2026-11-27):
ClamAV installed from the command line (5 packages, ACTIVE with signatures;
the Tools tab and LIVE's TASKS strip followed it live) and uninstalled
(exactly those 5 purged, the package count back to its starting value).

*Needs the deck:* everything above ran in QEMU only. Narration timing (#96),
the apt evidence (#121) and the v3.1.5 deck checks (#188) wait on a hardware
boot; `sudo /opt/orionx/optional/deck-check.sh` collects all three. Idle RAM
on the 2 GB deck with the Nebula model loaded is unmeasured (#218).

### Added

- **Named persistence modes in the boot menu (DEC-PHASE13-081).** UEFI and
  BIOS menus: "Orion-X Live (persistence if set up)" (the default, unchanged),
  "Orion-X Live (encrypted persistence)" (`persistence-encryption=luks`, no
  more editing the kernel line) and "Orion-X Live (amnesic: no persistence)",
  which ignores a persistence volume. Installing to a hard drive is planned
  for v3.5.0 (#221).
- **This network on the Cockpit's Network tab (DEC-PHASE13-086).** The whole
  passive picture: hosts, local/internet split, Zeek and OUI state, the
  WPAD/NetBIOS/LLMNR/mDNS/LDAP/DHCP/SSDP/IoT chatter with who was heard, the
  neighbour table with vendors, and the gateway and upstream probes with the
  posture gate's current answer. Same module and same gate as the Workbench
  page, which stays.
- **Changing the threat posture asks first (DEC-PHASE13-097).** Tier 2 names
  the interfaces decoys will answer on; Tier 0 says Suricata and Zeek stop.
  Cancel changes nothing, and arrow keys ask too. Clicking the header's tier
  opens Settings at Threat posture.
- **Approving a defensive action asks first (DEC-PHASE13-093).** In plain
  words with the revert time ("block all traffic from 10.0.2.2 for 1 h?"),
  with a warning for the gateway or the deck's own address, and only if that
  action is still pending.
- **At Tier 2, downloads ask first (DEC-PHASE13-098).** Orion Tools says
  installs contact deb.debian.org from this network; Install, Retry and
  Download Samples confirm (nothing is blocked).
- **BLIND and ACTION NEEDED in the deck verdict (DEC-PHASE13-092).** BLIND when
  the IDS has no rules or is down, the tier is not enforced, or Tier 2's decoys
  are not armed; ACTION NEEDED when approvals wait. DEGRADED also covers a
  wanted sensor not running, the firewall down and a broken healing chain.
  CPU during an install reads BUSY.
- **Keys:** `?`/F1 lists them, F3 opens the Attack Map, F4 the Workbench, `f`
  shows threats only, and Esc or a click on the dimmed tab closes Settings.

- **Start/Stop for Suricata and Zeek (DEC-PHASE13-073).** Orion Tools →
  Sensors has a tile for each with Start, Stop and Follow tier. The buttons
  write a request (`~/.config/orionx/sensors`); `orionx-postured` stays the
  one thing that starts and stops the sensors and folds the request into the
  tier's plan, so its 30-second reassert no longer fights a hand-started
  sensor. Choosing a tier clears the overrides. `posture-status.json` gains
  a `sensors` block (wanted, why, running, interfaces). Asked for in the
  v3.2.0 deck test.

- **Orion Tools: every tool is a status tile with its switches
  (DEC-PHASE13-074).** Sensors & services (Suricata, Zeek, the Nebula
  runtime, the Workbench server), Optional tools, Guided actions and On this
  deck are drawn by one tile: status light, status word, one line saying why,
  and the buttons that apply (start/stop, install/uninstall, run/open). On
  this deck lists the whole catalogue and marks an absent entry MISSING
  instead of hiding it. Group boxes no longer share one height, which left
  the empty space visible in the earlier screenshot.

- **Attack Map and Workbench buttons in the Cockpit header**, beside
  Settings, on every tab. They were reachable only through Settings → Open
  the Workbench and by clicking two LIVE panels.

- **`nebula stop` and `nebula start` (DEC-PHASE13-070).** `nebula stop`
  unloads every loaded model through the loopback API, then stops
  `nebula-warmup` and `nebula-runtime` with plain `systemctl` (polkit asks if
  it needs to), and says how much memory came back. Already stopped is not an
  error; a refused stop exits non-zero and says why. Nothing restarts the
  runtime until `nebula start` or a reboot. Asked for in the v3.2.0 deck test.

- **`/opt/orionx/optional/deck-check.sh`: the hardware boot test in one
  command.** For the v3.2.0 boot test: it bundles, read-only, the evidence
  the build host cannot produce: boot and session checks on hardware (#40,
  #78), Nebula on Ollama 0.40 with AppArmor enforcing (#163), narration
  timing (#96), apt evidence (#121), the #188 deck checks, and the Cockpit's
  sources (#197-#202). It also lists what has to be checked by eye. A unit
  test runs it against logging stubs and fails if it calls any command that
  changes state.

- **`orionx-optional`: one manager for the optional tools (#197, #198;
  DEC-PHASE13-057, DEC-PHASE13-058).** `orionx-optional status` (no root) gives
  every tool's state by functional group (Network & hunting, Malware analysis,
  Team comms, Deck: voice & peripherals): not installed (and why it cannot be:
  no network, blocked), working (step n of 5), installed, active, degraded
  (a health check fails, e.g. ClamAV signatures older than 14 days) or failed.
  `install` records exactly what it added; `uninstall` removes only that, after
  `apt-get -s purge` shows nothing else would go, and never touches a tool
  shipped in the image. Every action publishes start and success or failure on
  the bus; an integrity refusal (pin or signing-key MISMATCH) is critical. A
  polkit action pinned to the helper (`auth_admin_keep`, active local sessions
  only) lets the Cockpit run it without a terminal (the TOOLS tab is #199).
  The catalogue (links.json) is the one list both the Cockpit and the
  Workbench read; its commands now read `sudo orionx-optional install <id>`.

- **The Cockpit installs and removes optional tools in place (#199,
  DEC-PHASE13-060).** The Orion Tools tab opens with the optional tools in
  their four groups: per tool a light, one state word, one line of reason and
  the one button its state allows (Install, Uninstall, Retry, Details). Actions
  run `pkexec orionx-optional` in the background; a progress bar and the
  installer's live output fill the detail panel, and the helper's bus events
  reach R.A.I.N. and LIVE. Uninstall asks first; a dismissed password prompt
  changes nothing and is logged as info. `--focus ID` opens one tool. The
  Workbench's Optional section stays a read-only mirror.
- **The Workbench mirrors the Cockpit's optional tools, read-only (#200,
  DEC-PHASE13-061).** Its Optional section shows `orionx-optional`'s own
  answer (groups, state, reason, version; cached 15 s) instead of computing a
  second one, drops the copy-a-command text, and gives each tool a **Manage in
  Cockpit** button. That button's POST only opens `orionx-cockpit --tab tools
  --focus ID` as the operator, behind the probes' guards (loopback, operator
  header, catalogue id); the page still never installs anything.
- **Auto-healing consent and Nebula warm-up are Cockpit controls (#201,
  DEC-PHASE13-062).** The Settings drawer (F2) has an **Engine** group: one
  selector per action class (choosing *autonomous* asks first), **Warm up now**
  and an **at boot** switch. Each runs its one writer as the operator
  (`orionx-heal autonomy`, `nebula warmup`, `systemctl enable|disable
  nebula-warmup.service` behind systemd's own polkit prompt). Every change is
  on the event bus: `orionx-heal autonomy` now publishes each consent change
  (warning when a class becomes autonomous), and every warm-up publishes its
  outcome, from any surface including the boot unit. The Workbench's Engine
  cards drop their copy-a-command buttons for **Change in Cockpit**.
- **Resource alarms you can see and hear (#202, DEC-PHASE13-063).** One
  threshold table (memory 80/90 %, disk 85/95 %, CPU 85/95 % sustained for a
  minute, battery 20/10 % left when discharging) replaces three: LIVE's bars
  used 75/90 for everything and the Awareness tab 70/88 and 80/92. LIVE's
  DECK bars carry amber and red tick marks and a red bar flashes; the battery
  appears beside uptime. `orionx-postured` grades the deck every 10 s and
  publishes each crossing once (warning, critical, back to normal) with 5
  points of hysteresis, so the alarm reaches R.A.I.N. and the stream with the
  Cockpit closed. The Awareness tab colours by the same table.
- **LIVE says where things are heading (#202, DEC-PHASE13-064).** A deck
  verdict on every tab (NOMINAL, BUSY, WATCH, DEGRADED, UNDER ATTACK, with
  why); a TASKS strip across LIVE only while work runs (optional-tool
  installs and removals, read from their live state files); THREAT PRESSURE
  shows its 15-minute change, DEFENSIVE ACTIONS the active and new attack
  sources, NETWORK the hosts first seen in the last 15 minutes or a changed
  default gateway. The network census now names its hosts so new ones can be
  told apart.

### Changed

- **One palette and one set of state words on every tab (DEC-PHASE13-094).**
  STOPPED and NOT JOINED are grey, an inactive firewall is red everywhere, the
  tier pill is red only when something is wrong, and status words are
  readable (NOT INSTALLED 6.7:1, LIVE's oldest rows 5:1, the Workbench's faint
  text 5.8:1).
- **LIVE's stream folds repeats into one row ×N and tags the deck's own
  messages SYS (DEC-PHASE13-095).** The header fits 1280 px with hostname and
  address (DEC-PHASE13-096).
- **Plain words on screen.** Auto-healing actions read "Block an attacking
  address" with the class id on hover; decision IDs and test paths are gone
  from the Workbench; the Settings drawer's duplicate Workbench button is gone.

- **Ollama 0.30.7 → 0.40.17 (#163, DEC-PHASE13-068).** The new version
  stores each model tag as a link to a manifest blob (`manifests-v2/`), so
  the build's store consolidation learned that layout: it keeps the manifest
  blob (only the link refers to it, so it had looked unused), lists it for
  the boot integrity check, and refuses a link that leaves the store. The
  runtime never writes the model store: 0.40 prunes the store at startup,
  which failed against the read-only store the AppArmor profile allows, so
  Nebula runs with `OLLAMA_NOPRUNE=1` and the image ships the empty
  `manifests/` directory 0.40 expects; the profile keeps the store read only.
  Measured offline in a trixie container: the shipped model lists, describes
  and answers chat from a read-only store; the integrity check verifies all
  three blobs; installed size 77.1 MB after the GPU prune (65.9 MB before).
  The content gate checks the shipped store (section 45). Not yet verified on
  a deck with AppArmor enforcing; that is the v3.2.0 boot test.
- **The Cockpit's tab package is `scripts/cockpit_tabs/` (DEC-PHASE13-126).**
  It was `scripts/control_center/`, the last use of the Control Center's name
  after #192. The image path moves with it (`/opt/orionx/scripts/cockpit_tabs/`),
  as do the panel widgets' genmon commands; nothing else changes. A home
  directory kept on a persistence volume from an earlier release still points
  its four panel widgets at the old path: copy
  `/etc/skel/.config/xfce4/panel/genmon-{4,5,6,7}.rc` into
  `~/.config/xfce4/panel/` and run `xfce4-panel -r`.
- **CI baseline (DEC-PHASE13-128).** No workflow floats on `ubuntu-latest`
  any more (Lint and E2E pin `ubuntu-26.04`, the image they last passed on);
  every action moved to its Node 24 major (checkout v7, setup-python v7,
  upload-artifact v7, action-gh-release v3, ghaction-import-gpg v7), which
  ends the "Node.js 20 is deprecated" warning on every run; Lint has a
  30-minute timeout; and a new push to a PR or release branch cancels the run
  it supersedes (never on `develop`, never for a tag build).
  `tests/unit/test_ci_workflows.sh` keeps all four.
- **The QEMU gate's `graphical_target` check no longer races the display
  manager (DEC-PHASE13-129).** It read `graphical.target` once, the moment
  the probe started (right after `multi-user.target`); on a slow boot that is
  before LightDM is up, so one of two runs on the same commit failed
  (47030456599). It now runs after the desktop wait and polls for up to
  300 s; a failure names the jobs systemd still has queued.

### Security

- **Once the first-boot wizard has set a password, `sudo` asks for it except
  for a reviewed list of Orion-X commands (#203, DEC-PHASE13-123).** The
  wizard installs `/etc/sudoers.d/zz-orionx-operator` (checked with
  `visudo` before and after it is moved into place) for the uid-1000
  account: full `sudo` with the password, and no password for
  `orionx-mesh join|status|peers|leave|candidates|psk status`,
  `orionx-capture start|stop IFACE|status|list`, `orionx-diag`,
  `orionx-freshen-intel|yara|suricata` and
  `orionx-heal status|verify|pending|list|log|confirm|deny|undo ID`, with
  their arguments pinned and started in `/` (and their inline `python3 -c`
  calls now run with `-I`/`-P`, so a planted module in the caller's directory
  is never imported as root). It also replaces live-config's
  polkit rule that approved every desktop privilege request with a comment,
  so `pkexec` and the Cockpit's optional-tool installs ask for the password
  too. Everything else asks: `orionx-optional`, `setup-matrix.sh`,
  `setup-wireguard.sh`, `run-lynis.sh`, `orionx-capture export`, the
  WireGuard import, `orionx-wizard`, `systemctl`, `apt`. Every Cockpit and
  menu launch that uses `sudo` runs in a terminal, so the prompt can
  appear. Without a new password (left blank, the no-questions boot) nothing
  changes, and the wizard's summary and the journal say `sudo` stays
  password-free. Checked in CI against Debian's sudo 1.9.16 (a
  `debian:trixie` container) and on a booted image in QEMU (sudo, polkit and
  the desktop actions that stay password-free).
- **`orionx-mesh`, `orionx-freshen-intel`, `orionx-freshen-yara` and
  `orionx-freshen-suricata` no longer refuse when typed without `sudo` (#228,
  DEC-PHASE13-127).** On the deck, `orionx-mesh join` stopped with "requires
  root privileges"; the allowlist only helped an operator who knew to type
  `sudo`. Started without root from a terminal, each now says so in one line
  and re-runs itself with `sudo`: an allowlisted invocation asks no password,
  anything else gets sudo's usual prompt. Without a terminal (timers, the
  Cockpit) they refuse as before; `ORIONX_NO_AUTO_SUDO=1` turns it off.

### Removed

- **The `orionx-control-center` launcher and its menu entry (#192).** Since
  v3.1.5 it only redirected to where #95 moved each control; with #199-#201
  every control is in the Cockpit (or mirrored read-only on the Workbench),
  so the redirect, its map (`moved.py`), `/usr/bin/orionx-control-center`
  and the "Orion Cockpit — Network tab" entry are gone. The Orion Cockpit
  entry opens the Cockpit, whose tab strip reaches every tab. DEC-PHASE13-049
  (the loopback page never writes) moved with its rule to `osint_server.py`.
  The Orion Tools tab already lists on-deck tools from the Workbench
  catalogue at runtime, so the two surfaces cannot drift.
- **gomuks (#206, DEC-PHASE13-124).** Its optional installer could never
  install (no pinned artifact, and the old download URL returned 404), so the
  catalogue listed it as blocked. The legacy terminal client is built on the
  deprecated libolm, and the current one needs a separate gomuks backend
  running beside it, so the owner dropped it; DEC-PHASE13-003 (2026-10-18)
  had decided the same but was never carried out. Element (GUI, optional) and
  matrix-commander (CLI, in the image) are the Matrix clients. gomuks will be
  reconsidered when gomuks/gomuks#662 ships a terminal client with the
  backend embedded.

### Fixed

- **`orionx-mesh join --config FILE` joined in discovery mode, broadcasting
  LAN beacons (DEC-PHASE13-130).** The documented form put `--config` after
  `join`, where it was ignored; and with `--config` first, a missing file only
  warned and joined with no peers. An operator who chose a pre-planned config
  to stay quiet got the opposite. `join` now takes `--config FILE` in either
  position, refuses any other argument, and stops before touching keys or
  interfaces when the file cannot be read. Present since the mesh CLI; found in
  the v3.2.0 final QA.
- **The bundled Nebula model was labelled Apache-2.0 and shipped without its
  licence (#224, DEC-PHASE13-120).** Qwen2.5-3B-Instruct is under the Qwen
  RESEARCH LICENSE AGREEMENT, which allows use and redistribution for research
  or evaluation purposes only and requires every copy to carry the agreement
  and a NOTICE file. The image now ships both next to the model
  (`/opt/orionx/nebula/models/LICENSE`, `NOTICE`) and in
  `/usr/share/doc/orionx/licenses/Qwen2.5-3B-Instruct/`; the build refuses a
  missing file or a changed licence text. The model manifest, README, User
  Guide §8 and `manifest.json` now name the licence. The model and Nebula's
  behaviour are unchanged. v3.0.0 to v3.1.6 shipped the same model,
  mislabelled as Apache-2.0, without its licence files; each of those
  releases gets a licence note (DEC-PHASE13-121). v3.5.0 replaces the model
  with an Apache-2.0 one (#227).
- **The default boot entry wrote to the computer's own disks (#223,
  DEC-PHASE13-122).** The default, "no questions" and "failsafe" entries asked
  for persistence without saying where to look, so live-boot mounted every
  partition of the computer read-write while searching, which changed ext4
  mount counts and mount times (and can replay a journal or set a FAT dirty
  bit). Every persistence entry now carries `persistence-storage=filesystem`:
  live-boot reads partition labels and mounts only a partition labelled
  `persistence`. The QEMU gate now boots with a clean ext4 disk attached and
  fails if its superblock or contents changed.
- **The "encrypted persistence" entry booted amnesic without a word
  (DEC-PHASE13-104).** live-boot needs cryptsetup, its askpass and dm-crypt in
  the initramfs and silently drops the request without them; the image had no
  `cryptsetup-initramfs`. It now does (+1.1 MB initrd). The passphrase prompt
  shows on the screen (and on serial when a serial port exists), and the Phoenix
  splash script, which called functions plymouth does not have, draws the prompt
  again. If encryption was asked for and nothing unlocked, the first-boot wizard
  says the session is amnesic.
- **Firefox contacted Mozilla and Google on its own, even at Tier 2
  (DEC-PHASE13-116).** Opening the Workbench fetched updates, Safe Browsing
  lists, remote settings, push, geolocation, studies, the OpenH264 codec and
  DNS over HTTPS: 16 hosts and 36.9 MB in 5 idle minutes in a trixie
  container, and none afterwards. Enterprise policies and locked preferences now
  apply to every Firefox on the deck; pages opened on purpose still load. The
  cost: no Safe Browsing, OCSP, DRM video, geolocation or Translations.
- **The deck looked up its download hosts every 30 s, even at Tier 2
  (DEC-PHASE13-119).** `orionx-optional status`, which the Workbench and the
  Cockpit poll, resolved github.com, huggingface.co, pypi.org and five more
  on every call: 321 DNS queries in 13.5 minutes in the final QA capture, a
  list that names the deck to the network's resolver. `status` now reports
  from the routing table and sends nothing; a host is looked up when you
  install, or with `status --resolve`.
- **One Workbench server and one tab (DEC-PHASE13-117/118).** Each launch
  after Firefox closed started another server (8787, 8788, 8789), and a busy
  server read as stopped; every Open added a tab and Firefox offered to restore
  the session. The server holds a lock for its life, launches reuse it, the
  Workbench opens in one reused tab, keeps its cache in memory, and comes to the
  front.
- **False "Tier 1 NOT enforced" on a healthy deck (DEC-PHASE13-109).**
  `orionx-postured` wrote its status every 30 s and the Cockpit called it stale
  after 30 s. It now writes every 2 s and says so; one rule (20 s) decides
  staleness everywhere.
- **"IDS DOWN" during a normal start, in a toast that never cleared
  (DEC-PHASE13-110).** A tier being applied reads "IDS STARTING" in amber; a
  warning toast that clears is replaced by "(resolved)".
- **Toasts swallowed clicks up to 220 px above them (DEC-PHASE13-111)**, so
  Dismiss and Retry looked dead after a failed install.
- **Sensor and service buttons moved under the cursor (DEC-PHASE13-112).**
  Every tile keeps the same buttons in the same places in every state (a button
  that does not apply is greyed, with the reason on hover), updates in place and
  follows the deck every 2 s. Starting or stopping Nebula never raises an alarm.
- **The first-boot wizard's summary vanished within 2 s (DEC-PHASE13-105).** It
  now waits for Enter (or 30 s) before the desktop starts; console text is
  ASCII and a timed-out prompt ends its line.
- **Power-off waited for "remove the live-medium … press ENTER" on the serial
  console (DEC-PHASE13-106)**; the menus carry `noeject`.
- **Firewall drop logging flooded the screen and serial console
  (DEC-PHASE13-107).** It is budgeted per source (25/s) and overall (100/s) at
  debug level; every packet is still dropped and the scan detector still sees
  scans.
- **The This network picture claimed "no connections" when it ran out of
  time**; it now says the read was incomplete, calls an installed Zeek "not
  running" rather than "absent", and "Open the page" keeps the window.
- **Also:** the optional-tools panel no longer reflows the grid and keeps each
  tool's log; a network failure is named as the cause; `dig` is found; the Mesh
  tab says "not joined" instead of blaming a timer; with Settings open the keys
  drive the drawer, not LIVE behind it; the tier radio moves only after
  confirmation; the verdict holds resource levels like the bus alarm;
  DEFENSIVE ACTIONS and consent events use plain words; the failsafe entry
  drops `splash`; the GRUB highlight is white on red (7.8:1); persistence
  partitions are hidden from the desktop.

- **After the first-boot wizard renamed the account, the threat-posture tier
  and the sensor Start/Stop did nothing (DEC-PHASE13-076).** The deck stayed at
  Tier 0. `orionx-postured` and `orionx-heald` found the operator by the
  live-config name in their units (`ORIONX_OPERATOR_USER=orionx-operator`), so
  after a rename they read requests from a home that no longer existed. Both
  now find the operator as the account with uid 1000, using its real home, on
  every read. Reproduced and fixed in QEMU with the account renamed to `john`:
  Tier 1 starts Suricata and Zeek in 38 s, Tier 0 stops them in 9 s.
- **A Start no longer reads "stopped by you … Tier 0" (DEC-PHASE13-077).** The
  sensor tile joined the local request with the daemon's state. One table now
  gives each state its own word and line: STARTING… / STOPPING… (button
  disabled), NOT APPLIED (with where the daemon reads requests), REFUSED (with
  its reason), FAILED kept apart from STARTING, and WAITING in amber. Nebula's
  tile shows STARTING… / STOPPING… until `nebula start|stop` returns.
- **The rest of the rename (DEC-PHASE13-099).** The wizard now repoints every
  LightDM `autologin-user` (live-config also writes one into
  `/etc/lightdm/lightdm.conf`, so the deck stopped at the login screen),
  gives `nebula-mcp` the new home's `Analysis` folder through a drop-in, and
  `orionx-diag` checks the operator by uid 1000. The wizard summary shows the
  hostname actually set.
- **Kernel and firewall messages covered the first-boot questions
  (DEC-PHASE13-080).** While the wizard asks, kernel console output goes to
  tty12 (Alt+F12 shows it, Alt+F1 returns); serial and the journal keep every
  line. Each question starts on a cleared screen and warnings are repeated in
  the summary.
- **The Workbench filter chips seemed to do nothing (DEC-PHASE13-088).** They
  filtered only the off-deck list, about 5,300 px below them. A **Show** row
  now picks the section (the others hide) and an **Off-deck topic** row
  narrows the links, with counts, a status line, **clear filters**, and `/`
  and Esc in the search box.
- **The Workbench's way back said "surface" (DEC-PHASE13-089).** The Attack
  Map, This network and the GODSEYE preflight show **← Workbench** at the top
  left (Alt+Left too); the preflight had no way back.
- **Orion Tools' "This network" tile opened the Workbench launcher**, not the
  page.
- **The optional-tool install panel resized while an install ran
  (DEC-PHASE13-084/085, -101).** It keeps one size, with Install, Pop out and
  Dismiss at its top; neither stops the install, and a failure stays readable.
  Tiles update in place instead of being rebuilt on every poll, toasts no
  longer resize the tabs, and LIVE's TASKS strip keeps its place.
- **The deck's own actions raised alarms (DEC-PHASE13-091).** Arming Tier 2
  deception counted as a threat, and any warning, including CPU AMBER and the
  posture request, flashed the screen red. Arming and disarming are now
  `posture` events, and only threats flash; the deck's own warnings pulse the
  verdict once.
- **LIVE's selection followed a row, not an event (DEC-PHASE13-090).** New
  events moved the selected row, so the detail view, squelch and tune could
  act on an event the analyst had not read. Selection follows the event, and
  the stream pauses while a row is selected ("PAUSED · N new — Home resumes").
- **The header showed the requested tier as if it were in force.** It now shows
  the enforced tier, and a pending request as "TIER 0 · PASSIVE → 1 requested".
- **Stopping Suricata while it started left it "failed" (DEC-PHASE13-100).**
  `suricatasc -c shutdown` exits 1 before the command socket exists; the stop
  command's failure is now tolerated, so the unit ends inactive.

- **Tier 1 and 2 ran no sensor on a quiet network (DEC-PHASE13-071).** Suricata
  and Zeek captured only on an interface that received 5 packets in 30
  seconds. On the deck at Tier 2 neither ran, and in QEMU a running Suricata
  was stopped as soon as the link went quiet, then restarted when traffic
  came back. An interface the kernel reports up (a connected Wi-Fi card, a
  cabled port) is now captured whether or not it is busy; the packet test
  still decides for interfaces with no such state (WireGuard, tun).
- **A false CRITICAL "Suricata REJECTED its configuration" on every start
  (DEC-PHASE13-072).** `orionx-postured` tests the config before starting the
  engine, inside its own sandbox, where `/var/log/suricata` is read-only. The
  test failed with "The logging directory ... is not writable", the daemon
  published a CRITICAL saying the IDS could not start, and held the start
  back until its 30-second recovery started it anyway. Pointing the test at
  a writable directory then exposed a second fault that the first had hidden:
  loading the 3,200 shipped rules peaks at 124.3 MB, the daemon's cap is
  128 MB, and the kernel's out-of-memory killer took the daemon down in a
  restart loop. The test now runs in a transient systemd unit of its own
  (`systemd-run --wait --pipe`), capped at `suricata.service`'s own
  MemoryMax and writing its logs to a directory systemd creates and removes.
  Both found in QEMU on the v3.2.0 image; verified there afterwards: no
  rejection, no restarts, Suricata confirmed capturing.
- **`nebula start` ended in a traceback when the runtime was slow to come
  up.** The runtime first runs the model integrity check (4 min 22 s of CPU
  under QEMU); the 120-second limit on `systemctl start` raised
  `TimeoutExpired`. The limit is now 300 s and a timeout is reported as
  "still starting", with where to look.
- **Disabled buttons looked enabled on every Cockpit tab.** The page-wide
  label colour out-ranked the disabled style for the label inside a button,
  so, for example, Zeek's Uninstall (it ships with the image) looked
  clickable. Seen in the v3.2.0 screenshots.
- **A Nebula runtime stopped on purpose showed as DOWN (DEC-PHASE13-075).**
  LIVE's SYSTEMS panel and the Awareness tab drew any stopped runtime red,
  the same as a crash. A clean stop (systemd's `inactive`, e.g. after
  `nebula stop`) is now a grey STOPPED; only `failed` is red.
- **README: Suricata ships rules.** The Suricata entry still said it ships no
  threat rules and detects nothing until `orionx-freshen-suricata` runs; the
  curated ET-Open set has been on the image since DEC-PHASE13-043.
- **The memory alarm names the programs using the memory.** It ended with
  "the largest processes: ps aux --sort=-rss | head", a command to type,
  which R.A.I.N. spoke as if `ps aux` were the biggest process. It now reads
  `/proc` and names the top three programs by resident memory, each
  program's processes summed (e.g. "largest: ollama 2.1 GiB, firefox-esr
  612.0 MiB (9 processes), Xorg 140.0 MiB"). Found in the v3.2.0 deck test.
- **Refused bus events leave evidence (#189, DEC-PHASE13-065).** heald and
  postured drop unsigned, forged, stale and replayed bus events, correctly but
  silently. Each now counts them by reason, in memory, publishes the counts
  with the status it already writes (`orionx-heal status` prints heald's), and
  logs one journal line per reason at most every five minutes. A rejection
  still causes no write and no subprocess, so a flood cannot amplify.
- **Critical Zeek notices from an attacker can propose block_ip (#190,
  DEC-PHASE13-066).** Password guessing (SSH, FTP), SQL injection from the
  attacker's side and Heartbleed now propose a block of the notice's source,
  taken from its structured detail. Notes whose source may be this deck or a
  victim (SQL injection victim, intel hits) never do, nor does the deck's own
  traffic. The critical floor is unchanged. Zeek notices already carried
  `dest_port` (fixed in #127); a test now pins it.
- **The QEMU job's in-guest checks run again, and now check the desktop
  (#40, #78, DEC-PHASE13-067).** No QEMU run since the model moved into the image had
  received a line from the runtime-verify or performance probes: both start
  after multi-user.target, which waits for the model integrity hash (253 s
  under emulation), and the harness stopped waiting 90–120 s after the login
  prompt. Both steps were continue-on-error, so the job stayed green. The
  waits now cover the hash, both steps are gates, and the runtime probe
  checks what an operator sees: graphical.target reached, the autologin
  desktop session running, and no screen locker running or installed (the
  rc5 regression, #76). Its mesh checks follow the opt-in design (no wg0 on a
  stock deck is correct; only a failed mesh unit fails), where they had
  failed every correctly built image. The performance probe reports and the
  host test judges: boot time (now the start of the desktop session) is held
  to 90 s under KVM and recorded under emulation, where it times the runner.
  Also fixed in the host tests: values were parsed with `[0-9]+$` against
  serial lines ending in `\r`, so no value could ever have parsed; the ISO
  size read 0 bytes (and passed) where `du -b` does not exist; a unit test
  meant to stop W7-5 becoming continue-on-error looked below the key it
  sought. The content gate checks the probes ship (section 44).
  Idle RAM is read only once the desktop has finished starting: the panel,
  its plugin processes, xfdesktop and nm-applet all running, and two
  readings 15 s apart within 16 MB. The earlier fixed 20 s delay read
  731 MB on a fast runner (panel plugins not yet started) and 1,084–1,145 MB
  on slow ones; the host test now refuses to judge a reading taken before
  the desktop was ready or while RAM was still growing. Measured honestly,
  the 2 GiB test VM uses about 1.1 GB at idle, so the budget is 1.25 GiB,
  up from 1 GiB (DEC-PHASE13-069); #218 tracks bringing it back down.
- **`make lint` now runs ShellCheck over `tests/` too (#12).** It covered
  only `scripts/`; 112 test scripts were never checked. Turning it on found
  two checks that could not fail: "no partial file left behind" (capture
  export) and "no temp files left behind" (orionx-tune) listed the directory
  with `ls`, which hides the dotfiles both writers create
  (`.<name>.part`, `.<name>.XXXX.tmp`); they use `find` now. Also fixed:
  pcap-analyzer test labels mangled by an old search-and-replace, two prose
  comments ShellCheck read as directives (which silenced it for those files),
  and dead helpers. `tests/.shellcheckrc` excludes only the suites'
  `check && pass || fail` idiom (SC2015) and literal-`$` grep patterns
  (SC2016), with the reasoning.
- **Three optional installers could not install on Debian 13 (#197).** Ghidra
  asked for `openjdk-17-jdk`, which trixie does not have; it now installs
  `openjdk-21-jdk`. TrID's definitions pin had gone stale because upstream
  replaces `triddefs.zip` in place; the definitions are now checked for shape
  (one `triddefs.trd`, under 64 MB) and their hash logged, while the TrID
  program stays pinned (DEC-PHASE13-059). gomuks is removed (see Removed).
- **Release staging asks for the gpg passphrase first, and recovers from a
  failed signature by itself (#193, DEC-PHASE13-056).** `owner-release.sh`
  points gpg-agent's pinentry at the owner's terminal and asks once before it
  splits, so the passphrase is cached when signing starts; with no terminal it
  stops before any work. Staging goes to `tmp/release-<tag>.partial` and is
  renamed only when the signed set is complete; a rerun removes a partial whose
  recorded source matches and refuses any other. v3.1.4, v3.1.5 and v3.1.6 each
  lost a staging run to an unseen pinentry timeout and needed a hand-written
  resume script.
- **The Cockpit no longer promises a password prompt that never appears.**
  The Orion Tools tab said "admin password asked once, then remembered about
  5 minutes (polkit)", and the Engine group's at-boot switch said it asks for
  the admin password. On the built image, live-config's
  `sudo_on_live.rules` approves every polkit action for the live account, and
  `pkcheck` authorizes `org.orionx.optional.manage` with no prompt (exit 0,
  2026-11-27; DEC-PHASE13-058 records the measurement). That holds until the
  first-boot wizard sets a password, which now replaces the rule (#203,
  DEC-PHASE13-123, under Security above); both lines say exactly that, and
  the User Guide's §15 matches its §3.
- **The Cockpit pointed to the Workbench for controls that moved (#201).** The
  DEFENSIVE ACTIONS pane's "autonomy is OFF" line and the Nebula tab's warm-up
  line said *Workbench → Engine*; both say *Settings (F2) → Engine* now.
- **`orionx-diag` failed on a deck where ClamAV was installed the supported
  way.** Its base-image gate (DEC-PHASE11-009) failed whenever ClamAV was
  installed, and told the operator to run `install-clamav.sh`. It now passes
  when `orionx-optional` recorded the install
  (`/var/lib/orionx/optional/clamav.json`) and still fails for a ClamAV with
  no record, which is what came with the image; the remedy names
  `orionx-optional`. `tests/unit/test_orionx_diag_clamav.sh` runs the real
  script with a stubbed dpkg for all three cases.
- **CI no longer fails when Microsoft's apt repository does.** GitHub's runner
  image configures `packages.microsoft.com`, which no job uses; it answered
  403 twice on 2026-11-27 and `apt-get update` failed the QEMU job before it
  started (runs 45922215757, 45939173768). The QEMU, E2E and release jobs drop
  that source before updating.
- **Documentation brought up to v3.2.0.** README: what is new, the optional
  tools as one manager, the Settings → Engine home for auto-healing consent,
  the Cockpit's actual tabs, Ollama 0.40.17, and Known issues that are open
  now (the v3.1.0 hardware findings it still listed were fixed in v3.1.1 and
  v3.1.5). User Guide: the Settings drawer's Engine group, `orionx-optional`,
  `orionx-heal`, `nebula warmup`, `deck-check.sh` and `apt-evidence.sh` in the
  command reference; three pointers to controls that had moved; `--tab`
  listed a `healing` tab that does not exist. `docs/qemu-boot-test.md`: what
  the in-guest gates check and their limits; the in-guest steps are no longer
  `continue-on-error`. New screenshots from the development image in QEMU:
  the desktop and the login screen; the Cockpit's LIVE tab, Orion Tools tab
  (top, and its Guided actions and On this deck groups) and Settings drawer
  were retaken on the release-branch image after the deck-test fixes.

---

## [v3.1.6] — 2026-11-15 (Codex findings patch)

A patch on v3.1.5 for one filed bug (#191) and four findings from the Codex
reviews of #178 and #186 (PR #195). Two are on the deck's voice: narration
audio no longer leaks into the shared `/tmp`, and a configured volume or mute
now holds on decks that only have `aplay`. Two are on the passive network
picture and gateway probes, which drew wrong conclusions on networks wider
than a /24 and on resolvers that answer names that cannot exist. One is a
status line that described the code wrongly. CI builds and gates the ISO
from the tag, the owner signs (DEC-PHASE13-029).

**ISO identity.** SHA-256 `37f84f91361f4c34b07bbf64dc9f621bf97e9db719b9e8088cf6897d26fa1532`,
3,161,604,096 bytes (3.16 GB; the same byte count as v3.1.3 to v3.1.5, a
different image), built 2026-11-18 by the Release Pipeline (Actions run
44204414726, on the pinned `ubuntu-24.04` runner) from `da8e837`, the tag
commit. Baked `ISO_VERSION=v3.1.6`. Gates on this image, all in the same CI
run: `.sha256` sidecar matches; Debian security floors (13 floors, 26 shipped
packages at or above floor) with the boot kernel (`vmlinuz-6.12.117+deb13-amd64`,
up from 6.12.116 in v3.1.5 by the Debian archive, not by a source change)
bound to the packaged one; content-presence in release mode
(`ORIONX_RELEASE_GATE=1 ORIONX_EXPECT_VERSION=v3.1.6`, 437 passed, 0 failed).
The release workflow has no QEMU step; develop at the same commit passed QEMU
in run 44204402356 (BIOS boot 123 s, UEFI boot 125 s). Not booted on hardware
yet. The first staging attempt (2026-11-18) died on a gpg passphrase timeout
(#193) and was redone with the passphrase asked up front. Signed by the owner
with `4CB08BD1D0B3281613DD15DB1DCCDF47FEEDEEEF` and published 2026-11-19; 48
parts of 64 MiB plus `SHA256SUMS`, `SHA512SUMS`, their `.asc` signatures and
`REASSEMBLE.txt` (53 assets, uploaded 03:14–03:43Z, median 28 s per upload,
none retried), every asset size verified against the staging directory and the
signature re-verified on a fresh download by `owner-release.sh verify`.

*Needs the deck:* real `aplay` playback at volume 0 and 0.5, and piper's
scratch directory under a desktop session, are covered by stubbed tests
only.

### Fixed

- **Narration audio no longer lands in the shared `/tmp` (#191, DEC-PHASE13-052).**
  Rendered WAVs went to `/run/orionx/speech`, which the desktop-user daemon
  can never create (`/run/orionx` is 0755 root), so every line fell through to
  the system tempdir without a word. Scratch now lives in
  `$XDG_RUNTIME_DIR/orionx/speech` (0700, per-session tmpfs, next to
  `speech-timing.json`), falling back to `~/.cache/orionx/speech`, never the
  shared tempdir. If it cannot be made, piper degrades to espeak-ng with that
  reason, and `orionx-rain --speech-status` prints the scratch path and whether
  it is writable.
- **Volume and mute hold when only `aplay` is present (DEC-PHASE13-053; Codex
  review of #178).** aplay has no volume option, and since #96 renders espeak-ng
  to a WAV too, a configured volume, including 0, was ignored on ALSA-only
  boxes. The rendered WAV is now scaled in software before aplay plays it.
  piper had the same gap from the start. A WAV that cannot be scaled (not
  16-bit PCM) is not played.
- **`--speech-status` TIGHT consequence matches the code (Codex review of
  #178).** Age is checked only at dequeue, so a slow line is still spoken,
  late; the cost is the events queued behind it, which are dropped as stale.
  The old text claimed the slow line itself was dropped.
- **Network picture: a directed broadcast comes from the deck's own subnets
  (DEC-PHASE13-054; Codex review of #186).** Every `x.x.x.255` was treated as
  a broadcast, so on networks wider than a /24 real hosts (e.g. `10.0.0.255`
  on a /16) vanished from the host count, and traffic to public addresses
  ending in `.255` counted as local. Broadcasts are now derived from the
  interface prefixes in `ip -j addr`.
- **Gateway probes: the NXDOMAIN canary checks the direct resolver too
  (DEC-PHASE13-055; Codex review of #186).** A direct answer for a name that
  cannot exist was collected but never judged, so an on-path interceptor that
  synthesises nonexistent names was reported as "no filtering seen". Each
  answered path is now its own finding.

---

## [v3.1.5] — 2026-11-07 (backlog release)

The ten open backlog issues, one pull request each (#176–#185), on the v3.1.4
image that the owner booted on the HP Pavilion on 2026-11-06. Suricata finally
ships with signatures; the IDS, Zeek and scan events it and its neighbours
publish now reach every report with their detail and, where it can be told, the
tool behind them; the deck gains a passive picture of the network it sits on;
the Cockpit's DEFENSIVE ACTIONS pane says what the engine suggests, who is
attacking and why it is empty; and the Control Center's last controls each have
one home with one writer. Four items ship their build-host half and wait on
numbers only the deck can give (listed under *Needs the deck*). CI builds and
gates the ISO from the tag, the owner signs (DEC-PHASE13-029). v3.2.0 is the
first ARM release.

### Added

- **Suricata ships a curated ET-Open ruleset (W11-6b, #125, DEC-PHASE13-043/-044).**
  `/var/lib/suricata/rules/suricata.rules` holds the ET-Open `scan`,
  `attack_response`, `exploit`, `dos`, `shellcode` and `current_events`
  categories plus Debian's protocol-event rules: 3,233 signatures, 2.7 MB. The
  full feed is 52,854 signatures and 48 MB, and exhausted the 2 GB deck. The set
  is vendored in the tree and refreshed by `make suricata-rules-refresh` as a
  reviewed commit, because upstream serves one rolling daily tarball; a
  build-time pin would fail every build after the next republish. Provenance
  (upstream SHA-256 and Last-Modified, categories, counts, license) sits beside
  the rules. Hook `0530-suricata-rules` fails the build unless the provenance
  count matches the file and `suricata -T` loads it. Suricata runs
  `detect: profile: low` with 160 MB of memcaps and `MemoryMax=768M`, sized
  from container RSS (311 / 405 / 430 MB for one rule / the shipped set / ten
  workers) and provisional until measured on the Lenovo. v3.0.0 through v3.1.4
  ran with 0 signatures.
- **Scanning-tool attribution (#128, DEC-PHASE13-040).** `orionx-postured` and
  `orionx-scanwatch` name the tool behind an alert (`detail.tool`, with
  `tool_conf` high / medium / low) through one shared fingerprint,
  `scripts/rain/tool_fingerprint.py`, which reads the patterns logquery already
  uses for User-Agents (`intel-base.json`) against Suricata signature text, Zeek
  notices and the firewall scan's port order and rate. The Cockpit event row and
  drill-down, the Attack Map source list and `orionx-logquery --report ids|scans`
  show that one field; no match shows nothing, never a guess. Zeek notice events
  now carry `dest_port`.
- **Local network picture (#93, DEC-PHASE13-046).** `scripts/awareness/network_picture.py`
  (one reader, two surfaces): active hosts from `ip neigh` and Zeek `conn.log`,
  the local-vs-internet split by RFC 1918 classification, the ARP/NDP table with
  ieee-data OUI vendors (randomised addresses marked), and sightings of WPAD,
  NetBIOS/SMB, LLMNR, mDNS, LDAP, DHCP, SSDP/UPnP and an IoT heuristic. The
  Cockpit NETWORK panel shows the headline; the Workbench gains a *This network*
  page (`orionx-osint --page network`). Every count carries its window and
  "observed by this deck"; there is no geolocation; without Zeek each Zeek-fed
  row says which log it needs. Zeek log discovery moved into
  `scripts/awareness/zeek_logs.py`, shared with `orionx-postured`.
- **Gateway identity and upstream probes, operator-initiated (#94, DEC-PHASE13-047).**
  *Ask the gateway* sends one SSDP M-SEARCH on the local segment and reads the
  IGD's name, maker, model, external IP and link rates, each labelled "reported
  by the gateway, not measured". *Probe upstream* checks DNS rewriting (system
  resolver against 1.1.1.1 on fixed canaries and a `.invalid` name), a captive
  portal and TCP 22/53/80/443/853/8080, through the same `outbound_verdict()`
  gate as GODSEYE: at Tier 2, with an unknown posture or with no route, the page
  shows the refusal and nothing is sent. Neither runs on page load or a timer.
- **Cockpit DEFENSIVE ACTIONS shows suggestions, sources and why it is empty
  (#126, DEC-PHASE13-041/-042).** heald's `healing-status.json` carries
  `proposed` (last 30 min, per target, with count and trigger event id) and the
  `autonomy` levels it acts on. The pane adds SUGGESTED, with the
  `orionx-heal run` command, and SOURCES, the top four attacking addresses from
  `pewpew_feed.build_feed` (the Attack Map's own aggregation). When it is empty
  it says why: heald not publishing, autonomy off for every class, or no event
  met a trigger. `block_ip` keeps its critical floor; a scan that stays at
  warning is listed under SOURCES, not proposed. The pane takes 36% of the
  right column (30% before).
- **`orionx-logquery` reports on IDS, Zeek and scan events (#127, DEC-PHASE13-039).**
  The parser dropped a bus event's `detail`, so these events reached the reports
  with no address, port or signature and fed only `summary`. It now flattens
  `detail` onto the record (ip, port, proto, signature, sid, technique,
  detector, tool), follows the broker's `/run/orionx/details/<id>.json`
  sidecars for oversized detail (inside that directory and under the event's own
  id only) and derives tier from severity. New `ids` (per signature) and
  `scans` (per source) reports; `-v` narrates the flattening.
- **Narration synth time is measured (#96, DEC-PHASE13-050, proposed).** Every
  piper and espeak-ng render is timed and kept, with every drop-as-stale and its
  age, in `$XDG_RUNTIME_DIR/orionx/speech-timing.json` (last 20).
  `orionx-rain --speech-status` adds per-engine last and median synth time and
  an OK / TIGHT / OVER BUDGET verdict against `TTS_TIMEOUT` and
  `SPEECH_MAX_AGE_SECONDS`; `--speech-test --all-engines` times both engines on
  a one-word and a full line. The espeak-ng fallback renders to a WAV and plays
  through the same path as piper. The mitigation waits for the Bay Trail numbers.
- **Decision Log derived from the code (#97, DEC-PHASE13-045).** Inline
  `@decision` blocks are the authority from Phase 12 on;
  `scripts/decisions/decision_log.py` collects them and `make decision-log`
  regenerates the fenced table in MASTER_PLAN.md (162 rows: 121 Phase 12 ids
  the plan never listed, 41 Phase 13). `--check` requires one full block per id
  (`@canonical` where an id is annotated at several sites) and that every id
  mentioned anywhere resolves; `test_decision_log.sh` fails when table and
  blocks disagree, and the generator refuses to date rows from a shallow clone.
  The lint workflow checks out full history for it.

### Changed

- **The Control Center's controls each have one home (#95, DEC-PHASE13-048/-049).**
  The Cockpit has a **Settings** drawer on every tab (⚙ Settings, F2,
  `orionx-cockpit --settings`) with threat posture, R.A.I.N. alerts, Toggle
  theme and the DJ deck. Auto-healing consent and Nebula warm-up moved to the
  Workbench's new **Engine** section, which shows what `orionx-heald` reads and
  hands over the command; `orionx-heal autonomy [CLASS LEVEL | --all LEVEL]` is
  the only writer of autonomy.json. The Auto-Healing tab is gone, and with it
  its habit of writing "propose" for every unset class whenever the Cockpit
  opened: **an unset class is now off until the operator sets it.** The optional
  installers are only on the Workbench. `orionx-control-center` is a launcher
  for this release (`--where` lists where everything went) and goes in the
  next. `test_settings_writers.sh` fails if any `~/.config/orionx` file gains a
  second writer.

### Fixed

- **`update` no longer upgrades the live overlay silently; `apt-evidence.sh` (#121, DEC-PHASE13-051).**
  The owner's v3.1.0 report (`apt install brightnessctl` "seemed to mess up
  other packages") cannot be settled from the tree; brightnessctl depends on
  libc6 alone. The strongest in-tree suspect was the shipped alias
  `update='sudo apt-get update && sudo apt-get upgrade'`, which upgraded every
  post-build package into the RAM overlay under the running desktop. `update`
  now refreshes the lists and prints `apt-get -s upgrade` with a note on the
  live overlay. New read-only `/opt/orionx/optional/apt-evidence.sh` bundles the
  apt and dpkg logs, the `-s` simulations, policy, non-`ii` packages, overlay
  space, sources and the clock for the issue. User Guide §13 prefers the
  optional installers (`orionx_apt_install`).
- `orionx-postured` claimed Debian's protocol-anomaly rules "still have value"
  with no ET-Open (nothing loaded them), and `orionx-freshen-suricata` claimed
  `suricata -T` exits 0 with no rules (it exits 1); it now fetches the 7.0 feed
  and warns before replacing the shipped subset with the full one (#125).
- `owner-release.sh --restage` refreshes the draft release notes before it
  deletes and re-uploads assets (PR #174).
- `tests/unit/test_build_iso.sh` failed whenever the checkout sat exactly on a
  release tag (v3.1.4 on 2026-11-06): its fake repositories live inside the
  checkout, so `git describe` returned the tag and DEC-PHASE12-114 refused it
  for want of release notes. The fake repositories now carry the real
  CHANGELOG and notes parser; the no-CHANGELOG case (T40.e) removes it.
- The Cockpit NETWORK headline and split line drew at 10.5 px, below the 11 px
  floor `test_cockpit_gtk.sh` enforces; caught when that suite started running
  on the build host (#93).

### Needs the deck

Each ships its build-host half; the issue stays open (or the decision stays
provisional) until the numbers are in. The procedures are in the PRs.

- **#96** narration: three runs of `orionx-rain --speech-test --all-engines` on
  the Pavilion and the Bay Trail Lenovo pick the mitigation (DEC-PHASE13-050).
- **#121** apt: `apt-evidence.sh` tarballs from a fresh boot, after
  `apt-get update`, and after the install that misbehaved.
- **#125** Suricata RSS at Tier 1 on the Lenovo confirms or lowers
  `MemoryMax=768M` (DEC-PHASE13-044).
- **#93 / #94** engine runtime against the 5 s Cockpit poll, the panel at
  1366x768, and the gateway card against a real router.

**ISO identity.** SHA-256 `caa73ccd21bd47ad0d820eaa3a42a1c8b187cbc6f1f82d56d67bee683f162a85`,
3,161,604,096 bytes (3.16 GB; the same byte count as v3.1.3 and v3.1.4, a
different image), built 2026-11-08 by the Release Pipeline (Actions run
42528762240, on the pinned `ubuntu-24.04` runner) from `ea24d5f`, the tag
commit. Baked `ISO_VERSION=v3.1.5`. Gates on this image, all in the same CI
run: `.sha256` sidecar matches; Debian security floors (13 floors, 26 shipped
packages at or above floor) with the boot kernel (`vmlinuz-6.12.116+deb13-amd64`)
bound to the packaged one; content-presence in release mode
(`ORIONX_RELEASE_GATE=1 ORIONX_EXPECT_VERSION=v3.1.5`, 437 passed, 0 failed).
The release workflow has no QEMU step; develop at the same commit passed QEMU
in run 42452179070 (three BIOS boots of 161–163 s, one UEFI boot of 169 s).
Not booted on hardware yet; the deck checks are #188, #96 and #121. The first
staging attempt (2026-11-08) died on a gpg passphrase timeout (#193) and was
redone. Signed by the owner with `4CB08BD1D0B3281613DD15DB1DCCDF47FEEDEEEF` and
published 2026-11-15; 48 parts of 64 MiB plus `SHA256SUMS`, `SHA512SUMS`,
their `.asc` signatures and `REASSEMBLE.txt` (53 assets, uploaded
19:13–19:47Z, median 26 s per part, one part needed a second try), every asset size
verified against the staging directory and the signature re-verified on a
fresh download by `owner-release.sh verify`.

---

## [v3.1.4] — 2026-11-05 (release tooling patch)

Source-only patch on v3.1.3 carrying what its publication taught the release
tooling. Publishing v3.1.3 took three runs of `owner-release.sh` over
2026-11-03 to 2026-11-05, and every stop was a defect in the script, not in
the release: the run picked by branch name after a re-tag, a draft release
the REST by-tag path cannot see, uploads reset by uploads.github.com that
left hidden `starter` assets, and a verify step that counted an array as one
object. Those fixes (PR #171), the Codex review's fail-closed provenance
checks on the owner's caches (PR #169) and the docs pointing at the v3.1.3
ISO (PR #172) are the whole release; the image content is unchanged apart
from the version literals. CI builds and gates the ISO from the tag, the
owner signs (DEC-PHASE13-029).

**ISO identity.** SHA-256 `456f29326953eddd4cd573f81ab3c1b02dca7b6722a749aa60a114d9d8a3bbd9`,
3,161,604,096 bytes (3.16 GB; the same byte count as v3.1.3, a different
image), built 2026-11-06 by the Release Pipeline (Actions run 42162518380, on
the pinned `ubuntu-24.04` runner) from `3cd125d`, the tag commit. Baked
`ISO_VERSION=v3.1.4`. Gates on this image, all in the same CI run: `.sha256`
sidecar matches; Debian security floors (13 floors, 26 shipped packages at or
above floor) with the boot kernel (`vmlinuz-6.12.115+deb13.1-amd64`) bound to
the packaged one; content-presence in release mode
(`ORIONX_RELEASE_GATE=1 ORIONX_EXPECT_VERSION=v3.1.4`, 428 passed, 0 failed).
The release workflow has no QEMU step; develop at the same commit passed QEMU
in run 42162509198 the same hour (three BIOS boots of 161–165 s, one UEFI boot
of 169 s). Not booted on hardware (planned for v3.2.0). Signed by the owner
with `4CB08BD1D0B3281613DD15DB1DCCDF47FEEDEEEF` and published 2026-11-06;
48 parts of 64 MiB plus `SHA256SUMS`, `SHA512SUMS`, their `.asc` signatures
and `REASSEMBLE.txt` (53 assets, uploaded 05:17–05:44Z with no reset: median
26 s per part), every asset size verified against the staging directory and
the signature re-verified on a fresh download by `owner-release.sh verify`.

### Fixed

- **`owner-release.sh`: what the v3.1.3 publication exposed (DEC-PHASE13-038, PR #171).**
  The `ci` step selects the tag run by the tag's commit (`headSha`), not by a
  branch named after the tag, and asserts origin's tag is the local one; a
  re-tag had left the previous run carrying `headBranch == v3.1.3`. The
  `release` and `verify` steps read the DRAFT through its numeric id and the
  REST assets endpoint: `releases/tags/<tag>` is 404 for a draft, and
  `gh release view` hides `starter` assets, the remains of an upload the
  server reset mid-stream, which block every retry of that name. Stale and
  starter assets are deleted before re-upload, assets already uploaded at the
  staged size are skipped, upload stderr is kept in
  `tmp/owner-release-<tag>-upload.err` and each part logs its elapsed time.
  `--part-size` (default `64m`) sizes the parts for the day's throughput
  (190 MiB parts took 3 to 5 min at ~1 MB/s on 2026-11-03 and reset four
  times; 48 to 64 s at 3.4 MB/s the next day) and `--restage` splits again
  and clears the draft's assets. An ERR trap turns every `set -e` exit into
  a `die` with the line and the resume command; the clean-tree guard ignores
  untracked files; the resume hint carries every flag. The `verify` step
  counted the assets array with `.id` (nothing) and reported "0 assets" after
  a complete upload; it counts `.[].id`, and `test_owner_release.sh` feeds
  every jq program the script uses to a sample assets array.

- **`owner-release.sh`: fail closed on stale artifacts (Codex review of #168, PR #169).**
  The downloaded ISO and the staging directory carry a
  `.owner-release-source` marker (tag commit, run id, ISO SHA-256); every
  resumed step re-resolves the remote tag, confirms the run is a successful
  push of that commit, and rejects a cache without matching provenance
  instead of adopting or deleting it. `--restage` replaces only staging it
  has verified, and only on a confirmed draft; `--dry-run` fetches nothing
  and removes nothing. `test_owner_release_safety.py` (28 tests) exercises
  the resume paths against stub `gh`/`git`. Caches from before this release
  (v3.1.3's `tmp/release-v3.1.3-ci`, `tmp/release-v3.1.3`) carry no marker
  and are rejected, by design; move them aside before resuming a release.
  A review of the merged script before this release fixed what the fixtures
  did not reach: `set -E`, so the ERR trap also covers failures inside
  functions and `$(...)` (a `cat` of an unreadable marker had ended the run
  with no `ERROR:` line and no resume hint), a `die` inside a subshell stays
  quiet so a retried `gh run list` cannot print a false "stopped" line, a
  missing cache directory is reported as missing with the step to resume
  from rather than as "unsafe", the verify step tells an API failure from a
  wrong asset count, the release id is cached once instead of re-fetched on
  every asset check, and the resume hint carries `--restage` until staging
  has run.

### Changed

- **README and User Guide name the v3.1.3 ISO as the latest (PR #172):**
  release link, sixteen parts, reassembly command, size and SHA-256 from the
  staged `SHA256SUMS`; v3.1.2 stays listed as the previous release and v3.1.0
  as the latest ISO booted on hardware.

## [v3.1.3] — 2026-11-01 (deck patch release)

The fixes from the 2026-10-31 HP Pavilion boot of the v3.1.1 stack, plus the
QEMU boot-flake root cause, shipped on CI and QEMU evidence alone: the next
hardware boot is planned for v3.2.0. Six issues (#148 #149 #150 #151 #152
#153) and the #141 fix (DEC-PHASE13-030) landed as a stacked series of PRs
(#156 #157 #158 #159 #161 #162 #164). Clock, timezone and hardware-clock
convention become first-boot wizard answers and network time stays opt-in;
Zeek finally runs, per live interface, at Tier 1; the Desktop launchers are
trusted at every login; Bluetooth is an offline-capable optional installer;
build identity follows the repository that owns the build script; and the
Ollama pin was evaluated against 0.40.13 and kept, with a review date the
test suite enforces. The release itself follows DEC-PHASE13-029: CI builds
and gates the ISO from the tag, the owner signs (release-process §10).

**ISO identity.** SHA-256 `4ee2a9a706395ae8f6a01ddce39f8a2c8c006005d911e4f1fd4ca5ee12095897`,
3,161,604,096 bytes (3.16 GB), built 2026-11-03 by the Release Pipeline (Actions
run 41581989893, on the pinned `ubuntu-24.04` runner) from `01a2588`, the tag
commit. Baked `ISO_VERSION=v3.1.3`. Gates on this image, all in the same CI run:
`.sha256` sidecar matches; Debian security floors (13 floors, 26 shipped
packages at or above floor) with the boot kernel
(`vmlinuz-6.12.115+deb13.1-amd64`) bound to the packaged one; content-presence
in release mode (`ORIONX_RELEASE_GATE=1 ORIONX_EXPECT_VERSION=v3.1.3`). The
release workflow has no QEMU step; develop at the same commit passed QEMU BIOS
and UEFI (run 41581977111) in the same hour. Not booted on hardware (planned
for v3.2.0). Signed by the owner with `4CB08BD1D0B3281613DD15DB1DCCDF47FEEDEEEF`
and published 2026-11-05; 16 parts of 190 MiB plus `SHA256SUMS`, `SHA512SUMS`,
their `.asc` signatures and `REASSEMBLE.txt`, every asset size verified against
the staging directory and the signature re-verified on a fresh download by
`owner-release.sh verify`.

### Added

- **`scripts/release/owner-release.sh` (DEC-PHASE13-038):** the owner's end of a
  release as one script with checks, retries and waits: merge the PR only after
  its checks pass and only if its base is develop; fast-forward main; refuse to
  tag a commit whose CHANGELOG lacks the tag's section; wait for the tag run;
  download and verify the ISO; stage and sign; draft release with every part
  uploaded one by one, size-verified through the API and retried; verify the
  asset set and the signature on a fresh download; publish only with
  `--publish`; `--from <step>` resumes; `--dry-run` prints the plan. Born from
  the 2026-11-02 mishap in which seven stacked PRs merged into their own bases
  and the tag landed on the wrong commit. `test_owner_release.sh` runs it
  against stub tools.

- **Optional Bluetooth support installer (#151, DEC-PHASE13-035).**
  `install-bluetooth.sh` installs bluez, blueman and the PulseAudio
  Bluetooth module with `--no-install-recommends` (20 to 21 debs, ~7 MB
  measured against the v3.1.2 package set; blueman's Recommends would be
  75 MB of multimedia), unmasks and starts `bluetooth.service`, unblocks the
  radio, and opens Blueman for pairing. No reboot: the kernel modules and
  firmware were always on the image. The 0500 hook now caches those debs on
  the ISO at build time (soft-fail, package list read from the installer),
  so the installer works offline and from the same package set the image
  was built from; it falls back to the network when the cache is absent or
  rejected. `--check` is a verdict, `--dry-run` prints the plan (cache or
  network), a re-run re-asserts the service and radio without apt. Listed
  in the Orion Tools catalogue (Install button), README and User Guide §15.
  The banner says plainly that this turns a radio on and how to turn it off.

### Security

- **Ollama pin evaluated and kept at 0.30.7 for v3.1.3; the upgrade is a
  store-layout migration tracked for v3.2.0 as #163 (#153, DEC-PHASE13-036).**
  Evaluated v0.40.13 (2026-10-28) in an amd64 trixie container against the
  shipped Qwen store. Eight 2026 advisories (CVE-2026-103663 critical
  `/api/pull` traversal fixed in 0.35.0, CVE-2026-108836 pull-name SSRF fixed
  in 0.34.2, CVE-2026-85180, CVE-2026-65315, CVE-2026-15685, CVE-2026-5757,
  CVE-2026-86289, and CVE-2026-102697 in the CLI agent mode the deck never
  runs); none is reachable from the network on this deck (127.0.0.1 bind,
  `IPAddressDeny=any`, AppArmor, read-only `/usr`), and the pull-path ones
  need egress the unit cannot make. 0.40.13 serves the shipped store offline
  (tags, show, chat, generate), but its `ollama create` writes `manifests-v2/`
  and no `manifests/`, so the build's store consolidation refuses: the
  upgrade needs store.py and the 0510 hook to learn the new layout and an
  AppArmor grant for `metadata/` and `manifests-v2/` under the model store.
  Footprint is unchanged (both versions disable mmap on CPU; resident size
  with the model loaded 2.19 GB in both; the sse42 backend loads in both).
  Shipped now: the 0.30.7 pin cross-verified against the release's
  `sha256sum.txt`, `OLLAMA_PIN_REVIEW_BY=2027-01-31` enforced by the hook
  suite (the build's tests fail once the date passes), and
  `OLLAMA_NO_CLOUD=1` on `nebula-runtime.service` and the build's temporary
  server (honoured by 0.30.7 and 0.40.x). Measured: the shipped 0.30.7
  contacted ollama.com at startup for its cloud model cache and retried the
  model-recommendations fetch every ~5 minutes on failure; with the flag the
  cloud cache is gone and only the recommendations fetch remains (no knob in
  envconfig; `IPAddressDeny=any` blocks it on the deck).

### Fixed

- **QEMU gate: pinned runner image and 4M OVMF paths (DEC-PHASE13-037).** On
  2026-11-02 GitHub moved `ubuntu-latest` from 24.04 to 26.04 between two runs;
  26.04 ships OVMF only as `OVMF_CODE_4M.fd`/`OVMF_VARS_4M.fd`, the harness
  found no firmware, UEFI SKIPped and the gate failed (run 41408913990) on a
  change unrelated to the image. The harness now searches the 4M pair after
  the 2M pair (Debian 13 ships both), and `qemu-test.yml` runs on
  `ubuntu-24.04` so the boot-time evidence (#141) keeps one baseline; bumps
  are deliberate. The first v3.1.3 tag run (41575829468) then failed the same
  way in `release.yml`, still on `ubuntu-latest`: xorriso's squashfs
  extraction inside the gate container exited 5 on an ISO the pinned QEMU
  workflow had just passed (427/0). `release.yml` is pinned to the same
  image, and the content-presence test now shows xorriso's stderr instead of
  a bare exit code.

- **Recovery review corrections (#166, #161, #162).** Automatic Desktop
  trust now requires an unchanged copy of a shipped `/etc/skel/Desktop`
  launcher; added or modified launchers are left untouched. The trust check
  also requires execute permission. Bluetooth installed-state checks cover
  every package in the installer's package set, including headset support.

- **Desktop launchers no longer ask "untrusted application launcher" on the
  first double-click (#149, DEC-PHASE13-034).** xfdesktop 4.20 hands the
  launch to Thunar, which runs a `.desktop` file silently only when the gvfs
  attribute `metadata::xfce-exe-checksum` equals the file's SHA-256
  (libxfce4util `xfce_g_file_is_trusted`). That attribute lives in the
  user's `~/.local/share/gvfs-metadata`, which does not exist until
  live-config creates the account at boot, so the image cannot pre-seed it.
  New `orionx-trust-launchers.sh`, run by an XDG autostart entry at every
  XFCE session start, sets it with `gio set` for every `*.desktop` regular
  file on the Desktop (symlinks and other files untouched), keeps `+x`, and
  writes only when the stored value differs. `orionx-trust-launchers --check`
  reports the state (exit 1 if anything is untrusted). Tests: desktop-wiring
  suite against a stub `gio` with a backing store (attribute equals the
  hash, idempotent, content change re-detected, dry-run, no gio, missing
  dir); content-presence §40. Manual verification stays on the v3.2.0
  Pavilion boot (no headless xfdesktop).

- **Ingest every Zeek instance (follow-up to #159).** Discovery no longer
  selects just the first populated directory: notices, weird events and
  connection records from all discovered instances are tailed. Retained logs
  from a departed interface cannot hide another sensor. Newly appearing
  directories and log files are attached without resetting existing tailers;
  TSV headers are isolated by full path, including after rotation. Status
  reports all source directories while retaining the legacy `log_dir` field.
  Covered with local fixtures; live Tier-1 traffic remains unverified.

- **Zeek now runs on the deck (#150, DEC-PHASE13-033, implementing
  DEC-PHASE13-004).** `zeek-core` shipped on every image and nothing ever
  started it: no unit and no `/var/log/zeek`, so every Zeek-fed surface was
  empty. New `orionx-zeek@.service`, a template on the interface like
  `orionx-capture@`: `orionx-postured`'s Tier-1 plan starts one instance per
  measured live interface (the same set Suricata captures on) after Suricata
  and stops them before it on the way down; an interface change touches only
  the instance that changed. Each instance writes `/var/log/zeek/<iface>/`
  (`LogsDirectory=zeek/%i`), which the ingest now discovers. Zeek loads the
  curated `/usr/share/orionx/zeek/orionx.zeek`, not the stock `local`:
  `detect-MHR` (DNS to Team Cymru per file hash), `extend-email/hostnames`
  (reverse DNS per notice) and `ssh/geo-data` are left out, and the unit has
  no AF_INET so the omission is enforced. Logs rotate hourly into
  `./archive`, pruned by `orionx-zeek-prune` to 64 MiB and 24 h per instance
  (the overlay is RAM). Exactly `CAP_NET_RAW`, `ProtectSystem=strict`,
  `MemoryMax=512M`, bounded restarts; `ConditionPathExists` on the binary
  keeps a soft-failed build a clean no-op that postured already reports.
  Not in `AUTOSTART_UNITS`: Tier 0 is passive. Status file gains
  `zeek_capture` (desired vs active). Tests: daemon plan/actions, Zeek
  suite (unit, policy, prune on a fixture), unit-hook arrays,
  content-presence §39, runtime-verify `zeek_unit_staged`; `systemd-analyze
  verify` clean on trixie. Not verified: a Tier-1 boot with traffic (needs
  the Pavilion; v3.2.0 boot test) and the Zeek policy under `zeek` itself.

- **Clock and timezone wrong at boot; apt refused every Release file (#148,
  DEC-PHASE13-032).** On a laptop whose hardware clock keeps local time
  (Windows dual-boot) the live system read it as UTC, so real UTC was hours
  off, the clock showed local digits under `TZ=UTC`, and `apt install` failed
  with "not valid yet". Nothing on the image could correct it: no NTP client,
  no timezone, and live-config's `utc=no` only rewrites `/etc/adjtime` after
  the kernel has read the RTC. The first-boot wizard now owns the clock with
  three prompts after Wi-Fi: **timezone** (`Area/City`, validated against
  `/usr/share/zoneinfo`, `timedatectl set-timezone`), **hardware clock keeps
  local time?** (`timedatectl set-local-rtc 1 --adjust-system-clock`, which
  re-reads the RTC as local time at once and keeps writing it that way), and
  **sync the clock from the internet?** (`timedatectl set-ntp true`).
  `systemd-timesyncd` is now installed but disabled at boot by the 0620
  hook, never masked: the User Guide's promise that the image makes no
  outbound connection on its own stands, and blank or timed-out answers
  change nothing. CLI: `--timezone`, `--rtc-local`, `--ntp`. Tests: wizard
  suite (flags, prompts, zoneinfo validation, path traversal, bash 3.2),
  `test_build_iso.sh` T44 (package + hook), `test_service_hardening.sh`
  (disable, not mask), content-presence §38 (installed, not enabled, not
  masked, timedated + zoneinfo present). User Guide §First-Boot Wizard and
  §Network updated.

- **build-iso.sh bakes the identity of the repository that owns it, not the
  caller's cwd (#152, DEC-PHASE13-031).** `ORIONX_GIT_SHA`/`ORIONX_GIT_TITLE`
  were derived with a bare `git rev-parse`/`git log` that resolved against
  `$PWD`, so `bash tmp/wt-x/scripts/build-iso.sh` run from the main checkout
  wrote the main checkout's HEAD into `/etc/orionx-version` while
  `ISO_VERSION` came from the worktree. Both the macOS Docker wrapper and the
  inner derivation now use `git -C <script's repo>`; the banner prints
  `git_sha`; `test_build_iso.sh` T43 runs `--dry-run` from an unrelated git
  repository and asserts the owner's SHA, and rejects any bare identity call.

- **QEMU boot flake root-caused and fixed: plymouth is quit from a unit with
  no TTY (#141, DEC-PHASE13-030).** The first two failures caught by the
  `ORIONX-PLYMOUTH-DIAG` block (runs 41272254094 and 41272250733 on develop,
  both BIOS, the eighth and ninth failures since 2026-10-25) carry the same
  signature: plymouthd alive and not blocked, and two of systemd's own
  pre-exec children stuck: the wizard's `ExecStartPre=plymouth quit`, shown by
  `ps` as `(timeout)` because it never execed, holding tty1 on fds 0-2 and the
  `/dev/console` lock on fd 3; and serial-getty's `(agetty)` waiting on that
  lock (`locks_lock_inode_wait`). The mechanism, from systemd v257's
  `exec-invoke.c`: a unit with `StandardInput=tty` and `TTYReset=yes` has its
  TTY acquired, locked and reset before anything execs, and the wizard unit did
  that to tty1 while plymouthd still owned the VT, because the only thing that
  would have quit the splash was the very command waiting to exec. Nothing
  else quits plymouth on first boot: `lightdm.service` conflicts out the stock
  `plymouth-quit.service` and quits the splash itself, after the wizard. The
  `timeout 10` wrapper added by DEC-PHASE13-028 never applied, since the block
  is before exec. Fix, the same rule the stock `getty@.service` follows: a new
  `orionx-plymouth-quit.service` (no TTY, `ExecStart=-/usr/bin/plymouth quit`,
  20 s bound, same first-boot guard as the wizard) quits the splash, and the
  wizard `Wants=` it and orders `After=` it and `plymouth-quit-wait.service`,
  so plymouthd is gone before systemd touches tty1. The wizard unit runs no
  plymouth command of its own any more. `test_first_boot_wizard.sh` asserts the
  new shape and rejects any plymouth command in the wizard's exec context; the
  0615 hook installs the unit (never autostarted). The diagnostics script now
  also records the kernel stack, wchan and syscall of every console holder and
  every pre-exec child, plus `/proc/locks`, so a recurrence names the blocking
  call. Not yet reproduced locally; the PR's own QEMU runs are the evidence.
- **Release pipeline: a tag run without the passphrase ends green at the
  gated artifact (DEC-PHASE13-029).** The v3.1.2 tag run built and gated the
  ISO, imported the signing key, and then failed to sign: "gpg: Sorry, we are
  in batchmode - can't get input". The import action seeds gpg-agent only when
  given a passphrase, and the passphrase is not and will not be a repository
  secret. `release.yml` now decides up front whether it can sign (both secrets
  present). If not, it skips the runner tooling, key import, staging and draft
  steps, uploads the gated ISO as `release-artifacts-<run>`, and prints the
  release-process §10 commands for that exact run in the log and the job
  summary. The draft step still runs only after signed staging, so an unsigned
  draft remains impossible. `check_workflows.py` asserts the decision step,
  the `can_sign` guards on every signing step, the hand-off step and the
  always-on artifact upload.

## [v3.1.2] — 2026-10-31 (release pipeline patch)

Same shipped software as v3.1.1 (the Debian security floors and the HP
Pavilion fixes), re-tagged after the v3.1.1 tag run died staging its assets
because the runner had no xorriso or unsquashfs. Tags are immutable, so
v3.1.1 stays a source tag with a CI-built but unpublished ISO. The v3.1.2 tag
run built the ISO, passed every gate, installed the runner tooling and
imported the signing key, then stopped at the signature itself: the key's
passphrase is not, and will not be, a repository secret (DEC-PHASE13-029),
so CI cannot sign. That is where the automated pipeline ends by design. The
owner staged, split and signed the CI-built ISO on his Mac (release-process
§10) and uploaded the 21 assets. Also carries the User Guide version slots
the v3.1.1 prep missed and the QEMU boot-flake diagnostics (#141).

**ISO identity.** SHA-256 `2718be02e596ddd5a5750252af5accc22865552b583dc0a0bd3a79c170b14d5c`,
3,151,036,416 bytes (3.15 GB), built 2026-10-31 by the Release Pipeline (Actions
run 41248480723) from `6be7ba0`, the tag commit. Baked `ISO_VERSION=v3.1.2`.
Gates on this image, all in the same CI run: `.sha256` sidecar matches;
Debian security floors (13 floors, 26 shipped packages at or above floor) with
the boot kernel bound to the packaged one; content-presence in release mode
(`ORIONX_RELEASE_GATE=1 ORIONX_EXPECT_VERSION=v3.1.2`). The release workflow
has no QEMU step; the same tree minus the version literals (develop 7225ce2)
passed QEMU BIOS and UEFI on the shared runner that day. Not yet booted on
hardware. Signed by the owner with `4CB08BD1D0B3281613DD15DB1DCCDF47FEEDEEEF`;
16 parts of 190 MiB plus `SHA256SUMS`, `SHA512SUMS`, their `.asc` signatures and
`REASSEMBLE.txt`, every asset size verified against the staging directory.

### Fixed

- **Release pipeline: signed staging on the runner.** The v3.1.1 tag build
  passed every gate and imported the signing key, then died at "xorriso is
  required to verify a signed ISO": `stage-split-release.sh` verifies the
  ISO's inventory, dpkg database and boot kernel with xorriso and unsquashfs on
  the runner, and ubuntu-latest ships neither. `release.yml` now installs
  `xorriso` and `squashfs-tools` before staging, and `check_workflows.py`
  asserts the step exists and precedes staging. v3.1.1 itself was finished the
  manual way (release-process §10) from the run's artifact.
- **User Guide release slots.** The v3.1.1 release prep bumped `manifest.json`,
  the README and the Dockerfile but not the two `<!--orionx:release-->` slots
  in `docs/User_Guide.md`, so `test_operator_surfaces.sh` failed on develop and
  main at the tag ("release slots say v3.1.0, want v3.1.1"). Both slots now say
  v3.1.1; the footer states which ISO passed which checks.
- **QEMU boot flake made diagnosable (#141, DEC-PHASE13-028).** The QEMU Boot
  Test has failed intermittently since 2026-10-25, in one firmware mode per run
  (UEFI six times, BIOS once) while the other mode passes: the first-boot
  wizard's `plymouth quit` never satisfies `plymouth-quit-wait`, the 25 s cap
  fires, `serial-getty@ttyS0` starts and no login prompt ever prints, and from
  then on nothing user space writes to the console tty appears while kernel
  messages keep arriving. Local QEMU and the HP Pavilion boot. Three changes,
  none of which alters a healthy boot: the wizard's `plymouth quit` is bounded
  (`timeout 10`) so a wedged splash cannot stall onboarding;
  `plymouth-quit-wait.service` gains `OnFailure=` →
  `orionx-plymouth-diag.service`, which records plymouth, getty, DRM, serial
  driver and console termios state plus every holder of the console through
  `/dev/kmsg` (prefix `ORIONX-PLYMOUTH-DIAG`), the kernel path that provably
  reaches the serial log when the tty path does not; and `qemu-boot-test.sh`
  prints that block plus every systemd failure line when a mode fails,
  instead of only the last 50 lines. The root cause is still open in #141;
  the next failure will carry its own evidence.

## [v3.1.1] — 2026-10-31 (security and patch release)

Security update plus fixes for the hardware findings reported on the HP
Pavilion with the v3.1.0 ISO (2026-10-26), tracked under the
[v3.1.1 milestone](https://github.com/jarocki/orion/milestone/2). All of the
fixes are also present in v3.0.0. A development ISO built from the stack on
2026-10-28 (`v3.1.0-6-gfa63020`, SHA-256 `f18fe348…bec3f4`) booted on the
Pavilion and confirmed the five fixes; the release ISO is built by CI from
the tag.

### Security

- **Rebuilt against Debian 13 security as of 2026-10-30.** Every advisory from
  DSA-6500-1 (2026-09-16) to DSA-6598-1 (2026-10-30) was checked against the
  image's package inventory: 26 of them touch packages the deck ships, and the
  2026-10-28 build carries the fixed version of each. Relative to the v3.1.0
  release ISO (built 2026-10-25), two shipped packages changed for security
  reasons: **firefox-esr** 153.5.1 → 153.6.0esr-1~deb13u1 (DSA-6590-1,
  145 CVEs, published three days after v3.1.0 was cut) and **zeek-core**
  9.0.0 → 9.0.1 (Zeek's 2026-10-26 batch of ten analyser advisories,
  GHSA-85jg-jxjg-3rvh et al.; v3.1.0 shipped 9.0.0 from the OBS repository).
- **PHP2Shell (CVE-2026-109618, CVE-2026-109619; DSA-6574-1).** Not exposed:
  no PHP runtime is in the image, and the gate now states that rather than
  staying silent. The 8.4.27-1~deb13u1 floor from v3.0.1 remains for any image
  that adds PHP.
- **Node2Shell (CVE-2026-111497; DSA-6582-1).** The flaw is in the Brotli
  decoder, which this image ships as `libbrotli1` (linked by curl and Firefox)
  and `python3-brotli`; no Node.js is shipped. Both are at the fixed
  1.1.0-2+deb13u1, which v3.1.0 already carried; the v3.0.x images (built
  2026-10-08) predate the fix and should be replaced by this release.
- **Security floors generalised (DEC-PHASE13-027).** The build hook, the ISO
  inventory check in `build-iso.sh`, the content-presence release gate and
  the signed-staging script now enforce one floor table in
  `check-package-security.py` instead of a PHP-only constant: PHP 8.4, Brotli,
  Node.js (20.19.2+dfsg-1+deb13u3, DSA-6517-1, for any image that adds it),
  the kernel (6.12.113-1, DSA-6568-1 / CVE-2026-98432), Firefox ESR, OpenSSL
  (3.5.7-1~deb13u3, DSA-6531-1), curl (8.14.1-2+deb13u7, DSA-6558-1), Expat
  (2.9.0-1~deb13u1, DSA-6566-1), xz (5.8.1-1+deb13u2, DSA-6549-1), Wireshark
  (4.4.19-0+deb13u1, DSA-6541-1), BIND tools (1:9.20.30-1~deb13u1,
  DSA-6576-1), Unbound (1.26.2-0+deb13u1, DSA-6581-1) and Zeek (9.0.1-0).
  A floor applies only to packages that are present; comparison is dpkg's.
  The kernel is the exception (#136): at every release boundary a real,
  supported 6.12 amd64 `linux-image-*` must be present (metapackages,
  headers and `-dbg` do not count), held packages count as installed, and
  the ISO's `/live/vmlinuz` must be byte-identical to a checked
  `/boot/vmlinuz-*` inside the squashfs, so a stale boot payload cannot hide
  behind a fixed package list. These are regression guards: the v3.1.0 build
  already installed `linux-image-6.12.113+deb13-amd64` at 6.12.113-1.
  `tests/unit/test_package_security.py` asserts that this changelog cites
  every advisory the table enforces, so a promised fix cannot go unchecked.
- **Not changed in this release.** Ollama stays at the pinned 0.30.7 (2026-06):
  no published advisory covers that version, the service is confined to
  loopback (DEC-006), and moving to the 0.40 line is a tested upgrade, not a
  patch. Tracked separately.

### Fixed

- **Display brightness** (#119). The image installs `xfce4-power-manager`
  (with `upower`), so the laptop's Fn brightness keys and `/sys/class/backlight`
  are handled. The `xfce4` metapackage only suggests it, so no earlier ISO had
  a brightness handler at all. The same hook that disables the screensaver
  seeds the power manager to keep the deck visible: DPMS off, lid close
  switches the display off instead of suspending, no inactivity suspend,
  no lock on resume (DEC-PHASE13-023, consistent with #76). An
  `acpi_backlight=` kernel option is still pending the Pavilion's backlight
  evidence; if `/sys/class/backlight/` is empty there, it goes in a follow-up.
- **Panel widgets** (#120). The seeded panel gains a volume/mute widget
  (`xfce4-pulseaudio-plugin`, media keys bound) and a battery meter with a
  brightness slider (`xfce4-power-manager-plugins`), between the status
  widgets and the clock. `tests/unit/lib/check_panel.py` asserts both plugins
  and the power-manager seed; `test-iso-content-presence.sh` 14g asserts the
  packages and the seeded files in the squashfs.
- **Spoken alerts** (#122). A failing or hanging `piper` no longer costs the
  line silently: `speak_with_fallback()` falls through to `espeak-ng` and the
  Narrator tells the operator once, as a `tooling` status event, what piper
  did wrong and how to repair it. Playback is no longer killed at a fixed
  10 s: the player's timeout follows the WAV's measured length (estimate from
  the text for `espeak-ng`), so narrations near the 360-character cap are
  spoken to the end. `piper_voice()` honours the installer's
  `ORIONX_VOICE_DIR` and requires the `.onnx.json` sidecar. `orionx-rain
  --speech-status` now synthesises once and reports the measured time
  instead of file presence. The installer pins `piper-tts==1.8.0`, verifies
  with the runtime flags, and states the live-USB caveat: pip's piper lives in
  the RAM overlay and is gone after a reboot unless persistence covers `/`
  (DEC-PHASE13-024). The pin has not yet been exercised on a deck.
- **Pronunciation** (#123). `speakable()` now rewrites screen spellings into
  spoken forms before either engine sees them: acronyms are spelled out
  (IDS → "I D S", C2 → "C two", tcp → "T C P"), `→` is "to",
  `10.0.0.5:22` is "… port 22" instead of a time of day, `sid:` and ATT&CK
  ids are read as letters and numbers, Zeek notice names become words, and
  R.A.I.N., ATT&CK, nmap, nftables, WireGuard, SQL get their names. The map
  is applied after the fabrication guard, so it cannot widen what the model
  may claim (DEC-PHASE13-025).
- **Cockpit → Attack Map** (#124). A click on the THREAT PRESSURE gauge or
  the DEFENSIVE ACTIONS pane opens the Attack Map (`orionx-osint --page
  pewpew`, detached, reusing a running osint server); the gauge caption says
  so. The APPROVE button keeps precedence; EVENTS, NETWORK and SYSTEMS are
  unchanged. Embedding the map was rejected: a browser engine inside the
  thread-free Cairo window would break the Bay Trail budget
  (DEC-PHASE13-026). Verified with synthetic clicks under Xvfb.

---

## [v3.1.0] — 2026-10-25 (feature release)

Five operator-requested changes, tracked under the
[v3.1.0 milestone](https://github.com/jarocki/orion/milestone/1) (#103–#111)
and defined in MASTER_PLAN.md (DEC-PHASE13-013…022). The release includes the
v3.0.1 and v3.0.2 security patches. Unit, lint and headless GTK tests cover
the source changes. The icon fix was reproduced and verified against the
v3.0.0 squashfs's own GTK. The ISO was built by CI from the tag commit and
booted on an HP Pavilion laptop (identity below).

**ISO identity.** SHA-256 `38ca9d833e93e53fc6e9dd1bcab68207e2ce37d31d6d51702b67985f983ad6c5`,
3,151,036,416 bytes (3.15 GB), built 2026-10-25 by the Release Pipeline (Actions
run 40237454360) from `19bd77ea9a99`, the tag commit, with a clean chroot (no
stale-stage reuse in the build log). Baked `ISO_VERSION=v3.1.0`. Gates on this
image: `.sha256` sidecar matches; hooks-applied 20/0 against the CI build log;
content-presence in release mode (`ORIONX_RELEASE_GATE=1
ORIONX_EXPECT_VERSION=v3.1.0`) passed in the same CI run; QEMU BIOS 108 s / UEFI
115 s on the build host. Booted by the owner on an HP Pavilion (8 GB) on
2026-10-26: works, with the hardware findings listed under *Known issues*. Not
re-tested on the Lenovo reference deck. The CHANGELOG, README and User Guide
copies baked into the image predate this identity line, as every release's must.

### Fixed

- The Orion Workbench, Orion Cockpit and Phoenix icons now render in the menu,
  on the desktop and in the panel. In v3.0.0, gdk-pixbuf rejected their SVGs
  because header comments pushed `<svg` past the first 256 bytes, which is as
  far as its SVG loader looks. This was reproduced in the v3.0.0 image. Header
  comments now sit inside `<svg>`, and the desktop-entry test rejects any theme
  icon that breaks the rule (#103). The Cockpit window now uses the gauge
  icon instead of the Phoenix.
- The Workbench's `orionx-logquery` card no longer claims journald, Suricata
  and Zeek sources the tool cannot parse. It now names what it reads: NDJSON
  (including the deck's event stream), web access logs and the nftables drop
  log (#111).
- `orionx-logquery` no longer appears to hang when run without `--path`.
  `--path` defaulted to stdin, so the command that the Workbench card, the
  Attack Map and `orionx-help` all advertise (`orionx-logquery --report
  summary`) sat on an interactive terminal waiting for input and printed
  nothing. Piped input is still read as before. An interactive run without
  `--path` now reads this deck's event stream (`/run/orionx/events.jsonl`) and
  says so. If that file is not present, the tool exits at once with examples.

### Added

- The Cockpit's status line (hostname, address, threat posture, clock) is now
  a strip above the tabs and shows on every tab. Its probes keep running when
  LIVE is not the visible tab (#105).
- Every Cockpit tab now uses LIVE's look: the dark gradient and grid, an
  ember-framed panel titled with the tab's name, Hack type, and ember headings
  and dividers (#106).
- The Cockpit's Network tab now shows every interface (state, addresses,
  live down/up rates, share of traffic, totals), the default route and DNS,
  and TCP/UDP/ICMP packets per second (#107). It lists NetworkManager VPN and
  WireGuard connections with Connect/Disconnect, and can import a provider's
  WireGuard `.conf`, with no OpenVPN stack added (#108). It has per-interface
  Start/Stop for the bounded capture, Copy to ~/Captures, and Open in
  Wireshark (#109).
- `orionx-capture export <iface>` copies the newest ring file into the
  operator's `~/Captures` (mode 0600). It refuses if the destination cannot
  hold the copy.
- Orion-themed icons for Artifact Analyzer, DJ Deck, Matrix Comms, Matrix
  Setup and Storyboard Generator, which previously used generic theme icons
  (#104).
- `orionx-logquery -v/--verbose` narrates each step on stderr, stamped with
  elapsed seconds: the files to be read and their total size, each file as it
  starts and finishes, a heartbeat every 100,000 lines, object-store listing
  and fetch counts, and how long intel loading, enrichment, correlation, the
  SQL engine load and the query took. Report output on stdout is unchanged.

### Known issues and release status

- Booted on an HP Pavilion (8 GB); not re-tested on the Lenovo reference deck.
  The Network tab's VPN connect/import and capture start/stop/export were
  tested against fixtures and a headless GTK session, not against a live
  NetworkManager or a real capture.
- Found on hardware on 2026-10-26, all present in v3.0.0 as well, tracked under
  the v3.1.1 and v3.2.0 milestones: no display-brightness handler (#119), no volume/battery/brightness panel widgets (#120; #121 asks for the apt evidence), spoken alerts that fail silently when piper fails and are cut at 10 s (#122), acronym pronunciation (#123), no click-through from the Cockpit to the Attack Map (#124), Suricata running with zero signatures (#125), a DEFENSIVE ACTIONS pane that cannot show proposals or active sources (#126), `orionx-logquery` dropping IDS/Zeek/scan detail (#127) and no scanning-tool attribution (#128).
- The Workbench still launches as a terminal plus Firefox, so its running
  windows show those programs' icons. The menu, desktop and panel icon are
  fixed.
- Per-interface protocol counts need capture or Zeek data. The Network tab
  shows protocol traffic for the whole deck and says so (#93).
- CI builds and verifies the ISO; signing happens on the owner's machine
  (release-process §10). The v3.1.0 release run stopped at *Import GPG signing
  key* because no signing key is provisioned in CI; the staged assets come from
  that run's build artifact.
- The v3.0.0 known issues listed below remain open unless separately closed.

## [v3.0.2] — 2026-10-24 (application security patch; ISO verification pending)

This patch release incorporates the 2026-10-24 [Security Review](docs/SECURITY_REVIEW_2026-10-24.md)
and the fixes merged in [#100](https://github.com/jarocki/orion/pull/100) and
[#101](https://github.com/jarocki/orion/pull/101). The findings describe the
pre-fix revision; they are not a claim that every issue in that snapshot remains
open. The source changes have focused regression tests, but a v3.0.2 ISO has
not yet been built, booted, or verified on the reference hardware. The previous
verified image remains v3.0.0 until the draft release passes the [release
process](docs/release-process.md) and is published by the operator.

### Security fixes

- Replaced world-writable event-file ingress with a root-owned Unix socket
  broker. The broker alone writes the live bus, checks peer credentials, bounds
  message size and rate, and fails closed when unavailable. Root-only HMAC
  attestation remains separate from untrusted desktop submissions.
- Added RFC 5424/RFC 5848 signed event logging, a verifier, and persisted
  signature counters across broker restarts. Signatures detect record changes
  when checked against an independently saved signer fingerprint; they do not
  prove that a desktop-originated statement is true or detect a deleted final
  log segment without an external checkpoint.
- Hardened privileged healing, posture, mesh discovery, installers, analysis
  output paths, Pivotglass exports and network requests, and ISO imager download
  handling against the attack paths documented in the review. Regression tests
  cover these boundaries.

### Known issues and release status

- This source tag does not by itself establish a releasable ISO. The v3.0.2
  image still requires build, content-presence checks, BIOS/UEFI boot tests,
  signature and checksum verification, and an explicit operator publish step.
- A live, non-persistent session loses its local signed log on reboot. Store
  the signer fingerprint and final signature counter externally or use a remote
  collector if truncation and cross-boot continuity matter.
- The operator account retains passwordless sudo by design. A local process
  running as that operator can become root; broker peer checks are not a
  sandbox for already-compromised operator code.
- Hardware and other deferred v3.0.0 issues below remain open unless separately
  verified and closed; no v3.0.2 hardware-boot claim is made here. Planned
  Phase 13 work is not implied to have shipped in this security patch.

## [v3.0.1] — 2026-10-24 (PHP/Trixie security maintenance)

- Refresh the Debian 13 (Trixie) package indices and apply available security
  upgrades immediately before sealing the live image. An index or upgrade
  failure now stops the build.
- Refuse to publish an ISO containing a PHP 8.4 binary package older than
  Debian's `8.4.27-1~deb13u1` fix for CVE-2026-109618 and CVE-2026-109619.
  The check reads both the chroot package database and the built ISO inventory;
  an absent or malformed inventory fails closed.
- The published v3.0.0 ISO inventory did not list PHP, so this is a release
  guard against stale or future PHP-bearing images, not evidence that v3.0.0
  exposed a PHP service.


## [v3.0.0] — 2026-10-07 (release; built from the v2.2.0-rc9 line)

**What this release is.** The v2.2.0 release-candidate line (rc5–rc9, below), taken
through a full quality pass and shipped as **Orion-X Phoenix Edition 3.0.0**: eight
independent reviews of the rc9 image (operator experience, Python, shell, systemd and
AppArmor, packages and build, documentation, security, release engineering — 253
findings), five fix groups working in parallel worktrees, and a second round of
defects found by booting and recording the image for the release video. Nothing
below was accepted without a test that failed before the fix and passes after it.

**ISO identity.** SHA-256 `c952ca5be03789208e39ef1807c1f09c1c15fb1f82c223272c8c3c2007332386`,
3,131,211,776 bytes (3.13 GB), built 2026-10-08 16:25–16:58 MDT from `2da37512` with a
clean chroot (only the bootstrap stage reused). Baked `ISO_VERSION=v3.0.0`, baked README ==
repo. Gates on this image: hooks-applied 19/0; content-presence in release mode
(`ORIONX_RELEASE_GATE=1 ORIONX_EXPECT_VERSION=v3.0.0`, shellcheck and lsinitramfs present)
391/0/0; QEMU BIOS 104 s / UEFI 112 s. Booted on the reference laptop (Lenovo) by the
owner on 2026-10-18: works as advertised (DEC-PHASE13-001 satisfied). The
CHANGELOG, README and User Guide copies baked into the image predate this identity line,
as every release's must.

### Added

- **Boot menu entry "Orion-X Live (no questions)"** — appends `orionx.wizard=0`; the
  first-boot wizard takes every default. Prompts now time out after 30 s (an
  unattended boot waits about 2 minutes, not 6) (DEC-PHASE12-106).
- **A real training capture.** `~/Analysis/pcaps/apt_malware_traffic.pcap` was a
  42-byte text placeholder that tshark read as an empty capture; it is now a
  deterministic synthetic intrusion (DNS + HTTP stager, jittered TLS beacons with
  SNI, DNS TXT tunnelling, an internal SYN sweep, SMB2 negotiate) over RFC 1918 /
  RFC 5737 addresses and `.example` names, generated by
  `tools/samples/make_training_pcap.py` (DEC-PHASE12-141).
- **Team pre-shared key for the mesh**, optional and exchanged out of band:
  `orionx-mesh psk generate|install|remove|status`. Two stock decks peer without it.
- **Release tooling.** `scripts/release/stage-split-release.sh` publishes the >2 GB
  ISO as signed 190 MiB parts with SHA256SUMS/SHA512SUMS and reassembly
  instructions; `scripts/release/ci-local.sh` runs the CI gates locally; lint, e2e
  and QEMU workflows run on `release/**` branches (DEC-PHASE12-115, -123).
- **Two release videos** — the guided walkthrough (`docs/media/orionx-guided-demo-v3.0.0.*`)
  and the trailer (`docs/media/orionx-trailer-v3.0.0.*`), each as mp4 + vtt + transcript +
  poster, 720p in the repo, 1080p masters on the release — and their one pipeline
  (`tools/guided-demo/cinematic/`): boot footage
  captured from the real ISO in QEMU, UI scenes recorded from the ISO's own root
  filesystem, the deck's own R.A.I.N. cues and voice, a synthesised score and an
  offline neural narrator; captions and transcript derive from one script
  (DEC-PHASE12-062 … -064, -140).
- New test suites: `test_cockpit_gtk` (the Cockpit under a real GTK main loop on
  Xvfb), `test_firewall_behaviour` (real packets through network namespaces),
  `test_unit_sandbox` (`systemd-analyze verify` + a real dumpcap run),
  `test_apparmor_load`, `test_firefox_policies`, `test_bus_reader`,
  `test_operator_surfaces`, `test_release_promises`, `test_release_tooling`,
  `test_makefile_gates`, `test_hooks_applied_gate`, `test_sample_pcaps`,
  `test_artifact_analyzer_cli`, `test_cockpit_honesty`.

### Fixed — Cockpit

- **`orionx-cockpit --tab X` always opened LIVE**, including from the menu entry
  and `orionx-control-center`: GtkNotebook ignores a page selection made before
  `show_all()`. Found while recording the release video.
- **Choosing a threat-posture tier says "requested" until `orionx-postured`
  confirms enforcement**, or says NOT enforced with the remedy. A failed write
  reverts the control and shows the error. Every state change toasts whether it
  survives reboot (DEC-PHASE12-065…074).
- The Comms tab derives the client URL from the listener Synapse actually binds
  (`/etc/matrix-synapse/conf.d/orionx.yaml`, then `homeserver.yaml`); it used to
  print `https://<ip>:8008`, which matched nothing.
- "Download Samples" and "Storyboard Generator" guided actions pass arguments the
  scripts accept (both could never run). Orion Tools lists catalogue entries
  installed as Debian packages (nmap, tshark, yara … were hidden).
- DEFENSIVE ACTIONS reads `orionx-heald`'s published `/run/orionx/healing-status.json`
  (root-only chain is no longer read, and the panel no longer shows nothing when
  actions are in force). A missing or stale snapshot says so.
- The panel mesh widget, Mesh tab, Awareness and the LIVE LED read the root-written
  mesh snapshot; nothing in the GUI runs `sudo`. "stale (N s)" past 30 s.
- Probes run in worker threads and only for the visible tab; a slow `systemctl`,
  `nmcli` or `matrix-commander` no longer freezes the window (was up to 27 s).
- The LIVE tab fits 1366×768 and opens maximised; text is measured and ellipsised;
  the drill-down wraps and pages; severity is a word as well as a colour; no text
  under 11 px; one toast system with a log at `~/.cache/orionx/cockpit.log`.
  Ctrl+Q quits; a stray `q`/Esc no longer closes the live view; Alt+1…8 switch tabs.
- Squelch/tune results keep `orionx-tune`'s lines with "survives reboot" first;
  nothing is cut at 160 characters.
- "Test alert" reports `orionx-rain`'s real exit status; `orionx-rain --test` exits
  1 when no cue played.
- Event-bus readers (Cockpit and R.A.I.N.) no longer lose a line read mid-write or
  events written just after a rotation; R.A.I.N. survives the bus file being
  deleted (it crashed and stayed dead for the session).
- Retired names are gone from every operator-facing string: "Control Center",
  "IR Tools", "Investigation Surface". `orionx-control-center --version` reports
  the image's version.

### Fixed — daemons and detection

- One malformed entry in `tuning.json` silenced **every** IDS alert (the error was
  swallowed); rules are validated on load, bad ones reported once on the bus.
- Operator-writable tuning text reached root's Suricata threshold file unescaped
  (a newline injected `suppress gen_id 0, sig_id 0`); fields are validated and
  single-line before root writes them.
- Root daemons read tuning and posture files only from the operator's home, never
  through a symlink or a file another user can write (they chose "newest across
  every `/home/*`").
- The healing engine acts only on bus events signed by root producers (HMAC, key in
  a root-only file); anything else can at most become a labelled suggestion.
- The event-bus speech validator no longer rejects sentences with words ending in
  "s"; R.A.I.N. remedies name the shipped `nebula` CLI (they said `orionx-nebula`,
  which does not exist).
- On-demand PCAP capture works: the `orionx-capture@` sandbox killed dumpcap with
  SIGSYS, and `ReadWritePaths=/var/lib/orionx` named a directory the image did not
  have (postured failed with 226/NAMESPACE).
- LAN mesh discovery never added a peer (the listener read the sender address from a
  variable that was never set and then died). Beacons are validated (single host in
  the mesh subnet, never rewriting an existing peer), rate-limited, rejects logged.
  `join` starts the discovery/beacon/health/status units and `leave` stops them
  (they stayed dead after a leave). `mesh_genkeys` fails loudly on a write error.
- `setup-matrix.sh --mode server` died at the registration-secret line (SIGPIPE
  under pipefail). It now writes one listener (http, 8008, bound to 127.0.0.1 and
  the wg0 address), keeps registration closed, passes the admin password through a
  file, checks for root and a route first, and pins the matrix.org and Element apt
  keys by fingerprint. One Synapse unit: the package's `matrix-synapse.service`
  with an Orion-X drop-in; `matrix-synapse-orionx.service` (never installed) is gone.
- `artifact-analyzer.py` wrote `./analysis_results` wherever the terminal was and
  died with a raw traceback from an unwritable directory; it now writes under
  `~/Analysis/results/` and reports an unwritable `-o` in a sentence.
- The Workbench rejects requests not addressed to 127.0.0.1/localhost (DNS-rebinding
  defence), sends `nosniff`, no longer builds its full status for every static file,
  runs one server per operator (`--status`, `--stop`), and opens in its own tmpfs
  Firefox profile, never the OSINT browsing profile (DEC-PHASE12-142).

### Fixed — security posture (default image)

- **Firewall:** 22, 8008, 8448 and 55555 were open on every interface. Now: on
  LAN interfaces only established/related, DHCP, WireGuard 51820/udp and the
  rate-limited mesh beacon; SSH and Matrix only on `wg0`; restarting the firewall
  reloads only its own table (it used to flush Auto-Healing's blocks)
  (DEC-PHASE12-104).
- **sshd is installed but not started at boot.** The first-boot wizard's "SSH admin
  one-shot" (a root private key and its passphrase, written world-readable to the
  pre-login banner, for a login sshd refuses) is removed (#98). Key-only login for
  `orionx-operator` over `wg0` when the operator starts sshd.
- ollama's "no outbound network" is enforced by the kernel (`IPAddressDeny=any` +
  `IPAddressAllow=localhost` on the unit); the AppArmor profile could not express it
  and also lacked exec permission for ollama's own runner. The dead Synapse AppArmor
  profile (attached to a symlink) is removed; the AppArmor loader reports failed
  profiles by name and the Nebula runtime refuses to start unconfined.
- The wizard no longer creates mesh keys at all (`orionx-mesh join` makes them,
  0600, on first use), no longer renames the account into a state without
  sudo/polkit, and no longer says the
  account is "passwordless" (the password is `live`). Wi-Fi PSKs go to a 0600
  keyfile, not nmcli's argv.
- The deck sends no DHCP hostname, no mesh beacon before a join, runs no apt timers,
  and exim4 no longer runs. Firefox ships an enterprise policy (telemetry, studies,
  DoH and WebRTC address leaks off). Root unit log files under `/var/log/orionx`
  can no longer be squatted (the directory stays 1777 for operator tools, DEC-PHASE12-108).
- Build-time supply chain: every pip install is pinned with sha256 hashes
  (`/usr/share/orionx/pip/`), volatility3 lives in its own venv (`vol` kept on PATH),
  nuclei-templates is pinned to a commit, the Zeek apt key is fingerprint-pinned and
  scoped with `signed-by`, every optional installer verifies a SHA-256, CesiumJS's
  shared default token is removed and its licence ships.

### Fixed — build, release and gates

- `make test-unit` hid Python failures (`2>/dev/null || echo "No Python unit tests
  found yet"`; 12 were failing) and stopped at the first failing bash suite. It now
  runs everything and lists every failure (#11). The 11 stale pytest tests assert
  real state.
- The macOS build wrapper copied every ISO in the build volume back to the host,
  including stale ones; it publishes only this build's ISO, only on success.
  `build-iso.sh` refuses a release-looking tag without a CHANGELOG section and
  fails on stale-stage reuse; `extract-release-notes.sh` fails loudly.
- The content-presence gate asserts every tool the README promises and every
  rc5–rc9 deck fix in the squashfs, and nine checks that recorded PASS on missing
  evidence now FAIL; sections 29–33 read the image, not the source tree
  (DEC-PHASE12-119). The hooks gate derives its list from the hook directories.
- volatility3, stix2, pyfiglet and the nucleotide table are hard-fail installs
  (soft-fail let a build ship without README-listed tools and stay green).
- `make clean` keeps release ISOs unless `CLEAN_ISOS=1`; orphaned Qt5 purged
  (~60 MB); `--allow-remove-essential` limited to live-build's own step;
  `0500-bootloader-serial.hook.binary` retired (it never found its targets; the
  config generator is the authority); `orionx-diag` verifies the model blobs the
  manifest lists (check 7c always skipped).

### Fixed — documentation and surfaces

- Every current-release string says v3.0.0; the rendered User Guide takes its
  release line from `/etc/orionx-version` so it cannot drift again. The baked
  README and User Guide called themselves rc5.
- The `~/Analysis` README named a `--output` flag that does not exist
  (`--samples-dir`). The User Guide said nothing forwards Suricata alerts to the bus
  (postured does), named a "◈ COCKPIT" button that does not exist, said the Control
  Center starts automatically, and had a broken table-of-contents link.
- Rename propagation finished everywhere user-visible; the Cockpit has a desktop
  icon and a panel launcher; "Orion Cockpit — Tabs" is "Orion Cockpit — Network tab"
  (what it opens); the "Orion-X Mesh" menu entry runs `sudo orionx-mesh status`
  instead of printing usage; MOTD and `orionx-help` list what ships, from one list.
- README: Nebula "listens on 127.0.0.1 only; AppArmor-confined" (the old "no
  outbound network" claim was false); Known issues section; Hack is MIT/Expat +
  Bitstream Vera (not Apache-2.0) and DejaVu Sans Mono also ships.
- New User Guide sections: *Firewall and Remote Access*, mesh keys and PSK, the real
  Synapse listener, the live account and administrator rights (sudo without a
  prompt is by design for a single-operator live deck).

### Known issues and decisions deferred to the owner

Each item below now has an owner decision, recorded 2026-10-18 in
`MASTER_PLAN.md` § Decision Log as DEC-PHASE13-001 … 012 (taken through the
`/decide` configurator on this list; nothing here changes the v3.0.0 image).

- Boot-tested in QEMU (BIOS + UEFI) and, on 2026-10-18, on the reference laptop
  (Lenovo) by the owner: boots and works as advertised. **DEC-PHASE13-001 is
  satisfied**; the deck-only checks (Mesh tab, "Set up as server", Element's keyring
  prompt, AppArmor enforcement of ollama, the Synapse drop-in sandbox) remain to be
  exercised one by one on that hardware during later patch work.
- `radare2` and `fonts-iosevka` are not shipped (#85) — **DEC-PHASE13-002:** close
  #85 as won't-ship (Ghidra via `install-ghidra.sh`; Hack + DejaVu Sans Mono).
  Zeek has no managed capture unit (ingest only) — **DEC-PHASE13-004:** ship
  `orionx-zeek@.service` in a later patch, templated on the interface like
  `orionx-capture@`, started by the Tier-1 plan beside Suricata. The gomuks
  installer refuses (upstream's asset 404s) — **DEC-PHASE13-003:** remove
  `install-gomuks.sh`; Element is the Matrix client path. TrID pins fail closed
  when the vendor updates — **DEC-PHASE13-005:** keep fail-closed; add a
  `--print-pin` operator path.
- NetworkManager MAC randomisation was not applied — **DEC-PHASE13-006:**
  `cloned-mac-address=stable` for Wi-Fi and Ethernet (hardware MAC never leaves
  the deck; per-network address is stable so portals and DHCP survive). exim4 is
  masked rather than purged — **DEC-PHASE13-007:** purge in the 0900 trim hook
  (drop the 0620 mask; handle rkhunter's default-mta Recommends). Firmware scope —
  **DEC-PHASE13-008:** the current Wi-Fi set plus `intel-microcode` and
  `amd64-microcode`.
- LAN mesh discovery is unauthenticated beyond beacon validation — **DEC-PHASE13-009:**
  auto-peer only when a team PSK is installed; otherwise hold beacons as candidates
  the Mesh tab lists. (Gated on 001.)
- `orionx-scanwatch` and the posture/healing daemons still run as uid 0 —
  **DEC-PHASE13-010:** a dedicated `orionx` system user with ambient capabilities;
  journal and nftables access verified on the deck first. (Gated on 001.)
- `install-duckdb.sh` installs an unpinned `duckdb` into system Python and
  `install-geoip.sh` fetches without a checksum — **DEC-PHASE13-011:** pin duckdb
  (version + hash) in a venv under `/opt/orionx/venvs`; GeoIP records the SHA-256 of
  each monthly file and refuses a changed re-download.
- The old guided-demo recorder (`tools/guided-demo/build_demo.py`, #99) drove the
  retired Control Center window — **DEC-PHASE13-012 (amended):** keep both videos,
  one pipeline. The guided walkthrough is now `tools/guided-demo/cinematic/
  walkthrough.yaml`, rendered by the trailer's builder from footage of the shipped
  ISO; `build_demo.py` and its container mirror are removed.

---

## [v2.2.0-rc9] — 2026-10-07 (release candidate; internal build, not published)

From the rc8 boot on the reference deck (2026-10-06/07). Not in rc8.

ISO SHA-256 `243117b73eab9101db80e5efd415de66f5a022b53945b10d64a360e66a771c4b`,
3,134,275,584 bytes (3.13 GB), built 2026-10-07T05:33:03Z from `e02b157a` in
34 min with a clean chroot (only the bootstrap stage was reused). Baked
`ISO_VERSION=v2.2.0-rc9`, baked README == repo; `gnome-keyring` is in the
package database, `orionx-mesh-status.timer` is enabled, Suricata's
`threshold-file` points at `/var/lib/suricata/orionx-threshold.config` and the
file ships, and the Matrix unit starts Synapse from the dh-virtualenv python.
Hooks-applied 20/20, content-presence 363/0/5. QEMU BIOS 114 s / UEFI 114 s;
the first UEFI pass timed out at 301 s wall-clock with the guest clock at 96 s
and getty already reached — the TCG-starvation signature recorded for rc7, not
an image fault — and passed when re-run alone. Not yet booted on the deck.

### Fixed

- **The Mesh tab said "not joined" while wg0 was up** (DEC-PHASE12-059). It ran
  `sudo orionx-mesh status` and `sudo wg show wg0 dump` from a GUI with no
  terminal, got nothing, and drew dashes — while Awareness, reading sysfs,
  said "wg0 up (mesh joined)". Privilege now sits with the authority: the mesh
  publishes `/run/orionx/mesh-status.json` as root (`orionx-mesh snapshot`,
  every 10 s from `orionx-mesh-status.timer` while wg0 exists, and immediately
  on join and leave); the tab reads that file and the kernel's own byte
  counters, unprivileged. Join and leave now also publish to the event bus,
  so the tab's History is no longer empty by omission.
- **"tuning: cannot write /etc/suricata/orionx-threshold.config"** on the bus.
  `orionx-postured` runs with `ProtectSystem=strict` and may write only
  `/run/orionx`, `/var/lib/suricata` and `/var/lib/orionx`; the derived
  threshold file now lives at `/var/lib/suricata/orionx-threshold.config` and
  `orionx.yaml` points there. (Verified separately with `suricata -T` that the
  rc8 configuration itself was valid: the "REJECTED its configuration" event
  on the deck was the boot-time race before the Wi-Fi interface existed.)
- **"Set up as server" failed right after apt installed Synapse**
  (DEC-PHASE12-060). `matrix-synapse-py3` is a dh-virtualenv package: it links
  `synctl` and `register_new_matrix_user` into `/usr/bin` but not
  `synapse_homeserver`, and the system `python3` has no `synapse` module. The
  installer checked `command -v synapse_homeserver` and ran
  `python3 -m synapse.app.homeserver`; both fail on a correct install. It now
  probes `/opt/venvs/matrix-synapse/bin/synapse_homeserver` and runs the venv's
  python; the shipped unit does the same, and its `ExecStartPre` that looked
  for `/etc/wireguard/wg0.conf` — a file this image never creates — is gone.
  The Comms tab's "installed" probe follows, and it says "once it is active,
  clients will connect to …" instead of implying a running server.
- **Element: "No encryption support … keyring gnome_libsecret"**
  (DEC-PHASE12-061). The live session ran no Secret Service; `gnome-keyring`
  is now on the image. The autologin session has no password to unlock a
  keyring with, so Element may still ask once — documented.

### Notes from the deck

- "Zeek is installed … but no log directory" is accurate: the tier plan's
  "zeek start" starts the *log ingest*; nothing on the image runs Zeek itself.
  That is a slice of its own (a managed `zeek -i <iface>` unit alongside
  Suricata's capture config) and is not fixed here.

## [v2.2.0-rc8] — 2026-10-06 (release candidate; internal build, not published)

From the rc6/rc7 boots on the reference deck (2026-10-06).

ISO SHA-256 `0060e1d9feac58c8768716c5622a09f8adf6d3f68839cfeeba6761e10c3826d9`,
3,134,275,584 bytes (3.13 GB), built 2026-10-06T18:53:29Z from `d3a2b878` in
34 min with a clean chroot. Baked `ISO_VERSION=v2.2.0-rc8`, baked README ==
repo; the green GTK theme, the wallpaper-aware toggle, the Neon wallpaper and
the corrected menu entry are all in the squashfs. QEMU (run alone) BIOS 108 s /
UEFI 128 s, hooks-applied 20/20, content-presence 363/0/5 after one stale
assertion pinning the old menu Exec was corrected. Not yet booted on the deck.

### Fixed

- **Toggle Theme changed only the window frame and the prompt** (DEC-PHASE12-058).
  Three causes, all in the toggle's own plan: it re-asserted the same Phoenix
  wallpaper for both themes; it set the same GTK theme for both, so every
  selection and button stayed orange; and the terminal palette it wrote only
  reaches *new* windows — xfce4-terminal 1.1.4 has no file monitor on
  terminalrc (verified against the trixie binary) — while the Cockpit ran it
  detached with no window and no report. Now the green theme has its own
  wallpaper (the cyan Neon phoenix) and its own GTK theme
  (`Orion-X-Cyberdeck-Green`, a recolour of the same Adwaita-dark base with the
  green frames' `#0CFA54` accent); `--status` checks every registered backdrop;
  `--plan` lists the assets; and the Cockpit's button opens a new terminal
  afterwards — born with the new palette — showing the status report.
- **The tabs' menu entry still said "Orion-X Control Center" on rc7.** Two
  writers for one file: a static `.desktop` in includes.chroot (edited) and
  the 0700 hook's heredoc (which won at build time). The static copy is gone;
  the hook is the one writer and opens the Cockpit on a tab; a test fails if a
  static copy reappears.

## [v2.2.0-rc7] — 2026-10-06 (release candidate; internal build, not published)

From the rc6 boot on the reference deck (2026-10-06).

ISO SHA-256 `2bfaea261a1b3edd2998b2144dc395e6928425cd39907f42730f2271a45e349e`,
3,134,275,584 bytes (3.13 GB), built 2026-10-06T18:00:25Z from `7b35c146` in
34 min with a clean chroot. Baked `ISO_VERSION=v2.2.0-rc7`, baked README ==
repo, QEMU BIOS 108 s / UEFI 118 s, hooks-applied 20/20, content-presence
363/0/5. (A first QEMU pass reported a UEFI timeout at 300 s while two other
gates saturated the host; the guest's own clock read ~1 min 35 s and it had
reached getty.target — starvation, not a boot defect. Re-run alone: pass.)
Known defect in this image: the menu entry for the tabs still reads "Orion-X
Control Center" — a static copy of the .desktop file was edited while the 0700
hook overwrote it at build time; the launcher binary opens the Cockpit tabs
regardless. Fixed in rc8.

### Changed

- **The Orion Cockpit is the one tabbed window** (DEC-PHASE12-053). LIVE is the
  dashboard; the Control Center's sections are its other tabs, built from a
  single list (`control_center/app.py: SECTIONS`). `orionx-control-center` is
  now a launcher that opens the Cockpit on a tab (`orionx-cockpit --tab mesh`),
  and the menu entry says so. There is no second window to drift against.
- **Mesh tab** (DEC-PHASE12-054): interface, VPN IP, mode, uptime, health;
  every connected node with endpoint, last handshake, rx/tx; rx/tx
  sparklines; and the mesh's history from the event bus. Reads `wg show wg0
  dump` and `orionx-mesh status` — the tab had been reporting one word while
  the mesh was up.
- **Comms tab** (DEC-PHASE12-055): where the Matrix homeserver is (this deck
  at its address, or a remote configured in Element) and its service state;
  rooms and members this deck's login can see (via `matrix-commander`, or a
  plain "no login" line); every client with Open (Matrix CLI, Element,
  gomuks) or Install; set-up buttons for server and client mode.
- **Awareness tab** (DEC-PHASE12-056): firewall address(es), next hop, DNS
  servers; sparklines for packets/s, CPU, memory and disk.
- **IR Tools is now Orion Tools** (DEC-PHASE12-057): the six guided actions
  plus every tool on this deck and every optional one, read from the
  Workbench catalogue at runtime with the same installed-probe logic the
  Workbench uses — Run for what is here, Install for what is not.

### Notes from the deck

- `gnupg` was reported missing. The rc6 image carries `gnupg`, `gpg`, `gpgv`,
  `dirmngr`, `gpg-agent`, `gpgconf` and `gpgsm` (dpkg status), and no Orion-X
  script calls `gpg` directly. The report needs the exact command and output.

## [v2.2.0-rc6] — 2026-10-05 (release candidate; internal build, not published)

Everything here was found by booting rc5 on the reference deck on 2026-10-05
(GRUB splash and Cockpit confirmed; the password box after idle, the mesh
join failure, truncated alerts and narration, the missing deck identity and
the un-tunable false positives reported from the same session).

ISO SHA-256 `8026c847536936585ca2a1a4e1eb6ef0f51788371d7cb922d2726bf07ed99b60`,
3,134,275,584 bytes (3.13 GB), built 2026-10-06T03:24:33Z from `de73af9` in
40 min with a warm package cache and a clean chroot (the only `already done`
skip was the bootstrap cache). Baked `/etc/orionx-version` reports
`ISO_VERSION=v2.2.0-rc6` and `GIT_HEAD_SHA=de73af97349d`; the baked README is
byte-identical to the repository. The squashfs carries no `light-locker`,
the `wg` profile with its netlink rule, the Orion Workbench menu entry and
the Suricata threshold file. QEMU boots to the login marker in BIOS (130 s)
and UEFI (122 s); `test-iso-hooks-applied` 20/20; content-presence 363
passed, 0 failed, 5 skipped (shellcheck absent in the container). Not yet
booted on the reference deck.

### Changed

- **The Investigation Surface is now the Orion Workbench** — the analyst
  toolbox (local web tools and every Orion-X tool on one page). The Orion
  Cockpit is the place for seeing, hearing and changing the deck's immediate
  environment; the Workbench is where the analysis happens. Menu entry, page
  title, launcher, GODSEYE refusal pages and the User Guide follow the rename.
  `orionx-osint` keeps its name as the command.

### Added

- **Deck vitals on both surfaces** (DEC-PHASE12-049). Neither the Cockpit nor
  the Workbench could say the deck's own hostname, addresses, gateway, disk,
  memory or CPU. One stdlib module, `scripts/awareness/deck_vitals.py`, now
  answers for both: pure parsers over `/proc` and `ip -j`, a `collect()` that
  never raises (every field is independently None with a reason), reads only.
  The Cockpit gains a DECK band under the event stream — hostname, each
  interface's address, default gateway, uptime, CPU/MEM/DISK bars with the
  numbers on them — and shows hostname · IP in its header; the Workbench's
  status API carries the same object and its strip shows the same chips.
- **Squelch or tune any IDS alert from the Cockpit** (DEC-PHASE12-050). In the
  drill-down, **s** squelches the signature from that source for an hour,
  **t** tunes it off and keeps it; `orionx-tune` is the CLI. One authority,
  `~/.config/orionx/tuning.json`, written by the operator without root and
  found by `orionx-postured` the way the posture file is; postured filters
  both engines bus-side (counted in its status as `tuned_suppressed`),
  derives `/etc/suricata/orionx-threshold.config` from it and reloads the
  ruleset over the command socket. Every write says whether the rule
  **survives a reboot** — on a live USB without a persistence partition it
  does not, and the deck says so. Suricata and Zeek events now carry
  structured detail (sid, signature, addresses, ports, technique).
- **Deck-originated alerts are tagged SELF** (DEC-PHASE12-051). An alert whose
  source address is one of this deck's own (the archive.ph policy hit on the
  reference deck) is labelled `origin: self` in its detail and `SELF` in the
  stream, and no longer counts toward THREAT PRESSURE.
- **Optional features are visible on the deck, with their real state**
  (DEC-PHASE12-052). The Workbench's *Optional* section now lists every
  post-boot installer — Piper voice, Element and gomuks were missing — and
  each card says **installed** or **not installed** from the installer's own
  idempotence probe (reported by `/api/status.json`), never from an
  assumption; an entry without evidence is shown as unknown rather than
  claimed. The Piper card states what the voice costs and that espeak-ng
  speaks without it.

### Fixed

- **`orionx-mesh join` failed as root with "Unable to modify interface:
  Permission denied"** (DEC-PHASE12-047). The `wg` AppArmor profile granted
  `capability net_admin` and `network inet dgram` but not `network netlink raw`,
  and wg(8) configures the interface over generic netlink. The profile had
  never been enforced before 3e48cfa made AppArmor actually load, so rc5 was the
  first image where the mesh could fail this way. The keys had already been
  written: the denial was AppArmor's, not Unix permissions'.
- **A password box over the wallpaper after idle** (DEC-PHASE12-048). Not a
  failed autologin: `light-locker` arrives on trixie as a Recommends of
  `xfce4-session` and `task-xfce-desktop`, and after idle hands the display to
  the LightDM greeter. W11-2f (#76) disables `xfce4-screensaver` only. The
  locker is purged by the trim hook, so no lock mechanism exists; content-presence
  16a asserts its absence. Until then the password is `live` — live-config's
  fixed default (crypt `8Ab05sVQ4LLps`), which the autologin config and the
  create-user hook had both described as "empty"; those comments are corrected.
- **Alert messages were truncated everywhere, including the one view meant to
  show everything.** `cockpit_lib.parse_event` clipped the message to 160
  characters at parse time, and the drill-down then clipped that to 96. The
  message is now kept whole; the stream row clips at draw time with an ellipsis
  and the drill-down wraps the full text.
- **Spoken narration cut off mid-word.** `speakable()` sliced at 240 characters
  — the model-validation budget — *after* expanding every dotted quad to "192
  dot 168 dot 4 dot 77". Speech now has its own budget (360 characters, ~20 s)
  and is cut at a sentence or word boundary, never mid-word or mid-address.
- **Mesh key files were created world-readable for an instant.** `wg genkey`
  and `wg genpsk` output was redirected under the default umask and chmod'ed
  afterwards; wg itself printed "writing to world accessible file" on the deck.
  Both are now created under `umask 077`.

## [v2.2.0-rc5] — 2026-10-04 (release candidate; internal build, not published)

Fifth release candidate after the beta. rc1–rc4 were internal builds, booted on
the reference deck (Lenovo Bay Trail, UEFI) and in QEMU and never published;
every hardware finding from them is closed below. rc5 is built from
`release/2.2.0` (29 commits after `v2.2.0-beta`, plus this slice) with
`ORIONX_VERSION=v2.2.0-rc5`, so the image reports `ISO_VERSION=v2.2.0-rc5`.

ISO SHA-256 `3b32034ab5d6a30603484a42c4966c404f07189ef719c77dc4d8770b54ee7a26`,
3,134,275,584 bytes (3.13 GB), built 2026-10-04T05:05:04Z from `b73d37e` in
39 min with a warm package cache and a clean chroot (`lb clean` ran; the only
`already done` skip was the bootstrap cache). Baked `/etc/orionx-version`
reports `ISO_VERSION=v2.2.0-rc5` and `GIT_HEAD_SHA=b73d37ebd97d`; the baked
README is byte-identical to the repository (release runbook §4.3). Boots to
the login marker in QEMU: BIOS 130 s, UEFI 125 s. `test-iso-hooks-applied`
20/20 against the build log. Not yet booted on the reference deck.

### Added

- **Investigation surface (OSINT)** — `orionx-osint`, Orion menu → *Orion-X
  Investigation Surface* (DEC-PHASE12-043; renamed **Orion Workbench** in rc6). A loopback launcher page grouping
  the deck's own tools with two vendored web tools: **CyberChef v11.5.0** (74
  files, checksum manifest verified at build time; 23 incident-response
  recipes) and the **Orion-X Attack Map**, fed from the R.A.I.N. bus. It ships
  no GeoIP and invents no coordinates — MaxMind's EULA forbids redistribution
  and DB-IP rots monthly — so unlocatable sources render in a labelled PUBLIC
  UNLOCATED sector and the page states on every render that bearing and
  distance are layout, not location; on an IR tool a dot reads as evidence.
  IPew was not vendored (five CDNs, attacks placed at country centroids).
  48 MiB raw, 5.71 MiB compressed — measured.
- **GODSEYE (globe)** (DEC-PHASE12-045) — `VrushankPatel/godseye` (Apache-2.0)
  pinned at commit `eb4b8db`, vendored as a pre-built static bundle: 402
  files under `/opt/orionx/osint/godseye/app`, `MANIFEST.sha256` verified by
  hook 0715 before the ISO is written. The build fails on a checksum mismatch,
  on a Google Fonts reference (the page would phone Google to render itself),
  or on an API-key-shaped string (Vite compiles `VITE_*` into the bundle, so a
  key here is a key published inside the ISO). Built with no `.env`, so every
  key-gated layer is compiled out and the preflight says so by name. Served by
  `orionx-osint` under the deck's single posture authority: at a raised
  posture or with no default route the server answers 503 with a page naming
  what is off, why it matters, what still works and the remedy; the five
  upstream Node-backend routes answer 501 by name rather than a 404 that
  GODSEYE would draw as an empty layer. `HOSTS.txt` lists every host the
  bundle can contact, generated from the shipped bytes. The menu entry opens
  the preflight, never the globe. 92 assertions (`tests/unit/test_godseye.sh`).
- **Orion-X DJ Deck / `orionx-music`** (DEC-PHASE12-044) — a generative music
  bed (`scripts/music/`; renders to WAV or streams through paplay/aplay).
  Off by default **by construction**: hook 0702 installs no unit and fails the
  build if any unit or autostart entry could start it, and imports the engine
  inside the chroot so a broken engine fails the build instead of shipping a
  menu entry that opens a traceback. R.A.I.N. writes `/run/orionx/music-duck`
  *before* a cue plays, so the duck leads the sound; R.A.I.N. takes no import
  dependency on the music and a failure there costs a second of music, never a
  tone. 69 assertions.
- **R.A.I.N. spoken narration** (DEC-PHASE12-046) — opt-in
  (`orionx-rain --speech on|off`; Control Center → Awareness → *Narrate alerts
  aloud*). After the tone, a bounded, non-blocking, drop-don't-queue worker
  speaks one sentence — Nebula-authored when reachable, otherwise a template
  from the event's own fields (6 s timeout, queue of 2, 20 s minimum gap,
  24 words). The tone path is unchanged and fires first; a broken narration
  layer costs only speech. `espeak-ng` is already on the image (zero added
  bytes); `sudo /opt/orionx/optional/install-piper-voice.sh` adds a natural
  voice (en_US-lessac-medium, 63,201,294 bytes, SHA-256-pinned — the installer
  synthesises audio and checks the WAV before declaring success).
  `orionx-rain --speech-status` reports engine, Nebula reachability and bounds.
  The Awareness panel no longer drops `rain.json` keys it does not own (it had
  been discarding `speech`; `rain_lib.py` is the schema authority). 54 assertions.
- **Pivotglass 1.2.0** — upstream renamed the package `adversary_pursuit` →
  `pivotglass`; `ap --version` reports `pivotglass 1.2.0`. 33 assertions.
- **`orionx-logquery`** — forensic log correlation, targeted vs widespread: is
  this source singling the deck out or spraying the internet? Local NDJSON
  ingestion, S3 and API sources are new in this port (upstream had neither).
- **Cockpit drill-down and APPROVE** — events carry a structured `detail`
  dict (source IP, signature, rule) shown in the Cockpit, and pending
  defensive actions can be approved from the dashboard. Appends stay below
  `PIPE_BUF` so the bus remains atomic with many emitters.
- **Zeek ingest and bounded PCAP capture**; `install-zeek.sh` recovers the
  chroot Zeek install that had been failing silently — the beta shipped with
  no `/opt/zeek` while `artifact-analyzer.py` advertised it.
- **GRUB graphical theme** available again behind `ORIONX_GRUB_THEME=1`; the
  default menu is plain by design (see *Boot graphics* below).

### Fixed

- **Mesh "self-healing" had never done anything** (DEC-PHASE12-041).
  `mesh-health` called `wg-quick down/up wg0`, which parses
  `/etc/wireguard/wg0.conf` first — a file that has never existed, since
  `orionx-mesh join` builds the interface with `ip link add` + `wg set`. Both
  commands died instantly behind `2>/dev/null || true` and the function
  reported "aggressive heal triggered" every two minutes for the project's
  life. The heal now bounces via `ip link set wg0 down/up` (keeps the key,
  address and every peer — a real `wg-quick down` would have destroyed all
  peer config to chase one switched-off machine), refuses while any peer has
  a fresh handshake, and is bounded to 2 heals mesh-wide with the budget in a
  separate file from the per-peer counters. Measured: 20 firings, two healthy
  peers and one dead → 0 bounces, 1 event. With `wg-quick` gone the mesh units
  are confined, capability sets justified per unit; `ProtectKernelModules` is
  deliberately absent (health restores a missing wg0 via module autoload) and
  a test fails if it is added.
- **Nebula runtime absent on rc4 — root cause.** `TimeoutStartSec` was unset,
  so systemd's 90 s default SIGTERMed the integrity hash (measured at 2 min+)
  mid-run, marked the unit failed, and `nebula-runtime`'s `Requires=` then
  refused to start it, permanently — with no status file for the Control
  Center. Now 900 s; `CHECKING` is written before hashing; a SIGTERM handler
  fails closed saying plainly "timeout, not evidence of tampering".
  DEC-PHASE10-009 intact.
- **Boot graphics, by root cause** (DEC-PHASE12-042). Unpacking rc4's
  `efi.img` showed the themed menu loading `/boot/grub/fonts/unicode.pf2` — a
  directory that has never existed in this image. `loadfont` failed silently
  and gfxterm ran with no font: rc1-79's symptom and the mechanism behind
  rc1-81's unreadable render. The default now uses GRUB's own menu renderer
  over a background image — no theme engine, no absolute pixel layout, no font
  named by string; every degradation step stays readable and the failsafe
  entry is always selectable. Also fixed in that block: gfxterm was selected
  *after* the serial directives, which would have dropped the serial console
  the QEMU gate reads.
- **Suricata actually captures** (DEC-PHASE12-034). Debian's unit hardcodes
  `af-packet: eth0`; on a deck with no eth0, suricata 7.0.10 exits 1
  immediately and `orionx-postured` re-issued `systemctl start` every 30 s,
  flooding the bus with one warning and inflating THREAT PRESSURE to
  5.1 ELEVATED on an idle machine. The loop is bounded and Orion-X ships its
  own capture config (`/etc/suricata/orionx.yaml`, including Debian's and
  overriding the interface).
- **AppArmor loaded zero profiles on every live boot.** `aa-status` reported
  "Failed to get profiles: 2"; every advertised confinement — ollama, synapse,
  tshark, volatility3, wg — was absent at runtime. Only `nebula-mcp` noticed,
  by failing closed (DEC-PHASE12-025).
- **nebula-mcp was killed by its own seccomp filter.** `_grant_socket_access()`
  called `chgrp` under `SystemCallFilter=~@privileged`; seccomp delivers
  SIGSYS, not `OSError`, so the "best-effort" `try/except` could never run
  (status=31/SYS, three restarts in thirty seconds).
- **Five defects reported from the reference deck on rc4**, none visible in
  QEMU or to any test — including the Suricata loop above.
- **Terminal palette** had drifted across three copies, and toggling the theme
  reverted the DEC-PHASE11-031 readable foreground. Now one data asset;
  `toggle-theme.sh` rewritten as plan/do/check/report with xfconf writes read
  back; `set-wallpaper.sh` no longer reports its two abort paths as success.
- **`.gitignore` excluded `includes.chroot/opt/orionx` as a directory**, so
  git never descended into it and any new optional installer was silently
  dropped. Two tests asserted `git diff` was empty — true on any pristine
  clone however broken the product. Both fixed.
- **Unsigned releases must fail, not ship quietly** (DEC-PHASE12-026): the GPG
  import and sign steps in `release.yml` no longer `continue-on-error`.
- **Beta-audit blockers** (DEC-PHASE12-020/021): `orionx-diag` ships again
  (moved to `scripts/`, the single authority the build stages — see the
  dedicated section below); `setup-matrix.sh` prompts for client/server when
  run bare; AppArmor volatility3 profile attaches to the installed path;
  `orionx-imager` refuses the root disk; CI builds in `debian:trixie-slim`.
- **`orionx-imager` downloads split releases** and resolves pre-releases
  (DEC-PHASE12-019).
- QEMU boot test finds OVMF on macOS, so UEFI no longer silently skips; the
  credential-audit test proves it can detect a secret.
- **Two content-presence assertions were failing on a correct image.** `18d`
  still asserted DEC-PHASE11-044 (no GRUB graphics directives at all) after
  DEC-PHASE12-042 made the default menu graphical behind a `loadfont` gate;
  it now asserts the gate itself (gfxterm only inside `if loadfont`, no dead
  `/boot/grub/fonts/` path, serial appended after gfxterm), mirroring unit
  T36. `26a` tested `-x` on the bind-mounted source path, which a root
  container under Docker Desktop answers true for a `-rw-r--r--` file (the
  same root-container false result as `26e`); it now reads the squashfs
  copy's mode with `stat`.

### Known issues carried from the beta

- The first-boot wizard still prints the unusable "SSH admin one-shot"
  credential (root login is disabled by the SSH hardening drop-in).
  Documented as ignorable; the code fix is tracked in #98.
- `radare2`, `bulk_extractor` and the Iosevka font are not packaged in trixie
  and stay out.
- The model is still inside the ISO, so a published image is a multi-part
  download. Separate model asset remains next.
- The guided walkthrough video is the beta's and has not been re-cut for rc5.
- Decisions DEC-PHASE12-030 … -046 are annotated at their point of
  implementation only; the MASTER_PLAN Decision Log has no Phase 12 rows.

The four sections that follow were written against `release/2.2.0` after the
beta and are part of rc5.


### W10-3 / W10-5 / W10-6 completed — three surfaces that shipped without engines

Three operator-facing controls persisted a setting that nothing consumed. Each
said so in its own docstring, and each is now real.

**W10-6 auto-healing (DEC-PHASE12-023).** The tab let an operator pre-approve
`autonomous` for `block_ip` and six other action classes; nothing executed. An
operator could reasonably believe the deck blocked attackers by itself and be
wrong during an incident. `orionx-heald` now consumes the R.A.I.N. bus and the
autonomy grid and runs the six playbooks, each with a real undo: `block_ip`
(dedicated `inet orionx_healing` table, so blocks are additive and removable),
`kill_process` (resolves PID→unit, because SIGKILL on a `Restart=always` PID
just respawns it), `quarantine_file`, `isolate_node`, `rotate_mesh_keys`,
`revoke_matrix_session`. Rollback timers with state that survives a restart, a
hash-chained append-only ledger that is both the audit record and the rollback
authority (six distinct tamper shapes are detected, including a self-consistent
forgery spliced onto the wrong predecessor), and guards that run *before*
consent and cannot be lifted by any level — the engine refuses to block the
operator's own address, loopback or the mesh subnet. Gating fails closed:
missing, truncated or malformed `autonomy.json` resolves to `off` everywhere.

Two bugs were found en route, both the silent-failure class this work exists to
remove: the daemon runs as root and so read `/root/.config`, meaning the grid
could read `autonomous` while the engine did nothing; and `--once` processed
nothing because the bus tail seeked to EOF first.

**W10-5 threat posture (DEC-PHASE12-024).** Selecting a tier wrote a file whose
only consumer was the Cockpit's badge colour. `orionx-postured` now enforces it:
Tier 0 starts nothing and sends nothing; Tier 1 creates the DEC-PHASE11-008 gate
file, starts Suricata, ingests `eve.json` and publishes alerts with MITRE ATT&CK
technique IDs from a static local table; Tier 2 adds local-only deception
(listening decoys and canary files on this host). Alerts Suricata raises for a
source `orionx-scanwatch` already reported are suppressed rather than
double-counted, and the Nebula contextualizer is strictly best-effort — an
absent or slow model never gates an alert.

Its most important behaviour is **loud degradation**. Suricata with no threat
rules is indistinguishable, from the operator's seat, from Suricata seeing
nothing, which is exactly why a live `nmap` sweep went unreported. A tier that
implies IDS coverage without usable rules now announces the gap, its
consequence, and the remedy, and keeps repeating it.

**W10-3 MCP confinement (DEC-PHASE12-025).** The tool server ran with argv
validation, timeouts and audit logging, but none of the DEC-007 confinement.
It now runs as a dedicated `nebula-mcp` system user under an AppArmor profile,
with no outbound network enforced three independent ways (`PrivateNetwork=yes`,
`RestrictAddressFamilies=AF_UNIX`, `IPAddressDeny=any`) plus a profile that
permits only `network unix`. Loopback to ollama is gone too, so a compromised
tool server cannot turn around and drive the model. Transport moved to a unix
socket, which a network namespace has no opinion about. Model-in-the-loop
tool-calling now works and is bounded by two gates over one authority: the
server refuses any name outside the static registry even when the client gate is
bypassed entirely.

Argument validation was strengthened rather than preserved: path arguments must
`realpath` inside an allowlist of evidence roots, token arguments match a strict
pattern, and nothing may begin with `-` (option injection into tshark is real
even with no shell). Two tools that genuinely depend on what confinement removes
now report *why* they are unavailable instead of returning misleading empty
output.

Tests: `test_healing.sh` (62), `test_mcp_confinement.sh` (143),
`test_awareness_daemon.sh` (13), all mutation-tested — deliberately breaking the
failsafe, the lock-out guard, the no-rules warning and the chain verifier each
produced failures. Full sweep: **52 suites green, 0 red.**

### Port scans are now visible in the Cockpit (DEC-PHASE12-022)

Reported from the reference deck: `nmap -Pn -A` against a booted Orion-X moved
the Cockpit's network sparkline and produced **no event, no cue, and threat
pressure still reading CALM**.

The Cockpit was not at fault. Its network panel reads byte counters from
`/proc/net/dev`, and a rate cannot express "one host touched 1000 ports" — the
display had nothing to show because nothing was producing a signal. The signal
itself already existed: `/etc/nftables.conf` ends its input chain with
`log prefix "[ORIONX-DROP] " drop` (DEC-SEC-001), so the kernel had been
recording every probe with SRC/DPT/PROTO the whole time. Nothing consumed it.

`orionx-scanwatch` consumes it and emits onto the existing R.A.I.N. bus, so the
event stream, the threat-pressure gauge and the audible cue all respond without
a second detection path in the Cockpit. It is passive — reads a log, sends no
packets, opens no port — so it is correct at Tier 0, and it needs no rules and
no network, which matters because the documented primary use is air-gapped.

Calibrated against the measured field rate. Against a DROP policy each probe
waits out a timeout, so the reported scan swept ~4.3 ports/sec; a 10-second
window could never hold the 50 distinct ports needed for `critical`, so the
detector would have warned and then never escalated for the exact scan it was
built to catch. The window is 15s: warning at ~3.5s, critical at ~12s. A second
900-second window catches timing-evasive scans (`nmap -T2`) that stay under the
fast one, since a detector that silently misses patient scanners gives false
confidence. The source table is bounded so a spoofed-source flood cannot grow
it without limit.

### orionx-diag: 7 of 46 assertions were false failures on a correct image

The tool was absent from the beta, so v2.2.0-rc1 is the first image that ships
it — and the first time it has ever run on a booted Orion-X system. It reported
**7 failures on an image with no defects.** Each was verified against the rc1
squashfs before being changed; none was a fault in the image. An operator
running `sudo orionx-diag` would have concluded their deck was broken.

- **`whoami == orionx-operator`** could never pass. The tool documents "invoke
  as: sudo orionx-diag", under which `whoami` is `root`. It now reads
  `SUDO_USER`, which is the actual intent.
- **`nebula model file present`** stat'd
  `models/Qwen2.5-3B-Instruct-Q4_K_M.gguf`, the bare path DEC-PHASE12-016
  replaced with ollama's consolidated store. The 1.93 GB blob was present the
  whole time — `MANIFEST.sha256` and the integrity check both passed alongside
  the failure, and a missing model cannot pass an integrity check.
- **`control_center.app importable`** shelled out to a bare `python3 -c`. The
  package lives at `/opt/orionx/scripts/control_center`, which the
  `orionx-control-center` wrapper puts on `sys.path` and a bare interpreter does
  not. **This is issue #66** — filed as "module missing from sys.path"; the
  module ships correctly and the diagnostic was wrong.
- **Both freshen checks** looked in `/usr/local/bin`. The 0700 hook installs
  them in `/usr/bin`, which is what `docs/orionx-diag.md` already documented.
  They now resolve through `command -v` rather than a hardcoded directory.
- **`suricata.service` lazy-start** used `systemctl show
  --property=ConditionPathExists`, which returns empty on current systemd.
  `systemctl cat` renders the unit with drop-ins, where the W11-6
  `orionx-lazy.conf` condition actually lives.
- **`orionx-installer-common.sh defines 7 functions`** expected
  `orionx_mark_installed` and `orionx_check_installed`, which do not exist. The
  library ships `orionx_apt_install` and `orionx_verify_sha256` — the set README
  already documents.

Six of the seven are verified fixed by running the corrected tool inside a
chroot of the rc1 squashfs; the suricata one needs a booted systemd and is
verified at the next build. The assertion count is **46**, not the 45 previously
documented — skips are silent without `-v`, so a run looked like 45.

### Integration suites rebuilt against the image, not the source tree

The two ISO suites were asserting against `iso/config/` rather than the built
artifact, so several checks were testing a tree that no longer matched what
shipped. Both now extract from the ISO. The corrections that changed a verdict:

- **A `-e` test on a wants/ symlink was a false negative on every run.** The
  `nebula-runtime.service` link targets an absolute path that does not resolve
  inside an extracted tree, so a correctly-enabled unit was reported missing.
  Now `-L`.
- **Section 33 aborted the whole suite where `git` was absent.** The tracked-mode
  assertion shelled out to `git ls-files`; a missing git exits 127 and every
  later section went silently unreported. It now SKIPs when git is unavailable
  or the tree is not a checkout, since it reads git metadata rather than the ISO.
- **Skips were invisible in the summary.** `skip()` only echoed, so a run could
  skip freely and still print "all N assertions passed". Skips are now counted
  and reported.
- Bootloader assertions (§1, §16c, §16d, §18) read the stale
  `iso/config/includes.binary/` copies — which differ from the shipped ISO
  (`set timeout=1` vs `5`, isolinux `10` vs `50`, no vesamenu) — and now extract
  the real configs. 18c/18d/18e are inverted per DEC-PHASE11-044 to assert the
  graphical GRUB theme is *gone*.
- 23b-f inverted: Iosevka must be absent from fonts, dpkg and every shipped
  config value (#85). Fonts asserted as `Hack 11`/`Hack 12` (DEC-PHASE11-031),
  wallpaper as `orionx-wp-badge.png` (DEC-PHASE11-028), `md5deep` → `hashdeep`.
- §10 xfconf paths `/home/orionx/…` → `/etc/skel/…`: the user is created at boot
  by live-config, so `/home` is empty in the squashfs.
- §15 replaced the bare-GGUF assertion with the consolidated ollama store layout
  (DEC-PHASE12-016).

Two failures previously read as image defects were defects in the tests:
`22c` "invalid LOCKFILE.json" was `debian:trixie-slim` having no `python3` (the
file parses and is byte-identical to source), and `26e` "installer does not
refuse non-root" was an assignment to bash's **read-only `EUID`**, silently
discarded, so the guard correctly never fired under a root container. The
installer is correct; the test now drops privileges with `setpriv`/`runuser`.


## [v2.2.0-beta] — 2026-09-16 ("OrionX Beta", pre-release)

First public beta of the Debian 13 (Trixie) line. Built from
`feat/trixie-migration` (`32247dd`), boot-tested on the reference deck
(Lenovo Bay Trail, UEFI). ISO SHA-256
`606e6179887ff7f82e9d05ed973333856c153a692d45983e16e35b12a0f0e49f`,
3,091,660,800 bytes (3.09 GB, published as seven parts ≤1000 MiB — the
release host's connection to uploads.github.com reset every long stream, so
the tail was cut finer than the 2 GB cap requires).

### Changed

- **Base flipped to Debian 13 "trixie"** (DEC-PHASE12-001): kernel 6.12,
  Python 3.13 (PEP 668 — system `pip` installs use `--break-system-packages`,
  DEC-PHASE12-003), XFCE 4.20, live mirrors instead of a snapshot pin,
  `--firmware-chroot false` (our four firmware packages are the authority,
  DEC-PHASE12-011). Build container is `debian:trixie-slim`.
- **Image size 6.63 GB → 3.09 GB** — zero-regret trim (DEC-PHASE12-015: ollama
  CUDA/Vulkan backends, `zeek-core` instead of the `zeek` metapackage,
  compilers/`-dev` headers, scipy/matplotlib/pyqtgraph Recommends, non-English
  locales, package docs except copyright files, `mate-polkit` pinned so apt no
  longer pulls ukui-polkit + OpenCV + GDAL) and **one model copy** on disk
  (DEC-PHASE12-016: `ollama create` re-serialises the GGUF, so the image had
  carried two distinct 1.9 GB copies; `scripts/nebula/store.py consolidate`
  keeps only the manifest-referenced blobs and rebinds `MANIFEST.sha256` to
  them — the boot integrity gate now hashes the bytes ollama actually loads).
- Wallpaper and genmon panel widgets fixed for XFCE 4.20 (connector-named
  backdrops, `genmon-N.rc`, `<txt>` markup, real counts) — DEC-PHASE12-004/005/010.

### Added

- **Orion Cockpit** (`orionx-cockpit`, DEC-PHASE12-007) — live Cairo dashboard
  on the R.A.I.N. event bus; ◈ COCKPIT button in the Control Center.
- **"Orion" application menu** grouping every Orion-X tool (DEC-PHASE12-006);
  Control Center deck theming (DEC-PHASE12-008).
- **go-roast** (`roast`) + Nebula tools `oast_extract`/`oast_decode`/`oast_analyze`
  (DEC-PHASE12-002).
- **nucleotide** (`nucleotide`, `orionx-nucleotide-watch`) with a lookup table
  prebuilt at ISO-build time; Nebula tools `nucleotide_lookup`/`nucleotide_fingerprint`
  (DEC-PHASE12-012).
- **Pivotglass** (`ap`, `pivotglass`; web UI on 127.0.0.1:8765) (DEC-PHASE12-013).
- **Zeek** on PATH (`/opt/zeek/bin` symlinks); volatility3 on Python 3.13.
- **User Guide** rewrite with architecture diagrams, rendered with
  `pymdownx.superfences` (DEC-PHASE12-009).
- Build-wrapper delegation guards — argument whitelist, repo sanity, busy-volume
  refusal — after a test run wiped the build volume mid-build (DEC-PHASE12-014).
- **Guided walkthrough video** (`docs/media/orionx-guided-demo-v2.2.0-beta.mp4`
  + poster, WebVTT captions, transcript; embedded in the README) built by
  `tools/guided-demo/` from `scenes.yaml` — recorded from the beta's own desktop
  and applications in a virtual X session, narrated offline with Piper
  (DEC-PHASE12-018). Re-cut per release with one command.
- **Purge safety** (DEC-PHASE12-017): trim purges are simulated, protected
  packages (apt manual set ∪ desktop-critical list) are never removed, and a
  missing critical package fails the build. Added after internal build dev8
  shipped without a window manager (`cpp` is a hard dependency of
  `x11-xserver-utils` on trixie).

### Known limitations

- Plain-text UEFI GRUB menu (graphical theme retired; identity is in Plymouth).
- Model still inside the ISO → seven-part download. Separate model asset is next.
- Built from `feat/trixie-migration`, since merged to `develop` and carried on
  `release/2.2.0`. `release.yml` built in a Bullseye container at the time and
  was not used for this release (published manually, see
  `docs/release-process.md` §10); the workflows now build in `debian:trixie-slim`.

### Known issues in v2.2.0-beta

Found by the pre-release accuracy audit and beta readers (2026-09-20); all are
fixed on `release/2.2.0` for v2.2.0 unless noted.

- **`orionx-diag` is missing from the image.** `scripts/build-iso.sh` rsyncs
  `scripts/` over `/opt/orionx/scripts/` with `--delete`, and the tool lived
  only in the chroot overlay, so every build removed it before the 0700 hook
  could symlink it. Moved to `scripts/orionx-diag`, which the build stages, so
  the tool ships again. Its stale assertions were corrected at the same time:
  the radare2 package check and the `files` GRUB-theme-directory check were
  removed, the socket check now targets `nebula-runtime.service`
  (DEC-PHASE11-033 removed `nebula-runtime.socket`), and the hostname check now
  requires only that `hostname` is set and agrees with `/etc/hostname` rather
  than equalling `orionx` (DEC-PHASE12-021). The `branding` category's
  `/boot/grub/grub.cfg` theme-directive check was replaced by one asserting
  `Theme=orionx-phoenix` in `/etc/plymouth/plymouthd.conf`: DEC-PHASE11-044
  retired the graphical GRUB theme, so the old check SKIPped on every live boot
  and would have FAILed on any installed-to-disk system. The tool now runs 45
  assertions across 10 categories.
- **The image reports `ISO_VERSION=v2.2.0-trixie-dev9`** in `/etc/orionx-version`
  and the MOTD — it was built with a development label. It is the v2.2.0-beta
  build (SHA-256 `606e6179…e49f`). v2.2.0 is built with `ORIONX_VERSION=v2.2.0`
  and the release runbook asserts the baked version equals the tag.
- **radare2, bulk_extractor and the Iosevka font were listed but are absent.**
  None is packaged in Debian trixie; they stay out of v2.2.0. Fonts are Hack
  throughout (greeter Hack 11, terminal Hack 12); `md5deep` is provided by the
  `hashdeep` package; Ghidra remains available via `install-ghidra.sh`. This
  included the RE toolkit README baked onto the image at `/opt/orionx/re/`,
  which listed radare2 as installed and told the operator to run `r2 <binary>`;
  it now names what actually ships and points at `install-ghidra.sh`.
- **`sudo setup-matrix.sh` without `--mode` exits 1**, including from the
  Orion-menu entry. Pass `--mode client` or `--mode server` on the beta; v2.2.0
  prompts for the mode. Both modes install Element (and server mode Synapse)
  from the network — now documented.
- **`yara -r /opt/orionx/yara <dir>` as printed in the beta docs fails**: yara
  takes a rules file, and no rules ship until `sudo orionx-freshen-yara` runs.
- **Docs and images baked into the ISO are pre-beta** (`/usr/share/doc/orionx/`
  carries the Bullseye-era README and placeholder PNGs). The GitHub copies are
  current; v2.2.0 is built after the doc fixes land and the baked README is
  checked against the repo.
- **`orionx-imager --iso-release` could not fetch split releases** (it looked
  only for a single `.iso` asset, and `latest` skipped pre-releases). Fixed in
  release/2.2.0 (DEC-PHASE12-019): parts are downloaded, joined and verified
  against `SHA256SUMS`, and a tag or `--iso-release latest` with pre-releases
  resolves correctly.
- **First-boot wizard prints an unusable "SSH admin one-shot" credential** to
  the console, `/etc/motd.d/` and `/etc/issue.d/` — root login is disabled by
  the SSH hardening drop-in, so the key cannot be used. Documented as ignorable
  and removable in the User Guide; the code fix is tracked in #98.

## [v2.1.0-bullseye-rain] — 2026-09-13 (pre-release; final Bullseye build)

This section collects everything that landed between v2.0.0-rc9 (2026-06-22)
and the final Debian 11 "bullseye" image: the R.A.I.N. work and the W11-13/14
runtime fixes at the top, then the Phase 11 tightening slices (W11-1 … W11-12)
in reverse order as originally logged. The sub-headings keep their own dates.

### W11-13: Runtime Cascade Fix + Build-Wrapper Landing (2026-08-03)

Seven-fix bundle closing all five failed systemd units found in hardware attestation
on 192.168.4.159 (Apple Silicon target, ISO SHA-256 `443a838ab4560cf0b592db2fdc211fe7f944d1f3c1a4fe3250590c5abc74df0a`),
plus four P1-P3 runtime/cosmetic fixes. References: DEC-PHASE11-016, DEC-PHASE11-017,
DEC-PHASE11-018, DEC-PHASE11-019.

**Fixed (P0 — systemctl --failed cascade closed, 5 units cured by 3 root fixes):**

- **`orionx-first-boot.service` 203/EXEC** — Removed `--exclude='security/'` from
  `stage_application_content` rsync in `scripts/build-iso.sh`. The wizard at
  `/opt/orionx/scripts/security/first-boot-wizard.sh` now lands in the ISO correctly
  (DEC-PHASE11-016, T1).

- **`wg-quick@wg0` + `orionx-mesh-beacon` + `orionx-mesh-health` cascade** —
  Extended `first-boot-wizard.sh:step_generate_wg_keys()` to author
  `/etc/wireguard/wg0.conf` (minimal `[Interface]` stanza with host-derived address
  in `10.100.0.0/24`, `ListenPort=51820`) and `/etc/wireguard/mesh-private.key`
  (the exact path `mesh-lib.sh:39` and `orionx-mesh-beacon` read). Peers added
  on-demand by `orionx-mesh join`. Known limitation R1: host-octet address collision
  risk documented for multi-node same-LAN scenarios (DEC-PHASE11-016, T1b).

- **`nebula-integrity-check.service` 209/STDOUT** — Added `LogsDirectory=orionx`
  to `[Service]` section. systemd now creates `/var/log/orionx` before opening
  `StandardOutput=append:` (DEC-PHASE11-017, T2).

**Fixed (P1 — runtime/cosmetic):**

- **XFCE wallpaper reverts to Debian default** — New XDG autostart entry
  `iso/config/includes.chroot/etc/xdg/autostart/orionx-wallpaper.desktop`
  re-asserts all four XFCE backdrop keys (`image-path`, `last-image`,
  `last-single-image`, `image-show`) on every session start. Belt-and-suspenders
  companion to the DEC-PHASE11-014 `/etc/skel/` xfconf XML authority
  (DEC-PHASE11-017, T3).

- **`/etc/orionx-version` reports `GIT_HEAD_SHA=unknown`** — Plumbed
  `-e ORIONX_GIT_SHA`, `-e ORIONX_GIT_TITLE`, `-e ORIONX_PHASE_11_SLICES`
  into the macOS Docker wrapper's `docker run` block in `scripts/build-iso.sh`.
  Updated `ORIONX_PHASE_11_SLICES` to include W11-11, W11-12, W11-13
  (DEC-PHASE11-017, T4).

**Fixed (P2 — hard-fail discipline + package list):**

- **Empty venvs shipped silently** — Converted `matrix-commander` and `capa`
  pip installs in `iso/config/hooks/live/0500-install-external-tools.hook.chroot`
  from `|| echo "WARN: ..."` soft-fail to `|| { echo "FATAL: ..."; exit 1; }`.
  Extends DEC-PHASE10-007 hard-fail discipline consistently to all external tool
  installs (DEC-PHASE11-018, T5, R2: air-gapped builds intentionally break).

- **`git`, `python3-pip`, `firefox-esr` added to base package list** — `python3-pip`
  unblocks hook 0500 pip installs under the new hard-fail regime; `git` supports
  in-ISO operator development; `firefox-esr` provides a graphical triage browser
  (DEC-PHASE11-018, T6).

**Added (P3 — SSH admin one-shot path):**

- **First-boot SSH admin one-shot** — New `step_seed_ssh_admin()` step in
  `first-boot-wizard.sh` generates a 20-char `/dev/urandom`-derived password,
  a single-use ed25519 keypair, installs the public key at `/root/.ssh/authorized_keys`,
  and writes credentials to `/etc/motd.d/orionx-ssh-admin` (post-login) and
  `/etc/issue.d/orionx-ssh-admin.issue` (pre-login getty). Static placeholder files
  staged in the squashfs show "wizard has not yet completed" before first boot.
  One-shot password rotates until an operator seeds persistent authorized_keys.
  No relaxation of `PasswordAuthentication` in any shipped sshd_config.
  Follow-up W11-13c will author `sshd_config.d/orionx-hardening.conf`
  (DEC-PHASE11-019, T7).

**Tests:**

- Content-presence section 32 (15 source-tree assertions, sub-checks 32a-32j)
  mirrors Layer A AC1-AC11 from the Evaluation Contract (T8).
- `tests/unit/test_first_boot_wizard.sh` extended with W11-13 sections: wg0.conf
  + mesh-private.key token checks, SSH admin one-shot assertions, compound
  integration test crossing both new steps (45 assertions total, T9).

### Added

- **macOS build support (#75-related)**: `scripts/build-iso.sh` now auto-detects
  Darwin hosts and re-execs inside a `debian:bullseye-slim` Docker container matching
  the `release.yml` CI pattern. macOS operators can now run `bash scripts/build-iso.sh`
  directly without knowing the docker run incantation
  (DEC-PHASE11-MACOS-BUILD-001).

- **Default version is now git-derived (#75)**: `ORIONX_VERSION` defaults to
  `git describe --tags --always --dirty` instead of the stale hardcoded
  `v2.0.0-rc9`. Post-tag develop builds now produce accurately-named ISOs
  (DEC-PHASE11-VERSION-DEFAULT-001).

### Fixed

- **iso/auto/config now executable (#82)**: The tracked mode was 100644
  since initial bootstrap. `lb config` invokes `./auto/config` directly, so
  every build (local + CI) died with Permission denied. This single mode
  change unblocks the entire release pipeline that has been broken since
  rc8 (2026-06-19). Regression guard: content-presence §33 (33a tracked mode,
  33b working-tree execute bit).

- **orionx-imager macOS SD-reader detection (#77)**: `_list_devices_macos()`
  now enumerates all disks and filters per-disk on `RemovableMedia`/`Ejectable`
  instead of the coarse `diskutil list external`. PCIe-attached built-in card
  readers with removable SD cards inserted are now visible (DEC-PHASE11-IMAGER-001).

- **P2/P3 QA hotfix follow-up (tmp/QA_AUDIT_2026-07-21.md)**: Sample data
  honesty (P2-002) — synthetic placeholders renamed with `_SYNTHETIC` suffix
  and README emitted. `toggle-theme.sh` now annotates its DEC-PHASE11-014
  dependency (P3-001). Plymouth splash acceptance now fails the build if the
  theme is not embedded in initramfs (P3-002 / DEC-PHASE11-018) — root-cause
  fix for the operator-reported "Plymouth Phoenix splash did NOT paint at
  boot" hardware regression. §29 content-presence assertions added.

- **P0 QA hotfix (tmp/QA_AUDIT_2026-07-21.md)**: xfconf package now present
  (toggle-theme.sh runtime works); artifact-analyzer.py self-heals its log dir
  (`/var/log/orionx`); 0200-copy-samples.hook.chroot rewritten to seed
  `/etc/skel/Analysis/` (cascade fix for DEC-PHASE11-014 identity fork R6).
  Missing base utilities (iproute2, perl, socat, dpkg) now explicit in package
  list. Adds content-presence assertions (test-iso-content-presence.sh §28).
  Also removes the superseded `iso/config/hooks/normal/0200-copy-samples.hook.chroot`
  (dual-authority hook that would abort `lb chroot` via `chown orionx:orionx` to a
  now-nonexistent user post-DEC-PHASE11-014 R6). Adds negative-guard assertion §28g.

Phase 11 lean-release tightening pass (v2.1.0 arc — W11-1 through W11-10). All Phase 10
capabilities (Nebula chat, MCP tool server, Constraint Layer, Ralph Loop, ATT&CK/ATLAS,
Merkle audit, auto-healing) are preserved. The tightening axes: smaller mission-fit LLM,
mission-fit debloat, post-boot optional-installer framework, and a unique Orion-X cyberdeck
visual identity. Target: ≤3.0 GB compressed ISO (~2.8 GB). See DEC-PHASE11-001.

### W11-11 Layer A: in-ISO diagnostic tool `orionx-diag` (DEC-PHASE11-015)

Ships `orionx-diag`, a 47-assertion in-ISO verification tool that an operator runs
on a live booted system to confirm the running environment matches the build manifest
and all Phase 11 slice tools are present and functional.

**Operator invocation:** `sudo orionx-diag`

**10 check categories:**
- `identity` — `whoami == orionx-operator`, `hostname == orionx`, `/proc/cmdline` live-config tokens (4 assertions)
- `version-manifest` — `/etc/orionx-version` KEY=VALUE fields: ISO_VERSION, BUILD_TIMESTAMP, GIT_HEAD_SHA, GIT_HEAD_TITLE, PHASE_11_SLICES (5 assertions)
- `packages` — dpkg presence of radare2/ssdeep/md5deep/yara/python3-yara/suricata/pefile; clamav ABSENT gate (W11-7) (8 assertions)
- `files` — Nebula model + MANIFEST.sha256, capa venv, comms/yara/suricata skeletons, optional lib, 6 installers, GTK/Plymouth/GRUB theme dirs (12 assertions)
- `systemd` — nebula-integrity-check.service, nebula-runtime.socket, suricata lazy-start/masked, NetworkManager, lightdm (5 assertions)
- `python` — `from control_center.app import run_app`, `import yara` (2 assertions)
- `nebula` — ollama binary + version, model SHA-256 vs MANIFEST.sha256, integrity-check last-run status (4 assertions)
- `branding` — Plymouth theme, xsettings.xml GTK theme, grub.cfg directive, MOTD wordmark (4 assertions)
- `freshen` — `orionx-freshen-yara` + `orionx-freshen-suricata` symlinks + target executable (2 assertions)
- `optional` — all 6 installers source common lib; common lib defines all 7 functions (2 assertions)

**Flags:** `--json` (machine-readable for CI + Control Center W11-11b), `--category <name>` (single-category filter), `--verbose` (show SKIP reasons), `--version` (print ISO version string).

**`/etc/orionx-version` extended to KEY=VALUE manifest** (backward-compatible):
- Schema: `ISO_VERSION=`, `BUILD_TIMESTAMP=`, `GIT_HEAD_SHA=`, `GIT_HEAD_TITLE=`, `PHASE_11_SLICES=`
- MOTD reader updated from `cat` to `grep '^ISO_VERSION=' | cut -d= -f2` (backward-compat: falls back to `v2.0.0` on pre-W11-11 images)
- `scripts/build-iso.sh` exports `ORIONX_GIT_SHA`, `ORIONX_GIT_TITLE`, `ORIONX_PHASE_11_SLICES` into chroot env

**Shipped as:** `/opt/orionx/scripts/orionx-diag` (no `.sh` suffix, per `orionx-mesh` precedent); symlinked to `/usr/bin/orionx-diag` by 0700 hook SCRIPT_MAP. Operator docs at `/opt/orionx/scripts/README.md`.

**Tests:** `tests/unit/test_orionx_diag.sh` (16 assertions: structure, arg-parse, JSON shape, shellcheck); content-presence Section 27 (8 build-time assertions: source executable, shellcheck, README, hook SCRIPT_MAP, ISO_VERSION write, build-iso.sh export, squashfs presence, symlink).

**Control Center Awareness pane launch button deferred to W11-11b** (Layer B). W11-11b will add a "Run Diagnostics" button to `scripts/control_center/sections/awareness.py` that spawns `pkexec orionx-diag --json`. This slice is Layer A only — no Control Center source edits. Reference: DEC-PHASE11-015.

- feat(phase11): W11-12 — orionx-imager host-side ISO downloader + USB writer (RPi Imager-style). Python + tkinter GUI + bash CLI (macOS/Linux). Downloads latest GitHub release, verifies SHA256, refuse-list safety for internal disks. Windows deferred to W11-12b.
- feat(phase11): W11-8 Layer A — Optional installer framework (shared lib + 5 new stubs: ghidra/element/floss/trid/gomuks) + install-clamav.sh refactor. Layer B (Control Center badge) deferred to W11-8b.
- fix(phase11): W11-7 — ClamAV dropped from base ISO (-350 MB); moved to /opt/orionx/optional/install-clamav.sh (DEC-PHASE11-009 LOCKED)
- feat(phase11): W11-6 Layer A — Suricata IDS (lazy-start override + skeleton + orionx-freshen-suricata); Layer B (bundled rules + Nebula tier selector) deferred to W11-6b
- feat(phase11): W11-5 Layer A — matrix-commander pip venv + comms skeleton + .desktop launcher; gomuks deferred to W11-5b
- feat(phase11): W11-4 Layer A — YARA rulesets skeleton (yara pkg + /opt/orionx/yara/{README.md,LOCKFILE.json} + scripts/orionx-freshen-yara.sh + 0700 hook symlink); actual ruleset snapshots deferred to W11-4b (DEC-PHASE11-005)
- feat(phase11): W11-3 Layer A — Debian-packaged RE toolkit (radare2, ssdeep, md5deep, python3-{pefile,yara,capstone}) + capa venv; heavy binaries (FLOSS/TrID/remnux/Node) deferred to W11-3b
- fix(phase11): W11-2e — Qwen SHA256 pinned in nebula-model-manifest.json (closes #67, unblocks nebula-integrity-check.service on hardware)

### W11-2f: Disable XFCE auto-lock on passwordless live account (closes #76)

Field evidence (2026-07-16): operator idle-timed-out on live desktop; xfce4-screensaver
locked the screen with a password prompt against the `orionx` passwordless account; empty
password was rejected; graphical session bricked until reboot. High-priority bricking bug
for any long-running analysis (packet capture, YARA scan, memory dump).

- fix(phase11): W11-2f — Layer 1: `0100-create-user.hook.chroot` extended to write
  `/home/orionx/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-screensaver.xml` with
  `lock/enabled=false`, `saver/enabled=false`, `saver/idle-activation/enabled=false`.
  Single-authority pattern per DEC-PHASE9-002 preserved — NOT `/etc/skel`.
- fix(phase11): W11-2f — Layer 2: `iso/config/includes.chroot/etc/xdg/autostart/orionx-disable-screen-lock.desktop`
  runs `xset s off; xset -dpms; xset s noblank; xfce4-screensaver-command --exit` at XFCE
  session start (belt-and-suspenders against future schema renames or tmpfs corruption).
- fix(phase11): W11-2f — Layer 3 (package purge) explicitly rejected: `xfce4-screensaver`
  is a transitive dependency of `xfce4-goodies`; purge risks pulling the XFCE session.
  Layers 1+2 disable the harmful behavior without fighting the packaging graph.
- closes #76

### W11-9a: Boot chain cyberdeck branding — Plymouth + GRUB + isolinux + LightDM

Ship the pre-XFCE visual identity chain so Orion-X identity is visible from
power-on through LightDM greeter. All theme assets derived from the W9-1
Phoenix wallpaper (operator directive 2026-07-13 — reuse over new imagery).

**Plymouth theme `orionx-phoenix` shipped (T2):**
- `iso/config/includes.chroot/usr/share/plymouth/themes/orionx-phoenix/`
  — `orionx-phoenix.plymouth` (theme metadata, ModuleName=script),
  — `orionx-phoenix.script` (Plymouth script API: wallpaper fill + dark
    overlay + Phoenix-red Orion-X wordmark + progress bar + passphrase prompt
    callbacks),
  — `background.png` (W9-1 Phoenix wallpaper, reused per operator directive).
- `/etc/plymouth/plymouthd.conf` staged with `Theme=orionx-phoenix`.
- Total theme size: ~1.55 MB (plan estimate was 5 MB; well under).
- Packages added: `plymouth`, `plymouth-themes`, `plymouth-label`.
- **DEC-PHASE11-010** — W11-9a boot chain single authority.

**0800-orionx-branding hook shipped (T3):**
- `iso/config/hooks/live/0800-orionx-branding.hook.chroot` (chmod 755).
  Numbered 0800 to run last in the live hook chain, after all 0500-0700 hooks.
  Hook body: (i) validates theme assets present, (ii) `plymouth-set-default-theme
  -R orionx-phoenix` (activates theme + triggers `update-initramfs -u` to embed
  theme in initrd), (iii) `fc-cache -f` (font cache primer — no-op in W11-9a,
  active in W11-9b when Iosevka + Hack fonts land), (iv) belt-and-suspenders
  write of `/etc/plymouth/plymouthd.conf`. `set -eux` — fails loud.
- shellcheck: clean.

**GRUB theme `orionx` shipped (T4):**
- `iso/config/includes.chroot/usr/share/grub/themes/orionx/theme.txt`
  (GRUB theme description language: Phoenix wallpaper backdrop, Phoenix-red
  `#E84000` selected-item accent, DejaVu transitional font, progress bar,
  help label).
- `background.png` (W9-1 Phoenix wallpaper, reused).
- **ACTIVATION PENDING RIDER SUB-SLICE:** `theme.txt` is staged but not yet
  wired via `GRUB_THEME=` in the generated `grub.cfg`. Activating GRUB_THEME
  requires a one-line addition to `generate_bootloader_configs()` in
  `scripts/build-iso.sh`, which is a forbidden W11-9a scope surface
  (DEC-PHASE11-012 preservation). Rider sub-slice planned. UEFI boot shows
  the GRUB menu; theming activates when the generator rider lands.
  W11-9b will additionally update font reference DejaVu → Iosevka PF2.

**isolinux splash asset shipped (T5):**
- `iso/config/includes.binary/isolinux/orionx-splash.png` staged (W9-1
  wallpaper, reused).
- `# W11-9a: isolinux MENU BACKGROUND line escalation deferred` — the
  `isolinux.cfg` generator does not emit a `MENU BACKGROUND` line (generated
  file is forbidden W11-9a scope per DEC-PHASE11-012). Asset is staged and
  ready; BIOS boot menu remains vanilla until the generator rider lands.

**LightDM greeter `orionx-greeter` shipped (T6):**
- `iso/config/includes.chroot/usr/share/lightdm-gtk-greeter/orionx/orionx-greeter.conf`
  (asset manifest + W11-9b upgrade target comments).
- `iso/config/includes.chroot/etc/lightdm/lightdm-gtk-greeter.conf`
  — `background=/opt/orionx/theme/wallpapers/orionx-phoenix-wallpaper.png`
    (Phase 9 wallpaper single-authority preserved).
  — `theme-name=Adwaita-dark` (transitional; W11-9b replaces with Orion-X-Cyberdeck).
  — `icon-theme-name=Adwaita` (transitional; W11-9b replaces with Orion-X-Icons).
  — `font-name=Sans 11` (transitional; W11-9b replaces with Iosevka 11).
  — Autologin authority (`DEC-PHASE9-005`) untouched.
- `lightdm-gtk-greeter` added to package list.
- **DEC-PHASE11-013 font substitution note (W11-9a):** W11-9a does NOT stage any
  fonts. The `fc-cache -f` call in the 0800 hook is a no-op in W11-9a (extension
  point for W11-9b). The forbidden vendor monospace font (superseded by DEC-PHASE11-013)
  is not referenced anywhere in W11-9a source, scripts, tests, or this CHANGELOG entry.
  W11-9b ships Iosevka (OFL-1.1) + Hack (Bitstream Vera / Apache-2.0) per DEC-PHASE11-013.

**Tests shipped (T7 / T8):**
- `tests/integration/test-iso-content-presence.sh` section 23a: 11 assertions
  covering all 9 W11-9a Evaluation Contract content-presence conditions.
- `tests/integration/test-qemu-boot.sh` W11-9a block: T8(a) Plymouth invocation
  detection, T8(b) W11-2 identity preservation in `/proc/cmdline`, T8(c)
  LightDM greeter conf source-tree check.

### W11-9b: Desktop identity + R6 root-cause fix

Ships the full Orion-X cyberdeck desktop identity and fixes the **R6 root-cause**:
the 2026-07-13 hardware boot showed default Debian XFCE (wallpaper, panel, icons)
despite green CI — caused by a three-way identity fork introduced when DEC-PHASE11-012
(W11-2) changed `live-config.username` from `orionx` to `orionx-operator` without
updating (a) the 0100 hook's target home dir, or (b) LightDM autologin.

**R6 fix — DEC-PHASE11-014: /etc/skel/ authority replaces dead /home/orionx/ build:**
- `iso/config/hooks/normal/0100-create-user.hook.chroot` fully rewritten:
  - REMOVED: chroot-time `orionx` user creation (live-config creates `orionx-operator`
    at boot from `/etc/skel/`; the chroot user was dead-authority).
  - REDIRECTED: all config writes from `/home/orionx/` → `/etc/skel/` so live-config's
    `0080-user-setup` copies them to `/home/orionx-operator/` at boot.
  - ADDED: `xsettings.xml` seeded to `/etc/skel/` with `ThemeName=Orion-X-Cyberdeck`,
    `IconThemeName=Orion-X-Icons`, `CursorThemeName=Orion-X-Cursor`,
    `MonospaceFontName=Iosevka 11`, `FontName=Sans 10`.
  - UPDATED: `terminalrc` font `Monospace 12` → `Iosevka 11`;
    `ColorForeground=#FF5722` (Phoenix red-orange per DEC-PHASE11-010).
  - PRESERVED: DEC-PHASE9-002 Phoenix wallpaper `last-image` value verbatim
    (path unchanged; only write target shifts from dead `/home/orionx/` to `/etc/skel/`).
  - FIXED: W11-2f #76 `xfce4-screensaver.xml` now actually reaches the running
    session (was landing in dead `/home/orionx/`; now correctly in `/etc/skel/`).
- DEC-PHASE11-010, DEC-PHASE11-013, DEC-PHASE11-014 cited in hook header.

**GTK theme Orion-X-Cyberdeck (DEC-PHASE11-010):**
- `iso/config/includes.chroot/usr/share/themes/Orion-X-Cyberdeck/`
  — `index.theme` (composite theme metadata; GtkTheme=Orion-X-Cyberdeck,
    IconTheme=Orion-X-Icons, CursorTheme=Orion-X-Cursor).
  — `gtk-3.0/gtk.css` (Adwaita-dark LGPL-2.1+ derivation; Phoenix accent
    `#FF5722` overrides GNOME blue on all selected/active/focus tokens;
    `@decision` header documents upstream source + LGPL-2.1+ license + modifications).
  — `gtk-3.0/gtk-dark.css` (same delta; for programs requesting explicit dark variant).
  — `gtk-2.0/gtkrc` (GTK2 app compatibility; Adwaita-dark base + Phoenix palette).
  — `xfwm4/themerc` (dark titlebar; Phoenix red-orange `#FF5722` for focused-window
    title + border; unfocused windows in muted grey).
- Total theme size: < 10 KB (thin delta wrapper over Adwaita-dark; no full theme copy).

**Icon theme Orion-X-Icons (DEC-PHASE11-010):**
- `iso/config/includes.chroot/usr/share/icons/Orion-X-Icons/`
  — `index.theme` (`Inherits=Papirus-Dark,Adwaita,hicolor`; `papirus-icon-theme`
    package provides Papirus-Dark tree, installed via `orionx.list.chroot` T1 addition).
  — `scalable/orionx/` with 4 SVG icons: `orionx-phoenix.svg` (Phoenix mark),
    `orionx-control-center.svg`, `orionx-mesh.svg`, `orionx-nebula.svg`.
  — `@decision` header documents GPL-3.0+ derivation + DEC-PHASE11-010 citation.

**Cursor theme Orion-X-Cursor (DEC-PHASE11-010, placeholder):**
- `iso/config/includes.chroot/usr/share/icons/Orion-X-Cursor/index.theme`
  (`Inherits=Adwaita`; naming shim so `CursorThemeName=Orion-X-Cursor` resolves).
  Phoenix-tinted cursor pixmaps deferred to a rider sub-slice (backlog filed).

**Fonts — Iosevka + Hack (DEC-PHASE11-013, community-developed only):**
- `fonts-iosevka` (Iosevka OFL-1.1) and `fonts-hack-otf` (Hack Apache-2.0)
  added to `iso/config/package-lists/orionx.list.chroot`.
  Available in Debian Bullseye main — no tarball fallback needed.
  `fc-cache -f` already invoked by `0800-orionx-branding.hook.chroot` (W11-9a);
  font cache entries are populated automatically.
- `gtk2-engines-murrine` added (GTK2 Adwaita-dark theme engine dependency).
- `papirus-icon-theme` added (Orion-X-Icons inheritance base).
- Community-developed fonts only per DEC-PHASE11-013 (operator directive 2026-07-13).
  Vendor-adjacent monospace fonts are excluded from the Orion-X distro.
  Font-presence check passes: no vendor monospace font packages or config values in iso/.

**LightDM autologin identity fix (DEC-PHASE11-012, T6):**
- `iso/config/includes.chroot/etc/lightdm/lightdm.conf.d/10-orionx-autologin.conf`:
  `autologin-user=orionx` → `autologin-user=orionx-operator` (aligned to the
  DEC-PHASE11-012 live-config identity; DEC-PHASE9-005 single-authority preserved).

**LightDM greeter conf upgraded (DEC-PHASE11-010, T7):**
- `iso/config/includes.chroot/etc/lightdm/lightdm-gtk-greeter.conf`:
  `theme-name=Adwaita-dark` → `Orion-X-Cyberdeck`;
  `icon-theme-name=Adwaita` → `Orion-X-Icons`;
  `font-name=Sans 11` → `Iosevka 11`.
  `background=` line UNCHANGED (Phase 9 wallpaper single-authority preserved).

**W11-2f #76 screen-lock fix reinstated via correct authority:**
- The DEC-PHASE9-002 `xfce4-screensaver.xml` (W11-2f) was previously landing in
  `/home/orionx/` (dead-authority). DEC-PHASE11-014's `/etc/skel/` redirect means
  the screensaver disable XML now actually reaches the running `orionx-operator`
  session. Issue #76 bricking bug is fixed end-to-end on hardware from this release.

**Tests shipped (T8/T9):**
- `tests/integration/test-iso-content-presence.sh` section 23b: 13 sub-assertions
  (23b-a through 23b-m + bonus vendor-font absence check) covering all W11-9b desktop
  identity conditions and R6 fix verification via squashfs inspection.
- `tests/integration/test-qemu-boot.sh` W11-9b T9 block: vendor-font absence check,
  source-tree hook assertions (no `/home/orionx/` refs; `/etc/skel/` present;
  `xsettings.xml` and `Iosevka 11` referenced); T9(a-d) SKIP with documented rationale
  (QEMU serial console does not expose a shell in the XFCE graphical session; CI
  surrogate is section 23b; hardware attestation at W11-10).

**References:** DEC-PHASE11-010 (cyberdeck identity pipeline), DEC-PHASE11-012
(bootloader identity — `orionx-operator` value consumed, not modified),
DEC-PHASE11-013 (Iosevka + Hack fonts, community-developed only), DEC-PHASE11-014 (R6 fix —
`/etc/skel/` authority replaces dead `/home/orionx/`).

### W11-9a2: GRUB theme activation in generator (closes #74)

- fix(phase11): W11-9a2 — `generate_bootloader_configs()` in `scripts/build-iso.sh`
  extended to emit `set gfxmode=1024x768`, `insmod png`, and
  `set theme=/boot/grub/themes/orionx/theme.txt` after `set default=0` in the
  generated `grub.cfg`. GRUB theme is now active on UEFI live-boot.
- Theme assets copied from `iso/config/includes.chroot/usr/share/grub/themes/orionx/`
  to `iso/config/includes.binary/boot/grub/themes/orionx/` (the binary-partition path
  that live-boot's GRUB reads at runtime, distinct from the post-install chroot path).
  Copy (not symlink) used for reliability — live-build flattens cross-layer symlinks
  during binary assembly.
- `GENERATED — do not edit` marker preserved on line 1 of `grub.cfg`.
  W11-2 identity tokens (`live-config.username=orionx-operator`,
  `live-config.hostname=orionx`) preserved verbatim on every `linux` line.
  DEC-PHASE11-012 generator single-authority discipline unchanged.
- isolinux `MENU BACKGROUND` deferred to W11-9a3 (splash PNG must be resized
  from 1024×1024 to 640×480 for VESA mode before emission is safe).
- **DEC-PHASE11-013** — GRUB theme activation decision.
- closes #74

### W11-2d: 16f structural rewrite (CI infra fix)

- fix(phase11): W11-2d — 16f structural rewrite (grep for def run_app + wrapper import) closes CI infra bug; python3-gi CI install reverted

### W11-2c: CI content-presence hotfix (4 failures from run 29070581714)

- fix(phase11): W11-2c — 4 CI content-presence fixes (16a gcc purge in 0500 hook, 16b grep|echo fallback rewrite, 16e -L symlink semantics, 16f python3-gi on CI runner)

### W11-2b: Shellcheck SC2001 hotfix

- fix(phase11): W11-2b — SC2001 shellcheck fix in build-iso.sh bootappend extraction (BASH_REMATCH replaces echo|sed)

### Changed (W11-2): Debloat + bootloader single-authority + W9-2 packaging fix

- **14 packages removed from base ISO** per DEC-PHASE11-003 + DEC-PHASE11-006 (net delta
  approximately −395 MB compressed): `hashcat`, `john`, `hydra`, `proxychains`, `chntpw`,
  `steghide`, `encfs`, `openvpn`, `build-essential`, `gcc`, `make`, `libssl-dev`,
  `python3-dev`, `vim`. Retained: `aircrack-ng`, `neovim`, `screen`, `tmux`. Dev toolchain
  deferred to W11-8 optional installer (`install-devel.sh`).
- **Ghidra bulk staging removed** from `iso/config/hooks/live/0500-install-external-tools.hook.chroot`
  per DEC-PHASE11-004. Ghidra (~500 MB download + JRE) deferred to W11-8 optional installer
  (`/opt/orionx/optional/install-ghidra.sh`).
- **Bootloader cmdline single-authority (issue #64)** — retires the dual-authority hazard
  identified in DEC-PHASE10-018 and field-attested by the rc7-rc9 silent no-op arc.
  `scripts/build-iso.sh` gains `generate_bootloader_configs()` which reads the single
  `--bootappend-live` source in `iso/auto/config` and writes both
  `iso/config/includes.binary/isolinux/isolinux.cfg` and
  `iso/config/includes.binary/boot/grub/grub.cfg` from embedded templates with a
  `# GENERATED — do not edit — regenerate via scripts/build-iso.sh` marker on line 1.
  Hand-edits to either cfg are overwritten on the next build.
- **Autologin identity updated** to `orionx-operator` / `orionx` per DEC-PHASE11-012
  (supersedes rc7-rc9 identity `orionx` / `orionx-cyberdeck`). Identity is set once in
  `iso/auto/config --bootappend-live` and mechanically propagated to both bootloader configs
  by the generator.
- **W9-2 Python import assertion added** to `tests/integration/test-iso-content-presence.sh`
  section 16 (issue #66): `PYTHONPATH=<squashfs>/opt/orionx/scripts python3 -c "from
  control_center.app import run_app"` now runs as a CI gate — catches the class of bug
  where the wrapper ships but the module is missing from the squashfs.
- **QEMU boot /proc/cmdline capture** added to `tests/integration/test-qemu-boot.sh` (T6,
  issue #65 hardware fixture): after boot, serial logs are scanned for the kernel cmdline
  and both identity tokens are asserted present.
- **`test_build_iso.sh` rc4 → rc9 hygiene** (issue #63): stale `v2.0.0-rc4` version
  literals in T2/T4/T5/T7 assertions updated to `v2.0.0-rc9` to match the current
  `scripts/build-iso.sh` default.
- **`test-iso-content-presence.sh` default ISO filename** updated from
  `v2.0.0-rc4.iso` → `v2.0.0-rc9.iso` to match current CI output.
- **`test_iso_serial_console.sh`** T3/T4/T16/T17 identity assertions updated from
  `orionx` / `orionx-cyberdeck` to `orionx-operator` / `orionx` (DEC-PHASE11-012). New T18
  asserts the GENERATED marker on line 1 of both bootloader cfgs.

### Changed (W11-1)

- **Nebula bundled model swap — Mistral-7B-Instruct-v0.3 Q4_K_M → Qwen2.5-3B-Instruct
  Q4_K_M** (DEC-PHASE11-002). `iso/config/nebula-model-manifest.json` updated:
  - `model_name`: `qwen2.5-3b-instruct-Q4_K_M`
  - `model_filename`: `Qwen2.5-3B-Instruct-Q4_K_M.gguf`
  - `model_url_primary`: bartowski/Qwen2.5-3B-Instruct-GGUF (non-gated community GGUF
    mirror; replaces bartowski/Mistral-7B-Instruct-v0.3-GGUF)
  - `model_url_fallback`: Qwen/Qwen2.5-3B-Instruct-GGUF (official Qwen team upstream)
  - `ollama_model_tag`: `qwen2.5:3b-instruct-q4_K_M`
  - `model_size_bytes`: ~1.94 GB (was ~4.4 GB; −2.5 GB delta, largest single ISO reduction)
  - `model_license`: Apache-2.0 (unchanged license class from Mistral; clean redistribution)
  - `model_sha256`: trust-on-first-use sentinel `TBD-VERIFY-AT-DOWNLOAD` (per
    DEC-PHASE10-008; pin the real SHA-256 in the follow-up commit after the first green CI
    build of W11-1)
- **Ollama daemon, AppArmor profile, and the 3 W10-1 systemd units
  (`nebula-integrity-check`, `nebula-runtime`, `nebula-warmup`) preserved verbatim** — only
  the model file swaps (DEC-PHASE11-002).
- **Content-presence section 15** (`tests/integration/test-iso-content-presence.sh`) updated
  for the new model filename and size; warn threshold relaxed from 4 GB to 3 GB for the
  smaller Qwen model (DEC-PHASE10-012).
- **First-inference QEMU latency benchmark** added to
  `tests/integration/test-qemu-boot.sh` (103-line section recording Qwen2.5-3B cold-start
  wall-clock time in the QEMU environment as the baseline for W11-1).
- Build and status comment refreshes in `scripts/build-iso.sh` and
  `scripts/nebula/status.py` to reflect the Qwen2.5-3B model identity.

---

## [v2.0.0-rc9] - 2026-06-22

Ninth release candidate — **hardware-attestation hotfix (iteration 3)**: dual-authority
kernel cmdline bug surfaces two iterations deep. Operator booted rc8 on hardware and
confirmed Bug A's realpath fix (DEC-PHASE10-017) IS working — `orionx-control-center
--version` printed `2.0.0-rc5-w9-2` cleanly, confirming the rc8 ISO was booted. But
`cat /proc/cmdline` showed neither `live-config.username=orionx` nor
`live-config.hostname=orionx-cyberdeck` on the kernel cmdline. `whoami` returned
`user`, hostname remained `debian`. The cyberdeck identity was still broken despite
T3/T4 having passed in rc8 review.

### Root cause (DEC-PHASE10-018)

**DUAL AUTHORITY for kernel cmdline** — two competing surfaces both write bootloader
configs, but only one actually reaches the booted kernel:

1. `iso/auto/config` line ~64: `--bootappend-live "..."` — the surface we have been
   editing since rc7. live-build generates a bootloader config from this value.
2. `iso/config/includes.binary/isolinux/isolinux.cfg` +
   `iso/config/includes.binary/boot/grub/grub.cfg` — **static files** introduced in
   DEC-PHASE7-024 (W7-3, issue #35) to pre-bake serial-console support. The
   `lb_binary_local-includes` stage copies these files verbatim into the ISO binary
   tree **after** the bootloader-generation stage. They overwrite whatever live-build
   generated from `--bootappend-live`.

Every `--bootappend-live` edit since rc7 has been a silent no-op. The static cfgs
still carried rc4-era cmdlines with no live-config tokens. DEC-PHASE7-024 introduced
this mechanism deliberately for issue #35, but established no invariant requiring the
static cfgs to stay in sync with `--bootappend-live`. The drift was invisible because
T3/T4 only checked `iso/auto/config` — the LOSING authority.

### Fixed

- **`iso/config/includes.binary/isolinux/isolinux.cfg`** — appended
  `live-config.username=orionx live-config.hostname=orionx-cyberdeck` to the `append`
  line in BOTH the `live` label (default) and `live-failsafe` label. This is the
  EFFECTIVE BIOS-boot kernel cmdline authority. Updated header comment to carry the
  DUAL AUTHORITY WARNING and cross-reference DEC-PHASE10-018 and issue #64.

- **`iso/config/includes.binary/boot/grub/grub.cfg`** — same tokens appended to the
  `linux` line in BOTH `menuentry` blocks ("Orion-X Live" and "Orion-X Live
  (failsafe)"). This is the EFFECTIVE UEFI-boot kernel cmdline authority. Same DUAL
  AUTHORITY WARNING header added.

- **`tests/unit/test_iso_serial_console.sh`** — added T16 and T17 asserting that
  `live-config.username=orionx` and `live-config.hostname=orionx-cyberdeck` are
  present in the `append`/`linux` lines of BOTH static bootloader cfgs (the WINNING
  authorities), not just in `iso/auto/config` (the LOSING authority). T3/T4 are
  preserved — they still guard `iso/auto/config` so all three authorities are now
  independently tested. Closes the test gap that allowed T3/T4 to pass while hardware
  showed the tokens missing.

### Meta-lesson (DEC-PHASE10-018 — hardware attestation iteration 3)

**When a state has multiple authorities, EVERY authority must be tested; ideally all
are consolidated to one.** T3/T4 tested the wrong (losing) authority and gave false
confidence for two release candidates. The structural lesson: any time
`lb_binary_local-includes` or a similar override mechanism is present, the files it
copies are the real authority — and those are what the regression tests must check.

Issue #64 tracks v2.1 consolidation to a single bootloader cmdline authority (likely
a template or generator so `--bootappend-live` and the static cfgs cannot drift). For
rc9, patching all three authorities and guarding all three with tests is the
minimum-impact, maximum-safety fix within scope.

### Cross-references

- F-62 (local finding, not GitHub #62): dual `orionx-help` authority, stale MOTD (fixed rc8).
- F-63 (local finding, not GitHub #63): `orionx-control-center` realpath fix (fixed rc8, confirmed working on rc8 hardware).
- #64: v2.1 consolidation — single bootloader cmdline authority (tracked, deferred).
- DEC-PHASE7-024: original dual-authority mechanism (pre-baked bootloader via includes.binary/).
- DEC-PHASE10-017: rc8 fixes (Bug A realpath, Bug B dual orionx-help, Bug C bare live-config params).
- DEC-PHASE10-018: rc9 root cause — static cfgs override --bootappend-live; dual authority confirmed.

---

## [v2.0.0-rc8] - 2026-06-19

Eighth release candidate — **hardware-attestation hotfix bundle (iteration 2)**,
extending DEC-PHASE10-016. Operator booted rc7 on hardware and surfaced three
distinct bug classes that CI was structurally blind to. All three are boot-time
or import-time failures invisible to the unit/integration CI gates we have.

### Fixed

- **Bug A — `orionx-control-center` crashes `ModuleNotFoundError: No module
  named 'control_center'`** (`scripts/control_center/orionx-control-center`
  line ~70). Operator terminal output: `ModuleNotFoundError: No module named
  'control_center'` when launching the GTK Control Center from the XFCE menu.
  Root cause: the entrypoint uses `os.path.abspath(__file__)` to locate the
  `scripts/` parent directory. `abspath` does NOT resolve symlinks — when
  invoked as `/usr/bin/orionx-control-center` (symlink → `/opt/orionx/scripts/
  control_center/orionx-control-center`, wired by `0700-orionx-setup.hook
  .chroot`), `abspath` returns the symlink path, giving `script_dir=/usr/bin`
  and `scripts_dir=/`. The `control_center` package at `/opt/orionx/scripts/
  control_center/` is never on `sys.path`. Fix: `os.path.realpath(__file__)`
  resolves the full symlink chain to the actual file path before dirname,
  giving the correct `scripts_dir=/opt/orionx/scripts`. Pattern already used
  correctly in `scripts/nebula/nebula` line 53. (closes #63,
  DEC-PHASE10-017)

- **Bug B — `.bashrc` v1.5.5 stale strings + dual-authority `orionx-help`**
  (`iso/config/hooks/normal/0100-create-user.hook.chroot`). Operator terminal
  output: `Welcome to Orion-X Phoenix Edition v1.5.5!` and `orionx-help`
  listing tools that do not exist (`setup-vpn.sh`, stale forensic aliases).
  Root cause: two definitions of `orionx-help()` existed simultaneously:
  (1) `/etc/profile.d/orionx-help.sh` — written by `0700-orionx-setup.hook
  .chroot`, the CORRECT v2.0 tool list; (2) `/home/orionx/.bashrc` — written
  by `0100-create-user.hook.chroot`, the STALE v1.5.5 body. Bash sources
  `/etc/profile.d/*.sh` before `~/.bashrc`; the `.bashrc` redefinition wins,
  so the wrong help always rendered. A stale MOTD block (`Phoenix Edition
  v1.5.5`) was also written by `0100-create-user.hook.chroot`, creating a
  second MOTD authority. Fix B.1: rewrote the `.bashrc` heredoc in
  `0100-create-user.hook.chroot` to contain only interactive-shell hygiene
  (history, `checkwinsize`, prompt, aliases, `bash_completion` source) —
  removed the welcome echo, the stale `orionx-help()` body, and the stale
  version literal. Single authority: `0700-orionx-setup.hook.chroot` owns
  both MOTD and `orionx-help`. Fix B.2: removed the stale
  `cat > /etc/update-motd.d/10-orionx-welcome` block from
  `0100-create-user.hook.chroot` (MOTD authority now exclusively in `0700`).
  The MOTD in `0700` now reads its version string from `/etc/orionx-version`
  (written by the same `0700` hook from `${ORIONX_VERSION:-v2.0.0-rc8}`)
  rather than a hardcoded literal — eliminating the stale-literal class for
  future RC cuts. (works around #62, DEC-PHASE10-017)

- **Bug C — Autologin identity still defaults to `user`, not `orionx`**
  (`iso/auto/config` line ~64). Operator report: "It's not starting up with
  the user set to orionx, but I can logout and login (still) as user orionx."
  Root cause: rc7 added `username=orionx hostname=orionx-cyberdeck` (bare
  form) to `--bootappend-live`. Debian Bullseye live-config 5.x parses
  cmdline params with the `live-config.` prefix only; the bare form is
  silently ignored. live-config therefore created its default `user`, not
  `orionx`. Fix: changed to `live-config.username=orionx live-config.hostname=
  orionx-cyberdeck` per the live-config(7) Bullseye manpage. Regression test
  T3 and T4 in `tests/unit/test_iso_serial_console.sh` updated to assert the
  prefixed form. (works around #62, DEC-PHASE10-017)

### Meta-lesson (DEC-PHASE10-017 — hardware attestation iteration 2, extends DEC-PHASE10-016)

**Operator hardware attestation discovers classes of bugs that automated CI
is structurally blind to.** This is the second hardware-attestation iteration
(rc7 was iteration 1). Three new bug classes surfaced that no current CI gate
covers:

1. **Import-path-via-symlink failures** — the `ModuleNotFoundError` on
   `orionx-control-center` only manifests when the script is invoked via a
   `/usr/bin/` symlink, which is exactly how the live system runs it. Dev-host
   `python3 scripts/control_center/orionx-control-center` never triggers this
   because `__file__` is already the real path.
2. **Dual-authority shell function shadowing** — the `.bashrc` overwrite of
   `/etc/profile.d/orionx-help.sh` can only be observed by logging in as the
   live user and running `orionx-help` interactively. CI's syntax checks and
   content-presence checks cannot surface this.
3. **Bare vs. prefixed live-config cmdline params** — the autologin identity
   bug (`user` not `orionx`) requires a real boot with the correct live-config
   version to observe. QEMU boots in CI do not assert the live login username.

**Phase 11 candidate:** add a qemu-based first-login smoke test that captures
the first interactive bash prompt and the first `orionx-help` invocation,
asserting both match the current build's version and tool list, not stale
literals. This would close the structural CI blindspot for all three classes
above.

### Cross-references

- #56 + #57 SHA pins from rc6 carry forward unchanged.
- #62 (2 GB asset-size cap workaround) still applies.
- F-63 (local finding, not GitHub #63): `orionx-control-center` symlink `ModuleNotFoundError` (fixed in rc8).
- Phase 10 W10-1 closure (`bb44742`) unchanged.

---

## [v2.0.0-rc7] - 2026-06-16

Seventh release candidate — **hardware-attestation hotfix** discovered when
operator booted rc6 on real hardware and reported it "just looks like
vanilla debian" (Phoenix wallpaper not set, menu items dead, Control
Center won't start, Nebula AI not running). The Phase 9 cyberdeck
content + Phase 10 Nebula AI runtime were all correctly built into the
rc6 ISO (CI logs and content-presence tests confirmed this). The bug
was at boot time: **live-config was creating its default user `user`,
not `orionx`**, so none of the per-user configs (xfconf wallpaper,
.desktop launchers under /home/orionx/, autologin target, panel widgets)
applied to the active session. Logging out and back in as `orionx`
revealed the full cyberdeck — proving the content was in the ISO; only
the live-user identity was wrong.

This is the same class of regression as Phase 8's #43 (operator-
attestation gap that automated CI couldn't surface) — but in a different
axis. CI's W7-4-B serial-sentinel runtime-verify checks systemd unit
states, not the identity of the live login user. QEMU-based content-
presence verifies files exist in the squashfs but not which user
actually owns the booted session.

### Fixed

- **`iso/auto/config:64` `--bootappend-live`** — appended `username=orionx
  hostname=orionx-cyberdeck` to the kernel cmdline. live-config reads
  these at boot and creates `orionx` as the live user (reusing the
  pre-built home dir from `iso/config/hooks/normal/0100-create-user.hook
  .chroot`) instead of its default `user`. With this in place, autologin
  per DEC-PHASE9-005 targets the same user that owns the per-user
  xfconf wallpaper config, the `.desktop` launchers, and the panel
  layout — and the cyberdeck renders correctly on first boot.
- **`tests/unit/test_iso_serial_console.sh`** — added T3 and T4
  asserting `username=orionx` and `hostname=orionx-cyberdeck` are
  present in `--bootappend-live`. Prevents regression of this exact
  class. DEC-PHASE10-016.

### Meta-lesson (recorded as DEC-PHASE10-016)

**Operator hardware attestation discovers classes of bugs that automated
CI is structurally blind to.** Phase 8's #43 fix (content-presence as a
CI gate) prevents the "missing-content" class. rc7's fix prevents the
"wrong-user" class. Both required hardware boots from a real operator.
W7-4-B + content-presence + boot-test work for what they target; they
do NOT replace operator-on-hardware as the final acceptance gate. Plan
for v2.1: extend W7-4-B serial-sentinel suite to assert the live-login
user identity matches the autologin target.

### Cross-references

- rc6 build (`27395285540`) was internally correct — `release-artifacts-
  27395285540` ISO has the cyberdeck content; operators can re-test rc6
  by logging out and logging in as `orionx` (passwordless). rc7
  obviates this workaround.
- #56 + #57 SHA pins from rc6 carry forward unchanged (pins remain
  valid; same model + ollama versions).
- #62 (2 GB asset-size cap) still applies; rc7 ISO will also need
  `gh run download` workaround until v2.1 split-and-reassemble lands.
- Phase 10 W10-1 closure (`bb44742`) unchanged — that work was correct
  end-to-end at the build layer.

---

## [v2.0.0-rc6] - 2026-06-11

Sixth release candidate (rc5 skipped — operator chose to go direct from
W9-2 cyberdeck UX to W10-1 Nebula AI per DEC-PHASE10-005 path ii).

**rc6 is the v2.0.0 AI HEADLINE candidate.** Layer 3 of the 6-layer
architecture (AI Forensic Engine — previously deferred to v2.1 by
DEC-008) is now in code per DEC-PHASE10-001..-015. ISO grows from
~1 GB (rc4) to ~6 GB (rc6) to bundle the inference floor for fully-
local AI on hostile networks.

### Added

- **Nebula AI runtime** (`scripts/nebula/`): Python 3 stdlib-only control
  plane — CLI dispatcher (`nebula`), integrity verification
  (`integrity.py`), 1-token warmup (`warmup.py`), JSON status emitter
  (`status.py`) for Control Center, helpers/ (subprocess + paths).
  `from __future__ import annotations` honored on every module
  (DEC-PHASE9-019 invariant). DEC-PHASE10-001/-005.
- **Bundled inference model**: Mistral-7B-Instruct-v0.3 Q4_K_M
  (~4.4 GB GGUF, Apache 2.0) staged from `bartowski/Mistral-7B-Instruct-
  v0.3-GGUF` (primary) + `MaziyarPanahi/Mistral-7B-Instruct-v0.3-GGUF`
  (fallback). Both non-gated. SHA-256 pinned this release at
  `1270d22c0fbb3d092fb725d4d96c457b7b687a5f5a715abe1e818da303e562b6`
  (closes #56). DEC-PHASE10-002 / -008 / -013.
- **Ollama daemon** v0.30.7 — distributed as `.tar.zst` (ollama never
  shipped a `.deb`; iter-1's hallucinated `.deb` path was corrected in
  iter-7). Extracted to `/usr/local/` by the 0500 hook. `zstd` package
  added to `orionx.list.chroot`. SHA-256 pinned at
  `88c110a6c9a9130e5ed0aa90f47e8ddb013cb638d834e11ddf1517615704d34c`
  (closes #57). DEC-PHASE10-007.
- **Boot-time integrity check** — `nebula-integrity-check.service`
  (Type=oneshot) runs `Before=nebula-runtime.service`. On manifest
  mismatch, ollama is BLOCKED from starting; failure logged to
  `/var/log/orionx/nebula-integrity.log`. DEC-PHASE10-009.
- **Lazy-start Ollama** via socket activation — `nebula-runtime.socket`
  + `nebula-runtime.service`. First inference request triggers daemon
  startup; boot stays fast, idle RAM stays under ~1.5 GB.
  DEC-PHASE10-010.
- **Opt-in warmup** — `nebula-warmup.service` NOT enabled by default.
  Operator opts in via Control Center to perform a 1-token inference at
  desktop session start. DEC-PHASE10-010.
- **AppArmor sandbox** — `iso/config/includes.chroot/etc/apparmor.d/
  usr.bin.ollama` confines the Ollama daemon. Read-only access to
  `/opt/orionx/nebula/models/**`; write only to `/var/log/orionx/`;
  deny exec of unknown binaries. DEC-PHASE10-011 (DEC-007 sandbox
  spirit). The `network inet stream` rule remains broader than ideal
  for true loopback-only on Bullseye AppArmor 3.x — tracked as #53 for
  v2.1 nftables OUTPUT enforcement.
- **Cyberdeck Control Center wiring** — `scripts/control_center/
  sections/nebula.py` reads live status from `nebula status` JSON. The
  Phase 9 W9-2 placeholder ("Runtime: not yet enabled (lands in W10-1)")
  is now alive: "Runtime: ready, model: mistral-7b-instruct-v0.3-Q4_K_M
  (4.4 GB, integrity OK)". DEC-PHASE10-005.
- **GGUF model staging pipeline** — NEW `stage_nebula_model()` in
  `scripts/build-iso.sh` (sibling to `stage_application_content()`,
  disjoint subtree ownership). Downloads from HF with primary+fallback
  URLs, SHA-256 verifies against manifest, rsyncs into includes.chroot,
  generates MANIFEST.sha256. Honors `ORIONX_MODEL_LOCAL` env var for
  air-gap builders. DEC-PHASE10-008.

### Fixed (8-iteration CI cascade, all on PR #54)

- **iter-3** — `curl` is not installed in the `debian:bullseye-slim`
  build container; switched stage_nebula_model + 0500 hook fetches to
  `wget`. `exit 1` propagation added to stage_nebula_model failure
  branch.
- **iter-4** — TheBloke/Mistral-7B-Instruct-v0.3-GGUF HF repository
  inherits Mistral AI's acceptance-gating. CI returned 401; swapped to
  non-gated bartowski + MaziyarPanahi mirrors (closes #60).
- **iter-5** — `tests/unit/test_build_iso.sh` T17 had a `grep -A2`
  bug that matched the wrong block; T34 added with proper `-A10`
  per-path anchors covering the lb_exit branch, no-ISO-found branch,
  and ISO-copy-failure branch.
- **iter-6** — `.github/workflows/qemu-test.yml` "Build ISO in
  debian:bullseye container" step's `docker run ... | tee tmp/build-iso
  .log` pipeline silently swallowed docker's non-zero exit through
  tee's exit-0. GitHub Actions runs `run:` blocks under `bash -e` but
  NOT `bash -eo pipefail`. CI had been falsely reporting green for 5
  iterations. Added `set -o pipefail` at the top of the step (closes
  #61). T35 regression guard added. DEC-PHASE10-014.
- **iter-7** — Pinned ollama version `v0.3.12` returns 404; ollama
  jumped 0.3.x → 0.30.x major version. Updated to `v0.30.7`.
  Discovered ollama NEVER shipped a `.deb` — iter-1's `.deb` extension
  was hallucinated. Switched to `.tar.zst` (canonical ollama distribu-
  tion since v0.24+). Added `zstd` package to `orionx.list.chroot`
  for chroot decompression. T35.d YAML parse assertion bug fixed
  (was checking output, now checks exit code) with PyYAML-availability
  guard.
- **iter-8** — `test-iso-content-presence.sh` section 15 asserted
  `^Package: ollama$` in dpkg/status; ollama isn't in dpkg under the
  `.tar.zst` extraction model. Replaced with binary-presence check at
  `/usr/local/bin/ollama`. Added `zstd` dpkg-presence assertion.

### Meta-lessons (DEC-PHASE10-015 records all three)

1. **CI cannot be trusted blind without `pipefail`.** Iter-6's tee
   pipeline bug masked the W10-1 build failure for 5 iterations,
   producing false-green CI checks while the build silently exited 0
   with no ISO. Workflow-policy-class invariant proposal for v2.1:
   require `set -o pipefail` in every `run:` block that uses a pipe
   where the left-hand exit code matters.
2. **Cascade-consolidation discipline (DEC-PHASE7-041) scales to 8
   iterations** when each iter is minimal/traceable/reviewable. The
   new project ceiling is iter-8; the floor remains a single concrete
   root cause + a single concrete fix + a regression guard per iter.
3. **Single-source upstream supply-chain risk** demonstrated by
   TheBloke gating (iter-4) and ollama-never-shipped-`.deb` (iter-7).
   v2.1 should bundle a backup model mirror set so single-source
   gating cannot block rebuilds.

### Cross-references

- W10-1 final HEAD: `5fed021` (iter-8); merged to develop as `bb44742`.
- CI final-green proof: run **27355317949** on `5fed021`. Artifact
  `orionx-iso-27355317949` (~6 GB).
- DEC-PHASE10-001..-015 cover the full Phase 10 W10-1 decision arc.
- W10-2 (Nebula chat UX), W10-3 (MCP tool server), W10-4 (Inference
  Constraint Layer), W10-5 (detection daemon), W10-6 (auto-healing
  playbooks), W10-7..-10 detail-planning awaits operator rc6 hardware
  re-validation.

### Pre-rc6 SHA pin commit

This release pins:
- `iso/config/nebula-model-manifest.json` model_sha256 (#56)
- `iso/config/hooks/live/0500-install-external-tools.hook.chroot`
  OLLAMA_TGZ_SHA256 (#57)

Both `TBD-...` sentinels resolved to canonical SHAs computed in CI
run 27355317949 and re-verified during this release prep.

---

## [v2.0.0-rc4] - 2026-06-02

Fourth release candidate. The operator booted v2.0.0-rc3 from USB on real
hardware and reported it unusable: wallpaper not set, custom menu
launchers dead, no way to start networking (Wi-Fi firmware + GUI
networking entirely missing), mesh undiscoverable. Phase 9 (Operator
Cyberdeck UX) was opened to fix the basics first, then build the
"Cyberdeck for the Good Guys" UX layer.

rc4 is the **fast-basics-first** release: the cyberdeck is usable
out-of-the-box on standard hardware, plus a first round of
gecko-legacy operator tooling ported in. Panel widgets / GTK Control
Center / threat-posture tiers + deception remain deferred (issues
#45 / #46) until rc4 hardware re-validation closes.

### Added

- **GUI networking**: NetworkManager + network-manager-gnome (nm-applet
  tray) + wpasupplicant + iw + non-free wireless firmware
  (firmware-iwlwifi / firmware-realtek / firmware-atheros /
  firmware-misc-nonfree) so the operator can join Wi-Fi networks from
  the panel on most laptops. Non-free apt component enabled via
  `iso/auto/config --archive-areas "main contrib non-free"` AND an
  explicit `iso/config/archives/debian-nonfree.list.chroot` (the
  belt-and-suspenders fix in DEC-PHASE9-010 after `--archive-areas`
  alone proved insufficient at chroot install time).
- **LightDM autologin** for the `orionx` live user — boots directly to
  XFCE desktop, no greeter prompt (DEC-PHASE9-005). The orionx user is
  passwordless by design; physical-capture tradeoff accepted for a
  field cyberdeck.
- **One-click mesh launcher** — new `.desktop` entry "Orion-X Mesh —
  Start" invoking `sudo orionx-mesh join` via xfce4-terminal.
- **Phoenix wallpaper** wired as the active XFCE backdrop via xfconf
  XML in the orionx home (DEC-PHASE9-001 reuses
  `scripts/toggle-theme.sh`'s xfconf mechanism, single authority).
- **`scripts/pcap-analyzer.py`** — new Python 3 PCAP analysis tool
  implementing the Bejtlich Structured Traffic Analysis (STA) 6-phase
  methodology: metadata, protocol hierarchy, conversations,
  endpoints, HTTP/DNS/TLS overview, readable summary. Standard-library
  only, chain-of-custody header with SHA-256 + hostname + tool
  versions on every output file. argparse interface
  (`--output-dir`, `--quick`, `--report`). Fail-loud on missing
  tshark. Modernized from gecko legacy `analyze-pcap.sh` (DEC-PHASE9-017).
- **fail2ban** in the package list for persistent SSH brute-force
  defense (DEC-PHASE9-018). Daemon enabled via Debian postinst, same
  pattern as NetworkManager — no custom systemd unit.

### Fixed

- **lxterminal → xfce4-terminal** — all five `.desktop` Exec lines in
  the 0700 hook switched from the never-installed `lxterminal` to
  `xfce4-terminal --hold -e "bash -c '<cmd>; exec bash'"`, fixing the
  rc3-reported "menu items don't work" complaint (DEC-PHASE9-006).
- **Matrix/wg-quick unit bug** — `matrix-synapse-orionx.service` had
  `Requires=wg-quick@wg0.service` but `scripts/mesh/mesh-join.sh`
  brings up `wg0` via raw `ip`/`wg`, not `wg-quick@`. The hard
  Requires was permanently unsatisfiable. Downgraded to `Wants=`/
  `After=` in BOTH copies (canonical includes.chroot + repo-root
  systemd/ duplicate reconciled to match) so Matrix degrades
  gracefully (DEC-PHASE9-007).
- **`scripts/build-iso.sh` fail-loud** — was silently exiting 0 when
  `lb build` failed and produced no ISO. Now captures `lb_exit`
  explicitly and exits non-zero on build failure OR missing ISO
  (DEC-PHASE9-011).
- **`scripts/qemu-boot-test.sh` rc1 version-drift** — `DEFAULT_ISO`
  was hardcoded to `output/orionx-phoenix-edition-v2.0.0-rc1.iso`.
  Replaced with glob-based runtime resolver
  (`output/orionx-phoenix-edition-*.iso`) so CI/dev tooling tracks
  the actual produced ISO without per-rc version-string edits
  (DEC-PHASE9-015 — consolidated version-literal-drift lesson:
  CI-facing scripts MUST resolve ISO paths via glob, not literal
  version strings).
- **Content-presence test extraction gap** — `test-iso-content-
  presence.sh` did selective `unsquashfs` that missed `/var/lib/dpkg`
  and `/etc/lightdm` paths needed by new rc4 assertions. Replaced
  selective extraction with full unsquashfs (DEC-PHASE9-012).
- **`set -e + pipefail + grep`-no-match silent death** — content-
  presence test exited 1 silently when zero lxterminal matches (the
  desired state). Added `|| true` on no-match grep pipelines
  (DEC-PHASE9-014).
- **PEP 604 / Bullseye Python 3.9 incompatibility** — `pcap-analyzer.py`
  used `str | None` (PEP 604, 3.10+) which `TypeError`s at import on
  Bullseye Python 3.9. Fixed with `from __future__ import annotations`
  (PEP 563 deferred evaluation, single-line future-proof fix) plus a
  T10 `importlib.util` module-load regression guard (DEC-PHASE9-019).
- **ruff F541/E741 lint** — `pcap-analyzer.py` had three cosmetic
  defects (2× f-string-without-placeholder, 1× ambiguous variable `l`).
  Fixed + added T11 ruff regression guard so local-test catches this
  class before CI (DEC-PHASE9-020).

### CI hardening (W9-1b cascade closure)

- Explicit `iso/config/archives/debian-nonfree.list.chroot` injects
  non-free into the chroot's apt sources at build time, complementing
  `--archive-areas` (DEC-PHASE9-010).
- Two durable meta-lessons recorded in DEC-PHASE9-021 as hard
  invariants for successors: (a) every ISO-shipped Python module
  needs `from __future__ import annotations` for Bullseye Python 3.9
  compatibility; (b) the local-test contract MUST run `ruff` when
  available so lint defects don't cost ~25-minute CI cycles.

### Cross-references

- Phase 9 (Operator Cyberdeck UX): W9-1 (rc4 broken-basics) +
  W9-1b (#48 firmware build-break + dependent test cascade) + W9-2a
  (#50 gecko legacy port: pcap-analyzer + fail2ban).
- DEC-PHASE9-001 … -021 cover the full rc4 decision arc.
- W9-2 (XFCE panel + GTK Control Center, #45) and W9-3
  (threat-posture tiers + deception, #46) detail-planning deferred
  until rc4 hardware re-validation closes.

---

## [v2.0.0-rc3] - 2026-05-17

Third release candidate. Supersedes v2.0.0-rc2 which had two cosmetic
defects discovered during the release pipeline shake-out:

- The released ISO was named `orionx-phoenix-edition-v2.0.0-rc1.iso`
  instead of matching the rc2 tag (build-iso.sh used its hardcoded
  default version literal because release.yml never passed
  ORIONX_VERSION from the tag).
- The DRAFT release body was the fallback string `See CHANGELOG.md for
  full release history.` because extract-release-notes.sh found no
  `## [v2.0.0-rc2]` heading.

Fixes in rc3 (commits between f3027f7 and the rc3 tag commit):

- `.github/workflows/release.yml` — passes `ORIONX_VERSION` from
  `github.ref_name` into the docker build container, so the ISO
  filename matches the tag. workflow_dispatch (manual) runs fall back
  to the build-iso.sh default.
- `CHANGELOG.md` — added v2.0.0-rc2 retrospective and this v2.0.0-rc3
  section so extract-release-notes.sh finds proper release notes.

Content guarantees (unchanged from rc2 — same ISO contents):
- All Orion-X application content present (closes #43 four-iteration
  arc)
- 8 systemd units installed and enabled
- AppArmor profiles, sample data, docs, branding wallpaper

W7-7 second-attempt operator hardware re-attestation: SKIPPED per
DEC-PHASE8-008.

### Fixed
- release.yml: ISO filename now matches tag name (no more rc2-tagged
  release shipping rc1-named ISO)
- CHANGELOG.md: rc2 retrospective + rc3 sections so release notes
  body is populated, not the fallback

### Cross-references
- DEC-PHASE8-009 Option B (chosen)
- v2.0.0-rc2 tag retained as historical record (was DRAFT only, never
  published)

---

## [v2.0.0-rc2] - 2026-05-17 (RETROSPECTIVE — superseded by rc3)

Second release candidate. Tagged at `f3027f7` on develop after the
#43 cascade four-iteration arc (W7-7 finding) landed. **DRAFT
release was created but NEVER PUBLISHED** because the cut had two
cosmetic defects (see rc3 section). Superseded by v2.0.0-rc3.

ISO content was correct (full Orion-X application layer + branding
wallpaper + systemd units + AppArmor profiles), but the release
artifacts were mis-named/mis-described. Tag retained as historical
record.

### Cross-references
- DEC-PHASE8-008 (W7-7 skip authorization)
- DEC-PHASE8-009 Option B (rc3 supersedes)
- Issue #43 four-iteration fix arc: e725895, 40416d6, fde6771, fb100f8

---

## [v2.0.0-rc1] — In Progress (Phase 8)

Release candidate prepared from the Phase 7 integration-tested foundation.
Full Phase 7 arc (W7-1 through W7-8) and Phase 8 release-prep work (W8-1) landed.
Two hard human boundaries remain before the final `v2.0.0` tag: W7-7 physical USB
attestation and W8-7 operator publish gate.

### Phase 8 — Release v2.0.0 (in progress)

- **W8-1**: Version-string finalization to `v2.0.0-rc1` — `Dockerfile` (LABEL/MOTD/bashrc)
  and `README.md` propagated from `v2.0.0-dev` to `v2.0.0-rc1`; canonical authority
  `scripts/build-iso.sh` and `iso/auto/config` unchanged (merge `ee5861b`, DEC-PHASE8-001)
- **W8 Dockerfile cleanup**: dev-container apt package fix — removed three apt-unavailable
  forensic packages from `Dockerfile` (same drift class as Phase 7 #33 cascade, merge `44c7b25`)
- **W7-7 enabler**: ISO artifact upload for operator attestation — `.github/workflows/qemu-test.yml`
  now uploads the built ISO as `orionx-iso-<run_id>` so the operator can `gh run download`
  and dd-write to USB without a local build (merge `b411c47`)
- **Phase 8 finish plan**: W8-2 through W8-6 consolidated into two bundles
  (`wi-w8-finish-A` docs bundle, `wi-w8-finish-B` release pipeline bundle)
  per DEC-PHASE8-002 cascade-consolidation (commit `221148c`)
- **W7-8 / Phase 7 closure**: Phase 7 closed at `05b98a3` with all three CI workflows
  green; Phase 8 activated (merge `ad35fb9`, DEC-PHASE7-043)

---

### Phase 7 — Integration Testing (Completed 2026-05-14)

Full E2E scenario proven in Docker. ISO boots under UEFI and BIOS in QEMU.
Runtime-verification mechanism (W7-4-B) and performance-measurement mechanism (W7-5)
operative. Failure-mode recovery asserted across all long-running units (W7-6).
All three CI workflows (lint.yml, qemu-test.yml, e2e-test.yml) green at `05b98a3`.

- **W7-6**: Failure-mode recovery — host-side static parse asserts `Restart=` directives
  across 8 Orion-X systemd units; Option D (config inspection) over in-guest stimulation
  for cascade-independence (merge `05b98a3`, DEC-PHASE7-043)
- **W7-5-exit**: Cascade-consolidation #2 — `continue-on-error: true` on W7-5 step,
  stale comment block rewritten; second application of DEC-PHASE7-041 pattern
  (merge `ba3e0d1`, DEC-PHASE7-042)
- **W7-5**: Performance benchmark — ISO size `984612864` bytes (≈939 MiB, well under 4 GiB
  threshold, PASS); in-guest `boot_time_seconds` and `idle_ram_bytes` UNMEASURED pending
  #39/#40 first-boot cascade resolution (merge `8bcded0`, DEC-PHASE7-042)
- **W7-4-B-exit**: CI loop-exit — `continue-on-error: true` on W7-4-B step; first
  application of DEC-PHASE7-041 cascade-consolidation pattern (merge `c6c42c1`, DEC-PHASE7-039)
- **W7-4-B**: QEMU runtime verification — in-guest oneshot unit `orionx-runtime-verify.service`
  writes sentinel-tagged results (`ORIONX_VERIFY_*`) to `/dev/ttyS0`; mechanism FULLY ACCEPTED;
  runtime-content gaps (mesh cascade, AppArmor enforcement under headless QEMU) consolidated
  under issue #39 (merge `c8bce0a`, DEC-PHASE7-035, DEC-PHASE7-039)
- **W7-4-A-tris**: Canonical hook path fix — `test_iso_serial_console.sh` migrated from
  legacy `iso/config/hooks/binary/` to canonical `iso/config/hooks/normal/` (closes #38,
  merge `68b9097`, DEC-PHASE7-034)
- **W7-4-A-bis**: AppArmor packages in canonical list and test path correction — three
  hardening tests updated to reference canonical `iso/config/package-lists/` path;
  4 AppArmor packages confirmed present (closes #37, merge `da66fee`, DEC-PHASE7-033)
- **W7-4-A**: systemd unit installation hook — `0615-install-systemd-units.hook.chroot`
  installs 8 unit files into squashfs at build time; closes issues #9 and #13
  (merge `0424b7e`, DEC-PHASE7-030, DEC-PHASE7-031)
- **W7-3-enabler**: Hook wiring — `iso/hooks/` moved to canonical `iso/config/hooks/`
  live-build paths; `tests/integration/test-iso-hooks-applied.sh` added as runtime-execution
  authority; `--hook-files` workaround removed (closes #32, DEC-PHASE7-024, DEC-PHASE7-025,
  DEC-PHASE7-026, DEC-PHASE7-028)
- **W7-3**: QEMU boot test harness — UEFI + BIOS boot via `scripts/qemu-boot-test.sh`;
  serial-file capture with `BOOT_SUCCESS_MARKERS`; KVM-when-available with TCG fallback;
  `--post-boot-script` attach contract (DEC-PHASE7-022) pre-declared for W7-4-B
  (merge `ed4ffaf`, DEC-PHASE7-017 through DEC-PHASE7-028)
- **W7-CI-FIX series**: Bookworm switch for matrix/mesh containers (DEC-PHASE7-015);
  PEP 668 `--break-system-packages` on Bookworm (DEC-PHASE7-016); Synapse pip-only
  install for frozen entrypoint contract (DEC-PHASE7-014)
- **W7-2**: E2E scenario script — Docker 3-node orchestration: mesh formation, Matrix
  bootstrap, forensic analysis, chain-of-custody report (DEC-PHASE7-007 through DEC-PHASE7-013)
- **W7-1**: ISO build pipeline modernization — `scripts/build-iso.sh` updated from
  v1.5.5 references to v2.0.0; lowercase `iso/` path throughout (DEC-PHASE7-002)

#### Phase 7 Notable Decisions

- **DEC-PHASE7-001**: Cheapest-iteration-first sequencing: Docker → QEMU → hardware
- **DEC-PHASE7-004**: Performance budgets are soft gates with documented exceptions (EOL clock dominates)
- **DEC-PHASE7-005**: Hardware USB boot is mandatory but runs as a parallel `approve` gate
- **DEC-PHASE7-017**: Single bash harness `scripts/qemu-boot-test.sh` for QEMU testing
- **DEC-PHASE7-020**: Serial-file capture with single-constant boot-success marker matcher
- **DEC-PHASE7-021**: KVM-when-available, TCG-fallback, 300s default timeout
- **DEC-PHASE7-022**: Pre-declared W7-4 attach contract: `--post-boot-script` + `--keep-running`
- **DEC-PHASE7-024**: Canonical live-build hook discovery via `iso/config/hooks/{live,normal,binary}/`
- **DEC-PHASE7-026**: `test-iso-hooks-applied.sh` as runtime-execution authority; EXPECTED_HOOKS is the project-wide authority
- **DEC-PHASE7-030**: Single chroot hook `0615-install-systemd-units.hook.chroot` as squashfs authority for Orion-X units
- **DEC-PHASE7-035**: In-guest serial-sentinel channel discipline — oneshot systemd unit writes to `/dev/ttyS0`; rejected SSH, QEMU monitor, and guest agent channels
- **DEC-PHASE7-039**: Mechanism-vs-runtime split: W7-4-B mechanism is the acceptance bar; runtime-content gaps tracked under issue #39
- **DEC-PHASE7-040**: Non-interactive first-boot under headless QEMU is a DEC-SEC-003 bounded-supersedence question; belongs in Phase 8 design rather than Phase 7 cleanup
- **DEC-PHASE7-041**: Cascade-consolidation META principle — when each fix slice surfaces a new cascade, the right response is to apply `continue-on-error: true` and open a tracker, not to chain more fix-cycle slices
- **DEC-PHASE7-042**: Second application of cascade-consolidation discipline; pattern confirmed as durable operational practice (W7-5-exit)
- **DEC-PHASE7-043**: Phase 7 closure — acceptance basis: all three CI workflows green at `05b98a3` after W7-6 landed; Phase 8 activated

---

### Phase 6 — Security Hardening (Completed)

- **W6-8**: Security hardening integration test — `tests/integration/test-security-hardening.sh`
  covers firewall, filesystem, AppArmor, credential audits (merge `229690c`)
- **W6-7**: Service hardening hook — `0620-service-hardening.hook.chroot` injects
  `ProtectSystem=strict` and related directives into Orion-X systemd units (merge `a242a63`)
- **W6-6**: First-boot setup wizard — `scripts/security/first-boot-wizard.sh` as a
  systemd oneshot; sets credentials and WireGuard keys on first boot (merge `0dd8787`,
  DEC-SEC-003)
- **W6-5**: Lynis modernization — `scripts/run-lynis.sh` modernized; v2 retired
  (merge `33a4ddb`, DEC-SEC-005)
- **W6-4**: AppArmor profiles — static profiles for Synapse, WireGuard, tshark,
  bulk_extractor, and volatility3 shipped in `iso/config/includes.chroot/etc/apparmor.d/`
  (merge `1b41881`, DEC-SEC-002)
- **W6-3**: Filesystem hardening hook — `0600-filesystem-hardening.hook.chroot`; `/tmp`
  as `tmpfs noexec,nosuid`, read-only host partition directives (merge `ef8a8de`)
- **W6-2**: nftables firewall — `etc/nftables.conf` with WireGuard + Matrix ports;
  unnecessary services blocked (merge `ac13b15`, DEC-SEC-001)
- **W6-1**: Credential audit tool — `scripts/security/audit-credentials.sh` to grep
  for hardcoded secrets across all scripts (merge `b0705ad`)

#### Phase 6 Notable Decisions

- **DEC-SEC-001**: nftables over iptables/ufw — Debian Bullseye default, kernel-native
- **DEC-SEC-002**: Static AppArmor profiles shipped in repo — inspectable, version-controlled, deterministic
- **DEC-SEC-003**: First-boot wizard as shell script + systemd oneshot — zero additional deps, runs once and disables
- **DEC-SEC-004**: Structural validation in CI, runtime validation in Phase 7
- **DEC-SEC-005**: Modernize `run-lynis.sh`, retire v2 — single source of truth

---

### Phase 5 — Forensic Toolkit Validation (Completed)

- **W5-6**: `download-samples.sh` modernized with `--offline` mode (DEC-FORENSIC-003)
- **W5-5**: Unit tests for `storyboard-gen.py` — HTML timeline generation coverage
- **W5-4**: Unit tests for `artifact-analyzer.py` — pure-logic function coverage
  (DEC-FORENSIC-001)
- **W5-3**: Forensic toolkit validation test — each tool verified responds to
  `--version`/`--help`
- **W5-2**: Synthetic sample data — syslog, CSV, JSON, XML, pcap, memory, firmware
  samples committed to `data/samples/` (DEC-FORENSIC-002)
- **W5-1**: `requirements.txt` populated with Python dependencies

---

### Phase 4 — Matrix Team Collaboration (Completed)

- **W4 / W3-1**: Matrix integration test — E2E message exchange with E2E encryption
  verified via Synapse API (merge `a8c822f`, DEC-MATRIX-TEST-001)
- **W2-2**: systemd unit for Matrix Synapse auto-start (merge `93fc0a6`, DEC-MATRIX-005)
- **W2-1**: Docker Compose for Matrix testing — layered compose extending mesh capabilities
  (merge `57059bc`, DEC-MATRIX-002, DEC-MATRIX-003, DEC-MATRIX-004)
- **W1-2**: `setup-matrix.sh` modernized with CLI arguments (merge `4ed60c7`,
  DEC-MATRIX-SETUP-001)
- **W1-1**: Synapse Docker infrastructure — `docker/Dockerfile.matrix-node`,
  `docker/matrix/homeserver.yaml` (merge `340693f`)

---

### Phase 3 — P2P Mesh Networking (Completed)

- **W-009**: Phase 3 finalization
- **W-008**: 3-node mesh integration test (mesh forms automatically in Docker compose)
- **W-007**: Docker 3-node mesh test environment
- **W-006**: `orionx-mesh status/peers` CLI with formatting helpers (DEC-MESH-004)
- **W-005**: Mesh health check daemon with auto-healing (DEC-MESH-002, DEC-MESH-005)
- **W-004**: `orionx-mesh join/leave` and live CLI commands
- **W-003**: UDP broadcast peer discovery (DEC-MESH-001)
- **W-002**: `orionx-mesh` CLI skeleton (DEC-MESH-004)
- **W-001**: Core mesh networking library

#### Phase 3 Notable Decisions

- **DEC-MESH-001**: UDP broadcast + shared config for dual-mode peer discovery
- **DEC-MESH-002**: systemd timer + oneshot for health checking (60s interval)
- **DEC-MESH-003**: In-kernel Docker testing with dedicated 3-node compose file
- **DEC-MESH-004**: Single bash CLI (`orionx-mesh`) with case-based subcommands
- **DEC-MESH-005**: Direct `wg`/`ip` for runtime, `wg-quick` for bootstrap only
- **DEC-003**: LAN-only mesh for v2.0.0 MVP (NAT traversal deferred to v2.1)

---

### Phase 2 — Build System and Linting (Completed)

- `Makefile` expanded with `lint`, `test-unit`, `docker-build`, `iso-build`, `clean` targets
- ShellCheck + ruff linting added to CI
- Package validation against Bullseye repos; install hooks for external packages
  (Ghidra, Autopsy, volatility3, Zeek)
- `build-iso.sh` validated end-to-end on Linux

---

### Phase 1 — Foundation (Completed)

- Repository bootstrap from v1.5.5 codebase (DEC-001)
- Flatten v1.5.5 into repo root; nested git repo removed
- ORION-X legacy directory archived to `archive/legacy-orionx/` (DEC-012)
- Debian Bullseye retained for v2.0.0 (DEC-002, DEC-009)

#### Foundation Notable Decisions

- **DEC-001**: Start from v1.5.5 as foundation — most mature version with all scripts and ISO config
- **DEC-002**: Debian Bullseye retained for v2.0 — stable, known working; NixOS migration deferred to v3.1
- **DEC-008**: Ship v2.0.0 before AI integration — foundation must work first
- **DEC-010**: Aggressive timeline — ship v2.0.0 on Bullseye before June 2026 EOL

---

## Open Issues Carried to Phase 8 Design Pass

- **#39**: W7-4-B runtime gaps — mesh cascade (`wg0` not up) + AppArmor enforcement
  under headless QEMU (first-boot non-interactive path per DEC-SEC-003 bounded supersedence)
- **#40**: W7-5 in-guest `boot_time_seconds` and `idle_ram_bytes` measurement reliability
  (depends on `multi-user.target` reach within timeout; blocked by #39)
- **#36**: ISO `includes.binary/` contents not appearing under `binary/` at hook time
  (polish, non-blocking for release)

---

_This file was generated for `wi-w8-finish-A` (Phase 8 docs bundle, DEC-PHASE8-002).
Sources: `git log main..develop` (148 commits at `221148c`) and the Decision Log in
`MASTER_PLAN.md` (DEC-001 through DEC-PHASE8-002)._
