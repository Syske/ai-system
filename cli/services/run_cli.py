"""`aic run` CLI：agent 记录与用户确认的事件写入入口（P102 P2）。

用法：
  aic run record [--run <run.jsonl>] [--event-type phase_event]
                 [--phase <phase>] [--message <text>] [--payload <json>]
  aic run confirm [--run <run.jsonl>] [--message <text>] [--payload <json>]

certainty 由写入路径固定：`record` 只能写 agent 事件（phase_event），`confirm` 只能写
user 事件（plan_approved）。没有 `--certainty` 选项；payload 里的 certainty 与判定类
字段一律拒收。缺少 run 上下文（`--run` / `AIC_RUN_JSONL`）时非零退出且零写入。
`confirm` 只在 TTY 交互确认「yes」后写入；非 TTY 或没有确认词 → 拒绝且零写入。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from cli.services import run_log


def _resolve_run_path(args):
    raw = args.run or os.environ.get("AIC_RUN_JSONL")
    if not raw:
        raise ValueError("no run log path; set AIC_RUN_JSONL or pass --run")
    return Path(raw).expanduser()


def _parse_payload(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON payload: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("payload must be a JSON object")
    return data


def _build_payload(args):
    payload = {}
    if getattr(args, "payload", None) is not None:
        payload.update(_parse_payload(args.payload))
    for key in ("phase", "message"):
        value = getattr(args, key, None)
        if value is not None:
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"--{key} must be a non-empty string")
            payload[key] = value
    return payload


def _record(args):
    if args.event_type not in run_log.AGENT_EVENT_TYPES:
        raise ValueError(
            f"event type {args.event_type!r} is not writable by `aic run record` "
            f"(agent path); allowed: {', '.join(run_log.AGENT_EVENT_TYPES)}"
        )
    payload = _build_payload(args)
    if not payload:
        raise ValueError("phase_event requires --phase, --message or --payload")
    path = _resolve_run_path(args)
    run_id = os.environ.get("AIC_RUN_ID")
    actual = run_log.record_phase_event(path, payload, run_id=run_id)
    print(f"recorded phase_event in {path} (run_id={actual}, certainty=agent)")
    return 0


def _confirm(args):
    payload = _build_payload(args)
    if not payload:
        raise ValueError("plan_approved requires --message or --payload")
    path = _resolve_run_path(args)
    run_id = os.environ.get("AIC_RUN_ID")
    actual = run_log.resolve_recorded_run_id(path, run_id)
    if not sys.stdin.isatty():
        raise ValueError(
            "interactive terminal required for `aic run confirm`; "
            "refusing to write user confirmation non-interactively"
        )
    sys.stdout.write(
        f"About to record plan_approved (certainty=user) for run {actual}:\n"
        f"  {json.dumps(payload, ensure_ascii=False, sort_keys=True)}\n"
        "Type 'yes' to confirm: "
    )
    sys.stdout.flush()
    answer = sys.stdin.readline()
    if answer.strip().lower() != "yes":
        raise ValueError("confirmation not given; nothing written")
    run_log.record_plan_approved(path, payload, run_id=run_id)
    print(f"recorded plan_approved in {path} (run_id={actual}, certainty=user)")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="aic run",
        description="run 事件写入入口（P102 P2：agent 记录 / 用户确认）",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    record = sub.add_parser(
        "record",
        help="记录 agent 事件（phase_event，certainty 固定 agent）",
    )
    record.add_argument(
        "--run", default=None, help="run .jsonl（默认 $AIC_RUN_JSONL）"
    )
    record.add_argument(
        "--event-type", default="phase_event",
        help="事件类型（仅 agent 事件可写）",
    )
    record.add_argument("--phase", default=None, help="阶段名（写入 payload.phase）")
    record.add_argument(
        "--message", default=None, help="工作说明（写入 payload.message）"
    )
    record.add_argument(
        "--payload", default=None, metavar="JSON",
        help="附加 payload（JSON 对象）",
    )
    record.set_defaults(func=_record)

    confirm = sub.add_parser(
        "confirm",
        help="交互确认后记录用户事件（plan_approved，certainty 固定 user）",
    )
    confirm.add_argument(
        "--run", default=None, help="run .jsonl（默认 $AIC_RUN_JSONL）"
    )
    confirm.add_argument(
        "--message", default=None, help="确认说明（写入 payload.message）"
    )
    confirm.add_argument(
        "--payload", default=None, metavar="JSON",
        help="附加 payload（JSON 对象）",
    )
    confirm.set_defaults(func=_confirm)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError) as exc:
        print(f"[aic run] ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())