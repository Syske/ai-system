#!/usr/bin/env python3
"""t46：`aic-invoke --capability skill-artifact` 的产物内容判定。

运行时产物校验（`cli/services/artifacts.py`）只判「有没有文件且大小非零」；
本测试钉住入口层新增的两条更严格语义：

- 空文件 / 纯空白文件 → 不满足（`artifact-empty`）；
- 指定必需小节缺失 → 不满足（`artifact-missing-section`）；
- 读失败 → undetermined（`artifact-unreadable`），绝不 completed。
"""

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "aic_invoke", REPO_ROOT / "tools" / "aic-invoke.py")
ai = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ai)


class SkillArtifactContentTests(unittest.TestCase):
    def _run(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = ai.main(["--capability", "skill-artifact", "--skill", "review"] + list(argv))
        return code, json.loads(buf.getvalue())

    def test_empty_file_is_not_satisfied(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review-report.md"
            path.write_text("", encoding="utf-8")
            code, out = self._run("--path", str(path))
        self.assertEqual(code, 1)
        self.assertEqual(out["status"], "not-satisfied")
        self.assertEqual(out["classification"], "no-artifact-produced")

    def test_whitespace_only_file_is_artifact_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review-report.md"
            path.write_text("   \n\t\n", encoding="utf-8")
            code, out = self._run("--path", str(path))
        self.assertEqual(code, 1)
        self.assertEqual(out["status"], "not-satisfied")
        self.assertEqual(out["classification"], "no-artifact-produced")
        self.assertEqual(out["diagnostics"].get("evidence"), "artifact-empty")

    def test_missing_required_section_is_not_satisfied(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review-report.md"
            path.write_text("# Report\n\n## Notes\n", encoding="utf-8")
            code, out = self._run(
                "--path", str(path), "--requires-section", "## Review Result")
        self.assertEqual(code, 1)
        self.assertEqual(out["status"], "not-satisfied")
        self.assertEqual(out["classification"], "no-required-section")
        self.assertEqual(out["diagnostics"].get("evidence"), "artifact-missing-section")
        self.assertEqual(out["diagnostics"].get("heading"), "## Review Result")

    def test_present_required_section_is_completed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review-report.md"
            path.write_text("# Report\n\n## Review Result\nAPPROVED\n", encoding="utf-8")
            code, out = self._run(
                "--path", str(path), "--requires-section", "## Review Result")
        self.assertEqual(code, 0)
        self.assertEqual(out["status"], "completed")
        self.assertEqual(out["classification"], "artifact-found")

    def test_unreadable_file_is_undetermined_never_completed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review-report.md"
            path.write_text("# Report\n\n## Review Result\n", encoding="utf-8")
            with mock.patch.object(ai, "_artifact_text",
                                   return_value=(None, OSError("simulated"))):
                code, out = self._run("--path", str(path))
        self.assertEqual(code, 1)
        self.assertEqual(out["status"], "undetermined")
        self.assertEqual(out["classification"], "artifact-unreadable")
        self.assertEqual(out["diagnostics"].get("evidence"), "artifact-unreadable")


if __name__ == "__main__":
    unittest.main()
