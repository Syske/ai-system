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


if __name__ == "__main__":
    unittest.main()
