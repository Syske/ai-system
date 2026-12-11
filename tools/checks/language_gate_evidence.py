"""t97 / 语言门禁第 3 项：language_gate_evidence —— 卡 id ↔ run 的 language-gate 证据。

语义（report-only，仅 change 档执行，绝不 error）：
  * 只对**带显式 id 的结构化卡**生效：卡来自 `<workspace>/workspaces/**/tasks/cards`
    的 `T-*.json`（原生 JSON 或渲染产物），id 取 `frontmatter.id` / `id` / `task_id`
    （缺 id 的 md-only 历史卡一律 INFO 跳过，不产生 WARN）。
  * 在 `<workspace>/workspaces/**/runs/*.jsonl` 中按 `run_started.payload.task_id`
    规范化（去首尾空白、小写）匹配同 id 的 run。
  * 该 run 的 JSONL 须含 ≥1 条 `diagnostic_checked` 且 payload.gate ==
    'language-gate'、最终 verdict != 'FAIL'：
      - 无任何 language-gate 事件 → 恰 1 条 WARN「完成报告未留语言门禁机器证据」；
      - 最终 verdict == 'FAIL' → 1 条 WARN（点名 run 与 FAIL）；
      - PASS / WARN / SKIP → 0 WARN（WARN 表示待复核，不阻断）。
  * 安全跳过（INFO/SKIP，0 WARN 0 error，绝不崩）：无 workspaces / 无 runs/*.jsonl /
    无匹配 run / 卡无 id / 坏 JSON。

约束：report-only（只 warn/skip/INFO）；只读、不写盘、零新依赖；不触碰
contract-eval、卡文件与 schema。
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from .base import ROOT

SIDECAR_SUFFIX = ".card.json"
GAUGE_GATE = "language-gate"
_RENDER = None


def _load_render_card():
    """惰性加载 tools/render-card.py（与 card_sync / verify_bound 同源）。"""
    global _RENDER
    if _RENDER is None:
        path = Path(ROOT) / "tools" / "render-card.py"
        spec = importlib.util.spec_from_file_location("_render_card_lge", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _RENDER = mod
    return _RENDER


def _norm_key(text):
    """task_id / 卡 id 规范化：去首尾空白、小写。"""
    return str(text or "").strip().lower()


def _card_id(card):
    """取结构化卡的显式 id（frontmatter.id 优先，其次顶层 id/task_id）。"""
    if not isinstance(card, dict):
        return None
    fm = card.get("frontmatter")
    if isinstance(fm, dict):
        for key in ("id", "task_id"):
            val = fm.get(key)
            if str(val or "").strip():
                return str(val).strip()
    for key in ("id", "task_id"):
        val = card.get(key)
        if str(val or "").strip():
            return str(val).strip()
    return None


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


def _collect_runs(ws_root):
    """扫描 workspaces/**/runs/*.jsonl → {task_key: [diagnostic_checked payload...]}。"""
    index = {}
    run_files = list(ws_root.glob("**/runs/*.jsonl"))
    bad_files = []
    for jf in run_files:
        task_key = None
        diagnostics = []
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
                    if etype == "run_started" and not task_key:
                        task_key = _norm_key(payload.get("task_id")) or None
                    elif etype == "diagnostic_checked":
                        diagnostics.append(payload)
        except Exception:
            bad_files.append(str(jf))
            continue
        if task_key:
            index.setdefault(task_key, []).extend(diagnostics)
    return index, run_files, bad_files


def _final_verdict(diagnostics):
    """取最后一条 language-gate 事件的 verdict（大写）；无则 None。"""
    verdict = None
    for payload in diagnostics:
        if _norm_key(payload.get("gate")) != GAUGE_GATE:
            continue
        verdict = str(payload.get("verdict") or "").strip().upper() or None
    return verdict


def check_language_gate_evidence(c, root=None):
    """卡 id ↔ run language-gate 留痕的一致性检查（change 档 report-only）。"""
    workspace = Path(root or ROOT).parent
    ws_root = Path(workspace) / "workspaces"
    if not ws_root.is_dir():
        c.skip("language_gate_evidence", f"no workspaces/ under {workspace}")
        return

    index, run_files, bad_files = _collect_runs(ws_root)
    if not run_files:
        c.skip("language_gate_evidence", f"no runs/*.jsonl under {ws_root}")
        return

    card_dirs = sorted(p for p in ws_root.glob("**/tasks/cards") if p.is_dir())
    render = _load_render_card()
    cards = []
    for d in card_dirs:
        for md in sorted(d.glob("*.md")):
            card, err = _load_card(md, render)
            if err is not None:
                c.warn(f"language_gate_evidence: {md.stem} 解析失败，跳过: {err}")
                continue
            cards.append((md.stem, card))
        for jp in sorted(d.glob("T-*.json")):
            if jp.name.endswith(SIDECAR_SUFFIX):
                continue
            try:
                cards.append((jp.stem, json.loads(jp.read_text(encoding="utf-8"))))
            except Exception as exc:
                c.warn(f"language_gate_evidence: {jp.stem} 的 JSON 解析失败，跳过: {exc}")

    checked = 0
    skipped_no_id = 0
    skipped_no_run = 0
    for stem, card in cards:
        cid = _card_id(card)
        if not cid:
            skipped_no_id += 1
            continue
        key = _norm_key(cid)
        if key not in index:
            skipped_no_run += 1
            continue
        checked += 1
        diagnostics = index[key]
        verdict = _final_verdict(diagnostics)
        if verdict is None:
            c.warn(
                f"language_gate_evidence: 卡 {cid} 的 run(task_id={cid}) 完成报告"
                f"未留语言门禁机器证据（缺 diagnostic_checked gate=language-gate）"
            )
        elif verdict == "FAIL":
            c.warn(
                f"language_gate_evidence: 卡 {cid} 的 run(task_id={cid}) "
                f"语言门禁最终 verdict=FAIL"
            )

    info = (
        f"language_gate_evidence: 校验 {checked} 张带 id 且有匹配 run 的卡；"
        f"{skipped_no_id} 张无 id 跳过；{skipped_no_run} 张无匹配 run 跳过；"
        f"{len(bad_files)} 个 jsonl 坏文件"
    )
    c.infos = getattr(c, "infos", [])
    c.infos.append(info)
    print(f"  [INFO] {info}")