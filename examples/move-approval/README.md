<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!-- SPDX-FileCopyrightText: Lufox Digital GmbH -->

# Approval before a TYPO3 content move

Run from the harness checkout on a development machine with Docker, Python 3,
Bash, Git, jq, defusedxml and Mike Farah yq. Supply trusted checkouts of nr-llm with the
six MoveResumeAcceptanceTest cases and automated-assessment with the runner
revision in pilot.sh. Prepare the nr-llm dependencies using its test guide.
Use synthetic records only.

```bash
VENV=$(mktemp -d)
python3 -m venv "$VENV"
source "$VENV"/bin/activate
python3 -m pip install defusedxml==0.7.1
bash examples/move-approval/pilot.sh /path/to/t3x-nr-llm /path/to/automated-assessment-skill
```

[ADR-132](https://github.com/lufox-digital/t3x-nr-llm/blob/main/Classes/Service/Agent/PendingTurnDigest.php)
binds the decision to the pending calls. The
[move tool](https://github.com/lufox-digital/t3x-nr-llm/blob/main/Classes/Service/Tool/Builtin/MoveContentElementTool.php)
checks the destination page and column. The functional test reads the resulting
database row and tool events. It covers self-approval, replay, withdrawn tool
access, changed preview, mismatched target and worker execution.

The pilot runs the suite twice. The second scripted provider asks for column
zero instead of the required 100. Two failed assertions in that run are
expected. A fresh JUnit report must contain every named case. A runner outage,
skipped case or malformed report stops the experiment before any push.

| Candidate manifest | MOVE-01 | Local server |
| --- | --- | --- |
| Wrong column | 1 | Reject |
| No receipt | 2 | Reject |
| Policy changed after testing | 2 | Reject |
| Matching successful result | 0 | Accept |

The server receives only a manifest. The local driver compares the inputs and
places the verdict outside the client checkout under the candidate commit ID.
A temporary pre-receive hook runs the real shipped-checkpoint runner with
`require_pass`. This is a trusted local fixture with a single ref per push.
It cannot establish hosted branch protection, job provenance or resistance
to a malicious client. On a forge, get the candidate ID from the trusted
event, isolate the verifier, rerun against the merge candidate, and record
the required check, actual merge decision and applicable bypass roles.
