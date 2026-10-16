"""③ impl-b：Task Card develop 资格判定的契约测试。

## 判定模型

> **Develop eligible = 存在未完成的 Code Work**（不是「有未勾选项」）。

| Code Work | External Work | Develop |
|---|---|---|
| 未完成 | 无 | `eligible` |
| 未完成 | 未完成 | `eligible` |
| **已完成** | **未完成** | `not_eligible` |
| 已完成 | 已完成 | `not_eligible` |
| （历史卡片：无轴标记） | — | `undetermined` |

## 守住的四条边界

1. **不识别关键词** —— 不解析 Apollo/Nacos/上线/联调等词
2. **不重新解析自然语言** —— 轴由结构化标记识别，不理解 `完成定义` 三字的语义
3. **不修改历史 Task Card** —— 无轴标记 → `undetermined`，不自动补结构
4. **不做 baseline 对账** —— 「有没有代码工作」与「是否仍有效」是两个问题
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO))

from checks.task_card import (CODE_WORK_MARK, ELIGIBLE, EXTERNAL_MARK,  # noqa: E402
                              NOT_ELIGIBLE, UNDETERMINED, classify)

from cli.tests.task_card_baseline_scope import baseline_cards  # noqa: E402

DONE = "  - [x] 已完成项\n"
PEND = "  - [ ] 未完成项\n"
NONE = "  无\n"


def card(code_body, ext_body=None):
    s = f"**服务**: demo\n\n{CODE_WORK_MARK}:\n{code_body}\n"
    if ext_body is not None:
        s += f"\n{EXTERNAL_MARK}:\n{ext_body}\n"
    return s + "\n**验收标准**:\n- Given a When b Then c\n"


class TestFourQuadrants(unittest.TestCase):
    """四种 Code/External 组合。"""

    def test_pending_code_no_external_is_eligible(self):
        r = classify(card(PEND, NONE))
        self.assertEqual(r["eligibility"], ELIGIBLE)
        self.assertEqual(r["code_work"]["pending"], 1)
        self.assertEqual(r["external_work"]["pending"], 0)

    def test_pending_code_and_pending_external_is_eligible(self):
        r = classify(card(PEND, PEND))
        self.assertEqual(r["eligibility"], ELIGIBLE)
        self.assertEqual(r["code_work"]["pending"], 1)
        self.assertEqual(r["external_work"]["pending"], 1,
                         "前置失效：External 未完成项未被识别")

    def test_done_code_with_pending_external_is_not_eligible(self):
        """**核心用例**：代码全完成、仅剩外部动作 -> 不得送进 develop。"""
        r = classify(card(DONE, PEND))
        self.assertEqual(r["eligibility"], NOT_ELIGIBLE,
                         "仅剩外部动作时判成 eligible —— 78/80 误判未被消除")
        self.assertEqual(r["code_work"]["pending"], 0)
        self.assertEqual(r["external_work"]["pending"], 1)

    def test_all_done_is_not_eligible(self):
        self.assertEqual(classify(card(DONE, DONE))["eligibility"], NOT_ELIGIBLE)


class TestSectionBoundaryIsLoadBearing(unittest.TestCase):
    """section 边界错了，External 的未完成项会泄漏进 Code Work。"""

    def test_external_items_do_not_leak_into_code_work(self):
        r = classify(card(DONE, PEND * 3))
        self.assertEqual(r["code_work"]["pending"], 0,
                         "External 的未完成项泄漏进了 Code Work —— 边界失效")
        self.assertEqual(r["external_work"]["pending"], 3)
        self.assertEqual(r["eligibility"], NOT_ELIGIBLE)

    def test_items_after_acceptance_criteria_are_not_counted(self):
        text = card(DONE) + "\n## 其它\n- [ ] 不属于任何轴的项\n"
        r = classify(text)
        self.assertEqual(r["code_work"]["pending"], 0)
        self.assertEqual(r["eligibility"], NOT_ELIGIBLE)

    def test_missing_code_section_is_undetermined_not_eligible(self):
        """删除 Code Work section 必须**不判 eligible**，也不静默判 not_eligible。"""
        text = f"{EXTERNAL_MARK}:\n{PEND}\n**验收标准**:\n- x\n"
        r = classify(text)
        self.assertEqual(r["eligibility"], UNDETERMINED)
        self.assertFalse(r["code_work"]["present"])


class TestThirdStateForLegacyCards(unittest.TestCase):
    """边界 3：不修改历史卡片，显式第三态。"""

    LEGACY = ("**服务**: demo\n\n**完成定义**:\n- [ ] 某某待办\n"
              "- [ ] 配置项已在 Apollo 登记\n\n**验收标准**:\n- x\n")

    def test_legacy_card_is_undetermined(self):
        r = classify(self.LEGACY)
        self.assertEqual(r["eligibility"], UNDETERMINED)
        self.assertIn("历史卡片", r["reason"])

    def test_legacy_pending_does_not_grant_eligibility(self):
        """历史卡片有未勾选项 **不等于** eligible —— 那正是 78/80 的误判。"""
        self.assertNotEqual(classify(self.LEGACY)["eligibility"], ELIGIBLE)

    def test_undetermined_is_neither_eligible_nor_not(self):
        r = classify(self.LEGACY)
        self.assertNotIn(r["eligibility"], (ELIGIBLE, NOT_ELIGIBLE))


class TestNoKeywordJudgement(unittest.TestCase):
    """边界 1：判定**只**依赖 section 边界，不含关键词列表。"""

    def test_unknown_external_text_stays_external(self):
        """一个完全未知的外部动作文本，不得因为「看起来像代码」而变成 eligible。"""
        weird = "  - [ ] 把那个东西弄一下\n"
        r = classify(card(DONE, weird))
        self.assertEqual(r["eligibility"], NOT_ELIGIBLE)
        self.assertEqual(r["code_work"]["pending"], 0)

    def test_code_word_inside_external_does_not_grant_eligibility(self):
        """External 小节里出现「代码/方法/类」等词，仍属 External。"""
        text_card = "  - [ ] 重构某个方法并补单测\n"
        r = classify(card(DONE, text_card))
        self.assertEqual(r["eligibility"], NOT_ELIGIBLE,
                         "External 项因含代码类词被判成 Code Work —— 退化为关键词判断")

    @staticmethod
    def _code_only():
        """只取**可执行代码**：剔除注释与 docstring，**按行**处理。

        必须剔除 —— 否则本守卫会把自己写的说明（「不做 baseline 对账」
        「不识别 Apollo」等**文档**）当成残留逻辑而误报。

        **必须按行剔除，不能用 tokenize 拼接** —— 那样会把 `os.system`
        拆成 `os . system`，点号名称不再连续，字面量检查随之失效
        （本轮实测：加 `os.system("git log")` 未被捕获）。
        """
        import ast
        src = (REPO / "tools/checks/task_card.py").read_text(encoding="utf-8")
        lines = src.splitlines()
        doc = set()
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef,
                                 ast.ClassDef)):
                body = getattr(node, "body", None)
                if body and isinstance(body[0], ast.Expr) and \
                        isinstance(body[0].value, ast.Constant) and \
                        isinstance(body[0].value.value, str):
                    doc.update(range(body[0].lineno, body[0].end_lineno + 1))
        out = []
        for n, ln in enumerate(lines, 1):
            if n in doc:
                continue
            s = ln.strip()
            if s.startswith("#"):
                continue
            out.append(ln)
        return "\n".join(out)

    def test_code_only_filter_actually_filters(self):
        """过滤器自身的前提：它必须真的剔除了文档。"""
        raw = (REPO / "tools/checks/task_card.py").read_text(encoding="utf-8")
        self.assertIn("Apollo", raw, "前提：该文件的文档中确实提到了 Apollo")
        self.assertNotIn("Apollo", self._code_only(), "过滤器未剔除文档")

    def test_source_has_no_keyword_blacklist(self):
        """治理测试：**可执行代码**中不得出现外部动作关键词表。"""
        code = self._code_only()
        for kw in ("Apollo", "Nacos", "联调", "灰度", "上线观察", "统计"):
            self.assertNotIn(kw, code,
                             f"可执行代码出现外部动作关键词「{kw}」—— 退化为关键词判断")

    def test_no_baseline_logic(self):
        """边界 4：可执行代码不含 baseline 对账。

        查 `subprocess` / `os.popen` 等**真实执行依赖**，而不是
        `git log` 这类字面量 —— 写成 `["git","log"]` 就绕过了字面量检查。
        （这是本轮第三次自己犯「装饰性断言」：查字符串而非查行为。）
        """
        code = self._code_only()
        for kw in ("subprocess", "popen", "os.system", "rev-parse",
                   "merge-base", "ancestor"):
            self.assertNotIn(kw, code, f"判定器含 baseline 对账依赖：{kw}")


class TestNoNaturalLanguageReinterpretation(unittest.TestCase):
    """边界 2：轴由结构化标记识别，不靠理解字段语义。"""

    def test_field_named_completion_but_without_axis_marker_is_undetermined(self):
        """`完成定义` 三字不足以成为 Code Work —— 必须带轴标记。"""
        text = "**完成定义**:\n- [ ] 待办\n**验收标准**:\n- x\n"
        self.assertEqual(classify(text)["eligibility"], UNDETERMINED)

    def test_axis_marker_alone_is_sufficient(self):
        """字段名叫什么不重要，轴标记在就是 Code Work。"""
        text = f"**随便什么字段**（**Code Work 轴**）:\n{PEND}\n**验收标准**:\n- x\n"
        self.assertEqual(classify(text)["eligibility"], ELIGIBLE)

    def test_checkbox_markers_are_strict(self):
        r = classify(card("  - [X] 大写 X 视为已完成\n"))
        self.assertEqual(r["code_work"]["done"], 1)
        self.assertEqual(r["eligibility"], NOT_ELIGIBLE)


class TestRealCardsAreUndetermined(unittest.TestCase):
    """对真实 backlog 的现状断言 —— 防止误以为已可自动判定。

    P96：扫描面由「全树零标记」收敛为「**零标记卡基线**」（见
    `task_card_baseline_scope`）。全树口径把历史快照当成了全树不变量，与
    模板对新卡的要求互斥 —— 第一张合规卡（T-027 / T-028）即引爆。
    """

    def _cards(self):
        cards, stale = baseline_cards(REPO.parent / "workspaces")
        if not cards:
            self.skipTest("workspaces 不可用或基线全失效")
        if stale:
            # 归档/改名是正常业务动作 → 提示清理，不阻断（带标记才阻断）
            print(f"[WARN] 基线条目失效 {len(stale)} 条，请清理：{stale[:3]}")
        return cards

    def test_existing_cards_have_no_axis_marker(self):
        """零标记卡基线内的卡不得被加上轴标记（零容忍，无数量容差）。

        若非空 = 有人批量改写了历史卡 —— 即该 tripwire 的原始意图。
        """
        cards = self._cards()
        with_marker = [c for c in cards if CODE_WORK_MARK in c.read_text(encoding="utf-8")]
        self.assertEqual(with_marker, [],
                         "零标记基线卡不应带轴标记（未做自动迁移）—— 若非空说明被批量改过")

    def test_baseline_cards_classify_as_undetermined(self):
        """基线卡必须判 `undetermined`（无轴标记 → 不自动判定 develop 资格）。

        P96 附带修正：原实现取 `cards[0]` 抽样，而 `cards[0]` 取决于 `rglob`
        返回顺序 —— 若首张恰为带标记且 Code Work 已完成的卡，该断言同样失败，
        即该测试**对顺序敏感、非确定性**（业务侧交接报告 §2 记录的附带脆
        弱点）。现改为「**全部**基线卡」判定，不再依赖顺序。
        """
        cards = self._cards()
        for c in cards:
            sample = classify(c.read_text(encoding="utf-8"))
            self.assertEqual(sample["eligibility"], UNDETERMINED,
                             f"{c.name} 应判 undetermined（历史卡不做自动判定）")

    def test_axis_baseline_detects_injected_marker(self):
        """**门禁自证（P96 §6 V3 强制项）** —— 基线化 ≠ 删门禁。

        `test_existing_cards_have_no_axis_marker` 用的判据是「基线卡含轴标记
        即报」。若该判据被弱化成恒假（例如筛掉基线集合、或比较对象写错），
        那条测试会**永远绿**而不再具备任何拦截力 —— 且这种失效从外部不可见。

        本测试是它的**互为反例**：把一张基线卡的真实内容换成带轴标记的版本，
        断言同一判据**必须**报出。判据退化为恒假时本测试立即失败。

        使用**临时目录 + 合成卡**，不触碰真实工作区。
        """
        from cli.tests.task_card_baseline_scope import cards_with_marker

        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "T-999.md"
            fake.write_text(
                f"**服务**: demo\n\n{CODE_WORK_MARK}:\n  - [ ] 未完成项\n",
                encoding="utf-8")

            self.assertEqual(
                cards_with_marker([fake], markers=(CODE_WORK_MARK,)),
                [fake],
                "判据退化为恒假：带轴标记的卡未被报出 —— tripwire 已失效")


if __name__ == "__main__":
    unittest.main()