"""Tests for the chain (积木组合) service: registry, resolve, run context/manifest."""

import tempfile
import unittest
from pathlib import Path

from cli.services import chain


class TestChain(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        # minimal chains config
        (self.root / "config").mkdir(parents=True)
        (self.root / "config" / "chains.yaml").write_text(
            "version: 1\n"
            "chains:\n"
            "  - name: analyze-and-publish\n"
            "    label: 分析并发布到wiki\n"
            "    scenario: 分析代码并把结果发到 wiki\n"
            "    keywords: [分析代码, 发布到 wiki]\n"
            "    blocks:\n"
            "      - {type: command, name: scan}\n"
            "      - {type: skill, name: confluence-markdown-publisher}\n"
            "  - name: bugfix-release-doc\n"
            "    label: 改bugfix并出转测文档\n"
            "    scenario: 改 bug 并出转测文档 + MR\n"
            "    blocks:\n"
            "      - {type: workflow, name: bugfix}\n"
            "  - name: adhoc-task\n"
            "    label: 日常杂务\n"
            "    scenario: 写脚本/分析数据/一次性任务\n"
            "    keywords: [写脚本, 分析数据, 统计, 转换, 转成, 分析, 生成]\n"
            "    project: none\n"
            "    blocks:\n"
            "      - {type: command, name: task}\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_load_chains(self):
        chains = chain.load_chains(self.root)
        self.assertEqual(len(chains), 3)
        self.assertEqual(chains[0]["name"], "analyze-and-publish")

    def test_load_chains_missing_config(self):
        empty = Path(self.tmp.name) / "nested"
        empty.mkdir()
        self.assertEqual(chain.load_chains(empty), [])

    def test_resolve_by_label(self):
        chains = chain.load_chains(self.root)
        got = chain.resolve_chain("麻烦把结果发布到 wiki（分析并发布到wiki）", chains)
        self.assertEqual(got["name"], "analyze-and-publish")

    def test_resolve_by_scenario_and_blockname(self):
        chains = chain.load_chains(self.root)
        self.assertEqual(
            chain.resolve_chain("分析代码并把结果发到 wiki", chains)["name"],
            "analyze-and-publish",
        )
        # block name 参与匹配
        self.assertEqual(
            chain.resolve_chain("想跑 scan 然后发布", chains)["name"],
            "analyze-and-publish",
        )

    def test_resolve_none(self):
        chains = chain.load_chains(self.root)
        self.assertIsNone(chain.resolve_chain("做一顿晚饭", chains))

    def test_resolve_by_keywords(self):
        chains = chain.load_chains(self.root)
        # 口语触发词 ∈ 用户输入 → 命中
        self.assertEqual(
            chain.resolve_chain("帮我写个脚本统计 outputs 文件数", chains)["name"],
            "adhoc-task",
        )
        self.assertEqual(
            chain.resolve_chain("分析一下这份 csv", chains)["name"],
            "adhoc-task",
        )
        self.assertEqual(
            chain.resolve_chain("帮我把这个 json 转成 yaml", chains)["name"],
            "adhoc-task",
        )
        # 精确链优先（宽词「分析」不抢 analyze-and-publish 的「分析代码」）
        self.assertEqual(
            chain.resolve_chain("分析代码并发布到 wiki", chains)["name"],
            "analyze-and-publish",
        )

    def test_block_names(self):
        chains = chain.load_chains(self.root)
        self.assertEqual(
            chain.block_names(chains[0]),
            ["scan", "confluence-markdown-publisher"],
        )

    def test_create_chain_run_and_record_artifact(self):
        chains = chain.load_chains(self.root)
        run_dir, manifest_path = chain.create_chain_run(
            self.root,
            chains[0],
            outputs_root=self.root / "outputs",
            desc="upload-test",
        )
        self.assertIn("upload-test", run_dir.name)
        self.assertTrue(manifest_path.exists())

        manifest = chain.read_manifest(manifest_path)
        self.assertEqual(manifest["chain"], "analyze-and-publish")
        self.assertEqual(len(manifest["blocks"]), 2)
        self.assertIsNone(manifest["blocks"][0]["artifact"])

        # record artifact for scan
        updated = chain.record_artifact(
            manifest_path,
            "scan",
            "outputs/scan/260820-x/scan-report.md",
        )
        self.assertIsNotNone(updated)
        self.assertEqual(
            updated["blocks"][0]["artifact"],
            "outputs/scan/260820-x/scan-report.md",
        )
        # persists to disk
        reloaded = chain.read_manifest(manifest_path)
        self.assertEqual(
            reloaded["blocks"][0]["artifact"],
            "outputs/scan/260820-x/scan-report.md",
        )

    def test_record_artifact_missing_block(self):
        chains = chain.load_chains(self.root)
        _, manifest_path = chain.create_chain_run(
            self.root,
            chains[0],
            outputs_root=self.root / "outputs",
        )
        self.assertIsNone(
            chain.record_artifact(manifest_path, "nope", "anything")
        )

    def test_project_requirement_explicit(self):
        chains = chain.load_chains(self.root)
        for c in chains:
            c["project"] = "required"
        self.assertEqual(
            chain.project_requirement(chains[0]), "required"
        )

    def test_project_requirement_inferred_from_workflow_block(self):
        # 无 project 字段，但含 workflow 块 → required
        c = {"blocks": [{"type": "workflow", "name": "bugfix"}]}
        self.assertEqual(chain.project_requirement(c), "required")

    def test_project_requirement_none_when_skill_only(self):
        c = {"blocks": [{"type": "skill", "name": "publish"}]}
        self.assertEqual(chain.project_requirement(c), "none")

    def test_project_requirement_none_overrides(self):
        c = {"project": "none", "blocks": [{"type": "workflow", "name": "bugfix"}]}
        self.assertEqual(chain.project_requirement(c), "none")


class TestBuiltinMrFeedbackChain(unittest.TestCase):
    """P101：内置链 mr-feedback-fix 必须保持「无 workspace 可用」。

    设计要点（不能回归）：
    - project 必须是显式 optional —— 否则被「含 workflow/command 块 → required」
      的推断拉成 required，日常 bugfix（无 workspace）会被向导强制索取项目；
    - 块必须全为 skill（workflow/command 块既会触发上述推断，又需要注入 Project ID）。
    """

    def setUp(self):
        self.root = Path(__file__).resolve().parents[2]

    def _chain(self):
        chains = chain.load_chains(self.root)
        found = [c for c in chains if c.get("name") == "mr-feedback-fix"]
        self.assertEqual(len(found), 1, f"内置链缺失或重名: {[c.get('name') for c in chains]}")
        return found[0]

    def test_project_is_optional_not_inferred_required(self):
        c = self._chain()
        self.assertEqual(c.get("project"), "optional")
        self.assertEqual(chain.project_requirement(c), "optional")

    def test_all_blocks_are_skills(self):
        c = self._chain()
        types = [b.get("type") for b in c["blocks"]]
        self.assertEqual(types, ["skill", "skill", "skill"], types)

    def test_pipeline_order_is_read_confirm_fix_reply(self):
        c = self._chain()
        names = [b.get("name") for b in c["blocks"]]
        self.assertEqual(names, ["mr-feedback", "bugfix", "codeup-submit-mr"], names)


class TestMrFeedbackChainComposes(unittest.TestCase):
    """P101：链不仅“能加载”，还要能**真的组装成可执行 prompt**（不启动 agent）。

    背景：P101 的形态 A2 = “一条链 + 3 个 skill 块”。本轮真机验证为**只读模式**，
    不能启动 agent（一旦启动就会进入修复/写入），故用渲染级验证补上链腿：
    - 逐块渲染 skill prompt（chain_launcher._render_skill_prompt）非空且携带 task；
    - 建链运行上下文 → chain-manifest.yaml 落在 outputs/chain/…（用临时 outputs 根）。
    """

    def setUp(self):
        self.root = Path(__file__).resolve().parents[2]
        from cli.services import chain_launcher
        self.launcher = chain_launcher
        self.chain = [
            c for c in chain.load_chains(self.root) if c.get("name") == "mr-feedback-fix"
        ][0]

    def test_every_block_renders_a_prompt_carrying_its_task(self):
        for b in self.chain["blocks"]:
            task = (b.get("args") or {}).get("task", "")
            prompt = self.launcher._render_skill_prompt(self.root, b["name"], task)
            self.assertTrue(prompt.strip(), f"块 {b['name']} 渲染为空")
            self.assertIn(b["name"], prompt)
            self.assertIn(task, prompt)

    def test_t6_default_outputs_root_comes_from_environment_paths(self):
        """不传 outputs_root 时，落点必须由 environment.paths() 单一来源给出。"""

        from cli.services import environment

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            run_dir, _manifest = chain.create_chain_run(root, self.chain, desc="unit-test")
            expected_root = environment.paths(root)["outputs_root"]
            self.assertEqual(expected_root.name, "_artifacts")
            self.assertEqual(run_dir.parent.parent, expected_root)

    def test_chain_run_creates_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir, manifest = chain.create_chain_run(
                self.root, self.chain, outputs_root=Path(tmp), desc="unit-test"
            )
            self.assertTrue(manifest.exists(), manifest)
            text = manifest.read_text(encoding="utf-8")
            for b in self.chain["blocks"]:
                self.assertIn(b["name"], text)
            self.assertTrue(str(run_dir).startswith(tmp))


class TestChainLaunchEnvironmentPassthrough(unittest.TestCase):
    """ISSUE-20261022-01: chain 路径组装 prompt 时 PromptBuilder 必须携带
    wizard 环境（R8：非 local 环境下 {workspace_root} 等占位符不得按默认
    环境解析；与 main.py 的 T6a C2 修复同源）。渲染级验证 —— stub 掉交互
    与构建，只捕获 PromptBuilder 构造参数。
    """

    def _run_chain(self, env_name):
        import tempfile

        from cli.services import chain_launcher

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir(parents=True)
            (root / "config" / "chains.yaml").write_text(
                "version: 1\n"
                "chains:\n"
                "  - name: t-env-chain\n"
                "    label: T\n"
                "    scenario: t\n"
                "    project: none\n"
                "    blocks:\n"
                "      - {type: workflow, name: spec}\n",
                encoding="utf-8",
            )

            captured = {}

            class StubBuilder:
                def __init__(self, root=None, environment=None):
                    captured["environment"] = environment

                def build(self, name, args):
                    return f"BLOCK {name}"

            orig = (
                chain_launcher.PromptBuilder,
                chain_launcher.choose,
                chain_launcher.ask_text,
            )
            chain_launcher.PromptBuilder = StubBuilder
            chain_launcher.choose = lambda *a, **k: 0
            chain_launcher.ask_text = lambda *a, **k: "任务"

            class FakeWizard:
                project = None

            fake = FakeWizard()
            fake.root = root
            if env_name is not None:
                fake.environment_name = env_name

            try:
                result = chain_launcher.run(fake, agent="opencode")
            finally:
                (
                    chain_launcher.PromptBuilder,
                    chain_launcher.choose,
                    chain_launcher.ask_text,
                ) = orig

            return captured, result

    def test_environment_name_is_passed_to_builder(self):
        captured, result = self._run_chain("ci")
        self.assertIsNotNone(result)
        self.assertEqual(captured["environment"], "ci")
        self.assertIn("BLOCK spec", result[0])

    def test_missing_environment_attr_defaults_to_none(self):
        """无 environment_name 属性的调用方回退 None（= 默认环境，向后兼容）。"""
        captured, result = self._run_chain(None)
        self.assertIsNotNone(result)
        self.assertIsNone(captured["environment"])


if __name__ == "__main__":
    unittest.main()
