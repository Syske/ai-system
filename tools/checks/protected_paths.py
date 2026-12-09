"""受保护路径检测（P72）。

判据（清单唯一来源：config/protected-paths.yaml）：
1. 受保护路径**缺失**（被删/被改名）→ 按清单 missing 强度（error / warn）
2. 受保护路径在 git 工作树/暂存区显示为**删除或重命名** → error
   例外：删除路径在 `confirmed_deletions` 中**逐条精确登记**（用户已批准）→
   改为输出一条 [INFO] 放行提示（含 path 与 approved_by），不报 error。
   未登记删除、以及任何 rename（改名≠确认删除）仍 error。
3. 历史位置（仓库内 logs/、metrics/）**出现** → warn（回归信号）
4. 非 git 仓库 / git 不可用 → warn（不阻断）

诚实边界：本检测只能**事后发现**，无法阻止命令本身（git 无 pre-clean 钩子）。
预防靠三层：位置（运行时态在仓库外）+ Always-Load 规则（默认拒绝）+ 本检测。
事故依据：reports/incidents/INCIDENT-2026-09-24-ignored-state-wipe.md
"""

import os
import subprocess
from pathlib import Path

from .base import ROOT, load_yaml

CONFIG_REL = Path("config") / "protected-paths.yaml"

SPEC = ROOT / CONFIG_REL

# confirmed_deletions 每条记录必须具备的字段（缺一 → 该条忽略并告警）
CONFIRMED_REQUIRED_FIELDS = ("path", "date", "reason", "approved_by", "approval_ref")


def resolve(entry, root):
    """把清单条目解析为绝对路径（<repo> / <workspace> / ~ 三种占位符）。"""
    text = str(entry).strip()
    if text.startswith("<repo>/"):
        return Path(root) / text[len("<repo>/"):]
    if text.startswith("<workspace>/"):
        return Path(root).parent / text[len("<workspace>/"):]
    if text.startswith("~/"):
        return Path.home() / text[2:]
    return Path(text)


def load_spec(root):
    """读取清单；返回 dict；文件缺失/不可解析 → {__error__: ...}。"""
    path = Path(root) / CONFIG_REL
    if not path.exists():
        return {"__error__": f"missing {CONFIG_REL}"}
    data = load_yaml(path)
    if not isinstance(data, dict) or "__error__" in data:
        return {"__error__": f"unreadable {CONFIG_REL}"}
    return data


def load_confirmed_deletions(spec):
    """解析 confirmed_deletions 区块 → {仓库相对路径: 记录 dict}。

    支持两种形状：区块本身是列表，或区块是 {version, note, entries: [...]}。
    只按 path 字段做**精确**键，不做任何前缀/glob 展开。
    """
    block = spec.get("confirmed_deletions")
    if not block:
        return {}
    if isinstance(block, dict):
        entries = block.get("entries") or []
    elif isinstance(block, list):
        entries = block
    else:
        entries = []
    out = {}
    for rec in entries:
        if not isinstance(rec, dict):
            continue
        raw = str(rec.get("path") or "").strip()
        if not raw:
            continue
        # path 字段支持 `<repo>/` 占位前缀（与清单其它条目一致）；登记键统一为
        # 仓库相对 POSIX 路径，与 `git status` 输出逐字比较。用占位前缀还能避免
        # tools/path-audit.py 把「已被删除的文件」误当成存活引用（其 PATH_RE 的
        # 负向后顾会跳过 `/` 之后的顶层目录名）。
        if raw.startswith("<repo>/"):
            key = raw[len("<repo>/"):]
        elif raw.startswith("./"):
            key = raw[2:]
        else:
            key = raw
        out[key] = rec
    return out


def _git_status_entries(root):
    """git status --porcelain -z → {仓库相对路径: 'deleted'|'renamed'}；非 git → None。

    纯删除记为 'deleted'；重命名/复制的新旧两条都记为 'renamed'（rename 不是
    「确认删除」，门禁必须继续报 error，故与 'deleted' 区分）。
    -z（B2-03）：输出**原始字节**，无 C-style 引号/转义。原先的
    `entry.strip('"')` 只能还原「含空格」一类，反斜杠/引号/制表符仍带转义，
    会产出不存在的路径 → 保护路径判定漏判。不用 text=True：路径是字节。
    """
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain", "-z"],
            capture_output=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    result = {}
    fields = out.stdout.split(b"\0")
    i = 0
    while i < len(fields):
        fld = fields[i]
        i += 1
        if len(fld) < 4:
            continue
        code = fld[:2].decode("ascii", "replace")
        entry = os.fsdecode(fld[3:])          # 原始字节路径
        if "D" not in code and "R" not in code:
            continue
        if "R" in code:
            # -z 下 rename 为两个字段：本字段是**新路径**，紧随的是**旧路径**。
            # 保护路径判定**新旧都要**（旧路径被腾空也算改动），且都标 renamed。
            result[entry] = "renamed"
            if i < len(fields):
                old = os.fsdecode(fields[i])
                i += 1
                if old:
                    result[old] = "renamed"
        else:
            result[entry] = "deleted"
    return result


def _git_deleted_paths(root):
    """兼容旧签名：处于删除/改名状态的仓库相对路径**集合**；非 git → None。

    仅供既有调用方/测试使用；门禁主体用 `_git_status_entries` 以区分 deleted/renamed。
    """
    entries = _git_status_entries(root)
    return None if entries is None else set(entries)


def _note(c, msg):
    """记录一条**非阻断**信息（放行/审计提示）。

    既不进 error 也不进 warn 桶（避免把「已批准」当成告警噪音、污染 warning 计数）；
    但仍写入 c.infos 并打印到 stdout，保证「不静默放行」。
    """
    infos = getattr(c, "infos", None)
    if infos is None:
        infos = []
        setattr(c, "infos", infos)
    infos.append(msg)
    print(f"  [INFO] {msg}")


def check_protected_paths(c, root=None):
    """P72 检测主体（root 可注入，便于单测）。"""
    root = Path(root or ROOT)
    spec = load_spec(root)
    if "__error__" in spec:
        c.warn(f"protected-paths: {spec['__error__']} (P72 check skipped)")
        return

    confirmed = load_confirmed_deletions(spec)
    git_entries = _git_status_entries(root)

    # ---- 已确认删除：先对账，产出放行提示 / 记录 rename 冲突 ----
    approved = set()          # 已批准且确为「删除」的路径
    handled = set()           # 本函数已就「已确认」做过裁决的路径（避免类循环重复报）
    if git_entries is not None:
        for path, rec in confirmed.items():
            missing = [k for k in CONFIRMED_REQUIRED_FIELDS
                       if not str(rec.get(k, "")).strip()]
            if missing:
                c.warn(
                    f"confirmed_deletions: '{path}' missing required field(s) "
                    f"{missing} — entry ignored, deletion (if any) still errors "
                    f"(see {CONFIG_REL})"
                )
                continue                       # 不加入 handled：交给类循环按未授权处理
            kind = git_entries.get(path)
            if kind == "deleted":
                _note(
                    c,
                    f"confirmed deletion (approved): {path} — "
                    f"approved_by={rec.get('approved_by')} on {rec.get('date')} "
                    f"({rec.get('approval_ref')})",
                )
                approved.add(path)
                handled.add(path)
            elif kind == "renamed":
                c.error(
                    f"confirmed deletion path renamed, not deleted: {path} — "
                    "a rename is NOT an approved deletion; restore it or record the "
                    f"rename explicitly (see {CONFIG_REL})"
                )
                handled.add(path)

    for klass in spec.get("classes") or []:
        strength = str(klass.get("missing", "error")).lower()
        why = klass.get("why", "")
        for entry in klass.get("paths") or []:
            target = resolve(entry, root)
            if not target.exists():
                msg = (f"protected path missing: {entry} [{klass.get('id')}] — {why}"
                       f" (see {CONFIG_REL})")
                c.error(msg) if strength == "error" else c.warn(msg)
                continue
            try:
                rel = target.relative_to(root).as_posix()
            except ValueError:
                continue                          # 工作区/家目录项不参与仓库内 git 判据
            if git_entries is None:
                continue
            # 该受保护目录下（含目录本体）所有 git 删除/改名条目
            matched = sorted(
                d for d in git_entries if d == rel or d.startswith(rel + "/")
            )
            for d in matched:
                if d in handled:
                    continue                      # 已批准删除 / 已就 rename 报过
                c.error(
                    f"protected path deleted/renamed in git: {d} [{klass.get('id')}]"
                    f" — restore it or get explicit user confirmation (see {CONFIG_REL})"
                )

    if git_entries is None:
        c.warn("protected-paths: not a git work tree — deletion detection limited (P72)")

    for entry in spec.get("regression") or []:
        target = resolve(entry, root)
        if target.exists():
            c.warn(
                f"runtime state found inside the repo: {entry} — "
                "runtime state lives at workspace level (<workspace>/logs|metrics); "
                "presence signals a regression (see tools/runtime_state.py)"
            )
