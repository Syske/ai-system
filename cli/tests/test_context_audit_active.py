#!/usr/bin/env python3
"""context-audit ACTIVE-context 语义回归（2026-10-18 维护 H1）。

缺陷背景：`ACTIVE context` 只在「已发生压缩」后累加（`post_compact_*`），
未压缩会话恒报 0 tok / 0.0% GREEN —— 最该压缩的会话被判为绿灯，且该信号
被 CONTEXT_LOADING / ATTENTION_MANAGEMENT / CONTEXT_RETENTION 三条阈值规则
当作触发条件。压测中被误用为「上下文健康」的唯一客观输入。

修复口径：有 provider usage 时，ACTIVE = **最后一次调用**的
input + cacheRead + cacheWrite（模型实际持有的上下文）；无 usage 时才回退到
「压缩摘要 + 压缩后内容」或「未压缩 = 全部内容」。跨调用累加值是花费，不是
上下文，单列显示。

Run:
    python -m unittest cli.tests.test_context_audit_active
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "tools" / "context-audit.py"


def _msg(content, usage=None):
    m = {"role": "assistant", "content": content}
    if usage is not None:
        m["usage"] = usage
    return json.dumps({"type": "message", "message": m}, ensure_ascii=False)


def audit(lines, *extra):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "session.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        p = subprocess.run(
            [sys.executable, str(SCRIPT), "--session", str(path), "--json", *extra],
            capture_output=True, text=True, timeout=120,
        )
        assert p.returncode == 0, p.stderr
        return json.loads(p.stdout)


class TestActiveContext(unittest.TestCase):

    def test_last_call_usage_is_active_context(self):
        """跨调用累加（6000）绝不能当作上下文；ACTIVE 必须是最后一次调用。"""

        out = audit([
            _msg("first", {"input": 1000, "cacheRead": 0, "cacheWrite": 0,
                            "totalTokens": 1000}),
            _msg("second", {"input": 500, "cacheRead": 4500, "cacheWrite": 0,
                             "totalTokens": 5000}),
        ])
        self.assertTrue(out["uncompacted"])
        self.assertEqual(5000, out["active_context"]["estimated_tokens"])
        # 累加列是「每次调用的输入之和」（花费口径，1500 = 1000 + 500），
        # 与上下文无关；此断言的作用是防止两者再次被混用。
        self.assertEqual(1500, out["cumulative_usage"]["estimated_tokens"])
        self.assertIn("provider usage", out["active_source"])

    def test_uncompacted_without_usage_falls_back_to_content(self):
        """无 usage 时不得回到 0：未压缩即全部内容都还在上下文里。"""

        out = audit([_msg("x" * 400), _msg("y" * 400)])
        self.assertTrue(out["uncompacted"])
        self.assertGreater(out["active_context"]["estimated_tokens"], 0)
        self.assertEqual(
            out["cumulative_usage"]["estimated_tokens"],
            out["active_context"]["estimated_tokens"],
        )
        self.assertIn("char heuristic", out["active_source"])

    def test_compacted_without_usage_uses_summary_plus_tail(self):
        lines = [
            _msg("a" * 4000),
            json.dumps({"type": "compaction", "summary": "s" * 200,
                        "tokensBefore": 9000}),
            _msg("b" * 400),
        ]
        out = audit(lines)
        self.assertFalse(out["uncompacted"])
        active = out["active_context"]["estimated_tokens"]
        self.assertGreater(active, 0)
        self.assertLess(active, out["cumulative_usage"]["estimated_tokens"])

    def test_provider_usage_wins_after_compaction(self):
        lines = [
            _msg("a" * 4000),
            json.dumps({"type": "compaction", "summary": "s" * 200,
                        "tokensBefore": 9000}),
            _msg("b", {"input": 20, "cacheRead": 180, "cacheWrite": 0,
                        "totalTokens": 200}),
        ]
        out = audit(lines)
        self.assertEqual(200, out["active_context"]["estimated_tokens"])
        self.assertIn("provider usage", out["active_source"])

    def test_window_flag_is_effective(self):
        """--window 必须真正生效：同一上下文在不同窗口下百分比不同。"""

        lines = [_msg("z", {"input": 300, "cacheRead": 700, "cacheWrite": 0,
                            "totalTokens": 1000})]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "session.jsonl"
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")

            def run(*extra):
                p = subprocess.run(
                    [sys.executable, str(SCRIPT), "--session", str(path), *extra],
                    capture_output=True, text=True, timeout=120,
                )
                self.assertEqual(0, p.returncode, p.stderr)
                return p.stdout

            narrow = run("--window", "2000")
            wide = run("--window", "1000000")
            self.assertIn("50.0%", narrow)
            self.assertIn("0.1%", wide)
