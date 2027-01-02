<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!-- SPDX-FileCopyrightText: Lufox Digital GmbH -->
# Portable task records

Use on Linux or WSL with Python 3.11+, for Claude Code and Codex. Both hosts
use the same journal. Use a private directory on the Linux filesystem outside
Git. Keep the approved plan in the project and runtime details local. Never
supply prompts, secrets, URLs containing credentials or raw configuration.
Set AH to the absolute scripts directory of the trusted skill.

```bash
PY=$(env -u VIRTUAL_ENV -u CONDA_PREFIX uv python find --system '>=3.11')
umask 077
dir=$(mktemp -d)
export LUFOX_STATE_DIR="$dir"
state=$dir/session.json
common=(--repository example/demo --environment local-wsl)
"$PY" "$AH/execution-state.py" verify-observability "$dir"
"$PY" "$AH/execution-state.py" init "$state" "${common[@]}" --task T1 \
  --objective "Verify migration" --constraint "Keep API" --stage plan --next test
"$PY" "$AH/execution-state.py" transition "$state" "${common[@]}" \
  --stage test --mode wait-ci --pending review --next inspect-ci
"$PY" "$AH/execution-state.py" resume "$state" "${common[@]}"
"$PY" "$AH/execution-state.py" transition "$state" "${common[@]}" \
  --stage review --completed test --pending --decision D1 --next verify
"$PY" "$AH/execution-state.py" validate "$state"
"$PY" "$AH/execution-state.py" metrics "$state"
```

Before running project commands, pass a trusted requirements file and host
identifier to `preflight.py requirements.json local-wsl`. An example follows.

```json
{"execution_environment":{"allowed":["local-wsl"]},"cloud_execution":"prohibited",
 "shell":"bash","powershell":"prohibited","tools":["git"],
 "network":{"policy":"project-defined"},"exceptions":[]}
```

Use local-linux for native Linux, local-wsl for WSL or cloud for a hosted runner.
Declare allowed environments as a nonempty array. Use allowed or prohibited
for cloud_execution and powershell. Supply a shell name or executable path.
Read the requirements file from LUFOX_STATE_DIR or the current directory when unset.
Supply observed shell and location from the host. A WSL kernel alone cannot
prove locality. Exit 2 blocks work, lists missing tools and allowed environments.
Use a listed environment or resolve the constraint. Record existing exceptions
with task, action, expiry and authority. Recheck them externally before
changing the effective requirements. This tool cannot change host controls.

Run `harness-snapshot.py --input PATH --skill PLUGIN_ROOT --tool git
--unknown remote-review --settings '{"agent":"codex","policy_id":"local"}'`.
Repeat flags for other effective inputs. Include scoped instructions and use
the same arguments on transitions and resume. Versions, provider, model and
effort are public identifiers supplied by the host. Omitted values remain null.
Compare saved outputs with `harness-snapshot.py diff A B`. The digest covers
the declared inputs. A clean HEAD is checked separately. Review changes and
dirty files before reusing completed checks.

Use `status` for the private record. Begin an operation with `--kind
operation.started --operation ID` and mark destructive starts with
`--destructive`. Close with `--kind operation.completed --operation ID
--result successful` or record failed or blocked. Keep IDs stable. Never
replay an uncertain or destructive operation. Check its external effect first.
If a blocked or failed destructive operation is independently confirmed to
have succeeded, append another operation.completed for the same ID with
`--result successful --verification-ref EVIDENCE_ID`. Preserve the original
failure. The host must verify the referenced evidence before recording it.
No state file grants authority. A crash leaves incomplete IDs visible on
resume. After an unexpected gap, use `transition --recovered` to charge the
gap to unknown. For planned pauses use interrupted or a wait mode. Only one
foreground clock runs even during overlapping operations. Send another event
at stage boundaries. Finish with `--mode done` after clearing pending work.
See the two versioned JSON schemas under schemas. Keep lock files with state
until all writers have stopped. Remove the private directory after retention.

## Review routing and template changes

Run `select-reviews.py BASE --policy POLICY --available migration` at the
repository root. The JSON policy adds to defaults. Each entry under
`review_rules` needs id, paths (case-insensitive shell globs), reviews and
optional boolean mandatory. Unknown files require manual triage. Check for
semantic changes outside path patterns with the domain specialist. Availability
only describes routing. To enforce results, provide the checkpoint runner with
HARNESS_REVIEW_POLICY, HARNESS_REVIEW_BASE and HARNESS_REVIEW_RESULTS from
trusted CI. Use a full base commit ID and absolute paths inside LUFOX_STATE_DIR outside the checkout for policy and evidence.
The results file has the full head and results such as
`{"head":"…","results":[{"review":"migration","status":"pass"}]}`.
A dirty checkout, missing reviewer result or stale HEAD blocks mandatory
reviews. Keep existing require_pass checks in force.

Keep managed files and template inputs under the working directory, outside Git metadata.
Record a generated file with `managed.py BASE LOCAL --template index --version
1.0`. Keep that JSON object under managed_files in .harness/inventory.json.
Keep the original template available by version. Use `managed.py BASE LOCAL
--record RECORD --new NEXT` to preview. A conflict exits 1. Add `--output
NEW_PATH` to write a clean result to a fresh path for review. Review local
customizations for promotion through retro. After adoption refresh provenance
from NEXT. Never publish private diffs automatically.
