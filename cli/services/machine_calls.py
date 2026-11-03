"""P102-P1: AIC 侧机器判定调用层（Spec = P102 附一 Draft-v2，Approved 2026-10-23）。

把冻结判定器（contract-eval / gate-runner）接进 AIC 代码侧：spawn 前校验
gate_set（N1 缓解 = ISSUE-20261022-03 修复载体），采集实际退出码与原始输出。

不落盘（Spec §1.1）：不建 runs/、不写事件日志；对 contract-eval 审计 JSONL
**只读**（读取 ≠ 持久化，写入方只有 contract-eval 自身）。临时 request 用
tempfile 承载、finally 清理、零残留。

失败语义 fail-closed（Spec §3.1/§4）：任何采集异常都降级为显式失败分类，
本层不产生「通过」；审计关联以记录字段为准，运行时不重算 execution_id
（重算仅存在于测试层的交叉验证）。
"""

import json
import os
import platform
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[2]
GATE_RUNNER = AI_ROOT / "tools" / "gate-runner.py"
CONTRACT_EVAL = AI_ROOT / "tools" / "contract-eval.py"
REGISTRY = Path("config") / "main-chain-capabilities.yaml"

# 审计关联的进程内串行化（Spec 附一 §3.1 补强，2026-10-23 验收裁定）：
# 冻结工具的审计记录无 per-run 唯一 token（execution_id 为上下文确定性），
# 同上下文并发追加在内容上不可区分 —— 归属证明靠「串行化 + 新增段切片 +
# 歧义即败 + 完成性门」的结构性组合。锁消除进程内交错；跨进程同上下文
# 并发时双方记录都落窗 → |新增|≥2 → ambiguous fail-closed（无假成功）。
_EVAL_LOCK = threading.Lock()

# Spec §4：待实施期确定项，初值 600s（非冻结，调整不需改契约）。
TIMEOUT_SECONDS = 600
_STDERR_TAIL = 2000
_AUDIT_REQUIRED_FIELDS = ("execution_id", "verdict", "ts")
# Runner Contract V1（P79 附八）：exit 0=passed / 1=blocked / 2=error —— 调用方只映射不重定义。
_EXIT_MAP = {0: "passed", 1: "blocked", 2: "runner-error"}


def _ms(start):
    return int((time.monotonic() - start) * 1000)


def _result(tool, argv, classification, **kw):
    return {
        "tool": tool,
        "argv": argv,
        "exit_code": kw.get("exit_code"),
        "stdout_raw": kw.get("stdout_raw", ""),
        "stderr_raw": kw.get("stderr_raw", ""),
        "duration_ms": kw.get("duration_ms"),
        "parsed": kw.get("parsed"),
        "audit": kw.get("audit"),
        "classification": classification,
        "diagnostics": kw.get("diagnostics") or {},
    }


def _registry_gate_sets(ai_root=None):
    """读取 registry 的 gates 段。返回 (gates_dict, sorted_legal_names)。"""
    from cli.utils.yaml import load_yaml

    root = Path(ai_root) if ai_root else AI_ROOT
    data = load_yaml(root / REGISTRY) or {}
    gates = data.get("gates") or {}
    return gates, sorted(gates.keys())


def _validate_gate_set(gate_set, ai_root=None):
    """类型优先归类（Spec §2.1）。返回 (legal_names_or_None, diagnostics_or_None)。

    归类规则：先类型后内容 —— 非 str 一律 invalid-type（含空容器 []/{}）；
    仅 str 再判内容（空白串 → empty）。registry 不可读属环境失败（fail-closed，
    由调用方映射为 spawn-failed 族），不混入输入错误三类。
    """
    try:
        gates, legal = _registry_gate_sets(ai_root)
    except Exception as exc:
        return None, {"reason": "registry-unreadable", "requested": gate_set,
                      "detail": f"{type(exc).__name__}: {exc}"[:500]}
    if gate_set is None or (isinstance(gate_set, str) and gate_set.strip() == ""):
        return None, {"reason": "empty-gate-set", "requested": gate_set, "legal": legal}
    if not isinstance(gate_set, str):
        return None, {"reason": "invalid-type", "requested": gate_set, "legal": legal,
                      "detail": f"type={type(gate_set).__name__}"}
    if gate_set not in gates:
        return None, {"reason": "unknown-gate-set", "requested": gate_set, "legal": legal}
    if not (gates.get(gate_set) or []):
        return None, {"reason": "empty-gate-set", "requested": gate_set, "legal": legal}
    return legal, None


def invoke_gate_runner(gate_set=None, inputs=None, options=None,
                       not_participating=None, ai_root=None):
    """spawn 前校验 gate_set（unknown/empty/invalid 同防，杜绝空洞 pass），
    通过后经 request.json 子进程调用 gate-runner，原样采集 stdout 单行
    Runner Result JSON。gate_set 为显式必填语义（None → 拒绝，不沿用
    Runner 内部默认值）。"""
    legal, diag = _validate_gate_set(gate_set, ai_root)
    if legal is None:
        classification = ("spawn-failed" if diag.get("reason") == "registry-unreadable"
                          else "rejected-pre-spawn")
        return _result("gate-runner", [], classification, diagnostics=diag)

    request = {"gate_set": gate_set}
    if inputs:
        request["inputs"] = inputs
    if options:
        request["options"] = options
    if not_participating:
        request["not_participating"] = not_participating

    argv = [sys.executable, str(GATE_RUNNER)]
    fd, tmp_name = tempfile.mkstemp(prefix="aic-gate-request-", suffix=".json")
    request_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(request, fh, ensure_ascii=False)
        start = time.monotonic()
        try:
            proc = subprocess.run(argv + [str(request_path)], capture_output=True,
                                  timeout=TIMEOUT_SECONDS)
        except (OSError, subprocess.SubprocessError) as exc:
            return _result("gate-runner", argv, "spawn-failed",
                           duration_ms=_ms(start),
                           stderr_raw=str(exc)[-_STDERR_TAIL:],
                           diagnostics={"request_path": str(request_path),
                                        "detail": f"{type(exc).__name__}: {exc}"[:500]})
        duration_ms = _ms(start)
        stdout_raw = proc.stdout.decode("utf-8", errors="replace")
        stderr_raw = proc.stderr.decode("utf-8", errors="replace")
        try:
            parsed = json.loads(stdout_raw)
        except ValueError:
            # Runner 契约：stdout 即单行 Result JSON；不可解析 = 诚实失败，不猜测。
            return _result("gate-runner", argv, "unparseable-output",
                           exit_code=proc.returncode, stdout_raw=stdout_raw,
                           stderr_raw=stderr_raw, duration_ms=duration_ms,
                           diagnostics={"request_path": str(request_path),
                                        "stderr_tail": stderr_raw[-_STDERR_TAIL:]})
        return _result("gate-runner", argv,
                       _EXIT_MAP.get(proc.returncode, "runner-error"),
                       exit_code=proc.returncode, stdout_raw=stdout_raw,
                       stderr_raw=stderr_raw, duration_ms=duration_ms,
                       parsed=parsed,
                       diagnostics={"request_path": str(request_path),
                                    "stderr_tail": stderr_raw[-_STDERR_TAIL:]})
    finally:
        try:
            request_path.unlink()
        except FileNotFoundError:
            pass


def _machine_id():
    # 与 tools/contract-eval.py machine_id() 同规则（单一表达式镜像，注释锚定）。
    return platform.node() or "unknown-host"


def _audit_path(workspace):
    """contract-eval 审计 JSONL 路径。workspace 缺省时与被调用方同源
    （tools/runtime_state.workspace_root()，含 AI_SYSTEM_WORKSPACE_ROOT 覆盖）。"""
    if workspace is not None:
        ws = Path(workspace)
    else:
        tools_dir = str(AI_ROOT / "tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        from runtime_state import workspace_root
        ws = workspace_root()
    return ws / "metrics" / "by-machine" / _machine_id() / "contract-eval.jsonl"


def _read_lines(path):
    """非空行列表（损坏行也占行——追加式文件按行号切新段是安全的）。"""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return [ln for ln in fh if ln.strip()]
    except FileNotFoundError:
        return []


def invoke_contract_eval(project, change, task, workflow, phase, workspace=None,
                         srcs=None):
    """子进程调用 contract-eval 并做 fail-closed 审计关联（Spec §3/§3.1）。

    stdout 是「人读行、非机器协议」（contract-eval.py:280-283）——仅留档不解析；
    机器证据 = 审计 JSONL 中本次新增的记录（spawn 前记行数，spawn 后取新增段）。
    运行时不重算 execution_id 作关联键（写入方唯一计算）；上下文一致性用记录内
    project/change/task/phase/workflow 字段比对。

    归属模型（§3.1 v3，2026-10-23 裁定修订）：进程内由 _EVAL_LOCK 串行化；
    新增段恰一条 = 本次记录（同上下文并发交错 → ≥2 → ambiguous fail-closed）；
    stdout 为空 = 工具未走完 finalize（任何窗内记录都不可归属本执行）→
    eval-evidence-missing。execution_id 仅作审计记录字段与下游回查信息，
    **不承担运行级身份认证**（冻结工具无 per-run token，同上下文两次执行的
    记录内容不可区分）。结构性残余（如实声明）：跨进程同上下文并发 + 本执行
    追加失败（record-unwritable）+ 外部写者恰落窗 —— 三者叠加时单条外来记录在
    内容上与本次不可区分；彻底消除需工具侧 per-run token（P79 冻结面，越界），
    已记录于 Spec 附一 §3.1 v3。
    """
    argv = [sys.executable, str(CONTRACT_EVAL),
            "--project", str(project), "--change", str(change),
            "--task", str(task), "--workflow", str(workflow),
            "--phase", str(phase)]
    if workspace is not None:
        argv += ["--workspace", str(workspace)]
    # MVP-0/A2：携带 gate 的判据（gate-set-clean / completion-evidence）需要
    # `inputs.src`。它是 Context 层解析出来的**输入**，不是判据本身；缺省不推导
    # （判定器会 fail-closed 为 source-scope-unresolved，绝不回退到仓根）。
    for src in (srcs or []):
        argv += ["--src", str(src)]

    audit_path = _audit_path(workspace)
    with _EVAL_LOCK:
        before = len(_read_lines(audit_path))
        start = time.monotonic()
        try:
            proc = subprocess.run(argv, capture_output=True, timeout=TIMEOUT_SECONDS)
        except (OSError, subprocess.SubprocessError) as exc:
            return _result("contract-eval", argv, "spawn-failed",
                           duration_ms=_ms(start),
                           stderr_raw=str(exc)[-_STDERR_TAIL:],
                           diagnostics={"audit_path": str(audit_path),
                                        "detail": f"{type(exc).__name__}: {exc}"[:500]})
        duration_ms = _ms(start)
        stdout_raw = (proc.stdout or b"").decode("utf-8", errors="replace")
        stderr_raw = (proc.stderr or b"").decode("utf-8", errors="replace")

        new_lines = _read_lines(audit_path)[before:]

    # 完成性门（Spec §3.1 补强）：工具未走完 finalize（stdout 无人读行）→ 其
    # 记录不可归属本执行。只取「是否有输出」的布尔事实，不解析 stdout 内容
    # （保持非机器协议边界）。
    if not stdout_raw.strip():
        return _result("contract-eval", argv, "eval-evidence-missing",
                       exit_code=proc.returncode, stdout_raw=stdout_raw,
                       stderr_raw=stderr_raw, duration_ms=duration_ms,
                       diagnostics={"audit_path": str(audit_path),
                                    "reason": "tool-did-not-complete"})
    if not new_lines:
        return _result("contract-eval", argv, "eval-evidence-missing",
                       exit_code=proc.returncode, stdout_raw=stdout_raw,
                       stderr_raw=stderr_raw, duration_ms=duration_ms,
                       diagnostics={"audit_path": str(audit_path),
                                    "stderr_tail": stderr_raw[-_STDERR_TAIL:]})
    if len(new_lines) > 1:
        return _result("contract-eval", argv, "eval-evidence-ambiguous",
                       exit_code=proc.returncode, stdout_raw=stdout_raw,
                       stderr_raw=stderr_raw, duration_ms=duration_ms,
                       diagnostics={"audit_path": str(audit_path),
                                    "new_count": len(new_lines)})
    try:
        record = json.loads(new_lines[0])
    except ValueError as exc:
        return _result("contract-eval", argv, "eval-evidence-corrupt",
                       exit_code=proc.returncode, stdout_raw=stdout_raw,
                       stderr_raw=stderr_raw, duration_ms=duration_ms,
                       diagnostics={"audit_path": str(audit_path),
                                    "detail": f"unparseable record: {exc}"[:500]})
    missing = [f for f in _AUDIT_REQUIRED_FIELDS if not record.get(f)]
    if missing:
        return _result("contract-eval", argv, "eval-evidence-corrupt",
                       exit_code=proc.returncode, stdout_raw=stdout_raw,
                       stderr_raw=stderr_raw, duration_ms=duration_ms,
                       audit=record,
                       diagnostics={"audit_path": str(audit_path),
                                    "missing_fields": missing})
    context = {"project": str(project), "change": str(change), "task": str(task),
               "phase": str(phase), "workflow": str(workflow)}
    mismatched = [k for k, v in context.items() if record.get(k) != v]
    if mismatched:
        return _result("contract-eval", argv, "eval-evidence-mismatch",
                       exit_code=proc.returncode, stdout_raw=stdout_raw,
                       stderr_raw=stderr_raw, duration_ms=duration_ms,
                       audit=record,
                       diagnostics={"audit_path": str(audit_path),
                                    "mismatched_fields": mismatched})
    # verdict 三态（completed/not-satisfied/undetermined）为权威；exit 仅辅助。
    return _result("contract-eval", argv, "eval-" + record["verdict"],
                   exit_code=proc.returncode, stdout_raw=stdout_raw,
                   stderr_raw=stderr_raw, duration_ms=duration_ms,
                   audit=record,
                   diagnostics={"audit_path": str(audit_path)})
