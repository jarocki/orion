# What's on the Orion-X ISO

The full inventory of the v3.5.0 image, moved here from the README on 2026-12-27 so the README can stay short. The README's "What you carry" section is the summary; this page is the reference.


## Detection and Triage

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

## AI Copilot — Nebula Runtime

- **Ollama 0.40.17** serving **Qwen3.5-2B Q4_K_M** locally (1.4 GB; on the
  reference deck's CPU the first word comes in ~14 s against 31 s for the
  Qwen2.5-3B it replaces, DEC-PHASE13-212). Apache-2.0 (see
  [License and Attribution](../README.md#license-and-attribution))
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

## Team Comms (Mesh)

- **Matrix homeserver** (Synapse; installed over the network by `setup-matrix.sh`), reachable over the WireGuard mesh
- **matrix-commander** — CLI Matrix client at `/opt/orionx/venv/comms/`
- **Element desktop** — available via optional installer (see below)

## Optional Tools (installed after boot, over the network)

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
[User Guide, §15](User_Guide.md#15-optional-installers).

## Detection, Autonomy and Confinement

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

## Diagnostic Tool

- **`orionx-diag`** — 46-assertion self-check across 10 categories (identity,
  version-manifest, packages, files, systemd, python, nebula, branding, freshen,
  optional). Run it as `sudo orionx-diag`.
- `sudo orionx-diag --json` for machine-readable output
- `sudo orionx-diag --category <name>` for targeted probes
- See `docs/orionx-diag.md` for full reference.
- The v2.2.0-beta image lacked the tool (a build-staging bug, DEC-PHASE12-021).

## Cyberdeck Visual Identity

- **Plymouth**: Phoenix splash on boot (`orionx-phoenix` theme)
- **GRUB / isolinux**: plain, readable text menus (the graphical GRUB theme was retired after failing on hardware — DEC-PHASE11-044; the boot identity is the Plymouth splash)
- **Orion Cockpit**: live Cairo dashboard on the R.A.I.N. event bus, plus tabs for network, mesh, comms, awareness, Orion Tools and Nebula AI and a Settings drawer (`orionx-cockpit`; desktop icon and panel launcher); every Orion-X tool lives under the **Orion** application menu
- **LightDM greeter**: Orion-X-Greeter with Phoenix backdrop
- **XFCE GTK theme**: `Orion-X-Cyberdeck` (Adwaita-dark fork with Phoenix red-orange `#FF5722` accent)
- **Icons**: `Orion-X-Icons` (Papirus-Dark inheritance + 6 custom SVG icons)
- **Fonts**: **Hack** (MIT/Expat + Bitstream Vera) is the deck's monospace face (terminals, Cockpit); DejaVu Sans Mono also ships as a Debian dependency. No JetBrains fonts, per DEC-PHASE11-013. Iosevka is *not* shipped: no `fonts-iosevka` candidate exists in Debian 13 (#85)
- **MOTD** with ASCII wordmark on terminal login
