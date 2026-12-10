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


if __name__ == "__main__":
    unittest.main()
