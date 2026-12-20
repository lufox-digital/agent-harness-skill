#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
# Local experiment only. Never pushes to a configured remote.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
harness=$(cd "$here/../.." && pwd)
nr=$(cd "${1:?nr-llm checkout}" && pwd)
assessment=$(cd "${2:?assessment checkout}" && pwd)
runner=skills/automated-assessment/scripts/run-checkpoints.sh
ref=829cdb1ce8453e885938069ba7681e89151fe691
git -C "$assessment" diff --exit-code "$ref" -- skills/automated-assessment/scripts
tmp=$(mktemp -d)
work=$(mktemp -d "$nr/.Build/move.XXXXXXXX")
trap 'rm -rf "$tmp" "$work"' EXIT
testfile=Tests/Functional/Service/Agent/MoveResumeAcceptanceTest.php
cd "$nr"
# Include the tracked worktree delta and the untracked dependency lock.
snapshot() {
    git rev-parse HEAD
    git diff --binary HEAD | git hash-object --stdin
    git hash-object composer.lock "$testfile"
}
snapshot > "$tmp/inputs"
# A controlled faulty request asks for column zero despite the expected 100.
# The separate copy leaves the consumer checkout and all access controls intact.
sed "s/'column' => self::COLUMN/'column' => 0/" "$testfile" > "$work/MoveResumeAcceptanceTest.php"
for variant in good wrong; do
    file="$testfile"
    if [[ $variant == wrong ]]; then file="$work/MoveResumeAcceptanceTest.php"; fi
    cp "$tmp/inputs" "$tmp/$variant.manifest"
    git hash-object "$file" >> "$tmp/$variant.manifest"
    rc=0
    ./Build/Scripts/runTests.sh -s functional -- --fail-on-skipped --fail-on-empty-test-suite \
        --log-junit "$work/$variant.xml" "$file" || rc=$?
    snapshot | cmp - "$tmp/inputs"
    python3 "$here/verdict.py" "$work/$variant.xml" "$rc" > "$tmp/$variant"
done
grep -qx pass "$tmp/good"
grep -qx fail "$tmp/wrong"

# A throwaway Git server accepts a candidate manifest only after require_pass.
# The receipts stay outside the pushed repository and are keyed by its commit.
export GIT_CONFIG_GLOBAL=/dev/null
export GIT_AUTHOR_NAME=Fixture GIT_AUTHOR_EMAIL=fixture@example.org
export GIT_COMMITTER_NAME=Fixture GIT_COMMITTER_EMAIL=fixture@example.org
cd "$tmp"
git init -q --bare server.git
git init -q client
git init -q policy
cp "$here/checkpoints.yaml" policy/
git -C policy add checkpoints.yaml
git -C policy commit -qm policy
policy=$(git -C policy rev-parse HEAD)
mkdir -p cache receipts
ln -s "$tmp/policy" "cache/pilot_move__$policy"
ln -s "$assessment" "cache/https___github.com_lufox-digital_automated-assessment-skill.git__$ref"
test -f "$assessment/$runner"
mkdir .harness
cat > .harness/checkpoints.yml <<YAML
skills:
  - repo: pilot/move
    ref: $policy
    path: checkpoints.yaml
    require_pass: [MOVE-01]
YAML
export PILOT_ROOT="$tmp" HARNESS_RUNNER_REF="$ref" HARNESS_SKILL_CACHE="$tmp/cache"
export PILOT_RUNNER="$harness/skills/agent-harness/scripts/run-shipped-checkpoints.sh"
cat > server.git/hooks/pre-receive <<'HOOK'
#!/usr/bin/env bash
set -eu
read -r _ candidate branch
[[ $branch == refs/heads/main ]]
cd "$PILOT_ROOT"
test -s .harness/checkpoints.yml
rc=0
bash "$PILOT_RUNNER" "$PILOT_ROOT/receipts/$candidate" || rc=$?
echo "$rc" > "$PILOT_ROOT/decision"
exit "$rc"
HOOK
chmod +x server.git/hooks/pre-receive
for variant in wrong missing changed good; do
    cp good.manifest client/manifest
    case "$variant" in
        wrong) cp wrong.manifest client/manifest ;;
        missing) echo unverified >> client/manifest ;;
        changed) echo new-policy >> client/manifest ;;
    esac
    git -C client add manifest
    git -C client commit -qm "$variant"
    candidate=$(git -C client rev-parse HEAD)
    mkdir "receipts/$candidate"
    case "$variant" in
        wrong) expected=1; source=wrong ;;
        good) expected=0; source=good ;;
        changed) expected=2; source=good ;;
        missing) expected=2; source=none ;;
    esac
    if [[ $source != none ]] && cmp -s client/manifest "$source.manifest"; then
        cp "$source" "receipts/$candidate/verdict"
    fi
    : > decision
    rc=0
    git -C client push "$tmp/server.git" HEAD:refs/heads/main || rc=$?
    test "$(cat decision)" = "$expected"
    if [[ $expected == 0 ]]; then
        test "$rc" = 0
        test "$(git -C server.git rev-parse refs/heads/main)" = "$candidate"
    else
        test "$rc" != 0
        if git -C server.git show-ref --verify --quiet refs/heads/main; then exit 1; fi
    fi
    echo "$variant: gate=$expected push=$rc"
done
