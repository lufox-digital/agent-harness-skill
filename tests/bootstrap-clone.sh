#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
#
# tests/bootstrap-clone.sh — a bootstrapped repository must verify in a clone.
#
# CI verifies a fresh checkout, which holds only what git stores. The test
# creates the artefacts of the bootstrap table in SKILL.md, commits them, and
# runs the vendored verify-harness.sh in a clone, once per platform.

set -uo pipefail

# The user's git configuration must not decide the result, and an inherited
# GIT_DIR (git sets it for hooks and `rebase --exec`) would send the commits of
# the fixture into the calling repository.
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
unset GIT_TEMPLATE_DIR
while read -r var; do unset "$var"; done < <(git rev-parse --local-env-vars)

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL="$(cd "$HERE/.." && pwd)/skills/agent-harness"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

fail=0
check() { # check <name> <expected> <actual>
    local name="$1" expected="$2" actual="$3"
    if [[ "$expected" == "$actual" ]]; then
        echo "  ok   $name"
    else
        echo "  FAIL $name: expected '$expected', got '$actual'"
        fail=1
    fi
}

# artefacts <platform>: "<path> <template>" for each table row with a template
artefacts() {
    local platform="$1"
    awk -F'|' -v platform="$platform" '
        /^### 2\. Bootstrap/ { on = 1; next }
        /^###? / { on = 0 }
        on && /`templates\// && (index($4, "All") || index($4, platform)) {
            path = $2; template = $3
            if (path ~ /Makefile harness targets/) path = " `Makefile`"
            gsub(/^[^`]*`|`.*$/, "", path); gsub(/^[^`]*`|`.*$/, "", template)
            print path, template
        }' "$SKILL/SKILL.md"
}

# bootstrap <dir> <platform>: two rows for one path are jobs of one file
bootstrap() {
    local dir="$1" platform="$2" path template
    # Without its own repository, `git -C` below would write into one around it.
    if ! git init -q "$dir"; then
        echo "  FAIL git init failed in $dir"
        exit 1
    fi
    while read -r path template; do
        if [[ ! -f "$SKILL/$template" || ! -s "$SKILL/$template" ]]; then
            echo "  FAIL the bootstrap table names $template, which is no file or empty"
            exit 1
        fi
        mkdir -p "$dir/$(dirname "$path")"
        if ! sed -E 's/\{\{[A-Z0-9_]+\}\}/main/g' "$SKILL/$template" >> "$dir/$path"; then
            echo "  FAIL $template could not be rendered"
            exit 1
        fi
    done < <(artefacts "$platform")
    mkdir -p "$dir/scripts" "$dir/.harness"
    cp "$SKILL/scripts/verify-harness.sh" "$dir/scripts/"
    printf 'skills: []\n' > "$dir/.harness/checkpoints.yml"
    git -C "$dir" add -A --force
    git -C "$dir" -c user.email=t@t.t -c user.name=t -c commit.gpgsign=false commit -qm init
}

echo "bootstrap, commit, clone, verify:"
for platform in GitHub GitLab Forgejo; do
    rows="$(artefacts "$platform")"
    if [[ "$(wc -l <<<"$rows")" -lt 7 || "$rows" != *"Makefile templates/"* ]]; then
        echo "  FAIL the bootstrap table of SKILL.md was not read"
        exit 1
    fi
    bootstrap "$WORK/$platform" "$platform"
    git clone -q "$WORK/$platform" "$WORK/$platform-clone"
    out="$(cd "$WORK/$platform-clone" && PLATFORM="${platform,,}" bash scripts/verify-harness.sh --level=2 --format=text 2>&1)"
    rc=$?
    check "$platform: the clone passes level 2" 0 "$rc"
    check "$platform: every reference in AGENTS.md resolves" yes \
        "$(grep -q 'All references resolve' <<<"$out" && echo yes || echo no)"
    [[ "$rc" -eq 0 ]] || printf '%s\n' "$out"
done

exit "$fail"
