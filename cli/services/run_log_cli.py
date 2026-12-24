"""`aic run-log` CLI：为当前/最近 run 生成诊断日志骨架（P119 W1）。

用法：
  aic run-log draft [run] [--repo <path>] [--base <ref>] [--workspace <path>]
                    [--project <id>] [--dry-run | --write [PATH]]

产物是 `templates/runtime/runtime-diagnostic-log.md` §Field Template 的骨架：
九节（REQUIRED_SECTIONS，单源在 cli/services/run_log.py）+ Run ID 行；
`## 修改文件` / `## 新建文件` 由 git 工作树相对基线的差异自动派生，其余节留占位。
默认只打印（dry-run）；`--write [PATH]` 才落盘，且拒绝覆盖已存在文件。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from cli.services import run_log

_AI_ROOT = Path(__file__).resolve().parents[2]
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9_-]+")
_PLACEHOLDER = "（待填）"


def _git(repo, *args):
    """在指定仓库运行 git，返回 CompletedProcess（文本模式）。"""
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
    )


def repo_root_of(repo):
    """把 --repo 或 cwd 解析为 git 仓库根；非仓库抛 ValueError。"""
    target = Path(repo).expanduser().resolve()
    if not target.exists():
        raise ValueError(f"repo path does not exist: {target}")
    result = _git(target, "rev-parse", "--show-toplevel")
    if result.returncode != 0:
        raise ValueError(
            f"not a git repository: {target} ({result.stderr.strip() or 'git failed'})"
        )
    return Path(result.stdout.strip())


def resolve_base(repo, base=None):
    """解析 diff 基线：显式 --base 优先；否则 upstream 的 merge-base，取不到用 HEAD。"""
    if base:
        check = _git(repo, "rev-parse", "--verify", f"{base}^{{commit}}")
        if check.returncode != 0:
            raise ValueError(f"invalid --base ref: {base}")
        return base
    upstream = _git(
        repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"
    )
    if upstream.returncode == 0 and upstream.stdout.strip():
        merge_base = _git(repo, "merge-base", "HEAD", upstream.stdout.strip())
        if merge_base.returncode == 0 and merge_base.stdout.strip():
            return merge_base.stdout.strip()
    head = _git(repo, "rev-parse", "--verify", "HEAD")
    if head.returncode != 0:
        raise ValueError(
            f"cannot resolve a git base in {repo}: {head.stderr.strip() or 'no HEAD'}"
        )
    return "HEAD"


def _bullets_from_name_status(output):
    """把 git diff --name-status 的输出行转成 markdown 列表项。"""
    bullets = []
    for line in output.splitlines():
        line = line.rstrip()
        if not line:
            continue
        parts = line.split("\t")
        status = parts[0]
        rest = " ".join(parts[1:]) if len(parts) > 1 else ""
        bullets.append(f"- {status} {rest}".rstrip())
    return bullets


def derive_file_lists(repo, base=None):
    """派生 (修改文件列表, 新建文件列表)：相对基线的未提交+已提交改动，含未跟踪新增。"""
    base_ref = resolve_base(repo, base)
    diff = _git(repo, "diff", "--name-status", base_ref)
    if diff.returncode != 0:
        raise ValueError(f"git diff failed: {diff.stderr.strip()}")
    modified = _bullets_from_name_status(diff.stdout)

    added_diff = _git(repo, "diff", "--name-status", "--diff-filter=A", base_ref)
    if added_diff.returncode != 0:
        raise ValueError(f"git diff --diff-filter=A failed: {added_diff.stderr.strip()}")
    added = _bullets_from_name_status(added_diff.stdout)

    status = _git(repo, "status", "--porcelain")
    if status.returncode != 0:
        raise ValueError(f"git status failed: {status.stderr.strip()}")
    untracked = []
    for line in status.stdout.splitlines():
        if line.startswith("?? "):
            untracked.append(f"- ?? {line[3:]}")
    added.extend(sorted(untracked))
    return modified, added


def default_output_path(workspace, workflow, now=None):
    """默认落盘路径：<workspace>/logs/<workflow>-<YYYYMMDD-HHMMSS>.md。"""
    now = now or datetime.now()
    safe = _SAFE_NAME_RE.sub("-", workflow).strip("-") or "run"
    return Path(workspace) / "logs" / f"{safe}-{now.strftime('%Y%m%d-%H%M%S')}.md"


def build_skeleton(run_id, workflow, project_id=None, task_id=None, change_id=None,
                   modified=(), added=(), now=None):
    """构造诊断日志骨架文本（九节 + Run ID 行，Run ID 整行匹配 _RUN_ID_LINE_RE）。"""
    now = now or datetime.now()
    identity = [f"- Run ID: `{run_id}`", f"- Workflow: `{workflow}`"]
    if project_id:
        identity.append(f"- Project: `{project_id}`")
    if change_id:
        identity.append(f"- Change: `{change_id}`")
    if task_id:
        identity.append(f"- Task: `{task_id}`")
    contents = {
        "## 运行对象": identity,
        "## 结果": [_PLACEHOLDER],
        "## 验证 (gate)": [_PLACEHOLDER],
        "## 修改文件": list(modified) or ["- （无）"],
        "## 新建文件": list(added) or ["- （无）"],
        "## 偏差 (L1/L2)": [
            "（待填：Change Control 变更分类，由运行/评审时人工判断）"
        ],
        "## 风险": [_PLACEHOLDER],
        "## 下一步建议": [_PLACEHOLDER],
        "## Reflection (五问)": [
            "（待填：Simpler impl / Duplication / Standards / "
            "Over-engineering / Completeness 各一行）"
        ],
    }
    lines = [
        f"# {workflow} 运行诊断 — {now.strftime('%Y-%m-%d %H:%M')}",
        "",
    ]
    for section in run_log.REQUIRED_SECTIONS:
        lines.append(section)
        lines.extend(contents.get(section, [_PLACEHOLDER]))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _resolve_run_target(args):
    """解析 run 目标：位置参数 run（文件/目录）优先，否则取最新 run。"""
    if args.run:
        target = Path(args.run).expanduser()
        if target.is_dir():
            files = sorted(target.glob("*.jsonl"))
            if not files:
                raise ValueError(f"no .jsonl run files under: {target}")
            return max(files, key=lambda item: item.stat().st_mtime)
        if not target.is_file():
            raise ValueError(f"run log not found: {target}")
        return target
    workspace = Path(args.workspace).expanduser() if args.workspace else _AI_ROOT.parent
    target = run_log.latest_run_file(workspace, args.project)
    if target is None:
        raise ValueError(f"no run log found under: {workspace}")
    return target


def _draft(args):
    target = _resolve_run_target(args)
    events = run_log.read_events(target)
    if not events:
        raise ValueError(f"empty run log: {target}")
    run_id = events[0].get("run_id")
    if not isinstance(run_id, str) or not run_id:
        raise ValueError(f"no run_id in {target}")
    payload = events[0].get("payload") if isinstance(events[0].get("payload"), dict) else {}
    workflow = payload.get("name") or "run"
    project_id = payload.get("project_id")
    task_id = payload.get("task_id")
    change_id = payload.get("change_id")
    if not isinstance(project_id, str) or not project_id:
        project_id = None
    if not isinstance(task_id, str) or not task_id:
        task_id = None
    if not isinstance(change_id, str) or not change_id:
        change_id = None

    repo = repo_root_of(args.repo if args.repo else Path.cwd())
    modified, added = derive_file_lists(repo, args.base)
    now = datetime.now()
    content = build_skeleton(
        run_id, workflow, project_id=project_id, task_id=task_id,
        change_id=change_id, modified=modified, added=added, now=now,
    )
    workspace = None
    if args.workspace:
        workspace = Path(args.workspace).expanduser()
    elif isinstance(payload.get("workspace_root"), str) and payload.get("workspace_root"):
        workspace = Path(payload["workspace_root"])
    else:
        workspace = _AI_ROOT.parent
    if args.write is None:
        sys.stdout.write(content)
        print(
            f"# dry-run（未写入）；用 --write [路径] 落盘，默认 "
            f"{default_output_path(workspace, workflow, now)}",
            file=sys.stderr,
        )
        return 0
    if args.write:
        out_path = Path(args.write).expanduser()
    else:
        out_path = default_output_path(workspace, workflow, now)
    if out_path.exists():
        raise ValueError(f"refuse to overwrite existing file: {out_path}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding="utf-8")
    print(f"✓ {out_path}")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="aic run-log",
        description="run 诊断日志骨架生成（P119 W1）",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    draft = sub.add_parser(
        "draft",
        help="为当前/最近 run 生成诊断日志骨架（默认只打印，--write 才落盘）",
    )
    draft.add_argument(
        "run", nargs="?", default=None,
        help="run .jsonl 文件或 runs 目录（默认取最新 run）",
    )
    draft.add_argument("--repo", help="用于派生文件名单的 git 仓库（默认 cwd）")
    draft.add_argument(
        "--base", default=None,
        help="diff 基线 ref（默认 upstream 的 merge-base，取不到用 HEAD）",
    )
    draft.add_argument(
        "--workspace", default=None,
        help="workspace 根（默认取 run_started 的 workspace_root 或 ai-system 上级目录）",
    )
    draft.add_argument(
        "--project", default=None,
        help="只在 workspaces/<project>/runs 下找最新 run",
    )
    mode = draft.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run", action="store_true", default=False,
        help="只打印不落盘（默认行为）",
    )
    mode.add_argument(
        "--write", nargs="?", const="", default=None, metavar="PATH",
        help="落盘；省略 PATH 时用默认 <workspace>/logs/<workflow>-<ts>.md",
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "draft":
            return _draft(args)
    except (OSError, ValueError) as exc:
        print(f"[aic run-log] ERROR: {exc}", file=sys.stderr)
        return 2
    parser.error("unknown run-log command")
    return 2


if __name__ == "__main__":
    sys.exit(main())
