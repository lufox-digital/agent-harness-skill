#!/usr/bin/env -S uv run --script
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Check host constraints before any project command. No network probes."""

import argparse
import json
import platform
import shutil
from pathlib import Path


def check(req, environment):
    actual = (
        "local-wsl"
        if platform.system() == "Linux"
        and "microsoft" in platform.release().lower()
        and environment == "local-wsl"
        else environment
        if environment in ("cloud", "unknown")
        else "unknown"
    )
    allowed = req["execution_environment"]["allowed"]
    missing = [tool for tool in req.get("tools", []) if not shutil.which(tool)]
    if actual == "unknown" or actual not in allowed:
        missing.append("environment")
    if req.get("cloud_execution") == "prohibited" and actual != "local-wsl":
        missing.append("cloud_execution")
    if req.get("powershell") == "prohibited" and req.get("shell") not in (
        "bash",
        "sh",
        "zsh",
    ):
        missing.append("shell")
    network = req.get("network", {}).get("policy", "unknown")
    if (
        network not in ("unknown", "project-defined")
        and req.get("observed_network") != network
    ):
        missing.append("network")
    return {
        "observed": actual,
        "missing": missing,
        "allowed": allowed,
        "network_policy": network,
        "exceptions": req.get("exceptions", []),
        "compliant": not missing,
        "host_controls": "unmanaged",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("head", metavar="environment")
    args = parser.parse_args()
    result = check(json.loads(args.input.read_text()), args.head)
    print(json.dumps(result))
    raise SystemExit(0 if result["compliant"] else 2)
