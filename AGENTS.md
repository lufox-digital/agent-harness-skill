<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!-- SPDX-FileCopyrightText: Lufox Digital GmbH -->

# Agent Harness Skill

Agent skill for bootstrapping, verifying, and enforcing agent-harness infrastructure in repositories.

## Structure

- [skills/agent-harness/SKILL.md](skills/agent-harness/SKILL.md) — Main skill definition (verify, bootstrap, audit modes)
- [skills/agent-harness/checkpoints.yaml](skills/agent-harness/checkpoints.yaml) — Mechanical and LLM checkpoints
- [skills/agent-harness/scripts/verify-harness.sh](skills/agent-harness/scripts/verify-harness.sh) — Standalone verification script
- [skills/agent-harness/scripts/run-shipped-checkpoints.sh](skills/agent-harness/scripts/run-shipped-checkpoints.sh) — Runs the checkpoints declared in `.harness/checkpoints.yml`
- [skills/agent-harness/references/](skills/agent-harness/references/) — Maturity levels, skill integration map, enforcement mechanisms, delegated work, ADRs
- [skills/agent-harness/templates/](skills/agent-harness/templates/) — Files the bootstrap mode copies into a repository
- [skills/agent-harness/evals/](skills/agent-harness/evals/) — Review-integration text regressions and labelled selection queries; not proof of live model behavior
- [Execution state](skills/agent-harness/references/execution-state.md) — Private event journal, preflight, snapshots, review routing and template reconciliation
- [Schemas](skills/agent-harness/schemas/) — Portable task and event records
- [tests/](tests/) — Tests that execute the two scripts and checkpoints AH-21 and AH-36, a bootstrap that is verified in a clone, and the gate for this repository's workflow permissions
- [examples/workflow-permissions/](examples/workflow-permissions/README.md) — Reference path from a risk to a required host check
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Architecture overview
- [docs/SECURITY-ASSURANCE.md](docs/SECURITY-ASSURANCE.md) — Security assurance case
- [CONTRIBUTING.md](CONTRIBUTING.md) — Setup, tests, test policy

## Commands

There is no Makefile. Run from the repository root:

- `uv run --script tests/test_execution.py` — Offline journal tests. See [the integration plan](docs/plans/2027-01-01-execution.md) for sibling fixtures.
- `pre-commit run --all-files` — Hooks from `.pre-commit-config.yaml`: YAML, Markdown and ShellCheck linting, skill validation, version parity
- `bash tests/shipped-checkpoints.sh`, `bash tests/verify-harness-runs.sh`, `bash tests/hook-autosetup-checkpoint.sh`, `bash tests/fast-check-parity-checkpoint.sh`, `bash tests/bootstrap-clone.sh` and `bash tests/workflow-permissions-gate.sh` — Test suite (CI: `.github/workflows/tests.yml`)
- `bash skills/agent-harness/scripts/verify-harness.sh` — Run the verification script against this repository

## Rules

- AGENTS.md must be a compact index (<150 lines)
- All file references in AGENTS.md must resolve
- Checkpoints use the schema from `references/checkpoints-schema.md` in [automated-assessment-skill](https://github.com/lufox-digital/automated-assessment-skill/blob/main/skills/automated-assessment/references/checkpoints-schema.md)
- Quality delegation: harness verifies output of specialist skills, not the tools
