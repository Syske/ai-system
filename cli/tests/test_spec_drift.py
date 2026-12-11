#!/usr/bin/env python3
"""t76 / P2 spec_drift 检查的语义分层测试。

覆盖：
  * 注册：spec_drift 进入 _entries() 与 CHANGE_CHECK_NAMES（由 check_registry 派生校验，无硬编码计数）；
  * 卡基线 sha 与 spec 文件一致 → 静默通过；
  * sha 不一致 → WARN（含卡 id 与期望/实际前缀）；
  * spec 文件缺失 → WARN；
  * 无 spec_baseline 的卡 → 跳过不报；
  * JSON 旁车源坏 → 跳过并 WARN、不崩溃；
  * JSON 旁车源优先（md 无基线但 sidecar 有）；
  * 无 workspaces/ 目录 → 整腿 SKIP；
  * JSON-only 卡漂移 → WARN。
所有用例用临时目录构造，不依赖真实仓库卡片。"""

import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks import CHANGE_CHECK_NAMES, _entries  # noqa: E402
from checks.base import Checker  # noqa: E402
from checks.spec_drift import check_spec_drift  # noqa: E402
sys.path.insert(0, str(REPO / "cli" / "tests"))
from check_registry import assert_registry_consistent  # noqa: E402


CARD_TMPL = (
    "# {cid}: 漂移测试\n\n"
    "**服务**: demo\n\n"
    "**Spec引用**: {spec}\n\n"
    "{baseline}"
    "**证据等级**: E1\n"
)


def _card_text(cid, spec, baseline_line=""):
    return CARD_TMPL.format(cid=cid, spec=spec, baseline=baseline_line)


def _baseline_line(spec, sha, frozen="2026-12-11T00:00:00Z"):
    return f"**Spec 基线**: {spec} @ {sha} ({frozen})\n\n"


class _Base(unittest.TestCase):

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._td.name)
        # 模拟 repo 根（ai-system）与 workspace 根（其父）
        self.repo_root = self.tmp / "ai-system"
        self.repo_root.mkdir()
        self.cards = self.tmp / "workspaces" / "proj" / "tasks" / "cards"
        self.cards.mkdir(parents=True)
        self.spec = self.tmp / "specs" / "spec.md"
        self.spec.parent.mkdir(parents=True)
        self.spec.write_text("spec v1\n", encoding="utf-8")
        self.sha = hashlib.sha256(self.spec.read_bytes()).hexdigest()

    def tearDown(self):
        self._td.cleanup()

    def _write_card(self, cid, baseline_line):
        (self.cards / f"{cid}.md").write_text(
            _card_text(cid, str(self.spec), baseline_line), encoding="utf-8"
        )

    def _check(self):
        c = Checker()
        check_spec_drift(c, root=str(self.repo_root))
        return c


class TestSemantics(_Base):

    def test_consistent_is_clean(self):
        self._write_card("T-001", _baseline_line(str(self.spec), self.sha))
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)

    def test_sha_mismatch_warns(self):
        wrong = "a" * 64
        self._write_card("T-002", _baseline_line(str(self.spec), wrong))
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertTrue(c.warnings)
        msg = c.warnings[0]
        self.assertIn("T-002", msg)
        self.assertIn("已漂移", msg)
        self.assertIn(wrong[:12], msg)
        self.assertIn(self.sha[:12], msg)

    def test_missing_spec_file_warns(self):
        missing = self.tmp / "specs" / "gone.md"
        self._write_card("T-003", _baseline_line(str(missing), self.sha))
        c = self._check()
        self.assertTrue(any("T-003" in w and "缺失" in w for w in c.warnings), c.warnings)

    def test_card_without_baseline_is_skipped(self):
        self._write_card("T-004", "")
        c = self._check()
        self.assertEqual([], c.warnings)
        self.assertEqual([], c.errors)

    def test_bad_json_sidecar_warns_not_crashes(self):
        # md 存在，同目录旁车 JSON 坏
        self._write_card("T-005", _baseline_line(str(self.spec), self.sha))
        (self.cards / "T-005.card.json").write_text("{not json", encoding="utf-8")
        c = self._check()
        self.assertEqual([], c.errors)  # 绝不抛异常 / 报 error
        self.assertTrue(any("T-005" in w and "解析失败" in w for w in c.warnings), c.warnings)

    def test_json_sidecar_takes_precedence(self):
        # md 无基线，旁车 JSON 有正确基线 → 静默通过（说明以 sidecar 为准）
        self._write_card("T-006", "")
        payload = {"frontmatter": {"spec_baseline": {"path": str(self.spec), "sha256": self.sha}}}
        (self.cards / "T-006.card.json").write_text(json.dumps(payload), encoding="utf-8")
        c = self._check()
        self.assertEqual([], c.warnings)
        self.assertEqual([], c.errors)

    def test_json_only_card_drift_warns(self):
        payload = {"frontmatter": {"spec_baseline": {"path": str(self.spec), "sha256": "b" * 64}}}
        (self.cards / "T-007.json").write_text(json.dumps(payload), encoding="utf-8")
        c = self._check()
        self.assertTrue(any("T-007" in w and "已漂移" in w for w in c.warnings), c.warnings)


class TestDeduplication(_Base):
    """t78 / t77-F1 回归：同 stem 的 <id>.md + <id>.json 只评估一次。"""

    def test_same_stem_md_and_json_warn_once(self):
        # aic card new 产物：<id>.md 当卡、<id>.json 当源；基线不一致应恰好 1 条 WARN
        self._write_card("T-008", "")  # md 本身无基线行
        payload = {"frontmatter": {"spec_baseline": {"path": str(self.spec), "sha256": "c" * 64}}}
        (self.cards / "T-008.json").write_text(json.dumps(payload), encoding="utf-8")
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("T-008", c.warnings[0])
        # 「带基线」计数每卡一次（不因 md+json 各算一次而虚高）
        self.assertIn("1 张带 spec_baseline", buf.getvalue())

    def test_json_only_card_still_evaluated(self):
        # 只有 .json 无 .md：仍正常评估、恰好 1 条 WARN
        payload = {"frontmatter": {"spec_baseline": {"path": str(self.spec), "sha256": "d" * 64}}}
        (self.cards / "T-009.json").write_text(json.dumps(payload), encoding="utf-8")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("T-009", c.warnings[0])


class TestSkips(_Base):

    def test_no_workspaces_dir_skips(self):
        empty_root = self.tmp / "empty" / "ai-system"
        empty_root.mkdir(parents=True)
        c = Checker()
        check_spec_drift(c, root=str(empty_root))
        self.assertTrue(any(item == "spec_drift" for item, _ in c.skips), c.skips)
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)


class TestRegistry(unittest.TestCase):

    def test_registered_in_entries_and_change_profile(self):
        entries = _entries({}, {})
        names = [name for name, _ in entries]
        self.assertIn("spec_drift", names)
        self.assertIn("spec_drift", CHANGE_CHECK_NAMES)

    def test_registry_consistency(self):
        assert_registry_consistent(self)


if __name__ == "__main__":
    unittest.main()
