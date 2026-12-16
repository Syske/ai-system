#!/usr/bin/env python3
"""`aic prompt subagent` 子代理任务书生成测试。

覆盖四类不变量：
1. 角色解析：规范角色 + 阶段别名；未知角色拒绝；
2. 渲染形状：小节齐全、输出契约内联（现读 worker-contract.md）、角色要求取对应段；
3. 上下文与指针：路径自动推导、指针去重、空上下文占位；
4. 只读与退出码：stdout only、缺参/未知角色/任务文件不存在/未知 skill → exit 2。

Run:
    python -m unittest cli.tests.test_subagent_prompt
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import subagent_prompt as sp  # noqa: E402

MAIN = REPO_ROOT / "cli" / "main.py"


def _run(*args):
    return subprocess.run(
        [sys.executable, str(MAIN), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )


class RoleResolutionTest(unittest.TestCase):
    def test_canonical_roles(self):
        for role in ("reviewer", "worker", "verifier", "researcher"):
            self.assertEqual(sp.resolve_role(role), role)

    def test_stage_aliases(self):
        self.assertEqual(sp.resolve_role("review"), "reviewer")
        self.assertEqual(sp.resolve_role("develop"), "worker")
        self.assertEqual(sp.resolve_role("verify"), "verifier")
        self.assertEqual(sp.resolve_role("research"), "researcher")
        self.assertEqual(sp.resolve_role(" REVIEW "), "reviewer")

    def test_unknown_role_rejected(self):
        with self.assertRaises(ValueError):
            sp.resolve_role("architect")

    def test_role_rules_all_present(self):
        for role in sp.ROLES:
            rules = sp.role_rules(REPO_ROOT, role)
            self.assertTrue(rules)
            self.assertNotIn("## ", rules)


class RenderTest(unittest.TestCase):
    def test_section_shape_and_inline_contract(self):
        text = sp.build("reviewer", "评审 T-019 的改动")
        for heading in (
            "# 子代理任务书 — reviewer",
            "## 任务",
            "## 上下文",
            "## 输出契约（硬边界）",
            "## 角色要求（review）",
            "## 规则指针（需要时先读）",
        ):
            self.assertIn(heading, text)

        contract = (REPO_ROOT / sp.CONTRACT_REL).read_text(encoding="utf-8").strip()
        self.assertIn(contract, text)
        self.assertIn("## Conclusions", text)
        self.assertIn("UNDETERMINED", text)

        self.assertIn("评审 T-019 的改动", text)
        self.assertNotIn("{{", text)

    def test_empty_context_placeholder(self):
        text = sp.build("worker", "做 T-001")
        self.assertIn("- （未提供）", text)

    def test_context_paths_are_derived(self):
        text = sp.build(
            "reviewer",
            "评审",
            workspace="202612-demo",
            change="demo-change",
            task_id="T-019",
            scope=["src/A.java"],
            skills=["review"],
            repo=str(REPO_ROOT),
            commit="abc123",
            round_no=2,
        )
        ws = REPO_ROOT.parent / "workspaces" / "202612-demo"
        card = ws / "openspec" / "changes" / "demo-change" / "tasks" / "cards" / "T-019.md"
        self.assertIn(f"- workspace: {ws}", text)
        self.assertIn(f"- change: {ws / 'openspec' / 'changes' / 'demo-change'}", text)
        self.assertIn(f"- 任务卡: {card}", text)
        self.assertIn("- 范围内: src/A.java", text)
        self.assertIn(str(REPO_ROOT / "skills" / "review" / "SKILL.md"), text)
        self.assertIn(f"- 仓库: {REPO_ROOT.resolve()}", text)
        self.assertIn("- reviewed commit: abc123", text)
        self.assertIn("- 轮次: 2", text)

    def test_round_defaults_to_zero_for_reviewer(self):
        self.assertIn("- 轮次: 0", sp.build("reviewer", "评审"))
        self.assertNotIn("- 轮次:", sp.build("worker", "实现"))

    def test_pointers_deduped(self):
        text = sp.build("researcher", "查一下")
        loading = str((REPO_ROOT / "governance" / "CONTEXT_LOADING.md").resolve())
        self.assertEqual(text.count(loading), 1)
        for rel in sp.COMMON_POINTERS:
            self.assertIn(str((REPO_ROOT / rel).resolve()), text)

    def test_size_bounded(self):
        text = sp.build("reviewer", "评审")
        self.assertLess(len(text), 6000)
        self.assertGreater(len(text), 1500)

    def test_task_text_braces_are_not_substituted(self):
        text = sp.build("worker", "保留 {{role}} 字样")
        self.assertIn("保留 {{role}} 字样", text)

    def test_unknown_skill_rejected(self):
        with self.assertRaises(ValueError):
            sp.build("worker", "实现", skills=["no-such-skill-xyz"])


class CliTest(unittest.TestCase):
    def test_task_file_stdout_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            task = Path(tmp) / "task.md"
            task.write_text("按 T-019 实现分页", encoding="utf-8")
            proc = _run("prompt", "subagent", "--role", "develop", "--task-file", str(task))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("# 子代理任务书 — worker", proc.stdout)
            self.assertIn("按 T-019 实现分页", proc.stdout)
            self.assertEqual(len(list(Path(tmp).iterdir())), 1)

    def test_inline_task_matches_build(self):
        proc = _run("prompt", "subagent", "--role", "reviewer", "--task", "评审 T-019")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, sp.build("reviewer", "评审 T-019") + "\n")

    def test_missing_task_file_exit_2(self):
        proc = _run("prompt", "subagent", "--role", "worker", "--task-file", "/no/such/task.md")
        self.assertEqual(proc.returncode, 2)

    def test_unknown_role_exit_2(self):
        proc = _run("prompt", "subagent", "--role", "architect", "--task", "x")
        self.assertEqual(proc.returncode, 2)

    def test_missing_role_exit_2(self):
        proc = _run("prompt", "subagent", "--task", "x")
        self.assertEqual(proc.returncode, 2)

    def test_unknown_skill_exit_2(self):
        proc = _run("prompt", "subagent", "--role", "worker", "--task", "x", "--skill", "nope")
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()