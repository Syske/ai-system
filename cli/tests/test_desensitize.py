#!/usr/bin/env python3
"""Identity desensitization gate tests (check.py item 19).

ai-desensitize: allow-file —

The samples below are synthetic host names / user names chosen to exercise the
detector they necessarily match. The marker is explicit; the gate never infers
one (same convention as ai-secret-scan).

Covers:
- OS-default host shape (D2) blocks
- the local identity (D1 / D3) blocks when it is not generic
- placeholders pass
- line-level and file-level allow markers release
- the gate's own echo never re-introduces the identity (masking)
- the real repository has zero findings

Run:
    python -m unittest cli.tests.test_desensitize
"""

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from checks.base import Checker  # noqa: E402
from checks.desensitize import (  # noqa: E402
    GENERIC_NODES,
    GENERIC_USERS,
    _mask,
    check_desensitize,
    findings,
    identity,
)


def _write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return p


class TestDesensitize(unittest.TestCase):

    def test_default_host_shape_blocked(self):

        with tempfile.TemporaryDirectory() as tmp:
            f = _write(tmp, "a.md", "snapshot on LAPTOP-ABCDE1234 only\n")
            self.assertEqual([h[2] for h in findings([str(f)])], ["D2"])

    def test_placeholders_pass(self):

        with tempfile.TemporaryDirectory() as tmp:
            f = _write(tmp, "b.md",
                       "path metrics/by-machine/<machine-id>/x for <user>\n")
            self.assertEqual(findings([str(f)]), [])

    def test_line_marker_allows(self):

        with tempfile.TemporaryDirectory() as tmp:
            f = _write(tmp, "c.md",
                       "LAPTOP-ABCDE1234  # ai-desensitize: allow\n")
            self.assertEqual(findings([str(f)]), [])

    def test_file_marker_allows(self):

        with tempfile.TemporaryDirectory() as tmp:
            f = _write(tmp, "d.md",
                       "<!-- ai-desensitize: allow-file -->\nLAPTOP-ABCDE1234\n")
            self.assertEqual(findings([str(f)]), [])

    def test_local_hostname_blocked(self):

        _, node = identity()

        if not node or node.lower() in GENERIC_NODES:
            self.skipTest("local node is generic")

        with tempfile.TemporaryDirectory() as tmp:
            f = _write(tmp, "e.md", f"ran on {node}\n")
            self.assertEqual([h[2] for h in findings([str(f)])], ["D1"])

    def test_local_username_blocked(self):

        user, _ = identity()

        if not user or user.lower() in GENERIC_USERS:
            self.skipTest("local user is generic")

        with tempfile.TemporaryDirectory() as tmp:
            f = _write(tmp, "f.md", f"cd /home/{user}/ws\n")
            self.assertEqual([h[2] for h in findings([str(f)])], ["D3"])

    def test_mask_hides_identity(self):

        user, node = identity()
        masked = _mask(f"host {node} user {user}")

        if node and node.lower() not in GENERIC_NODES:
            self.assertNotIn(node, masked)

        if user and user.lower() not in GENERIC_USERS:
            self.assertNotIn(user, masked)

    def test_checker_reports_error(self):

        with tempfile.TemporaryDirectory() as tmp:
            f = _write(tmp, "g.md", "LAPTOP-ABCDE1234\n")
            c = Checker()
            check_desensitize(c, [str(f)])
            self.assertTrue(c.errors)

    def test_real_repository_clean(self):

        self.assertEqual(findings(), [])


if __name__ == "__main__":
    unittest.main()