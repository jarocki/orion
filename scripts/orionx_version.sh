# shellcheck shell=bash
# Orion-X version reader for shell tools (#242, DEC-PHASE13-208).
#
# /etc/orionx-version is the one authority for the release identity; hook 0700
# is its only writer. This file is the one shell parser of it, and
# scripts/orionx_version.py is the one Python parser. Every tool's --version,
# the login banner and orionx-diag read through one of the two; none parses
# the file itself. tests/unit/test_orionx_version.sh holds the two readers to
# byte-identical output.
#
# The file is PARSED, never sourced: GIT_HEAD_TITLE is a free-text commit
# subject (the v3.2.0 file holds "... fallback (DEC-PHASE13-130)"), and
# sourcing that is a syntax error, the bug /etc/orionx-build-env hit on
# 2026-08-19. Each line is split on its first "=".
#
# ORIONX_VERSION_FILE overrides the path for tests; on the deck it is unset.
#
#   . /opt/orionx/scripts/orionx_version.sh
#   orionx_version_main orionx-mesh "$@"     # one line; --verbose adds details

orionx_version_get() {   # KEY -> prints the value; returns 1 if absent
    local f="${ORIONX_VERSION_FILE:-/etc/orionx-version}" key="$1" line
    [ -r "$f" ] || return 1
    while IFS= read -r line || [ -n "$line" ]; do
        case "$line" in
            "$key="*) printf '%s\n' "${line#*=}"; return 0 ;;
        esac
    done < "$f"
    return 1
}

orionx_version_tag() {   # the release tag, or unknown-build
    local v
    v="$(orionx_version_get ISO_VERSION)" || v=""
    printf '%s\n' "${v:-unknown-build}"
}

orionx_version_line() {  # TOOL -> "TOOL <tag> (<sha>, built <date>)"
    local tool="$1" f="${ORIONX_VERSION_FILE:-/etc/orionx-version}" sha ts
    if [ ! -r "$f" ]; then
        printf '%s unknown-build (no %s: not running on an Orion-X image)\n' "$tool" "$f"
        return 0
    fi
    sha="$(orionx_version_get GIT_HEAD_SHA)" || sha=""
    ts="$(orionx_version_get BUILD_TIMESTAMP)" || ts=""
    printf '%s %s (%s, built %s)\n' "$tool" "$(orionx_version_tag)" "${sha:-unknown}" "${ts%%T*}"
}

orionx_version_details() {   # the block behind the UI hover and --version --verbose
    local f="${ORIONX_VERSION_FILE:-/etc/orionx-version}" ed desc sha title ts origin model
    if [ ! -r "$f" ]; then
        printf 'Orion-X: no %s (not running on an Orion-X image)\n' "$f"
        return 0
    fi
    ed="$(orionx_version_get EDITION)" || ed=""
    desc="$(orionx_version_get GIT_DESCRIBE)" || desc=""
    sha="$(orionx_version_get GIT_HEAD_SHA)" || sha=""
    title="$(orionx_version_get GIT_HEAD_TITLE)" || title=""
    ts="$(orionx_version_get BUILD_TIMESTAMP)" || ts=""
    origin="$(orionx_version_get BUILD_ORIGIN)" || origin=""
    model="$(orionx_version_get NEBULA_MODEL_TAG)" || model=""
    printf 'Orion-X %s %s\n' "${ed:-Phoenix Edition}" "$(orionx_version_tag)"
    printf '  Release:  %s\n' "$(orionx_version_tag)"
    printf '  Source:   %s\n' "${desc:-unknown}"
    printf '  Commit:   %s %s\n' "${sha:-unknown}" "${title:-unknown}"
    printf '  Built:    %s (%s)\n' "${ts:-unknown}" "${origin:-unknown}"
    printf '  Nebula:   %s\n' "${model:-unknown}"
    printf '  From:     %s\n' "$f"
}

orionx_version_main() {  # TOOL [--verbose] -> prints; always returns 0
    local tool="$1"; shift
    orionx_version_line "$tool"
    case " $* " in
        *" --verbose "*|*" -v "*) orionx_version_details ;;
    esac
    return 0
}
