#!/usr/bin/env python3
"""P117 Skill Catalog / `aic capabilities skill` tests.

Covers §6 V1–V11:
- per-source counts (core 41 / extensions 16 / coolcollege 21 / global optional)
- recursive nested skills (6)
- 4 bare-name ambiguity groups (incl. cross-kind hotfix-test-doc)
- cross-kind dedup (5 main-chain canonical, no duplicate skill: entry)
- find empty → exit 0 + items: []
- show --content JSON shape (content == full SKILL.md text)
- missing source SKIP (clean clone / temp workspace)
- JSON contract, exit codes, deterministic id ordering

Run:
    python -m unittest cli.tests.test_skill_catalog
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import capabilities, skill_catalog, skill_scan  # noqa: E402

MAIN = REPO_ROOT / "cli" / "main.py"
WORKSPACE = REPO_ROOT.parent
EXT_ROOT = WORKSPACE / "extensions"
COOL_ROOT = WORKSPACE / "projects" / "coolcollege-skills" / "skills"


def _run(*args):
    return subprocess.run(
        [sys.executable, str(MAIN), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )


class TestCatalogProjection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = skill_catalog.build_catalog(REPO_ROOT)
        cls.by_id = {item["id"]: item for item in cls.items}

    def test_sorted_by_id_and_deterministic(self):
        ids = [item["id"] for item in self.items]
        self.assertEqual(ids, sorted(ids))
        again = skill_catalog.build_catalog(REPO_ROOT)
        self.assertEqual(ids, [item["id"] for item in again])

    def test_item_fields(self):
        for item in self.items:
            with self.subTest(item=item["id"]):
                for field in (
                    "id",
                    "kind",
                    "name",
                    "source",
                    "path",
                    "entrypoint",
                    "description",
                    "aliases",
                    "triggers",
                    "produces",
                    "artifact_target",
                    "status",
                    "evidence_level",
                    "verified_at",
                ):
                    self.assertIn(field, item)
                self.assertIn(item["kind"], ("skill", "main-chain"))
                self.assertIsInstance(item["triggers"], list)
                self.assertTrue(item["aliases"])

    def test_core_count_is_41(self):
        core = [item for item in self.items if item["source"] == "core"]
        self.assertEqual(len(core), 41)

    def test_per_source_counts(self):
        counts = Counter(item["source"] for item in self.items)
        self.assertEqual(len(self.items), sum(counts.values()))
        if not EXT_ROOT.is_dir():
            self.skipTest("extensions/ absent")
        self.assertEqual(counts.get("extensions"), 16)
        self.assertEqual(
            sum(
                1
                for item in self.items
                if item["source"] == "extensions" and item["kind"] == "main-chain"
            ),
            5,
        )
        if COOL_ROOT.is_dir():
            self.assertEqual(counts.get("coolcollege"), 21)
            self.assertEqual(len(self.items), 79)

    def test_recursive_nested_skills(self):
        if not EXT_ROOT.is_dir():
            self.skipTest("extensions/ absent")
        expected = [
            "skill:extensions:hotfix-test-doc:skills:create",
            "skill:extensions:hotfix-test-doc:skills:update",
            "skill:extensions:tr5:skills:tr5-design",
            "skill:extensions:tr5:skills:tr5-prepare",
            "skill:extensions:tr5:skills:tr5-publish",
            "skill:extensions:tr5:skills:tr5-review",
        ]
        for cid in expected:
            with self.subTest(cid=cid):
                self.assertIn(cid, self.by_id)

    def test_main_chain_canonical_dedup(self):
        if not EXT_ROOT.is_dir():
            self.skipTest("extensions/ absent")
        main_chain = [item for item in self.items if item["kind"] == "main-chain"]
        self.assertEqual(
            {item["id"] for item in main_chain},
            {
                "main-chain:confluence-markdown-publisher",
                "main-chain:tr5",
                "main-chain:archive-ipd-workspace",
                "main-chain:release-env-matrix",
                "main-chain:codeup-submit-mr",
            },
        )
        paths = [item["path"] for item in main_chain]
        self.assertEqual(len(paths), len(set(paths)))
        for item in main_chain:
            self.assertEqual(item["source"], "extensions")
            self.assertTrue(item["description"])
            self.assertNotIn(item["id"].replace("main-chain:", "skill:"), self.by_id)

    def test_capability_entries_are_pointers_only(self):
        entries = skill_catalog.capability_entries(REPO_ROOT)
        self.assertTrue(all(entry["kind"] == "skill" for entry in entries))
        self.assertEqual(
            len(entries),
            sum(1 for item in self.items if item["kind"] == "skill"),
        )
        allowed = set(capabilities.REQUIRED_FIELDS)
        for entry in entries:
            with self.subTest(entry=entry["id"]):
                self.assertEqual(set(entry), allowed)

    def test_containers_semantics_preserved(self):
        index = skill_scan._skill_index(REPO_ROOT)
        skills, containers = index.skill_dirs(REPO_ROOT)
        container_names = {path.name for path in containers}

        self.assertIn("architecture", container_names)
        self.assertNotIn("scripts", container_names)
        self.assertFalse(any("scripts" in path.parts for path in containers))
        self.assertTrue(all(index.find_entrypoint(p) is None for p in containers))
        self.assertEqual(len(skills), 41)

    def test_duplicate_local_id_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            ai = Path(tmp) / "ai-system"
            (ai / "tools").mkdir(parents=True)
            shutil.copy2(
                REPO_ROOT / "tools" / "skill_index.py",
                ai / "tools" / "skill_index.py",
            )
            for rel in (".opencode/skills/foo", ".claude/skills/foo"):
                skill_dir = ai / rel
                skill_dir.mkdir(parents=True)
                (skill_dir / "SKILL.md").write_text(
                    "---\nname: foo\ndescription: foo skill\n---\nbody\n",
                    encoding="utf-8",
                )

            with self.assertRaises(skill_catalog.SkillCatalogError) as ctx:
                skill_catalog.build_catalog(ai)

            message = str(ctx.exception)
            self.assertIn("skill:local:foo", message)
            self.assertIn(".opencode/skills/foo", message)
            self.assertIn(".claude/skills/foo", message)

    def test_missing_source_root_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            ai = ws / "ai-system"
            (ai / "skills" / "demo").mkdir(parents=True)
            (ai / "skills" / "demo" / "SKILL.md").write_text(
                "---\nname: demo\ndescription: demo skill\n---\nbody\n",
                encoding="utf-8",
            )
            (ai / "config").mkdir()
            (ai / "tools").mkdir()
            shutil.copy2(
                REPO_ROOT / "tools" / "skill_index.py",
                ai / "tools" / "skill_index.py",
            )
            (ai / "config" / "skill-groups.yaml").write_text(
                "skill_roots:\n"
                '  core: "{ai_system_root}/skills"\n'
                '  extensions: "{workspace_root}/extensions"\n'
                '  coolcollege: "{workspace_root}/projects/coolcollege-skills/skills"\n',
                encoding="utf-8",
            )

            items = skill_catalog.build_catalog(ai)
            ids = {item["id"] for item in items}

            self.assertIn("skill:demo", ids)
            self.assertFalse(any(i.startswith("skill:extensions:") for i in ids))
            self.assertFalse(any(i.startswith("skill:coolcollege:") for i in ids))

            entry = {
                "id": "main-chain:ghost",
                "kind": "main-chain",
                "entrypoint": "../extensions/ghost/SKILL.md",
                "path": "../extensions/ghost/SKILL.md",
                "status": "available",
                "aliases": ["ghost"],
                "evidence_level": "declared",
                "verified_at": None,
            }

            # 缺少已配置的源根 → SKIP（0 error）。
            self.assertEqual(capabilities.verify(entries=[entry], ai_root=ai), [])

            # 内部条目真实缺失仍应报错。
            bad = dict(
                entry,
                id="skill:ghost",
                kind="skill",
                entrypoint="skills/ghost/SKILL.md",
                path="skills/ghost/SKILL.md",
            )
            errors = capabilities.verify(entries=[bad], ai_root=ai)
            self.assertTrue(any("entrypoint not found" in e for e in errors), errors)


class TestSkillCli(unittest.TestCase):
    def test_list_compact_vs_detail(self):
        compact_proc = _run("capabilities", "skill", "list", "--json")
        self.assertEqual(compact_proc.returncode, 0, compact_proc.stderr)

        compact_payload = json.loads(compact_proc.stdout)
        self.assertEqual(compact_payload["version"], 1)
        self.assertEqual(compact_payload["count"], len(compact_payload["items"]))
        self.assertGreaterEqual(compact_payload["count"], 41)
        for item in compact_payload["items"]:
            self.assertEqual(set(item), set(skill_catalog.COMPACT_FIELDS))
            self.assertNotIn("description", item)

        detail_proc = _run("capabilities", "skill", "list", "--detail", "--json")
        self.assertEqual(detail_proc.returncode, 0, detail_proc.stderr)

        detail_payload = json.loads(detail_proc.stdout)
        self.assertEqual(detail_payload["count"], compact_payload["count"])
        for item in detail_payload["items"]:
            self.assertEqual(set(item), set(skill_catalog.DETAIL_FIELDS))

        ids = [item["id"] for item in detail_payload["items"]]
        self.assertEqual(ids, sorted(ids))

    def test_list_source_filter(self):
        proc = _run("capabilities", "skill", "list", "--source", "core", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["count"], 41)
        self.assertTrue(all(item["source"] == "core" for item in payload["items"]))

    def test_find_hit_and_empty(self):
        proc = _run("capabilities", "skill", "find", "maven", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        ids = {item["id"] for item in payload["items"]}
        self.assertIn("skill:java-maven", ids)

        empty = _run("capabilities", "skill", "find", "zzz-no-such-skill-xyz", "--json")
        self.assertEqual(empty.returncode, 0, empty.stderr)
        empty_payload = json.loads(empty.stdout)
        self.assertEqual(empty_payload["count"], 0)
        self.assertEqual(empty_payload["items"], [])

    def test_show_by_id_and_content(self):
        proc = _run("capabilities", "skill", "show", "skill:java-maven", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["item"]["id"], "skill:java-maven")
        self.assertEqual(payload["item"]["source"], "core")
        self.assertIn("description", payload["item"])

        content_proc = _run(
            "capabilities", "skill", "show", "skill:java-maven", "--content", "--json"
        )
        self.assertEqual(content_proc.returncode, 0, content_proc.stderr)
        content_payload = json.loads(content_proc.stdout)
        self.assertEqual(
            content_payload["content"],
            (REPO_ROOT / "skills" / "java-maven" / "SKILL.md").read_text(
                encoding="utf-8"
            ),
        )
        self.assertEqual(content_payload["item"]["id"], "skill:java-maven")

    def test_show_unknown_exits_two(self):
        proc = _run("capabilities", "skill", "show", "zzz-no-such-skill-xyz", "--json")
        self.assertEqual(proc.returncode, 2)
        payload = json.loads(proc.stdout)
        self.assertIn("error", payload)

    def test_bare_name_ambiguities(self):
        cases = [
            (
                COOL_ROOT,
                "k8s-logs",
                {"skill:coolcollege:k8s-logs", "skill:k8s-logs"},
            ),
            (
                COOL_ROOT,
                "codeup-submit-mr",
                {"main-chain:codeup-submit-mr", "skill:coolcollege:codeup-submit-mr"},
            ),
            (
                COOL_ROOT,
                "yapi-openapi",
                {"skill:coolcollege:yapi-openapi", "skill:extensions:yapi-openapi"},
            ),
            (
                EXT_ROOT,
                "hotfix-test-doc",
                {"skill:extensions:hotfix-test-doc", "workflow:hotfix-test-doc"},
            ),
        ]

        for required, token, expected in cases:
            if not required.is_dir():
                continue
            with self.subTest(token=token):
                proc = _run("capabilities", "skill", "show", token, "--json")
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                payload = json.loads(proc.stdout)
                self.assertIn("error", payload)
                self.assertEqual(set(payload["candidates"]), expected)

    def test_query_hotfix_test_doc_ambiguous(self):
        if not EXT_ROOT.is_dir():
            self.skipTest("extensions/ absent")
        proc = _run("capabilities", "query", "hotfix-test-doc")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("workflow:hotfix-test-doc", proc.stderr)
        self.assertIn("skill:extensions:hotfix-test-doc", proc.stderr)

    def test_query_covers_extension_skill_id(self):
        if not EXT_ROOT.is_dir():
            self.skipTest("extensions/ absent")
        proc = _run(
            "capabilities",
            "query",
            "skill:extensions:hotfix-test-doc:skills:create",
            "--json",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(
            payload["item"]["entrypoint"],
            "../extensions/hotfix-test-doc/skills/create/SKILL.md",
        )

    def test_capability_refs_pool_covers_extensions(self):
        if not EXT_ROOT.is_dir():
            self.skipTest("extensions/ absent")
        sys.path.insert(0, str(REPO_ROOT / "tools"))
        from checks import capability_refs  # noqa: PLC0415

        pools, _problems = capability_refs._derive_pools(REPO_ROOT)

        self.assertIsNotNone(pools)
        self.assertIn("hotfix-test-doc", pools["skill"])
        self.assertIn("tr5-prepare", pools["skill"])
        if COOL_ROOT.is_dir():
            self.assertIn("beisen-hotfix-status", pools["skill"])


if __name__ == "__main__":
    unittest.main()
