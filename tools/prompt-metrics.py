#!/usr/bin/env python3
r"""prompt-metrics.py — 提示词体积与缓存友好性实测（Q2：R1/R2 重定义）。

构建全部 workflow + command 提示词并记录：
- 各提示词体积（chars / 估算 token ≈ chars/4）与合计 —— R2（提示词级成本趋势）
- 前缀稳定性：同工作流不同输入下静态前缀/动态后缀占比 —— token 缓存命中友好性
- 结果写入 <workspace>/metrics/prompt-{date}.json（仓库外·运行时数据），供 maintain-report 引用

`--stack`（P1-1 / F01）：对单个 workflow 输出「固定上下文栈」三段——编译后的提示词、
always-load 常驻规则集合（按 loaders/standards-loader.md 的清单逐文件）、runtime 全文——
各自的字符数 / 行数 / token 估算与合计。只读、不写 metrics，用于把「每轮真实固定输入」
从 10% 的预算覆盖率提升到 100% 可见。

Usage:
    python tools/prompt-metrics.py                    # 测 + 记录 <workspace>/metrics/prompt-{date}.json
    python tools/prompt-metrics.py --json             # 紧凑 JSON 输出
    python tools/prompt-metrics.py --stack --workflow develop   # 固定栈三段可见化
"""

import argparse
import datetime
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import runtime_state  # noqa: E402  （运行时态路径单一来源）

METRICS = runtime_state.METRICS_DIR


def measure(workflows, commands):
    """构建全部提示词，返回 {workflow: {size, prefix, suffix}, ...} 与汇总。"""

    sys.path.insert(0, str(ROOT))
    from cli.services.prompt_builder import PromptBuilder

    b = PromptBuilder()

    rows = {}

    for name in sorted(workflows):
        p1 = b.build(name, {})
        p2 = b.build(name, {"Project ID": "prefix-probe"})
        i = p1.find("# Task")
        prefix = p1[:i] if i > 0 else p1
        rows[f"workflow:{name}"] = {
            "name": name,
            "kind": "workflow",
            "size": len(p1),
            "tokens_est": len(p1) // 4,
            "prefix_chars": len(prefix),
            "prefix_stable": p1[:i] == p2[:i] if i > 0 else True,
        }

    for f in sorted(glob.glob(str(ROOT / "cli" / "commands" / "aic-*.md"))):
        name = Path(f).stem[len("aic-"):]
        p1 = b.build(name, {})
        # 命令与工作流可能同名（如 external-review）：按 kind 分键，
        # 否则后写的行会静默覆盖先写的行（P61 实施时发现的度量缺陷）。
        rows[f"command:{name}"] = {
            "name": name,
            "kind": "command",
            "size": len(p1),
            "tokens_est": len(p1) // 4,
            "prefix_chars": 0,
            "prefix_stable": None,
        }

    total = sum(r["size"] for r in rows.values())
    stable = [
        r["name"] for r in rows.values()
        if r["prefix_stable"]
    ]

    return {
        "rows": rows,
        "summary": {
            "prompts": len(rows),
            "total_chars": total,
            "total_tokens_est": total // 4,
            "workflow_avg_chars": (
                sum(r["size"] for n, r in rows.items() if r["kind"] == "workflow")
                // max(1, sum(1 for r in rows.values() if r["kind"] == "workflow"))
            ),
            "prefix_stable_count": len(stable),
            "prefix_stable_workflows": stable,
        },
    }


def _print_stack(stack):
    """把 compute_context_stack() 的三段结果渲染成人类可读的四行（含合计）。"""
    seg = stack["segments"]
    print(
        f"Context stack for workflow '{stack['workflow']}' "
        f"— report-only visibility (F01/F12)"
    )

    def row(label, s, indent="  "):
        print(
            f"{indent}{label:<36} chars={s['chars']:>7}  lines={s['lines']:>5}"
            f"  tok(chars/4)={s['tokens_chars4']:>6}  tok(cjk)={s['tokens_cjk']:>6}"
        )

    row("[1] compiled prompt", seg["compiled_prompt"])
    al = seg["always_load"]
    row(f"[2] always-load ({len(al['files'])} files)", al)
    for f in al["files"]:
        print(f"        - {f['path']:<52} chars={f['chars']:>7}  lines={f['lines']:>5}")
    row("[3] runtime full", seg["runtime_full"])
    print("  " + "-" * 78)
    row("TOTAL", stack["total"])
    print(f"Token caliber: {stack['token_caliber']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    parser.add_argument("--date", default=None, help="记录日期（默认今天）")
    parser.add_argument(
        "--stack", action="store_true",
        help="输出单 workflow 的固定上下文栈三段（编译提示词/always-load/runtime 全文），只读",
    )
    parser.add_argument(
        "--workflow", default="develop",
        help="--stack 的目标 workflow（默认 develop）",
    )
    args = parser.parse_args()

    if args.stack:
        sys.path.insert(0, str(ROOT / "tools"))
        from checks.context_stack import compute_context_stack

        stack = compute_context_stack(args.workflow)
        if args.json:
            print(json.dumps(stack, ensure_ascii=False))
            return 0
        _print_stack(stack)
        return 0

    import yaml

    registry = yaml.safe_load(
        (ROOT / "config" / "workflow-registry.yaml").read_text(encoding="utf-8")
    )["workflows"]

    data = measure(registry, [])
    date = args.date or datetime.date.today().isoformat()
    data["date"] = date

    target = METRICS / f"prompt-{date}.json"
    METRICS.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(data, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )

    s = data["summary"]

    if args.json:
        print(json.dumps(data, ensure_ascii=False))
        return 0

    print(f"prompt-metrics recorded -> {target}")
    wf_rows = [r for r in data["rows"].values() if r["kind"] == "workflow"]
    print(
        f"workflows={len(wf_rows)} "
        f"commands={sum(1 for r in data['rows'].values() if r['kind']=='command')}"
    )
    print(
        f"total={s['total_chars']} chars (~{s['total_tokens_est']} tok) "
        f"workflow_avg={s['workflow_avg_chars']} chars"
    )
    print(
        f"prefix_stable={s['prefix_stable_count']}/{len(wf_rows)} "
        f"(workflows: {', '.join(s['prefix_stable_workflows'])})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
