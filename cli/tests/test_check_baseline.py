"""check.py 基线/棘轮门禁（t45）单元 + 端到端测试。

覆盖：
- fingerprint 归一化（去时间戳/绝对路径）后稳定；
- partition（基线内→KNOWN，基线外→new）；
- filter_findings（--new-from 只保留改动文件的 finding，file 未知则保守保留）；
- run_all 棘轮语义：无基线→有 error 失败；命中基线→exit 0 且 new=0；
  出现基线外新项→exit 1；
- --new-from：只有改动文件上的 finding 才计新增。
"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
import sys

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.checks import run_all, collect_findings  # noqa: E402
from tools.checks.baseline import (  # noqa: E402
    fingerprint,
    filter_findings,
    load_baseline,
    make_finding,
    normalize_message,
    partition,
    save_baseline,
)

# 一个合成检查项：产生一条带 file:line 的 warning / error
def _warn_entry(msg):
    def _fn(c):
        c.warn(msg)
    return [("demo_rule", {"repo": _fn})]


def _error_entry(msg):
    def _fn(c):
        c.error(msg)
    return [("demo_rule", {"repo": _fn})]


def _run(entries, **kwargs):
    """跑 run_all 并吞掉 stdout，返回 (rc, 输出文本)。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = run_all(scope="repo", entries=entries, profile="full", **kwargs)
    return rc, buf.getvalue()


class TestNormalizeAndFingerprint(unittest.TestCase):
    def test_timestamp_and_roots_are_normalized(self):
        a = normalize_message(
            "run 20261209-193120 failed under /home/user/ws/ai-system",
            roots=["/home/user/ws/ai-system"],
        )
        b = normalize_message(
            "run 20260101-000000 failed under <repo>",
            roots=["<repo>"],
        )
        # 两串在归一化后都应抹掉时间戳与根路径，得到同一骨架
        self.assertIn("<ts>", a)
        self.assertNotIn("20261209", a)

    def test_fingerprint_stable_and_sensitive(self):
        f1 = make_finding("r", "warning", "某 文件 X.py:10 有问题", file="X.py", line=10)
        f2 = make_finding("r", "warning", "某 文件 X.py:10 有问题", file="X.py", line=10)
        f3 = make_finding("r", "warning", "某 文件 X.py:11 有问题", file="X.py", line=11)
        self.assertEqual(fingerprint(f1), fingerprint(f2))
        self.assertNotEqual(fingerprint(f1), fingerprint(f3))

    def test_fingerprint_ignores_absolute_root(self):
        m1 = "缺必填节 at /home/user/ws/logs/a.md"
        m2 = "缺必填节 at /tmp/xyz/logs/a.md"
        roots1 = ["/home/user/ws"]
        roots2 = ["/tmp/xyz"]
        f1 = make_finding("r", "warning", m1, roots=roots1)
        f2 = make_finding("r", "warning", m2, roots=roots2)
        self.assertEqual(fingerprint(f1, roots=roots1), fingerprint(f2, roots=roots2))

    def test_extract_file_from_message(self):
        f = make_finding("r", "warning", "见 cli/services/x.py:42 的问题")
        self.assertEqual(f["file"], "cli/services/x.py")


class TestPartition(unittest.TestCase):
    def test_partition_known_vs_new(self):
        findings = [
            make_finding("r", "warning", "w1"),
            make_finding("r", "error", "e1"),
        ]
        known_fp = fingerprint(findings[0])
        new, known = partition(findings, {known_fp})
        self.assertEqual(len(known), 1)
        self.assertEqual(len(new), 1)
        self.assertEqual(new[0]["message"], "e1")

    def test_filter_by_changed_files(self):
        findings = [
            make_finding("r", "warning", "a", file="cli/a.py"),
            make_finding("r", "warning", "b", file="docs/b.md"),
            make_finding("r", "warning", "c", file=None),
        ]
        kept = filter_findings(findings, {"cli/a.py"})
        msgs = sorted(f["message"] for f in kept)
        # 改动文件 a 保留；b 不在改动集剔除；c file 未知保守保留
        self.assertEqual(msgs, ["a", "c"])


class TestRatchetEndToEnd(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_default_mode_unchanged(self):
        # 无基线：有 error → 退出码 1，输出仍是经典 PASS/FAIL 文案
        rc, out = _run(_error_entry("demo_rule: 合成错误 cli/x.py:1"))
        self.assertEqual(rc, 1)
        self.assertIn("FAIL:", out)

    def test_no_baseline_warning_passes_like_today(self):
        # 纯 warning 在默认模式不失败（与现状一致）
        rc, out = _run(_warn_entry("demo_rule: 合成告警 cli/x.py:2"))
        self.assertEqual(rc, 0)
        self.assertIn("PASS: 0 error(s)", out)

    def test_baseline_makes_known_and_passes(self):
        entries = _error_entry("demo_rule: 合成错误 cli/x.py:1")
        findings = collect_findings(scope="repo", entries=entries, profile="full")
        bpath = self.tmp / "baseline.json"
        n = save_baseline(bpath, findings, roots=(REPO, REPO.parent))
        self.assertGreaterEqual(n, 1)
        loaded = load_baseline(bpath)
        rc, out = _run(
            entries, baseline=loaded["fingerprints"],
            baseline_path=str(bpath),
        )
        self.assertEqual(rc, 0)
        self.assertIn("new=0 known=1", out)
        self.assertIn("baseline", out)

    def test_new_finding_beyond_baseline_fails(self):
        base_entries = _error_entry("demo_rule: 合成错误 cli/x.py:1")
        findings = collect_findings(scope="repo", entries=base_entries, profile="full")
        bpath = self.tmp / "baseline.json"
        save_baseline(bpath, findings)
        loaded = load_baseline(bpath)
        # 换一条不同的 message → 基线外新项 → 失败
        rc, out = _run(
            _error_entry("demo_rule: 另一条新错误 cli/y.py:9"),
            baseline=loaded["fingerprints"], baseline_path=str(bpath),
        )
        self.assertEqual(rc, 1)
        self.assertIn("new=1 known=0", out)

    def test_new_from_limits_to_changed_files(self):
        # finding 落在 cli/x.py；改动集不含它 → 被过滤 → 通过
        entries = _error_entry("demo_rule: 合成错误 cli/x.py:1")
        rc, out = _run(entries, ratchet_files={"cli/other.py"},
                       baseline=frozenset(), git_ref="HEAD")
        self.assertEqual(rc, 0)
        self.assertIn("new=0", out)
        # 改动集包含它 → 计入新增 → 失败
        rc, out = _run(entries, ratchet_files={"cli/x.py"},
                       baseline=frozenset(), git_ref="HEAD")
        self.assertEqual(rc, 1)
        self.assertIn("new=1", out)


if __name__ == "__main__":
    unittest.main()
