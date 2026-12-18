#!/usr/bin/env python3
"""`aic capabilities` 只读能力路由测试。

覆盖四类不变量：
1. 派生口径：从既有 SSOT 覆盖 skill/workflow/check/command/hook/gate/main-chain；
2. 条目形状：字段齐全、只存指针、id 全局唯一；
3. 解析语义：id 优先、未知 id 精确拒绝、歧义拒绝、deprecated 不静默映射；
4. 只读约束：无写操作、无第二份清单、确定性派生；以及 CLI 退出码契约。

Run:
    python -m unittest cli.tests.test_capabilities
"""

import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import capabilities  # noqa: E402

MAIN = REPO_ROOT / "cli" / "main.py"


def _run(*args):
    return subprocess.run(
        [sys.executable, str(MAIN), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )


def _kinds(entries):
    counts = {}
    for entry in entries:
        counts[entry["kind"]] = counts.get(entry["kind"], 0) + 1
    return counts


class TestRegistryDerivation(unittest.TestCase):
    """注册表从 SSOT 派生，覆盖面与条目形状。"""

    @classmethod
    def setUpClass(cls):
        cls.entries = capabilities.derive_registry()

    def test_covers_all_ssot_sources(self):

        # 检查项数从生产注册表派生（新增检查器不再连坐本测试，禁止写死个数）。
        sys.path.insert(0, str(REPO_ROOT / "tools"))

        from checks import _entries  # noqa: PLC0415 - 仅本用例需要

        counts = _kinds(self.entries)

        self.assertGreaterEqual(counts.get("skill"), 40)
        self.assertEqual(counts.get("workflow"), 17)
        self.assertEqual(counts.get("check"), len(_entries({}, {})))
        self.assertGreaterEqual(counts.get("command"), 14)
        self.assertEqual(counts.get("hook"), 5)
        self.assertEqual(counts.get("gate"), 4)
        self.assertEqual(counts.get("main-chain"), 5)
        self.assertEqual(counts.get("machine"), 3)

    def test_items_are_pointers_only(self):

        allowed = set(capabilities.REQUIRED_FIELDS)

        for entry in self.entries:
            with self.subTest(entry=entry["id"]):
                self.assertEqual(set(entry), allowed)
                self.assertNotIn("description", entry)
                self.assertNotIn("desc", entry)

    def test_ids_are_globally_unique(self):

        ids = [entry["id"] for entry in self.entries]

        self.assertEqual(len(ids), len(set(ids)))

    def test_derivation_is_deterministic(self):

        again = capabilities.derive_registry()

        self.assertEqual(
            [entry["id"] for entry in self.entries],
            [entry["id"] for entry in again],
        )

    def test_registry_is_derived_not_a_second_manifest(self):

        source = (REPO_ROOT / "cli" / "services" / "capabilities.py").read_text(
            encoding="utf-8"
        )

        for token in ("write_text(", "save_yaml", "mkdir(", "open("):
            with self.subTest(token=token):
                self.assertNotIn(token, source)

    def test_skill_entries_extend_to_catalog(self):

        from cli.services import skill_catalog

        catalog_entries = skill_catalog.capability_entries()
        skill_ids = [entry["id"] for entry in self.entries if entry["kind"] == "skill"]

        self.assertEqual(
            sorted(skill_ids),
            sorted(entry["id"] for entry in catalog_entries),
        )
        self.assertGreaterEqual(len(skill_ids), 41)

    def test_paths_resolve_against_ai_system_root(self):

        errors = capabilities.verify()

        if (REPO_ROOT.parent / "extensions").is_dir():
            self.assertEqual(errors, [])
        else:
            # 干净克隆里 extensions/ 不存在：只要求 ai-system 内指针可解析。
            internal_errors = [e for e in errors if "../" not in e]
            self.assertEqual(internal_errors, [])

    def test_verify_reports_injected_bad_entry(self):

        entries = capabilities.derive_registry()
        entries.append(
            {
                "id": "skill:injected-broken",
                "kind": "skill",
                "entrypoint": "skills/injected-broken/SKILL.md",
                "path": "skills/injected-broken/SKILL.md",
                "status": capabilities.STATUS_AVAILABLE,
                "aliases": ["injected-broken"],
                "evidence_level": capabilities.EVIDENCE_DECLARED,
                "verified_at": None,
            }
        )

        errors = capabilities.verify(entries=entries)

        self.assertTrue(any("skill:injected-broken" in e for e in errors), errors)

    def test_verify_reports_duplicate_id(self):

        entries = capabilities.derive_registry()
        entries.append(dict(entries[0]))

        errors = capabilities.verify(entries=entries)

        self.assertIn(f"duplicate id: {entries[0]['id']}", errors)


class TestQuerySemantics(unittest.TestCase):
    """精确解析：id 优先、零命中拒绝、歧义拒绝、deprecated 不重定向。"""

    def test_query_by_id_returns_unique_entrypoint(self):

        entry = capabilities.find_capability("skill:implement")

        self.assertEqual(entry["id"], "skill:implement")
        self.assertEqual(entry["entrypoint"], "skills/implement/SKILL.md")

    def test_query_by_unique_alias(self):

        entry = capabilities.find_capability("implement")

        self.assertEqual(entry["id"], "skill:implement")

    def test_unknown_id_is_rejected_without_guess(self):

        with self.assertRaises(capabilities.UnknownCapability):
            capabilities.find_capability("foo:bar")

    def test_ambiguous_alias_is_rejected(self):

        with self.assertRaises(capabilities.AmbiguousCapability) as caught:
            capabilities.find_capability("review")

        ids = sorted(match["id"] for match in caught.exception.matches)

        self.assertEqual(ids, ["skill:review", "workflow:review"])

    def test_deprecated_entry_is_not_silently_remapped(self):

        entries = [
            {
                "id": "workflow:old-flow",
                "kind": "workflow",
                "entrypoint": "workflows/old-flow.md",
                "path": "workflows/old-flow.md",
                "status": capabilities.STATUS_DEPRECATED,
                "aliases": ["old-flow"],
                "evidence_level": capabilities.EVIDENCE_DECLARED,
                "verified_at": None,
            },
            {
                "id": "workflow:new-flow",
                "kind": "workflow",
                "entrypoint": "workflows/new-flow.md",
                "path": "workflows/new-flow.md",
                "status": capabilities.STATUS_AVAILABLE,
                "aliases": ["new-flow"],
                "evidence_level": capabilities.EVIDENCE_DECLARED,
                "verified_at": None,
            },
        ]

        entry = capabilities.find_capability("workflow:old-flow", entries=entries)

        self.assertEqual(entry["status"], capabilities.STATUS_DEPRECATED)
        self.assertEqual(entry["entrypoint"], "workflows/old-flow.md")
        self.assertNotEqual(entry["entrypoint"], "workflows/new-flow.md")


class TestCliContract(unittest.TestCase):
    """CLI 退出码与输出契约。"""

    def test_list_json_covers_all_items(self):

        proc = _run("capabilities", "list", "--json")

        self.assertEqual(proc.returncode, 0, proc.stderr)

        payload = json.loads(proc.stdout)

        self.assertEqual(payload["count"], len(payload["items"]))
        self.assertGreaterEqual(len(payload["items"]), 100)

        for entry in payload["items"]:
            self.assertEqual(set(entry), set(capabilities.REQUIRED_FIELDS))

    def test_list_kind_filter(self):

        proc = _run("capabilities", "list", "--kind", "skill", "--json")

        self.assertEqual(proc.returncode, 0, proc.stderr)

        items = json.loads(proc.stdout)["items"]

        self.assertGreaterEqual(len(items), 40)
        self.assertTrue(all(entry["kind"] == "skill" for entry in items))

    def test_query_unknown_id_exits_two_without_stdout(self):

        proc = _run("capabilities", "query", "foo:bar")

        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("unknown capability id: foo:bar", proc.stderr)
        self.assertIn("no nearest-match guessing", proc.stderr)

    def test_query_ambiguous_alias_exits_two(self):

        proc = _run("capabilities", "query", "review")

        self.assertEqual(proc.returncode, 2)
        self.assertIn("ambiguous capability token: review", proc.stderr)
        self.assertIn("workflow:review", proc.stderr)

    def test_verify_injected_bad_entry_exits_one_and_names_it(self):

        script = (
            "import sys\n"
            "sys.path.insert(0, '.')\n"
            "from cli.services import capabilities as cap\n"
            "original = cap.derive_registry\n"
            "def patched(*args, **kwargs):\n"
            "    entries = original(*args, **kwargs)\n"
            "    entries.append({'id': 'check:injected-broken', 'kind': 'check',\n"
            "                    'entrypoint': 'tools/checks/no-such-check.py',\n"
            "                    'path': 'tools/checks/no-such-check.py',\n"
            "                    'status': 'available', 'aliases': [],\n"
            "                    'evidence_level': 'declared', 'verified_at': None})\n"
            "    return entries\n"
            "cap.derive_registry = patched\n"
            "sys.exit(cap.main(['verify']))\n"
        )

        proc = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )

        self.assertEqual(proc.returncode, 1)
        self.assertIn("check:injected-broken", proc.stderr)
        self.assertIn("entrypoint not found", proc.stderr)

    def test_skill_list_json_contract(self):

        proc = _run("capabilities", "skill", "list", "--json")

        self.assertEqual(proc.returncode, 0, proc.stderr)

        payload = json.loads(proc.stdout)

        self.assertEqual(payload["version"], 1)
        self.assertEqual(payload["count"], len(payload["items"]))
        self.assertTrue(all("id" in item for item in payload["items"]))

    def test_verify_exits_zero(self):

        if not (REPO_ROOT.parent / "extensions").is_dir():
            self.skipTest("extensions/ absent (clean clone); verify needs external pointers")

        proc = _run("capabilities", "verify")

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("capabilities verified", proc.stdout)


if __name__ == "__main__":
    unittest.main()
