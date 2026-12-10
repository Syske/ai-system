"""menu_model 的配置驱动测试：新增命令/字段只改配置即可出现。"""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from cli.services.menu_model import MenuModel

REPO_ROOT = Path(__file__).resolve().parents[2]


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


class MenuModelTest(unittest.TestCase):
    def _root(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        _write(
            root / "config" / "menu.yaml",
            {
                "version": 1,
                "locale": "zh",
                "sections": [
                    {"title": "flow_main", "items": [
                        {"name": "alpha", "kind": "workflow", "icon": "A "},
                        {"name": "beta", "kind": "command", "icon": "B "},
                    ]},
                    {"title": "commands_analysis", "items": [
                        {"name": "gamma", "kind": "command", "icon": "C "},
                    ]},
                ],
                "command_fields": {
                    "alpha": [["Choice Field", False], ["Required Field", True]],
                },
                "default_command_fields": [["Workspace ID", False]],
                "field_choices": {"Choice Field": ["one", "two"]},
                "field_icons": {"Choice Field": "i "},
                "auto_fields": [],
                "multi_select_fields": [],
            },
        )
        _write(
            root / "config" / "i18n" / "zh.yaml",
            {
                "sections": {
                    "flow_main": "开发主链",
                    "commands_analysis": "代码检索",
                },
                "field_notes": {"Choice Field": "选择一项"},
                "option_descriptions": {
                    "Choice Field": {"one": "一号", "two": "二号"}
                },
            },
        )
        return root

    def test_sections_and_items_follow_config(self):
        model = MenuModel(root=self._root()).to_dict()
        self.assertEqual(model["locale"], "zh")
        self.assertEqual(len(model["sections"]), 2)
        self.assertEqual(model["sections"][0]["label"], "开发主链")
        self.assertEqual(
            [i["name"] for i in model["sections"][0]["items"]],
            ["alpha", "beta"],
        )
        self.assertEqual(
            [i["name"] for i in model["sections"][1]["items"]],
            ["gamma"],
        )

    def test_fields_come_from_command_or_default_config(self):
        model = MenuModel(root=self._root()).to_dict()
        alpha = model["sections"][0]["items"][0]
        beta = model["sections"][0]["items"][1]
        self.assertEqual(
            [f["name"] for f in alpha["fields"]],
            ["Choice Field", "Required Field"],
        )
        self.assertTrue(alpha["fields"][1]["required"])
        self.assertEqual(
            [f["name"] for f in beta["fields"]],
            ["Workspace ID"],
        )

    def test_options_and_notes_use_i18n(self):
        model = MenuModel(root=self._root()).to_dict()
        choices = model["sections"][0]["items"][0]["fields"][0]
        self.assertEqual(
            choices["choices"],
            [
                {"value": "one", "label": "一号"},
                {"value": "two", "label": "二号"},
            ],
        )
        self.assertEqual(choices["note"], "选择一项")
        self.assertEqual(choices["icon"], "i ")

    def test_real_menu_sections_are_not_hardcoded(self):
        model = MenuModel(root=REPO_ROOT).to_dict()
        raw = yaml.safe_load(
            (REPO_ROOT / "config" / "menu.yaml").read_text(encoding="utf-8")
        )
        self.assertEqual(len(model["sections"]), len(raw["sections"]))
        names = [
            item["name"]
            for section in model["sections"]
            for item in section["items"]
        ]
        raw_names = [
            item["name"]
            for section in raw["sections"]
            for item in section["items"]
        ]
        self.assertEqual(names, raw_names)


class WorkspaceIdFallbackTest(unittest.TestCase):
    """Workspace ID：静态 choices 优先；为空时回退工作区目录（单一来源）。"""

    def _root(self, workspaces=None, static_choices=None):
        """root 建在 <tmp>/ai-system，使 workspaces_root == <tmp>/workspaces。"""

        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "ai-system"
        data = {
            "version": 1,
            "locale": "zh",
            "sections": [
                {"title": "flow_main", "items": [
                    {"name": "develop", "kind": "workflow", "icon": "D "},
                ]},
            ],
            "command_fields": {
                "develop": [["Workspace ID", True], ["Change ID", False]],
            },
            "default_command_fields": [["Workspace ID", False]],
            "auto_fields": ["Workspace ID"],
            "multi_select_fields": [],
        }
        if static_choices is not None:
            data["field_choices"] = {"Workspace ID": static_choices}
        _write(root / "config" / "menu.yaml", data)
        _write(root / "config" / "i18n" / "zh.yaml", {"sections": {}})
        if workspaces is not None:
            base = Path(tmp.name) / "workspaces"
            base.mkdir(parents=True, exist_ok=True)
            for name in workspaces:
                (base / name).mkdir()
        return root

    def _choices(self, root):
        model = MenuModel(root=root).to_dict()
        fields = model["sections"][0]["items"][0]["fields"]
        return [f for f in fields if f["name"] == "Workspace ID"][0]["choices"]

    def test_missing_workspaces_dir_returns_empty_without_raising(self):
        self.assertEqual(self._choices(self._root()), [])

    def test_workspaces_dir_is_listed_without_reserved_or_hidden(self):
        root = self._root(
            workspaces=["real-one", "archived", "_artifacts", ".hidden", "real-two"]
        )
        self.assertEqual(
            [c["value"] for c in self._choices(root)],
            ["real-one", "real-two"],
        )
        for option in self._choices(root):
            self.assertEqual(option, {"value": option["value"], "label": option["value"]})

    def test_static_choices_win_over_workspace_dirs(self):
        root = self._root(workspaces=["real-one"], static_choices=["configured"])
        self.assertEqual(
            [c["value"] for c in self._choices(root)],
            ["configured"],
        )

    def test_candidates_match_wizard_output_single_source(self):
        from cli.services.wizard.output import WizardOutput

        root = self._root(workspaces=["real-one", "real-two", "archived"])
        expected = WizardOutput._workspace_candidates(
            root.parent / "workspaces"
        )
        self.assertEqual([c["value"] for c in self._choices(root)], expected)

    def test_workspaces_path_unreadable_returns_empty_without_raising(self):
        """workspaces 不是目录（读失败）时不抛异常，菜单仍可渲染。"""

        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "ai-system"
        _write(root / "config" / "menu.yaml", {
            "version": 1,
            "locale": "zh",
            "sections": [
                {"title": "flow_main", "items": [
                    {"name": "develop", "kind": "workflow", "icon": "D "},
                ]},
            ],
            "command_fields": {"develop": [["Workspace ID", True]]},
            "default_command_fields": [["Workspace ID", False]],
            "auto_fields": ["Workspace ID"],
        })
        (Path(tmp.name) / "workspaces").write_text("not a directory", encoding="utf-8")
        self.assertEqual(self._choices(root), [])

    def test_other_fields_choices_unchanged(self):
        """其余字段不受回退影响（逐字段比对静态配置）。"""

        model = MenuModel(root=REPO_ROOT).to_dict()
        raw = yaml.safe_load(
            (REPO_ROOT / "config" / "menu.yaml").read_text(encoding="utf-8")
        )
        configured = raw.get("field_choices") or {}
        seen = set()
        for section in model["sections"]:
            for item in section["items"]:
                for field in item["fields"]:
                    if field["name"] == "Workspace ID":
                        continue
                    seen.add(field["name"])
                    self.assertEqual(
                        [c["value"] for c in field["choices"]],
                        configured.get(field["name"]) or [],
                        field["name"],
                    )
        self.assertTrue(seen)


if __name__ == "__main__":
    unittest.main()
