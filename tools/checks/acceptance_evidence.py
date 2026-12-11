"""A2-1 / t88：验收↔证据一致性检查（acceptance_evidence，report-only）。

语义（只对**带** `acceptance_results` 的卡生效；旧卡/无字段安全跳过）：
  * 卡内 `acceptance_criteria`（『验收标准』小节条目）与顶层
    `acceptance_results`（`{criterion,status,evidence}` 列表，t87 载体）应一一对应：
      - 每条 criterion 必须在 results 中有匹配项（按 criterion 文本精确匹配）→ 缺失项 **WARN**；
      - 存在 `status=failed` → **WARN**（失败可见，不得静默）；
      - 若 `stats.code_work_pending == 0`（代码工作已完成）但存在任一 result 非 `passed`
        （pending/failed）→ **WARN**「代码完成但验收未全通过」。
  * 无 `acceptance_results` 的卡 → INFO 跳过，0 WARN 0 error。
  * 坏 JSON 源 / 无法解析的 md → 跳过并 **WARN**，绝不抛异常。
  * 无 `workspaces/` 或无 cards 目录 → 整腿 SKIP（可复现 0 error）。

约束：report-only——本模块**只**调用 c.warn / c.skip / INFO，绝不 c.error；只读，
不回写任何卡文件、零新依赖。与 spec_drift / scope_guard 相同的卡源约定。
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
    """按文件路径加载 tools/render-card.py（文件名含连字符，无法直接 import）。"""
    global _RENDER
    if _RENDER is None:
        path = Path(ROOT) / "tools" / "render-card.py"
        spec = importlib.util.spec_from_file_location("_render_card_ae", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _RENDER = mod
    return _RENDER


def _norm(text):
    """criterion 文本归一化：去首尾空白、压缩内部空白、小写（容忍大小写/空白差异）。"""
    return re.sub(r"\s+", " ", str(text or "").strip()).lower()


def _item_criteria(item):
    """把一条 acceptance_criteria 条目折算成可匹配的 criterion 文本集合。"""
    if isinstance(item, str):
        return {_norm(item)}
    if not isinstance(item, dict):
        return set()
    out = set()
    for key in ("desc", "text"):
        val = item.get(key)
        if val:
            out.add(_norm(val))
    raw = item.get("text") or ""
    # 去掉行首 `- [ ]` / `* [x]` 标记后的描述
    stripped = re.sub(r"^[-*]\s+\[[ xX]?\]\s*", "", str(raw))
    if stripped:
        out.add(_norm(stripped))
    out.discard("")
    return out


def _load_card(md, render):
    """加载一张卡的 IR：旁车/原生 JSON 优先，否则从 md 解析。返回 (card, error)。"""
    sidecar = md.with_name(md.stem + SIDECAR_SUFFIX)
    native = md.with_name(md.stem + ".json")
    source = sidecar if sidecar.is_file() else (native if native.is_file() else None)
    try:
        if source is not None:
            return json.loads(source.read_text(encoding="utf-8")), None
        return render.md_to_json(md.read_text(encoding="utf-8"), source_path=str(md)), None
    except Exception as exc:  # 坏 JSON / 坏 md 不得让 check.py 崩溃
        return None, exc


def check_acceptance_evidence(c, root=None):
    """验收 ↔ 证据一致性检查（repo scope，change 档 report-only）。"""
    workspace = Path(root or ROOT).parent
    ws_root = Path(workspace) / "workspaces"
    if not ws_root.is_dir():
        c.skip("acceptance_evidence", f"no workspaces/ under {workspace}")
        return

    card_dirs = sorted(p for p in ws_root.glob("**/tasks/cards") if p.is_dir())
    md_cards, json_cards = [], []
    for d in card_dirs:
        md_stems = {p.stem for p in d.glob("*.md")}
        md_cards.extend(sorted(d.glob("*.md")))
        for j in sorted(d.glob("T-*.json")):
            if j.name.endswith(SIDECAR_SUFFIX):
                continue
            if j.stem in md_stems:
                continue  # 同 stem 的 md 当卡、json 当源，避免重复评估
            json_cards.append(j)
    if not md_cards and not json_cards:
        c.skip("acceptance_evidence", f"no task cards under {ws_root}")
        return

    render = _load_render_card()
    cards = []  # (label, rel, card)
    for md in md_cards:
        card, err = _load_card(md, render)
        if err is not None:
            c.warn(f"acceptance_evidence: {md.stem} 解析失败，跳过: {err}")
            continue
        cards.append((md.stem, str(md), card))
    for jp in json_cards:
        try:
            card = json.loads(jp.read_text(encoding="utf-8"))
        except Exception as exc:
            c.warn(f"acceptance_evidence: {jp.stem} 的 JSON 解析失败，跳过: {exc}")
            continue
        cards.append((jp.stem, str(jp), card))

    with_results = 0
    checked = 0
    skipped_no_results = 0

    for label, _rel, card in cards:
        if not isinstance(card, dict):
            continue
        results = card.get("acceptance_results")
        if not isinstance(results, list) or not results:
            skipped_no_results += 1
            continue
        with_results += 1
        checked += 1

        criteria = card.get("acceptance_criteria")
        criteria = criteria if isinstance(criteria, list) else []
        stats = card.get("stats") if isinstance(card.get("stats"), dict) else {}
        code_pending = stats.get("code_work_pending")

        # 1) 每条验收标准都要有匹配结果（criterion 文本精确匹配）
        if criteria:
            result_keys = {
                _norm(r.get("criterion"))
                for r in results
                if isinstance(r, dict) and r.get("criterion")
            }
            missing = []
            for it in criteria:
                keys = _item_criteria(it)
                if keys and result_keys.isdisjoint(keys):
                    # 取最可读的一条作为展示文本
                    shown = (it.get("desc") or it.get("text")) if isinstance(it, dict) else str(it)
                    missing.append(str(shown).strip())
            if missing:
                c.warn(
                    f"acceptance_evidence: 卡 {label} 有 {len(missing)} 条验收标准没有对应结果: "
                    + "；".join(missing)
                    + "（请补 acceptance_results）"
                )

        # 2) failed 必须可见
        failed = [
            str(r.get("criterion") or "").strip()
            for r in results
            if isinstance(r, dict) and r.get("status") == "failed"
        ]
        if failed:
            c.warn(
                f"acceptance_evidence: 卡 {label} 存在 status=failed 的验收结果: "
                + "；".join(x for x in failed if x)
                + "（需处理后重测）"
            )

        # 3) 代码完成但验收未全通过
        non_passed = [
            str(r.get("criterion") or "").strip()
            for r in results
            if isinstance(r, dict) and r.get("status") != "passed"
        ]
        if code_pending == 0 and non_passed:
            c.warn(
                f"acceptance_evidence: 卡 {label} 代码工作已完成（stats.code_work_pending=0）"
                f"但验收未全通过（非 passed: {len(non_passed)} 条）: "
                + "；".join(x for x in non_passed if x)
            )

        # 4) passed 必须带非空 evidence（t90）
        missing_evidence = [
            str(r.get("criterion") or "").strip()
            for r in results
            if isinstance(r, dict)
            and r.get("status") == "passed"
            and not str(r.get("evidence") or "").strip()
        ]
        if missing_evidence:
            c.warn(
                f"acceptance_evidence: 卡 {label} 有 {len(missing_evidence)} 条 status=passed "
                f"但 evidence 为空/纯空白（passed 缺证据）: "
                + "；".join(x for x in missing_evidence if x)
            )

        # 5) 代码完成但验收未勾选（t90）：completion_definition 全勾 或 code_work_pending==0
        completion = card.get("completion_definition")
        code_done = code_pending == 0
        if not code_done and isinstance(completion, list) and completion:
            code_done = all(
                isinstance(it, dict) and it.get("checked") is True for it in completion
            )
        unchecked = [
            str((it.get("desc") or it.get("text") or "")).strip()
            for it in criteria
            if isinstance(it, dict) and it.get("checked") is False
        ]
        if code_done and unchecked:
            c.warn(
                f"acceptance_evidence: 卡 {label} 代码工作已完成但仍有 {len(unchecked)} 条"
                f"验收标准未勾选: " + "；".join(x for x in unchecked if x)
            )

    info = (
        f"acceptance_evidence: 已校验 {checked} 张带 acceptance_results 的卡；"
        f"{skipped_no_results} 张无 acceptance_results 跳过"
    )
    c.infos = getattr(c, "infos", [])
    c.infos.append(info)
    print(f"  [INFO] {info}")
