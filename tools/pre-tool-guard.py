#!/usr/bin/env python3
"""P2-6 PreToolUse 守卫入口（事前拒绝）。

在 skill-artifact 调用**之前**运行：读 ``config/pre-tool-hooks.yaml`` 的开关与
``--run`` 指向的 run 事件，比对 phase 声明的 skill 与 run log 里的
``agent_launched`` 事件：

- 开关关闭（默认）→ 恒 exit 0，行为与现状完全一致（只读、不写、不改日志）；
- 开关开启且存在「声明了却没记录」的 skill → 打印缺失项并 exit 2（拒绝）；
- 开关开启且全部命中（或无 skills 声明）→ exit 0。

判定逻辑复用 ``cli.services.pre_tool_hooks``，本入口只做参数解析与退出码映射，
不重新实现日志或 workflow 语义。
"""

import argparse
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from cli.services import pre_tool_hooks, run_log  # noqa: E402


def build_parser():
    parser = argparse.ArgumentParser(
        prog="pre-tool-guard.py",
        description="PreToolUse 事前拒绝：phase 声明的 skill 必须在 run log 有 agent_launched 事件",
    )
    parser.add_argument("--run", required=True, help="run 目录或 run .jsonl 文件")
    parser.add_argument("--workflow", default=None, help="声明来源 workflow 名或路径")
    parser.add_argument("--phase", default=None, help="只校验该 phase（id 或 name）")
    parser.add_argument("--skill", action="append", default=None, help="显式声明 skill，可重复")
    parser.add_argument("--config", default=None, help="开关配置文件路径（默认 config/pre-tool-hooks.yaml）")
    parser.add_argument("--root", default=None, help="ai-system 根（默认脚本上一级）")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出判定结果")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    cfg = pre_tool_hooks.load_config(args.config, args.root)
    if not cfg.get("enabled"):
        _emit(args.json, {"allow": True, "reason": "disabled"}, "OK: pre-tool guard disabled — allow")
        return 0

    try:
        events = run_log.read_events(args.run)
    except (OSError, ValueError) as exc:
        _emit(args.json, {"allow": False, "reason": f"unreadable run: {exc}"}, f"ERROR: 读取 run 事件失败：{exc}", err=True)
        return 2

    try:
        declared = pre_tool_hooks.declared_skills(
            events,
            workflow=args.workflow,
            phase=args.phase,
            explicit=args.skill,
            ai_root=args.root,
        )
    except ValueError as exc:
        _emit(args.json, {"allow": False, "reason": str(exc)}, f"DENY: {exc}", err=True)
        return 2

    recorded = run_log.recorded_skills(events)
    allow, missing = pre_tool_hooks.evaluate(declared, recorded)
    if allow:
        _emit(
            args.json,
            {"allow": True, "declared": declared, "recorded": recorded},
            f"OK: declared skill(s) recorded: {', '.join(declared) or '(none)'}",
        )
        return 0

    payload = {"allow": False, "declared": declared, "recorded": recorded, "missing": missing}
    _emit(args.json, payload, "DENY: 缺少 agent_launched skill 事件：" + ", ".join(missing), err=True)
    return 2


def _emit(as_json, payload, text, err=False):
    if as_json:
        import json

        print(json.dumps(payload, ensure_ascii=False))
        return
    print(text, file=sys.stderr if err else sys.stdout)


if __name__ == "__main__":
    sys.exit(main())
