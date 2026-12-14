# Orion-X Release Process — Operator Runbook

Tag-triggered release pipeline for Orion-X Phoenix Edition. This document is
the operator-facing companion to `.github/workflows/release.yml` (built per
DEC-PHASE8-002) and the `scripts/release/extract-release-notes.sh` helper.

The release asset set (split parts, checksums, signatures, reassembly text and
release body) is produced by one script, `scripts/release/stage-split-release.sh`
(DEC-PHASE12-115). `owner-release.sh` calls it on the owner's Mac; CI never
does (DEC-PHASE13-216).

**Signing is local only (DEC-PHASE13-216, #240).** The owner signs every release
on his own Mac with his own key. The passphrase is never a repository secret,
and `release.yml` has no signing path: no GPG secret, no key import, no staging,
no draft. Do not add one.

The pipeline is intentionally split into two halves:

1. **Automated half (CI)** — on tag push, build the ISO, write its SHA-256
   sidecar, run the release gate, upload the gated ISO as the
   `release-artifacts-<run>` Actions artifact, and hand off to the owner.
2. **Owner's half (Mac, `owner-release.sh`)** — download and verify that ISO,
   split, checksum and sign it, create the **DRAFT** GitHub Release, upload,
   verify, then flip `DRAFT → Published` after review (the W8-7 `approve`
   gate, per DEC-PHASE7-005).

The `DRAFT` boundary is non-negotiable. CI never publishes a release on its own.
An annotated source tag is not proof that an ISO exists, boots, or is public.
Keep the README's published-download instructions on the last verified ISO
until the draft for the new tag passes §4 and the operator publishes it.

---

## 0. Which path is the authority

Every Trixie-line image is over 2 GiB (v2.2.0-beta 3.09 GB, v2.2.0-rc9
3.13 GB) and GitHub rejects release assets over 2 GiB, so the ISO is always
published as parts. Both paths below publish the same asset set, because both
run `scripts/release/stage-split-release.sh`:

| Path | When | Asset set |
|---|---|---|
| Tag run builds and gates the ISO (§3); the owner stages, signs and drafts on the Mac with `owner-release.sh` (§10), verifies (§4) and publishes | Default for a pushed `v*` tag. CI has no signing path (DEC-PHASE13-216), so the tag run never drafts | `*.iso.part-*` (64 MiB, `owner-release.sh`'s default), `SHA256SUMS(.asc)`, `SHA512SUMS(.asc)`, `REASSEMBLE.txt`; body = CHANGELOG section + download/verify instructions |
| Manual staging from the build host (§10, step 0) | CI cannot build (runner budget, outage), or the ISO was built and gated on the build host | Identical, staged locally and uploaded with `gh` |

Use one path per tag. If both ran, delete the draft you will not publish
(§6.1) so its parts cannot be mixed with the other set, whose ISO hash
differs.

In both cases a human publishes. The `DRAFT` boundary is non-negotiable.

## 1. Prerequisites

For the 2026-10 patch sequence, `v3.0.1` is the PHP/Trixie-only patch built
from the v3.0.0 line. `v3.0.2` is the subsequent application security patch
that also contains the v3.0.1 fix. Tag each checked source commit separately;
do not relabel the application changes as v3.0.1 or infer a published release
from a pushed tag alone.

Before tagging:

- **Debian security floors:** the image build refreshes Debian package
  indices and upgrades before sealing (hook 0890). The build checks the actual
  ISO package inventory, and the release content gate and the signed-staging
  script check the shipped dpkg database, all against the one floor table in
  `iso/config/includes.chroot/usr/lib/orionx/check-package-security.py`
  (`--list` prints it; DEC-PHASE13-027). Each row names the advisory it
  enforces (PHP2Shell DSA-6574-1, Node2Shell/Brotli DSA-6582-1, the kernel,
  firefox-esr, OpenSSL, curl, Expat, xz, Wireshark, BIND, Unbound, Zeek), and
  `tests/unit/test_package_security.py` fails if `CHANGELOG.md` does not cite
  it. A floor applies only to packages that are present: an image with no PHP
  or Node.js does not expose those CVEs, and the gate reports them as not
  shipped. A missing inventory, a missing `dpkg`, or a failed update blocks
  release. The kernel is the one floor that also demands presence (#136):
  a real, supported 6.12 amd64 `linux-image-*` must be installed (metapackage
  or headers alone do not count), held packages are checked too, and the ISO
  `/live/vmlinuz` must match a checked `/boot/vmlinuz-*` in its squashfs, so
  the gate checks the shipped payload rather than the build host kernel.
  Before tagging a security patch, walk the DSA index
  (<https://lists.debian.org/debian-security-announce/>) from the previous
  tag's build date, add a row for every advisory whose fixed version the notes
  promise, and raise rows that already exist; never lower one.

- **The branch is at the head you intend to release** — `release/2.2.0` for
  the v2.2.0 line (merged back to `develop` after the tag). The image is built
  from the tagged commit, or with `ORIONX_VERSION=<tag>` exported, so that the
  baked `/etc/orionx-version` equals the tag (§4.3, §10 step 0). The beta
  shipped as `v2.2.0-trixie-dev9` because this was not enforced.
- **CI on that head:** `lint.yml` and `e2e-test.yml` green. `qemu-test.yml`
  (which, like `release.yml`, now builds in `debian:trixie-slim`) must have
  produced an ISO and passed the content-presence gate and the BIOS+UEFI boot
  test; the in-guest W7-4-B and W7-5 steps and the W7-6 check are gates too
  (none is `continue-on-error` since DEC-PHASE13-067; `docs/qemu-boot-test.md`). All three
  workflows trigger on pushes and PRs to `release/**` as well as `develop`
  (DEC-PHASE12-123). For a head that has not been pushed, run the same gates
  locally with `scripts/release/ci-local.sh --e2e --iso <iso> --build-log
  <log>` and quote its summary (and the host tool versions it prints) in the
  release notes. If the runner budget prevents a full run, say so in the
  release notes rather than skipping silently.
- **All documentation fixes have landed** — the ISO bakes `README.md` and
  `docs/` into `/usr/share/doc/orionx/`; the beta carried a pre-beta README.
- **Version literals bumped.** `scripts/build-iso.sh` has no version literal
  (it uses `ORIONX_VERSION` or `git describe`, DEC-PHASE7-002) and
  `iso/auto/config` only a fallback default. The real touchpoints are:
  `README.md` (header, download commands, Known issues), `docs/User_Guide.md`
  (the rendered copy takes its release line from `/etc/orionx-version`; the
  Markdown still names the release in its header and §2), `CHANGELOG.md`,
  `tools/guided-demo/cinematic/walkthrough.yaml` and
  `tools/guided-demo/cinematic/trailer.yaml` (when new release videos are made),
  `docs/orionx-diag.md`,
  `manifest.json`, the `Dockerfile` label, and the release notes. Run
  `bash tests/unit/test_operator_surfaces.sh` before tagging: it derives the
  release from `manifest.json` and fails if the README version line or either
  `<!--orionx:release-->` slot in the User Guide disagrees (the v3.1.1 prep
  missed the guide, and lint was red on develop and main at the tag). Confirm with
  `git grep -n '<previous tag>'` that only historical references remain, and
  that no `<vX.Y.Z SHA-256 — filled at release>` placeholder is left
  (`git grep -n 'filled at release'` must be empty before the tag).
- **GPG signing is local only (DEC-PHASE13-216, superseding DEC-PHASE13-029).**
  The key and its passphrase stay on the owner's Mac. The passphrase is
  **not** a repository secret and will not become one: the repo has no branch
  or tag protection, a write-capable default token and third-party actions on
  movable tags, so anything stored there is exposed to any workflow push.
  `release.yml` reads no secret and runs with a read-only token. Every tag run
  builds and gates the ISO, uploads it as the `release-artifacts-<run>`
  Actions artifact, and ends green with a "Hand off to the owner for staging
  and signing" step that prints the `owner-release.sh --from download`
  command for that tag. That is the designed end of the automated pipeline.
  Staging, signing and the draft release are done on the owner's Mac (§10).
  Until #240 (v3.5.0) the workflow carried a CI signing path gated on
  `GPG_PRIVATE_KEY` and `GPG_PASSPHRASE` secrets. It never ran, because the
  passphrase never existed, and it was removed. The pre-#240 workflow is kept
  verbatim at `docs/release/release.yml.pre-240`. A `GPG_PRIVATE_KEY` secret
  added on 2026-10-26 is no longer read by any workflow.

  The release signing identity is:

  ```
  pub   ed25519 2026-09-28 [SC] [expires: 2027-09-28]
        4CB08BD1D0B3281613DD15DB1DCCDF47FEEDEEEF
  uid   John Jarocki <john@jarocki.org>
  ```

  Publish that fingerprint somewhere a downloader can check it **independently
  of this repository** — a personal site, a keyserver, a social profile. A
  fingerprint that only appears next to the download it authenticates proves
  nothing: whoever could tamper with the release could also edit the
  fingerprint beside it.

  Note the expiry. Renew before 2027-09-28, or signing breaks mid-release.

  **Signing hard-fails if the key is missing (DEC-PHASE12-026).** The CI steps
  that signed before #240 once ran with `continue-on-error: true`, which meant the pipeline
  happily produced a publishable draft with no signatures — and since the key
  was never provisioned, every release it could produce was silently unsigned.
  `SHA256SUMS` served from the same page as the ISO is not an integrity story:
  it proves only that the file matches what that page claims. Anyone who can
  replace the ISO can replace the checksum beside it.

  The tag run is expected to end at the hand-off step; `owner-release.sh`
  downloads its artifact and signs (§10). Do not add a signing step or a GPG
  secret to `release.yml`, and do not re-add `continue-on-error` anywhere to
  get a release out. `tests/unit/check_workflows.py` fails if the workflow
  reads a GPG secret or uses a signing action.
- **`CHANGELOG.md` is updated** with a section for the version you are about
  to tag, including its *Known issues* list. The section heading must match
  one of:
  - `## [2.2.0] — <date or status>`
  - `## [v2.2.0] — <date or status>`

  `extract-release-notes.sh` matches both forms (anything after the closing
  `]` is free text) and ends the section at the next `## ` heading. A missing
  or empty section is an error, not an empty body (DEC-PHASE12-114):
  `build-iso.sh` refuses to build a release-looking version
  (`vX.Y.Z`, `vX.Y.Z-rcN`, `-betaN`, `-alphaN`) without it, and
  `stage-split-release.sh` refuses to stage it. Check before tagging:
  `bash scripts/release/extract-release-notes.sh <tag>`.

---

## 2. Cutting a pre-release (`v2.2.0-beta`, `v2.2.0-rcN`)

From a clean checkout at the head you intend to release:

```bash
git fetch origin
git checkout release/2.2.0
git pull --ff-only origin release/2.2.0

# Confirm head matches what you reviewed
git log -1 --oneline

# Annotated tag — the message is what `git describe` will surface.
git tag -a v2.2.0-rc1 -m "Orion-X Phoenix Edition v2.2.0-rc1"

# Push the tag — this fires release.yml.
git push origin v2.2.0-rc1
```

Tag push triggers `.github/workflows/release.yml`, which builds and gates
the ISO and hands off to the owner (§3); the owner stages, signs and drafts
the release on the Mac (§10). The workflow has no draft step
(DEC-PHASE13-216). If a draft made some other way already exists for a tag
you publish from the Mac, delete it first (`gh release delete <tag>`,
non-destructive while unpublished, see §6.1).

---

## 3. What CI does (release.yml)

The workflow runs on `ubuntu-24.04` (pinned, DEC-PHASE13-037, the same
baseline as `qemu-test.yml`) with a 60-minute job timeout (`qemu-test.yml`
has 90). Source of truth: `.github/workflows/release.yml`.
Releases come only from `v*` tag pushes; `workflow_dispatch` is a build check
(§7).

1. **Checkout** with `fetch-depth: 0`, so `CHANGELOG.md` and git history are
   available on tag events.
2. **Resolve build version.** Tag push: `ORIONX_VERSION=<tag>`. Dispatch:
   `dev-dispatch-<run id>`, which is never release-looking.
3. **Build ISO inside `debian:trixie-slim`**, privileged, the same pattern as
   `qemu-test.yml` (live-build must see a Debian host). The step runs under
   `set -o pipefail`, so a failed build cannot hide behind `tee`.
   `build-iso.sh` refuses a release-looking version with no CHANGELOG
   section, applies its live-build patches (DEC-PHASE12-112), and fails on a
   stale-stage reuse (DEC-PHASE12-113). Log: `tmp/release-build-iso.log`.
   Workspace ownership is then `chown`ed back to the runner.
4. **Verify ISO artifact.** The exact file
   `output/orionx-phoenix-edition-<version>.iso` and its `.sha256` must exist
   and match. Any other ISO in `output/` is ignored.
   Then **verify the shipped filesystem and the Debian security floors**
   (the content-presence release gate).
5. **Upload to Actions** (always): the ISO, its `.sha256` sidecar and the
   build log, as `release-artifacts-<run_id>`, laid out as `output/<iso>`,
   `output/<iso>.sha256` and `tmp/release-build-iso.log`. `owner-release.sh`'s
   `download` step reads exactly this name and layout. (The step's path list
   still names `output/release/*` from before #240; nothing writes there now,
   so those entries match nothing. They were left byte-identical on purpose.)
6. **Hand off to the owner for staging and signing** (tag runs only): the
   step summary says that a running `owner-release.sh` continues by itself,
   and otherwise prints `bash scripts/release/owner-release.sh --tag <tag>
   --from download`, then `--from publish --publish` after the draft is
   reviewed. The run ends green. Then a summary step lists `output/`.

There is no import, staging, signing or draft step, and the job token is
`contents: read` (DEC-PHASE13-216). Splitting (64 MiB parts), `SHA256SUMS`
and `SHA512SUMS`, the signatures, `REASSEMBLE.txt`, `RELEASE-NOTES.md` and
the DRAFT release are made on the owner's Mac by `owner-release.sh` (§10),
through `stage-split-release.sh`.

Expected wall-clock: the ISO build alone exceeds the 10–15 min it took
before the model import/consolidation step (0510); the rc9 build took 35 min
on the macOS host. Read the Actions timing of the last green run for a
current number.

---

## 4. Publishing the release (W8-7 operator approve gate)

Once the workflow completes successfully, the DRAFT exists but is **not
visible to the public**. The operator owns the publish flip. (For > 2 GB
images the same checks apply to the staged files in §10 before upload.)

### 4.1. Locate the draft

- GitHub UI: **Repository → Releases** → the draft appears at the top, tagged
  with the version and a `Draft` badge.
- CLI: `gh release view v2.2.0-rc1 --json isDraft,assets`

### 4.2. Verify the artifacts

Download the draft assets (`gh release download v2.2.0-rc1 -D tmp/release-v2.2.0-rc1`
or via the UI — never into `/tmp/`) and run, from the download directory:

```bash
# Reassemble exactly as a downloader will (REASSEMBLE.txt has the same recipe).
cat orionx-phoenix-edition-<tag>.iso.part-* > orionx-phoenix-edition-<tag>.iso

# Checksum verification: every line (the ISO and each part) must report OK.
sha256sum -c SHA256SUMS
sha512sum -c SHA512SUMS

# Signature verification.
gpg --verify SHA256SUMS.asc SHA256SUMS
gpg --verify SHA512SUMS.asc SHA512SUMS
```

`gpg --verify` exits 0 and prints `Good signature from "..."` on success.
Any other outcome is a stop-the-line event. The checksum manifests cover the
whole ISO and every part, so signing them signs the release; there is no
separate signature over the multi-GB ISO.

A draft without `.asc` files cannot come from the normal path: signed staging
is hard-fail, and `owner-release.sh` creates the draft only after it. CI has no
signing path and never creates a draft (DEC-PHASE13-216); the owner stages,
signs and creates it from the run's artifact (§10). Never relax the hard-fail.

### 4.3. Assert the image's identity matches the tag

The hash proves the file is intact; it does not prove the image *knows* which
release it is. Extract the version manifest from the squashfs and check it
(the beta shipped `ISO_VERSION=v2.2.0-trixie-dev9`):

```bash
ISO=orionx-phoenix-edition-<tag>.iso; TAG=<tag>
7z e -o"tmp/iso-check" "$ISO" live/filesystem.squashfs
unsquashfs -d tmp/iso-check/fs tmp/iso-check/filesystem.squashfs etc/orionx-version usr/share/doc/orionx/README.md
grep -x "ISO_VERSION=$TAG" tmp/iso-check/fs/etc/orionx-version || { echo "BAKED VERSION != TAG"; exit 1; }
diff -q README.md tmp/iso-check/fs/usr/share/doc/orionx/README.md || { echo "BAKED README IS STALE"; exit 1; }
rm -rf tmp/iso-check
```

Both must pass. A mismatch means rebuilding from the tagged commit (or with
`ORIONX_VERSION=$TAG` exported) — not editing the release notes around it.

### 4.4. Final preflight before publish

- Release notes (the rendered Markdown body) match the `CHANGELOG.md`
  section, including its *Known issues* list.
- Asset list contains exactly: every `.iso.part-*` named in `SHA256SUMS`,
  `SHA256SUMS`, `SHA256SUMS.asc`, `SHA512SUMS`, `SHA512SUMS.asc`,
  `REASSEMBLE.txt`. Byte sizes match (`gh release view <tag> --json assets`).
- If the release notes claim new videos, the two videos — the guided walkthrough
  (`docs/media/orionx-guided-demo-<tag>.{mp4,vtt,-poster.png,-transcript.md}`)
  and the trailer (`docs/media/orionx-trailer-<tag>.{…}`) — are rebuilt for the
  tag by `tools/guided-demo/cinematic/` (DEC-PHASE13-012): 720p copies under
  60 MB live in `docs/media/`; the 1080p masters are attached to the release.
  For new video assets: `import-rootfs.sh` → `record_scenes.py` →
  `qemu_capture.py --plan plan-boot.yaml` → `build_trailer.py --script
  {walkthrough,trailer}.yaml`.

### 4.5. Flip DRAFT → Published

UI: open the draft, click **Publish release**.

CLI: `gh release edit v2.2.0-rc1 --draft=false`

This is the W8-7 `approve` gate. Once flipped, the release is public.

---

## 5. Promotion: `v2.2.0-beta` → `v2.2.0` final

When the beta has soaked and its *Known issues* are closed:

1. **Update CHANGELOG.md** — add a `## [v2.2.0] — <release date>` section
   above the beta section (keep the beta section as history; its *Known
   issues* list documents what changed). The new section is what
   `extract-release-notes.sh` returns for the `v2.2.0` tag.
2. **Bump version literals** — the touchpoints listed in §1; confirm with
   `git grep -n 'v2.2.0-beta'` that only historical references remain
   (CHANGELOG, release-process lessons, the beta's own demo video).
3. **Land on `release/2.2.0`**, then merge to `develop` after the tag. Do
   not hand-edit the bump on the integration branch.
4. **Tag from the updated head:**
   ```bash
   git fetch origin
   git checkout release/2.2.0
   git pull --ff-only origin release/2.2.0
   git tag -a v2.2.0 -m "Orion-X Phoenix Edition v2.2.0"
   git push origin v2.2.0
   ```
5. **Build and publish.** `release.yml` fires, builds and gates the ISO and
   hands off (§3); stage, sign and draft with `owner-release.sh` (§10), then
   repeat §4. To publish an ISO built on the build host instead, build with
   `ORIONX_VERSION=<tag>` exported, run §4.3 against the output, and stage
   and upload per §10.

---

## 6. Rollback

The rollback path depends on whether the release has been **published**.

### 6.1. Pre-publish (DRAFT still unflipped)

The draft is operator-private; rolling it back is non-destructive:

```bash
gh release delete <tag>                 # deletes the draft + uploaded assets
# Note: the underlying git tag is NOT deleted by `release delete`.
```

To also remove the tag (when the tagged commit itself was wrong):

```bash
git tag -d <tag>                        # local
git push origin :refs/tags/<tag>        # remote
```

### 6.2. Post-publish retraction

Retracting a **published** release is destructive — users may have already
downloaded the artifacts, and tools may have cached the tag. Per
DEC-PHASE7-008, retraction is an explicit user-decision boundary:

- Do not delete or rewrite published tags without explicit user approval.
- Prefer **superseding** with a new patch tag plus a release-notes addendum
  that documents the retraction and the fix.
- If retraction is unavoidable, the owner decides and runs the destructive
  git action. An agent or script must not rewrite history or delete a tag
  of a published release on its own.

---

## 7. Dry-run mode

`workflow_dispatch` runs `release.yml` as a **build check**: it builds the
ISO under the development version `dev-dispatch-<run id>`, verifies it, and
uploads it to the run's Actions artifacts. No run of `release.yml` stages,
signs or drafts a release (DEC-PHASE13-216). Only the hand-off step is
`if: startsWith(github.ref, 'refs/tags/v')`, so a dispatch run skips it.

CLI: `gh workflow run release.yml --ref <branch>`

To rehearse the release asset set without publishing, stage it locally from
any ISO with `--unsigned` (never publish such a set):

```bash
bash scripts/release/stage-split-release.sh output/<iso> <tag> --out tmp/release-<tag>-dry --unsigned
```

---

## 8. Cross-references

- **Code:**
  - `.github/workflows/release.yml` — the pipeline itself
  - `scripts/release/extract-release-notes.sh` — release-notes parser (fails on a missing section)
  - `scripts/release/stage-split-release.sh` — the release asset set (parts, sums, signatures, notes)
  - `scripts/release/ci-local.sh` — the CI gates, run locally
  - `scripts/release/owner-release.sh` — the owner's half: merge, tag, wait for the tag run, download, stage and sign, draft, upload, verify, publish (§10)
  - `CHANGELOG.md` — single source of truth for release notes
- **Decisions.** From Phase 12 onward the authority is the inline `@decision`
  block beside the code (`grep -rn '@decision DEC-PHASE12-026' scripts iso
  tests .github`); MASTER_PLAN.md → Decision Log is a table *derived* from
  those blocks by `scripts/decisions/decision_log.py` (`make decision-log`
  regenerates it; `tests/unit/test_decision_log.sh` fails when it drifts;
  DEC-PHASE13-045). Phases 1-11 remain hand-written rows in the same section.
  Relevant here:
  - `DEC-PHASE8-002` — release artifact pipeline rationale (Docker-in-CI for
    live-build, DRAFT-mode mandatory)
  - `DEC-PHASE12-026` — GPG signing is hard-fail (the earlier
    `continue-on-error` is gone)
  - `DEC-PHASE12-114` / `-115` — release identity gate; split-part asset set
  - `DEC-PHASE7-005` — `approve` gate convention (operator owns publish flip)
  - `DEC-PHASE7-008` — destructive git actions require explicit user
    adjudication (applies to published-release retraction)
- **Related work items:**
  - W8-4 / W8-5 — release pipeline build-out
  - W8-7 — operator publish gate
  - W7-7 — final-release attestation prerequisite
- **Followups:**
  - Issue #41 — backend decode hygiene followup

## 9. Phase 11 hotfix pattern (W11-Nx sub-slices)

When a CI or hardware test reveals a gap in a landed W11-N slice, ship a
sub-slice W11-Nx (where x = b, c, d, ...) rather than a follow-up patch on
the next `--edit` cycle. Examples from the 2026-07-19 arc:

- W11-2 landed the debloat + bootloader single-authority
- W11-2b hotfixed a shellcheck SC2001 in the generator
- W11-2c fixed 4 CI content-presence assertions
- W11-2d rewrote a Python import test to be structural (not runtime)
- W11-2e pinned the Qwen SHA256 (moved from TBD sentinel)
- W11-2f disabled XFCE auto-lock

Each sub-slice: full planner -> implementer -> reviewer -> guardian:land chain.
Keeps the mainline W11-N Evaluation Contract stable; hotfix items don't drift
the DEC.

## 10. Manual publish from the macOS build host

**One script does all of this now:** `bash scripts/release/owner-release.sh --tag <tag> [--pr <n>] [--retag] [--part-size 64m] [--restage] [--publish] [--from <step>] [--dry-run] [--key <fpr>]`
(DEC-PHASE13-038). It merges the PR only after its checks pass and only if its base is
develop, fast-forwards main, refuses to tag a commit whose CHANGELOG lacks the tag's
section, waits for the tag run, downloads and verifies the ISO, runs the staging script
below, creates the draft and uploads each part with a size check and retries, verifies
the asset set and signature, and flips the draft only with `--publish`. Every step
checks its outcome, every network call retries, and `--from <step>` resumes. The
commands below are what it runs, kept here as the reference. Its steps, in
order: `merge`, `ff-main`, `tag`, `ci`, `download`, `stage`, `release`,
`verify`, `publish`; `--key` names another signing key (default: the release
key below), and `--help` prints the usage.

Start it from a checkout of main, even one behind the release. After `ff-main`,
if the checkout's `owner-release.sh` is not the script the run started as, the
run execs the checkout's version from `tag` with the same flags and keeps
writing to the same log, so the release is finished by the script it ships
(DEC-PHASE13-167). That holds for a copy started with `ORIONX_REPO_ROOT` too:
a copy that differs from the released script hands over to it. Before this,
v3.2.0 was staged by the v3.1.6 script: git replaces a changed file, so bash
went on reading the old one, which had no up-front passphrase prompt (#193).

The check is in the script that is running, so it cannot act from a checkout
that predates it. main at v3.2.0 or earlier runs its own script to the end.
For the first release after v3.2.0, start from develop's script instead:

```bash
git fetch origin
git show origin/develop:scripts/release/owner-release.sh > tmp/owner-release.sh
ORIONX_REPO_ROOT="$PWD" bash tmp/owner-release.sh --tag vX.Y.Z --pr N
```

The helper binds the successful tag-push run to the tag's current commit,
checking that the local and remote tag agree. Its downloaded ISO and staging
directories carry a `.owner-release-source` marker with the commit, run ID and
ISO SHA-256. Resumes reject missing or mismatched provenance instead of adopting
an older tag's artifacts. Keep both directories for resumes, including publication.
If a legacy, stale or partial directory is rejected, preserve it elsewhere and
resume from `download`; do not manufacture a marker to adopt an existing ISO.
`--restage` replaces existing staging only after validating its provenance and
checksum against the downloaded ISO. Unproven, stale or symlink staging remains
untouched even with that flag; preserve it elsewhere before resuming. Remote asset
cleanup also requires an explicit `isDraft=true` result; published releases and
failed/unknown draft lookups stop before any asset deletion.
`--dry-run` preserves Git refs and artifacts, including with `--restage`; only its
diagnostic log is appended.

**The passphrase is asked first (DEC-PHASE13-056, #193).** Run the script in a
Terminal window you are watching. Right before staging it points gpg-agent's
pinentry at that terminal and asks for the passphrase once (three tries), so the
agent holds it when signing starts about 90 s later; it never reads or stores the
passphrase itself. With no terminal it stops before doing any work (unless
`ORIONX_GPG_EXTRA_ARGS` chooses `--pinentry-mode loopback`). Staging is written to
`tmp/release-<tag>.partial`, with its source recorded in
`tmp/release-<tag>.partial.source`, and becomes `tmp/release-<tag>` only when the
signed set is complete. If staging fails (a gpg timeout, a full disk), re-run the
same command: a partial with this tag's commit, run and ISO is removed and staged
again; any other partial is refused and left in place. v3.1.4, v3.1.5 and v3.1.6
each lost a staging run to an unseen pinentry timeout and needed a hand-written
resume script; this replaces those scripts.

Used for `v2.1.0-bullseye-rain` (6.62 GB, 4 parts) and `v2.2.0-beta`
(3.09 GB, 7 parts). Use it when the ISO that passed the gates was built on the
build host, or when CI cannot build or upload. It publishes the same asset
set as the default path (§0), staged by the same script; only the source of
the ISO differs.

**When CI built the ISO (every tag run; CI never signs, DEC-PHASE13-216):** skip step 0. `owner-release.sh --from download` does the following for you.
Download the run's artifact (`gh run download <run-id> -n
release-artifacts-<run-id> -D tmp/release-<tag>-ci`; it holds the ISO, its
`.sha256` and the build log), verify the sidecar, run
`BUILD_LOG=tmp/release-<tag>-ci/tmp/release-build-iso.log
tests/integration/test-iso-hooks-applied.sh` and `scripts/qemu-boot-test.sh
--mode both --iso <that iso>`, then start at step 1 with that ISO. The
staging script reads `CHANGELOG.md` from the checkout it runs in, so that
checkout must be at the tag: a stale local `main` fails with
"no CHANGELOG.md section for <tag>".

```bash
# 0. Build with the tag's identity, then run §4.3 on output/<iso>.
ORIONX_VERSION=<tag> bash scripts/build-iso.sh

# 1. Stage, split (64 MiB parts as owner-release.sh passes them; the staging
#    script's own default is 190 MiB, see §10.1), checksum, sign with the
#    release key from your local keyring, render REASSEMBLE.txt + RELEASE-NOTES.md,
#    and self-verify. Signed staging also checks the ISO inventory and shipped
#    dpkg status against the Debian security floors; run this on a Debian host or
#    in a Debian container with xorriso, unsquashfs, Python and dpkg installed.
#    Refuses a missing CHANGELOG section, bad ISO, or signing failure.
bash scripts/release/stage-split-release.sh output/orionx-phoenix-edition-<tag>.iso <tag> \
    --out tmp/release-<tag> --part-size 64m
R=tmp/release-<tag>

# 2. Tag the commit the ISO was built from, push branch + tag.
git tag -a <tag> -m "Orion-X Phoenix Edition <tag>" <commit>
git push origin <branch> <tag>

# 3. Create the release as a DRAFT (pre-release for beta/rc), then upload
#    serially, in the foreground, one file per command.
gh release create <tag> --draft --prerelease --title "<title>" --notes-file "$R/RELEASE-NOTES.md" \
    "$R/SHA256SUMS" "$R/SHA256SUMS.asc" "$R/SHA512SUMS" "$R/SHA512SUMS.asc" "$R/REASSEMBLE.txt"
for p in "$R"/orionx-phoenix-edition-<tag>.iso.part-*; do
    caffeinate -i gh release upload <tag> --clobber "$p"
done

# 4. Verify: every asset is state "uploaded" with the local byte size, then
#    run §4.2 on a fresh download before flipping the draft (§4.5).
gh release view <tag> --json assets --jq '.assets[]|[.name,.size]|@tsv'
ls -l "$R"
```

Never publish a bare `.part-*` set without `SHA256SUMS`, its `.asc` and
`REASSEMBLE.txt`.

### 10.1 Lessons from v2.2.0-beta (2026-09-16 → 09-19)

- **Long uploads get reset.** From the macOS build host every upload stream
  longer than roughly five minutes to `uploads.github.com` was reset mid-body
  (`gh` and `curl` alike, HTTP 400/500 or `connection reset`), while probes to
  other hosts showed a healthy 1.5–3 MB/s. Pieces of ~190 MiB (≈70 s) went
  through on the first or second try. Split finer than the 2 GB cap requires
  when uploads keep dying; `cat part-*` reassembly is unchanged.
  **2026-11-03 (v3.1.3):** at ~0.9 MB/s the same 190 MiB parts took 3–5 min
  each; the third one was reset four times and left a `starter` asset. The
  part size is a throughput decision, not a constant: aim for ~1–2 min per
  part at the day's measured speed. `owner-release.sh` defaults to `64m`
  (≈48 parts for a 3.0 GB ISO) and takes `--part-size`; `--restage` re-splits,
  re-signs and clears every asset (starters included) off the draft first.
  **2026-11-06 (v3.1.4):** 48 parts of 64 MiB at ~2.5 MB/s went up in 27 min,
  median 26 s and slowest 34 s per part, no reset and no `starter` left behind.
  **2026-11-15 (v3.1.5):** 48 parts of 64 MiB went up in 35 min (19:13–19:47Z),
  median 26 s and slowest 75 s per upload; one part (`part-ah`) needed a second try,
  and no `starter` was left behind.
  **2026-11-19 (v3.1.6):** 48 parts of 64 MiB plus 5 files went up in 30 min
  (03:14–03:43Z), median 28 s and slowest 39 s per upload; none needed a second
  try. Staging first died on a gpg passphrase timeout (#193) and was redone.
  **2026-12-05 (v3.2.0):** 48 parts of 64 MiB plus 5 files went up in 28 min
  (05:08–05:36Z), median 26 s and slowest 36 s per upload; none needed a second
  try. Staging first died on a gpg passphrase timeout: the run was executing the
  v3.1.6 `owner-release.sh`, which its own ff-main step replaced on disk, so the
  up-front passphrase prompt (#193) never ran. Redone from a copy of the new script.
- **Failed uploads leave a hidden `starter` asset** that blocks every retry of
  the same file name with `400 Bad Request` / `500 Error saving asset`. It is
  NOT shown by `gh release view`; list and delete it with the REST API:
  ```bash
  gh api repos/jarocki/orion/releases/<release-id>/assets --jq '.[]|[.id,.name,.state]|@tsv'
  gh api -X DELETE repos/jarocki/orion/releases/assets/<id>
  ```
- **Keep the host awake** (`caffeinate -i <uploader>`) — a sleeping laptop
  looks exactly like a stalled network.
- **Confirm completion through the API** (`state == "uploaded"` and `size`
  equal to the local file), never by reading a response file that may be
  stale from the previous part.
- Outside the repo directory, `gh release download` needs `-R jarocki/orion`.
