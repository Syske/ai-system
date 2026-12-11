#!/usr/bin/env python3
"""t98：tools/text_metrics.py 的单元测试（CJK 度量与非散文判定的单一实现）。"""

import pathlib
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import text_metrics as tm  # noqa: E402


class TestStripCodeBlocks(unittest.TestCase):

    def test_removes_fenced_and_inline_code(self):
        text = "前言 `inline` 中间\n```python\nprint('x')\n```\n结尾中文"
        out = tm.strip_code_blocks(text)
        self.assertNotIn("inline", out)
        self.assertNotIn("print", out)
        self.assertIn("前言", out)
        self.assertIn("结尾中文", out)


class TestCjkRatio(unittest.TestCase):

    def test_pure_chinese_high(self):
        self.assertGreater(tm.cjk_ratio("这是一个纯中文句子，没有英文。"), 0.9)

    def test_pure_english_zero(self):
        self.assertEqual(0.0, tm.cjk_ratio("This is pure English with no CJK."))

    def test_empty_is_one(self):
        self.assertEqual(1.0, tm.cjk_ratio(""))

    def test_bilingual_heading_excluded(self):
        # 双语标题行不计分；正文纯中文 → 比例仍应很高
        text = "## 实现总结 / Implementation Summary\n\n这是纯中文正文。\n"
        ratio = tm.cjk_ratio(text)
        self.assertGreater(ratio, 0.9)

    def test_cjk_ascii_counts_consistent(self):
        text = "中文 abc 中文"
        cjk, letters = tm.cjk_ascii_counts(text)
        self.assertEqual(cjk, 4)
        self.assertEqual(letters, 3)
        self.assertAlmostEqual(tm.cjk_ratio(text), cjk / (cjk + letters), places=6)


class TestClassify(unittest.TestCase):

    def test_thresholds(self):
        self.assertEqual("PASS", tm.classify(0.20))
        self.assertEqual("WARN", tm.classify(0.15))
        self.assertEqual("WARN", tm.classify(0.10))  # 不低于 fail_th → WARN
        self.assertEqual("FAIL", tm.classify(0.099))
        self.assertEqual("FAIL", tm.classify(0.0))

    def test_custom_thresholds(self):
        self.assertEqual("PASS", tm.classify(0.5, pass_th=0.4, fail_th=0.3))
        self.assertEqual("WARN", tm.classify(0.35, pass_th=0.4, fail_th=0.3))
        self.assertEqual("FAIL", tm.classify(0.2, pass_th=0.4, fail_th=0.3))


class TestNonProsePath(unittest.TestCase):

    def test_machine_extensions(self):
        for p in ("a.py", "b.yaml", "c.json", "d.java", "e.sh"):
            self.assertTrue(tm.is_non_prose_path(p), p)

    def test_prose_extensions(self):
        for p in ("a.md", "b.markdown"):
            self.assertFalse(tm.is_non_prose_path(p), p)

    def test_unknown_and_none(self):
        self.assertTrue(tm.is_non_prose_path("x.txt"))
        self.assertFalse(tm.is_non_prose_path(None))


class TestNonProseText(unittest.TestCase):

    def test_key_value_dominated_is_machine(self):
        text = "name: demo\nlocale: zh\nowner: null\n"
        self.assertTrue(tm.is_non_prose_text(text))

    def test_prose_paragraph_is_not_machine(self):
        text = "这是一段自然语言散文，讲的是很普通的事情，不是键值对。\n"
        self.assertFalse(tm.is_non_prose_text(text))

    def test_empty_is_machine(self):
        self.assertTrue(tm.is_non_prose_text("   \n\n"))

    def test_frontmatter_plus_kv(self):
        text = "---\na: 1\nb: 2\n---\nx: 1\ny: 2\n"
        self.assertTrue(tm.is_non_prose_text(text))

    def test_skip_reason_combines(self):
        self.assertEqual("non-prose-file", tm.skip_reason("a: 1", "x.yaml"))
        self.assertIsNone(tm.skip_reason("纯中文散文一句话。", "r.md"))


if __name__ == "__main__":
    unittest.main()
