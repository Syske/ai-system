"""P81 tests for shared Rule 2 detection and staged-line enforcement."""

import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0, str(REPO_ROOT / "tools"))

import pre_commit_gate as pcg
from checks.comment_language import (
    SELF_SCAN_BOUNDARY, added_line_numbers, english_comment_lines)


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True, capture_output=True, text=True,
    )


class CommentLanguageDetectorTests(unittest.TestCase):

    def test_rule2_keeps_existing_exemptions_and_reports_line(self):
        text = (
            "#!/usr/bin/env python3\n"
            "# This sentence should be localized.\n"
            "# 中文说明。\n"
            "# noqa: E501\n"
            "# TODO: keep this marker\n"
            "# Purpose describes a workflow keyword.\n"
            "# ---\n"
        )
        self.assertEqual(
            english_comment_lines(text),
            [(2, "This sentence should be localized.")],
        )

    def test_multiline_string_content_is_not_treated_as_comment(self):
        triple = chr(34) * 3
        text = f'value = {triple}\n# English inside string\n{triple}\n# Real English comment\n'
        self.assertEqual(english_comment_lines(text), [(4, "Real English comment")])

    def test_single_line_docstring_does_not_hide_following_comment(self):
        triple = chr(34) * 3
        self.assertEqual(
            english_comment_lines(f"{triple}one line{triple}\n# Real English comment\n"),
            [(2, "Real English comment")],
        )

    def test_legacy_self_scan_boundary_does_not_disable_staged_scan(self):
        text = f"# English before\n{SELF_SCAN_BOUNDARY}\n# English after\n"
        self.assertEqual(
            english_comment_lines(text, preserve_legacy_self_scan=True),
            [(1, "English before")],
        )
        self.assertEqual(
            english_comment_lines(text),
            [(1, "English before"), (3, "English after")],
        )

    def test_added_hunk_parser_handles_multiple_hunks_new_files_and_deletions(self):
        diff = (
            "@@ -1,0 +2,2 @@\n+x\n+y\n"
            "@@ -8 +11 @@\n-old\n+new\n"
            "@@ -15,3 +17,0 @@\n-old1\n-old2\n-old3\n"
        )
        self.assertEqual(added_line_numbers(diff), {2, 3, 11})
        self.assertEqual(added_line_numbers("@@ -0,0 +1,3 @@\n+a\n+b\n+c\n"), {1, 2, 3})
        self.assertEqual(added_line_numbers("rename only\n"), set())

    def test_path_filter_covers_nested_files_and_spaces(self):
        self.assertTrue(pcg.CODE_RE.match("cli/services/new module.py"))
        self.assertTrue(pcg.CODE_RE.match("tools/checks/nested/module.py"))
        self.assertFalse(pcg.CODE_RE.match("governance/notes.py"))
        self.assertFalse(pcg.CODE_RE.match("tools/module.py.txt"))


class StagedCommentLanguageGateTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "p81@example.invalid")
        git(self.repo, "config", "user.name", "P81 Test")
        git(self.repo, "config", "commit.gpgsign", "false")
        (self.repo / "tools").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def write_and_stage(self, rel, text):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        git(self.repo, "add", "--", rel)

    def commit_all(self, message="base"):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", message)

    def test_new_file_english_comment_blocks_with_location_and_escape_hatch(self):
        self.write_and_stage("tools/new.py", "# This is an English comment.\nvalue = 1\n")
        lines = pcg.comment_language_check(self.repo, ["tools/new.py"])
        joined = "\n".join(lines)
        self.assertIn("tools/new.py:1", joined)
        self.assertIn("LANGUAGE_CONVENTION Rule 2", joined)
        self.assertIn(pcg.NO_VERIFY_HINT, joined)

    def test_new_file_chinese_comment_passes(self):
        self.write_and_stage("tools/new.py", "# 这是中文注释。\nvalue = 1\n")
        self.assertEqual(pcg.comment_language_check(self.repo, ["tools/new.py"]), [])

    def test_unchanged_legacy_english_comment_is_exempt(self):
        self.write_and_stage("tools/existing.py", "# This legacy sentence remains.\nvalue = 1\n")
        self.commit_all()
        (self.repo / "tools/existing.py").write_text(
            "# This legacy sentence remains.\nvalue = 2\n", encoding="utf-8")
        git(self.repo, "add", "--", "tools/existing.py")
        self.assertEqual(pcg.comment_language_check(self.repo, ["tools/existing.py"]), [])

    def test_new_english_comment_on_existing_file_blocks(self):
        self.write_and_stage("tools/existing.py", "value = 1\n")
        self.commit_all()
        (self.repo / "tools/existing.py").write_text(
            "value = 1\n# This newly added sentence is English.\n", encoding="utf-8")
        git(self.repo, "add", "--", "tools/existing.py")
        lines = pcg.comment_language_check(self.repo, ["tools/existing.py"])
        self.assertTrue(any("tools/existing.py:2" in line for line in lines))

    def test_staged_diff_is_used_instead_of_worktree_diff(self):
        self.write_and_stage("tools/new.py", "value = 1\n")
        self.commit_all()
        (self.repo / "tools/new.py").write_text(
            "# This staged comment is English.\nvalue = 1\n", encoding="utf-8")
        git(self.repo, "add", "--", "tools/new.py")
        (self.repo / "tools/new.py").write_text(
            "# This staged comment is English.\nvalue = 2\n", encoding="utf-8")
        lines = pcg.comment_language_check(self.repo, ["tools/new.py"])
        self.assertTrue(any("tools/new.py:1" in line for line in lines))

    def test_staged_blob_wins_over_unstaged_worktree_text(self):
        self.write_and_stage("tools/new.py", "# 中文 staged comment\nvalue = 1\n")
        (self.repo / "tools/new.py").write_text(
            "# This unstaged English text is not in the commit.\nvalue = 1\n",
            encoding="utf-8")
        self.assertEqual(pcg.comment_language_check(self.repo, ["tools/new.py"]), [])

    def test_empty_staged_set_does_not_block(self):
        blocked, lines = pcg.run_checks(self.repo, [], [], [], [])
        self.assertFalse(blocked)
        self.assertEqual(lines, [])

    def test_main_registers_the_new_gate(self):
        self.write_and_stage("tools/new.py", "# This new comment is English.\n")
        output = io.StringIO()
        with mock.patch.object(pcg, "git_repo_root", return_value=self.repo):
            with contextlib.redirect_stdout(output):
                code = pcg.main([])
        self.assertEqual(code, 1)
        self.assertIn("Python comment language check FAILED", output.getvalue())

    def test_legacy_exemption_test_is_sensitive_to_full_file_scan_mutation(self):
        self.write_and_stage("tools/existing.py", "# This legacy sentence remains.\nvalue = 1\n")
        self.commit_all()
        (self.repo / "tools/existing.py").write_text(
            "# This legacy sentence remains.\nvalue = 2\n", encoding="utf-8")
        git(self.repo, "add", "--", "tools/existing.py")
        with mock.patch("checks.comment_language.added_line_numbers", return_value={1, 2}):
            mutated = pcg.comment_language_check(self.repo, ["tools/existing.py"])
        self.assertTrue(any("tools/existing.py:1" in line for line in mutated))


if __name__ == "__main__":
    unittest.main()
