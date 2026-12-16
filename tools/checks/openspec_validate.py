"""第 50 项 openspec_validate —— change 级 delta spec 必须能被 `openspec-cn validate` 通过（v1）。

背景
----
canonical spec 的合并只在 `openspec-cn archive` 发生；在那之前，一份用散文 + 表格
写的 `specs/<capability>/spec.md` 在 `openspec-cn validate` 眼里就是「没有 delta 章节」
——归档时既不进主 spec，也没有任何信号。仓库里此前没有任何门禁调过 `validate`：
2026-12-15 全量实测 18 个 workspace 根 / 38 个 change = 73 ERROR + 273 WARNING。

本检查把 `openspec-cn validate --changes --json --no-interactive` 接成 change 档的
repo 腿：

* 每个 workspace 根调用一次（cwd = 根，`--changes` 一次校验该根下全部 change）；
* JSON `items[].issues[].level` 是大写：`ERROR` → `c.error`、`WARNING` → `c.warn`、
  其余（`INFO`）忽略；不是 0 退出码但有 JSON 时照常解析；
* 存量债由 `config/openspec-validate-allow.yaml`（`workspace` + `change` + `why`）压住；
  **条目过期（change 已无 finding）→ WARN 提示删除**；未登记的 change 新增违规照常
  计入 error/warn（裸 `check.py` 不受存量影响，仍 PASS）；
* `openspec-cn` 不在 PATH → `c.skip`（没有执行不得伪装成 PASS）；
* 只读：不写盘、不改 spec.md、不跑 archive。

性能（2026-12-15 实测）：18 个根顺序 35.7s → `ThreadPoolExecutor(max_workers=8)` 6.9s。
"""

from __future__ import annotations

import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .base import ROOT, load_yaml

# 扫描范围：工作区根下每个 workspace 的 openspec/changes/<change>。
SCAN_GLOB = "workspaces/*/openspec/changes/*"
CLI = "openspec-cn"
TIMEOUT_SECONDS = 180
MAX_WORKERS = 8
ALLOW_REL = Path("config") / "openspec-validate-allow.yaml"
INFO_NAME = "openspec_validate"
LEVEL_ERROR = "ERROR"
LEVEL_WARNING = "WARNING"


def workspace_change_roots(ws_root):
    """含 `openspec/changes/*` 的 workspace 根目录（排序去重）。"""
    roots = {
        path.parents[2]
        for path in ws_root.glob(SCAN_GLOB)
        if path.is_dir()
    }
    return sorted(roots, key=lambda p: p.as_posix())


def _load_allow(root):
    """({(workspace, change)}, error-or-None)."""
    path = Path(root) / ALLOW_REL
    if not path.exists():
        return set(), None
    data = load_yaml(path)
    if not isinstance(data, dict) or "__error__" in data:
        return set(), f"unreadable {ALLOW_REL} — allowlist ignored"
    allowed = set()
    for item in data.get("allow") or []:
        if not isinstance(item, dict):
            continue
        workspace = str(item.get("workspace", "")).strip()
        change = str(item.get("change", "")).strip()
        if workspace and change:
            allowed.add((workspace, change))
    return allowed, None


def _run_validate(root):
    """跑一次 `--changes` 批量校验，返回 `(payload-or-None, error-or-None)`。"""
    try:
        proc = subprocess.run(
            [CLI, "validate", "--changes", "--json", "--no-interactive"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return None, f"{CLI} validate timeout after {TIMEOUT_SECONDS}s"
    except OSError as exc:
        return None, f"cannot run {CLI}: {exc}"

    try:
        payload = json.loads(proc.stdout)
    except ValueError:
        return None, f"输出不是 JSON（exit {proc.returncode}）: {proc.stdout[:200]!r}"
    if not isinstance(payload, dict):
        return None, "输出 JSON 顶层不是对象"
    if not isinstance(payload.get("items"), list):
        return None, "输出 JSON 缺少 items 列表"
    return payload, None


def _validated(root):
    """(root, items-or-None, error-or-None) —— 供线程池并行调用。"""
    payload, error = _run_validate(root)
    if error:
        return root, None, error
    return root, payload["items"], None


def _emit_info(c, message):
    """INFO 约定（与 contract_yaml / review_independence 一致）：记 1 条 + 打 1 条。"""
    c.infos = getattr(c, "infos", [])
    c.infos.append(message)
    print(f"  [INFO] {message}")


def check_openspec_validate(c, root=None):
    """校验各 workspace 的 change 级 delta spec 能通过 `openspec-cn validate`。"""
    repo = Path(root or ROOT)
    ws_root = repo.parent
    roots = workspace_change_roots(ws_root)

    if not roots:
        _emit_info(
            c,
            f"{INFO_NAME}: no openspec/changes under {ws_root.as_posix()}"
            "/workspaces（跳过，不告警）",
        )
        return

    if shutil.which(CLI) is None:
        c.skip(INFO_NAME, f"{CLI} 未安装（npm i -g @studyzy/openspec-cn@2.4.1）")
        return

    allowed, error = _load_allow(repo)
    if error:
        c.warn(f"{INFO_NAME}: {error}")

    workers = min(MAX_WORKERS, len(roots))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(_validated, roots))

    hit = set()
    changes = 0
    errors = 0
    warns = 0
    infos = 0
    known = 0

    for root_path, items, error in results:
        workspace = root_path.name
        if error:
            c.error(f"{INFO_NAME}: {workspace}: openspec-cn 调用失败: {error}")
            continue

        for item in items:
            if not isinstance(item, dict):
                continue
            changes += 1
            change = str(item.get("id", "")).strip()
            for issue in item.get("issues") or []:
                if not isinstance(issue, dict):
                    continue
                level = str(issue.get("level", "")).upper()
                if level not in (LEVEL_ERROR, LEVEL_WARNING):
                    infos += 1
                    continue
                if level == LEVEL_ERROR:
                    errors += 1
                else:
                    warns += 1
                if (workspace, change) in allowed:
                    hit.add((workspace, change))
                    known += 1
                    continue
                text = str(issue.get("message", "")).strip()
                where = f"{workspace}/{change}: {text}"
                if level == LEVEL_ERROR:
                    c.error(where)
                else:
                    c.warn(where)

    for workspace, change in sorted(allowed - hit):
        c.warn(
            f"{INFO_NAME}: 条目 {workspace}/{change} 已无 finding，"
            f"请删除 {ALLOW_REL} 中的该条"
        )

    _emit_info(
        c,
        f"{INFO_NAME}: roots={len(roots)} changes={changes} error={errors} "
        f"warning={warns} info={infos} allowlisted={known} "
        f"allow_entries={len(allowed)} expired={len(allowed - hit)}",
    )