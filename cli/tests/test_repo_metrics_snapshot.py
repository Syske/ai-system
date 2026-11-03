#!/usr/bin/env python3
"""repo-metrics 快照写入契约测试（W2：同日多轮不互相覆盖）。

背景：`--snapshot` 原为裸 `open(path, "w")`，同一天第二次运行会覆盖第一次的
指标快照（历史轮次不可再生）。修复后的契约：

- 同日不同内容：旧快照按**自身 timestamp** 归档为 `<stem>-<HHMMSS>.json`，canonical 更新
- 同日相同内容：不写盘（无噪声文件），canonical 不变
- 归档名冲突：追加稳定后缀 `-2`、`-3`…，绝不覆盖已有归档
- 旧 JSON 损坏：按文件 mtime 回退归档，原内容**不得丢弃**
- 消费者：canonical 仍可按精确日期名读取；同日的更早轮次可按 timestamp 作为"上期"

测试全部在临时目录内进行，不触碰真实 `<workspace>/metrics/`；断言只依赖可观察行为
（进程退出码、stdout、目录落盘结果、消费者输出），不依赖内部函数签名。

Run:
    python -m unittest cli/tests/test_repo_metrics_snapshot.py
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS = REPO_ROOT / "tools"
SCRIPT = TOOLS / "repo-metrics.py"
SNAPSHOT_DATE = "2099-01-01"  # 文件名日期与机器当前日期无关，避免时间相关失败


def _load_maintain_report():
    """加载 tools/maintain-report.py（文件名含连字符，不能直接 import）。"""
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location("maintain_report_w2", TOOLS / "maintain-report.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestSnapshotWriteContract(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.repo = self.root / "repo"
        self.metrics = self.root / "metrics"
        self.metrics.mkdir()
        (self.repo / "skills" / "alpha").mkdir(parents=True)
        (self.repo / "skills" / "alpha" / "SKILL.md").write_text("x\n", encoding="utf-8")
        self.canonical = self.metrics / f"maintain-{SNAPSHOT_DATE}.json"

    # ---- helpers -------------------------------------------------------

    def _run(self):
        done = subprocess.run(
            [sys.executable, str(SCRIPT), "--repo-root", str(self.repo),
             "--snapshot", str(self.canonical)],
            cwd=str(REPO_ROOT), capture_output=True, text=True,
        )
        self.assertEqual(done.returncode, 0, msg=f"stderr={done.stderr}")
        self.assertNotIn("Traceback", done.stderr)
        return done

    def _add_skill(self, name):
        d = self.repo / "skills" / name
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("y\n", encoding="utf-8")

    def _json(self, path):
        return json.loads(Path(path).read_text(encoding="utf-8"))

    def _snapshot_files(self):
        return sorted(p.name for p in self.metrics.glob("*.json"))

    def _archives(self):
        return sorted(p for p in self.metrics.glob(f"maintain-{SNAPSHOT_DATE}-*.json"))

    # ---- 1. 同日不同内容：保留旧快照 + 更新 canonical ------------------

    def test_same_day_different_content_keeps_previous_and_updates_canonical(self):
        self._run()
        self._add_skill("beta")
        self._run()

        self.assertEqual(len(self._snapshot_files()), 2, msg=self._snapshot_files())
        archives = self._archives()
        self.assertEqual(len(archives), 1)

        self.assertEqual(self._json(self.canonical)["skills"]["count"], 2)   # canonical = 最近一轮
        self.assertEqual(self._json(archives[0])["skills"]["count"], 1)      # 旧轮次内容保留

    # ---- 2. 归档名取旧快照自身 timestamp ------------------------------

    def test_archive_name_uses_previous_snapshot_timestamp(self):
        self._run()
        first_ts = self._json(self.canonical)["timestamp"]
        self._add_skill("beta")
        self._run()

        expected = first_ts.split("T", 1)[1].replace(":", "").split(".")[0]
        self.assertEqual(
            [p.name for p in self._archives()],
            [f"maintain-{SNAPSHOT_DATE}-{expected}.json"],
        )

    # ---- 3. 同日相同内容：零写入 --------------------------------------

    def test_identical_content_writes_nothing(self):
        self._run()
        before_files = self._snapshot_files()
        before_bytes = self.canonical.read_bytes()

        second = self._run()

        self.assertEqual(self._snapshot_files(), before_files)
        self.assertEqual(self.canonical.read_bytes(), before_bytes)
        self.assertIn("Snapshot unchanged", second.stdout)

    # ---- 4. 归档后消费者可读：canonical 与"上期"选择 -------------------

    def test_canonical_readable_and_same_day_archive_is_previous_period(self):
        self._run()
        archive_ts = self._json(self.canonical)["timestamp"]
        self._add_skill("beta")
        self._run()

        report = _load_maintain_report()
        original = report.METRICS
        report.METRICS = self.metrics
        try:
            # canonical 可按精确日期名读取（非"缺失"分支）
            self.assertEqual(report.load_json(self.canonical)["skills"]["count"], 2)
            section = report.metrics_diff_section(SNAPSHOT_DATE)
        finally:
            report.METRICS = original

        self.assertNotIn("缺失", section)
        self.assertIn("| Skills | 1 | 2 | +1 |", section)   # 上期=归档轮次，本期=canonical
        self.assertIn(archive_ts, section)

    # ---- 5. 旧 JSON 损坏：不崩溃、不丢弃 ------------------------------

    def test_corrupt_previous_snapshot_is_kept(self):
        corrupt = b"{ this is not json"
        self.canonical.write_bytes(corrupt)

        self._run()

        self.assertTrue(self._json(self.canonical)["skills"]["count"] >= 1)  # canonical 可用
        preserved = [p for p in self.metrics.glob("*.json")
                     if p != self.canonical and p.read_bytes() == corrupt]
        self.assertEqual(len(preserved), 1, msg="损坏的旧内容必须被归档保留，不能丢弃")

    # ---- 6. 同秒归档名冲突：不覆盖已有归档 ----------------------------

    def test_archive_name_collision_does_not_overwrite(self):
        self._run()
        first_ts = self._json(self.canonical)["timestamp"]
        suffix = first_ts.split("T", 1)[1].replace(":", "").split(".")[0]
        occupied = self.metrics / f"maintain-{SNAPSHOT_DATE}-{suffix}.json"
        occupied.write_text('{"sentinel": true}', encoding="utf-8")

        self._add_skill("beta")
        self._run()

        self.assertEqual(self._json(occupied), {"sentinel": True}, msg="已有归档被覆盖")
        suffixed = self.metrics / f"maintain-{SNAPSHOT_DATE}-{suffix}-2.json"
        self.assertTrue(suffixed.exists(), msg=self._snapshot_files())
        self.assertEqual(self._json(suffixed)["skills"]["count"], 1)


if __name__ == "__main__":
    unittest.main()
