#!/usr/bin/env python3
"""Gate Runner V1（附八，frozen 2026-09-30）。

编排 Gate 执行并聚合决策。**只编排，不重新解释 Gate 语义。**

    Registry -> Interpreter -> argv -> spawn -> Result JSON
             -> Result 校验 -> execution_status -> on_failed 聚合
             -> Runner Result (单行 JSON) + exit code

## 职责边界（冻结）

| 不做 | 归属 |
|---|---|
| 猜 gate 能力 / 补 `--json` | Registry 声明 |
| 模板语法判定 | Template Interpreter（`gate-template.py`） |
| 由 exit code 推断 `stage`/`outcome` | Gate 自己 |
| 解析 stdout 文本 | 只读那一行 JSON |
| 校验 `{src}` 是否存在 | Gate 自报 `stage=input` |
| 重新推导 `outcome` / 裁剪 Result | Gate 已给出，Runner 只消费与透传 |

## 三条不可让步的规则

1. **`execution_status` 三态**：`executed` / `not-participating` / `execution-failed`
2. **E1–E6 不得伪造 Gate Result** —— `execution-failed` 时 `result` **不存在**，
   诊断放 `diagnostics`。否则把「门禁没跑起来」污染成「门禁判了失败」
3. **`on_failed` 只参与聚合**，绝不改变 gate 原始 `outcome`

## exit 语义

| exit | 含义 |
|---|---|
| 0 | 正常完成且聚合未阻断 |
| 1 | 正常完成但聚合被 `execution_policy` 阻断 |
| 2 | Runner 自身执行 / 契约失败（E1–E6 等） |

> `exit 1` **不是**「Gate failed」的机器映射，而是「聚合后的执行决策被阻断」。
> 故 `failed` + `on_failed: continue` -> exit 0：gate 确实判了失败，
> 但执行契约允许继续。**这不是矛盾，是 policy 的定义。**

## 不做（V1 明确排除）

持久化 / metrics / 并行执行 / Gate dependency / 自动重试 / 动态 policy /
新增 Result 字段。V1 目标是**先把闭环跑通**，不是做全。
"""
import json
import subprocess
import sys
from pathlib import Path

import yaml

import importlib.util as _ilu

_AI_ROOT = Path(__file__).resolve().parent.parent
_spec = _ilu.spec_from_file_location("gate_template", _AI_ROOT / "tools" / "gate-template.py")
gt = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(gt)

# ---- 冻结的 Result Contract 常量（附一）----

RESULT_KEYS = {"gate", "stage", "outcome", "facts", "diagnostics"}
STAGES = {"input", "check", "env", "unclassified"}
OUTCOMES = {"passed", "warned", "failed", "not-applicable"}
EXECUTION_STATUS = ("executed", "not-participating", "execution-failed")
ON_FAILED = {"block", "continue"}


class SpawnError(RuntimeError):
    """E4 spawn-failed：进程无法启动。"""


# Registry 的 cmd 以「工作区根」（ai-system 的父目录）为路径基准
# —— 例如 `python3 ai-system/tools/format-check.py`。故 spawn 固定该 cwd。
WORKSPACE_ROOT = _AI_ROOT.parent


def subprocess_spawn(argv, cwd=None):
    """真实进程边界。**不经 shell**（argv 数组直接交给进程）。

    cwd 固定为工作区根：Registry 的 cmd 是工作区根相对的。
    """
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, shell=False,
                              timeout=900, cwd=str(cwd or WORKSPACE_ROOT))
    except (OSError, ValueError) as exc:
        raise SpawnError(str(exc)) from exc
    except subprocess.TimeoutExpired as exc:
        raise SpawnError(f"超时: {exc}") from exc
    return proc.returncode, proc.stdout, proc.stderr


def load_registry(ai_root=None):
    root = Path(ai_root) if ai_root else _AI_ROOT
    path = root / "config" / "main-chain-capabilities.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------- #
# 单个 gate 的处理
# ---------------------------------------------------------------------- #

def _entry(name, status, result=None, diagnostics=None):
    e = {"gate": name, "execution_status": status}
    if result is not None:
        e["result"] = result
    if diagnostics is not None:
        e["diagnostics"] = diagnostics
    return e


def _failed(name, code, detail):
    return _entry(name, "execution-failed", diagnostics={"error": code, "detail": detail})


def _validate_result(name, stdout):
    """校验 stdout 上那一行 Result JSON。返回 Result dict 或 (None, 错误码, 详情)。"""
    lines = [ln for ln in (stdout or "").splitlines() if ln.strip()]
    if not lines:
        return None, "E5", "stdout 无结构化结果"
    if len(lines) > 1:
        return None, "E5", f"Result Contract 必须单行，实得 {len(lines)} 行"
    try:
        payload = json.loads(lines[0])
    except (ValueError, TypeError) as exc:
        return None, "E5", f"JSON 不可解析: {exc}"
    if not isinstance(payload, dict):
        return None, "E5", "Result 不是对象"
    if set(payload) != RESULT_KEYS:
        return None, "E5", f"键集不符，期望 {sorted(RESULT_KEYS)}，实得 {sorted(payload)}"
    if payload["gate"] != name:
        return None, "E5", f"gate 名不匹配：声明 {payload['gate']!r}，期望 {name!r}"
    if payload["stage"] not in STAGES:
        return None, "E5", f"stage 越界: {payload['stage']!r}"
    if payload["outcome"] not in OUTCOMES:
        return None, "E5", f"outcome 越界: {payload['outcome']!r}"
    if not isinstance(payload["facts"], dict) or not isinstance(payload["diagnostics"], dict):
        return None, "E5", "facts / diagnostics 必须为对象"
    return payload, None, None


def _process_gate(gate, inputs, options, spawn):
    name = gate["name"]

    # E1 —— enabled 却无 Result Contract 声明：拒绝执行（规则 7）
    if not gate.get("supports_json"):
        return _failed(name, "E1", "enabled 但未声明 supports_json（Registry 规则 7）")
    if (gate.get("execution_policy") or {}).get("on_failed") not in ON_FAILED:
        return _failed(name, "E1", f"缺少合法 execution_policy.on_failed: "
                                   f"{(gate.get('execution_policy') or {}).get('on_failed')!r}")

    # E2 / E3 —— Interpreter
    try:
        argv = gt.evaluate(gate["cmd"], inputs, options)
    except gt.TemplateSyntaxError as exc:
        return _failed(name, "E2", str(exc))
    except gt.MissingInputError as exc:
        return _failed(name, "E3", str(exc))

    # spawn —— E4
    try:
        _rc, stdout, _stderr = spawn(argv)
    except SpawnError as exc:
        return _failed(name, "E4", str(exc))

    payload, code, detail = _validate_result(name, stdout)
    if code:
        return _failed(name, code, detail)

    # E6 —— unclassified 是合法 stage，但 Runner 必须显式处理、不得映射
    if payload["stage"] == "unclassified":
        return _failed(name, "E6", "stage=unclassified 属 Contract Gap，不得映射为其他 stage")

    return _entry(name, "executed", result=payload)


# ---------------------------------------------------------------------- #
# 编排
# ---------------------------------------------------------------------- #

def run(registry, gate_set="develop", inputs=None, options=None,
        not_participating=None, spawn=None):
    """执行一个 gate 集合。返回 `(exit_code, runner_result_dict)`。纯编排，无副作用。

    not_participating: `{gate_name: reason}` —— **仅 optional gate 可声明**，
    且 reason 必填（附四规则 10：未参与必须记录原因、不得静默）。
    Runner **不探测环境**来推断参与资格 —— 那等于重新实现 gate 语义。
    """
    spawn = spawn or subprocess_spawn
    inputs = inputs or {}
    options = options or {}
    not_participating = not_participating or {}

    gates = registry.get("gates", {}).get(gate_set, [])
    on_failed = {g["name"]: (g.get("execution_policy") or {}).get("on_failed")
                 for g in gates}

    entries = []
    for gate in gates:
        if not gate.get("enabled"):
            continue                      # disabled 不进入执行集合
        name = gate["name"]
        if name in not_participating:
            reason = not_participating[name]
            if not reason:
                entries.append(_failed(name, "participation-reason-missing",
                                       "未参与必须记录原因（附四规则 10）"))
                continue
            if not gate.get("optional"):
                entries.append(_failed(name, "participation-denied",
                                       f"{name} 非 optional，无资格退出执行集合"))
                continue
            entries.append(_entry(name, "not-participating", diagnostics={"reason": reason}))
            continue
        entries.append(_process_gate(gate, inputs, options, spawn))

    return _aggregate(entries, gate_set, on_failed)


def _aggregate(entries, gate_set, on_failed):
    """聚合。**Runner 自身失败优先于任何 gate 结果。**"""
    by_name = {e["gate"]: e for e in entries}
    any_exec_failure = any(e["execution_status"] == "execution-failed" for e in entries)

    if any_exec_failure:
        return 2, {"runner": f"gate-runner:{gate_set}", "decision": "error",
                   "gates": entries, "diagnostics": {}}

    blocked = []
    for e in entries:
        # not-participating 没有 outcome，因此不参与阻断判定
        if e["execution_status"] != "executed":
            continue
        if e["result"]["outcome"] != "failed":
            continue
        # on_failed 只在这里起作用；gate 的原始 outcome 始终保持 failed 不变
        if on_failed.get(e["gate"]) == "block":
            blocked.append(e["gate"])

    decision = "block" if blocked else "pass"
    exit_code = 1 if decision == "block" else 0
    return exit_code, {"runner": f"gate-runner:{gate_set}", "decision": decision,
                       "gates": entries, "diagnostics": {}}


def render(result):
    """把 Runner Result 渲染为**单行 JSON**。不提供 `--json` 开关（附八 4.3）。"""
    return json.dumps(result, ensure_ascii=False)


# ---------------------------------------------------------------------- #
# 进程入口（审计 C2）
#
# V1 已选定「Runner 是可执行 runtime tool」而非纯 library：Registry 的 cmd、
# cwd 约定、spawn、exit 0/1/2 全部只在进程层才成立。故补**极薄** CLI。
#
# 刻意不做复杂 argparse —— 请求参数（gate_set / inputs / options /
# not_participating）以单个 JSON 传入，避免 CLI 参数模型变成第二套契约。
# **刻意不提供 --json 开关**：Runner 自身输出即 Runner Result（附八 4.3）。
# ---------------------------------------------------------------------- #

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        print("用法: gate-runner.py <request.json>\n"
              "  request.json: {gate_set?, inputs{}, options{}, not_participating{}}\n"
              "  stdout: 单行 Runner Result JSON；exit 0/1/2", file=sys.stderr)
        return 0 if argv else 2

    # 不静默接受未识别参数 —— 与 Interpreter 的 T2 同理：
    # `--json` 若被静默忽略，「传了它也没事」会被误读为「它受支持」。
    if len(argv) > 1:
        print(json.dumps({"runner": "gate-runner", "decision": "error", "gates": [],
                          "diagnostics": {"error": "usage",
                                          "detail": f"只接受一个请求文件参数，多余: {argv[1:]}"
                                                    "（Runner 不提供 --json 开关，输出即 Result）"}},
                         ensure_ascii=False))
        return 2

    request_file = Path(argv[0])
    if not request_file.is_file():
        # 请求文件本身缺失 = Runner 无法完成合法执行 -> exit 2
        print(json.dumps({"runner": "gate-runner", "decision": "error", "gates": [],
                          "diagnostics": {"error": "E3",
                                          "detail": f"请求文件不存在: {request_file}"}},
                         ensure_ascii=False))
        return 2
    try:
        request = json.loads(request_file.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        print(json.dumps({"runner": "gate-runner", "decision": "error", "gates": [],
                          "diagnostics": {"error": "E5",
                                          "detail": f"请求文件不可解析: {exc}"}},
                         ensure_ascii=False))
        return 2

    exit_code, result = run(
        load_registry(),
        request.get("gate_set", "develop"),
        inputs=request.get("inputs"),
        options=request.get("options"),
        not_participating=request.get("not_participating"),
    )
    print(render(result))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
