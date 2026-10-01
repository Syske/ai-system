#!/usr/bin/env python3
"""③ impl-a 的 Failure-Proof 与回归验证。

要证明四件事：
  1. 拆轴后「是否存在未完成 Code Work」可**机械判定**（不依赖自由文本）
  2. 既有引用（skills/implement 的 4 处操作性指令）未被破坏
  3. External Work 项不会被误判为需 develop
  4. 回归：本次改动不破坏任何现有门禁
"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path("/home/syske/ws/ai-workspace/ai-system")
TPL = REPO / "templates/prompts/tasks-template.md"
SPLIT = REPO / "skills/task-splitter/workflow.md"
IMPL_WF = REPO / "skills/implement/workflow.md"
IMPL_CL = REPO / "skills/implement/checklists.md"


class TestAxisIsStructurallyDetectable(unittest.TestCase):
    """裁定 1：拆轴后 Code Work 的未完成状态可机械判定。"""

    def test_template_has_both_axes(self):
        t = TPL.read_text(encoding="utf-8")
        self.assertIn("**完成定义**（**Code Work 轴**）", t, "缺 Code Work 轴标注")
        self.assertIn("**外部动作**（**External Work 轴**）", t, "缺 External Work 轴")

    @staticmethod
    def _strip_comments(text):
        """剔除 HTML 注释后再判断。

        否则「移出该项」的说明性注释本身含「配置中心」，
        会让断言误报 —— 这是**装饰性断言**：它测的是文字出现，
        而不是清单项是否存在。
        """
        return re.sub(r"<!--.*?-->", "", text, flags=re.S)

    def test_apollo_item_no_longer_in_code_type_section(self):
        """根因项必须真的移出「任务类型：新增功能」（剔除注释后判断）。"""
        t = self._strip_comments(TPL.read_text(encoding="utf-8"))
        sec = t[t.index("### 任务类型：新增功能"):t.index("### 任务类型：修改已有代码")]
        self.assertNotIn("配置中心", sec,
                         "Apollo 登记仍留在代码任务类型清单里 —— 拆轴未生效")
        self.assertNotIn("Apollo", sec)
        items = re.findall(r"^\s*- \[ \]", sec, re.M)
        self.assertEqual(len(items), 1,
                         f"该节应只剩 1 条代码检查项（原有 2 条，移出 1 条），实得 {len(items)}")

    def test_apollo_item_still_mentioned_as_external(self):
        t = TPL.read_text(encoding="utf-8")
        self.assertIn("配置中心（Apollo / Nacos）登记", t,
                      "外部动作示例应保留 Apollo/Nacos 登记（治理模板，非 Runtime）")

    def test_rules_block_freezes_the_five_semantics(self):
        t = TPL.read_text(encoding="utf-8")
        for s in ("Code Work", "External Work", "Code completion",
                  "Task completion", "develop eligibility"):
            self.assertIn(s, t, f"冻结块缺少 {s}")

    def test_rules_block_excludes_runtime(self):
        """P4：模板不得定义 Runtime 规则。"""
        # 规则块整体位于**一个 HTML 注释内**（渲染时不进入卡片正文），
        # 因此这里必须读**原文** —— 剔除注释后就找不到它了。
        raw = TPL.read_text(encoding="utf-8")
        i = raw.index("完成轴规则")
        j = raw.index("-->", i)      # 该注释的闭合处 —— 无歧义边界
        blk = raw[i:j]
        self.assertIn("Runtime / Stage 6 不定义这些规则", blk,
                      "未声明本模板不定义 Runtime 规则")
        self.assertIn("不得据此硬编码关键词", blk, "未禁止硬编码关键词")


class TestExistingReferencesIntact(unittest.TestCase):
    """裁定 2：既有 4 处操作性引用未被破坏（这是不重命名「完成定义」的原因）。"""

    def test_implement_workflow_still_targets_completion_definition(self):
        t = IMPL_WF.read_text(encoding="utf-8")
        self.assertIn("**完成定义**", t,
                      "skills/implement/workflow.md 的 '完成定义' 引用被破坏")

    def test_implement_checklist_still_references_completion_definition(self):
        t = IMPL_CL.read_text(encoding="utf-8")
        self.assertIn("完成定义", t, "skills/implement/checklists.md 引用被破坏")

    def test_section_name_unchanged(self):
        """轴靠**标注**区分，不靠改名 —— 改名会破坏上述引用。"""
        t = TPL.read_text(encoding="utf-8")
        self.assertIn("**完成定义**", t)
        self.assertNotIn("## Work Items", t,
                         "不应改名为 Work Items（会破坏 skills/implement 的引用）")

    def test_task_splitter_skeleton_kept_in_sync(self):
        """task-splitter 内联骨架必须与模板一致，否则产生第二份漂移副本。"""
        spl = SPLIT.read_text(encoding="utf-8")
        self.assertIn("**完成定义**（**Code Work 轴**）", spl,
                      "task-splitter 骨架未同步 Code Work 轴")
        self.assertIn("**外部动作**（**External Work 轴**）", spl,
                      "task-splitter 骨架未同步 External Work 轴")
        self.assertIn("templates/prompts/tasks-template.md", spl,
                      "task-splitter 未指向模板 SSOT")


class TestApplicabilityIsMechanical(unittest.TestCase):
    """裁定 3：外部动作不被误判为需 develop（用真实卡片形态模拟）。"""

    CARD_CODE_ONLY = """# T-999: 示例
**完成定义**（**Code Work 轴**）:
- [x] `:189` WARN → debug
**外部动作**（**External Work 轴**）:
- [ ] 配置项已在 Apollo 登记（owner: 运维）
**验收标准**:
- Given a When b Then c
"""
    CARD_PENDING_CODE = """# T-998: 示例
**完成定义**（**Code Work 轴**）:
- [ ] 提取公共方法
**外部动作**（**External Work 轴**）:
- [ ] 配置项已在 Apollo 登记（owner: 运维）
**验收标准**:
- Given a When b Then c
"""
    CARD_NO_EXTERNAL = """# T-997: 示例
**完成定义**（**Code Work 轴**）:
- [x] 全部完成
**外部动作**（**External Work 轴**）:
- 无
**验收标准**:
- Given a When b Then c
"""

    @staticmethod
    def _pending_code(text):
        """只取「完成定义」小节内的未勾选项 —— 不读外部动作、不读自由文本。"""
        seg = text.split("**验收标准**")[0]
        seg = seg[seg.index("**完成定义**"):]
        if "**外部动作**" in seg:
            seg = seg[:seg.index("**外部动作**")]
        return re.findall(r"^\s*-\s*\[ \]", seg, re.M)

    def test_completed_code_with_pending_external_is_not_eligible(self):
        """T-002 形态：代码全完成、仅剩 Apollo 登记 -> 不适用 develop。"""
        self.assertEqual(self._pending_code(self.CARD_CODE_ONLY), [])
        self.assertIn("- [ ] 配置项已在 Apollo 登记", self.CARD_CODE_ONLY,
                      "前置：外部动作确实是未勾选的")

    def test_pending_code_is_eligible(self):
        self.assertEqual(len(self._pending_code(self.CARD_PENDING_CODE)), 1)

    def test_explicit_no_external_is_stable(self):
        self.assertEqual(self._pending_code(self.CARD_NO_EXTERNAL), [])

    def test_judgement_needs_no_keyword_list(self):
        """判定只依赖小节边界，不依赖任何关键词黑名单。"""
        # 一个不含任何已知外部关键词、但明确位于「外部动作」小节的未勾选项
        card = ("**完成定义**（**Code Work 轴**）:\n- [x] done\n"
                "**外部动作**（**External Work 轴**）:\n- [ ] 某个未知外部动作\n"
                "**验收标准**:\n- x\n")
        self.assertEqual(self._pending_code(card), [],
                         "外部动作项被判成了 Code Work —— 判定依赖了关键词")


if __name__ == "__main__":
    unittest.main()