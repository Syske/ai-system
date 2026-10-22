"""MVP-1c: Codeup MR 链接 → code-review 输入（mr_target + after_field 钩子）。

评审本身不变：仍是 Projects + Branch Mapping + Base Branch。本模块只把粘贴的
MR URL 变成这三个值（并记录 patchset），让人不必在终端手跑 codeup-mr.py 再手抄
分支名。repoId 一律由 URL 反查（凭据里的 repo_id 可能是别的仓库的陈旧值）。
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cli.services import command_hooks, mr_target  # noqa: E402

MR_URL = (
    "https://codeup.aliyun.com/6183d17ff1ae9b61971d96b5"
    "/coolcollege/backend/qa_manage/change/41"
)


class _Wizard:
    def __init__(self, root):
        self.root = Path(root)
        self.projects_root = self.root / "projects"


class TestParseUrl(unittest.TestCase):
    def test_codeup_change_url(self):
        facts = mr_target.parse_url(MR_URL)
        self.assertEqual(facts["org_id"], "6183d17ff1ae9b61971d96b5")
        self.assertEqual(facts["repo_path"], "coolcollege/backend/qa_manage")
        self.assertEqual(facts["repo_name"], "qa_manage")
        self.assertEqual(facts["local_id"], "41")

    def test_trailing_slash_and_non_mr_urls(self):
        self.assertEqual(
            mr_target.parse_url(MR_URL + "/")["local_id"], "41"
        )
        self.assertIsNone(mr_target.parse_url("https://codeup.aliyun.com/x/y"))
        self.assertIsNone(mr_target.parse_url(""))
        self.assertIsNone(mr_target.parse_url("not-a-url"))


class TestResolveRepoId(unittest.TestCase):
    """repoId 必须来自 search-repos 输出（按 path 精确匹配），不读缓存。"""

    def test_exact_path_wins_over_name(self):
        facts = mr_target.parse_url(MR_URL)
        rows = "\n".join([
            "1740369\tqa_manage\tother/group/qa_manage\t...",
            "3954919\tqa_manage\tcoolcollege/backend/qa_manage\t...",
        ])
        with mock.patch.object(mr_target, "_run", return_value=rows):
            self.assertEqual(mr_target.resolve_repo_id(facts), "3954919")

    def test_falls_back_to_name_match(self):
        facts = mr_target.parse_url(MR_URL)
        rows = "3954919\tqa_manage\tunknown/path\t..."
        with mock.patch.object(mr_target, "_run", return_value=rows):
            self.assertEqual(mr_target.resolve_repo_id(facts), "3954919")

    def test_unknown_repo_raises(self):
        facts = mr_target.parse_url(MR_URL)
        with mock.patch.object(mr_target, "_run", return_value="No repositories found."):
            with self.assertRaises(RuntimeError):
                mr_target.resolve_repo_id(facts)


class TestResolvePatchset(unittest.TestCase):
    def test_latest_source_patchset_is_selected(self):
        payload = (
            '[{"versionNo":1,"relatedMergeItemType":"MERGE_SOURCE",'
            '"shortId":"aaaa","patchSetName":"v1"},'
            '{"versionNo":4,"relatedMergeItemType":"MERGE_SOURCE",'
            '"shortId":"e6fd26fd","patchSetName":"v4"},'
            '{"versionNo":9,"relatedMergeItemType":"MERGE_TARGET",'
            '"shortId":"base","patchSetName":"Base"}]'
        )
        with mock.patch.object(mr_target, "_run", return_value=payload):
            patchset = mr_target.resolve_patchset("3954919", "41")
        self.assertEqual(patchset["version_no"], 4)
        self.assertEqual(patchset["short_id"], "e6fd26fd")

    def test_no_source_patchset_returns_none(self):
        payload = '[{"versionNo":2,"relatedMergeItemType":"MERGE_TARGET"}]'
        with mock.patch.object(mr_target, "_run", return_value=payload):
            self.assertIsNone(mr_target.resolve_patchset("1", "1"))


class TestSummary(unittest.TestCase):
    def test_summary_carries_branches_and_patchset(self):
        text = mr_target.summary(
            {
                "local_id": "41",
                "status": "TO_BE_MERGED",
                "source_branch": "src",
                "target_branch": "master",
                "patchset": {"name": "版本4", "short_id": "e6fd26fd"},
            },
            "qa_manage",
        )
        for expected in ("!41", "src", "master", "版本4", "e6fd26fd", "projects/qa_manage"):
            self.assertIn(expected, text)


class TestCodeReviewMrHook(unittest.TestCase):
    """after_field 把 MR 解析结果预填成 Projects/Branch Mapping/Base Branch。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        (root / "projects").mkdir()
        (root / "projects" / "qa_manage").mkdir()
        (root / "projects" / "qa_manage" / ".git").mkdir()
        self.wizard = _Wizard(root)
        self.hooks = command_hooks.get_hooks("code-review")

    def tearDown(self):
        self._tmp.cleanup()

    def test_populates_fields_and_fetches_branch(self):
        resolved = {
            "local_id": "41",
            "repo_name": "qa_manage",
            "source_branch": "cc_branch",
            "target_branch": "master",
            "status": "TO_BE_MERGED",
            "patchset": {"name": "版本4", "short_id": "e6fd26fd"},
        }

        with mock.patch.object(mr_target, "resolve", return_value=resolved), \
                mock.patch(
                    "cli.services.repo_target.fetch_branch",
                    return_value=(True, "qa_manage: fetched"),
                ) as fetch:
            values = {"MR": MR_URL}
            derived = self.hooks.after_field(self.wizard, values, "MR")

        self.assertEqual(derived["Projects"], "qa_manage")
        self.assertEqual(derived["Branch Mapping"], "qa_manage:cc_branch")
        self.assertEqual(derived["Base Branch"], "master")
        self.assertIn("版本4", derived["MR"])
        fetch.assert_called_once()
        self.assertEqual(fetch.call_args[0][2], "cc_branch")

    def test_resolution_failure_leaves_fields_untouched(self):
        with mock.patch.object(
            mr_target, "resolve", side_effect=RuntimeError("boom")
        ):
            derived = self.hooks.after_field(self.wizard, {"MR": MR_URL}, "MR")

        self.assertEqual(derived, {})

    def test_other_fields_are_ignored(self):
        self.assertEqual(
            self.hooks.after_field(self.wizard, {"MR": MR_URL}, "Projects"), {}
        )
        self.assertEqual(self.hooks.after_field(self.wizard, {}, "MR"), {})


class TestMrFieldOrdering(unittest.TestCase):
    """MR 必须排在必填的 Projects 之前，否则入口无意义。"""

    def test_mr_field_is_asked_first(self):
        from cli.services.wizard.fields import WizardFields

        text = (REPO_ROOT / "workflows" / "code-review.md").read_text(
            encoding="utf-8"
        )

        class _W(WizardFields):
            root = REPO_ROOT

            def _parse_inputs(self, _text):
                from cli.services.workflow_reader import parse_inputs

                return parse_inputs(text)

        fields = _W()._fields_for(("code-review", "workflow"))
        self.assertEqual(fields[0][0], "MR")
        self.assertIn(("Projects", True), fields)


if __name__ == "__main__":
    unittest.main()