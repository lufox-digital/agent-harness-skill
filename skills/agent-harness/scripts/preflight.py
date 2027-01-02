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
import os
import platform
import shutil
from pathlib import Path

ENVIRONMENTS = ("cloud", "local-wsl", "local-linux")
NETWORKS = (
    "unknown",
    "project-defined",
    "disabled",
    "restricted",
    "unrestricted",
    "offline",
    "allowed",
    "prohibited",
)


def validate(req):
    allowed = req["execution_environment"]["allowed"]
    if (
        not isinstance(allowed, list)
        or not allowed
        or any(item not in ENVIRONMENTS for item in allowed)
    ):
        raise ValueError("allowed")
    for field in ("powershell", "cloud_execution"):
        if req.get(field, "allowed") not in ("allowed", "prohibited"):
            raise ValueError(field)
    tools = req.get("tools", [])
    if not isinstance(tools, list) or not all(
        isinstance(t, str) and t.strip() for t in tools
    ):
        raise ValueError("tools")
    network = req.get("network", {})
    if (
        not isinstance(network, dict)
        or network.get("policy", "unknown") not in NETWORKS
    ):
        raise ValueError("network")
    return allowed


def observed(environment):
    if environment == "cloud":
        return environment
    if platform.system() == "Linux":
        kernel = platform.release().lower()
        local = (
            "local-wsl" if "microsoft" in kernel or "wsl" in kernel else "local-linux"
        )
        if environment == local:
            return local
    return "unknown"


def check(req, environment):
    actual = observed(environment)
    try:
        allowed = validate(req)
    except (ValueError, KeyError, TypeError):
        return {
            "compliant": False,
            "missing": ["invalid requirements"],
            "observed": actual,
        }
    missing = [tool for tool in req.get("tools", []) if not shutil.which(tool)]
    if actual == "unknown" or actual not in allowed:
        missing.append("environment")
    if req.get("cloud_execution") == "prohibited" and actual not in (
        "local-wsl",
        "local-linux",
    ):
        missing.append("cloud_execution")
    shell = req.get("shell")
    if req.get("powershell") == "prohibited":
        name = (
            shell.replace("\\", "/").split("/")[-1].strip().lower()
            if isinstance(shell, str)
            else ""
        )
        if not name or name.removesuffix(".exe") in (
            "pwsh",
            "powershell",
            "powershell_ise",
            "pwsh-preview",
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
    parser.add_argument("environment")
    args = parser.parse_args()
    source = args.input.resolve(strict=True)
    if not source.is_relative_to(
        Path(os.environ.get("LUFOX_STATE_DIR", Path.cwd())).resolve()
    ):
        parser.error("supply a trusted requirements file")
    result = check(json.loads(source.read_text()), args.environment)
    print(json.dumps(result))
    raise SystemExit(0 if result["compliant"] else 2)
