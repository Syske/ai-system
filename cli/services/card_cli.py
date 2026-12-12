"""`aic card` CLI：JSON 原生写卡，markdown 为生成物（P2-3′）。

用法：
  aic card new  --project <id> --title <标题> [--change <id>] [--id T-001]
  aic card edit <T-001|card.json> [--title <标题>] [--set '字段=值']
  aic card show <T-001|card.json> [--format json|md]
  aic card list [--project <id>] [--change <id>] [--json]

JSON（<T-xxx>.json）是唯一事实源；<T-xxx>.md 每次由 tools/render-card.py
从 JSON 渲染生成，agent 不需要手写 md。历史 md 卡片不受本命令影响。
"""

from __future__ import annotations

import argparse
import sys

from cli.services import card_store


def _add_workspace(parser):
    parser.add_argument(
        "--workspace",
        help="workspace 根（默认 ai-workspace/workspaces）",
    )
    parser.add_argument("--card-dir", help="直接指定 tasks/cards 目录")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="aic card",
        description="Task Card JSON 原生操作：card.json 是事实源，card.md 由 render-card.py 生成",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    new = sub.add_parser(
        "new",
        help="新建卡片（同时写 card.json 与渲染后的 card.md）",
        description="以 --project/--title 创建 JSON 事实源，并渲染同名 md。",
    )
    new.add_argument("--project", required=True, help="项目 ID / workspace 目录")
    new.add_argument("--title", required=True, help="任务标题")
    new.add_argument("--change", help="OpenSpec change ID（放在 openspec/changes/<id>/tasks/cards）")
    new.add_argument("--id", dest="card_id", help="指定卡片 ID（默认自动取 max+1，如 T-001）")
    new.add_argument("--service", help="服务名（默认同 project）")
    new.add_argument("--description", help="完成定义/验收标准的首条描述")
    new.add_argument("--spec", help="spec 文件路径：计算并写入 spec_baseline（相对仓库根 + sha256）")
    new.add_argument("--in-scope", dest="in_scope", action="append", metavar="PATH",
                     help="结构化合同 in_scope 条目（可重复）")
    new.add_argument("--out-of-scope", dest="out_of_scope", action="append", metavar="PATH",
                     help="结构化合同 out_of_scope 条目（可重复）")
    new.add_argument("--verify", action="append", metavar="CMD",
                     help="结构化合同 verify 命令（可重复）")
    new.add_argument("--force", action="store_true", help="允许覆盖同 ID 既有文件")
    _add_workspace(new)

    edit = sub.add_parser(
        "edit",
        help="编辑 JSON 事实源并重新渲染 md",
        description="只改 card.json；改完立即由 render-card.py 重渲染同名 md。",
    )
    edit.add_argument("card", help="T-001 或 card.json 路径")
    edit.add_argument("--title", help="替换一级标题")
    edit.add_argument("--set", dest="sets", action="append", metavar="KEY=VALUE",
                      help="替换 **KEY**: / - **KEY**: 字段（可重复；行内多字段行只替换该字段值）")
    edit.add_argument("--spec", help="spec 文件路径：重算并更新 spec_baseline（相对仓库根 + sha256）")
    edit.add_argument("--in-scope", dest="in_scope", action="append", metavar="PATH",
                      help="整列表替换 in_scope（可重复；未传不改）")
    edit.add_argument("--out-of-scope", dest="out_of_scope", action="append", metavar="PATH",
                      help="整列表替换 out_of_scope（可重复；未传不改）")
    edit.add_argument("--verify", action="append", metavar="CMD",
                      help="整列表替换 verify（可重复；未传不改）")
    acceptance = edit.add_mutually_exclusive_group()
    acceptance.add_argument(
        "--acceptance-result", dest="acceptance_results", action="append",
        metavar="CRITERION|STATUS|EVIDENCE",
        help="整组替换验收结果（可重复；status ∈ passed/failed/pending，evidence 可为空）",
    )
    acceptance.add_argument(
        "--clear-acceptance-results", action="store_true",
        help="清空所有验收结果（删除 acceptance_results 与 md 段）",
    )
    edit.add_argument("--project", help="按 T-001 查找时使用")
    edit.add_argument("--change", help="按 T-001 查找时使用")
    _add_workspace(edit)

    show = sub.add_parser(
        "show",
        help="显示卡片 JSON（或渲染后的 md）",
        description="默认输出 JSON 事实源；--format md 输出由 JSON 渲染的 md。",
    )
    show.add_argument("card", help="T-001 或 card.json 路径")
    show.add_argument("--format", choices=("json", "md"), default="json")
    show.add_argument("--project", help="按 T-001 查找时使用")
    show.add_argument("--change", help="按 T-001 查找时使用")
    _add_workspace(show)

    lst = sub.add_parser(
        "list",
        help="列出卡片 JSON 及 md 状态",
        description="列出 T-*.json 与对应 md 是否存在；坏 JSON 会标记 ERROR 而不中断整表。",
    )
    lst.add_argument("--project", help="项目 ID / workspace 目录")
    lst.add_argument("--change", help="OpenSpec change ID")
    lst.add_argument("--stale", action="store_true", help="只列 spec_baseline 不一致或 spec 文件缺失的卡")
    lst.add_argument("--json", action="store_true", help="输出 JSON 数组")
    _add_workspace(lst)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "new":
            card, json_path, md_path = card_store.new_card(
                project=args.project,
                title=args.title,
                change=args.change,
                card_id=args.card_id,
                service=args.service,
                description=args.description,
                root=args.workspace,
                card_dir=args.card_dir,
                force=args.force,
                spec=args.spec,
                in_scope=args.in_scope,
                out_of_scope=args.out_of_scope,
                verify=args.verify,
            )
            print(f"✓ {json_path}")
            print(f"✓ {md_path}")
            return 0

        if args.command == "edit":
            card, json_path, md_path = card_store.edit_card(
                card_store.resolve_card_path(
                    args.card,
                    project=args.project,
                    change=args.change,
                    root=args.workspace,
                ),
                title=args.title,
                sets=args.sets,
                spec=args.spec,
                in_scope=args.in_scope,
                out_of_scope=args.out_of_scope,
                verify=args.verify,
                acceptance_results=args.acceptance_results,
                clear_acceptance_results=args.clear_acceptance_results,
            )
            print(f"✓ {json_path}")
            print(f"✓ {md_path}")
            return 0

        if args.command == "show":
            sys.stdout.write(
                card_store.show_card(
                    args.card,
                    project=args.project,
                    change=args.change,
                    root=args.workspace,
                    fmt=args.format,
                )
            )
            return 0

        if args.command == "list":
            if args.stale:
                sys.stdout.write(
                    card_store.list_stale(
                        project=args.project,
                        change=args.change,
                        root=args.workspace,
                        card_dir=args.card_dir,
                    )
                )
                return 0
            sys.stdout.write(
                card_store.list_cards(
                    project=args.project,
                    change=args.change,
                    root=args.workspace,
                    card_dir=args.card_dir,
                    as_json=args.json,
                )
            )
            return 0

    except card_store.CardStoreError as exc:
        print(f"[aic card] ERROR: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(f"[aic card] ERROR: {exc}", file=sys.stderr)
        return 2

    parser.error("unknown card command")
    return 2


if __name__ == "__main__":
    sys.exit(main())
