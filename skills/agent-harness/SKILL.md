---
# SPDX-License-Identifier: CC-BY-SA-4.0
# SPDX-FileCopyrightText: Lufox Digital GmbH
name: agent-harness
description: "Use when making a repository agent-ready, verifying its instruction index, documented commands or harness CI, bootstrapping those artifacts, auditing harness maturity, integrating delegated-review evidence with execution and merge controls, writing a brief for a subagent, running agents or Workflows in parallel, or asking a project's owner a design question. Not for a standalone code review or a small content edit without harness changes."
license: "(MIT AND CC-BY-SA-4.0). See LICENSE-MIT and LICENSE-CC-BY-SA-4.0"
compatibility: "Requires Bash, Read, Write, Edit, Glob, Grep tools"
metadata:
  author: Lufox Digital GmbH
  version: "1.14.1"
  repository: https://github.com/lufox-digital/agent-harness-skill
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/*) Bash(git:*) Bash(make:*) Read Write Edit Glob Grep Agent
---

# Agent Harness

The agent harness makes a repo agent-ready with self-sustaining enforcement. This skill **installs** it; CI, hooks, and conventions then enforce it.

## Modes

For a brief, a parallel run or a question to an owner, read
`references/delegated-work.md`. When the request asks for nothing else, skip the
modes.

### 1. Verify (primary)

Always start here. From the target repo root, run:

```bash
${CLAUDE_SKILL_DIR}/scripts/verify-harness.sh
```

Analyse the output and fix or suggest fixes. Verification checks dead references, line counts, missing artefacts, and command/target alignment. Before you change a CI file because of a finding, check the known limits in `references/enforcement-mechanisms.md` § 2: the script reads CI files as text and can be wrong.

### 2. Bootstrap

When artefacts are missing, create them from templates:

| Artefact | Template | Platform |
| --- | --- | --- |
| `AGENTS.md` | `templates/AGENTS.md.tmpl` | All |
| `docs/ARCHITECTURE.md` | `templates/ARCHITECTURE.md.tmpl` | All |
| `docs/exec-plans/active/README.md` | `templates/exec-plans-active-README.md.tmpl` | All |
| `docs/exec-plans/completed/README.md` | `templates/exec-plans-completed-README.md.tmpl` | All |
| `.github/workflows/harness-verify.yml` | `templates/harness-verify.yml.tmpl` | GitHub |
| `.gitlab-ci.yml` (harness-verify job) | `templates/gitlab-ci-harness-verify.yml.tmpl` | GitLab |
| `.forgejo/workflows/harness-verify.yml` | `templates/forgejo-harness-verify.yml.tmpl` | Forgejo/Gitea |
| `.github/workflows/harness-checkpoints.yml` | `templates/harness-checkpoints.yml.tmpl` | GitHub |
| `.gitlab-ci.yml` (harness-checkpoints job) | `templates/gitlab-ci-harness-checkpoints.yml.tmpl` | GitLab |
| `.forgejo/workflows/harness-checkpoints.yml` | `templates/forgejo-harness-checkpoints.yml.tmpl` | Forgejo/Gitea |
| `.github/pull_request_template.md` | `templates/pull_request_template.md.tmpl` | GitHub |
| `.gitlab/merge_request_templates/Default.md` | `templates/merge_request_template.md.tmpl` | GitLab |
| `.forgejo/pull_request_template.md` | `templates/pull_request_template.md.tmpl` | Forgejo/Gitea |
| `.envrc` | `templates/envrc.tmpl` | All |
| Makefile harness targets | `templates/Makefile.harness.tmpl` | All |
| `scripts/verify-harness.sh` | `${CLAUDE_SKILL_DIR}/scripts/verify-harness.sh` (copy directly) | All |
| `.harness/checkpoints.yml` | see `references/enforcement-mechanisms.md` § 12 | All |

The `.forgejo/workflows/` paths fit a Forgejo repository that uses that directory
or has no workflow directory yet. If the server reads `.gitea/workflows/` or
`.github/workflows/` in this repository, put the files there: on Forgejo a new
`.forgejo/workflows/` switches off the workflows in the other directory. Gitea
never reads `.forgejo/workflows/`; without a workflow directory, create
`.gitea/workflows/` there. § 2 of `references/enforcement-mechanisms.md` says
how to tell Forgejo from Gitea.

`AGENTS.md` links to both `docs/exec-plans/` directories. Git stores no empty
directory, so without the two README files the links are dead in every clone. The CI
job then fails on GitHub and GitLab and warns on Forgejo and Gitea.

Populate with repo-specific values and preserve unrelated content. Existing
authorization to update these files remains valid; ask only for a new scope or
permission decision, not for each routine edit.

**Updating a vendored `verify-harness.sh`:** send a new release only to
repositories where it fixes a problem measured there; update every other copy
when the repository is touched anyway. To measure, load the release in question
as this skill and run from the target root (no output means no pull request):

```bash
copy=$(git ls-files '*verify-harness.sh')
if [ -f "$copy" ]; then
  diff <(bash "$copy" --format=text) <(${CLAUDE_SKILL_DIR}/scripts/verify-harness.sh --format=text)
else echo "STOP: no single vendored copy"; fi
```

Exception: a release that fixes a security defect of the script goes to every
copy, because the output does not show such a defect.

### 3. Audit

Report the repo's maturity level (1, 2, or 3) and show what is needed to reach the next level. See `references/maturity-levels.md` for detailed criteria.

## Running the checks that skills ship

A skill's own validator is run by an agent only if the agent decides to, and measured over six trials on the case where it was most obviously relevant, it was run once ([#61](https://github.com/lufox-digital/agent-harness-skill/issues/61)). A repository therefore declares in `.harness/checkpoints.yml` which skills' checkpoints apply to it, pinned by ref, and a CI job runs them:

```bash
${CLAUDE_SKILL_DIR}/scripts/run-shipped-checkpoints.sh
```

It fails the job on a failing checkpoint of severity `error`, reports the rest, and exits 2 on a declaration it cannot resolve rather than passing quietly. `verify-harness.sh` errors when a declaration has no job, and when a job has no declaration.

For explicitly required results, set `require_pass` on the declaration entry.
Only one passing result per named ID fulfills that obligation; skipped, blocked
or missing results leave verification incomplete. See
`references/enforcement-mechanisms.md`, section 12, for the contract and limits.

## Key Principles

- **AGENTS.md is an index, not an encyclopedia.** Keep it under 150 lines. Put detail in `docs/`.
- **Enforcement is project-level.** CI workflows, git hooks, and branch protection enforce the harness -- not this skill at runtime.
- **Verify first, bootstrap second.** Always run verification before creating artefacts. The skill checks artefacts, not tools.
- **Delegate specialist work.** See `references/skill-integration-map.md` for skill routing (`@agent-rules`, `@github-project`, `@enterprise-readiness`, `@retro`).
- **Verify evidence and enforcement separately.** A structural pass, static review,
  actual test execution and a protected merge gate prove different things. Record
  the checked revision/environment and unresolved coverage; a missing tool, denied
  access or timeout is not a pass. Use the review evidence contract in
  `references/skill-integration-map.md` when integrating review or eval results.
- **Bound delegated work.** Use focused specialists for independent risks within
  one task budget. Delegation cannot broaden permissions or count as a human's
  approval. Reuse valid evidence for the same revision/property; rerun affected
  checks when either changes. Before you write a brief, start a second
  run or ask a project's owner a design question, read
  `references/delegated-work.md`.
- **Does not own learning.** Session retrospection, outcome review, and constitutional audits are delegated to `retro-skill`. The harness verifies integration points exist (AH-22, AH-23) but does not invoke retro at runtime.

## Maturity Levels

**Level 1 -- Basic:** AGENTS.md exists, is an index, documents commands.

**Level 2 -- Verified:** CI enforces harness integrity, AGENTS.md references resolve, commands match Makefile/scripts, ARCHITECTURE.md exists.

**Level 3 -- Enforced:** Branch protection requires harness CI, git hooks auto-activate, PR template includes checklist, decision records are indexed, drift detection on push.

See `references/maturity-levels.md` for the full breakdown.

## References

- `references/maturity-levels.md` -- Maturity criteria and progression
- `references/harness-engineering-overview.md` -- Theory: four functions, patterns
- `references/agent-first-architecture.md` -- Legibility, layered deps, agent-first tech, index of decision records (ADRs)
- `references/enforcement-mechanisms.md` -- 12-mechanism table (CI, hooks, protection, drift, shipped checkpoints)
- `references/skill-integration-map.md` -- Skill routing map + integration contracts with companion skills
- `references/delegated-work.md` -- Briefs for subagents, items of a running Workflow, questions to a project's owner

## Recovery and change review

For interrupted work or a managed update, follow [execution state](references/execution-state.md).
Run preflight.py before project commands. Use execution-state.py and
harness-snapshot.py (shared execution.py) for private records. Use
select-reviews.py for change routing and managed.py for template previews.
