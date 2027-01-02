#!/usr/bin/env -S uv run --script
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Exercise recovery locally. Set LUFOX_SKILL_ROOT to include the five integration fixtures."""

import json
import os
import runpy
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("LUFOX_SKILL_ROOT", HERE.parent))
SCRIPTS = HERE / "skills/agent-harness/scripts"
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
ENV["LUFOX_SKILL_REPO"] = str(ROOT / "skill-repo-skill")
ENV["PYTHONDONTWRITEBYTECODE"] = "1"


class Fixture(unittest.TestCase):
    def setUp(self):
        # Keep private records outside the Git repository wrapping TMPDIR in CI.
        tmp = tempfile.TemporaryDirectory(dir=os.environ.get("RUNNER_TEMP"))
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        checkout = tempfile.TemporaryDirectory()
        self.addCleanup(checkout.cleanup)
        self.repo = Path(checkout.name) / "repo"
        self.repo.mkdir()
        self.env = dict(ENV, LUFOX_STATE_DIR=str(self.root))
        self.state = self.root / "state.json"
        self.git("init", "-q")
        self.base = self.commit("policy", "original")

    def git(self, *args):
        return (
            subprocess.check_output(
                [
                    "git",
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=test@example.invalid",
                    "-c",
                    "commit.gpgsign=false",
                    *args,
                ],
                cwd=self.repo,
                env=ENV,
            )
            .decode()
            .strip()
        )

    def commit(self, name, value):
        (self.repo / name).write_text(value)
        self.git("add", name)
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def call(self, script, *args, ok=True):
        result = subprocess.run(
            [sys.executable, str(script), *args],
            cwd=self.repo,
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr + result.stdout)
        return json.loads(result.stdout) if result.stdout else None

    def event(self, command, *args, ok=True):
        common = ["--environment", "local-wsl", "--repository", "demo"]
        if command == "init":
            common += ["--task", "T1", "--objective", "test", "--decision", "D1"]
        if command != "resume":
            common += ["--stage", "test", "--next", "review"]
        return self.call(
            SCRIPTS / "execution-state.py", command, self.state, *common, *args, ok=ok
        )


class JournalTests(Fixture):
    def test_recovery(self):
        self.event("init")
        op = ["--operation", "publish", "--kind", "operation.started", "--destructive"]
        self.event("transition", *op)
        self.assertEqual(self.event("resume")["incomplete"], ["publish"])
        self.event(
            "transition",
            "--kind",
            "operation.completed",
            "--operation",
            "publish",
            "--result",
            "successful",
        )
        before = self.state.read_bytes()
        self.event("transition", *op, ok=False)
        self.assertEqual(before, self.state.read_bytes())
        self.commit("README", "changed")
        self.assertTrue(self.event("resume")["recheck"])
        self.assertGreater(
            self.event("transition", "--recovered")["seconds"]["unknown"], 0
        )
        self.call(SCRIPTS / "execution-state.py", "validate", self.state)
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)

    def test_verified_resolution(self):
        self.event("init")
        start = [
            "--operation",
            "publish",
            "--kind",
            "operation.started",
            "--destructive",
        ]
        finish = ["--operation", "publish", "--kind", "operation.completed", "--result"]
        self.event("transition", *start)
        self.event("transition", *finish, "blocked")
        self.event("transition", *start, ok=False)
        self.event("transition", *finish, "successful", ok=False)
        self.event(
            "transition", *finish, "successful", "--verification-ref", "external-42"
        )
        self.event("transition", *start, ok=False)
        self.event("transition", "--mode", "done")

    def test_concurrent_writers(self):
        from concurrent.futures import ThreadPoolExecutor

        self.event("init")

        def update(idx):
            return self.event("transition", "--decision", str(idx))

        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(update, range(6)))
        decisions = self.event("resume")["record"]["decisions"]
        self.assertEqual(sorted(decisions), ["0", "1", "2", "3", "4", "5", "D1"])

    def test_private_boundary(self):
        outside = self.root.parent / "outside.json"
        self.call(SCRIPTS / "execution-state.py", "status", outside, ok=False)
        self.assertFalse((outside.parent / "outside.json.lock").exists())
        self.event("init")
        self.call(
            SCRIPTS / "managed.py",
            self.state,
            "../other",
            "--template",
            "a",
            "--version",
            "1",
            ok=False,
        )

    def test_preflight(self):
        requirements = self.root / "requirements"
        requirements.write_text(
            json.dumps(
                {
                    "execution_environment": {"allowed": ["local-wsl"]},
                    "cloud_execution": "prohibited",
                    "powershell": "prohibited",
                    "shell": "pwsh",
                }
            )
        )
        report = self.call(SCRIPTS / "preflight.py", requirements, "cloud", ok=False)
        self.assertIn("shell", report["missing"])
        self.assertIn("cloud_execution", report["missing"])
        self.assertTrue(
            self.call(SCRIPTS / "execution.py", "verify-observability", self.root)[
                "private_storage"
            ]
        )

    def test_native(self):
        from unittest.mock import patch

        check = runpy.run_path(str(SCRIPTS / "preflight.py"))["check"]
        req = {
            "execution_environment": {"allowed": ["local-linux"]},
            "cloud_execution": "prohibited",
            "powershell": "prohibited",
        }
        with (
            patch("platform.system", return_value="Linux"),
            patch("platform.release", return_value="6.8"),
        ):
            for shell in ("fish", "dash", "/bin/bash"):
                self.assertTrue(
                    check(dict(req, shell=shell), "local-linux")["compliant"]
                )
            self.assertFalse(
                check(dict(req, shell=r"C:\bin\PowerShell.EXE"), "local-linux")[
                    "compliant"
                ]
            )
            for bad in (
                {"execution_environment": {"allowed": "not-cloud"}},
                {"cloud_execution": "prohibted"},
                {"powershell": "typo"},
                {"tools": "git"},
            ):
                self.assertFalse(
                    check(dict(req, shell="bash") | bad, "local-linux")["compliant"]
                )
        self.assertFalse(
            check({"execution_environment": {"allowed": "not-cloud"}}, "cloud")[
                "compliant"
            ]
        )

    def test_runner_gate(self):
        (self.repo / "migrations").mkdir()
        head = self.commit("migrations/demo.sql", "schema")
        policy = self.root / "policy"
        policy.write_text('{"review_rules":[]}')
        output = self.root / "results"
        self.env.update(
            UV_CACHE_DIR=str(self.root / "uv-cache"),
            HARNESS_REVIEW_POLICY=str(policy),
            HARNESS_REVIEW_BASE=self.base,
            HARNESS_REVIEW_RESULTS=str(output),
        )
        good = [
            {"review": r, "status": "pass"}
            for r in ("migration", "schema-compatibility")
        ]
        for rows, expected in (
            ([], 2),
            (good, 0),
            (good + [{"review": "migration", "status": "fail"}], 2),
        ):
            output.write_text(json.dumps({"head": head, "results": rows}))
            result = subprocess.run(
                ["bash", SCRIPTS / "run-shipped-checkpoints.sh"],
                env=self.env,
                cwd=self.repo,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
            self.assertIn("migration", result.stdout, result.stderr)

    def test_empty_entries(self):
        for field in ("constraint", "decision", "blocked", "pending", "completed"):
            self.event("init", "--" + field, "", ok=False)
            self.assertFalse(self.state.exists())

    def test_missing_review_inputs(self):
        env = dict(
            self.env,
            HARNESS_REVIEW_POLICY="policy",
            HARNESS_REVIEW_RESULTS="report",
            HARNESS_REVIEW_BASE=self.base,
        )
        for key in ("HARNESS_REVIEW_BASE", "HARNESS_REVIEW_RESULTS"):
            result = subprocess.run(
                ["bash", SCRIPTS / "run-shipped-checkpoints.sh"],
                env={k: v for k, v in env.items() if k != key},
                cwd=self.repo,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn(key, result.stderr)

    def test_review_gate(self):
        head = self.commit("ext_tables.sql", "change")
        output = self.root / "verified"
        cli = [
            SCRIPTS / "select-reviews.py",
            self.base,
            "--enforce",
            "--verification",
            output,
        ]
        for rev in (self.base, head):
            output.write_text(
                json.dumps(
                    {
                        "head": rev,
                        "results": [
                            {"review": review, "status": "pass"}
                            for review in ("migration", "schema-compatibility")
                        ],
                    }
                )
            )
            self.call(*cli, ok=rev == head)
        (self.repo / "ext_tables.sql").write_text("dirty")
        self.call(*cli, ok=False)

        # A local deletion must not hide a new file from the HEAD review.
        (self.repo / "ext_tables.sql").unlink()
        self.call(*cli, ok=False)

    def test_skill_tree(self):
        skill_dir = self.root / "plugin"
        files = skill_dir / "skills/example"
        files.mkdir(parents=True)
        (skill_dir / "plugin.json").write_text('{"name":"example","version":"1"}')
        script = SCRIPTS / "harness-snapshot.py"
        (files / "SKILL.md").write_text("first")
        first = self.call(script, "--skill", skill_dir)
        self.assertEqual(first["versions"], {"example": "1"})
        (files / "SKILL.md").write_text("second")
        self.assertNotEqual(
            first["harness"], self.call(script, "--skill", skill_dir)["harness"]
        )

    def test_snapshot(self):
        script = SCRIPTS / "harness-snapshot.py"
        self.commit("AGENTS.md", "old")
        a = self.call(script, "--tool", "git", "--tool", "php")
        self.assertEqual(a, self.call(script, "--tool", "php", "--tool", "git"))
        self.commit("AGENTS.md", "new")
        self.assertNotEqual(
            a["harness"], self.call(script, "--tool", "git", "--tool", "php")["harness"]
        )
        self.call(script, "--settings", '{"token":"private"}', ok=False)

    def test_template(self):
        base, local, new = [self.repo / x for x in ("base", "local", "new")]
        for f, v in zip((base, local, new), ("a", "c", "b"), strict=True):
            f.write_text(v)
        script = SCRIPTS / "managed.py"
        record = self.repo / "record"
        record.write_text(
            json.dumps(
                self.call(script, base, local, "--template", "a", "--version", "1")
            )
        )
        args = [base, local, "--record", record, "--new", new]
        self.assertEqual(self.call(script, *args, ok=False)["status"], "conflict")
        new.write_text("a")
        self.assertEqual(self.call(script, *args)["status"], "override")
        self.assertEqual(local.read_text(), "c")
        local.write_bytes(b"a")
        new.write_bytes(b"a\n")
        self.assertTrue(self.call(script, *args)["diff"])
        for file in (base, local):
            file.write_bytes("café".encode())
        record.write_text(
            json.dumps(
                self.call(script, base, local, "--template", "a", "--version", "1")
            )
        )
        self.env.update(LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
        self.assertIn("-café", self.call(script, *args)["diff"])


def skill(name, script):
    repo = "it-maintenance" if name == "netresearch-maintenance" else name
    return ROOT / (repo + "-skill") / "skills" / name / "scripts" / script


@unittest.skipUnless(os.environ.get("LUFOX_SKILL_ROOT"), "requires sibling skills")
class Integration(Fixture):
    def metrics(self):
        log = self.root / "synthetic.jsonl"
        log.write_text('{"type":"user","timestamp":"2026-01-01T00:00:00Z"}\n')
        return self.call(
            skill("retro", "collect-session-metrics.py"),
            "--transcript-file",
            log,
            "--execution-state",
            self.state,
        )["execution"]

    def test_interrupted_pr(self):
        self.event("init")
        self.event("transition", "--mode", "interrupted")
        head = self.commit("review", "fixed")
        self.assertEqual(self.event("resume")["record"]["decisions"], ["D1"])
        rows = self.repo / "findings"
        rows.write_text(
            json.dumps(
                [
                    {
                        "id": "f",
                        "source": "review",
                        "root_cause": "logic",
                        "evidence": "test",
                        "revision": self.base,
                        "verdict": "confirmed",
                        "disposition": "fixed",
                        "reason": "test passes",
                        "verified_revision": self.base,
                        "resolution_revision": self.base,
                    }
                ]
            )
        )
        self.assertTrue(
            self.call(skill("github-project", "findings.py"), rows, head, ok=False)[0][
                "open"
            ]
        )
        self.event("transition", "--recovered")
        self.assertGreater(self.metrics()["seconds"]["unknown"], 0)

    def graph(self):
        source = self.root / "rules.json"
        source.write_text(
            json.dumps(
                [
                    {"id": "ADR", "type": "adr"},
                    {
                        "id": "HTTP",
                        "type": "rule",
                        "derived_from": ["ADR"],
                        "implemented_by": ["php-modernization"],
                    },
                    {"id": "php-modernization", "type": "skill"},
                ]
            )
        )
        (self.repo / ".git/info/exclude").write_text("graph.sqlite\n")
        args = [skill("agent-rules", "graph.py"), self.repo / "graph.sqlite"]
        self.call(*args, "build", source)
        return args

    def test_php(self):
        self.assertIn(
            "php-modernization", self.call(*self.graph(), "why", "HTTP")["nodes"]
        )
        self.event("init")
        self.commit("composer.json", '{"require":{"php":"^8.3"}}')
        profile = self.call(
            Path(os.environ["LUFOX_SPECIALISTS"])
            / "php-modernization/scripts/introspect.py"
        )
        self.assertEqual(profile["php_version_constraint"], "^8.3")
        for _ in range(2):
            self.event(
                "transition",
                "--signal",
                "check",
                "--key",
                "php-lint",
                "--result",
                "successful",
            )
        self.assertEqual(self.metrics()["investigate"]["repeated-check"], 1)

    def test_typo3(self):
        (self.repo / "Classes").mkdir()
        self.commit("Classes/Example.php", "<?php exec_SELECTquery();")
        scan = (
            Path(os.environ["LUFOX_SPECIALISTS"])
            / "typo3-extension-upgrade/scripts/scan-deprecations.sh"
        )
        self.assertIn(
            "exec_SELECTquery",
            subprocess.check_output(
                ["bash", str(scan), str(self.repo)], env=ENV, text=True
            ),
        )
        self.commit("ext_tables.sql", "CREATE TABLE demo (uid int);")
        reviews = self.call(SCRIPTS / "select-reviews.py", self.base, ok=False)
        self.assertIn("migration", [r["review"] for r in reviews])
        policy = self.root / "fleet.json"
        policy.write_text(
            json.dumps(
                {
                    "templates": {},
                    "checkpoints": ["migration"],
                    "references": [],
                    "skills": {},
                    "conventions": {},
                }
            )
        )
        result = self.call(
            skill("netresearch-maintenance", "harness-report.py"), policy, self.repo
        )
        self.assertIn(["missing-checkpoint", "migration"], result[0]["findings"])

    def test_improvement(self):
        fixture = runpy.run_path(
            str(ROOT / "skill-repo-skill/tests/agent-evidence.py")
        )["EvidenceTests"]()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        tested = self.commit("skill", "new")
        suite = fixture.root / "suite.json"
        suite.write_text(json.dumps(fixture.suite_fixture(self.base, tested)))
        cli = skill("retro", "improvement.py")
        for state in ("observed", "triaged", "proposed", "validating"):
            self.call(cli, self.state, state, "observation", "--id", "IMP")
        args = [
            "--repo",
            self.repo,
            "--suite",
            suite,
        ]
        self.call(cli, self.state, "validated", "test", *args)
        self.commit("skill", "stale")
        self.call(cli, self.state, "integrated", "merge", *args, ok=False)
        head = self.commit("skill", "new")
        self.call(cli, self.state, "integrated", "merge", *args)
        self.call(cli, self.state, "observing", "follow-up")
        outcome = self.root / "outcome"
        for state in ("effective", "inconclusive"):
            outcome.write_text(
                json.dumps(
                    {
                        "candidate": "IMP",
                        "head": head,
                        "at": time.time(),
                        "measurement": "no data",
                        "opportunities": [],
                        "result": state,
                    }
                )
            )
            self.call(
                cli,
                self.state,
                state,
                "study",
                "--outcome",
                outcome,
                ok=state == "inconclusive",
            )

    def test_architecture(self):
        self.assertIn("HTTP", self.call(*self.graph(), "impact", "ADR")["nodes"])
        self.commit("HttpClient.php", "<?php")
        self.assertEqual(
            self.call(
                SCRIPTS / "select-reviews.py", self.base, "--available", "http-policy"
            )[0]["review"],
            "http-policy",
        )
        self.call(
            skill("retro", "improvement.py"),
            self.state,
            "observed",
            "ADR",
            "--id",
            "HTTP",
        )
        self.assertEqual(json.loads(self.state.read_text())["status"], "observed")


if __name__ == "__main__":
    unittest.main()
