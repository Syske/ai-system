#!/usr/bin/env python3
"""P2-3′：aic card CLI / JSON 原生卡片存储测试。"""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import card_cli, card_store  # noqa: E402


class CardCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tmp.name)
        self.project = "demo"
        self.change = "chg"

    def tearDown(self):
        self.tmp.cleanup()

    def _new(self, title="示例任务", card_id="T-001"):
        return card_store.new_card(
            self.project,
            title,
            change=self.change,
            card_id=card_id,
            root=self.workspace,
        )

    def test_new_creates_json_and_rendered_md_from_json(self):
        card, json_path, md_path = self._new()

        self.assertTrue(json_path.is_file())
        self.assertTrue(md_path.is_file())
        self.assertEqual(json_path.suffix, ".json")
        self.assertEqual(md_path.suffix, ".md")

        on_disk = card_store.read_card(json_path)
        self.assertEqual(
            md_path.read_text(encoding="utf-8"),
            card_store.card_to_md(on_disk),
        )
        self.assertEqual(card_store.render_module().validate_card(on_disk), [])
        self.assertEqual(list(json_path.parent.glob(".*.tmp")), [])
        self.assertEqual(
            card_store.load_schema()["title"],
            "Task Card Intermediate Representation (markdown -> JSON -> markdown)",
        )

    def test_edit_uses_json_source_and_is_idempotent(self):
        _, json_path, md_path = self._new()

        card, _, _ = card_store.edit_card(
            json_path,
            title="改后标题",
            sets=["服务=demo-service"],
        )

        md_first = md_path.read_text(encoding="utf-8")
        self.assertIn("# T-001: 改后标题", md_first)
        self.assertIn("**服务**: demo-service", md_first)
        self.assertEqual(
            md_first,
            card_store.card_to_md(card_store.read_card(json_path)),
        )

        # 相同编辑再执行一次：JSON 与 md 内容应完全稳定（幂等）
        _, _, _ = card_store.edit_card(
            json_path,
            title="改后标题",
            sets=["服务=demo-service"],
        )
        self.assertEqual(md_path.read_text(encoding="utf-8"), md_first)
        self.assertEqual(
            card_store.read_card(json_path)["title"],
            "T-001: 改后标题",
        )

    def test_cli_new_list_show_and_help_contract(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = card_cli.main(
                [
                    "new",
                    "--workspace",
                    str(self.workspace),
                    "--project",
                    self.project,
                    "--change",
                    self.change,
                    "--title",
                    "CLI 任务",
                    "--id",
                    "T-002",
                ]
            )
        self.assertEqual(code, 0)
        self.assertIn("T-002.json", out.getvalue())
        self.assertIn("T-002.md", out.getvalue())

        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(
                card_cli.main(
                    [
                        "list",
                        "--workspace",
                        str(self.workspace),
                        "--project",
                        self.project,
                        "--change",
                        self.change,
                    ]
                ),
                0,
            )
        self.assertIn("T-002", out.getvalue())

        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(
                card_cli.main(
                    [
                        "show",
                        "T-002",
                        "--workspace",
                        str(self.workspace),
                        "--project",
                        self.project,
                        "--change",
                        self.change,
                    ]
                ),
                0,
            )
        shown = json.loads(out.getvalue())
        self.assertEqual(shown["schema_version"], 1)

        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(
                card_cli.main(
                    [
                        "show",
                        "T-002",
                        "--workspace",
                        str(self.workspace),
                        "--project",
                        self.project,
                        "--change",
                        self.change,
                        "--format",
                        "md",
                    ]
                ),
                0,
            )
        self.assertIn("# T-002: CLI 任务", out.getvalue())

    def test_new_with_only_project_creates_project_level_cards(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = card_cli.main(
                [
                    "new",
                    "--workspace",
                    str(self.workspace),
                    "--project",
                    "solo",
                    "--title",
                    "单项目任务",
                ]
            )
        self.assertEqual(code, 0)

        card_dir = self.workspace / "solo" / "tasks" / "cards"
        self.assertTrue((card_dir / "T-001.json").is_file())
        self.assertTrue((card_dir / "T-001.md").is_file())

    def test_bad_json_fails_safe_and_keeps_md(self):
        _, json_path, md_path = self._new()
        original_md = md_path.read_text(encoding="utf-8")
        json_path.write_text("{not-json", encoding="utf-8")

        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = card_cli.main(["edit", str(json_path), "--title", "x"])
        self.assertEqual(code, 2)
        self.assertIn("不是合法 JSON", stderr.getvalue())
        self.assertEqual(md_path.read_text(encoding="utf-8"), original_md)

        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = card_cli.main(["show", str(json_path)])
        self.assertEqual(code, 2)
        self.assertIn("不是合法 JSON", stderr.getvalue())

    def test_bad_schema_json_is_rejected_before_write(self):
        _, json_path, md_path = self._new()
        original_md = md_path.read_text(encoding="utf-8")
        card = card_store.read_card(json_path)
        card["blocks"] = "not-a-list"
        json_path.write_text(json.dumps(card), encoding="utf-8")

        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = card_cli.main(["edit", str(json_path), "--title", "x"])
        self.assertEqual(code, 2)
        self.assertIn("校验失败", stderr.getvalue())
        self.assertEqual(md_path.read_text(encoding="utf-8"), original_md)


if __name__ == "__main__":
    unittest.main()
