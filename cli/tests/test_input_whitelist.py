#!/usr/bin/env python3
"""t68 / P2-1：input_whitelist 检查的语义分层测试。

覆盖：
  * 注册：input_whitelist 进入 _entries() 与 CHANGE_CHECK_NAMES；
  * review / verify 两份 runtime 都含白名单段 → 0 error；
  * review 缺段、verify 缺段 → ERROR；
  * 标题被替换 / 必备短语被删 → ERROR；
  * 段落被移动到 Phase 2 之后 → ERROR（失位）；
  * 文件缺失 → ERROR。
用例全部用临时目录构造最小 runtime 文本，不依赖真实仓库内容被改动。
"""

import pathlib
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks import CHANGE_CHECK_NAMES, _entries  # noqa: E402
from checks.base import Checker  # noqa: E402
from checks.input_whitelist import (  # noqa: E402
    HEADING,
    check_input_whitelist,
)

# 一份完整、合格的白名单段正文
_GOOD_SECTION = f"""{HEADING}

Only evidence external to the executor is admissible:

- the artifacts under verification (Specification, Design, Contract, reports);
- the implementation diff and the reviewed commit SHA;
- test / command output produced by a **separate process**.

Excluded — never admissible as evidence:

- the executor's own narrative and session memory (**executor self-report**);
- "I ran it and it passed" claims with no command output.

**executor self-report is not evidence.** When only self-report or session
memory exists, the conclusion is `UNDETERMINED`, never `PASS`.
"""

_PHASE1 = "# Phase 1 — Preparation\n\nCollect:\n\n- x\n\n"
_PHASE2 = "\n# Phase 2 — Next\n\nVerify:\n\n- y\n"


def _runtime(section=_GOOD_SECTION, phase=1, extra_after=""):
    """构造最小 runtime：默认把白名单段放在 Phase 1 内。"""
    if phase == 1:
        return _PHASE1 + section + "\nGenerate:\n\nPlan\n" + _PHASE2 + extra_after
    # phase == 2：把段放到 Phase 2 之后，模拟「段落被移出 Phase 1」
    return _PHASE1 + "Generate:\n\nPlan\n" + _PHASE2 + "\n" + section + extra_after


class _Fixture(unittest.TestCase):

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self._td.name)
        self._write("runtime-review.md", _runtime())
        self._write("runtime-verify.md", _runtime())

    def tearDown(self):
        self._td.cleanup()

    def _write(self, name, text):
        (self.dir / name).write_text(text, encoding="utf-8")

    def _check(self):
        c = Checker()
        check_input_whitelist(c, runtime_dir=self.dir)
        return c


class TestBothPresent(_Fixture):

    def test_both_complete_is_clean(self):
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)


class TestMissingSection(_Fixture):

    def test_review_missing_section_errors(self):
        self._write("runtime-review.md", _runtime(section=""))
        c = self._check()
        self.assertTrue(c.errors)
        self.assertTrue(any("runtime-review.md" in e and "缺少白名单段" in e
                            for e in c.errors), c.errors)

    def test_verify_missing_section_errors(self):
        self._write("runtime-verify.md", _runtime(section=""))
        c = self._check()
        self.assertTrue(any("runtime-verify.md" in e and "缺少白名单段" in e
                            for e in c.errors), c.errors)

    def test_missing_file_errors(self):
        (self.dir / "runtime-verify.md").unlink()
        c = self._check()
        self.assertTrue(any("runtime-verify.md" in e and "缺失" in e
                            for e in c.errors), c.errors)


class TestWording(_Fixture):

    def test_heading_replaced_errors(self):
        bad = _GOOD_SECTION.replace(HEADING, "### Evidence Rules")
        self._write("runtime-verify.md", _runtime(section=bad))
        c = self._check()
        self.assertTrue(any("runtime-verify.md" in e and "缺少白名单段" in e
                            for e in c.errors), c.errors)

    def test_phrase_removed_errors(self):
        # 删掉必备短语 `executor self-report`，其余保留
        bad = _GOOD_SECTION.replace("executor self-report", "worker statement")
        self._write("runtime-review.md", _runtime(section=bad))
        c = self._check()
        self.assertTrue(any("runtime-review.md" in e and "必备语义短语" in e
                            and "executor self-report" in e for e in c.errors),
                        c.errors)


class TestPlacement(_Fixture):

    def test_section_outside_phase1_errors(self):
        self._write("runtime-verify.md", _runtime(phase=2))
        c = self._check()
        self.assertTrue(any("runtime-verify.md" in e and "不在 Phase 1 内" in e
                            for e in c.errors), c.errors)


class TestRegistry(unittest.TestCase):

    def test_registered_in_entries_and_change_profile(self):
        names = [name for name, _ in _entries({}, {})]
        self.assertIn("input_whitelist", names)
        self.assertIn("input_whitelist", CHANGE_CHECK_NAMES)


if __name__ == "__main__":
    unittest.main()
