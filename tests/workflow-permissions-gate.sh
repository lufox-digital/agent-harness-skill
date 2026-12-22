#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
# tests/workflow-permissions-gate.sh — the reference path from a risk to a
# required host check (examples/workflow-permissions/README.md).
#
# Runs the pinned policy with the real checkpoint runner: first on fixtures
# with a known verdict, then on this repository. The Skill Tests job runs this
# file and is a required check on main, so a violation here blocks the merge.
#
# Needs the network once: the runner and the policy come from their pinned
# commits. A fetch that fails is incomplete verification and fails the file.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EXAMPLE="$ROOT/examples/workflow-permissions"
HARNESS="$ROOT/skills/agent-harness/scripts/run-shipped-checkpoints.sh"
# automated-assessment-skill v2.21.2
export HARNESS_RUNNER_REF=867bbb53628782f5f21e95dd32eaf7bfffbb25c5
runner_url=https://github.com/lufox-digital/automated-assessment-skill.git
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

for tool in git yq jq; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "INCOMPLETE: $tool is not installed"
        exit 2
    fi
done

policy_repo=$(yq -r '.skills[0].repo' "$EXAMPLE/harness.yml")
policy_ref=$(yq -r '.skills[0].ref' "$EXAMPLE/harness.yml")
policy_path=$(yq -r '.skills[0].path' "$EXAMPLE/harness.yml")

# One fetch per pinned commit, shared by all cases below.
fetch() { # fetch <url> <ref> <cache name>
    git init -q "$WORK/cache/$3"
    git -C "$WORK/cache/$3" fetch -q --depth 1 "$1" "$2" &&
        git -C "$WORK/cache/$3" checkout -q FETCH_HEAD
}
slug() { printf '%s' "$1__$2" | tr '/:' '__'; }
if ! fetch "$runner_url" "$HARNESS_RUNNER_REF" "$(slug "$runner_url" "$HARNESS_RUNNER_REF")" ||
    ! fetch "https://github.com/$policy_repo.git" "$policy_ref" "$(slug "$policy_repo" "$policy_ref")"; then
    echo "INCOMPLETE: a pinned commit could not be fetched"
    exit 2
fi
export HARNESS_SKILL_CACHE="$WORK/cache"

failed=0
verdict() { # verdict <case> <expected exit> <declaration> <project>
    local rc=0
    bash "$HARNESS" --declaration "$3" "$4" > "$WORK/out" 2>&1 || rc=$?
    if [[ $rc == "$2" ]]; then
        echo "  ok   $1 (exit $rc)"
    else
        echo "  FAIL $1: expected exit $2, got $rc"
        cat "$WORK/out"
        failed=1
    fi
}

project="$WORK/project"
workflow() { # workflow <file name> <content>
    mkdir -p "$project/.github/workflows"
    printf '%b' "$2" > "$project/.github/workflows/$1"
    git -C "$project" add .
}
good='permissions: {}\njobs:\n  a:\n    permissions:\n      contents: read\n'
git init -q "$project"

echo "Fixtures"
verdict "no workflow directory: incomplete" 2 "$EXAMPLE/harness.yml" "$project"
workflow a.yml "$good"
verdict "scopes named by the job: pass" 0 "$EXAMPLE/harness.yml" "$project"
# No result is stored, so the pass above cannot cover the changed input.
workflow a.yml 'permissions:\n  contents: read\njobs: {}\n'
verdict "scope granted to every job: fail" 1 "$EXAMPLE/harness.yml" "$project"
workflow a.yml 'jobs:\n  a:\n    runs-on: x\n'
verdict "repository default permissions: fail" 1 "$EXAMPLE/harness.yml" "$project"
workflow a.yml 'permissions: {}\njobs:\n  a:\n    permissions: write-all\n'
verdict "write-all on a job: fail" 1 "$EXAMPLE/harness.yml" "$project"
workflow a.yml "$good"
workflow b.yaml "${good}"'  b:\n    permissions: read-all\n'
verdict "read-all on the second job of another file: fail" 1 "$EXAMPLE/harness.yml" "$project"
workflow b.yaml "$good"
verdict "both files corrected: pass" 0 "$EXAMPLE/harness.yml" "$project"
workflow b.yaml 'permissions: {}\nenv:\n  P: &all write-all\njobs:\n  a:\n    permissions: *all\n'
verdict "alias that resolves to write-all: fail" 1 "$EXAMPLE/harness.yml" "$project"
workflow b.yaml 'permissions: {}\njobs:\n  a:\n    permissions:\n'
verdict "permissions key without a value: fail" 1 "$EXAMPLE/harness.yml" "$project"
workflow b.yaml 'permissions: {}\njobs:\n  a:\n    permissions: &p\n      contents: read\n  b:\n    permissions: *p\n'
verdict "alias that resolves to named scopes: pass" 0 "$EXAMPLE/harness.yml" "$project"
# File names reach the check unchanged: '[a].yml' would match a.yml as a glob.
bad='permissions: write-all\njobs: {}\n'
for name in 'with space.yml' '[a].yml' '*.yml'; do
    workflow "$name" "$good"
    verdict "file name '$name', valid: pass" 0 "$EXAMPLE/harness.yml" "$project"
    workflow "$name" "$bad"
    verdict "file name '$name', faulty: fail" 1 "$EXAMPLE/harness.yml" "$project"
    git -C "$project" rm -q -f -- ":(literal).github/workflows/$name"
done
# GitHub runs only the files directly in the directory.
mkdir "$project/.github/workflows/sub"
workflow sub/c.yml "$bad"
verdict "faulty file in a subdirectory, which GitHub does not run: pass" 0 "$EXAMPLE/harness.yml" "$project"
git -C "$project" rm -q -f .github/workflows/sub/c.yml
yq '.skills[0].path = "no/such/file.yaml"' "$EXAMPLE/harness.yml" > "$WORK/broken.yml"
workflow b.yaml 'permissions: []\njobs: {}\n'
verdict "top-level permissions are no map: fail" 1 "$EXAMPLE/harness.yml" "$project"
git -C "$project" rm -q -f -r .github/workflows
workflow notes.txt 'none\n'
verdict "no workflow file: fail" 1 "$EXAMPLE/harness.yml" "$project"
verdict "policy cannot be resolved: incomplete" 2 "$WORK/broken.yml" "$project"

if ! cmp -s "$ROOT/$policy_path" "$WORK/cache/$(slug "$policy_repo" "$policy_ref")/$policy_path"; then
    echo "  FAIL $policy_path differs from the pinned commit: move the ref in harness.yml"
    failed=1
fi
[[ $failed == 0 ]] || exit 1

# A workflow that cannot be read says nothing about its permissions.
unreadable() { # unreadable <project>: prints the first tracked workflow yq cannot read
    local file
    while IFS= read -r -d '' file; do
        yq '.' "$1/$file" >/dev/null 2>&1 || { printf '%s\n' "$file"; return 0; }
    done < <(git -C "$1" ls-files -z ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml')
    return 1
}
workflow a.yml "$good"
if unreadable "$project" >/dev/null; then
    echo "  FAIL a readable workflow is reported as unreadable"
    exit 1
fi
workflow b.yaml 'permissions: {\n'
if [[ $(unreadable "$project") != .github/workflows/b.yaml ]]; then
    echo "  FAIL a workflow that is not valid YAML is not reported"
    exit 1
fi

echo "This repository"
if ! candidate=$(git -C "$ROOT" rev-parse HEAD) || ! tree=$(git -C "$ROOT" rev-parse HEAD:.github/workflows); then
    echo "INCOMPLETE: no Git checkout with workflows"
    exit 2
fi
echo "  candidate  $candidate"
echo "  workflows  $tree"
[[ -z $(git -C "$ROOT" status --porcelain -- .github/workflows) ]] || echo "  workflows have uncommitted changes"
echo "  policy     $policy_ref"
echo "  runner     $HARNESS_RUNNER_REF"
if file=$(unreadable "$ROOT"); then
    echo "INCOMPLETE: $file cannot be read"
    exit 2
fi
rc=0
bash "$HARNESS" --declaration "$EXAMPLE/harness.yml" "$ROOT" || rc=$?
case $rc in
    0) echo "PASS: every tracked workflow satisfies PERM-01" ;;
    1) echo "FAIL: a tracked workflow violates PERM-01" ;;
    *) echo "INCOMPLETE: PERM-01 was not established for this candidate" ;;
esac
exit "$rc"
