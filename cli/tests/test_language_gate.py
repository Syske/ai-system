#!/usr/bin/env python3
"""tools/language-gate.py：语言门禁四态、非散文跳过与机器 JSON 输出。"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "language-gate.py"
sys.path.insert(0, str(REPO_ROOT))

PURE_ZH = "# 报告\n\n这是纯中文报告，所有内容均为中文，应该通过语言门禁。\n"
PURE_EN = (
    "This is a pure English report with no Chinese characters at all, "
    "long enough to fail the language gate.\n"
)
MIXED_WARN = (
    "# 实现总结 / Implementation Summary\n\n"
    "这是中文摘要，包含一些说明。\n\n"
    "This is a long English paragraph with enough letters to make the ratio low "
    "but not zero.\n"
)
WORKSPACE_YAML = """workspace:
  name: demo
  locale: zh
  tasks:
    - id: T-001
      status: pending
      owner: null
"""


class LanguageGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def _write(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def _run(self, path, *extra, stdin_text=None):
        cmd = [sys.executable, str(TOOL), str(path), *extra]
        return subprocess.run(
            cmd, capture_output=True, text=True, input=stdin_text
        )

    def _json(self, path, *extra):
        result = self._run(path, "--json", *extra)
        payload = json.loads(result.stdout.strip())
        return result, payload

    def test_pure_chinese_passes(self):
        path = self._write("report.md", PURE_ZH)
        result = self._run(path, "--locale", "zh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("verdict=PASS", result.stdout)

    def test_pure_english_fails(self):
        path = self._write("report.md", PURE_EN)
        result = self._run(path, "--locale", "zh")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("verdict=FAIL", result.stdout)

    def test_bilingual_heading_and_identifiers_warn(self):
        text = MIXED_WARN + "\n工具：tools/language-gate.py --json\n"
        path = self._write("report.md", text)
        result = self._run(path, "--locale", "zh", "--list-suspicious")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("verdict=WARN", result.stdout)
        self.assertIn("[suspicious]", result.stdout)

    def test_yaml_is_skipped_as_non_prose(self):
        path = self._write("workspace.yaml", WORKSPACE_YAML)
        result = self._run(path, "--locale", "zh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("verdict=SKIP", result.stdout)
        self.assertIn("reason=non-prose-file", result.stdout)

    def test_frontmatter_key_value_markdown_is_skipped(self):
        text = "---\nname: demo\nkind: workspace\n---\nkey: value\nother: 1\n"
        path = self._write("machine.md", text)
        result, payload = self._json(path, "--locale", "zh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(payload["verdict"], "SKIP")
        self.assertEqual(payload["reason"], "non-prose-file")

    def test_json_fields_complete(self):
        path = self._write("report.md", PURE_ZH)
        result, payload = self._json(path, "--locale", "zh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            set(payload),
            {"file", "locale", "verdict", "cjk_ratio", "suspicious_count",
             "skipped", "reason"},
        )
        self.assertEqual(payload["file"], str(path))
        self.assertEqual(payload["locale"], "zh")
        self.assertEqual(payload["verdict"], "PASS")
        self.assertIsInstance(payload["cjk_ratio"], float)
        self.assertIsInstance(payload["suspicious_count"], int)
        self.assertFalse(payload["skipped"])
        self.assertEqual(payload["reason"], "")

    def test_non_zh_marks_untested_locale(self):
        path = self._write("report.md", PURE_EN)
        result, payload = self._json(path, "--locale", "en")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(payload["verdict"], "PASS")
        self.assertTrue(payload["untested_locale"])
        self.assertEqual(payload["reason"], "untested-locale")

    def test_json_skip_and_exit_codes(self):
        yaml_path = self._write("workspace.yaml", WORKSPACE_YAML)
        result, payload = self._json(yaml_path, "--locale", "zh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(payload["verdict"], "SKIP")
        self.assertTrue(payload["skipped"])
        self.assertEqual(payload["reason"], "non-prose-file")

        en_path = self._write("reverse.md", PURE_EN)
        warn_path = self._write("mixed.md", MIXED_WARN)
        self.assertEqual(self._run(yaml_path, "--locale", "zh").returncode, 0)
        self.assertEqual(self._run(en_path, "--locale", "zh").returncode, 2)
        self.assertEqual(self._run(warn_path, "--locale", "zh").returncode, 1)


if __name__ == "__main__":
    unittest.main()
