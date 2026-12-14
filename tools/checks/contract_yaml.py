"""第 49 项 contract_yaml —— 契约 YAML 必须可解析且顶层为 mapping（report-only，v1）。

背景
----
`config/**/*.yaml` 已由 `checks/config_yaml.py`（P60 fail-loud）严格校验，但**契约**文件
（`<workspace>/workspaces/*/openspec/changes/*/contracts/**/*.yml|*.yaml`）此前无人检查：
一个手改破坏块标量缩进、或生成器产物被截断的 `.yml`，照样能通过 `check.py` PASS——
直到下游读契约的运行时 `yaml.safe_load` 崩掉才暴露。

本检查把这种「挂着 .yml 后缀却不可解析」的契约文件变成**可见信号**：

* 解析失败 → 1 条 WARN，带 `相对路径:行,列` 与 `problem` 原文；
* 读不出来（权限/编码/被目录占用）→ 1 条 WARN；
* 解析成功但顶层不是 mapping（list / 标量）→ 1 条 WARN；
* 空文档（`safe_load` 返回 None，含纯注释/空文件）→ 只记 INFO，不当错；
* 无任何契约文件 → 1 条 INFO 说明跳过，绝不 warn。

**AUTO-GENERATED 提示**：首 10 行含 `AUTO-GENERATED` 的生成器产物，解析失败时提示语
追加「自动生成，需修源文件后重跑生成器」——否则修完又会被下一次生成覆盖。

v1 为 **report-only**：任何情况下 0 error（坏文件也只是 WARN），不写盘、不修改任何契约
文件、不介入 `tools/check.py` 主流程。每个文件至多 1 条 WARN。
"""

from __future__ import annotations

from pathlib import Path

import yaml

from .base import ROOT

# 扫描范围：每个 workspace 的每个 change 下的 contracts/ 目录（含子目录）。
SCAN_GLOB = "workspaces/*/openspec/changes/*/contracts"
SUFFIXES = ("*.yml", "*.yaml")
AUTO_MARKER = "AUTO-GENERATED"
AUTO_HINT = "自动生成，需修源文件后重跑生成器"
INFO_NAME = "contract_yaml"


def contract_roots(ws_root):
    """返回存在的 `workspaces/*/openspec/changes/*/contracts` 目录（排序去重）。"""
    roots = [p for p in ws_root.glob(SCAN_GLOB) if p.is_dir()]
    return sorted(set(roots), key=lambda p: p.as_posix())


def iter_contract_files(ws_root):
    """契约 YAML 文件清单（`*.yml` + `*.yaml`，递归，排序去重）。"""
    files = []
    for directory in contract_roots(ws_root):
        for pattern in SUFFIXES:
            files.extend(p for p in directory.rglob(pattern) if p.is_file())
    return sorted(set(files), key=lambda p: p.as_posix())


def _rel(path, base):
    """相对 workspace 根的 POSIX 路径（不在其下时退回绝对路径，保证可报告）。"""
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.as_posix()


def is_auto_generated(path):
    """首 10 行是否含 AUTO-GENERATED 标记（生成器产物）。读失败按「非自动生成」处理。"""
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            head = [handle.readline() for _ in range(10)]
    except OSError:
        return False
    return any(AUTO_MARKER in line for line in head)


def _where(exc):
    """从 `yaml.YAMLError` 取 `(行, 列)`（1 基）；取不到时给 `?,?`。"""
    mark = getattr(exc, "problem_mark", None)
    if mark is None:
        return "?,?"
    return f"{mark.line + 1},{mark.column + 1}"


def _emit_info(c, message):
    """INFO 约定（与 language_gate_evidence / review_independence 一致）：记 1 条 + 打 1 条。"""
    c.infos = getattr(c, "infos", [])
    c.infos.append(message)
    print(f"  [INFO] {message}")


def check_contract_yaml(c, root=None):
    """校验各 workspace 的 contracts 目录下每个 YAML 契约文件（report-only）。"""
    ws_root = Path(root or ROOT).parent
    files = iter_contract_files(ws_root)

    if not files:
        _emit_info(
            c,
            f"{INFO_NAME}: no contract YAML under {ws_root.as_posix()}/"
            "workspaces/*/openspec/changes/*/contracts（跳过，不告警）",
        )
        return

    ok = 0
    warned = 0
    empty = 0

    for path in files:
        rel = _rel(path, ws_root)

        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            c.warn(f"{rel}: 文件不可读（unreadable）: {exc}")
            warned += 1
            continue

        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            problem = getattr(exc, "problem", None) or exc.__class__.__name__
            message = f"{rel}:{_where(exc)}: YAML 解析失败（parse error）: {problem}"
            if is_auto_generated(path):
                message += f"（{AUTO_HINT}）"
            c.warn(message)
            warned += 1
            continue

        if data is None:
            # 空文件 / 纯注释：不是错，只记 INFO，避免把空文档当坏契约。
            empty += 1
            continue

        if not isinstance(data, dict):
            c.warn(
                f"{rel}: 顶层必须是 mapping，实际是 {type(data).__name__}"
                "（top level must be a mapping）"
            )
            warned += 1
            continue

        ok += 1

    _emit_info(
        c,
        f"{INFO_NAME}: files={len(files)} ok={ok} warned={warned} empty={empty} "
        f"contracts_dirs={len(contract_roots(ws_root))}",
    )
