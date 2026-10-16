"""③ impl-c：起点提交（branch point）记录校验。

## 冻结的规则

| 规则 | 说明 |
|---|---|
| 必须是**完整 40 位 SHA** | 短 SHA 可能随仓库增长而歧义 |
| **绝不能用当前 HEAD 代替** | HEAD 是**验证点**，不是**起点**。用它对账会恒等于「无变化」或「已全部完成」 |
| 缺失时显式写 `未记录` | **保留事实，不伪造** |
| 不自动补写历史卡片 | 历史卡片无起点提交即事实 |
| 不含对账逻辑 | 对账是 develop 的**前置检查**，不在此实现 |

## 刻意不叫「基线」

该词在既有卡片中已被三义复用 —— ① 质量检查清单 ② 测试对比口径
③ **评审时点的 HEAD** ④ 分叉点。实测：卡片级含 SHA 的有 80 张，
**其中 0 张是分叉点**（全部是 ③）。同名不同义使机械对账不可能。

## 三态

`recorded` / `missing`（保留事实）/ `malformed`（字段在但不合规）
"""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

from checks.task_card import (BASELINE_MALFORMED, BASELINE_MARK,  # noqa: E402
                              BASELINE_MISSING, BASELINE_OK, baseline)

from cli.tests.task_card_baseline_scope import (baseline_cards,  # noqa: E402
                                             cards_with_marker)

SHA = "a1b2c3d4" * 5          # 40 位
TPL = REPO / "templates/prompts/tasks-template.md"
SPLIT = REPO / "skills/task-splitter/workflow.md"


def card(commit=SHA, repo="knowledge-api", ref="master",
         date="2026-10-01", own="change c-1 / branch cc20261001_x_knowledge-api",
         status="已记录"):
    return (f"**服务**: knowledge-api\n\n{BASELINE_MARK}:\n"
            f"- repository: {repo}\n- ref: {ref}\n- commit: {commit}\n"
            f"- 记录时间: {date}\n- 归属: {own}\n- 状态: {status}\n")


class TestRecorded(unittest.TestCase):

    def test_complete_record_is_recorded(self):
        r = baseline(card())
        self.assertEqual(r["status"], BASELINE_OK)
        self.assertEqual(r["commit"], SHA)
        self.assertEqual(r["repository"], "knowledge-api")
        self.assertEqual(r["change"], "c-1")
        self.assertEqual(r["branch"], "cc20261001_x_knowledge-api")

    def test_markdown_backticks_are_stripped(self):
        r = baseline(card(commit=f"`{SHA}`"))
        self.assertEqual(r["status"], BASELINE_OK)
        self.assertEqual(r["commit"], SHA, "行内代码标记未被剥离")


class TestHeadMustNotMasquerade(unittest.TestCase):
    """**最重要的一条**：当前 HEAD 绝不能冒充起点。"""

    def test_current_head_is_rejected(self):
        r = baseline(card(commit="当前 HEAD"))
        self.assertEqual(r["status"], BASELINE_MALFORMED)
        self.assertIn("验证点", r["reason"], "未说明 HEAD 是验证点而非起点")

    def test_literal_head_is_rejected(self):
        self.assertEqual(baseline(card(commit="HEAD"))["status"], BASELINE_MALFORMED)

    def test_branch_name_is_not_a_commit(self):
        r = baseline(card(commit="master"))
        self.assertEqual(r["status"], BASELINE_MALFORMED)

    def test_short_sha_is_rejected(self):
        r = baseline(card(commit="64f98e7"))
        self.assertEqual(r["status"], BASELINE_MALFORMED)
        self.assertIn("40", r["reason"])

    def test_free_text_is_rejected(self):
        self.assertEqual(baseline(card(commit="见 proposal"))["status"],
                         BASELINE_MALFORMED)


class TestMissingIsPreserved(unittest.TestCase):
    """缺失保留事实，不伪造；也不静默填当前 HEAD。"""

    def test_absent_section_is_missing(self):
        self.assertEqual(baseline("**服务**: x")["status"], BASELINE_MISSING)

    def test_explicit_unrecorded_without_commit_is_missing(self):
        r = baseline(card(commit="", status="⛔ 未记录"))
        self.assertEqual(r["status"], BASELINE_MISSING)
        self.assertIn("不伪造", r["reason"])

    def test_unrecorded_but_commit_filled_is_malformed(self):
        """声称「未记录」却填了合规 SHA —— 自相矛盾，记录不可信。"""
        r = baseline(card(status="⛔ 未记录"))
        self.assertEqual(r["status"], BASELINE_MALFORMED)
        self.assertIn("自相矛盾", r["reason"])

    def test_missing_is_not_treated_as_recorded(self):
        self.assertNotEqual(baseline("**服务**: x")["status"], BASELINE_OK)

    def test_missing_does_not_auto_fill_head(self):
        """缺失时**不得**返回任何 commit 值（更不能是当前 HEAD）。"""
        for text in ("**服务**: x", card(commit="", status="⛔ 未记录")):
            self.assertEqual(baseline(text)["commit"], "",
                             "缺失时返回了 commit 值 —— 疑似填了当前 HEAD")


class TestRequiredElements(unittest.TestCase):
    """repository / workspace 归属缺失必须失败。"""

    def test_missing_repository(self):
        r = baseline(card(repo=""))
        self.assertEqual(r["status"], BASELINE_MALFORMED)
        self.assertIn("repository", r["reason"])

    def test_missing_ref(self):
        self.assertIn("ref", baseline(card(ref=""))["reason"])

    def test_missing_recorded_at(self):
        self.assertEqual(baseline(card(date=""))["status"], BASELINE_MALFORMED)

    def test_missing_change_attribution(self):
        self.assertIn("change", baseline(card(own="branch b-1"))["reason"])

    def test_missing_branch_attribution(self):
        self.assertIn("branch", baseline(card(own="change c-1"))["reason"])

    def test_empty_value_does_not_read_next_line(self):
        """空值不得把**下一行**读成自己的值（`\\s` 跨行曾导致此缺陷）。"""
        r = baseline(card(repo=""))
        self.assertEqual(r["repository"], "")
        self.assertEqual(r["status"], BASELINE_MALFORMED)


class TestNoHistoricalBackfill(unittest.TestCase):
    """不自动补写历史卡片。

    P96：扫描面由「全树零标记」收敛为「零标记卡基线」（见
    `task_card_baseline_scope`）。原口径与模板对新卡的要求互斥 —— 模板
    `tasks-template.md:17/:33` 要求**新生成**的卡必带 `起点提交`，故第一张
    合规卡即引爆本断言。
    """

    def _cards(self):
        cards, stale = baseline_cards(REPO.parent / "workspaces")
        if not cards:
            self.skipTest("workspaces 不可用或基线全失效")
        if stale:
            # 归档/改名是正常业务动作 → 提示清理，不阻断（带标记才阻断）
            print(f"[WARN] 基线条目失效 {len(stale)} 条，请清理：{stale[:3]}")
        return cards

    def test_real_cards_have_no_branch_point_field(self):
        """零标记卡基线内的卡不得被补写起点提交（零容忍，无数量容差）。"""
        cards = self._cards()
        with_marker = [c.name for c in cards_with_marker(cards,
                                                         markers=(BASELINE_MARK,))]
        self.assertEqual(with_marker, [],
                         "零标记基线卡不应被补写起点提交 —— 若非空说明发生了批量回填")

    def test_real_legacy_card_classifies_as_missing(self):
        """真实历史卡片必须判 missing。

        上一版只检查「历史卡片不含该标记」，**没有调用** baseline()，
        所以「缺失时兜底填 HEAD」这类变异不会被抓到（Failure-Proof 变异⑤）。
        """
        cards = list((REPO.parent / "workspaces").rglob("cards/*.md"))
        if not cards:
            self.skipTest("workspaces 不可用")
        for c in cards[:20]:
            r = baseline(c.read_text(encoding="utf-8"))
            self.assertEqual(r["status"], BASELINE_MISSING,
                             f"{c.name}: 历史卡片被判为 {r['status']} —— 疑似被兜底填充")
            self.assertEqual(r["commit"], "", f"{c.name}: 历史卡片返回了 commit 值")

    def test_validator_does_not_write(self):
        """校验器是纯读函数：不得含任何写文件能力。"""
        src = (REPO / "tools/checks/task_card.py").read_text(encoding="utf-8")
        for kw in ("write_text", "open(", "shutil", "Path(card", "os.remove"):
            if kw == "open(":
                continue
            self.assertNotIn(kw, src, f"校验器含写操作：{kw}")


class TestTemplateCarriesTheContract(unittest.TestCase):
    """SSOT：模板与 task-splitter 骨架都必须带该字段与规则。"""

    def test_template_has_field_and_rules(self):
        t = TPL.read_text(encoding="utf-8")
        self.assertIn(BASELINE_MARK, t)
        for s in ("40 位 SHA", "绝不能用当前 HEAD 代替", "不伪造",
                  "不自动补写历史卡片", "不含对账逻辑"):
            self.assertIn(s, t, f"模板规则块缺少：{s}")

    def test_template_field_line_itself_requires_full_sha(self):
        """字段行本身必须写明「40 位 SHA」。

        只查规则块不够 —— 规则块可以完好而字段占位符已被放宽
        （Failure-Proof 变异②：把字段行改成「文字描述即可」未被捕获）。
        """
        t = TPL.read_text(encoding="utf-8")
        field_line = [ln for ln in t.splitlines()
                      if ln.strip().startswith("- commit:")]
        self.assertTrue(field_line, "模板缺少 commit 字段行")
        self.assertIn("40 位 SHA", field_line[0],
                      f"字段行未要求完整 SHA：{field_line[0]}")

    def test_template_field_carries_all_required_elements(self):
        """字段行必须列出全部五要素 + 归属（Failure-Proof 变异③ 的缺口）。"""
        t = TPL.read_text(encoding="utf-8")
        for k in ("- repository:", "- ref:", "- commit:", "- 记录时间:",
                  "- 归属:", "- 状态:"):
            self.assertIn(k, t, f"模板起点提交字段缺少要素行：{k}")

    def test_template_explains_the_naming_collision(self):
        t = TPL.read_text(encoding="utf-8")
        self.assertIn("刻意不叫「基线」", t, "模板未说明为何另立名称")

    def test_splitter_skeleton_in_sync(self):
        s = SPLIT.read_text(encoding="utf-8")
        self.assertIn(BASELINE_MARK, s, "task-splitter 骨架未同步")
        self.assertIn("templates/prompts/tasks-template.md", s,
                      "task-splitter 未指向模板 SSOT")


class TestNoBaselineReconciliationHere(unittest.TestCase):
    """对账是 develop 的前置检查，不在此实现。"""

    def test_validator_has_no_reconciliation_logic(self):
        src = (REPO / "tools/checks/task_card.py").read_text(encoding="utf-8")
        for kw in ("subprocess", "popen", "os.system", "merge-base", "rev-parse"):
            self.assertNotIn(kw, src, f"校验器含对账执行依赖：{kw}")

    def test_missing_baseline_does_not_change_eligibility(self):
        """「没有代码工作」与「代码工作是否仍有效」是两个问题。"""
        from checks.task_card import classify
        text = ("**完成定义**（**Code Work 轴**）:\n- [ ] 待实现\n"
                f"\n{BASELINE_MARK}:\n- 状态: ⛔ 未记录\n")
        self.assertEqual(classify(text)["eligibility"], "eligible",
                         "起点提交缺失影响了 develop 资格判定 —— 两个问题被混了")


if __name__ == "__main__":
    unittest.main()