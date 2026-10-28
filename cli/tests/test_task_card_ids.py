#!/usr/bin/env python3
"""P109 S4：任务项 ID 契约检查（ids 旁路）行为验证。

覆盖：
  - SPEC v0.13 §8 合法/非法示例表（L1 语法 / L2 完整标注 / L3 卡状态）
  - 卡片状态机五态 + 评审三/四混合卡三例（存在合法 ID 永不降级 suspect）
  - V4 契约：历史卡零告警、负例诊断准确（原因 ↔ 缺陷行对应）、WARN-only
    （源码无写操作 / 无子进程、CLI 退出码恒 0）
  - 真实语料可判定性（每卡恰一状态；unnumbered 零告警）

Run:
    python -m unittest cli.tests.test_task_card_ids
"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

from checks.task_card import ids_check, ITEM_STATES  # noqa: E402

TC_SRC = (REPO / "tools" / "checks" / "task_card.py").read_text(encoding="utf-8")


def card(*lines):
    return "\n".join(lines) + "\n"


CONFORMING = card(
    "**完成定义**（**Code Work 轴**）:",
    "- [x] 新增配置类 (C-01) [implementation]",
    "- [ ] 执行配置校验测试 (C-02) [verification]",
    "**外部动作**（**External Work 轴**）:",
    "- [ ] Apollo 登记 (C-03) [external-action]")


class TestSpec8Table(unittest.TestCase):
    """SPEC v0.13 §8 合法/非法示例表 → ids_check 判定。"""

    def test_conforming_card(self):
        r = ids_check(CONFORMING)
        self.assertEqual(r["state"], "conforming")
        self.assertEqual(r["warnings"], [])

    def test_no_items_card(self):
        r = ids_check(card("# T-001: 无任务项卡", "说明性文字，无 checkbox"))
        self.assertEqual(r["state"], "no-items")
        self.assertEqual(r["warnings"], [])

    def test_unnumbered_history_card_zero_warnings(self):
        """V4：历史未编号卡零告警。"""
        r = ids_check(card("- [ ] 普通未编号任务", "- [x] 已完成未编号任务"))
        self.assertEqual(r["state"], "unnumbered")
        self.assertEqual(r["warnings"], [])

    def test_suspect_single_digit(self):
        r = ids_check(card("- [x] 描述 (C-1) [implementation]"))
        self.assertEqual(r["state"], "suspect-malformed")
        self.assertTrue(any("L1 语法非法" in w for w in r["warnings"]))

    def test_suspect_leading_zero_three_digits(self):
        r = ids_check(card("- [x] 描述 (C-001) [implementation]"))
        self.assertEqual(r["state"], "suspect-malformed")

    def test_suspect_lowercase_and_fullwidth(self):
        r = ids_check(card("- [x] 描述 （c-01） [verification]"))
        self.assertEqual(r["state"], "suspect-malformed")

    def test_c100_and_beyond_are_legal(self):
        r = ids_check(card(
            "- [ ] 一百项 (C-100) [implementation]",
            "- [ ] 十万项 (C-123456) [verification]"))
        self.assertEqual(r["state"], "conforming")

    def test_c0100_illegal(self):
        r = ids_check(card("- [x] 描述 (C-0100) [implementation]"))
        self.assertEqual(r["state"], "suspect-malformed")

    def test_mixed_legal_and_suspect_is_nonconforming(self):
        """评审四混合例：存在合法 ID 永不降级 suspect-malformed。"""
        r = ids_check(card(
            "- [ ] 完成接口实现 (C-01) [implementation]",
            "- [ ] 完成接口验证 (C-001) [verification]"))
        self.assertEqual(r["state"], "nonconforming")
        self.assertTrue(any("ID 语法非法" in d["reason"] for d in r["defects"]))

    def test_duplicate_id_is_nonconforming(self):
        r = ids_check(card(
            "- [x] A (C-01) [implementation]",
            "- [x] B (C-01) [verification]"))
        self.assertEqual(r["state"], "nonconforming")
        self.assertTrue(any("ID 重复" in d["reason"] for d in r["defects"]))

    def test_missing_type_is_nonconforming(self):
        r = ids_check(card("- [x] 新增配置类 (C-01)"))
        self.assertEqual(r["state"], "nonconforming")
        self.assertTrue(any("缺类型" in d["reason"] for d in r["defects"]))

    def test_missing_id_is_nonconforming_when_enabled(self):
        r = ids_check(card(
            "- [x] 有 ID 项 (C-01) [implementation]",
            "- [x] 无 ID 项"))
        self.assertEqual(r["state"], "nonconforming")
        self.assertTrue(any("缺 ID 标注" in d["reason"] for d in r["defects"]))

    def test_legacy_uppercase_x_in_enabled_card(self):
        r = ids_check(card(
            "- [x] 有 ID 项 (C-01) [implementation]",
            "- [X] 历史变体行 (C-02) [verification]"))
        self.assertEqual(r["state"], "nonconforming")
        self.assertTrue(any("[X]" in d["reason"] for d in r["defects"]))

    def test_defect_line_numbers_correspond(self):
        """诊断原因与缺陷行准确对应（V4：原因 ↔ 缺陷行）。

        混合卡（合法 C-01 + 畸形 C-9）按 SPEC v0.13 §A.5 判 nonconforming
        ——存在合法 ID 永不降级 suspect（评审四混合例，22/22 验证同款）。
        """
        r = ids_check(card(
            "- [ ] 好行 (C-01) [implementation]",
            "- [x] 坏行 (C-9) [implementation]"))
        self.assertEqual(r["state"], "nonconforming")
        self.assertTrue(any("ID 语法非法" in d["reason"] for d in r["defects"]))
        self.assertTrue(all(w.startswith("2:") for w in r["warnings"]),
                        "缺陷行号应指向第 2 行：%s" % r["warnings"])


class TestWarnOnlyContract(unittest.TestCase):
    """V4：检查器 WARN-only——诊断与硬门禁分离。"""

    def test_source_has_no_write_or_exec_capability(self):
        """纯读：无写文件、无子进程、无清理操作（沿家族测试同款扫描）。"""
        for kw in ("write_text", "shutil", "os.remove", "subprocess",
                   "popen", "os.system", "merge-base", "rev-parse"):
            self.assertNotIn(kw, TC_SRC, "ids 检查含禁用能力：%s" % kw)

    def test_negatives_only_produce_warnings_not_exit_semantics(self):
        """负例只产生 warnings 数据；退出语义仅存在于 __main__ 守卫。"""
        r = ids_check(card("- [x] A (C-01) [implementation]", "- [x] A (C-01) [implementation]"))
        self.assertEqual(r["state"], "nonconforming")
        self.assertTrue(r["warnings"])
        self.assertEqual(TC_SRC.count("SystemExit"), 1,
                         "退出语义应仅在 __main__ 守卫出现一次")
        self.assertIn('if __name__ == "__main__":\n    raise SystemExit(main())', TC_SRC)


class TestCli(unittest.TestCase):
    """`--check-ids` CLI：退出码恒 0、汇总行与 WARN 行分离。"""

    @staticmethod
    def _run():
        return subprocess.run(
            [sys.executable, str(REPO / "tools" / "checks" / "task_card.py"),
             "--check-ids"],
            capture_output=True, text=True)

    def test_exit_code_is_always_zero(self):
        """WARN-only：真实语料（含历史卡）上退出码恒 0。"""
        p = self._run()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_summary_line_present_and_greppable(self):
        p = self._run()
        self.assertIn("汇总：在册卡", p.stdout)
        self.assertIn("历史未编号卡", p.stdout)
        self.assertIn("（不启用项级寻址）", p.stdout)

    def test_warn_lines_are_prefixed(self):
        p = self._run()
        for ln in p.stdout.splitlines():
            if ln.startswith("WARN "):
                self.assertIn(" | ", ln)
                break


class TestRealCorpus(unittest.TestCase):
    """真实语料可判定性：每卡恰一状态；unnumbered 零告警。"""

    def test_every_real_card_classifies_exactly_one_state(self):
        ws = REPO.parent / "workspaces"
        cards = sorted(ws.glob("*/openspec/changes/*/tasks/cards/*.md"))
        if not cards:
            self.skipTest("workspaces 不可用")
        counts = {s: 0 for s in ITEM_STATES}
        for p in cards:
            r = ids_check(p.read_text(encoding="utf-8", errors="replace"))
            self.assertIn(r["state"], ITEM_STATES,
                          "%s 落入未知状态" % p.name)
            counts[r["state"]] += 1
            if r["state"] == "unnumbered":
                self.assertEqual(r["warnings"], [],
                                 "%s：unnumbered 卡不得产生告警" % p.name)
        self.assertEqual(sum(counts.values()), len(cards))
        print("[INFO] 真实语料状态分布：%s" % counts)


if __name__ == "__main__":
    unittest.main()
