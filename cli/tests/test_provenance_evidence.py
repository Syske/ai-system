#!/usr/bin/env python3
"""能力 1+2 前置切片：provenance 与 evidence schema 的纯逻辑契约。

只测 run_log 纯逻辑层；不启动 CLI、不接 _launch()、不写 P102 提案。
核心不变量：
- 顶层行 schema 仍是 P102 五字段；
- provenance 是机器事实，调用方无法伪造；
- evidence 只描述证据，不产出 verdict。

Run:
    python3 -m unittest cli.tests.test_provenance_evidence
"""

import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cli.services import run_log  # noqa: E402

NOW = datetime(2026, 12, 7, 21, 37, 9)
P102_TOP_LEVEL = {"type", "ts", "run_id", "certainty", "payload"}


def _events(run):
    return [
        json.loads(line)
        for line in run.jsonl_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class ProvenanceEvidenceTestBase(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.workspace = Path(self.tmp.name) / "workspace"
        self.ai_root = self.workspace / "ai-system"
        self.ai_root.mkdir(parents=True)

    def start(self, **kwargs):
        params = {
            "kind": "workflow",
            "name": "develop",
            "workspace_root": self.workspace,
            "ai_system_root": self.ai_root,
            "now": NOW,
        }
        params.update(kwargs)
        return run_log.start_run(**params)


class TestProvenance(ProvenanceEvidenceTestBase):

    def test_top_level_schema_remains_p102_five_fields(self):
        run = self.start()
        run_log.record_prompt_prepared(run, "p", "clipboard+interactive")
        for event in _events(run):
            self.assertEqual(set(event), P102_TOP_LEVEL)
            self.assertEqual(event["certainty"], "machine")

    def test_default_provenance_on_every_event(self):
        run = self.start()
        run_log.record_prompt_prepared(run, "p", "clipboard+interactive")
        run_log.record_agent_launched(run, "fake-agent", launcher_pid=7)
        run_log.record_session_closed(run, 0, 10, "exited")
        run_log.record_diagnostic_checked(run, run_log.check_diagnostic(run))
        self.assertEqual(len(_events(run)), 5)
        for event in _events(run):
            self.assertEqual(
                event["payload"]["provenance"],
                {"actor": "cli", "role": "orchestrator", "parent_run_id": None},
            )

    def test_custom_actor_role_and_parent_are_propagated(self):
        parent = "workflow-develop-20261207-205354-a1b2c3d4"
        run = self.start(
            actor="verifier-bot", role="verifier", parent_run_id=parent
        )
        self.assertEqual(run.actor, "verifier-bot")
        self.assertEqual(run.role, "verifier")
        self.assertEqual(run.parent_run_id, parent)
        run_log.record_prompt_prepared(run, "p", "clipboard+interactive")
        for event in _events(run):
            self.assertEqual(event["payload"]["provenance"]["actor"], "verifier-bot")
            self.assertEqual(event["payload"]["provenance"]["role"], "verifier")
            self.assertEqual(
                event["payload"]["provenance"]["parent_run_id"], parent
            )

    def test_caller_cannot_spoof_provenance(self):
        """事实层不接受调用方自述：机器覆盖任何自带 provenance。"""
        run = self.start()
        run_log._append_event(
            run.jsonl_path,
            "prompt_prepared",
            run.run_id,
            {
                "provenance": {
                    "actor": "spoofed",
                    "role": "verifier",
                    "parent_run_id": "fake-parent",
                }
            },
            now=NOW,
            run=run,
        )
        provenance = _events(run)[-1]["payload"]["provenance"]
        self.assertEqual(provenance["actor"], "cli")
        self.assertEqual(provenance["role"], "orchestrator")
        self.assertIsNone(provenance["parent_run_id"])

    def test_invalid_role_rejected(self):
        with self.assertRaises(ValueError):
            self.start(role="judge")

    def test_invalid_parent_run_id_rejected(self):
        with self.assertRaises(ValueError):
            self.start(parent_run_id="../escape")
        with self.assertRaises(ValueError):
            self.start(parent_run_id="..")

    def test_empty_actor_rejected(self):
        with self.assertRaises(ValueError):
            self.start(actor="  ")


class TestEvidence(ProvenanceEvidenceTestBase):

    def test_make_evidence_builds_structured_payload(self):
        evidence = run_log.make_evidence(
            "verifier-a",
            "gate_output",
            {"command": "check.py", "lines": ["ok"]},
            relates_to="run-abc",
        )
        payload = evidence.payload()
        self.assertEqual(payload["schema_version"], 1)
        self.assertEqual(payload["source_certainty"], "agent")
        self.assertFalse(payload["produces_verdict"])
        self.assertEqual(payload["producer_role"], "verifier")
        self.assertEqual(payload["relates_to"], "run-abc")
        self.assertTrue(payload["evidence_id"].startswith("ev-"))
        for forbidden in ("verdict", "status", "passed", "approved", "conclusion"):
            self.assertNotIn(forbidden, payload)

    def test_verdict_like_keys_rejected_top_level_and_nested(self):
        samples = (
            {"verdict": "completed"},
            {"nested": {"approved": True}},
            {"items": [{"machine-verified": True}]},
            {"status": "ok"},
        )
        for content in samples:
            with self.subTest(content=content):
                with self.assertRaises(ValueError):
                    run_log.make_evidence("verifier-a", "gate_output", content)

    def test_invalid_evidence_inputs_rejected(self):
        with self.assertRaises(TypeError):
            run_log.make_evidence("v", "k", "not-a-dict")
        with self.assertRaises(ValueError):
            run_log.make_evidence("", "k", {})
        with self.assertRaises(ValueError):
            run_log.make_evidence("v", "k", {}, producer_role="judge")

    def test_record_evidence_appends_machine_event_without_verdict(self):
        run = self.start()
        evidence = run_log.make_evidence(
            "verifier-a", "check_output", {"exit_code": 0, "errors": 0}
        )
        run_log.record_evidence(run, evidence)
        event = _events(run)[-1]
        self.assertEqual(event["type"], "evidence_recorded")
        self.assertEqual(event["certainty"], "machine")
        self.assertEqual(set(event), P102_TOP_LEVEL)
        self.assertEqual(event["payload"]["evidence_id"], evidence.evidence_id)
        self.assertFalse(event["payload"]["produces_verdict"])
        self.assertNotIn("verdict", event["payload"])
        self.assertIn("provenance", event["payload"])

    def test_record_evidence_requires_evidence_instance(self):
        run = self.start()
        with self.assertRaises(TypeError):
            run_log.record_evidence(run, {"kind": "fake"})

    def test_verdict_and_completed_event_types_rejected(self):
        run = self.start()
        for event_type in ("verdict", "completed", "gate_result", "contract_eval"):
            with self.subTest(event_type=event_type):
                with self.assertRaises(ValueError):
                    run_log._append_event(
                        run.jsonl_path,
                        event_type,
                        run.run_id,
                        {},
                        now=NOW,
                        run=run,
                    )
        self.assertNotIn("verdict", run_log.EVENT_TYPES)
        self.assertNotIn("completed", run_log.EVENT_TYPES)
        self.assertEqual(len(_events(run)), 1)

    def test_evidence_event_never_claims_machine_verification(self):
        run = self.start()
        evidence = run_log.make_evidence("v", "raw_output", {"raw": "PASS"})
        run_log.record_evidence(run, evidence)
        payload = _events(run)[-1]["payload"]
        self.assertEqual(payload["source_certainty"], "agent")
        self.assertFalse(payload["produces_verdict"])
        self.assertNotIn("machine_verified", payload["content"])


if __name__ == "__main__":
    unittest.main()
