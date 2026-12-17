#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
# tests/ci-checkpoints.sh — run checkpoints AH-12 and AH-37 against fixtures.
#
# Both read the CI files of the assessed repository, as scripts/verify-harness.sh
# does in check_ci_workflow and check_shipped_checkpoints, and follow its rules:
# a comment does not run a job, and on Forgejo/Gitea one workflow directory is
# read, the first of .forgejo/workflows, .gitea/workflows and .github/workflows
# that git tracks a file in (#140, #141). The assessment runner screens a
# multi-line body as a script, writes it to a temp file and runs `bash <file>`:
# exit 0 is a pass, anything else a fail. This test runs the bodies the same way.

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
CHECKPOINTS="$ROOT/skills/agent-harness/checkpoints.yaml"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

# yq reads the bodies. Missing it locally is a skip; in CI it is a failure,
# so the checkpoints are never left untested without a red job saying so.
if ! command -v yq >/dev/null 2>&1; then
    if [[ "${CI:-}" == "true" ]]; then
        echo "FAIL: yq not installed, AH-12 and AH-37 not tested"
        exit 1
    fi
    echo "SKIP: yq not installed"
    exit 0
fi
if ! command -v git >/dev/null 2>&1; then
    if [[ "${CI:-}" == "true" ]]; then
        echo "FAIL: git not installed, AH-12 and AH-37 not tested"
        exit 1
    fi
    echo "SKIP: git not installed"
    exit 0
fi

for id in AH-12 AH-37; do
    yq -r ".mechanical[] | select(.id == \"$id\") | (.pattern // .command)" "$CHECKPOINTS" \
        > "$WORK/$id.sh"
    if ! grep -q 'workflows' "$WORK/$id.sh"; then
        echo "FAIL: $id body not found in $CHECKPOINTS"
        exit 1
    fi
done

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

# run <id> <file> <content> [<file> <content> ...] [-- <path to stage> ...] -> pass|fail
# Content @dir makes an empty directory. The fixture is a git repository, and
# only the paths after -- are staged; NOGIT=1 leaves git out. Each call gets a
# fresh directory: it runs in a command substitution.
run() {
    local id="$1" d file content
    shift
    d=$(mktemp -d "$WORK/repo.XXXXXX")
    while [[ $# -ge 2 ]]; do
        file="$1"
        [[ "$file" == "--" ]] && break
        content="$2"
        shift 2
        if [[ "$content" == "@dir" ]]; then
            mkdir -p "$d/$file"
            continue
        fi
        mkdir -p "$(dirname "$d/$file")"
        printf '%s\n' "$content" > "$d/$file"
    done
    local sep="${1:-}"
    [[ "$sep" == "--" ]] && shift
    if [[ -z "${NOGIT:-}" ]]; then
        git init -q "$d"
        [[ $# -gt 0 ]] && git -C "$d" add -- "$@"
    fi
    if ( cd "$d" && GIT_CEILING_DIRECTORIES="$WORK" "$BASH" "$WORK/$id.sh" ) >/dev/null 2>&1; then
        echo pass
    else
        echo fail
    fi
}

HV='jobs:
  v:
    steps:
      - run: bash verify-harness.sh'
CP='jobs:
  cp:
    steps:
      - run: bash run-shipped-checkpoints.sh'
OTHER='jobs:
  t:
    steps:
      - run: make test'

echo "AH-12 (CI harness verification workflow exists):"
check "nothing fails" fail "$(run AH-12 README.md hello -- README.md)"
check ".github/workflows/harness-verify.yml passes" pass \
    "$(run AH-12 .github/workflows/harness-verify.yml "$HV" -- .github)"
check ".gitea/workflows/harness-verify.yml passes" pass \
    "$(run AH-12 .gitea/workflows/harness-verify.yml "$HV" -- .gitea)"
check "a tracked .forgejo/workflows hides .gitea/workflows (#140)" fail \
    "$(run AH-12 .gitea/workflows/harness-verify.yml "$HV" .forgejo/workflows/test.yml "$OTHER" -- .gitea .forgejo)"
check "an empty .forgejo/workflows does not hide .gitea/workflows" pass \
    "$(run AH-12 .gitea/workflows/harness-verify.yml "$HV" .forgejo/workflows @dir -- .gitea)"
check "a .forgejo/workflows with untracked files only does not hide .gitea/workflows" pass \
    "$(run AH-12 .gitea/workflows/harness-verify.yml "$HV" .forgejo/workflows/test.yml "$OTHER" -- .gitea)"
check "outside git, an empty .forgejo/workflows does not hide .gitea/workflows" pass \
    "$(NOGIT=1 run AH-12 .gitea/workflows/harness-verify.yml "$HV" .forgejo/workflows @dir)"
# GitHub reads .github/workflows whatever else exists, and the checkpoint does
# not know the platform, so the workflow there counts beside a .forgejo/workflows.
check ".github/workflows/harness-verify.yml passes beside a tracked .forgejo/workflows" pass \
    "$(run AH-12 .github/workflows/harness-verify.yml "$HV" .forgejo/workflows/test.yml "$OTHER" -- .github .forgejo)"
check "a .gitlab-ci.yml harness job passes" pass \
    "$(run AH-12 .gitlab-ci.yml 'harness-verify:
  script: bash verify-harness.sh # the harness' -- .gitlab-ci.yml)"
check "a .gitlab-ci.yml that names the job in a comment only fails (#140)" fail \
    "$(run AH-12 .gitlab-ci.yml '# harness-verify was removed
test:
  script: make test # later: bash verify-harness.sh' -- .gitlab-ci.yml)"

echo "AH-37 (.harness/checkpoints.yml is run by a CI job):"
check "no runner fails" fail "$(run AH-37 .github/workflows/test.yml "$OTHER" -- .github)"
check "a runner under .github/workflows passes" pass \
    "$(run AH-37 .github/workflows/checkpoints.yml "$CP" -- .github)"
check "a runner under .gitea/workflows passes (#140)" pass \
    "$(run AH-37 .gitea/workflows/checkpoints.yml "$CP" -- .gitea)"
check "a runner under .forgejo/workflows passes" pass \
    "$(run AH-37 .forgejo/workflows/checkpoints.yml "$CP" -- .forgejo)"
check "a tracked .forgejo/workflows hides .gitea/workflows" fail \
    "$(run AH-37 .gitea/workflows/checkpoints.yml "$CP" .forgejo/workflows/test.yml "$OTHER" -- .gitea .forgejo)"
check "an empty .forgejo/workflows does not hide .gitea/workflows" pass \
    "$(run AH-37 .gitea/workflows/checkpoints.yml "$CP" .forgejo/workflows @dir -- .gitea)"
check "a .forgejo/workflows with untracked files only does not hide .gitea/workflows" pass \
    "$(run AH-37 .gitea/workflows/checkpoints.yml "$CP" .forgejo/workflows/test.yml "$OTHER" -- .gitea)"
# GitHub reads .github/workflows whatever else exists, and the checkpoint does
# not know the platform, so a runner there counts beside a .forgejo/workflows.
check "a runner under .github/workflows passes beside a tracked .forgejo/workflows" pass \
    "$(run AH-37 .github/workflows/checkpoints.yml "$CP" .forgejo/workflows/test.yml "$OTHER" -- .github .forgejo)"
check "a commented-out runner fails (#140)" fail \
    "$(run AH-37 .github/workflows/checkpoints.yml 'jobs:
  cp:
    steps:
      # run: bash run-shipped-checkpoints.sh
      - run: echo nothing' -- .github)"
check "a runner in a trailing comment of .gitlab-ci.yml fails" fail \
    "$(run AH-37 .gitlab-ci.yml 'test:
  script: make test # later: bash run-shipped-checkpoints.sh' -- .gitlab-ci.yml)"
check "a runner in .gitlab-ci.yml passes" pass \
    "$(run AH-37 .gitlab-ci.yml 'harness-checkpoints:
  script: bash run-shipped-checkpoints.sh' -- .gitlab-ci.yml)"

echo
if [[ "$fail" -eq 0 ]]; then
    echo "All AH-12 and AH-37 tests passed"
else
    echo "Some AH-12 and AH-37 tests FAILED"
fi
exit "$fail"
