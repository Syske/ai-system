"""P102 运行日志最小修复（R1）：机器事件与诊断检查的纯逻辑层。

本模块只提供运行身份、JSONL 事件、Runtime Log 文本块和 Markdown 完整性检查。
R1 不接 CLI 主入口；真实启动接线属于后续 R3。

信任边界：所有事件由本模块的 AIC 代码路径产生，certainty 固定为 machine。
provider 会话关闭不等于任务完成，因此这里不产生 completed / succeeded 事件。
"""

import hashlib
import json
import os
import re
import secrets
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

RUN_KINDS = ("command", "workflow", "skill")
EVENT_TYPES = (
    "run_started",
    "prompt_prepared",
    "agent_launched",
    "agent_launch_failed",
    "agent_session_closed",
    "diagnostic_checked",
)
REQUIRED_SECTIONS = (
    "## 运行对象",
    "## 结果",
    "## 验证 (gate)",
    "## 修改文件",
    "## 新建文件",
    "## 偏差 (L1/L2)",
    "## 风险",
    "## 下一步建议",
    "## Reflection (五问)",
)
_PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_RUN_ID_LINE_RE = re.compile(r"^- Run ID:\s+`([^`]+)`\s*$")


@dataclass(frozen=True)
class RunContext:
    run_id: str
    kind: str
    name: str
    project_id: str | None
    workspace_root: Path
    ai_system_root: Path
    cwd: Path
    diagnostic_path: Path
    jsonl_path: Path


@dataclass(frozen=True)
class DiagnosticCheck:
    exists: bool
    size_bytes: int
    missing_sections: tuple[str, ...]
    status: str

    def payload(self):
        return {
            "exists": self.exists,
            "size_bytes": self.size_bytes,
            "missing_sections": list(self.missing_sections),
            "status": self.status,
        }


def _safe_component(value):
    text = re.sub(r"[^A-Za-z0-9_-]+", "-", str(value)).strip("-_")
    return text or "session"


def _timestamp(now):
    return (now or datetime.now()).strftime("%Y%m%d-%H%M%S")


def _iso_now(now=None):
    value = now or datetime.now().astimezone()
    if value.tzinfo is None:
        value = value.astimezone()
    return value.isoformat(timespec="seconds")


def new_run_id(kind, name, now=None):
    """生成不含路径分隔符的运行身份；同秒碰撞由随机后缀规避。"""
    if kind not in RUN_KINDS:
        raise ValueError(f"unsupported run kind: {kind!r}")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("run name must be a non-empty string")
    return "-".join(
        (kind, _safe_component(name), _timestamp(now), secrets.token_hex(4))
    )


def _project_path_id(project_id):
    if not isinstance(project_id, str):
        return None
    if not _PROJECT_ID_RE.fullmatch(project_id):
        return None
    if project_id in (".", ".."):
        return None
    return project_id


def _event_line(event_type, run_id, payload, now=None):
    if event_type not in EVENT_TYPES:
        raise ValueError(f"unsupported event type: {event_type!r}")
    if not isinstance(payload, dict):
        raise TypeError("event payload must be a dict")
    event = {
        "type": event_type,
        "ts": _iso_now(now),
        "run_id": run_id,
        "certainty": "machine",
        "payload": payload,
    }
    return json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"


def _append_event(path, event_type, run_id, payload, now=None, create=False):
    """单行追加；create=True 时独占创建，绝不覆盖既有运行记录。"""
    line = _event_line(event_type, run_id, payload, now)
    mode = "x" if create else "a"
    with Path(path).open(mode, encoding="utf-8", newline="\n") as handle:
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())


def _run_paths(workspace_root, ai_system_root, project_id, run_id):
    workspace = Path(workspace_root).resolve()
    ai_root = Path(ai_system_root).resolve()
    if workspace == ai_root or ai_root in workspace.parents:
        raise ValueError("runtime state must live outside the ai-system repository")

    safe_project = _project_path_id(project_id)
    if safe_project:
        jsonl_path = workspace / "workspaces" / safe_project / "runs" / f"{run_id}.jsonl"
    else:
        jsonl_path = workspace / "runs" / f"{run_id}.jsonl"
    diagnostic_path = workspace / "logs" / f"{run_id}.md"
    return workspace, ai_root, jsonl_path, diagnostic_path


def start_run(kind, name, workspace_root, ai_system_root, project_id=None,
              cwd=None, now=None):
    """分配身份并写入 run_started；不创建 Markdown，保证 missing 可观测。"""
    if project_id is not None and not isinstance(project_id, str):
        raise TypeError("project_id must be a string or None")

    for _ in range(100):
        run_id = new_run_id(kind, name, now)
        workspace, ai_root, jsonl_path, diagnostic_path = _run_paths(
            workspace_root, ai_system_root, project_id, run_id
        )
        if jsonl_path.exists() or diagnostic_path.exists():
            continue
        context = RunContext(
            run_id=run_id,
            kind=kind,
            name=name,
            project_id=project_id,
            workspace_root=workspace,
            ai_system_root=ai_root,
            cwd=Path(cwd).resolve() if cwd is not None else workspace,
            diagnostic_path=diagnostic_path,
            jsonl_path=jsonl_path,
        )
        jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "kind": kind,
            "name": name,
            "project_id": project_id,
            "workspace_root": str(workspace),
            "ai_system_root": str(ai_root),
            "cwd": str(context.cwd),
            "diagnostic_path": str(diagnostic_path),
        }
        try:
            _append_event(
                jsonl_path,
                "run_started",
                run_id,
                payload,
                now=now,
                create=True,
            )
        except FileExistsError:
            continue
        return context
    raise RuntimeError("could not allocate a unique run_id")


def render_runtime_block(run):
    """返回真实启动时追加到 prompt 末尾的权威日志指令。"""
    return (
        "# Runtime Log\n\n"
        f"- Run ID: `{run.run_id}`\n"
        f"- Diagnostic path: `{run.diagnostic_path}`\n\n"
        "Write the per-run diagnostic Markdown to the exact path above before "
        "declaring completion or stopping. Preserve the Run ID. Do not invent a "
        "filename or timestamp. If you cannot write it, report the write failure "
        "explicitly. Do not invent machine events or claim a machine-verified "
        "task completion.\n"
    )


_RUNTIME_BLOCK_RE = re.compile(r"(?m)^# Runtime Log[ \t]*$")


def append_runtime_block(prompt, run):
    """把权威 Runtime Log 块追加到 prompt 末尾，返回新字符串（不修改入参）。

    纯函数：只在真实启动路径由 CLI 调用；PromptBuilder.build() 不经过这里，
    因此 golden / --print-prompt / --answers 保持原样。重复调用不会叠加多个块，
    始终以最后一次传入的 RunContext 为权威。
    """
    if not isinstance(prompt, str):
        raise TypeError("prompt must be a string")
    base = prompt.rstrip("\n")
    match = _RUNTIME_BLOCK_RE.search(base)
    if match:
        base = base[: match.start()].rstrip("\n")
    return base + "\n\n" + render_runtime_block(run).rstrip("\n") + "\n"


def record_prompt_prepared(run, prompt, delivery_mode, now=None):
    if not isinstance(prompt, str):
        raise TypeError("prompt must be a string")
    if not isinstance(delivery_mode, str) or not delivery_mode:
        raise ValueError("delivery_mode must be a non-empty string")
    payload = {
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "delivery_mode": delivery_mode,
        "diagnostic_path": str(run.diagnostic_path),
    }
    _append_event(run.jsonl_path, "prompt_prepared", run.run_id, payload, now=now)


def record_agent_launched(run, command, launcher_pid=None, now=None):
    if not isinstance(command, str) or not command:
        raise ValueError("launcher command must be a non-empty string")
    payload = {
        "launcher_command": command,
        "launcher_pid": launcher_pid,
        "launch_cwd": str(run.cwd),
    }
    _append_event(run.jsonl_path, "agent_launched", run.run_id, payload, now=now)


def record_agent_launch_failed(run, command, error, now=None):
    if not isinstance(command, str) or not command:
        raise ValueError("launcher command must be a non-empty string")
    payload = {
        "launcher_command": command,
        "error_type": type(error).__name__,
        "error_message": str(error)[:500],
    }
    _append_event(
        run.jsonl_path, "agent_launch_failed", run.run_id, payload, now=now
    )


def record_session_closed(run, exit_code, duration_ms, close_reason, now=None):
    if close_reason not in ("exited", "interrupted"):
        raise ValueError("close_reason must be exited or interrupted")
    if exit_code is not None and not isinstance(exit_code, int):
        raise TypeError("exit_code must be an integer or None")
    if not isinstance(duration_ms, int) or duration_ms < 0:
        raise ValueError("duration_ms must be a non-negative integer")
    payload = {
        "exit_code": exit_code,
        "duration_ms": duration_ms,
        "close_reason": close_reason,
    }
    _append_event(
        run.jsonl_path, "agent_session_closed", run.run_id, payload, now=now
    )


def check_diagnostic(run):
    """只检查存在性、章节与 Run ID；不评价内容真实性或任务成功。"""
    path = Path(run.diagnostic_path)
    if not path.exists():
        return DiagnosticCheck(
            False, 0, tuple(REQUIRED_SECTIONS) + ("run_id",), "missing"
        )
    if not path.is_file():
        raise OSError(f"diagnostic path is not a file: {path}")

    raw = path.read_bytes()
    text = raw.decode("utf-8")
    lines = {line.strip() for line in text.splitlines()}
    missing = [section for section in REQUIRED_SECTIONS if section not in lines]
    run_ids = []
    for line in text.splitlines():
        match = _RUN_ID_LINE_RE.fullmatch(line.strip())
        if match:
            run_ids.append(match.group(1))
    if run.run_id not in run_ids:
        missing.append("run_id")
    status = "incomplete" if missing else "complete"
    return DiagnosticCheck(True, len(raw), tuple(missing), status)


def record_diagnostic_checked(run, check, now=None):
    if not isinstance(check, DiagnosticCheck):
        raise TypeError("check must be a DiagnosticCheck")
    _append_event(
        run.jsonl_path, "diagnostic_checked", run.run_id, check.payload(), now=now
    )
    return check
