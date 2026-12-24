#!/usr/bin/env python3
"""t43 / P2-3′ 第③步：card_sync 检查的语义分层测试。

覆盖：
  * 注册：card_sync 进入 _entries() 与 CHANGE_CHECK_NAMES（由 check_registry 派生校验，无硬编码计数）；
  * JSON-backed 一致 → 静默（0 error / 0 warning）；
  * JSON-backed 手改 md 未回写 → ERROR（提示用 render-card 重渲染）；
  * 无 JSON 源的遗留卡 → 只 INFO 跳过，**不产生 error**；
  * 坏 JSON → 不崩溃，报 ERROR；
  * 真实仓库：270 张历史卡全部按遗留卡跳过，errors 为空。
"""

import contextlib
import importlib.util
import io
import json
import pathlib
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from checks import CHANGE_CHECK_NAMES, _entries  # noqa: E402
from checks.base import Checker  # noqa: E402
from checks.card_sync import check_card_sync, scan_md_cards, sidecar_for  # noqa: E402
sys.path.insert(0, str(REPO / "cli" / "tests"))
from check_registry import assert_registry_consistent  # noqa: E402



def _load_render_card():
    path = REPO / "tools" / "render-card.py"
    spec = importlib.util.spec_from_file_location("_render_card_for_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load_render_card()

CARD_TEXT = (
    "# T-001: 示例卡\n"
    "\n"
    "**服务**: demo\n"
    "**起点提交（branch point）**: abc123\n"
    "\n"
    "**完成定义**（**Code Work 轴**）\n"
    "\n"
    "- [ ] (C-01) [implementation] 实现甲\n"
    "- [x] (C-02) [verification] 验证乙\n"
    "\n"
    "**验收标准**\n"
    "\n"
    "- [ ] (A-01) [approval] 批准\n"
)


class _Fixture(unittest.TestCase):
    """在临时 workspace 下构造 ai-system/workspaces/<proj>/tasks/cards/ 结构。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ws = pathlib.Path(self._tmp.name)
        self.cards = self.ws / "workspaces" / "proj" / "tasks" / "cards"
        self.cards.mkdir(parents=True)

    def add_card(self, name="T-001.md", text=CARD_TEXT):
        md = self.cards / name
        md.write_text(text, encoding="utf-8")
        return md

    def add_sidecar(self, md, raw=None):
        if raw is None:
            card = RENDER.md_to_json(md.read_text(encoding="utf-8"), str(md))
            raw = json.dumps(card, ensure_ascii=False)
        side = md.with_name(md.stem + ".card.json")
        side.write_text(raw, encoding="utf-8")
        return side

    def run_check(self):
        c = Checker()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            check_card_sync(c, root=str(self.ws / "ai-system"))
        return c, buf.getvalue()


class TestRegistration(_Fixture):

    def test_registered_in_change_profile(self):
        names = [name for name, _ in _entries({}, {})]
        self.assertIn("card_sync", names)
        self.assertIn("card_sync", CHANGE_CHECK_NAMES)
        assert_registry_consistent(self)


class TestSemantics(_Fixture):

    def test_json_backed_consistent_is_silent(self):
        md = self.add_card()
        self.add_sidecar(md)
        c, out = self.run_check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)
        self.assertIn("1 张 JSON-backed", out)

    def test_json_backed_hand_edit_errors(self):
        md = self.add_card()
        self.add_sidecar(md)
        # 人为手改 md，却不回写 JSON 源
        md.write_text(CARD_TEXT + "\n**额外字段**: 手改未回写\n", encoding="utf-8")
        c, _ = self.run_check()
        self.assertTrue(
            any("不一致" in e and "T-001.md" in e for e in c.errors),
            c.errors,
        )
        self.assertTrue(
            any("render-card.py --json-to-md" in e for e in c.errors),
            c.errors,
        )

    def test_legacy_without_json_is_info_not_error(self):
        self.add_card()
        c, out = self.run_check()
        self.assertEqual([], c.errors)
        self.assertEqual([], c.warnings)
        self.assertIn("历史卡", out)
        self.assertIn("1 张历史卡", out)

    def test_bad_json_does_not_crash(self):
        md = self.add_card()
        self.add_sidecar(md, raw="{ 这不是合法 JSON ")
        c, _ = self.run_check()
        self.assertTrue(
            any("解析失败" in e and "T-001.card.json" in e for e in c.errors),
            c.errors,
        )

    def test_sidecar_helper_finds_card_json(self):
        md = self.add_card()
        self.assertIsNone(sidecar_for(md))
        side = self.add_sidecar(md)
        self.assertEqual(side, sidecar_for(md))

    def test_scan_prunes_temp_and_worktrees(self):
        """扫描只认 <ws>/<proj>/.../tasks/cards；temp/ 与 worktrees/ 下的同名目录不采。

        回归点：旧实现 `workspaces/**` 全量 glob，walking 4.5 万目录（temp/worktrees 占
        绝大多数），2026-12-22 实测使 cli 单测 193 项后卡死、check.py 单次 170s。
        """
        self.add_card()
        ws = self.ws / "workspaces"
        for boom in ("proj/temp", "proj/worktrees/wt1"):
            d = ws / boom / "tasks" / "cards"
            d.mkdir(parents=True)
            (d / "T-999.md").write_text(CARD_TEXT, encoding="utf-8")
        found = [p.name for p in scan_md_cards(self.ws)]
        self.assertEqual(["T-001.md"], found)


class TestRealRepo(unittest.TestCase):

    def test_real_repo_all_legacy_no_error(self):
        cards = scan_md_cards(REPO.parent)
        self.assertGreaterEqual(len(cards), 200)
        c = Checker()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            check_card_sync(c)
        self.assertEqual([], c.errors)
        self.assertIn("历史卡", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
