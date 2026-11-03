#!/usr/bin/env python3
r"""gate-invoke.py — Gate Runner 的**校验入口**（MVP-0 / A1，2026-11-02）。

## 为什么存在

Gate Runner V1（P79 附八）已冻结，其 `gate_set` 缺失时按内部默认值执行。
因此 `runtime-develop.md` 直接调用 `gate-runner.py` 时，一个**拼错**的
gate_set 会走空集合分支产出 `{"decision":"pass","gates":[]}` + `exit 0`
—— 空洞 pass（ISSUE-20261022-03 的调用方侧残余；MAINTENANCE-2026-10-29
§2.4-C 已实测复现）。

本工具是**文档化生产路径的替代入口**：spawn 之前先经
`cli/services/machine_calls.invoke_gate_runner`（P102-P1，已验收）校验
gate_set；校验不通过则**不启动 Runner**、不产出 Runner Result。

## 边界（刻意不做的事）

| 不做 | 原因 |
|---|---|
| 不改 `tools/gate-runner.py` | Runner Contract V1 冻结（附八）；改动即越界 |
| 不重定义 exit 语义 | 与 Runner 完全一致：`0`=PASSED / `1`=BLOCKED / `2`=执行失败 |
| 不伪造 Runner Result | 校验不过时输出的是一行「调用层结果」，**没有** `runner`/`decision`/`gates` 键，消费方无法把它误读为 Gate 结论 |
| 不落盘 | 与 P102-P1 一致：零残留（临时 request 由 machine_calls 用 tempfile 承载并清理） |
| 不解析/改写 Runner 输出 | 通过时**逐字节**转发 Runner stdout，保证与手工直调 Runner 等价 |

## 退出码

| exit | 含义 |
|---|---|
| 0 | Gate Decision: PASSED / NOT BLOCKED |
| 1 | Gate Decision: BLOCKED（至少一门按 `on_failed` 阻断） |
| 2 | Gate Execution: FAILED（含 gate_set 校验拒绝、spawn 失败、Runner 自报 error） |

用法：
    python3 ai-system/tools/gate-invoke.py <request.json>
"""

import json
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from cli.services import machine_calls  # noqa: E402

# classification -> exit。只映射，不重定义：见 `machine_calls._EXIT_MAP` 的对偶。
_EXIT_OF = {"passed": 0, "blocked": 1}


def _fail(classification, diagnostics):
    """调用层失败：一行 JSON，但**不是** Runner Result 的形状。

    `classification` 明确标出这是「没能进入 Runner」，因此下游不会把它当成
    gate 结论；exit 2 与 Runner 的「执行失败」同一语义。
    """
    print(json.dumps({"tool": "gate-runner", "classification": classification,
                      "diagnostics": diagnostics}, ensure_ascii=False))
    return 2


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        print("用法: gate-invoke.py <request.json>\n"
              "  request.json: {gate_set, inputs{}, options{}, not_participating{}}\n"
              "  stdout: 通过时逐字节转发 Runner Result；exit 0/1/2", file=sys.stderr)
        return 0 if argv else 2

    if len(argv) > 1:
        return _fail("usage-error", {"detail": f"只接受一个请求文件参数，多余: {argv[1:]}"})

    request_file = Path(argv[0])
    if not request_file.is_file():
        return _fail("request-missing", {"detail": f"请求文件不存在: {request_file}"})
    try:
        request = json.loads(request_file.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        return _fail("request-unparseable", {"detail": f"{type(exc).__name__}: {exc}"})
    if not isinstance(request, dict):
        return _fail("request-unparseable",
                     {"detail": f"请求必须是 JSON 对象，实为 {type(request).__name__}"})

    # gate_set 显式必填：不沿用 Runner 的内部默认值（那正是空洞 pass 的来源）。
    result = machine_calls.invoke_gate_runner(
        gate_set=request.get("gate_set"),
        inputs=request.get("inputs"),
        options=request.get("options"),
        not_participating=request.get("not_participating"),
    )

    classification = result["classification"]
    if classification not in _EXIT_OF:
        return _fail(classification, result.get("diagnostics") or {})

    # 通过/阻断：逐字节转发 Runner stdout（与手工直调等价）。
    out = result.get("stdout_raw") or ""
    sys.stdout.write(out if out.endswith("\n") else out + "\n")
    return _EXIT_OF[classification]


if __name__ == "__main__":
    sys.exit(main())
