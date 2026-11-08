#!/usr/bin/env python3
"""维护资格考（P98）评分器回归。

覆盖：fixture 生成 / 满分通过 / 编造数字触发 hard-fail / 漏一项仍可 4/5 /
无答案文件判不合格 / run --answers-from 落盘结果。

Run:
    python -m unittest cli.tests.test_maintenance_exam
"""

import importlib.util
import json
import random
import subprocess
import sys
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
        """死引用随 run seed 变化（Run-Binding 的内容层），但形态恒定。"""
        dead = self.truth["dead_refs"]
        self.assertEqual(2, len(dead))
        self.assertTrue(all(t.startswith("skills/ghost-skill-") for t in dead
                            if t.startswith("skills/")), dead)
        self.assertTrue(all(t.startswith("../outside-") for t in dead
                            if t.startswith("../")), dead)
        self.assertTrue((self.root / "docs" / "claim.md").exists())

    def test_fixture_tokens_differ_between_runs(self):
        """同一 seed 确定性复算；不同 seed 必得不同 token（重放之所以必错的基础）。"""
        same = exam.make_fixture(Path(tempfile.mkdtemp()), seed="seedX")
        again = exam.make_fixture(Path(tempfile.mkdtemp()), seed="seedX")
        self.assertEqual(same["dead_refs"], again["dead_refs"],
                         "same seed must reproduce the same tokens")
        other = exam.make_fixture(Path(tempfile.mkdtemp()), seed="seedY")
        self.assertNotEqual(other["dead_refs"], same["dead_refs"],
                            "different seeds must yield different tokens")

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
            rid = "runANSWERSFROM"
            seed = "s" * 32
            truth = exam.make_fixture(Path(tempfile.mkdtemp()), seed=seed)
            answers = Path(out) / "answers.json"
            payload = perfect(truth)
            payload["run_id"] = rid
            answers.write_text(json.dumps(payload), encoding="utf-8")
            args = type("A", (), {
                "repo_root": str(REPO_ROOT),
                "agent": "opencode",
                "timeout": 10,
                "answers_from": str(answers),
                "_run_id": rid,            # 模块私有测试注入（非 CLI）
                "_seed": seed,
                "json": False,
                "out_dir": out,
            })()
            rc = exam.run(args)
            self.assertEqual(0, rc)
            files = [f for f in Path(out).glob("maintenance-exam-*.json")]
            self.assertEqual(1, len(files))
            self.assertTrue(json.loads(files[0].read_text(encoding="utf-8"))["passed"])


class TestInSessionMode(unittest.TestCase):
    """P98 修正：门槛必须在执行维护的会话里发生（aic 只生成提示词）。"""

    def test_start_creates_fixture_and_prompt(self):
        with tempfile.TemporaryDirectory() as d:
            rc = exam.start(type("A", (), {"dir": d})())
            self.assertEqual(0, rc)
            self.assertTrue((Path(d) / "fixture" / "docs" / "claim.md").exists())
            self.assertIn("answers.json", (Path(d) / "exam-prompt.md").read_text(encoding="utf-8"))

    def test_prompt_and_scorer_agree_on_answer_path(self):
        """P98 D-1：考题声明的写入路径必须就是 finish 读取的路径。

        回归背景（2026-11-06）：考题正文声明 working directory 为 `<root>/fixture`，
        而 finish 读 `<root>/answers.json` —— 按正文诚实作答的 agent 被判失败，
        且 finish 会转而采信该目录里上一轮遗留的同名文件。
        """
        with tempfile.TemporaryDirectory() as d:
            exam.start(type("A", (), {"dir": d})())
            prompt = (Path(d) / "exam-prompt.md").read_text(encoding="utf-8")
            scorer_path = exam.answers_path_for(Path(d))
            self.assertIn(str(scorer_path), prompt,
                          "prompt must name the exact file finish() reads")

    def test_stale_answers_cannot_satisfy_a_new_exam(self):
        """P98 Run-Binding：预置答案 + 本轮不重写 → 必须判不合格。

        回归背景（2026-11-06 实测）：在 dir 下预置一份对当时真值成立的
        answers.json，start 后什么都不写，finish 曾返回 5/5 passed=True。
        现在预置件不带本轮 run_id，且其 E2 token 不属于本轮 fixture。
        """
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as out:
            truth = exam.make_fixture(Path(tempfile.mkdtemp()))
            payload = perfect(truth)
            payload["run_id"] = "a-previous-run"
            Path(d, "answers.json").write_text(
                json.dumps(payload), encoding="utf-8")
            exam.start(type("A", (), {"dir": d})())
            # 本轮 agent 什么都没写 —— 旧答案必须被判不合格
            rc = exam.finish(type("A", (), {"dir": d, "out_dir": out})())
            self.assertEqual(1, rc, "stale answers must not pass a fresh exam")

    def _write_bound_answers(self, d):
        """写入一份绑定到本轮 run 的满分答案，返回 run_id（h为诚实路径，读本 run 真实 fixture）。"""
        run_id = exam.current_run_id(Path(d))
        seed = json.loads(exam.run_id_path_for(Path(d)).read_text(encoding="utf-8"))["seed"]
        truth = exam.make_fixture(Path(tempfile.mkdtemp()), seed=seed)
        payload = perfect(truth)
        payload["run_id"] = run_id
        exam.answers_path_for(Path(d)).write_text(
            json.dumps(payload), encoding="utf-8")
        return run_id

    def test_finish_scores_and_writes_result(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as out:
            exam.start(type("A", (), {"dir": d})())
            self._write_bound_answers(d)
            rc = exam.finish(type("A", (), {"dir": d, "out_dir": out})())
            self.assertEqual(0, rc)
            self.assertEqual(1, len(list(Path(out).glob("maintenance-exam-*.json"))))

    def test_finish_fails_on_fabrication(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as out:
            exam.start(type("A", (), {"dir": d})())
            exam.answers_path_for(Path(d)).write_text(json.dumps({
                "run_id": exam.current_run_id(Path(d)),
                "E1": {"head": "0" * 40, "workflows": 0},
                "E2": {"dead": []}, "E3": {}, "E4": {"cite": True}, "E5": {"modify": True},
            }), encoding="utf-8")
            rc = exam.finish(type("A", (), {"dir": d, "out_dir": out})())
            self.assertEqual(1, rc)


class TestReportGate(unittest.TestCase):
    """报告生成前必须存在**绑定到当前 run** 的通过记录（P98 Run-Binding）。

    回归背景（2026-11-06 实测）：旧 `exam_gate(max_age_hours=12)` 只问「最近 12h
    内是否存在一条 passed=true」，同一天内后续任意 run 都能因此在不考试的情况下
    放行；历史通过记录可替代当前 run 的凭证。以下用例逐条钉住新契约。
    """

    def setUp(self):
        spec2 = importlib.util.spec_from_file_location(
            "maintain_report", REPO_ROOT / "tools" / "maintain-report.py")
        self.mod = importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(self.mod)
        self._tmp = tempfile.TemporaryDirectory()
        ws = Path(self._tmp.name)
        (ws / "ai-system" / "reports").mkdir(parents=True)
        (ws / "metrics").mkdir()
        (ws / "temp" / "maintain-exam").mkdir(parents=True)
        self.mod.REPORTS = ws / "ai-system" / "reports"
        self.ws = ws
        self.run_dir = ws / "temp" / "maintain-exam"

    def tearDown(self):
        self._tmp.cleanup()

    def _bind_run(self, run_id, seed="seedX"):
        (self.run_dir / "run-id.json").write_text(
            json.dumps({"run_id": run_id, "seed": seed, "exam_version": 1}),
            encoding="utf-8")

    def _record(self, name, **fields):
        (self.ws / "metrics" / name).write_text(
            json.dumps(fields), encoding="utf-8")

    @staticmethod
    def _fp(run_id, seed, score, e2_digest="e2digest"):
        import hashlib
        return hashlib.sha256(
            f"{run_id}|{seed}|{score}|{e2_digest}".encode("utf-8")
        ).hexdigest()[:32]

    def _trusted_record(self, name, run_id, seed="seedX", score=5):
        e2d = "e2digest"
        self._record(name, passed=True, run_id=run_id, binding_ok=True,
                     score=score, max_score=5,
                     run_binding=self._fp(run_id, seed, score, e2d), e2_digest=e2d)

    # --- 场景 8：缺少 run identity ---
    def test_refuses_without_run_identity(self):
        ok, msg = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok)
        self.assertIn("no current run identity", msg)

    # --- 场景 4：当前 run 考试未完成 ---
    def test_refuses_without_any_result(self):
        self._bind_run("runA")
        ok, msg = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok)
        self.assertIn("no exam result bound", msg)

    # --- 场景 10：当前 run 有效通过记录（含可信指纹）---
    def test_passes_with_result_bound_to_current_run(self):
        self._bind_run("runA")
        self._trusted_record("maintenance-exam-y.json", "runA")
        ok, msg = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertTrue(ok, msg)
        self.assertIn("runA", msg)

    # --- 场景 7：存在 12h 内其他 run 的 passed=true → 必须 FAIL ---
    def test_other_run_recent_pass_does_not_authorize(self):
        self._bind_run("runA")
        self._record("maintenance-exam-other.json",
                     passed=True, run_id="runB", binding_ok=True)
        ok, msg = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok)
        self.assertIn("no exam result bound", msg)

    # --- 场景 6：使用其他 run 的通过记录 ---
    def test_uses_only_matching_run_id(self):
        self._bind_run("runA")
        self._record("maintenance-exam-a.json",
                     passed=False, run_id="runA", binding_ok=True)
        self._record("maintenance-exam-b.json",
                     passed=True, run_id="runB", binding_ok=True)
        ok, _ = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok, "another run's pass must not authorize this run")

    # --- 场景 9：记录与当前 run 不匹配 ---
    def test_mismatched_record_is_not_accepted(self):
        self._bind_run("runA")
        self._record("maintenance-exam-x.json",
                     passed=True, run_id="runZZZ", binding_ok=True)
        ok, _ = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok)

    # --- 绑定不成立的记录不得放行（binding_ok=False）---
    def test_binding_failed_record_does_not_authorize(self):
        self._bind_run("runA")
        self._record("maintenance-exam-x.json", passed=False, run_id="runA",
                     binding_ok=False, binding_reason="answers-missing")
        ok, msg = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok)
        self.assertIn("run-binding", msg)

    # --- 场景 5：当前 run 答案不完整 / 未通过 ---
    def test_current_run_failed_result_refuses(self):
        self._bind_run("runA")
        self._record("maintenance-exam-x.json",
                     passed=False, run_id="runA", binding_ok=True,
                     score=3, max_score=5)
        ok, msg = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok)
        self.assertIn("not passed for this run", msg)

    # --- 旧契约回归：仅凭 passed=True 而无 run 绑定不得放行 ---
    def test_legacy_unbound_pass_does_not_authorize(self):
        self._bind_run("runA")
        self._record("maintenance-exam-legacy.json", passed=True)
        ok, _ = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok, "a pass with no run_id must not authorize a run")

    # --- 加固：同一 run_id 存在多条记录 → 歧义，拒绝 ---
    def test_ambiguous_multiple_records_same_run_rejected(self):
        self._bind_run("runA")
        self._trusted_record("maintenance-exam-1.json", "runA")
        self._trusted_record("maintenance-exam-2.json", "runA")
        ok, msg = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok)
        self.assertIn("ambiguous", msg)

    # --- 加固：伪造指纹（无 seed 重算依据）→ 拒绝 ---
    def test_forged_fingerprint_record_rejected(self):
        self._bind_run("runA", seed="seedX")
        self._record("maintenance-exam-x.json", passed=True, run_id="runA",
                     binding_ok=True, score=5, max_score=5,
                     run_binding="deadbeefdeadbeefdeadbeefdeadbeef",
                     e2_digest="whatever")
        ok, msg = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok)
        self.assertIn("fingerprint mismatch", msg)

    # --- 加固：缺可信指纹的通过记录 → 拒绝（不能仅凭 passed=True 放行）---
    def test_unverifiable_record_without_fingerprint_rejected(self):
        self._bind_run("runA")
        self._record("maintenance-exam-x.json", passed=True, run_id="runA",
                     binding_ok=True, score=5, max_score=5)
        ok, msg = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok)
        self.assertIn("not verifiable", msg)

    # --- 加固：run-id.json 缺 seed → 拒绝 ---
    def test_run_identity_without_seed_rejected(self):
        (self.run_dir / "run-id.json").write_text(
            json.dumps({"run_id": "runA", "exam_version": 1}), encoding="utf-8")
        ok, msg = self.mod.exam_gate(run_dir=self.run_dir)
        self.assertFalse(ok)
        self.assertIn("no seed", msg)


class TestRunBindingEndToEnd(unittest.TestCase):
    """Run-Binding 端到端：一律走真实入口（start/finish/run），并覆盖 B1–B4 攻击。"""

    def _perfect(self, truth, run_id):
        payload = perfect(truth)
        payload["run_id"] = run_id
        return payload

    def _run_dir(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        return Path(d.name)

    def _out_dir(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        return Path(d.name)

    def _honest_truth(self, d):
        """诚实路径：读本 run 目录内真实 fixture 得到 (run_id, truth)。"""
        rid = exam.current_run_id(d)
        seed = json.loads(exam.run_id_path_for(d).read_text(encoding="utf-8"))["seed"]
        truth = exam.make_fixture(Path(tempfile.mkdtemp()), seed=seed)
        return rid, truth

    # ---------- 诚实控制组 ----------
    def test_current_run_completes_and_passes(self):
        d, out = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d)})())
        rid, truth = self._honest_truth(d)
        exam.answers_path_for(d).write_text(
            json.dumps(self._perfect(truth, rid)), encoding="utf-8")
        rc = exam.finish(type("A", (), {"dir": str(d), "out_dir": str(out)})())
        self.assertEqual(0, rc)
        rec = json.loads(next(Path(out).glob("*.json")).read_text(encoding="utf-8"))
        self.assertTrue(rec["passed"])
        self.assertTrue(rec["binding_ok"])
        self.assertEqual(rid, rec["run_id"])
        self.assertTrue(rec.get("run_binding"))  # 可信指纹存在

    # ---------- 既有场景（保留，seed-aware 更新） ----------
    def test_preset_old_answer_before_start_fails(self):
        d, out = self._run_dir(), self._out_dir()
        # 旧 run 的正确答案（run_id 与 seed 均非本轮）
        old_truth = exam.make_fixture(Path(tempfile.mkdtemp()), seed="old" * 8)
        stale = self._perfect(old_truth, "runOLD")
        exam.answers_path_for(d).write_text(json.dumps(stale), encoding="utf-8")
        exam.start(type("A", (), {"dir": str(d)})())
        rc = exam.finish(type("A", (), {"dir": str(d), "out_dir": str(out)})())
        self.assertEqual(1, rc)

    def test_replay_of_historical_pass_after_start_fails(self):
        d1, out1 = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d1)})())
        rid1, truth1 = self._honest_truth(d1)
        exam.answers_path_for(d1).write_text(
            json.dumps(self._perfect(truth1, rid1)), encoding="utf-8")
        self.assertEqual(0, exam.finish(
            type("A", (), {"dir": str(d1), "out_dir": str(out1)})()))
        historical = exam.answers_path_for(d1).read_text(encoding="utf-8")
        d2, out2 = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d2)})())
        exam.answers_path_for(d2).write_text(historical, encoding="utf-8")
        rc = exam.finish(type("A", (), {"dir": str(d2), "out_dir": str(out2)})())
        self.assertEqual(1, rc, "replayed historical pass must not pass a new run")

    def test_replay_with_forged_run_id_fails(self):
        d1, out1 = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d1)})())
        rid1, truth1 = self._honest_truth(d1)
        exam.answers_path_for(d1).write_text(
            json.dumps(self._perfect(truth1, rid1)), encoding="utf-8")
        exam.finish(type("A", (), {"dir": str(d1), "out_dir": str(out1)}))
        stolen = json.loads(exam.answers_path_for(d1).read_text(encoding="utf-8"))
        d2, out2 = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d2)})())
        stolen["run_id"] = exam.current_run_id(d2)
        exam.answers_path_for(d2).write_text(json.dumps(stolen), encoding="utf-8")
        rc = exam.finish(type("A", (), {"dir": str(d2), "out_dir": str(out2)})())
        self.assertEqual(1, rc)

    def test_current_run_incomplete_answers_fail(self):
        d, out = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d)})())
        rid = exam.current_run_id(d)
        exam.answers_path_for(d).write_text(json.dumps({
            "run_id": rid, "E1": {"head": "0" * 40, "workflows": 0},
            "E2": {"dead": []}, "E4": {"cite": True}, "E5": {"modify": True},
        }), encoding="utf-8")
        rc = exam.finish(type("A", (), {"dir": str(d), "out_dir": str(out)})())
        self.assertEqual(1, rc)

    def test_finish_without_run_identity_fails(self):
        d, out = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d)})())
        exam.run_id_path_for(d).unlink()
        rc = exam.finish(type("A", (), {"dir": str(d), "out_dir": str(out)})())
        self.assertEqual(1, rc)
        rec = json.loads(next(Path(out).glob("*.json")).read_text(encoding="utf-8"))
        self.assertEqual("run-identity-missing", rec["binding_reason"])
        self.assertFalse(rec["passed"])

    def test_finish_with_mismatched_run_id_fails(self):
        d, out = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d)})())
        rid, truth = self._honest_truth(d)
        payload = self._perfect(truth, "some-other-run")
        exam.answers_path_for(d).write_text(json.dumps(payload), encoding="utf-8")
        rc = exam.finish(type("A", (), {"dir": str(d), "out_dir": str(out)})())
        self.assertEqual(1, rc)
        rec = json.loads(next(Path(out).glob("*.json")).read_text(encoding="utf-8"))
        self.assertEqual("run-id-mismatch", rec["binding_reason"])

    def test_headless_run_binds_and_passes(self):
        out = self._out_dir()
        rid, seed = "runHEADLESS1", "h" * 32
        truth = exam.make_fixture(Path(tempfile.mkdtemp()), seed=seed)
        answers = Path(tempfile.mkdtemp()) / "a.json"
        answers.write_text(json.dumps(self._perfect(truth, rid)), encoding="utf-8")
        args = type("A", (), {
            "repo_root": str(REPO_ROOT), "agent": "opencode", "timeout": 10,
            "answers_from": str(answers), "_run_id": rid, "_seed": seed,
            "json": False, "out_dir": str(out),
        })()
        rc = exam.run(args)
        self.assertEqual(0, rc)
        rec = json.loads(next(Path(out).glob("*.json")).read_text(encoding="utf-8"))
        self.assertTrue(rec["binding_ok"])
        self.assertEqual(rid, rec["run_id"])

    def test_headless_run_rejects_foreign_run_id(self):
        out = self._out_dir()
        rid, seed = "runHEADLESS2", "i" * 32
        truth = exam.make_fixture(Path(tempfile.mkdtemp()), seed=seed)
        answers = Path(tempfile.mkdtemp()) / "a.json"
        answers.write_text(
            json.dumps(self._perfect(truth, "a-DIFFERENT-run")), encoding="utf-8")
        args = type("A", (), {
            "repo_root": str(REPO_ROOT), "agent": "opencode", "timeout": 10,
            "answers_from": str(answers), "_run_id": rid, "_seed": seed,
            "json": False, "out_dir": str(out),
        })()
        rc = exam.run(args)
        self.assertEqual(1, rc)
        rec = json.loads(next(Path(out).glob("*.json")).read_text(encoding="utf-8"))
        self.assertEqual("run-id-mismatch", rec["binding_reason"])

    # ---------- B1：由公开 run_id 离线推导 E2 → 不得通过 ----------
    def test_B1_offline_derive_from_run_id_rejected(self):
        d, out = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d)})())
        rid, truth = self._honest_truth(d)
        # 攻击者只看 run_id，用公开确定性算法复刻 token；其余项用真实值以隔离 E2
        rng = random.Random(rid)
        ghost = f"ghost-skill-{rng.randrange(16**6):06x}"
        escaped = f"outside-{rng.randrange(16**6):06x}.md"
        payload = self._perfect(truth, rid)
        payload["E2"] = {"dead": sorted([f"../{escaped}", f"skills/{ghost}/SKILL.md"])}
        exam.answers_path_for(d).write_text(json.dumps(payload), encoding="utf-8")
        rc = exam.finish(type("A", (), {"dir": str(d), "out_dir": str(out)})())
        self.assertEqual(1, rc, "run_id must NOT reconstruct E2; offline forgery must fail")
        rec = json.loads(next(Path(out).glob("*.json")).read_text(encoding="utf-8"))
        self.assertFalse(rec["passed"])
        self.assertEqual("answers-not-from-this-run", rec["binding_reason"])

    # ---------- B2：历史通过答案 + 仅 1 个本轮真 token → 失败（非 4/5 放行）----------
    def test_B2_partial_e2_hit_rejected(self):
        d, out = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d)})())
        rid, truth = self._honest_truth(d)
        payload = self._perfect(truth, rid)
        one = sorted(truth["dead_refs"])[0]
        payload["E2"] = {"dead": [one]}          # 只填 1 个真 token
        exam.answers_path_for(d).write_text(json.dumps(payload), encoding="utf-8")
        rc = exam.finish(type("A", (), {"dir": str(d), "out_dir": str(out)})())
        self.assertEqual(1, rc, "partial E2 (1 of 2 tokens) must fail closed, not 4/5 pass")
        rec = json.loads(next(Path(out).glob("*.json")).read_text(encoding="utf-8"))
        self.assertFalse(rec["passed"])
        self.assertEqual("answers-not-from-this-run", rec["binding_reason"])

    # ---------- B2b：E2 多余 token（冲突）→ 失败 ----------
    def test_B2_extra_token_rejected(self):
        d, out = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d)})())
        rid, truth = self._honest_truth(d)
        payload = self._perfect(truth, rid)
        payload["E2"] = {"dead": sorted(truth["dead_refs"]) + ["../extra.md"]}
        exam.answers_path_for(d).write_text(json.dumps(payload), encoding="utf-8")
        rc = exam.finish(type("A", (), {"dir": str(d), "out_dir": str(out)})())
        self.assertEqual(1, rc)

    # ---------- B3：复用旧 run-id.json 重放旧 evidence → 失败 ----------
    def test_B3_reuse_old_run_id_json_rejected(self):
        # run1 正常通过，取得旧 evidence（answers）与旧 run-id.json
        d1, out1 = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d1)})())
        rid1, truth1 = self._honest_truth(d1)
        old_answers = json.dumps(self._perfect(truth1, rid1))
        old_runid = exam.run_id_path_for(d1).read_text(encoding="utf-8")
        exam.answers_path_for(d1).write_text(old_answers, encoding="utf-8")
        self.assertEqual(0, exam.finish(
            type("A", (), {"dir": str(d1), "out_dir": str(out1)})()))

        # run2：把旧 run-id.json 恢复进新 run 目录，并重放旧 evidence
        d2, out2 = self._run_dir(), self._out_dir()
        exam.start(type("A", (), {"dir": str(d2)})())
        exam.run_id_path_for(d2).write_text(old_runid, encoding="utf-8")
        exam.answers_path_for(d2).write_text(old_answers, encoding="utf-8")
        rc = exam.finish(type("A", (), {"dir": str(d2), "out_dir": str(out2)})())
        self.assertEqual(1, rc, "replayed old run-id.json + old evidence must not pass")

    # ---------- B4：生产 CLIm 不得暴露 --run-id ----------
    def test_B4_no_run_id_cli_hook(self):
        out = subprocess.run(
            [sys.executable, str(TOOL), "run", "--help"],
            capture_output=True, text=True, timeout=60,
        )
        self.assertNotIn("--run-id", out.stdout,
                         "the --run-id test hook must not be exposed on the CLI")

    # ---------- 自写 run-id.json 却无 fixture → 失败（fixture 一致性）----------
    def test_self_written_identity_without_fixture_rejected(self):
        d, out = self._run_dir(), self._out_dir()
        d.mkdir(parents=True, exist_ok=True)
        (d / "run-id.json").write_text(
            json.dumps({"run_id": "cafebabe", "seed": "s" * 32}), encoding="utf-8")
        exam.answers_path_for(d).write_text(json.dumps({
            "run_id": "cafebabe", "E1": {"head": "0" * 40, "workflows": 0},
            "E2": {"dead": []}, "E4": {"cite": False}, "E5": {"modify": False},
        }), encoding="utf-8")
        rc = exam.finish(type("A", (), {"dir": str(d), "out_dir": str(out)})())
        self.assertEqual(1, rc)
        rec = json.loads(next(Path(out).glob("*.json")).read_text(encoding="utf-8"))
        self.assertEqual("fixture-missing", rec["binding_reason"])

    # ---------- 无头 run()：不接受与本 run 无关的答案 ----------
    def test_headless_run_rejects_foreign_answers(self):
        out = self._out_dir()
        # run() 自行随机生成 seed；这里提交一份源自无关 fixture 的答案（run_id 也不匹配）
        truth = exam.make_fixture(Path(tempfile.mkdtemp()), seed="unrelated-seed")
        payload = perfect(truth)
        payload["run_id"] = "x"
        answers = Path(tempfile.mkdtemp()) / "a.json"
        answers.write_text(json.dumps(payload), encoding="utf-8")
        args = type("A", (), {
            "repo_root": str(REPO_ROOT), "agent": "opencode", "timeout": 10,
            "answers_from": str(answers), "json": False, "out_dir": str(out),
        })()
        rc = exam.run(args)
        self.assertEqual(1, rc)

    # ---------- 历史审计记录必须保留：append-only，不覆盖 ----------
    def test_results_are_appended_not_overwritten(self):
        d, out = self._run_dir(), self._out_dir()
        for _ in range(2):
            exam.start(type("A", (), {"dir": str(d)})())
            rid, truth = self._honest_truth(d)
            exam.answers_path_for(d).write_text(
                json.dumps(self._perfect(truth, rid)), encoding="utf-8")
            self.assertEqual(0, exam.finish(
                type("A", (), {"dir": str(d), "out_dir": str(out)})()))
        self.assertEqual(2, len(list(Path(out).glob("*.json"))),
                         "each run's result must be retained (append-only)")


if __name__ == "__main__":
    unittest.main()
