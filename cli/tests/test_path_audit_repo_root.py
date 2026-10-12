#!/usr/bin/env python3
"""path-audit --repo-root 参数生效性回归测试（M3）。

缺陷背景：tools/path-audit.py 第 5 行写死 AIS = Path(__file__).resolve().parents[1]，
全文无 argparse，`--repo-root` 被接收但不生效 —— 传任何目录（包括 /tmp）都返回与
默认完全相同的结果，且不报错、不告警。对从未扫描过的目录给出「OK: no broken path
dependencies」，制造的是虚假安全感。现有测试全部在默认根下跑，故未能捕获。

覆盖：
- 传不同 root → files 计数必须不同（核心断言，直接对应缺陷症状）
- 非 ai-system 布局的 root → 走全量遍历分支，能扫到其中的 .md
- 无效路径 → 显式非零退出（exit 2），且 stderr 含明确信息，禁止静默回落默认根
- 省略参数时行为与传 ai-system 根一致（向后兼容）

Run:
    python -m unittest cli.tests.test_path_audit_repo_root
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "tools" / "path-audit.py"


def run(*args):
    """Run path-audit and return (exit_code, stdout+stderr)."""
    p = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=300,
    )
    return p.returncode, p.stdout + p.stderr


def files_equity(out):
    """Parse the leading 'files=N ...' summary line."""
    for line in out.splitlines():
        if line.startswith("files="):
            return int(line.split()[0].split("=")[1])
    return None


class TestRepoRootIsEffective(unittest.TestCase):

    def test_distinct_roots_yield_distinct_file_counts(self):
        """The defect's exact symptom: /tmp produced the same count as the repo."""

        code_a, out_a = run()
        self.assertEqual(code_a, 0, f"default run failed:\n{out_a}")
        files_a = files_equity(out_a)
        self.assertIsNotNone(files_a, f"no summary line:\n{out_a}")
        self.assertGreater(files_a, 0)

        code_b, out_b = run("--repo-root", tempfile.gettempdir())
        self.assertIn(code_b, (0, 1), f"unexpected exit on tmp root:\n{out_b}")
        files_b = files_equity(out_b)
        self.assertIsNotNone(files_b, f"no summary line:\n{out_b}")

        self.assertNotEqual(
            files_a, files_b,
            "passing --repo-root did not change the scanned file set — "
            "the parameter is being ignored (M3 regression)",
        )

    def test_non_aisystem_layout_is_walked(self):
        """A root without the ai-system layout falls back to a full walk."""

        with tempfile.TemporaryDirectory() as td:

            root = Path(td)
            (root / "pkg").mkdir()
            (root / "pkg" / "a.md").write_text("# a\n", encoding="utf-8")
            (root / "pkg" / "b.yaml").write_text("k: v\n", encoding="utf-8")
            # Runtime-state dir must be excluded from the walk.
            (root / "temp").mkdir()
            (root / "temp" / "c.md").write_text("# c\n", encoding="utf-8")

            _code, out = run("--repo-root", str(root))

            self.assertEqual(
                files_equity(out), 2,
                f"expected exactly the 2 non-runtime files:\n{out}",
            )

    def test_invalid_root_fails_loudly(self):
        """A bad path must exit non-zero with a message — never silently
        fall back to the ai-system default."""

        with tempfile.TemporaryDirectory() as td:

            missing = Path(td) / "does-not-exist"

            code, out = run("--repo-root", str(missing))

            self.assertEqual(code, 2, f"expected exit 2, got {code}:\n{out}")
            self.assertIn("does not exist", out)
            self.assertNotIn(
                "no broken path dependencies", out,
                "a bad root must not produce an OK verdict",
            )

    def test_default_matches_explicit_repo_root(self):
        """Backward compatibility: omitting the arg == passing the ai-system root."""

        _c1, out_default = run()
        _c2, out_explicit = run("--repo-root", str(REPO_ROOT))

        self.assertEqual(
            files_equity(out_default),
            files_equity(out_explicit),
            "default behaviour changed",
        )


if __name__ == "__main__":
    unittest.main()