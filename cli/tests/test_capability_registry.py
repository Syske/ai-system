#!/usr/bin/env python3
"""P115-P1 — minimal machine capability registry contract tests.

Scope: P1 only. These tests prove that the registry is loadable, points at
real entrypoints, and fails loudly on structural defects. They do not invoke
`aic-invoke.py` (P2) and do not execute any capability.
"""

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import capability_registry as cr  # noqa: E402


def _write_registry(tmp, text):
    config = Path(tmp) / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "capability-registry.yaml").write_text(text, encoding="utf-8")


def _valid_entry(entry_id="demo", entrypoint="tools/contract-eval.py"):
    return {
        "id": entry_id,
        "status": "available",
        "entrypoint": entrypoint,
        "parameters": {"required": ["project"], "optional": []},
        "result_shape": "tool-native",
        "canonical_sources": ["tools/contract-eval.py"],
        "deprecated_entries": [],
        "certainty": "machine",
    }


def _dump(entries):
    lines = ["version: 1", "capabilities:"]
    for entry in entries:
        lines.append("  - id: %s" % entry["id"])
        lines.append("    status: %s" % entry["status"])
        lines.append("    entrypoint: %s" % entry["entrypoint"])
        lines.append("    parameters:")
        lines.append("      required:")
        for item in entry["parameters"]["required"]:
            lines.append("        - %s" % item)
        if entry["parameters"]["optional"]:
            lines.append("      optional:")
            for item in entry["parameters"]["optional"]:
                lines.append("        - %s" % item)
        lines.append("    result_shape: %s" % entry["result_shape"])
        lines.append("    canonical_sources:")
        for item in entry["canonical_sources"]:
            lines.append("      - %s" % item)
        if entry["deprecated_entries"]:
            lines.append("    deprecated_entries:")
            for item in entry["deprecated_entries"]:
                lines.append("      - %s" % item)
        else:
            lines.append("    deprecated_entries: []")
        if "certainty" in entry:
            lines.append("    certainty: %s" % entry["certainty"])
    return "\n".join(lines) + "\n"


class RealRegistryTests(unittest.TestCase):
    def test_repository_registry_loads(self):
        data = cr.load_registry()
        self.assertEqual(data["version"], 1)
        ids = [entry["id"] for entry in data["capabilities"]]
        self.assertEqual(ids, ["gate-set", "contract-eval", "skill-artifact"])

    def test_gate_set_points_at_unified_entry(self):
        entry = cr.get_capability("gate-set")
        self.assertIsNotNone(entry)
        self.assertEqual(entry["entrypoint"], "tools/aic-invoke.py")
        self.assertEqual(entry["result_shape"], "machine-envelope-v1")
        self.assertIn("tools/gate-runner.py", entry["deprecated_entries"])
        self.assertIn("tools/gate-invoke.py", entry["deprecated_entries"])

    def test_contract_eval_declares_required_inputs(self):
        entry = cr.get_capability("contract-eval")
        self.assertIsNotNone(entry)
        self.assertEqual(
            entry["parameters"]["required"],
            ["project", "change", "task", "workflow", "phase"],
        )
        self.assertIn("src", entry["parameters"]["optional"])

    def test_skill_artifact_declares_required_inputs(self):
        """P116：产出校验能力只要求 skill，落点参数按 produces 类型给。"""
        entry = cr.get_capability("skill-artifact")
        self.assertIsNotNone(entry)
        self.assertEqual(entry["parameters"]["required"], ["skill"])
        self.assertIn("path", entry["parameters"]["optional"])
        self.assertIn("workdir", entry["parameters"]["optional"])

    def test_unknown_capability_is_not_guessed(self):
        self.assertIsNone(cr.get_capability("not-a-capability"))


class InvalidRegistryTests(unittest.TestCase):
    def _errors(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            _write_registry(tmp, text)
            with self.assertRaises(cr.CapabilityRegistryError) as ctx:
                cr.load_registry(ai_root=tmp)
        return list(ctx.exception.errors)

    def test_duplicate_id_rejected(self):
        a = _valid_entry("dup")
        b = _valid_entry("dup")
        errors = self._errors(_dump([a, b]))
        self.assertTrue(any("duplicate" in item for item in errors))

    def test_unknown_status_rejected(self):
        entry = _valid_entry()
        entry["status"] = "invented"
        errors = self._errors(_dump([entry]))
        self.assertTrue(any("status: invalid" in item for item in errors))

    def test_missing_field_rejected(self):
        entry = _valid_entry()
        del entry["certainty"]
        errors = self._errors(_dump([entry]))
        self.assertTrue(any("missing fields" in item for item in errors))

    def test_missing_entrypoint_rejected(self):
        entry = _valid_entry(entrypoint="tools/not-there.py")
        errors = self._errors(_dump([entry]))
        self.assertTrue(any("entrypoint: not found" in item for item in errors))

    def test_non_list_capabilities_rejected(self):
        errors = self._errors("version: 1\ncapabilities: {}\n")
        self.assertTrue(any("non-empty list" in item for item in errors))

    def test_bad_version_rejected(self):
        errors = self._errors("version: 2\ncapabilities: []\n")
        self.assertTrue(any("version: must be 1" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
