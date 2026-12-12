"""第 47 项：完成证据（completion_evidence，report-only）。

背景：`acceptance_evidence`（第 43 项）只查「结果与标准对不对得上」，不查
「这条结果是否真有证据」。于是「全绿但产物不存在」这类假完成无人拦——卡上写着
`status=passed`、`evidence` 是空的或者指向一个从未生成的路径，机器照样当完成。

语义（只对**带** `acceptance_results` / `commands_run` 的卡生效；其余卡安全跳过）：
  * 三类机械缺陷，每类每条目**恰 1 条 WARN**（含 `卡路径:行` 与条目名）：
      ① `status=passed` 但 `evidence` 为空/纯空白——声称通过但无证据；
      ② `commands_run` 里 `status=passed` 但退出码 ≠ 0——自相矛盾；
      ③ `evidence` 在声明一个产物路径（含 `/` 且不是命令行）但该路径不存在——
        「全绿但产物不存在」。
  * 无证据字段的卡（存量历史卡、batch2 卡）→ 一条 INFO 汇总跳过，0 WARN 0 error。
  * 坏 frontmatter / 坏 JSON 源 → WARN 后跳过该卡，**绝不 error、绝不抛异常**。
  * 无 `workspaces/` 或无 cards 目录 → 整腿 SKIP（干净 clone 可复现 0 error）。

约束：report-only（只调 c.warn / c.skip / INFO）；只读——不回写卡、不改卡 schema、
不新建清单；判定口径复用 `tools/evidence.py`（退出码/路径/证据文本），不另立一套。
卡源约定与 `acceptance_evidence` / `scope_guard` / `spec_drift` 一致：旁车
`<stem>.card.json` 或原生 `<stem>.json` 优先，否则用 `tools/render-card.py` 解析 md。
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from .base import ROOT

SIDECAR_SUFFIX = ".card.json"
_RENDER = None
_EVIDENCE = None


def _load_render_card():
    """按文件路径加载 tools/render-card.py（文件名含连字符，无法直接 import）。"""
    global _RENDER
    if _RENDER is None:
        path = Path(ROOT) / "tools" / "render-card.py"
        spec = importlib.util.spec_from_file_location("_render_card_ce", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _RENDER = mod
    return _RENDER


def _load_evidence():
    """按文件路径加载 tools/evidence.py（证据 schema v1，纯函数库）。"""
    global _EVIDENCE
    if _EVIDENCE is None:
        path = Path(ROOT) / "tools" / "evidence.py"
        spec = importlib.util.spec_from_file_location("_evidence_schema_ce", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _EVIDENCE = mod
    return _EVIDENCE


def _rel(path, workspace):
    """workspace 相对路径（POSIX 形式，便于报告里定位）。"""
    try:
        return Path(path).resolve().relative_to(Path(workspace).resolve()).as_posix()
    except Exception:
        return Path(path).as_posix()


def _items(value):
    """把卡字段折成条目列表：只接受 dict 条目（其余忽略，不制造噪音）。"""
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _item_name(item, index):
    """条目在报告里的可读名字：criterion → command → 第 N 条。"""
    criterion = str(item.get("criterion") or "").strip()
    if criterion:
        return criterion
    command = str(item.get("command") or "").strip()
    if command:
        return command
    return "第 %d 条" % index


def _line_of(text, needle):
    """在卡文本里定位条目所在行（1 起）；定位不到返回 1（只影响报告可读性）。"""
    needle = str(needle or "").strip()
    if not text or not needle:
        return 1
    index = text.find(needle)
    if index < 0:
        # 长文本可能被折行/截断：退化成前 24 个字符的定位
        index = text.find(needle[:24]) if len(needle) > 24 else -1
    if index < 0:
        return 1
    return text.count("\n", 0, index) + 1


def _load_card(md, render):
    """加载一张卡的 IR：旁车/原生 JSON 优先，否则从 md 解析。返回 (card, raw, error)。"""
    sidecar = md.with_name(md.stem + SIDECAR_SUFFIX)
    native = md.with_name(md.stem + ".json")
    source = sidecar if sidecar.is_file() else (native if native.is_file() else None)
    try:
        if source is not None:
            raw = source.read_text(encoding="utf-8")
            return json.loads(raw), raw, None
        raw = md.read_text(encoding="utf-8")
        return render.md_to_json(raw, source_path=str(md)), raw, None
    except Exception as exc:  # 坏 JSON / 坏 md 不得让 check.py 崩溃
        return None, "", exc


def _strip_prefix(text):
    """把 `./x` 折成 `x`（相对路径的常见写法，避免拼出 `././x` 之类）。"""
    cleaned = str(text or "").strip()
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def _project_root(md):
    """卡所属项目 workspace 根（`openspec/` 的父目录）；无 openspec 段时返回 None。

    产物约定（AGENTS.md）：release 包 / 报告落在 `workspaces/<project_id>/` 下，
    所以卡上的相对路径 `release/x.md` 要相对**项目 workspace** 解析，而不是相对卡目录。
    """
    for parent in Path(md).parents:
        if parent.name == "openspec":
            return parent.parent
    return None


def _candidate_roots(md, workspace, repo_root):
    """产物路径的解析根：卡目录 → 项目 workspace → 工作区根 → 仓库根（就近优先）。"""
    dirs = [Path(md).parent]
    project = _project_root(md)
    if project is not None:
        dirs.append(project)
    dirs.append(Path(workspace))
    if repo_root is not None:
        dirs.append(Path(repo_root))
    return dirs


def _scan_cards(ws_root):
    """枚举所有 card 目录下的 md 卡与 JSON 原生卡（按路径排序，保证确定性）。"""
    card_dirs = sorted(p for p in ws_root.glob("**/tasks/cards") if p.is_dir())
    md_cards, json_cards = [], []
    for d in card_dirs:
        md_stems = {p.stem for p in d.glob("*.md")}
        md_cards.extend(sorted(d.glob("*.md")))
        for jp in sorted(d.glob("T-*.json")):
            if jp.name.endswith(SIDECAR_SUFFIX):
                continue
            if jp.stem in md_stems:
                continue  # 同 stem 的 md 当卡、json 当源，避免重复评估
            json_cards.append(jp)
    return md_cards, json_cards


def check_completion_evidence(c, root=None):
    """完成证据检查（repo scope，change 档 report-only）。"""
    workspace = Path(root or ROOT).parent
    ws_root = Path(workspace) / "workspaces"
    if not ws_root.is_dir():
        c.skip("completion_evidence", f"no workspaces/ under {workspace}")
        return

    md_cards, json_cards = _scan_cards(ws_root)
    if not md_cards and not json_cards:
        c.skip("completion_evidence", f"no task cards under {ws_root}")
        return

    evidence = _load_evidence()
    render = _load_render_card()
    repo_root = root or ROOT

    cards = []  # (rel, source_path, card, raw)
    parse_failures = 0
    for md in md_cards:
        card, raw, err = _load_card(md, render)
        if err is not None:
            parse_failures += 1
            c.warn(f"completion_evidence: 卡 {_rel(md, workspace)} 解析失败，跳过: {err}")
            continue
        cards.append((_rel(md, workspace), md, card, raw))
    for jp in json_cards:
        rel = _rel(jp, workspace)
        try:
            raw = jp.read_text(encoding="utf-8")
            card = json.loads(raw)
        except Exception as exc:
            parse_failures += 1
            c.warn(f"completion_evidence: 卡 {rel} 的 JSON 解析失败，跳过: {exc}")
            continue
        cards.append((rel, jp, card, raw))

    checked_cards = 0
    acceptance_cards = 0
    command_cards = 0
    checked_items = 0
    skipped_no_fields = 0

    for rel, source, card, raw in cards:
        if not isinstance(card, dict):
            skipped_no_fields += 1
            continue
        acceptance = _items(card.get("acceptance_results"))
        commands_run = _items(card.get("commands_run"))
        if not acceptance and not commands_run:
            skipped_no_fields += 1
            continue
        checked_cards += 1
        if acceptance:
            acceptance_cards += 1
        if commands_run:
            command_cards += 1
        roots = _candidate_roots(source, workspace, repo_root)

        for kind, entries in (("acceptance_results", acceptance), ("commands_run", commands_run)):
            for index, item in enumerate(entries, 1):
                checked_items += 1
                name = _item_name(item, index)
                line = _line_of(raw, item.get("criterion") or item.get("command") or name)
                verdict = evidence.verdict_of(item)
                evidence_text = evidence.evidence_text(item)
                code = evidence.exit_code_of(item)

                # ① 声称 passed 但没有任何证据文本
                if verdict == "pass":
                    if not evidence_text and not evidence.commands(item) and not evidence.artifacts(item):
                        c.warn(
                            f"completion_evidence: 卡 {rel}:{line} {kind} 条目「{name}」"
                            f"status=passed 但 evidence 为空（声称通过但无证据）"
                        )

                # ② commands_run 声明 passed 却带着非 0 退出码
                if kind == "commands_run" and code is not None and code != 0:
                    if verdict == "pass":
                        c.warn(
                            f"completion_evidence: 卡 {rel}:{line} {kind} 条目「{name}」"
                            f"status=passed 但 exitCode={code}（自相矛盾：passed 要求 exitCode=0）"
                        )

                # ③ 证据是产物路径，但产物不存在（「全绿但产物不存在」）
                claimed = []
                if evidence_text:
                    claimed.append(evidence_text)
                claimed.extend(evidence.artifacts(item))
                for claim in claimed:
                    if not evidence.is_artifact_path(claim):
                        continue
                    if _path_exists_path(roots, claim):
                        continue
                    c.warn(
                        f"completion_evidence: 卡 {rel}:{line} {kind} 条目「{name}」"
                        f"evidence 指向的路径 {claim} 不存在（全绿但产物不存在）"
                    )

    info = (
        f"completion_evidence: 已校验 {checked_cards} 张带证据字段的卡"
        f"（acceptance_results {acceptance_cards} 张 / commands_run {command_cards} 张，共 {checked_items} 条）；"
        f"{skipped_no_fields} 张无证据字段跳过；{parse_failures} 张解析失败"
    )
    c.infos = getattr(c, "infos", [])
    c.infos.append(info)
    print(f"  [INFO] {info}")


def _path_exists_path(roots, claim):
    """在候选根下确认产物路径存在（相对路径按就近根解析）。"""
    cleaned = _strip_prefix(claim)
    if not cleaned:
        return False
    for base in roots:
        try:
            if (Path(base) / cleaned).exists():
                return True
        except Exception:
            continue
    return False