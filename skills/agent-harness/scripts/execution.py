#!/usr/bin/env -S uv run --script
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Private execution journal and reproducible local harness fingerprints."""

import argparse
import fcntl
import hashlib
import itertools
import json
import math
import os
import platform
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

OPERATION_STARTED = "operation.started"

OPERATION_COMPLETED = "operation.completed"

TASK_STARTED = "task.started"

STAGE_STARTED = "stage.started"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def git(*args):
        return subprocess.check_output(["git", *args], env=env).decode().strip()

    allowed = {
        "model",
        "effort",
        "agent",
        "version",
        "provider",
        "provider_version",
        "policy_id",
        "skills",
    }
    if (
        not isinstance(args.settings, dict)
        or set(args.settings) - allowed
        or any(
            not isinstance(v, str) or not re.fullmatch(r"[a-zA-Z0-9._:@+-]{1,120}", v)
            for v in args.settings.values()
        )
    ):
        raise ValueError("use only public configuration identifiers")
    args.settings = {key: args.settings.get(key) for key in allowed}
    inputs, versions = fingerprint_inputs(args)
    data = {
        "inputs": inputs,
        "versions": versions,
        "platform": platform.system(),
        "kernel": platform.release(),
        "python": platform.python_version(),
        "tools": {name: bool(shutil.which(name)) for name in sorted(set(args.tool))},
        "capabilities": dict.fromkeys(args.unknown),
        "settings": args.settings,
    }
    return dict(
        schema_version=1,
        head=git("rev-parse", "HEAD"),
        dirty=bool(git("status", "--porcelain")),
        harness=digest(json.dumps(data, sort_keys=True).encode()),
        **data,
    )


def save(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(json.dumps(data, sort_keys=True).encode())
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, path)


def read(path):
    resolved = path.resolve(strict=True)
    root = Path(
        os.environ.get("LUFOX_STATE_DIR", Path.home() / ".local/state/lufox")
    ).resolve()
    if not resolved.is_relative_to(root) and not resolved.is_relative_to(Path.cwd()):
        raise ValueError("use a local snapshot or private record")
    return json.loads(resolved.read_text())


def diff(a, b):
    return {
        k: [a.get(k), b.get(k)]
        for k in sorted(a.keys() | b.keys())
        if a.get(k) != b.get(k)
    }


def totals(events):
    stages = {}
    result = {"active": 0, "interrupted": 0, "unknown": 0}
    for prev, event in itertools.pairwise(events):
        delta = event["at"] - prev["at"]
        if delta < 0:
            raise ValueError("clock moved backwards")
        label = prev["mode"]
        if event["recovered"]:
            label = "unknown"
        if label == "active":
            stages[prev["stage"]] = stages.get(prev["stage"], 0) + delta
        result[label] = result.get(label, 0) + delta
    return {
        "stages": stages,
        "seconds": result,
        "wall": events[-1]["at"] - events[0]["at"],
        "open": events[-1]["mode"] != "done",
    }


def new_task(args, path):
    if path.exists():
        raise ValueError("task already exists")
    data: dict[str, Any] = {
        "schema_version": 1,
        "constraints": args.constraint,
        "operations": {},
        "task": args.task,
        "objective": args.objective,
        "required_environment": args.environment,
        "repository": args.repository,
        "events": [],
        "decisions": [],
        "completed": [],
        "pending": [],
        "blocked": [],
    }
    return data


def advance(args, path, now):
    if args.command == "init":
        data = new_task(args, path)
    else:
        if path.stat().st_mode & 0o077:
            raise ValueError("state must be private")
        data = read(path)
        validate(data)
        if args.command == "validate":
            return {"valid": True}
        if args.command == "status":
            return data
        last = data["events"][-1]
        if args.command == "metrics":
            return totals(data["events"])
        if last["mode"] == "done":
            raise ValueError("closed task")

    return apply_command(data, args, path, now)


def apply_command(data, args, path, now):
    current = snapshot(args)
    if (
        args.environment != data["required_environment"]
        or args.repository != data["repository"]
    ):
        raise ValueError("wrong environment or repository")
    change = diff(data.get("snapshot", current), current)
    if args.command == "resume":
        return {
            "incomplete": [
                k for k, v in data["operations"].items() if v["status"] == "incomplete"
            ],
            "record": data,
            "changes": change,
            "recheck": bool(change or current["dirty"]),
            "authorization": "verify externally",
        }
    kind = event_kind(args, data["events"][-1] if data["events"] else None)
    update_operation(data, args, kind)
    return append_event(data, args, current, change, kind, now, path)


def journal(args):
    root = Path(
        os.environ.get("LUFOX_STATE_DIR", Path.home() / ".local/state/lufox")
    ).resolve(strict=True)
    path = args.state.resolve()
    if args.state.is_symlink() or not path.is_relative_to(root) or path.parent != root:
        raise ValueError("use a direct child of the configured state directory")
    if path.resolve().is_relative_to(Path.cwd().resolve()) or any(
        (parent / ".git").is_file() or (parent / ".git" / "HEAD").exists()
        for parent in path.resolve().parents
    ):
        raise ValueError("private state must be outside project")
    if (
        path.is_symlink()
        or path.parent.stat().st_mode & 0o077
        or path.parent.stat().st_uid != os.getuid()
    ):
        raise ValueError("invalid state path")
    with os.fdopen(
        os.open(str(path) + ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600),
        "r+",
    ) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        now = time.time()
        return advance(args, path, now)


def validate(data):
    if (
        data["schema_version"] != 1
        or not data["events"]
        or data["events"][0]["kind"] != TASK_STARTED
    ):
        raise ValueError("invalid state")
    for field in (
        "task",
        "objective",
        "required_environment",
        "repository",
        "next_action",
    ):
        if not isinstance(data[field], str) or not data[field].strip():
            raise ValueError(field)
    for field in ("constraints", "decisions", "blocked", "pending", "completed"):
        if not isinstance(data[field], list) or not all(
            isinstance(item, str) and item.strip() for item in data[field]
        ):
            raise ValueError(field)
    validate_events(data)
    validate_operations(data)
    totals(data["events"])


MODES = [
    "active",
    "wait-ci",
    "wait-permission",
    "wait-user",
    "wait-other",
    "wait-infrastructure",
    "interrupted",
    "done",
]
KINDS = [
    TASK_STARTED,
    STAGE_STARTED,
    "stage.completed",
    "wait.started",
    "wait.completed",
    "execution.interrupted",
    "execution.resumed",
    "task.completed",
    OPERATION_STARTED,
    OPERATION_COMPLETED,
]


def add_input(path, inputs):
    if path.is_symlink() or ".." in path.parts:
        raise ValueError("resolve input paths first")
    paths = sorted(path.rglob("*")) if path.is_dir() else [path]
    for file in paths:
        if file.is_symlink():
            raise ValueError("use resolved input paths")
        if file.is_dir() or ".git" in file.parts or "__pycache__" in file.parts:
            continue
        if not file.is_file():
            raise ValueError("regular files required")
        resolved = file.resolve(strict=True)
        if not resolved.is_relative_to(path.resolve()):
            raise ValueError("input escaped its root")
        inputs[str(file)] = digest(resolved.read_bytes())


def fingerprint_inputs(args):
    inputs = {}
    versions = {}
    for skill in args.skill:
        manifest = json.loads((skill / "plugin.json").read_text())
        name = manifest["name"]
        if name in versions:
            raise ValueError("duplicate skill")
        versions[name] = manifest["version"]
        args.input.extend([skill / "plugin.json", skill / "skills"])
    for path in [
        *args.input,
        *[
            p
            for p in map(Path, ["AGENTS.md", "CLAUDE.md", ".harness/checkpoints.yml"])
            if p.is_file()
        ],
    ]:
        add_input(path, inputs)
    return inputs, versions


def event_kind(args, last):
    kind = args.kind
    if args.command == "init":
        kind = TASK_STARTED
    elif args.recovered:
        kind = "execution.resumed"
    elif args.mode == "done":
        kind = "task.completed"
    elif args.mode.startswith("wait-"):
        kind = "wait.started"
    elif args.mode == "interrupted":
        kind = "execution.interrupted"
    elif last["mode"].startswith("wait-") and not args.operation:
        kind = "wait.completed"
    return kind


def update_operation(data, args, kind):
    if not args.operation:
        if kind.startswith("operation."):
            raise ValueError("operation ID required")
        return
    if kind not in (OPERATION_STARTED, OPERATION_COMPLETED):
        raise ValueError("invalid operation event")
    apply_operation(data["operations"], args.operation, kind, vars(args))


def apply_operation(operations, op, kind, event):
    previous = operations.get(op, {})
    if not op:
        raise ValueError("operation ID required")
    if kind == OPERATION_STARTED:
        if (
            previous.get("status") == "incomplete"
            or previous.get("destructive")
            or (event["destructive"] and previous)
        ):
            raise ValueError("operation already started or protected")
        operations[op] = {"status": "incomplete", "destructive": event["destructive"]}
        return
    if event["result"] not in ("failed", "successful", "blocked"):
        raise ValueError("missing result")
    if previous.get("status") != "incomplete" and not verified_resolution(
        previous, event
    ):
        raise ValueError("missing start or verified resolution")
    previous["status"] = event["result"]


def verified_resolution(previous, event):
    ref = event.get("verification_ref")
    return (
        previous.get("destructive")
        and previous.get("status") in ("failed", "blocked")
        and event["result"] == "successful"
        and isinstance(ref, str)
        and bool(ref.strip())
    )


def append_event(data, args, current, change, kind, now, path):
    if args.mode == "done" and any(
        v["status"] != "successful" for v in data["operations"].values()
    ):
        raise ValueError("unverified operations")
    if change or current["dirty"]:
        data["completed"] = []
    for key in ["completed", "pending", "blocked"]:
        if getattr(args, key) is not None:
            data[key] = getattr(args, key)
    data["decisions"].extend(args.decision)
    if args.mode == "done" and (data["pending"] or data["blocked"]):
        raise ValueError("unfinished work")
    data["snapshot"] = current
    data["next_action"] = args.next
    data["events"].append(
        {
            "kind": kind,
            "operation": args.operation,
            "verification_ref": args.verification_ref,
            "destructive": args.destructive,
            "result": args.result,
            "signal": args.signal,
            "key": args.key,
            "output_bytes": args.output_bytes,
            "at": now,
            "stage": args.stage,
            "mode": args.mode,
            "recovered": args.recovered,
            "head": current["head"],
            "harness": current["harness"],
            "observed_environment": args.environment,
        }
    )
    result = totals(data["events"])
    validate(data)
    save(path, data)
    return result


def validate_events(data):
    for event in data["events"]:
        if (
            not math.isfinite(event["at"])
            or event["at"] < 0
            or type(event["recovered"]) is not bool
            or event["observed_environment"] != data["required_environment"]
            or not event["head"]
            or event["mode"] not in MODES
            or event["kind"] not in KINDS
            or not event["stage"]
            or not re.fullmatch("[0-9a-f]{64}", event["harness"])
        ):
            raise ValueError("invalid event")


def validate_operations(data):
    operations = {}
    for event in data["events"]:
        op = event.get("operation")
        if event["kind"] in (OPERATION_STARTED, OPERATION_COMPLETED):
            apply_operation(operations, op, event["kind"], event)
    if (
        operations != data["operations"]
        or data["snapshot"]["harness"] != data["events"][-1]["harness"]
    ):
        raise ValueError("inconsistent journal")


def configure(p, name):
    if name == "diff":
        p.add_argument("files", type=Path, nargs=2)
        return
    if name != "snapshot":
        p.add_argument("state", type=Path)
    if name in ("status", "validate", "metrics", "verify-observability"):
        return
    p.add_argument("--skill", type=Path, action="append", default=[])
    p.add_argument("--input", type=Path, action="append", default=[])
    p.add_argument("--unknown", action="append", default=[])
    p.add_argument("--tool", action="append", default=[])
    p.add_argument("--settings", type=json.loads, default={})
    if name == "snapshot":
        return
    for key in ["repository", "environment"]:
        p.add_argument("--" + key, required=True)
    if name == "resume":
        return
    if name == "init":
        p.add_argument("--constraint", action="append", default=[])
        p.add_argument("--task", required=True)
        p.add_argument("--objective", required=True)
    else:
        p.add_argument("--recovered", action="store_true")
    p.set_defaults(recovered=False)
    p.add_argument("--verification-ref")
    p.add_argument("--operation")
    p.add_argument(
        "--kind",
        choices=[
            STAGE_STARTED,
            "stage.completed",
            OPERATION_STARTED,
            OPERATION_COMPLETED,
        ],
        default=STAGE_STARTED,
    )
    p.add_argument("--destructive", action="store_true")
    p.add_argument("--result", choices=["successful", "failed", "blocked"])
    p.add_argument(
        "--signal",
        choices=[
            "read",
            "query",
            "check",
            "reload",
            "delegate",
            "authorize",
            "discover",
            "retry",
            "human",
            "accept",
            "verify",
        ],
    )
    p.add_argument("--key")
    p.add_argument("--output-bytes", type=int)
    p.add_argument("--mode", choices=MODES, default="active")
    for key in ["completed", "pending", "blocked"]:
        p.add_argument("--" + key, nargs="*")
    p.add_argument("--decision", action="append", default=[])
    for key in ["stage", "next"]:
        p.add_argument("--" + key, required=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for name in (
        "snapshot",
        "init",
        "transition",
        "resume",
        "status",
        "validate",
        "metrics",
        "verify-observability",
        "diff",
    ):
        p = subs.add_parser(name)
        configure(p, name)
    args = parser.parse_args()
    if args.command == "diff":
        return diff(*map(read, args.files))
    if args.command == "snapshot":
        return snapshot(args)
    if args.command == "verify-observability":
        with tempfile.TemporaryDirectory(dir=args.state) as d:
            path = Path(d) / "probe"
            save(path, {"schema_version": 1})
            if (
                json.loads(path.read_text()) != {"schema_version": 1}
                or path.stat().st_mode & 0o077
            ):
                raise ValueError("private storage unavailable")
            return {"private_storage": True}
    return journal(args)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), sort_keys=True))
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
