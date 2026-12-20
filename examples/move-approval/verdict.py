# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
"""Accept only the named cases from this invocation of the local test runner."""

import sys

try:
    from defusedxml import ElementTree as ET
except ImportError as exc:
    raise SystemExit("Install defusedxml in the pilot environment first.") from exc

required = {
    "aResumeUnderAnotherAmbientUserMovesTheElementOnTheFirstApproval",
    "aResumeWithoutAnAmbientUserDoesNotBounce",
    "onlyASecondApproverCanMoveAndReplayingTheDecisionDoesNotWriteAgain",
    "disablingTheToolWhileWaitingPreventsTheMove",
    "theDecisionForPageTwoCannotReleaseAMoveToPageThree",
    "aChangedTargetTitleRequiresAnotherReview",
}
cases = ET.parse(sys.argv[1], forbid_dtd=True).findall(".//testcase")
if len(cases) != len(required) or {c.get("name") for c in cases} != required:
    sys.exit(2)
for case in cases:
    if (
        case.get("class")
        != r"Netresearch\NrLlm\Tests\Functional\Service\Agent\MoveResumeAcceptanceTest"
    ):
        sys.exit(2)
    if case.find("skipped") is not None or case.find("error") is not None:
        sys.exit(2)
failed = any(c.find("failure") is not None for c in cases)
if int(sys.argv[2]) != int(failed):
    sys.exit(2)
print("fail" if failed else "pass")
