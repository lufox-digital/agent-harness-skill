<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!-- SPDX-FileCopyrightText: Lufox Digital GmbH -->

# Execution and recovery

1. Record effective inputs, task constraints and decisions on the local host.
2. Exercise recovery and stale review handling against disposable Git repositories.
3. Compare measured execution with retro. Test a rejected adoption and an ADR change.
4. Keep template reconciliation in preview mode until a maintainer reviews the result.

## Integration checks

Set LUFOX_SKILL_ROOT to a directory of trusted sibling checkouts named
agent-rules-skill, github-project-skill, it-maintenance-skill, retro-skill and
skill-repo-skill with the companion lifecycle changes. Set LUFOX_SPECIALISTS
to the installed skills directory containing php-modernization and
typo3-extension-upgrade. Use a Python 3.11+ environment with PyYAML and run
the test_execution.py suite from tests. The default run skips these five
optional scenarios. Keep the synthetic service comparison separate and
opt-in as described in [the pilot](../../tests/pilot/README.md).

## Rollback

Unset the review environment variables, stop recording events and return
to the previous package. Preserve pending actions in private records until
an authorized operator resolves them. No change to a repository is needed
for the journal itself.
