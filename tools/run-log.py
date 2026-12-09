#!/usr/bin/env python3
"""P0-3：run 日志对外入口。

`check` 比对「phase 声明的 skill」与本次 run 的 `agent_launched` 事件里记录的
skill，缺任一即退出 1 并打印缺失项；齐全退出 0。只读事件，不重新实现日志语义。
`trailer` 打印当前/最近 run 的 `Aic-Run-Id: <run_id>` 行，供提交 commit 时粘贴。
"""

import argparse
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from cli.services import run_log  # noqa: E402
from cli.services.prompt_builder import _frontmatter_phases  # noqa: E402


def _workflow_path(value, ai_root):
    """把 workflow 名称或路径解析为 md 文件；无法解析返回 None。"""
    path = Path(value)
    if path.is_file():
        return path

    candidate = Path(ai_root) / "workflows" / f"{value}.md"
    if candidate.is_file():
        return candidate

    return None


def _run_name(events):
    """从 run_started 事件取本次 run 的名称（通常是 workflow 名）。"""
    for event in events:
        if event.get("event") == "run_started":
            name = event.get("payload", {}).get("name")
            if isinstance(name, str) and name:
                return name
    return None


def _declared_skills(events, workflow, phase, explicit, ai_root):
    """解析 phase 声明的 skill 列表。

    显式 `--skill` 优先；否则按 workflow 的 frontmatter 读取（给了 `--phase`
    就只取该 phase，否则取全部 phase 的并集）。workflow 缺失时返回空列表。
    """
    if explicit:
        return list(explicit)

    name = workflow or _run_name(events)
    if not name:
        return []

    path = _workflow_path(name, ai_root)
    if path is None:
        if workflow:
            raise ValueError(f"workflow not found: {workflow}")
        return []

    phases = _frontmatter_phases(path)
    if phase:
        matched = [
            item
            for item in phases
            if item.get("id") == phase or item.get("name") == phase
        ]
        if not matched:
            known = ", ".join(
                str(item.get("id") or item.get("name") or "?")
                for item in phases
            )
            raise ValueError(
                f"phase not found in {path}: {phase} (known: {known})"
            )
        phases = matched

    declared = []
    for item in phases:
        for skill in item.get("skills") or []:
            if skill not in declared:
                declared.append(skill)
    return declared


def _check(args):
    try:
        events = run_log.read_events(args.run_dir)
    except (OSError, ValueError) as exc:
        print(f"ERROR: cannot read run events: {exc}", file=sys.stderr)
        return 1

    try:
        declared = _declared_skills(
            events,
            args.workflow,
            args.phase,
            args.skill,
            AI_ROOT,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    recorded = run_log.recorded_skills(events)
    missing = [skill for skill in declared if skill not in recorded]

    run_id = events[0].get("run_id") if events else "?"
    if missing:
        print(f"FAIL: run {run_id} missing skill event(s):")
        for skill in missing:
            print(f"  - {skill}")
        print(f"recorded: {', '.join(recorded) or '(none)'}")
        return 1

    if declared:
        print(
            f"OK: run {run_id} recorded declared skill(s): "
            f"{', '.join(declared)}"
        )
    else:
        print(f"OK: run {run_id} has no declared skill to check")
    return 0


def _trailer(args):
    """打印当前/最近 run 的 commit trailer 行。"""
    target = None
    if args.run_dir:
        path = Path(args.run_dir)
        if path.is_dir():
            files = [
                item
                for item in path.glob("*.jsonl")
                if item.is_file()
            ]
            if files:
                target = max(files, key=lambda item: item.stat().st_mtime)
        elif path.is_file():
            target = path
    else:
        target = run_log.latest_run_file(args.workspace, args.project)

    if target is None:
        print("ERROR: no run log found", file=sys.stderr)
        return 1

    try:
        events = run_log.read_events(target)
    except (OSError, ValueError) as exc:
        print(f"ERROR: cannot read run events: {exc}", file=sys.stderr)
        return 1

    run_id = events[0].get("run_id") if events else None
    if not isinstance(run_id, str) or not run_id:
        print(f"ERROR: no run_id in {target}", file=sys.stderr)
        return 1
    print(f"Aic-Run-Id: {run_id}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="run-log.py",
        description="Inspect run logs, check declared skills, print trailer.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser(
        "check",
        help="Check that declared skills appear in agent_launched events.",
    )
    check.add_argument(
        "run_dir",
        help="Run directory or .jsonl file.",
    )
    check.add_argument(
        "--workflow",
        default=None,
        help="Workflow name or path (defaults to the run_started name).",
    )
    check.add_argument(
        "--phase",
        default=None,
        help="Phase id or name (defaults to all phases).",
    )
    check.add_argument(
        "--skill",
        action="append",
        default=None,
        help="Declared skill name; repeatable, overrides workflow lookup.",
    )
    check.set_defaults(func=_check)

    trailer = subparsers.add_parser(
        "trailer",
        help="Print `Aic-Run-Id: <run_id>` for the current/latest run.",
    )
    trailer.add_argument(
        "run_dir",
        nargs="?",
        default=None,
        help="Run directory or .jsonl file (defaults to latest run).",
    )
    trailer.add_argument(
        "--workspace",
        default=str(AI_ROOT.parent),
        help="Workspace root used to find the latest run (default: ai-workspace).",
    )
    trailer.add_argument(
        "--project",
        default=None,
        help="Only consider runs under workspaces/<project>/runs.",
    )
    trailer.set_defaults(func=_trailer)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
