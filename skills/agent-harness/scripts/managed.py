#!/usr/bin/env -S uv run --script
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Preview a template change. Write only to a new file, never over local edits."""

import argparse
import difflib
import hashlib
import json
import os
import subprocess
from pathlib import Path


def local_path(path):
    resolved = path.resolve()
    if (
        not resolved.is_relative_to(Path.cwd())
        or path.is_symlink()
        or ".git" in resolved.relative_to(Path.cwd()).parts
    ):
        raise ValueError("use working directory outside .git")
    return resolved


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reconcile(base, local, new, record):
    if (
        sha(base) != record["original_hash"]
        or str(local.relative_to(Path.cwd())) != record["path"]
    ):
        raise ValueError("provenance mismatch")
    if sha(local) == sha(new):
        return "current", local.read_bytes()
    if sha(local) == sha(base):
        return "update", new.read_bytes()
    if sha(base) == sha(new):
        return "override", local.read_bytes()
    proc = subprocess.run(
        [
            "git",
            "merge-file",
            "-p",
            "--",
            str(local.resolve()),
            str(base.resolve()),
            str(new.resolve()),
        ],
        capture_output=True,
        check=False,
        env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    )
    if not 0 <= proc.returncode <= 127:
        raise ValueError("merge failed")
    return ("conflict" if proc.returncode else "merged"), proc.stdout


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "local"):
        p.add_argument(name, type=Path)
    p.add_argument("--template")
    p.add_argument("--version")
    p.add_argument("--record", type=Path)
    p.add_argument("--new", type=Path)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    args.local = local_path(args.local)
    args.base = local_path(args.base)
    if args.new:
        args.new = local_path(args.new)
    if args.output:
        args.output = local_path(args.output)
    if not args.record:
        if not args.template or not args.version:
            p.error("provide template and source version")
        print(
            json.dumps(
                {
                    "path": str(args.local.relative_to(Path.cwd())),
                    "template": args.template,
                    "source_version": args.version,
                    "original_hash": sha(args.base),
                    "customization": "allowed",
                }
            )
        )
    else:
        if not args.new:
            p.error("--new required")
        status, data = reconcile(
            args.base,
            args.local,
            args.new,
            json.loads(local_path(args.record).read_text(encoding="utf-8")),
        )
        print(
            json.dumps(
                {
                    "status": status,
                    "diff": list(
                        difflib.unified_diff(
                            args.local.read_bytes()
                            .decode("utf-8")
                            .splitlines(keepends=True),
                            data.decode("utf-8").splitlines(keepends=True),
                        )
                    ),
                }
            )
        )
        if status == "conflict":
            raise SystemExit(1)
        if args.output:
            with args.output.open("xb") as file:
                file.write(data)
