#!/usr/bin/env python3
"""path-audit 退役布局检测回归（2026-10-18 维护 H2）。

缺陷背景：`PATH_RE` 只匹配白名单里的顶层目录名（ai-system|governance|
workflows|…）。任何**首段不在白名单**的相对路径（`.opencode/skills/…`、
`.ai/rfc/…`）结构上不可能被审计 —— 实测 36 处指向不存在布局的引用时，
path-audit 仍输出 `OK: no broken path dependencies`，给出虚假安全感。

修复口径：对一份**已退役布局**名单（目录真实存在则跳过，自愈）做前缀检测，
命中即计入 BROKEN。名单只收本仓曾经或曾经声称拥有、现已不存在的目录。

Run:
    python -m unittest cli.tests.test_path_audit_retired_layout
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "tools" / "path-audit.py"


def run(root):
    p = subprocess.run(
        [sys.executable, str(SCRIPT), "--repo-root", str(root)],
        capture_output=True, text=True, timeout=300,
    )
    return p.returncode, p.stdout + p.stderr


def broken_count(out):
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("BROKEN ("):
            return int(line.split("(")[1].split(")")[0])
    raise AssertionError(f"no BROKEN line:\n{out}")


class Fixture:
    def __init__(self, docs):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        for rel, text in docs.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def cleanup(self):
        self._tmp.cleanup()


class TestRetiredLayout(unittest.TestCase):

    def test_retired_prefix_is_reported(self):
        fx = Fixture({
            "notes.md": "Scan `.opencode/skills/` for entrypoints.\n",
        })
        try:
            code, out = run(fx.root)
            self.assertGreaterEqual(broken_count(out), 1, out)
            self.assertIn(".opencode/skills", out)
        finally:
            fx.cleanup()

    def test_existing_directory_is_not_retired(self):
        """目录真实存在时必须放行（自愈，不误伤重建）。"""

        fx = Fixture({
            "notes.md": "See `playbooks/real.md` for details.\n",
            "playbooks/real.md": "# real\n",
        })
        try:
            code, out = run(fx.root)
            self.assertEqual(0, broken_count(out), out)
        finally:
            fx.cleanup()

    def test_platform_mention_without_segment_is_ignored(self):
        """裸目录提及（`.opencode/`、`.pi/`）是平台托管说明，不是路径引用。"""

        fx = Fixture({
            "notes.md": "Platform dirs: `.opencode/`, `.pi/` are managed.\n",
        })
        try:
            code, out = run(fx.root)
            self.assertEqual(0, broken_count(out), out)
        finally:
            fx.cleanup()

    def test_repository_itself_is_clean(self):
        """真实仓库：退役布局引用必须归零（否则门禁红灯不是噪声而是债务）。"""

        code, out = run(REPO_ROOT)
        self.assertEqual(0, code, out)
        self.assertEqual(0, broken_count(out), out)


if __name__ == "__main__":
    unittest.main()
