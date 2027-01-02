#!/usr/bin/env -S uv run --script
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Select reviews from a Git change and an optional project policy."""

import argparse
import fnmatch
import json
import os
import re
import subprocess
from pathlib import Path

DEFAULT = [
    (
        "*/api/* api/* *interface.php *controller.php *routes*",
        "api-compatibility access-control",
    ),
    ("*composer.json *composer.lock", "dependency compatibility"),
    ("*ext_tables.sql migrations/* */migrations/*", "schema-compatibility migration"),
    ("*tca/*", "integrity permissions"),
    ("*auth* *permission* *iam*", "security"),
    ("*http* *client.php", "http-policy"),
    ("*services.yaml", "dependency-injection architecture"),
    ("*.html *.fluid", "accessibility output-encoding"),
    ("*personal* *privacy*", "privacy retention"),
    ("*.md *.rst", "documentation"),
    ("*.tf *dockerfile* *.yml", "infrastructure"),
]


def select(paths, rules, available):
    selected = []
    for rule in rules:
        if (
            not all(
                isinstance(rule.get(k), list)
                and rule[k]
                and all(isinstance(v, str) and v for v in rule[k])
                for k in ("paths", "reviews")
            )
            or type(rule.get("mandatory", True)) is not bool
        ):
            raise ValueError("invalid review policy")
        matched = sorted(
            {
                path
                for path in paths
                if any(
                    fnmatch.fnmatchcase(path.lower(), pattern.lower())
                    for pattern in rule["paths"]
                )
            }
        )
        if matched:
            for review in rule["reviews"]:
                selected.append(
                    {
                        "rule": rule["id"],
                        "paths": matched,
                        "review": review,
                        "mandatory": rule.get("mandatory", True),
                        "available": review in available,
                    }
                )
    return selected


def trusted_json(path):
    root = Path(
        os.environ.get("LUFOX_STATE_DIR", Path.home() / ".local/state/lufox")
    ).resolve()
    source = path.resolve(strict=True)
    if not source.is_relative_to(root) or source.is_relative_to(Path.cwd()):
        raise ValueError(
            "keep trusted review inputs in the private directory outside the checkout"
        )
    return json.loads(source.read_text())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base")
    p.add_argument("--policy", type=Path)
    p.add_argument("--available", action="append", default=[])
    p.add_argument(
        "--verification", type=Path, help="trusted external reviewer results"
    )
    p.add_argument("--enforce", action="store_true")
    args = p.parse_args()

    def git(*args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        return subprocess.check_output(["git", *args], env=env).decode()

    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", args.base):
        p.error("provide a full base commit")
    base = bytes.fromhex(args.base).hex()
    if git("cat-file", "-t", base).strip() != "commit":
        p.error("base must be a commit")
    if args.enforce and git("status", "--porcelain"):
        p.error("review enforcement requires a clean checkout")
    head = git("rev-parse", "HEAD").strip() if args.enforce else None
    paths = (
        git(
            "diff",
            "--no-renames",
            "--name-only",
            "-z",
            base,
            *([head] if args.enforce else []),
            "--",
        )
        + git("ls-files", "--others", "--exclude-standard", "-z")
    ).split("\0")[:-1]
    rules = [
        {
            "id": r.split()[0],
            "paths": g.split(),
            "reviews": r.split(),
            "mandatory": r != "documentation",
        }
        for g, r in DEFAULT
    ]
    if args.policy:
        rules.extend(trusted_json(args.policy)["review_rules"])
    selected = select(paths, rules, args.available)
    uncovered = sorted(
        set(paths) - {path for item in selected for path in item["paths"]}
    )
    if uncovered:
        selected.extend(
            select(
                uncovered,
                [{"id": "unclassified", "paths": ["*"], "reviews": ["manual-triage"]}],
                args.available,
            )
        )
    if args.enforce:
        verified = set()
        if args.verification:
            report = trusted_json(args.verification)
            if report["head"] == head:
                results = report["results"]
                passed = {r["review"] for r in results if r["status"] == "pass"}
                verified = passed - {
                    r["review"] for r in results if r["status"] != "pass"
                }
        if git("status", "--porcelain") or git("rev-parse", "HEAD").strip() != head:
            p.error("checkout changed during review selection")
        for row in selected:
            row["verified"] = row["review"] in verified
            row["available"] = row["available"] or row["verified"]
        print(json.dumps(selected))
        raise SystemExit(
            2 if any(r["mandatory"] and not r["verified"] for r in selected) else 0
        )
    print(json.dumps(selected))
    raise SystemExit(
        2 if any(r["mandatory"] and not r["available"] for r in selected) else 0
    )
