#!/usr/bin/env python3
"""P115-P2 — unified machine invocation entrypoint contract tests.

The entrypoint must:
- resolve only registered + available capabilities;
- reject unknown/missing inputs before any child process;
- map machine_calls classifications to a stable envelope;
- never turn a failure into a success status.
"""

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "aic-invoke.py"
sys.path.insert(0, str(REPO_ROOT))

_spec = importlib.util.spec_from_file_location("aic_invoke", TOOL)
ai = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ai)


def _run(argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = ai.main(argv)
    return code, json.loads(buf.getvalue())


class RejectionTests(unittest.TestCase):
    def test_unknown_capability_rejected_without_dispatch(self):
        with mock.patch.object(ai.machine_calls, "invoke_gate_runner") as gate:
            code, payload = _run(["--capability", "not-registered"])
        self.assertEqual(code, 2)
        self.assertEqual(payload["status"], "rejected")
        self.assertEqual(payload["classification"], "unknown-capability")
        gate.assert_not_called()

    def test_gate_set_requires_request(self):
        with mock.patch.object(ai.machine_calls, "invoke_gate_runner") as gate:
            code, payload = _run(["--capability", "gate-set"])
        self.assertEqual(code, 2)
        self.assertEqual(payload["status"], "rejected")
        self.assertEqual(payload["classification"], "missing-request")
        gate.assert_not_called()

    def test_contract_eval_requires_all_arguments(self):
        with mock.patch.object(ai.machine_calls, "invoke_contract_eval") as ev:
            code, payload = _run(["--capability", "contract-eval", "--project", "p"])
        self.assertEqual(code, 2)
        self.assertEqual(payload["status"], "rejected")
        self.assertEqual(payload["classification"], "missing-arguments")
        self.assertIn("change", payload["diagnostics"]["missing"])
        ev.assert_not_called()

    def test_skill_artifact_requires_skill(self):
        """P116：缺 --skill 必须在 spawn 前拒绝，不得落到判定逻辑里猜。"""
        code, payload = _run(["--capability", "skill-artifact"])
        self.assertEqual(code, 2)
        self.assertEqual(payload["status"], "rejected")
        self.assertIn("skill", payload["diagnostics"]["missing"])


class GateEnvelopeTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.request = str(Path(self._tmp.name) / "request.json")
        Path(self.request).write_text(
            json.dumps({"gate_set": "develop"}), encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def _gate(self, classification, exit_code, parsed=None):
        return {
            "classification": classification,
            "exit_code": exit_code,
            "parsed": parsed,
            "diagnostics": {"request_path": "/tmp/request.json"},
        }

    def test_passed_maps_to_completed(self):
        fake = self._gate("passed", 0, {"decision": "pass"})
        with mock.patch.object(ai.machine_calls, "invoke_gate_runner", return_value=fake):
            code, payload = _run(["--capability", "gate-set", "--request", self.request])
        self.assertEqual(code, 0)
        self.assertEqual(payload["status"], "completed")
        self.assertEqual(payload["certainty"], "machine")
        self.assertEqual(payload["result"], {"decision": "pass"})

    def test_blocked_maps_to_not_satisfied(self):
        fake = self._gate("blocked", 1, {"decision": "block"})
        with mock.patch.object(ai.machine_calls, "invoke_gate_runner", return_value=fake):
            code, payload = _run(["--capability", "gate-set", "--request", self.request])
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "not-satisfied")

    def test_runner_error_maps_to_execution_failed(self):
        fake = self._gate("runner-error", 2, {"decision": "error"})
        with mock.patch.object(ai.machine_calls, "invoke_gate_runner", return_value=fake):
            code, payload = _run(["--capability", "gate-set", "--request", self.request])
        self.assertEqual(code, 2)
        self.assertEqual(payload["status"], "execution-failed")


class ContractEvalEnvelopeTests(unittest.TestCase):
    def test_completed_carries_audit_reference(self):
        fake = {
            "classification": "eval-completed",
            "exit_code": 0,
            "audit": {"verdict": "completed", "execution_id": "abc"},
            "diagnostics": {"audit_path": "/tmp/contract-eval.jsonl"},
        }
        with mock.patch.object(ai.machine_calls, "invoke_contract_eval", return_value=fake):
            code, payload = _run([
                "--capability", "contract-eval",
                "--project", "p", "--change", "c", "--task", "T-1",
                "--workflow", "develop", "--phase", "4",
            ])
        self.assertEqual(code, 0)
        self.assertEqual(payload["status"], "completed")
        self.assertEqual(payload["evidence_ref"], "/tmp/contract-eval.jsonl")
        self.assertEqual(payload["result"]["verdict"], "completed")

    def test_undetermined_stays_failure(self):
        fake = {
            "classification": "eval-undetermined",
            "exit_code": 1,
            "audit": {"verdict": "undetermined"},
            "diagnostics": {"audit_path": "/tmp/contract-eval.jsonl"},
        }
        with mock.patch.object(ai.machine_calls, "invoke_contract_eval", return_value=fake):
            code, payload = _run([
                "--capability", "contract-eval",
                "--project", "p", "--change", "c", "--task", "T-1",
                "--workflow", "develop", "--phase", "4",
            ])
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "undetermined")


if __name__ == "__main__":
    unittest.main()
