<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!-- SPDX-FileCopyrightText: Lufox Digital GmbH -->

# Contributing to agent-harness-skill

The organisation-wide rules apply: [Contributing to Lufox Projects](https://github.com/lufox-digital/.github/blob/main/CONTRIBUTING.md) covers commit messages, commit signing, the DCO sign-off and the pull request flow. This file adds what is specific to this repository.

## Setup

You need `bash`, `git`, `python3`, [`shellcheck`](https://www.shellcheck.net/), [`yq`](https://github.com/mikefarah/yq) and [`jq`](https://jqlang.org/). Install the hooks once after cloning (with [direnv](https://direnv.net/), `.envrc` does this when you enter the directory):

```bash
pre-commit install
```

The hooks are listed in `.pre-commit-config.yaml`. A release tag that differs from the version in `.claude-plugin/plugin.json` is caught by the release workflow, which stops before building or publishing.

## Tests

### Running them locally

From the repository root:

```bash
bash tests/shipped-checkpoints.sh
bash tests/verify-harness-runs.sh
bash tests/fast-check-parity-checkpoint.sh
bash tests/ci-checkpoints.sh
bash tests/workflow-permissions-gate.sh
bash tests/bootstrap-clone.sh
pre-commit run --all-files
```

CI's markdown lint checks only the Markdown files in the repository root; `pre-commit run --all-files` checks every Markdown file.

### Where CI runs them

| Workflow | What it runs |
| --- | --- |
| `.github/workflows/tests.yml` (Skill Tests) | Every `tests/**/*.sh` file, through the `tests.yml` reusable workflow of `netresearch/skill-repo-skill`. A failing file fails the job. |
| `.github/workflows/lint.yml` (Skill Validation) | `validate-skill.sh`, the plugin manifest sync check, markdownlint on the root Markdown files, yamllint, actionlint, a JSON syntax check, the plugin version format and SKILL.md version match, ShellCheck on every `*.sh` file, Python lint, and the checkpoint schema check. |
| `.github/workflows/harness-verify.yml` (Harness Verification) | AGENTS.md length, the links in AGENTS.md, the documented commands, documentation drift, and `docs/ARCHITECTURE.md`. |
| `.github/workflows/security.yml` | See [Governance and policies](README.md#governance-and-policies). |

All four run on every pull request to `main`.

### What the tests cover

- `tests/shipped-checkpoints.sh` runs `skills/agent-harness/scripts/run-shipped-checkpoints.sh` against a stub checkpoint runner and passes without network access. It asserts the exit code and the output for a passing skill, a failing checkpoint of severity `error` (gates) and of severity `warning` (does not gate), a blocked checkpoint, a skill that does not apply, unusable arguments, and every broken declaration (a named file that does not exist, a file that does not parse, no `skills` list, missing file, unfetchable repository, entry without `ref`). It also runs `verify-harness.sh` on four fixture repositories and asserts the severity of the `.harness/checkpoints.yml` finding for each combination of declaration and CI job.
- `tests/verify-harness-runs.sh` asserts that `skills/agent-harness/scripts/verify-harness.sh` prints a complete report in a repository with and without an `origin` remote. It also asserts the verdicts of the hooks check for the `captainhook/hook-installer` plugin, with jq, php or python3 as the only JSON parser and with none; the platform detected from the remote's host and from the CI variables of GitHub, GitHub Enterprise Server, Forgejo and Gitea; the GitLab `include: local` forms; where the shipped-checkpoint check finds the runner, and that a comment naming it or the GitLab harness job does not count; which one of the workflow directories is read on Forgejo (an empty one or one holding only untracked files does not count, a tracked file of any name does, and outside a git work tree the files on disk decide), and that the hint for a missing harness workflow names it; that a file named `--` is not read as CI config under `POSIXLY_CORRECT=1`; the `.github/PULL_REQUEST_TEMPLATE.md` path on Forgejo/Gitea; and that the composer script check skips built-in composer commands and reports a missing user-defined script; and that a broken link and a command without a target or script in `AGENTS.md` are reported also where `grep` has no `-P`; and the verdict on a decision record with and without a row in the index of its directory, for Markdown and reST, including which files are no records.
- `tests/bootstrap-clone.sh` creates the artefacts of the bootstrap table in `SKILL.md` from their templates, commits them, clones the repository and runs `verify-harness.sh --level=2` in the clone, once each for GitHub, GitLab and Forgejo. It asserts that the clone passes and that every reference in `AGENTS.md` resolves.
- `tests/hook-autosetup-checkpoint.sh` runs the pattern of checkpoint AH-21 from `skills/agent-harness/checkpoints.yaml` with `bash`, as the assessment runner runs a multi-line pattern, and asserts pass or fail for each way of activating the hooks, including the `captainhook/hook-installer` cases of `verify-harness.sh`.
- `tests/ci-checkpoints.sh` runs checkpoints AH-12 and AH-37 the same way and asserts that they read the CI files by the rules of `verify-harness.sh`: a comment does not count, and the Forgejo workflow directory is chosen by the files git tracks.
- `tests/fast-check-parity-checkpoint.sh` runs the pattern of checkpoint AH-36 the same way and asserts its verdict when CI runs a fast-check command with and without a hook config that names one. It covers the Python type checker ty, recognised by its command `ty check`, and asserts that "pretty check", "type check" and "safety check" do not count as that command.
- `tests/workflow-permissions-gate.sh` runs the pinned policy of [examples/workflow-permissions](examples/workflow-permissions/README.md) with the real checkpoint runner, on fixtures and then on this repository's own workflows. It fetches two pinned commits from github.com. It exits 1 when a workflow violates the policy and 2 when nothing was established about the permissions, for example without network access, `yq` or `jq`, or when a workflow is not valid YAML.

The other checks in `verify-harness.sh` (Level 1 and 2 apart from the CI check and the link and command checks, drift, the other hook mechanisms, the PR template on GitHub and GitLab) have no test of their own.

### Reading a failure

Each case prints one line: `ok <case>` or `FAIL <case>: expected '<value>', got '<value>'`. A file with a failing case exits 1; in CI the job then marks the file with `::error file=<test file>::test failed`. `tests/shipped-checkpoints.sh` prints `SKIP: <tool> not installed` and exits 0 when `git`, `yq` or `jq` is missing, and `tests/hook-autosetup-checkpoint.sh` and `tests/fast-check-parity-checkpoint.sh` do the same without `yq` outside CI (with `CI=true` it fails instead). `tests/ci-checkpoints.sh` does so without `yq` or `git`. In `tests/verify-harness-runs.sh`, a case that needs a JSON parser (`jq`, `php` or `python3`) that is not installed prints `SKIP <case>: <tool> not installed` and the rest of the file runs; with `CI=true` the case prints `FAIL` and the file exits 1. A skipped run tested nothing: install the tool and run it again.

### Tests are required for new behaviour

A pull request that adds or changes behaviour of a script under `skills/agent-harness/scripts/` adds or updates a test under `tests/` that runs the script and asserts its exit code and output. A bug fix adds a case that fails without the fix. Passing the existing tests is not enough on its own. A new `tests/<name>.sh` is picked up by the Skill Tests job without further configuration.

Changes that touch only Markdown content (SKILL.md, references, docs) need no test. The reviewer checks this rule; the pull request template has a checklist item for it.

### Skill behavior cases

`skills/agent-harness/evals/evals.json` contains text-regression scenarios with
passing and failing samples. Validate their structure and sample assertions with
the `validate-evals.sh` shipped by `skill-repo-skill`, passing this file explicitly.
The adjacent `eval_queries.json` labels realistic selection requests and near
misses. These files do not run models or prove routing, tool execution, enforced
permissions or outcome quality. Those claims require separate isolated agent
runs with the skill installed normally and the actual transcript/outcome checked.

## Governance and security policies

See [Governance and policies](README.md#governance-and-policies) in the README.
