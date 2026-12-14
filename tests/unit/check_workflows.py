"""Structural checks of the CI workflows (DEC-PHASE12-115, DEC-PHASE12-123).

Workflow YAML is configuration, so these checks parse it rather than run it:
GitHub Actions cannot be executed locally. Invoked by test_release_tooling.sh;
prints one PASS/FAIL line per property and exits 1 if any failed.
"""
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
results = []


def check(name, ok):
    results.append(ok)
    print(("  PASS: " if ok else "  FAIL: ") + name)


def load(name):
    with open(WF / name) as f:
        doc = yaml.safe_load(f)
    # PyYAML (YAML 1.1) reads the bare key `on` as boolean True.
    doc["on"] = doc.get("on", doc.get(True))
    return doc


rel = load("release.yml")
steps = rel["jobs"]["release"]["steps"]
by_name = {s.get("name", ""): s for s in steps}

build = by_name["Build ISO in debian:trixie container"]["run"]
first = [line for line in build.splitlines() if line.strip()][0].strip()
check("release.yml build step starts with `set -o pipefail` (P2-5)", first == "set -o pipefail")

# DEC-PHASE13-216 (#240): signing is local only. The passphrase is never a
# repository secret, so release.yml has no signing path at all: it builds,
# gates, uploads the ISO artifact and hands off to owner-release.sh. These
# checks read the parsed YAML, so the decision-block comments that name the
# removed steps do not count; only what the workflow would execute does.
names = [s.get("name", "") for s in steps]
executable = yaml.safe_dump(rel)
check("release.yml reads no GPG secret (DEC-PHASE13-216)",
      "GPG_" not in executable and "secrets.GPG" not in executable)
check("release.yml reads no secret at all", "secrets." not in executable)
signing_actions = ("ghaction-import-gpg", "action-gh-release", "import-gpg", "gpg-sign")
check("release.yml uses no signing or release-drafting action",
      not any(a in str(s.get("uses", "")) for s in steps for a in signing_actions))
gpg_cmd = re.compile(r"^\s*(sudo\s+)?gpg2?\b", re.M)
check("release.yml runs no gpg command and no stage-split-release.sh",
      not any(gpg_cmd.search(s.get("run", "")) or "bash scripts/release/stage-split-release.sh" in s.get("run", "")
              for s in steps))
check("no step refers to the removed can_sign decision (steps.signing)",
      "steps.signing" not in executable and "can_sign" not in executable)
perms = rel["jobs"]["release"].get("permissions")
check("release job token is read-only: permissions == {contents: read}", perms == {"contents": "read"})
check("no `contents: write` anywhere in release.yml", "write" not in yaml.safe_dump(rel.get("permissions", {})) + yaml.safe_dump(perms or {}))
# owner-release.sh's `download` step runs
#   gh run download <run> -n release-artifacts-<run> -D <dir>
# and reads <dir>/output/orionx-phoenix-edition-<tag>.iso(.sha256). upload-artifact
# roots the artifact at the deepest folder all matched paths share; the build log
# under tmp/ is what keeps that root at the workspace (so `output/` stays in the
# artifact). Drop it and the download step breaks.
up = by_name.get("Upload build artifacts to Actions", {})
up_with = up.get("with", {})
up_paths = [p.strip() for p in str(up_with.get("path", "")).splitlines() if p.strip()]
check("artifact name is release-artifacts-${{ github.run_id }} (owner-release download contract)",
      up_with.get("name") == "release-artifacts-${{ github.run_id }}")
check("artifact carries output/*.iso + output/*.iso.sha256",
      {"output/*.iso", "output/*.iso.sha256"} <= set(up_paths))
check("artifact keeps tmp/release-build-iso.log (keeps output/ in the artifact layout)",
      "tmp/release-build-iso.log" in up_paths)
handoff = [s for s in steps if s.get("name", "").startswith("Hand off to the owner")]
h = handoff[0] if handoff else {}
hrun = h.get("run", "")
check("a tag run ends with a hand-off naming owner-release.sh --from download",
      len(handoff) == 1 and str(h.get("if", "")) == "startsWith(github.ref, 'refs/tags/v')"
      and "scripts/release/owner-release.sh --tag ${GITHUB_REF_NAME} --from download" in hrun
      and "release-artifacts-" in hrun and "GITHUB_STEP_SUMMARY" in hrun
      and "stage-split-release.sh" not in hrun)
check("the hand-off is the last step before the summary",
      bool(handoff) and names.index(h["name"]) == len(names) - 2 and names[-1] == "Release summary")
check("the ISO artifact upload still runs on every outcome", str(by_name["Upload build artifacts to Actions"].get("if", "")) == "always()")
check("no step sets continue-on-error (signing is hard-fail)", not any("continue-on-error" in s for s in steps))
check("the unreachable 'Report signing status' step is gone (P3-12)", "Report signing status" not in by_name)
verify = by_name["Verify ISO artifact"]["run"]
check("Verify ISO artifact checks the exact versioned file name", 'orionx-phoenix-edition-${ORIONX_VERSION}.iso' in verify)
check("no `|| true` fallback around release notes (F-20)", "See CHANGELOG.md for full release history" not in yaml.safe_dump(rel))

for wf in ("lint.yml", "e2e-test.yml", "qemu-test.yml"):
    on = load(wf)["on"]
    check(f"{wf} runs on push to release/** (F-02)", "release/**" in on["push"]["branches"])
    check(f"{wf} runs on PRs to release/**", "release/**" in on["pull_request"]["branches"])

lint_steps = [s.get("run", "") for s in load("lint.yml")["jobs"]["lint"]["steps"]]
check("lint.yml runs make lint and make test-unit (what ci-local.sh runs)",
      "make lint" in lint_steps and "make test-unit" in lint_steps)
sys.exit(0 if all(results) else 1)
