"""P2 / t76：卡片 spec 基线 vs 当前 spec 文件漂移检查（spec_drift）。

语义（与 card_sync 一致的分层，只对**带** `spec_baseline` 的卡生效）：
  * 卡内 `frontmatter.spec_baseline = {path, sha256, frozen_at?}` 由 t75 写入
    （`aic card new/edit --spec`）。本检查重算 `path` 指向的 spec 文件原始字节
    sha256，与记录的 `sha256` 比较：
      - 一致 → 静默跳过；
      - 不一致 → **WARN**（含卡 id、期望/实际 sha256 前缀），提示用
        `aic card edit --spec` 重算基线；report-only，不 block 既有流程；
      - spec 文件缺失 → **WARN**（含卡 id、缺失路径）。
  * 无 `spec_baseline` 的旧卡 → 跳过，不产生任何 finding。
  * 坏 JSON 旁车源 / 无法解析的 md → 跳过并 **WARN**（绝不抛异常，check.py 不崩）。
  * 干净环境无 `workspaces/`（或其中无 cards 目录）→ 整腿 **SKIP**，可复现 0 error。

设计约束：
  * 只读：不写任何磁盘文件（不回写基线、不改卡）。
  * 仓库根 = ai-system/（本文件 parents[2]，与 card_store.REPO 一致）；spec 的
    `path` 是相对仓库根的 POSIX 路径；workspace 根 = 仓库根上一级。
  * 复用 tools/render-card.py 的 `md_to_json`（从 md 解析出 frontmatter.spec_baseline），
    不重新实现 md/YAML 解析；JSON 旁车源 `<stem>.card.json` 优先。
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

from .base import ROOT

# 旁车 JSON 源后缀（与 card_sync.SIDECAR_SUFFIX 保持一致）
SIDECAR_SUFFIX = ".card.json"

_RENDER = None


def _load_render_card():
    """按文件路径加载 tools/render-card.py（含连字符，无法直接 import）。"""
    global _RENDER
    if _RENDER is None:
        path = Path(ROOT) / "tools" / "render-card.py"
        spec = importlib.util.spec_from_file_location("_render_card_specmod", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _RENDER = mod
    return _RENDER


def _rel(path, workspace):
    try:
        return str(Path(path).relative_to(workspace))
    except ValueError:
        return str(path)


def _baseline_from_md(md, render):
    """从 md 卡解析 frontmatter.spec_baseline；无则 None。可能抛异常由调用方处理。"""
    data = render.md_to_json(md.read_text(encoding="utf-8"), source_path=str(md))
    fm = data.get("frontmatter") if isinstance(data, dict) else None
    return fm.get("spec_baseline") if isinstance(fm, dict) else None


def _baseline_from_json(json_path):
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    fm = data.get("frontmatter") if isinstance(data, dict) else None
    return fm.get("spec_baseline") if isinstance(fm, dict) else None


def check_spec_drift(c, root=None):
    """卡 spec 基线 vs spec 文件漂移检查（repo scope，change 档 report-only）。"""
    workspace = Path(root or ROOT).parent
    cards_glob_base = Path(workspace) / "workspaces"
    if not cards_glob_base.is_dir():
        c.skip("spec_drift", f"no workspaces/ under {workspace}")
        return

    card_dirs = sorted(p for p in cards_glob_base.glob("**/tasks/cards") if p.is_dir())
    md_cards = []
    json_cards = []
    for d in card_dirs:
        md_stems = {p.stem for p in d.glob("*.md")}
        md_cards.extend(sorted(d.glob("*.md")))
        for j in sorted(d.glob("T-*.json")):
            if j.name.endswith(SIDECAR_SUFFIX):
                continue
            # 修法 (a)：`aic card new` 产物的 JSON 原生卡写作 `<card_id>.json`，
            # 与渲染的 `<card_id>.md` 同 stem。同一张卡只评估一次——以 .md 当卡、
            # .json 当源；若同目录已存在 `<stem>.md` 则跳过 `<id>.json`，避免
            # 重复 WARN 与「带基线」计数虚高。仅 json（无 md）的卡仍在下方正常评估。
            if j.stem in md_stems:
                continue
            json_cards.append(j)
    if not md_cards and not json_cards:
        c.skip("spec_drift", f"no task cards under {cards_glob_base}")
        return

    render = _load_render_card()
    with_baseline = 0
    skipped_no_baseline = 0
    ok = 0

    def _evaluate(label, baseline):
        """对一份基线做漂移判定；返回 True 表示已计入 with_baseline。"""
        nonlocal with_baseline, ok
        if not isinstance(baseline, dict):
            return False
        relpath = str(baseline.get("path") or "").strip()
        expected = str(baseline.get("sha256") or "").strip().lower()
        if not relpath or not expected:
            return False
        with_baseline += 1
        spec_path = Path(relpath)
        if not spec_path.is_absolute():
            spec_path = Path(ROOT) / spec_path
        if not spec_path.is_file():
            c.warn(
                f"spec_drift: 卡 {label} 的 spec 文件缺失（基线 path: {relpath}，"
                f"sha256 {expected[:12]}…）；请用 aic card edit --spec 重算基线"
            )
            return True
        actual = hashlib.sha256(spec_path.read_bytes()).hexdigest()
        if actual != expected:
            c.warn(
                f"spec_drift: 卡 {label} 的 spec {relpath} 已漂移"
                f"（期望 sha256 {expected[:12]}… 实际 {actual[:12]}…）；"
                f"请用 aic card edit --spec 重算基线"
            )
        else:
            ok += 1
        return True

    for md in md_cards:
        label = md.stem
        rel = _rel(md, workspace)
        # JSON 源优先级：旁车 `<stem>.card.json` > card_store 原生 `<stem>.json` > md 内联字段
        sidecar = md.with_name(md.stem + SIDECAR_SUFFIX)
        native_json = md.with_name(md.stem + ".json")
        source_json = sidecar if sidecar.is_file() else (native_json if native_json.is_file() else None)
        if source_json is not None:
            try:
                baseline = _baseline_from_json(source_json)
            except Exception as exc:  # 坏 JSON 不得让 check.py 崩溃
                c.warn(f"spec_drift: {rel} 的 JSON 源 {source_json.name} 解析失败，跳过: {exc}")
                continue
        else:
            try:
                baseline = _baseline_from_md(md, render)
            except Exception as exc:
                c.warn(f"spec_drift: {rel} 解析失败，跳过: {exc}")
                continue
        if not _evaluate(label, baseline):
            skipped_no_baseline += 1

    for jp in json_cards:
        rel = _rel(jp, workspace)
        try:
            baseline = _baseline_from_json(jp)
        except Exception as exc:
            c.warn(f"spec_drift: {rel} 解析失败，跳过: {exc}")
            continue
        if not _evaluate(jp.stem, baseline):
            skipped_no_baseline += 1

    info = (
        f"spec_drift: {with_baseline} 张带 spec_baseline 的卡已校验"
        f"（{ok} 一致，{with_baseline - ok} 漂移/缺失）；"
        f"{skipped_no_baseline} 张无基线跳过"
    )
    c.infos = getattr(c, "infos", [])
    c.infos.append(info)
    print(f"  [INFO] {info}")
