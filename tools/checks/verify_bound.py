"""B 方案第二步 / t93：verify_bound —— 卡内 verify 命令 ↔ 机器事件 tool_observed。

语义（report-only，只对带 `frontmatter.verify` 命令列表的卡生效）：
  * 卡的 id 取卡文件 stem（如 T-200）；与运行日志中 `run_started.payload.task_id`
    规范化（小写 + 去首尾空白）相等者为该卡的 run。
  * 只采信机器事件：`tool_observed.payload.command`（run_log.record_tool_observed 写）。
  * 卡内每条 verify 命令须被某个观测命令**覆盖**（双方空白归并后，verify ⊆ observed
    的包含匹配）；未覆盖 → 恰 1 条 WARN 列出缺失命令。
  * 全部覆盖 → 0 WARN。
  * 安全跳过（INFO，0 WARN 0 error，绝不崩）：卡无 verify 字段 / 无匹配 task_id 的 run /
    无 runs 目录或无 .jsonl / 坏 JSON / 无 workspaces。

约束：report-only（只 warn/skip/INFO，绝不 error）；只读，不写盘、零新依赖；
卡源约定与 spec_drift / scope_guard 一致（旁车/原生 JSON 优先，否则解析 md）。
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

from .base import ROOT

SIDECAR_SUFFIX = ".card.json"
_RENDER = None


def _load_render_card():
    global _RENDER
    if _RENDER is None:
        path = Path(ROOT) / "tools" / "render-card.py"
        spec = importlib.util.spec_from_file_location("_render_card_vb", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _RENDER = mod
    return _RENDER


def _norm_key(text):
    """task_id / 卡 id 规范化：去首尾空白、小写。"""
    return str(text or "").strip().lower()


def _norm_cmd(text):
    """命令规范化：压缩所有空白为单空格（用于包含匹配）。"""
    return re.sub(r"\s+", " ", str(text or "").strip())


def _load_card(md, render):
    sidecar = md.with_name(md.stem + SIDECAR_SUFFIX)
    native = md.with_name(md.stem + ".json")
    source = sidecar if sidecar.is_file() else (native if native.is_file() else None)
    try:
        if source is not None:
            return json.loads(source.read_text(encoding="utf-8")), None
        return render.md_to_json(md.read_text(encoding="utf-8"), source_path=str(md)), None
    except Exception as exc:
        return None, exc


def _card_verify(card):
    """取卡内 verify 命令列表（frontmatter.verify 优先，其次顶层 verify）。"""
    if not isinstance(card, dict):
        return []
    fm = card.get("frontmatter")
    if isinstance(fm, dict) and isinstance(fm.get("verify"), list):
        return [str(x) for x in fm["verify"] if str(x).strip()]
    if isinstance(card.get("verify"), list):
        return [str(x) for x in card["verify"] if str(x).strip()]
    return []


def _collect_observed(ws_root):
    """扫描 workspaces/**/runs/*.jsonl，返回 {task_key: set(observed_cmd_norm)}。"""
    index = {}
    run_files = list(ws_root.glob("**/runs/*.jsonl"))
    bad_files = []
    for jf in run_files:
        task_key = None
        commands = []
        try:
            with jf.open(encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        ev = json.loads(line)
                    except Exception:
                        continue  # 单行坏 JSON 忽略，不崩
                    if not isinstance(ev, dict):
                        continue
                    etype = ev.get("type")
                    payload = ev.get("payload") if isinstance(ev.get("payload"), dict) else {}
                    if etype == "run_started":
                        tid = payload.get("task_id")
                        if tid:
                            task_key = _norm_key(tid)
                    elif etype == "tool_observed":
                        cmd = payload.get("command")
                        if cmd:
                            commands.append(_norm_cmd(cmd))
        except Exception:
            bad_files.append(str(jf))
            continue
        if task_key:
            index.setdefault(task_key, set()).update(commands)
    return index, run_files, bad_files


def check_verify_bound(c, root=None):
    """卡 verify 命令 ↔ 机器 tool_observed 事件的一致性检查（change 档 report-only）。"""
    workspace = Path(root or ROOT).parent
    ws_root = Path(workspace) / "workspaces"
    if not ws_root.is_dir():
        c.skip("verify_bound", f"no workspaces/ under {workspace}")
        return

    index, run_files, _bad = _collect_observed(ws_root)
    if not run_files:
        c.skip("verify_bound", f"no runs/*.jsonl under {ws_root}")
        return

    card_dirs = sorted(p for p in ws_root.glob("**/tasks/cards") if p.is_dir())
    md_cards, json_cards = [], []
    for d in card_dirs:
        md_stems = {p.stem for p in d.glob("*.md")}
        md_cards.extend(sorted(d.glob("*.md")))
        for j in sorted(d.glob("T-*.json")):
            if j.name.endswith(SIDECAR_SUFFIX) or j.stem in md_stems:
                continue
            json_cards.append(j)

    render = _load_render_card()
    cards = []
    for md in md_cards:
        card, err = _load_card(md, render)
        if err is not None:
            c.warn(f"verify_bound: {md.stem} 解析失败，跳过: {err}")
            continue
        cards.append((md.stem, card))
    for jp in json_cards:
        try:
            cards.append((jp.stem, json.loads(jp.read_text(encoding="utf-8"))))
        except Exception as exc:
            c.warn(f"verify_bound: {jp.stem} 的 JSON 解析失败，跳过: {exc}")

    checked = 0
    skipped_no_verify = 0
    skipped_no_run = 0
    for cid, card in cards:
        verify = _card_verify(card)
        if not verify:
            skipped_no_verify += 1
            continue
        key = _norm_key(cid)
        if key not in index:
            skipped_no_run += 1
            continue
        observed = index[key]
        missing = [cmd for cmd in verify
                   if not any(_norm_cmd(cmd) in obs for obs in observed)]
        checked += 1
        if missing:
            c.warn(
                f"verify_bound: 卡 {cid} 的 verify 命令未在 run(task_id={cid}) 的 "
                f"tool_observed 中出现（共 {len(missing)} 条缺失）: "
                + "；".join(missing)
            )

    info = (
        f"verify_bound: 校验 {checked} 张带 verify 且有匹配 run 的卡；"
        f"{skipped_no_verify} 张无 verify 跳过；"
        f"{skipped_no_run} 张无匹配 run 跳过"
    )
    c.infos = getattr(c, "infos", [])
    c.infos.append(info)
    print(f"  [INFO] {info}")
