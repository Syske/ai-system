"""Report verification-command coverage from successful events in the same task scope."""

from __future__ import annotations

import re
from pathlib import Path

from cli.services import card_store, run_log

from .base import ROOT

SIDECAR_SUFFIX = ".card.json"


def _norm_cmd(text):
    """命令规范化：压缩所有空白为单空格（用于包含匹配）。"""
    return re.sub(r"\s+", " ", str(text or "").strip())


def _card_verify(card):
    return [str(entry) for entry in card_store.verification_entries(card) if str(entry).strip()]


def _collect_observed(workspace, run_files):
    index = {}
    for path in run_files:
        events, _bad = run_log.read_indexed_events(path)
        start = run_log.scoped_run_start(event for _, event in events)
        if start is None:
            continue
        try:
            key = run_log.run_task_key(path.relative_to(workspace), start["payload"])
        except ValueError:
            continue
        if key is None:
            continue
        commands = index.setdefault(key, set())
        for _, event in events:
            if (event.get("type") != "tool_observed" or event.get("certainty") != "machine"
                    or event.get("run_id") != start["run_id"]):
                continue
            payload = event.get("payload")
            if not isinstance(payload, dict):
                continue
            cmd, code = payload.get("command"), payload.get("exit_code")
            if isinstance(cmd, str) and cmd.strip() and type(code) is int and code == 0:
                commands.add(_norm_cmd(cmd))
    return index


def check_verify_bound(c, root=None):
    """卡 verify 命令 ↔ 机器 tool_observed 事件的一致性检查（change 档 report-only）。"""
    workspace = Path(root or ROOT).parent
    ws_root = Path(workspace) / "workspaces"
    if not ws_root.is_dir():
        c.skip("verify_bound", f"no workspaces/ under {workspace}")
        return

    run_files = [path for pattern in run_log.RUN_GLOBS for path in workspace.glob(pattern)
                 if path.is_file()]
    if not run_files:
        c.skip("verify_bound", f"no runs/*.jsonl under {workspace}")
        return
    index = _collect_observed(workspace, run_files)

    card_dirs = sorted(p for pattern in run_log.TASK_CARD_DIRS for p in workspace.glob(pattern)
                       if p.is_dir())
    md_cards, json_cards = [], []
    for d in card_dirs:
        md_stems = {p.stem for p in d.glob("*.md")}
        md_cards.extend(sorted(d.glob("*.md")))
        for j in sorted(d.glob("T-*.json")):
            if j.name.endswith(SIDECAR_SUFFIX) or j.stem in md_stems:
                continue
            json_cards.append(j)

    cards = []
    for path in (*md_cards, *json_cards):
        try:
            card = card_store.read_verification_card(card_store.verification_source(path))
        except Exception as exc:
            kind = " 的 JSON" if path.suffix == ".json" else ""
            c.warn(f"verify_bound: {path.stem}{kind} 解析失败，跳过: {exc}")
            continue
        cards.append((path.relative_to(workspace), card))

    checked = 0
    skipped_no_verify = 0
    unbound = 0
    for rel, card in cards:
        verify = _card_verify(card)
        if not verify:
            skipped_no_verify += 1
            continue
        key = run_log.card_task_key(rel)
        if key not in index:
            unbound += 1
            continue
        observed = index[key]
        missing = [cmd for cmd in verify
                   if not any(_norm_cmd(cmd) in obs for obs in observed)]
        checked += 1
        if missing:
            c.warn(
                f"verify_bound: 卡 {rel} 有 {len(missing)} 条 verify 命令缺少同范围的成功观测: "
                + "；".join(missing)
            )

    info = (
        f"verify_bound: 校验 {checked} 张带 verify 且有匹配 run 的卡；"
        f"{skipped_no_verify} 张无 verify 跳过；"
        f"{unbound} 张无法核验（无匹配范围的 run）"
    )
    c.infos = getattr(c, "infos", [])
    c.infos.append(info)
    print(f"  [INFO] {info}")
