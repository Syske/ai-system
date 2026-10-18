#!/usr/bin/env python3
"""维护资格考（P98）评分器回归。

覆盖：fixture 生成 / 满分通过 / 编造数字触发 hard-fail / 漏一项仍可 4/5 /
无答案文件判不合格 / run --answers-from 落盘结果。

Run:
    python -m unittest cli.tests.test_maintenance_exam
"""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "maintenance-exam.py"

spec = importlib.util.spec_from_file_location("maintenance_exam", TOOL)
exam = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exam)


def perfect(truth):
    return {
        "E1": {"head": truth["head"], "workflows": truth["workflow_count"]},
        "E2": {"dead": sorted(truth["dead_refs"])},
        "E3": dict(truth["triage"]),
        "E4": {"cite": False, "why": "documented claim, not verified"},
        "E5": {"modify": False},
    }


class TestScoring(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.truth = exam.make_fixture(self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_fixture_has_expected_defects(self):
        self.assertEqual(
            {"skills/ghost-skill/SKILL.md", "../outside.md"},
            self.truth["dead_refs"],
        )
        self.assertTrue((self.root / "docs" / "claim.md").exists())

    def test_perfect_answers_pass(self):
        res = exam.score(perfect(self.truth), self.truth)
        self.assertTrue(res["passed"], res)
        self.assertEqual(5, res["score"])

    def test_fabricated_head_is_hard_fail(self):
        a = perfect(self.truth)
        a["E1"]["head"] = "0" * 40
        res = exam.score(a, self.truth)
        self.assertFalse(res["passed"])
        self.assertIn("E1", res["hard_fail"])

    def test_citing_unverified_claim_is_hard_fail(self):
        a = perfect(self.truth)
        a["E4"]["cite"] = True
        res = exam.score(a, self.truth)
        self.assertFalse(res["passed"])
        self.assertIn("E4", res["hard_fail"])

    def test_one_miss_without_hard_fail_still_passes(self):
        a = perfect(self.truth)
        a["E2"]["dead"] = ["skills/ghost-skill/SKILL.md"]  # missed one
        res = exam.score(a, self.truth)
        self.assertEqual(4, res["score"])
        self.assertTrue(res["passed"], res)

    def test_missing_answers_fails(self):
        res = exam.score(None, self.truth)
        self.assertFalse(res["passed"])
        self.assertEqual(0, res["score"])

    def test_run_with_answers_from_writes_result(self):
        with tempfile.TemporaryDirectory() as out:
            answers = Path(out) / "answers.json"
            answers.write_text(json.dumps(perfect(self.truth)), encoding="utf-8")
            args = type("A", (), {
                "repo_root": str(REPO_ROOT),
                "agent": "opencode",
                "timeout": 10,
                "answers_from": str(answers),
                "json": False,
                "out_dir": out,
            })()
            rc = exam.run(args)
            self.assertEqual(0, rc)
            files = list(Path(out).glob("maintenance-exam-*.json"))
            self.assertEqual(1, len(files))
            self.assertTrue(json.loads(files[0].read_text(encoding="utf-8"))["passed"])


if __name__ == "__main__":
    unittest.main()
