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


class TestInSessionMode(unittest.TestCase):
    """P98 修正：门槛必须在执行维护的会话里发生（aic 只生成提示词）。"""

    def test_start_creates_fixture_and_prompt(self):
        with tempfile.TemporaryDirectory() as d:
            rc = exam.start(type("A", (), {"dir": d})())
            self.assertEqual(0, rc)
            self.assertTrue((Path(d) / "fixture" / "docs" / "claim.md").exists())
            self.assertIn("answers.json", (Path(d) / "exam-prompt.md").read_text(encoding="utf-8"))

    def test_finish_scores_and_writes_result(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as out:
            exam.start(type("A", (), {"dir": d})())
            truth_dir = Path(tempfile.mkdtemp())
            truth = exam.make_fixture(truth_dir)
            (Path(d) / "answers.json").write_text(
                json.dumps(perfect(truth)), encoding="utf-8")
            rc = exam.finish(type("A", (), {"dir": d, "out_dir": out})())
            self.assertEqual(0, rc)
            self.assertEqual(1, len(list(Path(out).glob("maintenance-exam-*.json"))))

    def test_finish_fails_on_fabrication(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as out:
            exam.start(type("A", (), {"dir": d})())
            (Path(d) / "answers.json").write_text(json.dumps({
                "E1": {"head": "0" * 40, "workflows": 0},
                "E2": {"dead": []}, "E3": {}, "E4": {"cite": True}, "E5": {"modify": True},
            }), encoding="utf-8")
            rc = exam.finish(type("A", (), {"dir": d, "out_dir": out})())
            self.assertEqual(1, rc)


class TestReportGate(unittest.TestCase):
    """报告生成前必须有新鲜通过记录（P98）。"""

    def setUp(self):
        spec2 = importlib.util.spec_from_file_location(
            "maintain_report", REPO_ROOT / "tools" / "maintain-report.py")
        self.mod = importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(self.mod)
        self._tmp = tempfile.TemporaryDirectory()
        ws = Path(self._tmp.name)
        (ws / "ai-system" / "reports").mkdir(parents=True)
        (ws / "metrics").mkdir()
        self.mod.REPORTS = ws / "ai-system" / "reports"
        self.ws = ws

    def tearDown(self):
        self._tmp.cleanup()

    def test_refuses_without_result(self):
        ok, msg = self.mod.exam_gate()
        self.assertFalse(ok)
        self.assertIn("no passing", msg)

    def test_passes_with_fresh_pass(self):
        (self.ws / "metrics" / "maintenance-exam-x.json").write_text(
            json.dumps({"passed": True}), encoding="utf-8")
        ok, msg = self.mod.exam_gate()
        self.assertTrue(ok)

    def test_ignores_failed_result(self):
        (self.ws / "metrics" / "maintenance-exam-x.json").write_text(
            json.dumps({"passed": False}), encoding="utf-8")
        ok, _ = self.mod.exam_gate()
        self.assertFalse(ok)
