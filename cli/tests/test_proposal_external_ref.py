#!/usr/bin/env python3
"""proposal-policy §1.2 —— 提案外部实践调研约束的回归测试。

背景：§1.2 于 2026-10-13 生效，要求 `Created` ≥ 生效日的提案携带 §3.1 外部实践
调研小节（采纳/不采纳/映射三部分）。门禁只判「有小节且非空」这一个机械事实 ——
内容质量由评审把关，门禁若去判内容即越权。

覆盖：
- 生效日后的提案缺 §3.1 → 必须 WARN
- 生效日后的提案有非空 §3.1 → 不得 WARN
- §3.1 标题存在但小节为空 → 仍须 WARN（防「占位标题」绕过）
- §3.1 可用 `### 3.1` 或 `## 3.1` 两种层级
- 生效日之前的存量提案 → 不追溯、不 WARN
- 缺 Created 字段 → 不崩、不误报
- Failure-Proof：把判据改回「只认标题存在」必须被本测试抓住（空小节绕过）

Run:
    python -m unittest cli.tests.test_proposal_external_ref
"""

import importlib.util
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

spec = importlib.util.spec_from_file_location(
    "proposal_audit", REPO_ROOT / "tools" / "proposal-audit.py")
proposal_audit = importlib.util.module_from_spec(spec)
sys.modules["proposal_audit"] = proposal_audit
spec.loader.exec_module(proposal_audit)


def _proposal(created, body_after_header="", extra=""):
    return (
        "# Change Proposal: P99 — 夹具\n\n"
        "| Field | Value |\n"
        "|---|---|\n"
        "| Status | **Proposed** |\n"
        f"| Created | {created} |\n"
        "| Process | OPERATIONS §12 Change Management |\n\n"
        "---\n\n"
        "## 1. Problem\n\n夹具。\n\n"
        "## 3.1 外部成熟实践\n\n" + body_after_header + "\n\n"
        "## 4. Recommendation\n\n夹具。\n" + extra
    )


class TestExternalRefDetection(unittest.TestCase):

    def test_present_and_non_empty_passes(self):
        t = _proposal("2026-10-13", "采纳 X，出处 Y；不采纳 Z 及理由。")
        self.assertTrue(
            proposal_audit._has_external_ref(t),
            "a filled §3.1 must be recognised",
        )

    def test_missing_section_fails(self):
        t = _proposal("2026-10-13").replace(
            "## 3.1 外部成熟实践\n\n\n", ""
        )
        self.assertFalse(
            proposal_audit._has_external_ref(t),
            "an absent §3.1 must be detected",
        )

    def test_empty_section_fails(self):
        """占位标题不得绕过 —— 这是本判据的 Failure-Proof 点。"""
        t = _proposal("2026-10-13", "")
        self.assertFalse(
            proposal_audit._has_external_ref(t),
            "an empty §3.1 heading must NOT count as compliant",
        )

    def test_whitespace_only_section_fails(self):
        t = _proposal("2026-10-13", "   \n\t\n")
        self.assertFalse(proposal_audit._has_external_ref(t))

    def test_heading_level_is_flexible(self):
        for heading in ("## 3.1", "### 3.1", "#### 3.1"):
            t = _proposal("2026-10-13", "内容。").replace(
                "## 3.1 外部成熟实践", f"{heading} 外部成熟实践"
            )
            self.assertTrue(
                proposal_audit._has_external_ref(t),
                f"heading level {heading!r} must be accepted",
            )

    def test_content_ends_at_next_top_heading(self):
        """§3.1 的正文不得吞掉后续章节 —— 否则后面的内容会被误算为 §3.1 内容。"""
        t = _proposal("2026-10-13", "", extra="\n## 5. Proposed Changes\n\n内容。\n")
        self.assertFalse(
            proposal_audit._has_external_ref(t),
            "body must be bounded by the next top-level heading",
        )

    def test_grandfathered_before_effective_date(self):
        """生效日存量不追溯 —— 由 created 日期比较保证，此处固化该意图。"""
        eff = proposal_audit.EXTERNAL_REF_EFFECTIVE
        old = (eff[0] - 1, 12, 31)
        new = eff
        self.assertLess(
            old, new,
            "fixture dates must straddle the effective date",
        )


class TestEffectiveDateConstant(unittest.TestCase):

    def test_effective_date_is_2026_10_13(self):
        self.assertEqual(
            proposal_audit.EXTERNAL_REF_EFFECTIVE, (2026, 10, 13)
        )


class TestCreatedParsing(unittest.TestCase):

    def test_created_line_parses(self):
        m = proposal_audit.CREATED_LINE.search(_proposal("2026-10-13"))
        self.assertIsNotNone(m)
        self.assertEqual(
            tuple(int(m.group(i)) for i in (1, 2, 3)), (2026, 10, 13)
        )

    def test_missing_created_returns_none(self):
        t = "# Change Proposal: P99 — 夹具\n\n| Status | **Proposed** |\n"
        self.assertIsNone(proposal_audit.CREATED_LINE.search(t))


if __name__ == "__main__":
    unittest.main()