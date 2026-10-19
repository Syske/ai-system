#!/usr/bin/env python3
"""提示词契约测试（P99）——结构不变量 + 双向 Inputs 契约 + 确定性 + 真入口回放 + golden 门。

为什么需要（事故背景见 reports/proposals/P99-*.md）：
- 既有测试停在函数层：只断言「未声明字段被过滤」，从不反向断言「声明的字段必须出现」；
- 无完整提示词基线：整段丢失/重复/顺序错在子串断言下仍可绿；
- 无真入口测试：`aic` 本身从未被启动过，「向导 → 提示词」的接缝无人覆盖。

本文件只做确定性结构断言，不做语义/质量判断（那属于评审，不属于单测）。

Run:
    python -m unittest discover -s cli/tests
"""

import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services.prompt_builder import PromptBuilder  # noqa: E402
from cli.utils.file import read_text  # noqa: E402
from cli.utils.yaml import load_yaml  # noqa: E402

REGISTRY = load_yaml(REPO_ROOT / "config" / "workflow-registry.yaml")["workflows"]
WORKFLOWS = sorted(REGISTRY)
# 同名冲突时 PromptBuilder 优先解析注册表（工作流），例如 external-review 二者同名：
# 该名字只能测到工作流形态，命令形态走不到 —— 从命令矩阵里排除，避免假失败。
COMMANDS = sorted(
    {
        p.stem[4:] if p.stem.startswith("aic-") else p.stem
        for p in (REPO_ROOT / "cli" / "commands").glob("*.md")
    } - set(WORKFLOWS)
)

# 模板头三段（templates/prompts/{workflow,command}.md 的固定前置）
WORKFLOW_HEADERS = ["# AI Coding Workflow", "# Operating Rules", "# Path Anchor"]
COMMAND_HEADERS = ["# AI Command", "# Operating Rules", "# Path Anchor"]

ANSWERS_DIR = REPO_ROOT / "cli" / "tests" / "fixtures" / "answers"
GOLDEN_TOOL = REPO_ROOT / "tools" / "prompt-golden.py"


def _declared(builder, name):
    """目标声明的字段集（与 PromptBuilder.build 同源：工作流读 md，命令读 menu.yaml）。"""

    if name in REGISTRY:

        return builder._workflow_fields(read_text(builder.root / REGISTRY[name]))

    return builder._command_fields(name)


class TestPromptShapeMatrix(unittest.TestCase):
    """全部工作流 + 全部命令：结构不变量（锚点齐全/唯一/有序、无未解析槽位）。"""

    @classmethod
    def setUpClass(cls):

        cls.builder = PromptBuilder()

    def _assert_shape(self, name, prompt, headers, task_anchor):

        for anchor in headers:

            self.assertIn(anchor, prompt, f"{name}: 缺少结构锚点 {anchor}")

        idx = [prompt.index(a) for a in headers]

        self.assertEqual(idx, sorted(idx), f"{name}: 头部锚点顺序错乱 {headers}")

        # Task 段（模板固定的收尾段）必须存在且形状正确：
        # 定义正文里可能自带 `## Inputs` 标题，故只在 Task 段内断言唯一性。
        self.assertIn("# Task", prompt, f"{name}: 缺少 `# Task` 段")

        tail = prompt[prompt.rindex("# Task"):]

        self.assertIn(task_anchor, tail, f"{name}: Task 段缺少 {task_anchor}")

        self.assertEqual(
            tail.count("## Inputs"), 1,
            f"{name}: Task 段的 `## Inputs` 出现 {tail.count('## Inputs')} 次（契约要求恰好一次）",
        )

        self.assertLess(
            tail.index(task_anchor), tail.index("## Inputs"),
            f"{name}: Task 段顺序应为 {task_anchor} → ## Inputs",
        )

        self.assertTrue(
            prompt.rstrip().endswith("Begin execution."),
            f"{name}: 结尾不是 `Begin execution.`",
        )

        self.assertNotIn("{{", prompt, f"{name}: 存在未解析的模板槽位（{{...}}）")

        self.assertNotIn(
            "@keep", prompt,
            f"{name}: `@keep` 骨架标记泄漏进提示词（P45 回归）",
        )

        self.assertFalse(
            prompt.lstrip().startswith("---"),
            f"{name}: frontmatter 未被剥离（定义文件头部泄漏）",
        )

        self.assertGreater(len(prompt), 500, f"{name}: 提示词异常短，疑似整段丢失")

    def test_workflow_shape_matrix(self):

        for name in WORKFLOWS:

            with self.subTest(workflow=name):

                prompt = self.builder.build(name, {"Workspace ID": "shape-probe"})

                self._assert_shape(name, prompt, WORKFLOW_HEADERS, "## Workflow")

    def test_command_shape_matrix(self):

        for name in COMMANDS:

            with self.subTest(command=name):

                prompt = self.builder.build(name, {"Workspace ID": "shape-probe"})

                self._assert_shape(name, prompt, COMMAND_HEADERS, "## Command")

    def test_build_is_deterministic(self):

        for name in WORKFLOWS + COMMANDS:

            with self.subTest(target=name):

                first = self.builder.build(name, {"Workspace ID": "det-probe"})

                second = self.builder.build(name, {"Workspace ID": "det-probe"})

                self.assertEqual(first, second, f"{name}: 两次构建结果不一致（非确定性）")


class TestInputsContract(unittest.TestCase):
    """双向契约：声明的字段必须出现（防静默丢失）；未声明字段必须消失（防超集泄漏）。"""

    @classmethod
    def setUpClass(cls):

        cls.builder = PromptBuilder()

    def test_declared_fields_are_rendered(self):

        targets = WORKFLOWS + COMMANDS

        checked = 0

        for name in targets:

            with self.subTest(target=name):

                declared = _declared(self.builder, name)

                if not declared:

                    continue

                context = {f: f"marker-{i}" for i, f in enumerate(sorted(declared))}

                prompt = self.builder.build(name, context)

                for field in sorted(declared):

                    self.assertIn(
                        f"{field}: marker-", prompt,
                        f"{name}: 声明字段 `{field}` 未出现在提示词（静默丢失）",
                    )

                checked += 1

        self.assertGreater(checked, 0, "没有任何目标带声明字段 —— 契约测试失效")

    def test_undeclared_field_is_filtered(self):

        for name in WORKFLOWS + COMMANDS:

            with self.subTest(target=name):

                declared = _declared(self.builder, name)

                if not declared:

                    continue

                prompt = self.builder.build(
                    name,
                    {"Totally Unrelated Field": "leak-probe"},
                )

                self.assertNotIn(
                    "leak-probe", prompt,
                    f"{name}: 未声明字段泄漏进提示词",
                )


class TestCliAnswersReplay(unittest.TestCase):
    """真入口回放：`python -m cli.main --answers ... --print-prompt` 必须等于 builder 直出。

    这是「用户输入 → 最终提示词」的端到端接线检查（防 main.py 装配层回归）。
    """

    def test_replay_matches_builder(self):

        builder = PromptBuilder()

        fixtures = sorted(ANSWERS_DIR.glob("*.yaml"))

        self.assertTrue(fixtures, f"缺少回放答案文件：{ANSWERS_DIR}")

        for fixture in fixtures:

            with self.subTest(fixture=fixture.name):

                spec = load_yaml(fixture)

                expected = builder.build(
                    spec["workflow"],
                    spec.get("context") or {},
                ).rstrip("\n")

                proc = subprocess.run(
                    [sys.executable, "-m", "cli.main", "--answers", str(fixture),
                     "--print-prompt"],
                    cwd=str(REPO_ROOT),
                    capture_output=True,
                    text=True,
                    timeout=120,
                )

                self.assertEqual(
                    proc.returncode, 0,
                    f"{fixture.name}: CLI 退出码 {proc.returncode}\n{proc.stderr[:800]}",
                )

                self.assertEqual(
                    proc.stdout.rstrip("\n"), expected,
                    f"{fixture.name}: CLI 输出与 PromptBuilder 直出不一致",
                )

    def test_replay_missing_workflow_field_is_rejected(self):

        import tempfile

        with tempfile.TemporaryDirectory() as td:

            path = Path(td) / "bad.yaml"

            path.write_text("context: {}\n", encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, "-m", "cli.main", "--answers", str(path), "--print-prompt"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=120,
            )

            self.assertIn("workflow", proc.stdout + proc.stderr)


class TestGoldenGate(unittest.TestCase):
    """golden 门：完整提示词基线一致（变化必须显式 --update 并人工审阅）。"""

    def test_golden_prompts_match(self):

        proc = subprocess.run(
            [sys.executable, str(GOLDEN_TOOL)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=180,
        )

        self.assertEqual(
            proc.returncode, 0,
            "提示词基线不一致（确认变化符合预期后运行 "
            f"python tools/prompt-golden.py --update）\n{proc.stdout[-2000:]}",
        )


if __name__ == "__main__":

    unittest.main()