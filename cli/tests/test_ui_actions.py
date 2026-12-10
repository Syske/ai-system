"""ui_actions 的只读数据面测试：技能与链路全部来自配置，不写状态。"""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from cli.services import ui_actions

REPO_ROOT = Path(__file__).resolve().parents[2]


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


class UiActionsTest(unittest.TestCase):
    def _root(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        _write(
            root / "config" / "skill-groups.yaml",
            {
                "version": 1,
                "skill_roots": {"extensions": str(root / "extensions")},
                "groups": [],
            },
        )
        _write(
            root / "config" / "chains.yaml",
            {
                "version": 1,
                "chains": [
                    {
                        "name": "demo-chain",
                        "label": "演示链路",
                        "icon": "D",
                        "scenario": "演示用",
                        "project": "required",
                        "blocks": [
                            {"type": "workflow", "name": "develop"},
                            {"type": "skill", "name": "implement"},
                        ],
                    }
                ],
            },
        )
        # skill_scan 通过 tools/skill_index.py 枚举 ai-system 技能树（单一来源），
        # 夹具因此复制该模块，避免另写一套平行扫描逻辑。
        (root / "tools").mkdir(parents=True, exist_ok=True)
        (root / "tools" / "skill_index.py").write_text(
            (REPO_ROOT / "tools" / "skill_index.py").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        skill_dir = root / "extensions" / "demo-skill"
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text(
            "---\nname: demo-skill\ndescription: 演示技能\n---\n\n# Demo\n",
            encoding="utf-8",
        )
        return root

    def test_skills_come_from_configured_roots(self):
        skills = ui_actions.list_skills(self._root())
        by_name = {skill["name"]: skill for skill in skills}
        # 平台级 ~/.agents/skills（global）与机器环境无关地也可能出现，
        # 这里只断言「配置里登记的来源被扫到」。
        self.assertIn("demo-skill", by_name)
        demo = by_name["demo-skill"]
        self.assertEqual(demo["description"], "演示技能")
        self.assertEqual(demo["source"], "extensions")
        self.assertTrue(demo["path"].endswith("SKILL.md"))

    def test_chains_come_from_config(self):
        chains = ui_actions.list_chains(self._root())
        self.assertEqual(len(chains), 1)
        chain = chains[0]
        self.assertEqual(chain["name"], "demo-chain")
        self.assertEqual(chain["label"], "演示链路")
        self.assertEqual(chain["project"], "required")
        self.assertEqual(
            chain["blocks"],
            [
                {"type": "workflow", "name": "develop"},
                {"type": "skill", "name": "implement"},
            ],
        )

    def test_snapshot_returns_both_lists(self):
        data = ui_actions.snapshot(self._root())
        self.assertEqual(set(data), {"skills", "chains"})
        self.assertIn("demo-skill", [skill["name"] for skill in data["skills"]])
        self.assertEqual(len(data["chains"]), 1)

    def test_missing_configs_yield_empty_chains_and_list(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.assertEqual(ui_actions.list_chains(root), [])
        # 平台级 global 技能目录不属于本仓配置，这里只断言返回列表且不含夹具技能。
        self.assertIsInstance(ui_actions.list_skills(root), list)
        self.assertNotIn(
            "demo-skill",
            [skill["name"] for skill in ui_actions.list_skills(root)],
        )

    def test_real_repo_skills_and_chains_are_discovered(self):
        skills = ui_actions.list_skills(REPO_ROOT)
        names = [skill["name"] for skill in skills]
        self.assertIn("implement", names)
        sources = {skill["source"] for skill in skills}
        self.assertIn("core", sources)
        chains = ui_actions.list_chains(REPO_ROOT)
        self.assertTrue(chains)
        raw = yaml.safe_load(
            (REPO_ROOT / "config" / "chains.yaml").read_text(encoding="utf-8")
        )
        self.assertEqual(len(chains), len(raw["chains"]))
        self.assertEqual(
            [chain["name"] for chain in chains],
            [chain["name"] for chain in raw["chains"]],
        )

    def test_data_is_json_serializable_and_writes_no_state(self):
        import json

        def snapshot_files():
            # Python 字节码缓存不算状态写入，只看配置/产物文件。
            return sorted(
                str(p.relative_to(root))
                for p in root.rglob("*")
                if "__pycache__" not in p.parts and p.suffix != ".pyc"
            )

        root = self._root()
        before = snapshot_files()
        data = ui_actions.snapshot(root)
        json.dumps(data, ensure_ascii=False)
        self.assertEqual(before, snapshot_files())


if __name__ == "__main__":
    unittest.main()
