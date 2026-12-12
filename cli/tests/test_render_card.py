"""test_render_card.py — P2-3 第①步：卡片 JSON schema 与 render-card 无损往返测试。

覆盖：
  * schema 校验：config/card-schema.json 合法、结构完整、block kind 枚举与实现一致、
    轴常量与 tools/checks/task_card.py 对齐；
  * 全量 roundtrip：workspaces/**/tasks/cards/*.md 全部 D 逐字节一致（含无末尾换行、
    以 frontmatter 开头的卡，均纳入统计，不静默豁免）；
  * 派生视图：轴标记卡的完成定义条目数与 contract-eval 轴判据一致；
  * 非卡片 md 不误判；
  * roundtrip 只读、不修改磁盘卡片。
"""

import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "render-card.py"
SCHEMA = REPO / "config" / "card-schema.json"
CARD_GLOB = str(REPO.parent / "workspaces" / "**" / "tasks" / "cards" / "*.md")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rc = _load(TOOL, "render_card_tool")
task_card = _load(REPO / "tools" / "checks" / "task_card.py", "task_card_mod")

# 复刻 tools/contract-eval.py:296-300 的轴计数（用于派生视图对齐断言）
_AXIS_FIELD = re.compile(r"^\*\*[^*\n]+\*\*（\*\*(?P<axis>Code Work|External Work) 轴\*\*）[：:]", re.M)
_FIELD_LINE = re.compile(r"^\*\*[^*\n]+\*\*[：:]", re.M)
_ITEM_OPEN = re.compile(r"^\s*-\s*\[ \]", re.M)
_ITEM_DONE = re.compile(r"^\s*-\s*\[[xX]\]", re.M)


def contract_axis_counts(text, axis="Code Work"):
    """对齐 contract-eval._card_axis_counts：轴块截到下一个轴/字段行，统计 open/done。"""
    counts = {"open": 0, "done": 0}
    cur = None
    for line in text.split("\n"):
        m = _AXIS_FIELD.match(line)
        if m:
            cur = m.group("axis")
            continue
        if _FIELD_LINE.match(line):
            cur = None
            continue
        if cur == axis:
            if _ITEM_OPEN.match(line):
                counts["open"] += 1
            elif _ITEM_DONE.match(line):
                counts["done"] += 1
    return counts["open"] + counts["done"], counts["done"]


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = sorted(glob.glob(CARD_GLOB, recursive=True))
        assert cls.cards, "未发现任何卡片"


class TestSchemaFile(Base):
    def test_schema_is_valid_and_complete(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        for key in ("$schema", "title", "type", "required", "properties", "$defs"):
            self.assertIn(key, schema)
        self.assertEqual(schema["type"], "object")
        props = schema["properties"]
        for key in ("schema_version", "blocks", "fields", "axes",
                    "completion_definition", "external_actions", "stats"):
            self.assertIn(key, props)
        # 字段/条目/轴 定义齐全
        for d in ("block", "field", "item", "axes", "axis", "check_section"):
            self.assertIn(d, schema["$defs"])

    def test_block_kinds_match_schema_enum(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        enum = set(schema["$defs"]["block"]["properties"]["kind"]["enum"])
        self.assertEqual(enum, rc.BLOCK_KINDS)

    def test_axis_constants_and_regex_align_task_card(self):
        # 轴标记常量必须与 tools/checks/task_card.py:58-63 逐字一致
        self.assertEqual(rc.CODE_WORK_MARK, task_card.CODE_WORK_MARK)
        self.assertEqual(rc.EXTERNAL_MARK, task_card.EXTERNAL_MARK)
        # 行为对齐：两者都能命中规范轴行，且都不误命中普通字段行
        code_line = rc.CODE_WORK_MARK + ":"
        ext_line = rc.EXTERNAL_MARK + "："
        plain_line = "**服务**: knowledge-api"
        self.assertTrue(rc.AXIS_FIELD.match(code_line))
        self.assertTrue(task_card.AXIS_FIELD.match(code_line))
        self.assertTrue(rc.AXIS_FIELD.match(ext_line))
        self.assertTrue(task_card.AXIS_FIELD.match(ext_line))
        self.assertIsNone(rc.AXIS_FIELD.match(plain_line))
        self.assertIsNone(task_card.AXIS_FIELD.match(plain_line))


class TestRoundtrip(Base):
    def test_all_cards_byte_identical(self):
        bad = []
        for p in self.cards:
            ok, detail = rc.roundtrip_file(p)
            if not ok:
                bad.append(f"{p}: {detail}")
        self.assertEqual(bad, [], f"存在未逐字节一致的卡片: {bad[:5]}")
        # 暴露统计：全部纳入，不静默跳过
        self.assertGreater(len(self.cards), 200)

    def test_no_final_newline_cards_roundtrip(self):
        nofinal = [p for p in self.cards if not Path(p).read_bytes().endswith(b"\n")]
        self.assertTrue(nofinal, "应存在无末尾换行的卡片（边角样本）")
        for p in nofinal:
            ok, detail = rc.roundtrip_file(p)
            self.assertTrue(ok, f"无末尾换行卡片往返失败 {p}: {detail}")

    def test_frontmatter_first_card_roundtrip(self):
        fm = [p for p in self.cards if Path(p).read_text(encoding="utf-8").split("\n")[0].strip() == "---"]
        self.assertTrue(fm, "应存在以 frontmatter 开头的卡片")
        for p in fm:
            text = Path(p).read_text(encoding="utf-8")
            card = rc.parse_card(text, p)
            self.assertIsInstance(card["frontmatter"], dict)
            self.assertEqual(rc.render_card(card).encode("utf-8"), Path(p).read_bytes())

    def test_bullet_prefixed_field_lines_roundtrip(self):
        # G1：真实 md 风格的 `- **Key**:` 项目符号字段必须逐字节保留。
        text = (
            "# T-901: 子弹字段\n\n"
            "- **Change**: chg\n"
            "- **Status**: ready\n"
            "\n**服务**: demo\n"
        )
        card = rc.parse_card(text, Path(self.cards[0]).parent / "T-901.md")
        self.assertIn("bullet", [b["kind"] for b in card["blocks"]])
        self.assertEqual(rc.render_card(card), text)

    def test_inline_multi_field_row_is_preserved_verbatim(self):
        # G2：行内多字段行（` / ` 分隔）必须逐字节保留，供 edit 就地替换单个字段值。
        text = (
            "# T-902: 行内多字段\n\n"
            "- **Priority**: P1 / **Status**: ready / **前序**: T-001\n"
        )
        card = rc.parse_card(text, Path(self.cards[0]).parent / "T-902.md")
        rendered = rc.render_card(card)
        self.assertEqual(rendered, text)
        self.assertIn("- **Priority**: P1 / **Status**: ready / **前序**: T-001", rendered)

    def test_cli_roundtrip_exit_zero(self):
        r = subprocess.run([sys.executable, str(TOOL), "--roundtrip", "--quiet"],
                           cwd=str(REPO), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("diff=0", r.stdout)

    def test_md_json_md_function_level_exact(self):
        for p in self.cards:
            text = Path(p).read_text(encoding="utf-8")
            card = rc.md_to_json(text, p)
            self.assertEqual([], rc.validate_card(card))
            self.assertEqual(rc.render_card(card), text, p)


class TestSpecBaseline(Base):
    def _card_text(self, baseline=""):
        return (
            "# T-900: 基线测试\n\n"
            "**服务**: demo\n\n"
            "**Spec引用**: openspec/spec.md\n\n"
            f"{baseline}"
            "**证据等级**: E1\n"
        )

    def test_parse_collects_baseline_and_render_is_byte_exact(self):
        line = f"**Spec 基线**: openspec/spec.md @ {'b' * 64} (2026-12-11T00:00:00Z)\n\n"
        text = self._card_text(line)
        card = rc.parse_card(text, "T-900.md")
        self.assertEqual(
            card["frontmatter"]["spec_baseline"],
            {
                "path": "openspec/spec.md",
                "sha256": "b" * 64,
                "frozen_at": "2026-12-11T00:00:00Z",
            },
        )
        self.assertEqual(rc.render_card(card), text)

    def test_no_baseline_is_not_injected(self):
        text = self._card_text()
        card = rc.parse_card(text, "T-900.md")
        self.assertNotIn("spec_baseline", card.get("frontmatter") or {})
        self.assertEqual(rc.render_card(card), text)


class TestContractFields(Base):
    def _text(self):
        return (
            "# T-901: 合同字段测试\n\n"
            "**服务**: demo\n\n"
            "**Spec引用**: openspec/spec.md\n\n"
            f"**Spec 基线**: openspec/spec.md @ {'c' * 64}\n\n"
            "**证据等级**: E1\n"
        )

    def _assert_schema_contract_arrays(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        props = schema["properties"]["frontmatter"]["properties"]
        for key in ("in_scope", "out_of_scope", "verify"):
            self.assertEqual(props[key]["type"], "array")
            self.assertEqual(props[key]["items"], {"type": "string"})
            self.assertNotIn("required", props[key])

    def test_schema_contract_arrays_are_optional(self):
        self._assert_schema_contract_arrays()
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        self.assertNotIn("in_scope", schema["required"])
        self.assertNotIn("out_of_scope", schema["required"])
        self.assertNotIn("verify", schema["required"])

    def test_parse_and_render_contract_lines_are_byte_exact(self):
        text = self._text().replace(
            "**证据等级**: E1\n",
            "**In Scope**: a.py, b.py\n"
            "**Out of Scope**: x.py\n"
            "**Verify**: pytest -q, make check\n\n"
            "**证据等级**: E1\n",
        )
        card = rc.parse_card(text, "T-901.md")
        self.assertEqual(card["frontmatter"]["in_scope"], ["a.py", "b.py"])
        self.assertEqual(card["frontmatter"]["out_of_scope"], ["x.py"])
        self.assertEqual(card["frontmatter"]["verify"], ["pytest -q", "make check"])
        self.assertEqual(rc.render_card(card), text)

    def test_render_injects_contract_lines_after_spec_baseline(self):
        card = rc.parse_card(self._text(), "T-901.md")
        card["frontmatter"] = {
            "in_scope": ["a.py", "b.py"],
            "out_of_scope": ["x.py"],
            "verify": ["pytest -q"],
        }
        rendered = rc.render_card(card)
        baseline = rendered.index("**Spec 基线**:")
        in_scope = rendered.index("**In Scope**: a.py, b.py")
        out_scope = rendered.index("**Out of Scope**: x.py")
        verify = rendered.index("**Verify**: pytest -q")
        evidence = rendered.index("**证据等级**:")
        self.assertLess(baseline, in_scope)
        self.assertLess(in_scope, out_scope)
        self.assertLess(out_scope, verify)
        self.assertLess(verify, evidence)

    def test_no_contract_fields_is_unchanged(self):
        text = self._text()
        card = rc.parse_card(text, "T-901.md")
        self.assertNotIn("in_scope", card.get("frontmatter") or {})
        self.assertEqual(rc.render_card(card), text)


class TestAcceptanceResults(Base):
    def _text(self, results_section=""):
        return (
            "# T-902: 验收结果测试\n\n"
            "**服务**: demo\n\n"
            "**验收标准**:\n"
            "- [ ] Given demo When 执行 Then 通过\n\n"
            f"{results_section}"
            "**证据等级**: E2\n"
        )

    def test_schema_acceptance_results_optional_object_array(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        prop = schema["properties"]["acceptance_results"]
        self.assertEqual(prop["type"], "array")
        item = prop["items"]
        self.assertEqual(item["required"], ["criterion", "status"])
        self.assertEqual(item["properties"]["status"]["enum"],
                         ["passed", "failed", "pending"])
        self.assertEqual(item["properties"]["criterion"]["type"], "string")
        self.assertEqual(item["properties"]["evidence"]["type"], "string")
        self.assertNotIn("acceptance_results", schema["required"])

    def test_parse_and_render_acceptance_results_byte_exact(self):
        section = (
            "**验收结果**:\n"
            "- 验收项A — passed；证据：pytest 输出\n"
            "- 验收项B — pending；证据：\n\n"
        )
        text = self._text(section)
        card = rc.parse_card(text, "T-902.md")
        self.assertEqual(card["acceptance_results"], [
            {"criterion": "验收项A", "status": "passed", "evidence": "pytest 输出"},
            {"criterion": "验收项B", "status": "pending", "evidence": ""},
        ])
        self.assertEqual(rc.render_card(card), text)

    def test_render_injects_acceptance_results_only_when_present(self):
        card = rc.parse_card(self._text(), "T-902.md")
        self.assertEqual(card["acceptance_results"], [])
        self.assertEqual(rc.render_card(card), self._text())

        card["acceptance_results"] = [
            {"criterion": "验收项A", "status": "passed", "evidence": "ok"},
        ]
        rendered = rc.render_card(card)
        self.assertIn("**验收结果**:", rendered)
        self.assertIn("- 验收项A — passed；证据：ok", rendered)
        criteria = rendered.index("**验收标准**:")
        results = rendered.index("**验收结果**:")
        evidence = rendered.index("**证据等级**:")
        self.assertLess(criteria, results)
        self.assertLess(results, evidence)


class TestNonCard(Base):
    def test_non_card_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "note.md"
            p.write_text("Just a plain prose note.\nNo card structure here.\n", encoding="utf-8")
            self.assertFalse(rc.is_card(p, p.read_text(encoding="utf-8")))
            with self.assertRaises(rc.NotACardError):
                rc.md_to_json(p.read_text(encoding="utf-8"), p)
            r = subprocess.run([sys.executable, str(TOOL), "--md-to-json", str(p)],
                               cwd=str(REPO), capture_output=True, text=True)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_all_real_cards_recognized(self):
        for p in self.cards:
            self.assertTrue(rc.is_card(p, Path(p).read_text(encoding="utf-8")), p)


class TestDerivedViews(Base):
    def test_code_work_parity_with_contract_eval(self):
        marker_cards = 0
        for p in self.cards:
            text = Path(p).read_text(encoding="utf-8")
            card = rc.parse_card(text, p)
            cw = card["axes"]["code_work"]
            if not cw["present"] or cw["source"] != "marker":
                continue
            marker_cards += 1
            expected = contract_axis_counts(text, "Code Work")
            mine = (len(cw["items"]), sum(1 for it in cw["items"] if it["checked"]))
            self.assertEqual(mine, expected, f"轴判据不一致: {p}")
        self.assertGreater(marker_cards, 0, "应存在使用 Code Work 轴标记的卡片")

    def test_axis_source_distinguishes_marker_and_key(self):
        sources = set()
        for p in self.cards:
            card = rc.parse_card(Path(p).read_text(encoding="utf-8"), p)
            if card["axes"]["code_work"]["present"]:
                sources.add(card["axes"]["code_work"]["source"])
        # marker=模板轴标记；key=历史卡按『完成定义』字段名推断，两者都要能识别
        self.assertIn("marker", sources)
        self.assertIn("key", sources)

    def test_items_have_id_and_type(self):
        found = 0
        for p in self.cards:
            card = rc.parse_card(Path(p).read_text(encoding="utf-8"), p)
            for section in card["quality_checklist"]:
                for it in section["items"]:
                    if it["item_id"]:
                        self.assertRegex(it["item_id"], r"^C-\d+$")
                        self.assertIsNotNone(it["type"])
                        found += 1
        self.assertGreater(found, 0, "应能从行尾解析出 (C-nn) [type]")

    def test_validate_detects_bad_kind(self):
        card = rc.parse_card(Path(self.cards[0]).read_text(encoding="utf-8"), self.cards[0])
        self.assertEqual(rc.validate_card(card), [])
        bad = json.loads(json.dumps(card))
        bad["blocks"][0]["kind"] = "not-a-kind"
        self.assertTrue(rc.validate_card(bad))


class TestNoWrites(Base):
    def test_roundtrip_does_not_modify_cards(self):
        sample = self.cards[:8]
        before = {p: (Path(p).read_bytes(), os.stat(p).st_mtime_ns) for p in sample}
        for p in sample:
            rc.roundtrip_file(p)
            rc.render_card(rc.parse_card(Path(p).read_text(encoding="utf-8"), p))
        for p in sample:
            data, mtime = Path(p).read_bytes(), os.stat(p).st_mtime_ns
            self.assertEqual(data, before[p][0], f"roundtrip 改动了文件内容: {p}")
            self.assertEqual(mtime, before[p][1], f"roundtrip 改动了文件 mtime: {p}")


if __name__ == "__main__":
    unittest.main()
