#!/usr/bin/env python3
"""MVP-0 / A1 acceptance — `tools/gate-invoke.py` closes the empty-pass bypass.

The defect being closed (reproduced twice before):

- `gate-runner.py` (V1, frozen) treats a missing/unknown `gate_set` as its
  internal default and, when the Registry has no entry, iterates an empty set
  and reports `{"decision":"pass","gates":[]}` with **exit 0**.
- `runtime-develop.md` used to document calling `gate-runner.py` directly, so
  an agent with a typo'd `gate_set` got a **silent false pass**
  (ISSUE-20261022-03 caller-side residue; MAINTENANCE-2026-10-29 §2.4-C).

`gate-invoke.py` validates before spawning and never fabricates a Runner
Result. The tests below are written so each one fails if that property
regresses:

| Property | Test |
|---|---|
| an unregistered gate_set can never yield exit 0 | `test_unknown_gate_set_never_passes` |
| nothing is spawned when validation fails | `test_no_spawn_on_rejected_gate_set` |
| the failure output cannot be read as a Gate verdict | `test_rejection_is_not_a_runner_result` |
| a legal request is passed through byte-for-byte | `test_passthrough_is_byte_identical` |
| exit codes stay the Runner's own | `test_exit_codes_match_the_runner` |

Run:
    python3 -m unittest cli.tests.test_gate_invoke
"""

import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "gate-invoke.py"
RUNNER = REPO_ROOT / "tools" / "gate-runner.py"

_spec = importlib.util.spec_from_file_location("gate_invoke", TOOL)
gi = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gi)

# 路径存在但不是源码树：三门均确定性地报 `stage=input / outcome=failed`
# （无需 JDK、不依赖仓内真实代码），Runner 聚合结果稳定且开销低。
NOT_A_SOURCE_TREE = "/nonexistent-aic-mvp0-src"

RUNNER_RESULT_KEYS = {"runner", "decision", "gates"}


def _write_request(tmp, payload):
    p = Path(tmp) / "request.json"
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def _invoke(path):
    """In-process call; returns (exit_code, stdout)."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = gi.main([str(path)])
    return code, buf.getvalue()


class RejectionTests(unittest.TestCase):
    """Validation failures: no pass, no spawn, no fake Runner Result."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_unknown_gate_set_never_passes(self):
        code, out = _invoke(_write_request(self.tmp, {"gate_set": "no-such-set"}))
        self.assertEqual(code, 2, "an unregistered gate_set must not exit 0/1")
        self.assertNotIn('"decision": "pass"', out)

    def test_missing_gate_set_never_passes(self):
        """`gate_set` is required; not defaulting is the whole point."""
        for payload in ({}, {"gate_set": None}, {"gate_set": ""},
                        {"gate_set": []}, {"gate_set": 123}):
            with self.subTest(payload=payload):
                code, out = _invoke(_write_request(self.tmp, payload))
                self.assertEqual(code, 2)
                self.assertNotIn('"decision": "pass"', out)

    def test_no_spawn_on_rejected_gate_set(self):
        """Rejection happens strictly before any child process exists."""
        with mock.patch("subprocess.run") as run:
            code, _out = _invoke(_write_request(self.tmp, {"gate_set": "no-such-set"}))
        self.assertEqual(code, 2)
        run.assert_not_called()

    def test_rejection_is_not_a_runner_result(self):
        """The failure line must be unreadable as a Gate verdict."""
        _code, out = _invoke(_write_request(self.tmp, {"gate_set": "no-such-set"}))
        payload = json.loads(out)
        self.assertFalse(RUNNER_RESULT_KEYS & set(payload),
                         f"rejection leaked Runner Result keys: {sorted(payload)}")
        self.assertEqual(payload["classification"], "rejected-pre-spawn")
        self.assertEqual(payload["diagnostics"]["reason"], "unknown-gate-set")

    def test_missing_request_file_fails_closed(self):
        code, out = _invoke(Path(self.tmp) / "absent.json")
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["classification"], "request-missing")

    def test_unparseable_request_fails_closed(self):
        p = Path(self.tmp) / "bad.json"
        p.write_text("{not json", encoding="utf-8")
        code, out = _invoke(p)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["classification"], "request-unparseable")


class PassthroughTests(unittest.TestCase):
    """A legal request must behave exactly like a direct Runner call."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.req = _write_request(self.tmp, {
            "gate_set": "develop",
            "inputs": {"src": NOT_A_SOURCE_TREE},
            "options": {"skip": False},
            "not_participating": {},
        })

    def tearDown(self):
        self._tmp.cleanup()

    def test_passthrough_is_byte_identical(self):
        """Same bytes as the frozen Runner produces for the same request.

        Guards against the wrapper growing its own summary/reformatting, which
        would make it a second protocol (P79 §5.2).
        """
        direct = subprocess.run(
            [sys.executable, str(RUNNER), str(self.req)],
            capture_output=True, text=True, timeout=120)

        code, out = _invoke(self.req)

        self.assertEqual(code, direct.returncode)
        self.assertEqual(out, direct.stdout)

    def test_exit_codes_match_the_runner(self):
        direct = subprocess.run(
            [sys.executable, str(RUNNER), str(self.req)],
            capture_output=True, text=True, timeout=120)
        code, _out = _invoke(self.req)
        self.assertEqual(code, direct.returncode)
        self.assertIn(code, (0, 1, 2))

    def test_output_is_a_runner_result(self):
        _code, out = _invoke(self.req)
        payload = json.loads(out)
        self.assertEqual(RUNNER_RESULT_KEYS, set(payload) & RUNNER_RESULT_KEYS)
        self.assertIn(payload["decision"], ("pass", "block"))


class ContractBoundaryTests(unittest.TestCase):
    """The wrapper must not become a second gate engine."""

    def test_frozen_runner_is_untouched(self):
        """A1 changes the caller, never the frozen Runner.

        P79 附八 froze the Runner Contract; editing `gate-runner.py` to reject
        unknown gate_sets would have been the "obvious" fix and is forbidden.
        This asserts the wrapper is the only new surface.
        """
        text = RUNNER.read_text(encoding="utf-8")
        self.assertIn("附八", text)
        self.assertNotIn("gate-invoke", text,
                         "Runner must not know about its validator (no reverse dependency)")

    def test_no_persistence(self):
        """Same boundary as P102-P1: the wrapper writes nothing."""
        with tempfile.TemporaryDirectory() as tmp:
            req = _write_request(tmp, {"gate_set": "develop",
                                       "inputs": {"src": NOT_A_SOURCE_TREE}})
            before = sorted(p.name for p in Path(tmp).iterdir())
            _invoke(req)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), before)

    def test_wrapper_exposes_no_json_switch(self):
        """No `--json`: the output already IS the machine surface.

        There is no argparse, so an unknown flag is treated as a request path
        and fails closed — it is never silently accepted (same discipline as
        `gate-runner.py`'s "unknown argument" handling).
        """
        code, out = _invoke(Path("--json"))
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["classification"], "request-missing")


if __name__ == "__main__":
    unittest.main()
