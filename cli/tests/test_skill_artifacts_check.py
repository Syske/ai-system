#!/usr/bin/env python3
"""P116 技能产出声明校验的契约测试。

只测四类**可机械判定**的违规，以及一条"不得误报"的边界（未声明 ≠ 缺陷）：

1. `produces` 非法值；
2. `report` 缺 `artifact_target`；
3. `code` / `none` 误带 `artifact_target`；
4. `report` + `artifacts` 但未引用 `tools/artifacts.py`（目录来源未收口）；
5. 未声明 `produces` 不产生 ERROR（迁移未完成 ≠ 缺陷）。
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

from checks.base import Checker  # noqa: E402
from checks import skill_artifacts as sa  # noqa: E402


def _write(root, rel, frontmatter, body="\n# Skill\n"):
    path = root / "skills" / rel / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\n%s\n---\n%s" % (frontmatter, body), encoding="utf-8")
    return path


def _run(root):
    checker = Checker()
    with mock.patch.object(sa, "ROOT", root), mock.patch.object(sa, "SKILLS_DIR", root / "skills"):
        sa.check_skill_artifacts(checker)
    return checker


class ViolationTests(unittest.TestCase):
    def test_invalid_produces_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "demo", "name: demo\nproduces: sometimes")
            checker = _run(root)
        self.assertEqual(1, len(checker.errors))
        self.assertIn("produces", checker.errors[0])

    def test_report_without_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "demo", "name: demo\nproduces: report")
            checker = _run(root)
        self.assertEqual(1, len(checker.errors))
        self.assertIn("artifact_target", checker.errors[0])

    def test_code_with_target_is_contradiction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "demo", "name: demo\nproduces: code\nartifact_target: artifacts")
            checker = _run(root)
        self.assertEqual(1, len(checker.errors))
        self.assertIn("不应声明 artifact_target", checker.errors[0])

    def test_artifacts_target_requires_wiring(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "demo", "name: demo\nproduces: report\nartifact_target: artifacts")
            checker = _run(root)
        self.assertEqual(1, len(checker.errors))
        self.assertIn("tools/artifacts.py", checker.errors[0])


class AcceptanceTests(unittest.TestCase):
    def test_wired_report_skill_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "demo", "name: demo\nproduces: report\nartifact_target: artifacts",
                   body="\n# Skill\n\npython3 tools/artifacts.py new demo x\n")
            checker = _run(root)
        self.assertEqual([], checker.errors)

    def test_code_and_none_pass_without_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "a", "name: a\nproduces: code")
            _write(root, "b", "name: b\nproduces: none")
            checker = _run(root)
        self.assertEqual([], checker.errors)

    def test_undeclared_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "legacy", "name: legacy\ndescription: 未迁移")
            checker = _run(root)
        self.assertEqual([], checker.errors,
                         "未声明 produces 属迁移未完成，不得计作缺陷")


if __name__ == "__main__":
    unittest.main()
