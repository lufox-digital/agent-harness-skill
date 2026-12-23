<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!-- SPDX-FileCopyrightText: Lufox Digital GmbH -->

# From a permission risk to a blocked merge

This example follows one change class, the token permissions of this
repository's GitHub Actions workflows, from the requirement to the decision of
the host. It uses the existing harness and adds a policy, a declaration and a
test. It shows this one path. It does not show that defects are prevented in
general, and it does not measure a benefit of asking for risks before a change.

## Requirement

Security requirement 3 in [SECURITY-ASSURANCE.md](../../docs/SECURITY-ASSURANCE.md#security-requirements):
"The workflows of this repository run with no token permission unless a job
names it." A permission change may add a scope that a job needs. It must keep
two properties: no scope applies to a whole workflow, and every granted scope
is named by the job that uses it.

## Risks

| Risk of a permission change | Handled by |
| --- | --- |
| A workflow grants scopes to every job, or leaves the repository default in force | Check `PERM-01` |
| A job uses `write-all` or `read-all`, also through a YAML alias, so nobody sees the scopes in the review | Check `PERM-01` |
| A job names a scope that it does not need | Decision of the maintainer who merges: the scope is visible in the diff, but the check cannot know what the called workflow needs |
| The pull request changes the check itself | Decision of the maintainer who merges. The policy comes from a pinned commit, so editing [checkpoints.yaml](checkpoints.yaml) alone fails the test, but a pull request can also change the pin or the test |
| A reusable workflow called at `@main` starts to use its scopes differently | Unresolved: a change there does not run this check |

## Path

1. [checkpoints.yaml](checkpoints.yaml) holds `PERM-01`. It reads every tracked workflow file.
2. [harness.yml](harness.yml) pins the commit of that policy and lists `PERM-01` in `require_pass`.
3. [tests/workflow-permissions-gate.sh](../../tests/workflow-permissions-gate.sh) runs `run-shipped-checkpoints.sh` with the pinned policy and a pinned checkpoint runner, first on fixtures and then on this repository.
4. The `tests / Skill Tests` job runs every file in `tests/` on each pull request. No agent has to remember the check.
5. Branch protection of `main` requires `tests / Skill Tests`.

Steps 1 to 3 are specific to this example. The harness script, the test job and
the branch protection exist independently of it.

## Reproduce it

You need Bash 4 or later, Git, [yq](https://github.com/mikefarah/yq), jq and network access to github.com.

```bash
bash tests/workflow-permissions-gate.sh
```

| Exit | Meaning |
| --- | --- |
| 0 | Every fixture has its expected verdict and this repository satisfies `PERM-01` |
| 1 | A tracked workflow violates `PERM-01`, a fixture has the wrong verdict, or `checkpoints.yaml` differs from the pinned commit |
| 2 | Incomplete verification: a tool, a pinned commit or the result is missing, or a workflow cannot be read. This is no statement about the permissions |

The last lines of the output say which case it is; the CI job itself ends with
exit 1 for each of them. The output does not name the faulty workflow, so look at
the changes in `.github/workflows`.

To try a faulty change, replace `permissions: {}` in a workflow with
`permissions: write-all` and run the test again. To change the policy, commit
and push `checkpoints.yaml`, then set `ref` in `harness.yml` to that commit in a
second commit. A later amend or rebase of the first commit makes the pin invalid.

## Evidence and inputs

The output names the tested commit (in a pull request GitHub's merge commit), the Git tree ID of `.github/workflows`, the
policy commit and the runner commit. The test stores no result, so a changed
workflow is always checked again. GitHub binds the required check to the head
commit: after each push the pull request is blocked until the check has passed
for the new head.

A local exit code proves only that the check works. The merge control is the
host's decision, which is recorded here.

## Observed on GitHub

Draft pull request [#173](https://github.com/lufox-digital/agent-harness-skill/pull/173)
went through these variants on 2026-12-22 and was closed without a merge. The
other required checks (`Skill Validation / Skill Validation`, `DCO` and
`All security checks`) had passed and no review thread was open when each row
was read. `mergeStateStatus` is the value from GitHub's GraphQL API. A draft can
be `CLEAN`, so the draft state does not cause `BLOCKED`.

| Head | Variant | `tests / Skill Tests` | `mergeStateStatus` |
| --- | --- | --- | --- |
| [81e82d6](https://github.com/lufox-digital/agent-harness-skill/commit/81e82d6) | Faulty: `contents: read` for a whole workflow | [failure, violation](https://github.com/lufox-digital/agent-harness-skill/actions/runs/51178136499) | `BLOCKED` |
| [9f65f77](https://github.com/lufox-digital/agent-harness-skill/commit/9f65f77) | Faulty: `write-all` on a job through an alias | [failure, violation](https://github.com/lufox-digital/agent-harness-skill/actions/runs/51181931243) | `BLOCKED` |
| [05bc21d](https://github.com/lufox-digital/agent-harness-skill/commit/05bc21d) | Incomplete: the pinned policy commit does not exist | [failure, `INCOMPLETE`](https://github.com/lufox-digital/agent-harness-skill/actions/runs/51183321490) | `BLOCKED` |
| [bef0814](https://github.com/lufox-digital/agent-harness-skill/commit/bef0814) | Valid: the job names one more scope | [success](https://github.com/lufox-digital/agent-harness-skill/actions/runs/51186676404) | `UNSTABLE` |
| [73e87d5](https://github.com/lufox-digital/agent-harness-skill/commit/73e87d5) | Faulty: `read-all` on a job, pushed after the pass | [failure, violation](https://github.com/lufox-digital/agent-harness-skill/actions/runs/51188775030) | `BLOCKED` |

`UNSTABLE` means that the pull request can be merged although a check fails that is
not required. Here that is `drift / Template drift`, because the changed workflow
differs from the organisation's template. The host shows a violation and an
incomplete verification with the same check conclusion; the log tells them apart.
The last line of the test's own output was:

- 81e82d6, 9f65f77 and 73e87d5: `FAIL: a workflow violates PERM-01` (the test now prints "a tracked workflow")
- 05bc21d: `INCOMPLETE: a pinned commit could not be fetched`

Directly after the push of 73e87d5, while its checks were queued, the state was
`BLOCKED` again. The pass of bef0814 did not count for the new head.

Read the current state with:

```bash
gh api repos/lufox-digital/agent-harness-skill/branches/main/protection \
  --jq '{contexts: .required_status_checks.contexts, admins: .enforce_admins.enabled}'
gh api repos/lufox-digital/agent-harness-skill/rules/branches/main --jq '.[] | [.type, .ruleset_id]'
gh pr view <number> -R lufox-digital/agent-harness-skill --json mergeStateStatus,statusCheckRollup
```

The first command needs admin access to the repository. The last one works for an
open pull request; GitHub reports `UNKNOWN` for a closed one. To observe the host
decision again, open a draft pull request with a faulty change to
`.github/workflows/labeler.yml`, wait for its checks, read the state and close it.
That workflow runs on `pull_request_target`, so GitHub never executes the changed
file.

## Bypass

- Branch protection has `enforce_admins` switched off, so its required checks do not bind repository admins.
- The `merge-queue` ruleset on `main` has no bypass actors. The API reported `current_user_can_bypass: never` to an account with the admin role.
- GitHub refused direct merges into `main` on 2026-12-10 and 2026-12-12, although the required checks had passed, with "Changes must be made through the merge queue" (rule suites 5709942718, 5761583914 and 5761584596, actor `renovate[bot]`). The rule suites of the month before 2026-12-22 contain no bypass.
- An admin can change both settings. Whether an admin can merge a pull request whose required check fails was not tried, so that part is the reported configuration and not an observation.

```bash
gh api repos/lufox-digital/agent-harness-skill/rulesets/rule-suites/5761584596 --jq '.rule_evaluations[] | [.rule_type, .result, .details]'
```

## What was learned

The record follows the [learning contract](https://github.com/lufox-digital/retro-skill/blob/main/skills/retro/references/learning-contract.md)
and the [attempt history](https://github.com/lufox-digital/retro-skill/blob/main/skills/retro/references/prior-attempts.md) of the retro skill.

| Field | Entry |
| --- | --- |
| Problem | The first draft of `PERM-01` tested only the top level. A job with `permissions: write-all` passed |
| Attempt and prediction | [93414796](https://github.com/lufox-digital/agent-harness-skill/commit/93414796c2ace907324c358e8a63e0052d3c3405) rejected a plain string on a job. Prediction: every shorthand is found |
| Observation | The prediction was wrong. A review found that an alias to `write-all` passed, because it has another YAML tag. The same review found that a file named `[a].yml` was replaced by `a.yml` |
| Decision | Accept only a map after aliases are resolved, instead of rejecting known shorthands ([2e6dbeb5](https://github.com/lufox-digital/agent-harness-skill/commit/2e6dbeb5a035779cbe391fb29d6062f09ca7ec99)) |
| Owner | `PERM-01` and its fixtures in `tests/workflow-permissions-gate.sh`. The rule concerns this repository's workflows, so no other skill owns it |
| Later variant | The alias in a real workflow of this repository, in pull request #173, stopped the required check |
| Not shown | Whether the check changes how later permission changes are written |

## Related

[Approval before a TYPO3 content move](../move-approval/README.md) uses the same
`require_pass` contract with a functional test and a local Git server.
