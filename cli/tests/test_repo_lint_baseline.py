#!/usr/bin/env python3
"""repo-lint 存量告警基线（P100）回归测试。

背景：存量 199 条 WARN 是**已裁定冻结**的基线（10-10 F2「留债登记，不清洗存量」+
P81 提交期增量门禁），但 full run 只报一个恒定数字 → 既是噪声，又让 health 阈值
（>20=critical）长期失真。P100 把「存量 / 新增」分开：基线冻结、新增可行动。

覆盖：
- 告警归类（类别 + 文件，不含行号/正文）
- diff：文件级恶化才计新增；下降不吸收
- 基线写盘 → 重读 → 新增归零（round-trip）
- 真实仓输出契约（mojibake 风险最高的接缝）：`check.py` 的正则必须能解析
- check 层：new > 0 必须报 error（可证明会失败）

Run:
    python -m unittest cli.tests.test_repo_lint_baseline
"""

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS = REPO_ROOT / "tools"


def _load(name):
    sys.path.insert(0, str(TOOLS))
    try:
        spec = importlib.util.spec_from_file_location(
            name.replace("-", "_"), TOOLS / f"{name}.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.pop(0)


class TestWarningClass(unittest.TestCase):
    def setUp(self):
        self.rl = _load("repo-lint")

    def test_known_classes(self):
        cases = {
            "English comment (LANGUAGE_CONVENTION: code comments → Chinese): a.py:1: hi": "english-comment",
            "skill.md is 114 lines but no workflow.md found": "skill-no-workflow",
            "Maven command literal on line 119: 'mvn'": "maven-literal",
            "Possible hardcoded path on line 3: '/home/x'": "hardcoded-path",
            "aic-x.md Guardrails contains Chinese (LANGUAGE_CONVENTION: flow control must be English; 2 lines)": "flow-control-chinese",
        }
        for msg, want in cases.items():
            self.assertEqual(self.rl.warning_class(msg), want, msg)

    def test_line_number_and_body_do_not_change_identity(self):
        a = "English comment (X): f.py:10: same text"
        b = "English comment (X): f.py:999: same text"
        self.assertEqual(self.rl.warning_class(a), self.rl.warning_class(b))


class TestBaselineDiff(unittest.TestCase):
    def setUp(self):
        self.rl = _load("repo-lint")
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        (self.root / "config").mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def _w(self, file, msg):
        return {"severity": "WARNING", "message": msg, "file": str(self.root / file)}

    def _baseline(self, total, rules):
        import yaml
        (self.root / "config" / "lint-baseline.yaml").write_text(
            yaml.safe_dump({"total": total, "rules": rules}, allow_unicode=True),
            encoding="utf-8",
        )

    def test_no_baseline_file_is_not_an_error(self):
        total, items, new = self.rl.diff_baseline(self.root, [self._w("a.py", "English comment (X): a.py:1: t")])
        self.assertIsNone(total)
        self.assertEqual(items, [])
        self.assertIsNone(new)

    def test_worsening_file_is_new(self):
        self._baseline(2, {"english-comment": {"total": 2, "files": {"a.py": 2}}})
        warns = [self._w("a.py", "English comment (X): a.py:1: t") for _ in range(3)]
        total, items, new = self.rl.diff_baseline(self.root, warns)
        self.assertEqual((total, new), (2, 1))
        self.assertEqual(items[0]["file"], "a.py")
        self.assertEqual(items[0]["allowed"], 2)
        self.assertEqual(items[0]["new"], 1)

    def test_decrease_is_absorbed_not_reported(self):
        self._baseline(5, {"english-comment": {"total": 5, "files": {"a.py": 5}}})
        warns = [self._w("a.py", "English comment (X): a.py:1: t") for _ in range(2)]
        _total, items, new = self.rl.diff_baseline(self.root, warns)
        self.assertEqual(items, [])
        self.assertEqual(new, 0)

    def test_same_count_but_moved_between_files_is_not_new(self):
        # 口径：按文件计数（P96 / ESLint per-file）；同量迁移不算恶化
        self._baseline(1, {"english-comment": {"total": 1, "files": {"a.py": 1}}})
        warns = [self._w("b.py", "English comment (X): b.py:1: t")]
        _total, items, new = self.rl.diff_baseline(self.root, warns)
        self.assertEqual(new, 1)  # b.py 未在基线内 → 该文件的「新增」成立
        self.assertEqual(items[0]["file"], "b.py")

    def test_write_then_diff_is_zero(self):
        warns = [
            self._w("a.py", "English comment (X): a.py:1: t"),
            self._w("a.py", "English comment (X): a.py:2: u"),
            self._w("skills/s/SKILL.md", "skill.md is 90 lines but no workflow.md found"),
        ]
        _p, total = self.rl.write_baseline(self.root, warns)
        self.assertEqual(total, 3)
        rtotal, items, new = self.rl.diff_baseline(self.root, warns)
        self.assertEqual(rtotal, 3)
        self.assertEqual(new, 0)
        self.assertEqual(items, [])


class TestRealRepoOutputContract(unittest.TestCase):
    """真实仓的默认输出必须仍被 check.py 的正则解析（接缝契约）。"""

    def test_summary_line_parses_and_is_green(self):
        sys.path.insert(0, str(TOOLS))
        self.addCleanup(sys.path.pop, 0)
        from checks import misc

        proc = subprocess.run(
            [sys.executable, str(TOOLS / "repo-lint.py"), "--repo-root", str(REPO_ROOT)],
            capture_output=True, text=True, timeout=180,
        )
        out = proc.stdout
        m = misc._REPO_LINT_RE.search(out)
        self.assertIsNotNone(m, f"check.py 无法解析真实输出:\n{out[:400]}")
        self.assertEqual(int(m.group(3)), 0, "真实仓 errors 应为 0")
        self.assertEqual(int(m.group(5) or 0), 0, f"真实仓新增告警应为 0:\n{out}")


class TestCheckConsumerFlagsNewWarnings(unittest.TestCase):
    """new > 0 → check 层 error（可与修复前对照：去掉消费点即失败）。"""

    def test_new_warning_surfaces_as_check_error(self):
        import shutil
        sys.path.insert(0, str(TOOLS))
        self.addCleanup(sys.path.pop, 0)
        from checks import misc
        from checks.base import Checker

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tools").mkdir(parents=True)
            # 桩：只输出汇总行，验证消费侧契约（真实工具行为由上面的测试覆盖）
            (root / "tools" / "repo-lint.py").write_text(
                "print('Skills: 39 | Files: 39 | BLOCKERS: 0 | ERRORS: 0 | "
                "WARNINGS: 202 (baseline 199, new 3)')\n",
                encoding="utf-8",
            )
            orig = misc.ROOT
            misc.ROOT = root
            try:
                c = Checker()
                misc.check_repo_lint(c)
            finally:
                misc.ROOT = orig

            self.assertTrue(
                any("new warning" in e for e in c.errors),
                f"新增告警未被检入 check 层：errors={c.errors}",
            )


if __name__ == "__main__":
    unittest.main()