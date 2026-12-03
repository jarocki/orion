# Orion-X QEMU Boot Test Harness

Boots the Orion-X Phoenix Edition hybrid ISO under both BIOS (SeaBIOS) and
UEFI (OVMF) firmware in QEMU, captures the serial console to disk, and grants
PASS only when a known-good systemd boot milestone appears within the timeout
window. The harness is a single bash script — `scripts/qemu-boot-test.sh` —
that owns QEMU lifecycle, OVMF resolution, KVM detection, serial-log capture,
and PASS/FAIL/SKIP record-keeping for one run.

## Overview

The harness exists to prove the W7-3 goal-contract claim: **"ISO boots in
QEMU under UEFI and BIOS"** — without re-building the ISO, without diverging
the BIOS and UEFI definitions of "booted", and without silently passing when
firmware is missing.

What it does, in order:

1. Parse arguments and resolve runtime values (mode, ISO path, timeout).
2. Detect KVM availability via `[ -r /dev/kvm ]` and pick acceleration flags.
3. Run preflight checks: `qemu-system-x86_64` present, ISO file present,
   OVMF firmware resolved (when UEFI mode is requested).
4. For each requested mode, launch QEMU with the same hybrid ISO but
   different firmware:
   - **BIOS**: QEMU's default SeaBIOS, ISO as cdrom, boot from `d`.
   - **UEFI**: `-drive if=pflash,...,file=OVMF_CODE.fd` (readonly) plus a
     per-run writable copy of `OVMF_VARS.fd`, ISO as cdrom, boot from `d`.
5. Capture the serial console to `tmp/qemu-artifacts/<run-id>/serial-<mode>.log`
   and poll it for any entry in the `BOOT_SUCCESS_MARKERS` array. First match
   wins; the matched marker is recorded with the elapsed boot time.
6. Optionally invoke a W7-4 post-boot script and/or hold QEMU alive
   (`--keep-running`) for external attachment.
7. Tear QEMU down via the EXIT trap, then write
   `tmp/qemu-artifacts/<run-id>/qemu-boot-summary.json` with per-mode status,
   ISO SHA-256, OVMF path, KVM state, and elapsed seconds.

## Invocation

### Via Makefile (recommended)

```bash
make test-qemu-boot
# Override ISO path:
make test-qemu-boot ISO=output/some-other.iso
```

The `test-qemu-boot` target is a one-line wrapper that calls the bash harness
in `--mode both`.

### Direct invocation

```bash
bash scripts/qemu-boot-test.sh [options]
```

### CLI flags

| Flag | Description | Default |
|---|---|---|
| `--mode bios\|uefi\|both` | Boot mode(s) to test | `both` |
| `--iso <path>` | Path to hybrid ISO image | first `output/orionx-phoenix-edition-*.iso` in sort order (resolved at run time, DEC-PHASE9-015) |
| `--ovmf <path>` | Override `OVMF_CODE.fd` path for UEFI mode | distro-packaged path |
| `--timeout <sec>` | Per-mode boot timeout in seconds | `300` |
| `--post-boot-script <path>` | W7-4 attach point: host-side script run after boot marker is detected; receives `RUN_ID` and `SERIAL_LOG` as positional args | (none) |
| `--keep-running` | W7-4 attach point: hold QEMU alive after marker detection so an external driver can attach | off |
| `--disk-witness` | Attach a clean 64 MiB ext4 image to each boot as a writable virtio disk (a stand-in for the computer's own disk) and fail the mode if its superblock (`Filesystem state`, `Mount count`, `Last mount time`, `Last write time`, from `dumpe2fs -h`) or its SHA-256 changed. Needs `mkfs.ext4` and `dumpe2fs` (e2fsprogs); refused with `--keep-running`. CI passes it (issue #223, DEC-PHASE13-122) | off |
| `--dry-run` | Validate prerequisites (ISO, QEMU, OVMF) without launching QEMU | off |
| `--help` / `-h` | Show usage and exit | — |

Environment override: `ISO=<path> bash scripts/qemu-boot-test.sh --mode both`
(equivalent to `--iso`; explicit flag wins over env var, env var wins over
the default path).

### Examples

```bash
# Full BIOS+UEFI run against the default ISO
bash scripts/qemu-boot-test.sh --mode both

# BIOS-only, custom ISO, fast local timeout
bash scripts/qemu-boot-test.sh --mode bios --iso output/myiso.iso --timeout 90

# Validate prerequisites without booting
bash scripts/qemu-boot-test.sh --mode uefi --dry-run

# Explicit OVMF override (e.g. non-standard distro)
bash scripts/qemu-boot-test.sh --mode uefi --ovmf /opt/ovmf/OVMF_CODE.fd
```

### Exit codes

| Code | Meaning |
|---|---|
| `0` | All requested modes PASS |
| `1` | At least one mode FAIL (preflight failure or boot timeout) |
| `2` | At least one mode SKIP, none failed (e.g. UEFI skipped because OVMF missing in `both` mode) |

## Dependencies

| Package | Debian/Ubuntu | Fedora/RHEL | macOS |
|---|---|---|---|
| QEMU x86_64 system emulator | `qemu-system-x86` | `qemu-system-x86` | `brew install qemu` |
| OVMF UEFI firmware | `ovmf` | `edk2-ovmf` | Homebrew `qemu` ships edk2 as `share/qemu/edk2-x86_64-code.fd`, not `OVMF_CODE.fd`; the harness finds it under `/opt/homebrew` and `/usr/local` (pass `--ovmf` for any other location) |
| `mkfs.ext4`, `dumpe2fs` (only for `--disk-witness`) | `e2fsprogs` | `e2fsprogs` | `brew install e2fsprogs` (keg-only; the harness finds its `sbin`) |
| `sha256sum` (or `shasum`) | `coreutils` (default) | `coreutils` (default) | built-in |

CI installs `qemu-system-x86 ovmf e2fsprogs` via apt on `ubuntu-24.04`. Local
developers typically already have these from prior Phase 7 work.

## KVM vs TCG

The harness checks `[ -r /dev/kvm ]` once at startup and picks acceleration
flags accordingly:

| Mode | Flags | Typical boot time |
|---|---|---|
| KVM (Linux host with `/dev/kvm` access) | `-enable-kvm -cpu host` | ~30s |
| TCG fallback (no KVM, e.g. macOS, restricted CI runner) | `-accel tcg -cpu max` | ~120-270s |

The default `--timeout 300` was sized for the slowest realistic TCG path on
a GitHub runner (DEC-PHASE7-021); CI passes `--timeout 1200` for TCG
headroom, since hosted runners usually have no `/dev/kvm` (issue #27). Local KVM developers can pass `--timeout 90` for the
fast path. **Performance is informational only** per DEC-PHASE7-004 — PASS is
granted on marker detection within the timeout window; we do not gate on
boot speed.

## Boot-success markers

A boot is declared PASS when **any** of the following strings appears in the
serial log within the timeout. The list is the single authority for both BIOS
and UEFI modes — there is no per-mode override (DEC-PHASE7-020):

```bash
BOOT_SUCCESS_MARKERS=(
    "Reached target Multi-User System"     # systemd canonical (modern)
    "Reached target multi-user.target"     # systemd canonical (older)
    "orionx login:"                        # orionx getty banner
    "debian login:"                        # live-build default getty banner
)
```

First match wins. If a future Orion-X build emits a different banner, update
this array — do not add per-mode marker logic in `run_mode()`. Note that the
first-boot wizard renames the host (default `orionx-node`), so the
`orionx login:` getty marker rarely matches on the Trixie line; the systemd
`Reached target` markers fire first, so the result is unaffected.

## Artifacts

Every run writes a `run-id`-stamped directory under `tmp/qemu-artifacts/`
(Sacred Practice 3 — never `/tmp/`):

```
tmp/qemu-artifacts/<run-id>/
  serial-bios.log              # Full BIOS-mode serial console capture
  serial-uefi.log              # Full UEFI-mode serial console capture
  OVMF_VARS.fd                 # Per-run writable UEFI variable store (UEFI mode only)
  disk-witness-<mode>.img.before/.after  # --disk-witness: superblock fields + SHA-256 before/after
  disk-witness-<mode>.img      # --disk-witness: kept only when the boot changed it
  qemu-boot-summary.json       # Per-mode status, timing, ISO SHA-256, OVMF path, KVM state
```

The `run-id` is `YYYYMMDD-HHMMSS` from the harness start time. Multiple
back-to-back runs never collide.

### `qemu-boot-summary.json` shape

```json
{
  "harness_version": "1.0.0",
  "run_id": "20260428-143012",
  "iso_path": "/abs/path/to/orionx-phoenix-edition-v3.0.0.iso",
  "iso_sha256": "abc123...",
  "host_kvm": true,
  "ovmf_path": "/usr/share/OVMF/OVMF_CODE.fd",
  "timeout_sec": 300,
  "bios": { "status": "PASS", "boot_seconds": 28, "disk_witness": "PASS" },
  "uefi": { "status": "PASS", "boot_seconds": 31, "disk_witness": "PASS" }
}
```

`status` values: `PASS`, `FAIL`, `SKIP`, `NOT_RUN`. `ovmf_path` is `null` when
no UEFI mode ran. `disk_witness` is `OFF` without `--disk-witness`, otherwise
`PASS` or `FAIL`; a witness `FAIL` also makes that mode's `status` `FAIL`.

## W7-4 attach contract

W7-3 declares a stable surface for W7-4 (mesh + Matrix + AppArmor runtime
verification inside the booted VM) so W7-4 can attach **without modifying
this harness**. This contract is fixed at W7-3 land time per DEC-PHASE7-022.

### `--post-boot-script <path>`

When set, after a successful boot-marker match the harness invokes:

```
bash <path> <RUN_ID> <SERIAL_LOG>
```

- `<RUN_ID>` is the harness run-id (e.g. `20260428-143012`).
- `<SERIAL_LOG>` is the absolute path to `tmp/qemu-artifacts/<run-id>/serial-<mode>.log`
  for the mode that just booted.
- The script runs **per mode** — it fires once after BIOS boot and once after
  UEFI boot when `--mode both` is used.
- A non-zero exit from the post-boot script is logged as a warning. The
  boot itself remains PASS. W7-4 should treat its own pass/fail in a separate
  artifact, not by failing the boot harness.
- The harness does not pipe stdin to the script. Drive the VM via the host
  side (forwarded ports, QEMU monitor socket, guest-agent, or whatever
  channel W7-4 selects).

### `--keep-running`

When set, after a successful boot-marker match the harness **does not** kill
the QEMU process. It records the QEMU PID and exits the per-mode block,
leaving the VM available for external attachment. The harness's EXIT trap
still cleans up on overall script exit, so callers using `--keep-running`
should attach inside the post-boot script's lifetime or fork their driver
before the harness returns.

Useful combinations:

```bash
# W7-4 launches its own driver against the booted VM
bash scripts/qemu-boot-test.sh --mode bios \
  --post-boot-script tests/integration/test-mesh-on-qemu.sh \
  --keep-running

# Sanity attach: hold UEFI alive for manual monitor inspection
bash scripts/qemu-boot-test.sh --mode uefi --keep-running
```

W7-4's own driver script, scope manifest, and Evaluation Contract live in
the W7-4 plan. The harness commitment is: **these two flags will continue to
mean what this section says** for the lifetime of W7-3.

## CI workflow

`.github/workflows/qemu-test.yml` runs the harness on every push and pull
request to `develop`:

- Runner: `ubuntu-24.04` (pinned, DEC-PHASE13-037)
- Timeout: `timeout-minutes: 90` on the job (the ISO build alone is well past
  the 10–15 min it took before the model import/consolidation step; each TCG
  boot is another 5–15 min, and the in-guest probes wait for the model hash)
- Steps: checkout → install `qemu-system-x86 ovmf e2fsprogs` → log QEMU/OVMF/KVM
  state and detect the OVMF path → set up Python 3.13 → install
  `requirements.txt` → build the ISO with `bash scripts/build-iso.sh` inside a
  privileged `debian:trixie-slim` container (live-build must see a Debian host;
  the container matches `iso/auto/config`'s `DISTRIBUTION="trixie"`) → restore
  workspace ownership → upload the ISO → `tests/integration/test-iso-hooks-applied.sh`
  (#32) → `tests/integration/test-iso-content-presence.sh` on the built ISO
  (#43 gate) → `scripts/qemu-boot-test.sh --mode both --timeout 1200 --disk-witness [--ovmf …]`
  → W7-4-B runtime verification, W7-5 performance benchmark, W7-6
  failure-resilience check (all three are gates) → upload
  `tmp/qemu-artifacts/` as `qemu-artifacts-<github.run_id>` (always, even on
  failure), plus W7-4-B / W7-5 artifacts on failure.

### In-guest gates (W7-4-B, W7-5)

Two probes inside the booted guest, `/usr/lib/orionx/runtime-verify.sh` and
`/usr/lib/orionx/perf-measure.sh`, write `ORIONX_VERIFY:` / `ORIONX_PERF:`
lines to the serial console; the host-side tests
(`tests/integration/test-w7-4-b-runtime-verify.sh`,
`tests/integration/test-w7-5-performance.sh`) parse them and own every
threshold (DEC-PHASE13-067). Both units start after `multi-user.target`, which
waits for `nebula-integrity-check` to hash the 1.93 GB model: about 250 s
under TCG emulation, more on a slow runner. The host waits up to 1200 s for
each probe (`VERIFY_WAIT`, `PERF_WAIT`). Until v3.2.0 the waits were 90–120 s,
so no probe line ever arrived, and `continue-on-error` kept the job green (#40).

- **W7-4-B** checks the mesh units (opt-in: no `wg0` on a stock deck passes;
  only a failed unit fails), AppArmor enforcement, the Matrix and Zeek unit
  states, and what an operator sees: `graphical.target` active, the autologin
  user's `xfce4-session` running (waited for up to 300 s), and no screen
  locker running or installed (light-locker, xfce4-screensaver, xscreensaver;
  the rc5 regression, #76/#78).
- **W7-5** reports `virt`, `multi_user_seconds`, `boot_time_seconds` (the
  start of the desktop session, `user@UID.service`), `desktop_ready`,
  `ram_settled` and `idle_ram_bytes` (MemTotal − MemAvailable), with a
  meminfo breakdown and the twelve largest processes for diagnosis. The ISO
  size is measured host-side. Limits: ISO < 4 GiB; idle RAM < 1.25 GiB; boot
  < 90 s under KVM or on hardware. Under TCG (`virt=qemu`) the boot time is
  recorded, not judged: it measures the runner.
- **Idle RAM is judged only on a settled desktop** (DEC-PHASE13-069). The
  probe waits up to 300 s for `xfce4-panel`, its plugin processes
  (`wrapper-2.0`), `xfdesktop` and `nm-applet`, then up to 180 s for two
  readings 15 s apart to agree within 16 MB. A reading taken without both
  (`desktop_ready=no`, `ram_settled=no`) fails as *not judged*. The fixed
  20 s delay this replaced read 731 MB on a fast runner (the panel plugins
  had not started) and 1,084–1,145 MB on slow ones. Settled, the 2 GiB VM
  reads 1,137–1,144 MB (runs 45935445926, 45935445498, 45936482841); #218
  tracks bringing it back under 1 GiB.

To read a probe's output, open `serial-bios.log` in the run's artifacts and
search for `ORIONX_VERIFY` or `ORIONX_PERF`. For a local boot that shows the
whole journal on the serial line, add
`systemd.journald.forward_to_kmsg=1 systemd.journald.max_level_kmsg=info` to
the kernel command line.

Until the switch to `debian:trixie-slim` (release/2.2.0), this workflow and
`release.yml` built inside `debian:bullseye-slim` and could not produce the
Trixie image at all — which is why the v2.2.0-beta was built and published
from the macOS build host (`docs/release-process.md` §10).

The workflow does not branch on KVM availability — the harness handles that
internally. CI artifacts are retained per the GitHub Actions default
retention policy and are sufficient to debug any failure offline.

## Failure debugging

When a mode FAILs, the harness:

1. Logs `[FAIL] <MODE> boot FAILED: timeout after <N>s — no boot marker found`.
2. Prints the path to the serial log.
3. Echoes the **last 50 lines** of the serial log to stdout for immediate
   inspection.
4. Sends `SIGTERM` to the QEMU process, then `SIGKILL` after 10s if it does
   not exit.
5. Records `FAIL` in the per-mode status and continues to the next mode (or
   exits non-zero if this was the last mode).

### Common failure modes

| Symptom | Likely cause | Fix |
|---|---|---|
| `Preflight failed`, `qemu-system-x86_64 not found` | QEMU not installed on host | `sudo apt-get install qemu-system-x86` (Debian) / `brew install qemu` (macOS) |
| `Preflight failed`, `ISO not found` | `make iso-build` not run yet, or `--iso` path wrong | Run `make iso-build` or pass `--iso <path>` |
| `[SKIP] OVMF firmware not found` (in `--mode uefi`) | `ovmf` package missing | `sudo apt-get install ovmf` (Debian) / `sudo dnf install edk2-ovmf` (Fedora). `--mode both` will still run BIOS. |
| `UEFI boot FAILED: timeout` but BIOS passes | grub-efi config in the ISO is broken, or OVMF version mismatch | Inspect `serial-uefi.log` for grub errors; verify `iso/auto/config` still sets `--bootloader 'syslinux,grub-efi'` |
| `BIOS boot FAILED: timeout` but UEFI passes | isolinux config broken in the ISO | Inspect `serial-bios.log`; W7-1 isolinux assets |
| Both modes FAIL with `Loading initrd...` then nothing | TCG too slow for default timeout | Pass `--timeout 600` and re-run, or run on a host with KVM |
| `host_kvm: false` in summary on a Linux host you expect KVM on | User cannot read `/dev/kvm` | `sudo usermod -aG kvm $USER` and re-login, or run with `sudo` |

### Debugging tips

- The full serial log is always at `tmp/qemu-artifacts/<run-id>/serial-<mode>.log`,
  not just the last 50 lines printed to stdout.
- Re-run with `--keep-running` to hold the VM alive and attach a QEMU monitor
  socket for live inspection (requires editing the harness to add `-monitor`
  socket flags — not part of the W7-3 surface).
- The summary JSON's `iso_sha256` field lets you correlate a failure with a
  specific ISO build.

## Decision references

Decisions DEC-PHASE7-017 through DEC-PHASE7-022 are the design authorities for
this harness. Full text lives in `MASTER_PLAN.md`'s Decision Log. One-line
summaries:

| ID | Title |
|---|---|
| DEC-PHASE7-017 | Single bash harness `scripts/qemu-boot-test.sh`, not Python or Make-only |
| DEC-PHASE7-018 | Boot the SAME hybrid ISO twice with different QEMU firmware (no UEFI-specific build) |
| DEC-PHASE7-019 | OVMF resolution order with explicit SKIP on missing firmware (never silent PASS) |
| DEC-PHASE7-020 | Serial-file capture with single-constant boot-success marker matcher |
| DEC-PHASE7-021 | KVM-when-available, TCG-fallback, 300s default timeout (covers slowest CI path) |
| DEC-PHASE7-022 | Pre-declared W7-4 attach contract: `--post-boot-script` + `--keep-running` |

| Annotation location | Decisions |
|---|---|
| `scripts/qemu-boot-test.sh` (header) | DEC-PHASE7-017, 018, 019, 020, 021, 022; DEC-PHASE13-122 (host-disk witness) |
| `.github/workflows/qemu-test.yml` (header) | DEC-PHASE7-019, 021 |
| `Makefile` (`test-qemu-boot` target) | DEC-PHASE7-017 |

When code and this doc disagree about behavior, **code is truth** (Sacred
Practice 7). Update this doc to match, or — if the divergence is unintended
— file a bug against the harness.
