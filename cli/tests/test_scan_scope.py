#!/usr/bin/env python3
"""Scan-scope tests: what the content gates see when no file list is given.

check.py calls the identity (item 19) and secret (item 18) gates without a file
list; the pre-commit hook calls them with the staged list. Those two paths used
to disagree: the no-list path filtered to `git ls-files` (the index), so a file
that had been written but not yet `git add`-ed was structurally invisible while
the hook blocked it. Measured 2026-11-10: the same untracked file produced 0
findings through `findings(None)` and 1 finding through the explicit list, in
both gates.

The scope is deliberately narrow — index UNION untracked-not-ignored
(`checks.base.scanned_rels`). These tests pin both halves of that boundary:

- an untracked, not-ignored file IS scanned (the fix)
- a git-ignored file is NOT scanned (`.env`, machine config, Experience Inbox)
- a file inside a nested git repository is NOT scanned (git reports the
  directory only)

Run:
    python3 -m unittest cli.tests.test_scan_scope
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from checks import desensitize, secret_scan  # noqa: E402
from checks.desensitize import GENERIC_NODES, identity  # noqa: E402


def _git(repo, *args):
    subprocess.run(
        ["git", "-c", "user.email=t@example.invalid", "-c", "user.name=t", *args],
        cwd=repo, capture_output=True, check=True,
    )


def _fake_vendor_key():
    """Build an S1-shaped token without writing one into this file."""

    return "AKIA" + "A" * 16


class TempRepo(unittest.TestCase):
    """A real git repo in a temp dir, plus both gate module roots pointed at it."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        _git(self.repo, "init", "-q", ".")
        self.write("README.md", "# repo\n")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-qm", "init")
        self._orig = (desensitize.ROOT, secret_scan.ROOT)
        desensitize.ROOT = self.repo
        secret_scan.ROOT = self.repo

    def tearDown(self):
        desensitize.ROOT, secret_scan.ROOT = self._orig
        self._tmp.cleanup()

    def write(self, rel, text):
        p = self.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def desensitize_ids(self):
        return {h[2] for h in desensitize.findings(None)}

    def secret_ids(self):
        return {h[2] for h in secret_scan.findings(None)}


class UntrackedFileIsScanned(TempRepo):

    def test_identity_in_untracked_file_is_found(self):
        """The 2026-10-29 near-miss: host name written, file not yet added."""

        _, node = identity()

        if not node or node.lower() in GENERIC_NODES:
            self.skipTest("local node is generic")

        self.write("new-report.md", f"written on {node}\n")
        self.assertIn("D1", self.desensitize_ids())

    def test_secret_in_untracked_file_is_found(self):
        self.write("new-config.md", f"aws = '{_fake_vendor_key()}'\n")
        self.assertIn("S1", self.secret_ids())

    def test_staged_file_is_still_scanned(self):
        """Staging must not narrow the visible set (index membership)."""

        self.write("staged.md", f"aws = '{_fake_vendor_key()}'\n")
        _git(self.repo, "add", "staged.md")
        self.assertIn("S1", self.secret_ids())


class IgnoredFileIsNotScanned(TempRepo):

    def test_gitignored_file_stays_out_of_scope(self):
        """A local .env and machine config are not repository risks."""

        self.write(".gitignore", ".env\nlocal.yaml\n")
        self.write(".env", f"aws = '{_fake_vendor_key()}'\n")
        self.write("local.yaml", "home: /home/someone/ws\n")
        self.assertEqual(self.secret_ids(), set())
        self.assertEqual(self.desensitize_ids(), set())


class NestedRepositoryIsNotScanned(TempRepo):

    def test_files_inside_a_nested_repo_stay_out_of_scope(self):
        inner = self.repo / "sub" / "inner"
        inner.mkdir(parents=True)
        _git(inner, "init", "-q", ".")
        (inner / "x.md").write_text(f"aws = '{_fake_vendor_key()}'\n", encoding="utf-8")
        self.assertEqual(self.secret_ids(), set())


class ScopeHelper(unittest.TestCase):

    def test_git_unavailable_returns_none(self):
        """None means "no membership filter" — never "scan nothing"."""

        from checks.base import scanned_rels

        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(scanned_rels(Path(tmp)))


if __name__ == "__main__":
    unittest.main()
