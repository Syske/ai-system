#!/usr/bin/env python3
"""P0-3：run 日志对外入口。

`check` 比对「phase 声明的 skill」与本次 run 的 `agent_launched` 事件里记录的
skill，缺任一即退出 1 并打印缺失项；齐全退出 0。只读事件，不重新实现日志语义。
`trailer` 打印当前/最近 run 的 `Aic-Run-Id: <run_id>` 行，供提交 commit 时粘贴。
"""

import argparse
import json
import os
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


GATE_VERDICT_EXIT = {"PASS": 0, "SKIP": 0, "WARN": 1, "FAIL": 2}


def _gate_input(args):
    """读取 language-gate --json 输出（stdin 或 --json 文件）。

    同时支持显式 --verdict 参数，便于 wrapper 不经过管道直接调用。
    """
    if args.verdict:
        verdict = str(args.verdict).upper()
        ratio = args.cjk_ratio if args.cjk_ratio is not None else 0.0
        file_value = args.file
        skipped = (
            bool(args.skipped)
            if args.skipped is not None
            else verdict == "SKIP"
        )
    else:
        if args.json_file:
            text = Path(args.json_file).read_text(encoding="utf-8")
        else:
            text = sys.stdin.read()
        if not text.strip():
            raise ValueError("empty language-gate JSON input")
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("language-gate JSON must be an object")
        verdict = str(data.get("verdict", "")).upper()
        ratio = data.get("cjk_ratio")
        file_value = data.get("file")
        skipped = data.get("skipped")

    if verdict not in GATE_VERDICT_EXIT:
        raise ValueError(f"invalid language-gate verdict: {verdict!r}")
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)):
        raise ValueError("cjk_ratio must be a number")
    if file_value is not None and not isinstance(file_value, str):
        raise ValueError("file must be a string or null")
    if not isinstance(skipped, bool):
        skipped = verdict == "SKIP"
    return verdict, float(ratio), file_value, skipped


def _gate_run_context(path):
    """从 run_started 事件重建 RunContext，复用 run_log 的追加语义。"""
    events = run_log.read_events(path)
    started = next(
        (event for event in events if event.get("type") == "run_started"),
        None,
    )
    if started is None:
        raise ValueError(f"no run_started event in {path}")
    run_id = started.get("run_id")
    payload = started.get("payload") or {}
    if not isinstance(run_id, str) or not run_id:
        raise ValueError(f"no run_id in {path}")
    workspace_root = payload.get("workspace_root")
    ai_system_root = payload.get("ai_system_root")
    if not workspace_root or not ai_system_root:
        raise ValueError(f"run_started lacks workspace roots in {path}")
    workspace = Path(workspace_root)
    diagnostic = payload.get("diagnostic_path")
    if not diagnostic:
        diagnostic = workspace / "logs" / f"{run_id}.md"
    context = run_log.RunContext(
        run_id=run_id,
        kind=str(payload.get("kind") or "command"),
        name=str(payload.get("name") or "run"),
        project_id=payload.get("project_id"),
        workspace_root=workspace,
        ai_system_root=Path(ai_system_root),
        cwd=Path(payload.get("cwd") or workspace),
        diagnostic_path=Path(diagnostic),
        jsonl_path=path,
    )
    task_id = payload.get("task_id")
    return context, task_id if isinstance(task_id, str) else None


def _gate(args):
    """把 language-gate 结果作为 diagnostic_checked 事件写入当前 run JSONL。"""
    raw_path = args.run or os.environ.get("AIC_RUN_JSONL")
    if not raw_path:
        print(
            "ERROR: no run log path; set AIC_RUN_JSONL or pass --run",
            file=sys.stderr,
        )
        return 2
    path = Path(raw_path).expanduser()
    if not path.is_file():
        print(f"ERROR: run JSONL not found: {path}", file=sys.stderr)
        return 2

    try:
        verdict, ratio, file_value, skipped = _gate_input(args)
        context, run_task_id = _gate_run_context(path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: invalid gate input: {exc}", file=sys.stderr)
        return 2

    payload = {
        "gate": args.gate or "language-gate",
        "verdict": verdict,
        "cjk_ratio": ratio,
        "file": file_value,
        "skipped": skipped,
    }
    task_id = args.task_id or os.environ.get("AIC_TASK_ID") or run_task_id
    if task_id:
        payload["task_id"] = task_id
    run_log._append_event(
        path.resolve(),
        "diagnostic_checked",
        context.run_id,
        payload,
        run=context,
    )
    print(
        f"OK: run {context.run_id} diagnostic_checked "
        f"gate={payload['gate']} verdict={verdict}"
    )
    return GATE_VERDICT_EXIT[verdict]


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

    gate = subparsers.add_parser(
        "gate",
        help="Append a language-gate diagnostic_checked event to a run.",
    )
    gate.add_argument(
        "--json",
        dest="json_file",
        default=None,
        help="Read language-gate --json output from this file (default: stdin).",
    )
    gate.add_argument(
        "--run",
        default=None,
        help="Run JSONL path (default: $AIC_RUN_JSONL).",
    )
    gate.add_argument("--gate", default="language-gate", help="Gate name.")
    gate.add_argument("--verdict", default=None, choices=None, help="PASS/WARN/FAIL/SKIP.")
    gate.add_argument("--cjk-ratio", type=float, default=None, help="CJK ratio.")
    gate.add_argument("--file", default=None, help="Checked report file.")
    gate.add_argument(
        "--skipped", action="store_true", default=None, help="Mark as skipped."
    )
    gate.add_argument("--task-id", default=None, help="Optional task id.")
    gate.set_defaults(func=_gate)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
