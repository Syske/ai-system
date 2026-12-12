#!/usr/bin/env python3
"""P2-3′：aic card CLI / JSON 原生卡片存储测试。"""

import io
import json
import os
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

    def test_new_contract_fields_write_frontmatter_and_fixed_lines(self):
        spec = self._spec("v-contract\n")
        card, json_path, md_path = card_store.new_card(
            self.project, "合同字段", change=self.change, card_id="T-020",
            root=self.workspace, spec=str(spec),
            in_scope=["cli/a.py", "cli/b.py"],
            out_of_scope=["tools/contract-eval.py"],
            verify=["pytest cli/tests -q", "python3 tools/check.py"],
        )
        self.assertEqual(card["frontmatter"]["in_scope"], ["cli/a.py", "cli/b.py"])
        self.assertEqual(card["frontmatter"]["out_of_scope"], ["tools/contract-eval.py"])
        self.assertEqual(card["frontmatter"]["verify"],
                         ["pytest cli/tests -q", "python3 tools/check.py"])

        md = md_path.read_text(encoding="utf-8")
        ref = md.index("**Spec引用**:")
        baseline = md.index("**Spec 基线**:")
        in_scope = md.index("**In Scope**: cli/a.py, cli/b.py")
        out_scope = md.index("**Out of Scope**: tools/contract-eval.py")
        verify = md.index("**Verify**: pytest cli/tests -q, python3 tools/check.py")
        self.assertLess(ref, baseline)
        self.assertLess(baseline, in_scope)
        self.assertLess(in_scope, out_scope)
        self.assertLess(out_scope, verify)

        on_disk = card_store.read_card(json_path)
        self.assertEqual(md, card_store.card_to_md(on_disk))

    def test_edit_contract_lists_replace_entire_list_and_preserve_others(self):
        _, json_path, md_path = card_store.new_card(
            self.project, "合同编辑", change=self.change, card_id="T-021",
            root=self.workspace,
            in_scope=["a.py"], out_of_scope=["x.py"], verify=["make"],
        )
        card, _, _ = card_store.edit_card(json_path, in_scope=["z.py", "y.py"])
        self.assertEqual(card["frontmatter"]["in_scope"], ["z.py", "y.py"])
        self.assertEqual(card["frontmatter"]["out_of_scope"], ["x.py"])
        self.assertEqual(card["frontmatter"]["verify"], ["make"])
        md = md_path.read_text(encoding="utf-8")
        self.assertIn("**In Scope**: z.py, y.py", md)
        self.assertNotIn("**In Scope**: a.py", md)

        card, _, _ = card_store.edit_card(json_path, out_of_scope=[])
        self.assertNotIn("out_of_scope", card["frontmatter"])
        self.assertNotIn("**Out of Scope**", md_path.read_text(encoding="utf-8"))

    def test_contract_flags_in_help(self):
        parser = card_cli.build_parser()
        subparsers = next(a for a in parser._actions if a.dest == "command")
        for name in ("new", "edit"):
            help_text = subparsers.choices[name].format_help()
            self.assertIn("--in-scope", help_text)
            self.assertIn("--out-of-scope", help_text)
            self.assertIn("--verify", help_text)

    def test_empty_contract_value_exits_2_and_keeps_card_unchanged(self):
        _, json_path, md_path = self._new()
        original_md = md_path.read_text(encoding="utf-8")
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = card_cli.main([
                "edit", str(json_path), "--in-scope", "",
            ])
        self.assertEqual(code, 2)
        self.assertIn("空值", stderr.getvalue())
        self.assertEqual(md_path.read_text(encoding="utf-8"), original_md)
        self.assertNotIn("in_scope", card_store.read_card(json_path)["frontmatter"] or {})

    def test_edit_acceptance_results_replace_whole_group_and_show(self):
        _, json_path, md_path = self._new(card_id="T-030")
        out = io.StringIO()
        with redirect_stdout(out):
            code = card_cli.main([
                "edit", str(json_path),
                "--acceptance-result", "验收项A|passed|pytest 证明",
                "--acceptance-result", "验收项B|pending|",
            ])
        self.assertEqual(code, 0, out.getvalue())
        card = card_store.read_card(json_path)
        self.assertEqual(card["acceptance_results"], [
            {"criterion": "验收项A", "status": "passed", "evidence": "pytest 证明"},
            {"criterion": "验收项B", "status": "pending", "evidence": ""},
        ])
        md = md_path.read_text(encoding="utf-8")
        self.assertIn("**验收结果**:", md)
        self.assertIn("- 验收项A — passed；证据：pytest 证明", md)
        self.assertLess(md.index("**验收标准**:"), md.index("**验收结果**:"))

        # 整组替换：只留下新的一条
        self.assertEqual(card_cli.main([
            "edit", str(json_path),
            "--acceptance-result", "验收项C|failed|证据含|竖线",
        ]), 0)
        card = card_store.read_card(json_path)
        self.assertEqual(card["acceptance_results"], [
            {"criterion": "验收项C", "status": "failed", "evidence": "证据含|竖线"},
        ])

        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(card_cli.main(["show", str(json_path)]), 0)
        shown = json.loads(out.getvalue())
        self.assertEqual(shown["acceptance_results"][0]["criterion"], "验收项C")

        # clear 删除段与顶层字段
        self.assertEqual(card_cli.main([
            "edit", str(json_path), "--clear-acceptance-results",
        ]), 0)
        self.assertNotIn("acceptance_results", card_store.read_card(json_path))
        self.assertNotIn("**验收结果**:", md_path.read_text(encoding="utf-8"))

    def test_acceptance_result_help_and_invalid_values_fail_safe(self):
        parser = card_cli.build_parser()
        subparsers = next(a for a in parser._actions if a.dest == "command")
        edit_help = subparsers.choices["edit"].format_help()
        self.assertIn("--acceptance-result", edit_help)
        self.assertIn("--clear-acceptance-results", edit_help)

        _, json_path, md_path = self._new(card_id="T-031")
        original = md_path.read_text(encoding="utf-8")
        for bad in ("验收项A|unknown|证据", "缺少分隔符"):
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = card_cli.main([
                    "edit", str(json_path), "--acceptance-result", bad,
                ])
            self.assertEqual(code, 2, bad)
            self.assertIn("acceptance-result", stderr.getvalue())
            self.assertEqual(md_path.read_text(encoding="utf-8"), original)
            self.assertFalse(card_store.read_card(json_path).get("acceptance_results"))

    def _spec(self, content="spec-v1\n"):
        path = self.workspace / "openspec" / "spec.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def _expected_sha(self, path):
        import hashlib

        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_new_with_spec_writes_baseline_after_spec_reference(self):
        spec = self._spec("spec-v1\n")
        _, json_path, md_path = card_store.new_card(
            self.project, "带基线", change=self.change, card_id="T-010",
            root=self.workspace, spec=str(spec),
        )
        card = card_store.read_card(json_path)
        baseline = card["frontmatter"]["spec_baseline"]
        expected_path = Path(os.path.relpath(spec.resolve(), card_store.REPO)).as_posix()
        self.assertEqual(baseline["path"], expected_path)
        self.assertFalse(os.path.isabs(baseline["path"]))
        self.assertEqual(baseline["sha256"], self._expected_sha(spec))

        md = md_path.read_text(encoding="utf-8")
        self.assertIn(f"**Spec 基线**: {expected_path} @ {baseline['sha256']}", md)
        ref = md.index("**Spec引用**:")
        base = md.index("**Spec 基线**:")
        self.assertLess(ref, base)
        self.assertIn("\n", md[ref:base])

    def test_new_without_spec_does_not_emit_baseline_field(self):
        _, _, md_path = self._new()
        md = md_path.read_text(encoding="utf-8")
        self.assertNotIn("**Spec 基线**", md)
        self.assertNotIn("**Spec引用**", md)

    def test_edit_spec_recomputes_baseline_and_render_roundtrip(self):
        spec = self._spec("v1\n")
        _, json_path, md_path = self._new()
        card, _, _ = card_store.edit_card(json_path, spec=str(spec))
        first = self._expected_sha(spec)
        self.assertEqual(card["frontmatter"]["spec_baseline"]["sha256"], first)
        self.assertIn(first, md_path.read_text(encoding="utf-8"))

        spec.write_text("v2\n", encoding="utf-8")
        card, _, _ = card_store.edit_card(json_path, spec=str(spec))
        self.assertEqual(card["frontmatter"]["spec_baseline"]["sha256"], self._expected_sha(spec))
        self.assertIn(self._expected_sha(spec), md_path.read_text(encoding="utf-8"))

    def test_list_stale_reports_missing_and_mismatch_but_skips_plain_cards(self):
        spec = self._spec("v1\n")
        card_store.new_card(
            self.project, "带基线", change=self.change, card_id="T-011",
            root=self.workspace, spec=str(spec),
        )
        self._new(title="无基线", card_id="T-012")

        spec.unlink()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(
                card_cli.main([
                    "list", "--stale", "--workspace", str(self.workspace),
                    "--project", self.project, "--change", self.change,
                ]),
                0,
            )
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("T-011", lines[0])
        self.assertTrue(lines[0].endswith("\tmissing"))
        self.assertNotIn("T-012", out.getvalue())

        spec.write_text("changed\n", encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(
                card_cli.main([
                    "list", "--stale", "--workspace", str(self.workspace),
                    "--project", self.project, "--change", self.change,
                ]),
                0,
            )
        self.assertIn("T-011", out.getvalue())
        self.assertIn("\tmismatch", out.getvalue())

    def test_list_stale_no_cards_directory_is_not_an_error(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = card_cli.main([
                "list", "--stale", "--workspace", str(self.workspace),
                "--project", "absent", "--change", "nope",
            ])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), "no cards\n")

    def test_spec_baseline_rendered_from_json_with_optional_frozen_at(self):
        _, json_path, md_path = self._new()
        card = card_store.read_card(json_path)
        card["frontmatter"] = {
            "spec_baseline": {
                "path": "openspec/spec.md",
                "sha256": "a" * 64,
                "frozen_at": "2026-12-11T00:00:00Z",
            }
        }
        json_path.write_text(json.dumps(card), encoding="utf-8")
        card_store.write_card(card, json_path, md_path)
        md = md_path.read_text(encoding="utf-8")
        self.assertIn(
            f"**Spec 基线**: openspec/spec.md @ {'a' * 64} (2026-12-11T00:00:00Z)",
            md,
        )

    def test_missing_spec_file_exits_2_without_writing(self):
        missing = self.workspace / "no-such-spec.md"
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = card_cli.main([
                "new", "--workspace", str(self.workspace),
                "--project", self.project, "--change", self.change,
                "--title", "缺文件", "--id", "T-013", "--spec", str(missing),
            ])
        self.assertEqual(code, 2)
        self.assertIn("spec 文件不存在", stderr.getvalue())
        card_dir = self.workspace / self.project / "openspec" / "changes" / self.change / "tasks" / "cards"
        self.assertFalse((card_dir / "T-013.json").exists())
        self.assertFalse((card_dir / "T-013.md").exists())

    def test_show_exposes_spec_baseline(self):
        spec = self._spec("v-show\n")
        card_store.new_card(
            self.project, "展示基线", change=self.change, card_id="T-014",
            root=self.workspace, spec=str(spec),
        )
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(
                card_cli.main([
                    "show", "T-014", "--workspace", str(self.workspace),
                    "--project", self.project, "--change", self.change,
                ]),
                0,
            )
        shown = json.loads(out.getvalue())
        self.assertEqual(
            shown["frontmatter"]["spec_baseline"]["sha256"],
            self._expected_sha(spec),
        )
class BulletFieldEditTest(unittest.TestCase):
    """G1/G2/G4：`- **Key**:` 项目符号字段、行内多字段行、新卡 Status、键名提示。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _raw_card(self, card_id, body_lines):
        md_path = self.workspace / "cards" / f"{card_id}.md"
        md_path.parent.mkdir(parents=True, exist_ok=True)
        text = "\n".join(
            [f"# {card_id}: 演练卡", ""] + list(body_lines) + ["", "**服务**: demo", ""]
        )
        card = card_store.md_to_card(text, md_path)
        json_path = md_path.with_suffix(".json")
        card_store.write_card(card, json_path, md_path)
        return json_path, md_path

    def _assert_roundtrip_identical(self, md_path):
        identical, detail = card_store.render_module().roundtrip_file(md_path)
        self.assertTrue(identical, detail)
        self.assertEqual(detail, "identical")

    def test_new_card_has_bullet_status_line_and_show_reads_it(self):
        _, _, md_path = card_store.new_card(
            "demo", "新卡", change="chg", card_id="T-100", root=self.workspace,
        )
        self.assertIn("- **Status**: ready", md_path.read_text(encoding="utf-8"))

        out = io.StringIO()
        with redirect_stdout(out):
            code = card_cli.main([
                "show", "T-100", "--workspace", str(self.workspace),
                "--project", "demo", "--change", "chg",
            ])
        self.assertEqual(code, 0)
        shown = json.loads(out.getvalue())
        self.assertIn("- **Status**: ready", json.dumps(shown, ensure_ascii=False))
        self.assertEqual(
            md_path.read_text(encoding="utf-8"),
            card_store.card_to_md(card_store.read_card(md_path.with_suffix(".json"))),
        )

    def test_edit_bullet_status_rerenders_md_and_json_and_roundtrips(self):
        json_path, md_path = self._raw_card("T-101", ["- **Status**: ready"])

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = card_cli.main(["edit", str(json_path), "--set", "Status=done"])
        self.assertEqual(code, 0)

        md = md_path.read_text(encoding="utf-8")
        self.assertIn("- **Status**: done", md)
        self.assertNotIn("ready", md)
        self.assertEqual(
            md,
            card_store.card_to_md(card_store.read_card(json_path)),
        )
        on_disk = card_store.read_card(json_path)
        self.assertIn("- **Status**: done", json.dumps(on_disk, ensure_ascii=False))
        self.assertEqual(card_store.render_module().validate_card(on_disk), [])
        self._assert_roundtrip_identical(md_path)

    def test_edit_inline_multi_field_row_replaces_only_target_field(self):
        json_path, md_path = self._raw_card(
            "T-102", ["- **Priority**: P1 / **Status**: ready / **前序**: T-001"],
        )

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = card_cli.main(["edit", str(json_path), "--set", "Status=done"])
        self.assertEqual(code, 0)

        expected = "- **Priority**: P1 / **Status**: done / **前序**: T-001"
        self.assertIn(expected, md_path.read_text(encoding="utf-8"))
        self.assertIn(
            expected,
            json.dumps(card_store.read_card(json_path), ensure_ascii=False),
        )
        self._assert_roundtrip_identical(md_path)

    def test_edit_inline_row_without_separator_is_refused(self):
        json_path, md_path = self._raw_card(
            "T-103", ["- **Status**: ready **Priority**: P1"],
        )
        original = md_path.read_text(encoding="utf-8")

        stderr = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(stderr):
            code = card_cli.main(["edit", str(json_path), "--set", "Status=done"])
        self.assertEqual(code, 2)
        self.assertIn("拒绝编辑", stderr.getvalue())
        self.assertEqual(md_path.read_text(encoding="utf-8"), original)

    def test_edit_duplicate_field_is_ambiguous_and_refused(self):
        json_path, md_path = self._raw_card(
            "T-104", ["- **Status**: ready", "- **Status**: ready"],
        )
        original = md_path.read_text(encoding="utf-8")

        stderr = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(stderr):
            code = card_cli.main(["edit", str(json_path), "--set", "Status=done"])
        self.assertEqual(code, 2)
        self.assertIn("歧义", stderr.getvalue())
        self.assertIn("2 处", stderr.getvalue())
        self.assertEqual(md_path.read_text(encoding="utf-8"), original)

    def test_edit_unknown_key_hints_available_keys(self):
        json_path, md_path = self._raw_card("T-105", ["- **Status**: ready"])

        stderr = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(stderr):
            code = card_cli.main(["edit", str(json_path), "--set", "status=done"])
        self.assertEqual(code, 2)
        message = stderr.getvalue()
        self.assertIn("可用键", message)
        self.assertIn("Status", message)
        self.assertIn("区分大小写", message)
        self.assertIn("- **Status**: ready", md_path.read_text(encoding="utf-8"))

    def test_edit_anchored_field_style_unchanged(self):
        json_path, md_path = self._raw_card(
            "T-106", ["**证据等级**: E1", "- **Status**: ready"],
        )

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = card_cli.main(["edit", str(json_path), "--set", "证据等级=E2"])
        self.assertEqual(code, 0)

        md = md_path.read_text(encoding="utf-8")
        self.assertIn("**证据等级**: E2", md)
        self.assertIn("- **Status**: ready", md)
        self._assert_roundtrip_identical(md_path)


if __name__ == "__main__":
    unittest.main()
