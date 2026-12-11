"""t81 / P2：scope_guard —— 结构化卡「改动越界」检查（report-only，v1 最小可靠性）。

只对**携带 `in_scope` 字段**的结构化卡做机械判定：把该卡对应的实际改动路径
（changedPaths）与 `in_scope ∪ out_of_scope` 比对，任一改动路径落在范围之外
→ 一条 **WARN**（列出越界路径 + 卡 id）。report-only：绝不产生 error。

changedPaths 解析链（优先，逐级降级；任一步取不到 → `SKIP(INFO)`，绝不 error）：
  卡文件路径 → 项目（workspaces/<project>/…）→ `workspaces/<project>/workspace.yaml`
  → `repository.available[]` 选 service → `projects/<service>`（repository_root/路径）
  → `git -C <repo> diff --name-only <base_commit>..<dev_branch>`。

安全边界（v1）：
  * 无 `in_scope` 字段的卡（batch2 全部 + 存量 270 张 md-only legacy 卡）→ 直接跳过，
    不读 git、0 WARN 0 error。
  * 无 workspace.yaml / 无 repository 映射 / 仓库目录缺失 / 非 git / base_commit 或
    dev_branch 缺失 / git diff 失败 → SKIP(INFO)，不崩溃、不产生 error。
  * 坏 JSON 源 → 跳过并 WARN（report-only，不中断其它卡）。
本检查只读，不写盘、不改任何卡。
"""

from __future__ import annotations

import fnmatch
import json
import subprocess
from pathlib import Path

try:
    import yaml
except Exception:  # pragma: no cover - yaml 是既有依赖
    yaml = None

from .base import ROOT

SIDECAR_SUFFIX = ".card.json"


def _norm(path):
    """统一为 POSIX 风格、去前导 ./，便于与 in_scope 条目比较。"""
    p = str(path).replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    return p


def _in_scope(path, scopes):
    """判断单个改动路径是否落在给定 scope 条目集合内（精确 / 目录前缀 / glob）。"""
    target = _norm(path)
    for raw in scopes:
        entry = _norm(raw).rstrip("/")
        if not entry:
            continue
        if target == entry or target.startswith(entry + "/"):
            return True
        if fnmatch.fnmatch(target, entry):
            return True
        if fnmatch.fnmatch(target, entry + "/*"):
            return True
    return False


def _load_render_card():
    import importlib.util

    path = Path(ROOT) / "tools" / "render-card.py"
    spec = importlib.util.spec_from_file_location("_render_card_scope", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _frontmatter_from_md(md, render):
    data = render.md_to_json(md.read_text(encoding="utf-8"), source_path=str(md))
    fm = data.get("frontmatter") if isinstance(data, dict) else None
    return fm if isinstance(fm, dict) else {}


def _frontmatter_from_json(json_path):
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    fm = data.get("frontmatter") if isinstance(data, dict) else None
    return fm if isinstance(fm, dict) else {}


def _card_frontmatter(md, render):
    """返回 (frontmatter, 坏的 JSON 源名或 None)。旁车/原生 JSON 优先，其次 md 内联。"""
    sidecar = md.with_name(md.stem + SIDECAR_SUFFIX)
    native = md.with_name(md.stem + ".json")
    source = sidecar if sidecar.is_file() else (native if native.is_file() else None)
    if source is not None:
        try:
            return _frontmatter_from_json(source), None
        except Exception:
            return {}, source.name
    return _frontmatter_from_md(md, render), None


def _changed_paths(card_path, frontmatter, workspace):
    """按 workspace.yaml → service → projects/<svc> → git diff 解析实际改动路径。

    返回 (paths, None) 或 (None, skip_reason)。任何不确定都走 skip，不 error。
    """
    try:
        rel = Path(card_path).relative_to(Path(workspace) / "workspaces")
    except ValueError:
        return None, "卡片不在 workspaces/<project>/ 下"
    project = rel.parts[0] if rel.parts else ""
    ws_yaml = Path(workspace) / "workspaces" / project / "workspace.yaml"
    if not ws_yaml.is_file():
        return None, f"无 workspace.yaml（{project}）"
    if yaml is None:
        return None, "PyYAML 不可用"
    try:
        data = yaml.safe_load(ws_yaml.read_text(encoding="utf-8")) or {}
    except Exception as exc:
        return None, f"workspace.yaml 解析失败: {exc}"

    env = data.get("environment") or {}
    repo_root_rel = str(env.get("repository_root") or "projects").strip() or "projects"
    avail = ((data.get("repository") or {}).get("available")) or []
    if not avail:
        return None, "workspace.yaml 无 repository.available"

    service = str(frontmatter.get("service") or "").strip()
    entry = None
    if service:
        for it in avail:
            if str(it.get("service") or "").strip() == service:
                entry = it
                break
        if entry is None:
            return None, f"卡 service={service!r} 不在 workspace.yaml 映射中"
    elif len(avail) == 1:
        entry = avail[0]
    else:
        return None, "多服务且卡未声明 service，无法定位仓库"

    repo_dir = Path(workspace) / repo_root_rel / str(entry.get("path") or entry.get("service") or "")
    if not repo_dir.is_dir():
        return None, f"仓库目录不存在: {repo_dir}"
    base = str(entry.get("base_commit") or "").strip()
    dev = str(entry.get("dev_branch") or "").strip()
    if not base or not dev:
        return None, "workspace.yaml 缺 base_commit 或 dev_branch"

    try:
        out = subprocess.run(
            ["git", "-C", str(repo_dir), "diff", "--name-only", f"{base}..{dev}"],
            capture_output=True, text=True, timeout=30,
        )
    except Exception as exc:
        return None, f"git diff 执行失败: {exc}"
    if out.returncode != 0:
        return None, f"git diff 失败（非 git 或无该 ref）: {out.stderr.strip()[:120]}"
    paths = [_norm(x) for x in out.stdout.splitlines() if x.strip()]
    return paths, None


def check_scope_guard(c, root=None):
    """结构化卡越界改动检查（repo scope，change 档 report-only）。"""
    workspace = Path(root or ROOT).parent
    ws_base = Path(workspace) / "workspaces"
    if not ws_base.is_dir():
        c.skip("scope_guard", f"no workspaces/ under {workspace}")
        return

    card_dirs = sorted(p for p in ws_base.glob("**/tasks/cards") if p.is_dir())
    md_cards, json_cards = [], []
    for d in card_dirs:
        md_stems = {p.stem for p in d.glob("*.md")}
        md_cards.extend(sorted(d.glob("*.md")))
        for j in sorted(d.glob("T-*.json")):
            if j.name.endswith(SIDECAR_SUFFIX):
                continue
            if j.stem in md_stems:  # 同 stem 以 md 为卡、json 为源（与 spec_drift 一致）
                continue
            json_cards.append(j)
    if not md_cards and not json_cards:
        c.skip("scope_guard", f"no task cards under {ws_base}")
        return

    render = _load_render_card()
    checked = 0
    violations = 0
    no_field = 0
    skipped = 0

    def _process(label, card_path, frontmatter, bad_json=None):
        nonlocal checked, violations, no_field, skipped
        if bad_json:
            c.warn(f"scope_guard: 卡 {label} 的 JSON 源 {bad_json} 解析失败，跳过")
            skipped += 1
            return
        in_scope = frontmatter.get("in_scope")
        if not isinstance(in_scope, list) or not in_scope:
            no_field += 1
            return
        out_of_scope = frontmatter.get("out_of_scope")
        if not isinstance(out_of_scope, list):
            out_of_scope = []
        allowed = list(in_scope) + list(out_of_scope)
        paths, reason = _changed_paths(card_path, frontmatter, workspace)
        if paths is None:
            c.skip("scope_guard", f"卡 {label}: {reason}")
            skipped += 1
            return
        checked += 1
        outside = [p for p in paths if not _in_scope(p, allowed)]
        if outside:
            violations += 1
            shown = ", ".join(outside[:10]) + (" …" if len(outside) > 10 else "")
            c.warn(
                f"scope_guard: 卡 {label} 的改动越界（{len(outside)} 个路径不在 "
                f"in_scope∪out_of_scope 内）: {shown}"
            )

    for md in md_cards:
        fm, bad = _card_frontmatter(md, render)
        _process(md.stem, md, fm, bad)
    for jp in json_cards:
        try:
            fm = _frontmatter_from_json(jp)
            bad = None
        except Exception:
            fm, bad = {}, jp.name
        _process(jp.stem, jp, fm, bad)

    info = (
        f"scope_guard: {checked} 张带 in_scope 的卡已校验（{violations} 越界）；"
        f"{no_field} 张无 in_scope 跳过；{skipped} 张因无法解析 git/JSON 跳过"
    )
    c.infos = getattr(c, "infos", [])
    c.infos.append(info)
    print(f"  [INFO] {info}")
