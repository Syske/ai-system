#!/usr/bin/env python3
"""t49：tools/skip-audit.py 在合成 git 仓上的绕过率断言。"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "tools" / "skip-audit.py"


def _git(repo, *args):
    subprocess.run(
        ["git", *args],
        cwd=str(repo),
        check=True,
        capture_output=True,
        text=True,
    )


def _commit(repo, filename, message):
    path = Path(repo) / filename
    path.write_text(path.read_text(encoding="utf-8") + filename + "\n" if path.exists() else filename + "\n", encoding="utf-8")
    _git(repo, "add", filename)
    _git(repo, "commit", "-m", message)


class SkipAuditTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        self.workspace = self.root / "workspace"
        self.repo.mkdir()
        self.workspace.mkdir()
        _git(self.repo, "init")
        _git(self.repo, "config", "user.name", "Test")
        _git(self.repo, "config", "user.email", "test@example.com")

    def _audit(self):
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--from",
                "HEAD",
                "--repo",
                str(self.repo),
                "--workspace",
                str(self.workspace),
            ],
            capture_output=True,
            text=True,
        )

    def test_zero_of_three_commits_have_trailer(self):
        for index in range(3):
            _commit(self.repo, f"f{index}.txt", f"commit {index}")
        result = self._audit()
        self.assertEqual(result.returncode, 0, result.stderr)
        first = result.stdout.splitlines()[0]
        self.assertEqual(
            first,
            "bypass_ratio=100.0% commits_without_trailer=3 total=3",
        )

    def test_two_of_three_commits_have_trailer(self):
        _commit(self.repo, "a.txt", "feat: a\n\nAic-Run-Id: run-a")
        _commit(self.repo, "b.txt", "feat: b\n\nAic-Run-Id: run-b")
        _commit(self.repo, "c.txt", "fix: c without trailer")
        result = self._audit()
        self.assertEqual(result.returncode, 0, result.stderr)
        first = result.stdout.splitlines()[0]
        self.assertEqual(
            first,
            "bypass_ratio=33.3% commits_without_trailer=1 total=3",
        )

    def test_skill_event_ratio_counts_runs_with_skills(self):
        _commit(self.repo, "a.txt", "feat: a\n\nAic-Run-Id: run-a")
        runs = self.workspace / "runs"
        runs.mkdir()
        with_skills = runs / "run-a.jsonl"
        with_skills.write_text(
            json.dumps(
                {
                    "type": "agent_launched",
                    "payload": {"skills": ["implement"]},
                }
            )
            + "\n",
            encoding="utf-8",
        )
        without_skills = runs / "run-b.jsonl"
        without_skills.write_text(
            json.dumps({"type": "run_started", "payload": {}}) + "\n",
            encoding="utf-8",
        )
        result = self._audit()
        self.assertEqual(result.returncode, 0, result.stderr)
        second = result.stdout.splitlines()[1]
        self.assertEqual(
            second,
            "skill_event_ratio=50.0% runs_with_skills=1 total_runs=2",
        )


if __name__ == "__main__":
    unittest.main()
