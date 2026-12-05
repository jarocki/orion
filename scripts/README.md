# Orion-X Scripts — Operator Reference

This directory contains the Orion-X diagnostic and maintenance scripts staged
into the live ISO at `/opt/orionx/scripts/`. Each script is symlinked into
`/usr/bin/` (or `/usr/local/bin/`) by the `0700-orionx-setup.hook.chroot` at
build time.

---

## orionx-diag — In-ISO Diagnostic Tool

`orionx-diag` is the primary in-ISO verification tool for Orion-X. It runs
self-checks across 10 categories (identity, version-manifest, packages, files,
systemd, python, nebula, branding, freshen, optional) and prints a
PASS/FAIL/SKIP report saying whether the running system matches the build.

```bash
# Full suite (run as root: without sudo the systemd checks are skipped)
sudo orionx-diag

# Machine-readable JSON (for scripts, or to attach to an issue)
sudo orionx-diag --json

# One category; show SKIP reasons
sudo orionx-diag --category identity
sudo orionx-diag --verbose
```

Exit codes: `0` no FAIL (SKIPs allowed), `1` one or more FAIL, `2` an
unknown option or category. The full reference (every check, the output
formats, `/etc/orionx-version`, and what to send with an issue) is
[docs/orionx-diag.md](../docs/orionx-diag.md); it is kept in one place so the
counts cannot drift between two copies.

---

## Other scripts in this directory

| Script | Description |
|--------|-------------|
| `mesh/orionx-mesh` | WireGuard P2P mesh CLI |
| `nebula/nebula` | Nebula AI CLI dispatcher |
| `nebula/runtime_ctl.py` | `nebula stop` / `nebula start`: unload the model, stop or start the runtime |
| `orionx-freshen-yara.sh` | Post-boot YARA ruleset updater |
| `orionx-freshen-suricata.sh` | Post-boot Suricata ET-Open rule fetcher |

For the full operator command reference, run `orionx-help` in any shell or see
`/usr/share/doc/orionx/User_Guide.html` (§17, *Command Reference*).
