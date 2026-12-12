#!/usr/bin/env python3
"""第 46 项 capability_refs 检查的语义分层测试。

覆盖：
  * 注册：进入 `_entries()` 与 change 档 `CHANGE_CHECK_NAMES`，且只登记 repo 腿
    （走 t86 派生校验，无硬编码计数）；
  * 正例：真实树 0 WARN，且确实解析到引用（非空跑）；
  * 名字池来自派生注册表（skill / gate / tool 三类池都非空）；
  * 负例：未知 `skill:` / `gate:` / `tool:` 名 → 恰 1 条 WARN，含 `文件:行`；
  * 同一未知名重复出现 → 去重后仍 1 条 WARN（不刷屏）；
  * 四类合法引用形态 → 0 WARN；
  * 无扫描目录 → SKIP；坏 YAML（gate 腿）→ SKIP 不崩；坏 md（非 UTF-8）→ 跳过不崩；
  * 只读：被检文件字节不变、不新增文件；任何情形 0 error。
用合成临时 fixture，不依赖真实文档内容。"""

import contextlib
import hashlib
import io
import pathlib
import re
import sys
import tempfile
import unittest
import unittest.mock

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "cli" / "tests"))

from checks import CHANGE_CHECK_NAMES, _entries  # noqa: E402
from checks import capability_refs  # noqa: E402
from checks.base import Checker  # noqa: E402
from checks.capability_refs import check_capability_refs  # noqa: E402
from check_registry import assert_registry_consistent  # noqa: E402

_POOLS = None


def _real_pools():
    """从真实派生注册表取名字池（与生产同一条派生链路）。"""
    global _POOLS
    if _POOLS is None:
        _POOLS, _ = capability_refs._derive_pools(REPO)
    return _POOLS


class _Base(unittest.TestCase):

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._td.name) / "ai-system"
        (self.root / "workflows").mkdir(parents=True)
        (self.root / "templates" / "prompts").mkdir(parents=True)
        (self.root / "cli" / "commands").mkdir(parents=True)

    def tearDown(self):
        self._td.cleanup()

    def _write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def _check(self, registry=None):
        """跑检查并吞掉 INFO 输出；返回 Checker（附 .output）。"""
        c = Checker()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            check_capability_refs(c, root=str(self.root), registry=registry or _real_pools())
        c.output = buf.getvalue()
        return c

    def _assert_clean(self, c):
        self.assertEqual([], c.errors, "capability_refs 绝不 error")
        self.assertEqual([], c.warnings)


class TestRegistry(unittest.TestCase):

    def setUp(self):
        self.entries = _entries({}, {})
        self.names = [name for name, _ in self.entries]

    def test_registered_and_consistent(self):
        self.assertIn("capability_refs", self.names)
        assert_registry_consistent(self, self.entries)

    def test_registered_in_change_profile_with_repo_leg(self):
        self.assertIn("capability_refs", CHANGE_CHECK_NAMES)
        legs = dict(self.entries)["capability_refs"]
        self.assertEqual({"repo"}, set(legs))

    def test_registry_derives_one_check_entry_per_item(self):
        # 派生断言（无魔法数字）：注册表 check 条目与 _entries() 一一对应，
        # 新检查器自动进入能力路由，不需要任何清单同步。
        from cli.services.capabilities import derive_registry  # noqa: PLC0415

        check_ids = [e["id"] for e in derive_registry() if e["kind"] == "check"]
        self.assertEqual([f"check:{name}" for name in self.names], check_ids)


class TestPools(unittest.TestCase):

    def test_pools_are_derived_from_registry(self):
        pools = _real_pools()
        for kind in ("skill", "gate", "tool"):
            self.assertTrue(pools[kind], f"{kind} 池不应为空")

    def test_pools_cover_known_reference_targets(self):
        pools = _real_pools()
        # skill 池 = skills/ 与 extensions/ 外部能力的 id 后缀 + alias。
        self.assertIn("review", pools["skill"])
        self.assertIn("memory-capture", pools["skill"])
        self.assertIn("wayfinder", pools["skill"])  # main-chain 外部能力也算
        # gate 池来自 config/main-chain-capabilities.yaml 的 gates.develop。
        self.assertIn("format-check", pools["gate"])


class TestRealTree(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        c = Checker()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            check_capability_refs(c, root=str(REPO))
        c.output = buf.getvalue()
        cls.c = c

    def test_zero_warnings_on_current_tree(self):
        self.assertEqual([], self.c.errors)
        self.assertEqual([], self.c.warnings)

    def test_scan_is_not_vacuous(self):
        self.assertRegex(self.c.output, r"扫描 [1-9]\d* 个文档")
        match = re.search(r"解析 (\d+) 条引用", self.c.output)
        self.assertIsNotNone(match, self.c.output)
        self.assertGreater(int(match.group(1)), 0)


class TestUnknownRefs(_Base):

    def test_unknown_skill_prefix_warns_once_with_location(self):
        self._write("workflows/flow.md", "线一\n用 `skill:no-such` 执行\n")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        warn = c.warnings[0]
        self.assertIn("no-such", warn)
        self.assertIn("workflows/flow.md:2", warn)

    def test_unknown_gate_name_warns(self):
        self._write("cli/commands/aic-x.md", "## Steps\n1. 跑 `gate:no-such-gate`\n")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("gate", c.warnings[0])
        self.assertIn("no-such-gate", c.warnings[0])
        self.assertIn("cli/commands/aic-x.md:2", c.warnings[0])

    def test_unknown_tool_name_warns(self):
        self._write("templates/prompts/p.md", "调用 `tool:no-such.py`\n")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("no-such.py", c.warnings[0])
        self.assertIn("templates/prompts/p.md:1", c.warnings[0])

    def test_repeated_unknown_is_deduplicated(self):
        self._write("workflows/a.md", "`skill:ghost`\n")
        self._write("workflows/b.md", "再引 `skill:ghost`\n")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual(1, len(c.warnings), c.warnings)
        self.assertIn("ghost", c.warnings[0])
        self.assertIn("另 1 处", c.warnings[0])


class TestCleanRefs(_Base):

    def test_all_supported_forms_resolve(self):
        self._write(
            "workflows/flow.md",
            "---\nskills: [review]\n---\n"
            "1. 用 `skill:implement` 落地\n"
            "2. 跑 `--skill review` 与 `--skill=contract-maintainer`\n"
            "3. 加载 `memory-capture` skill\n"
            "4. 检查 `gate:format-check`，脚本 `tool:check.py`\n"
            "block:\n"
            "skills:\n"
            "  - spec-updater\n",
        )
        self._assert_clean(self._check())

    def test_path_refs_and_placeholders_are_not_names(self):
        self._write(
            "workflows/flow.md",
            "见 `skills/repository-maintainer/SKILL.md`；"
            "用法 `--skill <name>` 与 `skill({ name: \"<skill-name>\" })`\n",
        )
        self._assert_clean(self._check())

    def test_skill_artifact_flag_is_not_a_skill_ref(self):
        self._write("workflows/flow.md", "`--capability skill-artifact --skill review`\n")
        self._assert_clean(self._check())


class TestSkips(_Base):

    def test_no_scan_targets_skips(self):
        empty = pathlib.Path(self._td.name) / "empty" / "ai-system"
        empty.mkdir(parents=True)
        c = Checker()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            check_capability_refs(c, root=str(empty), registry=_real_pools())
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)
        self.assertTrue(any(item == "capability_refs" for item, _ in c.skips))

    def test_broken_gate_yaml_marks_leg_unavailable(self):
        # 坏 YAML 的 gate 腿判定发生在派生注册表之外：注入一个「注册表可用」
        # 的桩，确认 config 文件解析失败会让 gate 腿整体不可用（SKIP），
        # 而不是把文档里的 gate 引用全判成未知。
        (self.root / "skills").mkdir()
        (self.root / "config").mkdir()
        (self.root / "config" / "main-chain-capabilities.yaml").write_text(
            "gates: [unclosed\n", encoding="utf-8")
        stub = [{
            "id": "skill:review", "kind": "skill", "entrypoint": "skills/review/SKILL.md",
            "aliases": ["review"], "status": "available",
        }]
        with unittest.mock.patch(
                "cli.services.capabilities.derive_registry", return_value=stub):
            pools, problems = capability_refs._derive_pools(self.root)
        self.assertIsNone(pools["gate"], problems)
        self.assertTrue(
            any("main-chain-capabilities.yaml" in p for p in problems), problems)

    def test_unavailable_leg_counts_refs_as_skipped(self):
        self._write("workflows/flow.md", "跑 `gate:format-check` 与 `skill:review`\n")
        c = self._check(registry={"skill": {"review"}, "gate": None, "tool": set()})
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)  # 腿不可用 → 不判未知
        self.assertIn("跳过 1 条引用", c.output)

    def test_unreadable_document_is_skipped(self):
        bad = self.root / "workflows" / "bad.md"
        bad.write_bytes(b"\xff\xfe not utf8")
        self._write("workflows/ok.md", "`skill:review`\n")
        c = self._check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)
        self.assertIn("1 个文档读不出", c.output)


class TestReadOnly(_Base):

    def test_scanned_files_stay_byte_identical(self):
        files = [
            self._write("workflows/flow.md", "`skill:ghost`\n`skill:review`\n"),
            self._write("cli/commands/aic-x.md", "---\nskills: [review]\n---\n"),
        ]
        before = {f: hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
        c = self._check()
        self.assertEqual([], c.errors)
        for path, digest in before.items():
            self.assertEqual(digest, hashlib.sha256(path.read_bytes()).hexdigest())
        snapshot = {p.relative_to(self.root).as_posix() for p in self.root.rglob("*")}
        self.assertEqual(
            {"workflows/flow.md", "cli/commands/aic-x.md", "workflows",
             "templates", "templates/prompts", "cli", "cli/commands"},
            snapshot,
        )
        del c


if __name__ == "__main__":
    unittest.main()
