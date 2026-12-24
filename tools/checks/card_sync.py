"""P2-3′（第③步 v1）卡片 md ⇄ JSON 源一致性检查（card_sync）。

语义分层（只对「有 JSON 源」的卡片强制一致）：
  * **JSON-backed 卡**：卡片同目录存在旁车 JSON 源 `<stem>.card.json`（第②步迁移
    工具落地后即出现）。检查比较 `render(JSON)` 与磁盘 md 的**逐字节**内容：
      - 一致 → 静默通过；
      - 不一致（有人手改了 md 却没回写 JSON）→ **ERROR**，并提示用 render-card 重新渲染；
      - JSON 无法解析 / 结构非法 → **ERROR**（绝不抛异常，check.py 不崩）。
  * **遗留卡**：没有旁车 JSON 源的卡片（当前仓库 270 张历史卡）。按「按需迁移」
    策略**不强制**，只汇总打一条 INFO 说明跳过，**不产生 error**。避免一次性制造
    270 条历史噪音。

设计约束：
  * 只读：本检查不写任何磁盘文件（包括不生成 JSON、不回写 md）。
  * 仓库根 = ai-system/（本文件的 parents[2]）；workspace 根 = 其上一级。
  * 干净 clone（无 workspaces/）时整腿 SKIP，保证 repo scope 可复现 0 error。
  * 复用 tools/render-card.py 的 `render_card` / `md_to_json` / `validate_card`，
    不重新实现 md 解析（render-card 以行块模型做到逐字节一致）。
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from .base import ROOT, iter_card_md

# 旁车 JSON 源的规范文件名后缀：卡片 T-001.md 对应 T-001.card.json
SIDECAR_SUFFIX = ".card.json"

# render-card.py 只加载一次
_RENDER = None


def _load_render_card():
    """按文件路径加载 tools/render-card.py（含连字符，无法直接 import）。"""
    global _RENDER
    if _RENDER is None:
        path = Path(ROOT) / "tools" / "render-card.py"
        spec = importlib.util.spec_from_file_location("_render_card_mod", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _RENDER = mod
    return _RENDER


def sidecar_for(md_path):
    """返回卡片对应的旁车 JSON 路径；不存在返回 None。"""
    md = Path(md_path)
    candidate = md.with_name(md.stem + SIDECAR_SUFFIX)
    return candidate if candidate.is_file() else None


def scan_md_cards(workspace):
    """枚举 workspace/workspaces/**/tasks/cards/*.md（按路径排序，保证确定性）。

    走 base.iter_card_md 的剪枝版（跳过 temp/ worktrees/ .git/ 等重目录），不再全量
    glob（旧实现在 4.5 万目录下卡死单测，2026-12-22）。
    """
    return iter_card_md(Path(workspace) / "workspaces")


def check_card_sync(c, root=None):
    """task card md 与 JSON 源一致性检查（repo scope，仅 change 档日常反馈）。"""
    render_card_mod = _load_render_card()
    workspace = Path(root or ROOT).parent
    base = Path(workspace) / "workspaces"
    if not base.is_dir():
        c.skip("card_sync", f"no workspaces/ under {workspace}")
        return

    checked = 0
    legacy = 0
    for md in scan_md_cards(workspace):
        sidecar = sidecar_for(md)
        if sidecar is None:
            legacy += 1
            continue
        checked += 1
        rel_md = _rel(md, workspace)
        try:
            data = json.loads(sidecar.read_text(encoding="utf-8"))
        except Exception as exc:  # 坏 JSON 不得让 check.py 崩溃
            c.error(f"card_sync: {rel_md} 的 JSON 源 {sidecar.name} 解析失败: {exc}")
            continue
        try:
            errs = render_card_mod.validate_card(data)
        except Exception as exc:
            errs = [f"校验异常: {exc}"]
        if errs:
            c.error(
                f"card_sync: {rel_md} 的 JSON 源 {sidecar.name} 结构非法: "
                + "; ".join(errs[:3])
            )
            continue
        try:
            rendered = render_card_mod.render_card(data)
        except Exception as exc:
            c.error(f"card_sync: {rel_md} 无法由 JSON 渲染: {exc}")
            continue
        try:
            disk = md.read_text(encoding="utf-8")
        except Exception as exc:
            c.error(f"card_sync: {rel_md} 读取失败: {exc}")
            continue
        if rendered != disk:
            c.error(
                f"card_sync: {rel_md} 与 JSON 源 {sidecar.name} 不一致（md 被手改未回写）；"
                f"请由 JSON 重新渲染: python3 tools/render-card.py --json-to-md "
                f"{_rel(sidecar, workspace)} --out {rel_md}"
            )

    info = (
        f"card_sync: {checked} 张 JSON-backed 卡已校验；"
        f"{legacy} 张历史卡无 JSON 源（按需迁移，跳过，不强制）"
    )
    c.infos = getattr(c, "infos", [])
    c.infos.append(info)
    print(f"  [INFO] {info}")


def _rel(path, workspace):
    try:
        return str(Path(path).relative_to(workspace))
    except ValueError:
        return str(path)
