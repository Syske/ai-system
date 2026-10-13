#!/usr/bin/env python3
"""wizard BACK 导航：被跳过字段不得吞掉退格（2026-10-13 用户报障）。

报障：选了已有项目后进入 change-impact，**无法用退格回到上一层**。

根因：BACK 实现为 `step -= 1`；若落点是 `_skip_fields` 中的字段，
循环体对该字段无条件 `step += 1`（P66 容器派生 / 重入预填），
净位移为 0 → 同一字段被无限重复提问，既回不到目标选择屏，也换不了项目。

触发三条件同时成立：① 已有项目（`_container_derived` 生效）
② 目标是 `change-impact` / `code-review`（`CONTAINER_DERIVE_TARGETS`）
③ 被跳过的字段恰在被提问字段的前一位。

关键断言：**同一字段不得被连续提问两次**。BACK 必须产生净负位移，
即从字段能退到目标选择屏。

对照实测（HEAD 修复前）：

    <TARGET> → ask:Code Reference ×11 连续    ← 卡死
    <TARGET> → ask:Code Reference → <TARGET> → …  ← 修复后可达目标屏

Run:
    python -m unittest cli.tests.test_wizard_back_over_skipped_fields
"""

import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services.wizard.steps import WizardSteps  # noqa: E402
from cli.utils.menu import BACK  # noqa: E402


# 真实字段集（来自 workflows/<name>.md 的 ## Inputs）
FIELD_SETS = {
    "change-impact": [
        ("Projects", False),
        ("Code Reference", False),
        ("Branch Mapping", False),
        ("Base Branch", False),
        ("Change ID", False),
    ],
    "code-review": [
        ("Projects", True),
        ("Target Theme", False),
        ("Branch Mapping", False),
        ("Base Branch", False),
        ("Review Focus", False),
        ("Confluence Spec Page Id", False),
    ],
}

MAX_ASKS = 12


class BackProbe(WizardSteps):
    """直接驱动真实 `_steps()`，只替换交互钩子。

    应答策略：项目屏**确认选择**（真实用户会选一个已有项目），
    其余每个界面一律按退格 —— 即「进了 change-impact 后一直按退格」。
    """

    def __init__(self, workflow):

        self._project = "proj-existing"
        self._target = (workflow, "workflow")
        self._answer = "ok"

        # 状态机内部写入的属性，预置以免走真实 Wizard 初始化
        self.active_intent = None
        self.chain_commands = []
        self._skip_fields = set()
        self._derived_notes = {}
        self.history = {}

        self.asked = []
        # 合并事件流：字段提问与导航屏（目标/项目）交织。
        # 只记字段会掩盖「退格已生效」——中间可能隔着一次目标屏确认。
        self.events = []
        self.target_screens = 0
        self._n = 0

    # --- 交互钩子 ---

    def _select_project(self, header):
        self.events.append("<PROJECT>")
        return self._project

    def _select_target(self, header, project):
        self.events.append("<TARGET>")
        self.target_screens += 1
        return self._target

    def _fields_for(self, target):
        return list(self._fields)

    def _ask_field(self, header, values, field, required,
                   position, total):
        self._n += 1
        self.asked.append(field)
        self.events.append(f"field:{field}")
        if self._n > MAX_ASKS:
            raise RuntimeError("probe-exhausted")
        return BACK

    def _select_output(self, header):
        return BACK

    def _select_launch(self, header):
        return True

    def _header(self, *a):
        return []

    def _auto_fields(self):
        return {"Project ID", "Workspace ID"}

    def _container_derived(self, fields, values, project,
                           target_name=None):
        """复刻 P66：container 派生使 Projects / Branch Mapping 被跳过。"""
        if not project:
            return {}, {}

        names = [f for f, _ in fields]
        silent = {}

        if "Projects" in names:
            silent["Projects"] = "svc-a, svc-b"

        for f in names:
            if f == "Branch Mapping":
                silent[f] = None

        return silent, {}

    def _try_derive_silent(self, target, fields, values):
        return False

    def _field_choices(self, field):
        return []

    def _choices_for(self, values, field):
        return []

    def _option_descriptions(self, field):
        return {}

    def _field_note(self, field):
        return ""

    def _field_icon(self, field):
        return ""

    def _multi_select_fields(self):
        return set()

    def _previous_value(self, field):
        return None

    def _invalidate_dependents(self, values, field):
        return None

    def _resume_change(self, project, values):
        return None

    def _apply_field_defaults(self, fields, values):
        return None

    def _save_state(self, project, target, values):
        return None


def adjacent_same_field(events):
    """返回相邻且同名的字段事件对数（应为 0）。

    判据要点：**不同**字段相邻是正常前进（CR → Base Branch）；
    只有**同名**字段相邻才说明退格没生效 —— 即 BACK 落在了被跳过的字段上，
    净位移为 0，用户被钉在同一个问题上。
    """
    hits = []
    for prev, cur in zip(events, events[1:]):
        if prev.startswith("field:") and cur == prev:
            hits.append(prev)
    return hits


class TestBackOverSkippedFields(unittest.TestCase):

    def _drive(self, workflow):
        p = BackProbe(workflow)
        p._fields = FIELD_SETS[workflow]
        try:
            p._steps()
        except RuntimeError:
            pass  # 探针耗尽，非状态机缺陷
        except KeyboardInterrupt:
            pass
        return p

    def test_back_never_repeats_the_same_field(self):
        """核心断言：同一字段不得被连续提问两次。"""
        for workflow in FIELD_SETS:

            p = self._drive(workflow)

            hits = adjacent_same_field(p.events)

            self.assertEqual(
                hits, [],
                f"{workflow}: 同名字段相邻出现 {len(hits)} 次 —— "
                f"BACK 落在被跳过字段上导致净位移为 0，用户被钉在同一个问题上。"
                f"轨迹: {p.events[:8]}",
            )

    def test_back_from_field_reaches_target_screen(self):
        """从字段按退格必须能到达目标选择屏（否则换不了工作流/项目）。"""
        for workflow in FIELD_SETS:

            p = self._drive(workflow)

            self.assertGreaterEqual(
                p.target_screens, 2,
                f"{workflow}: BACK 未从字段退回目标选择屏。"
                f"轨迹: {p.events[:8]}",
            )

    def test_skip_fields_were_actually_populated(self):
        """前提守卫：若跳过字段没被派生，本组测试会假绿。"""
        p = self._drive("change-impact")

        self.assertIn(
            "Projects", p._skip_fields,
            "复刻的 _container_derived 未生效 —— 测试前提不成立",
        )
        self.assertIn("Branch Mapping", p._skip_fields)


if __name__ == "__main__":
    unittest.main()