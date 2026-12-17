#!/usr/bin/env python3
"""第 51 项 workflow_gen 契约测试（workflow 生成物必须与 config/workflow-nodes.yaml 一致）。

覆盖：
- 一致 → 0 error，打一条 INFO `workflow_gen: source=config/workflow-nodes.yaml drift=0`；
- workflow md frontmatter 漂移 → ERROR 点名 stale 文件 + 修复命令；
- config/workflows/<id>.yaml 漂移 / 缺失 → ERROR；
- config/workflow-registry.yaml 漂移 → ERROR；
- 源缺失 / 结构非法（未知键、缺 description、phases 空）→ ERROR（fail-loud）；
- 源声明了 node 但 workflow body 文件不存在 → ERROR；
- `tools/workflow-gen.py --write` 幂等：写完 drift 为空，再写 0 改动；
- 注册：第 51 项进入 change 档，只登记 repo 腿，在 CHANGE_CHECK_NAMES 里。

所有夹具都在 tmp 目录里造（不读、不写真实仓库文件）。
"""

import contextlib
import io
import pathlib
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks import CHANGE_CHECK_NAMES, _entries  # noqa: E402
from checks.base import Checker  # noqa: E402
from checks.workflow import discover  # noqa: E402
from checks.workflow_gen import _load_generator, check_workflow_gen  # noqa: E402

NODES = """\
version: 1
nodes:
  demo:
    description: Demo workflow.
    runtime: templates/runtime/runtime-demo.md
    inputs:
      required: [Change ID]
      optional: []
    next: [review]
    outputs:
      base: "workspaces/<project-id>"
    loops:
      - from: "2"
        to: "1"
        reason_required: true
    phases:
      - id: "1"
        name: "Collect"
      - id: "2"
        name: "Check"
        pass_criterion: "cmd: test -f x"
        skills: [demo]
"""

BODY = """\

# Workflow: Demo

## Purpose

Demo purpose.

## Phases

Body only.

## Next

review
"""


class Fixture:

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.write("config/workflow-nodes.yaml", NODES)
        self.write("workflows/demo.md", BODY)
        self.write("templates/runtime/runtime-demo.md", "# Runtime: Demo\n")
        gen = _load_generator()
        gen.write(self.root)

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def read(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")

    def check(self):
        checker = Checker()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            check_workflow_gen(checker, root=self.root)
        return checker, out.getvalue()

    def cleanup(self):
        self.tmp.cleanup()


class TestWorkflowGen(unittest.TestCase):

    def setUp(self):
        self.fx = Fixture()

    def tearDown(self):
        self.fx.cleanup()

    # ---- 干净 -------------------------------------------------------------

    def test_up_to_date_is_clean_and_announces_info(self):
        checker, out = self.fx.check()
        self.assertEqual([], checker.errors, checker.errors)
        self.assertIn(
            "[INFO] workflow_gen: source=config/workflow-nodes.yaml drift=0", out
        )

    # ---- 漂移 -------------------------------------------------------------

    def test_stale_workflow_frontmatter_errors_with_repair_command(self):
        md = self.fx.read("workflows/demo.md")
        self.fx.write("workflows/demo.md", md.replace("description: Demo workflow.",
                                                     "description: hacked"))
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn("stale: workflows/demo.md", checker.errors[0])
        self.assertIn("python3 tools/workflow-gen.py --write", checker.errors[0])

    def test_stale_workflow_config_errors(self):
        self.fx.write("config/workflows/demo.yaml", "version: 1\nname: demo\n")
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn("stale: config/workflows/demo.yaml", checker.errors[0])

    def test_missing_registry_errors(self):
        (self.fx.root / "config" / "workflow-registry.yaml").unlink()
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn("stale: config/workflow-registry.yaml", checker.errors[0])

    def test_stale_body_is_not_a_drift(self):
        # body（9 段正文）手写，不属于生成物：改它不该触发 stale。
        self.fx.write("workflows/demo.md", self.fx.read("workflows/demo.md") + "\nmore\n")
        checker, _out = self.fx.check()
        self.assertEqual([], checker.errors, checker.errors)

    # ---- 源问题 -----------------------------------------------------------

    def test_missing_source_errors(self):
        (self.fx.root / "config" / "workflow-nodes.yaml").unlink()
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn("missing source: config/workflow-nodes.yaml", checker.errors[0])

    def test_unknown_node_key_errors(self):
        text = self.fx.read("config/workflow-nodes.yaml").replace(
            "    next: [review]", "    next: [review]\n    extra_key: 1"
        )
        self.fx.write("config/workflow-nodes.yaml", text)
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn("extra_key", checker.errors[0])

    def test_empty_phases_errors(self):
        text = self.fx.read("config/workflow-nodes.yaml")
        self.fx.write(
            "config/workflow-nodes.yaml",
            text.split("    phases:")[0] + "    phases: []\n",
        )
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn("phases", checker.errors[0])

    def test_missing_body_file_errors(self):
        (self.fx.root / "workflows" / "demo.md").unlink()
        checker, _out = self.fx.check()
        self.assertEqual(1, len(checker.errors), checker.errors)
        self.assertIn("missing workflow body file: workflows/demo.md", checker.errors[0])

    # ---- 生成器 -----------------------------------------------------------

    def test_write_is_idempotent(self):
        gen = _load_generator()
        self.assertEqual([], gen.drift(self.fx.root)[0])
        self.assertEqual([], gen.write(self.fx.root))

    def test_write_repairs_drift(self):
        gen = _load_generator()
        self.fx.write("workflows/demo.md", BODY)
        stale, problem = gen.drift(self.fx.root)
        self.assertIsNone(problem)
        self.assertIn("workflows/demo.md", stale)
        gen.write(self.fx.root)
        self.assertEqual([], gen.drift(self.fx.root)[0])
        self.assertEqual(BODY, self.fx.read("workflows/demo.md").split("---\n", 2)[-1])

    def test_real_repo_is_clean(self):
        gen = _load_generator()
        stale, problem = gen.drift(REPO)
        self.assertIsNone(problem, problem)
        self.assertEqual([], stale, stale)


class TestRegistry(unittest.TestCase):

    def test_workflow_gen_is_a_change_profile_repo_leg(self):
        workflows, commands = discover()
        entries = dict(_entries(workflows, commands))
        self.assertEqual({"repo"}, set(entries["workflow_gen"]))
        self.assertIn("workflow_gen", CHANGE_CHECK_NAMES)


if __name__ == "__main__":
    unittest.main()