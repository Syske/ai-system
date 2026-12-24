"""P102 运行日志最小修复：机器事件、诊断检查与可信证据的纯逻辑层。

本模块只提供运行身份、JSONL 事件、Runtime Log 文本块、Markdown 完整性检查，
以及 provenance / evidence 的纯数据结构与序列化。R1、R2 与「能力 1+2」前置切片
均不接 CLI 主入口；真实启动接线属于后续 R3。

信任边界：
- 顶层 certainty 由事件类型唯一决定（EVENT_CERTAINTIES）：machine 事件只由
  本模块 AIC 代码路径产生；agent 事件只经 record_phase_event（aic run record）；
  user 事件只经 record_plan_approved（aic run confirm）；
- 顶层行 schema 沿用 P102 五字段 {type, ts, run_id, certainty, payload}，
  provenance 放在 payload 内且由机器覆盖，不接受调用方自述伪造；
- provider 会话关闭不等于任务完成，不产生 completed / succeeded / verdict；
- evidence 只记录「某生产者提交了一份结构化证据」这一机器事实，
  不证明证据内容为真，也不产出判定；判定权仍在 check.py / capability
  registry 等机器层。P0-3 起由 cli/main.py 的 _launch 与 prompt_builder
  的真实路径调用，并由 tools/run-log.py check 对外提供失败信号。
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
MACHINE_EVENT_TYPES = (
    "run_started",
    "prompt_prepared",
    "agent_launched",
    "agent_launch_failed",
    "agent_session_closed",
    "artifact_snapshot",
    "tool_observed",
    "diagnostic_checked",
    "evidence_recorded",
)
# P102 P2：agent / user 事件由专用写入入口（aic run record / aic run confirm）产生，
# 顶层 certainty 由事件类型唯一决定，调用方不得指定。
AGENT_EVENT_TYPES = ("phase_event",)
USER_EVENT_TYPES = ("plan_approved",)
EVENT_TYPES = MACHINE_EVENT_TYPES + AGENT_EVENT_TYPES + USER_EVENT_TYPES
EVENT_CERTAINTIES = {
    **{name: "machine" for name in MACHINE_EVENT_TYPES},
    **{name: "agent" for name in AGENT_EVENT_TYPES},
    **{name: "user" for name in USER_EVENT_TYPES},
}
ACTOR_ROLES = ("orchestrator", "executor", "verifier", "user", "system")
EVIDENCE_SCHEMA_VERSION = 1
EVIDENCE_FORBIDDEN_KEYS = frozenset(
    {
        "verdict",
        "passed",
        "approved",
        "conclusion",
        "success",
        "failed",
        "status",
        "decision",
        "is_success",
        "task_completed",
        "machine_verified",
    }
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
RUN_GLOBS = ("runs/*.jsonl", "workspaces/*/runs/*.jsonl")
TASK_CARD_DIRS = ("workspaces/*/tasks/cards", "workspaces/*/openspec/changes/*/tasks/cards")
_UNKNOWN_CHANGE = object()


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
    actor: str = "cli"
    role: str = "orchestrator"
    parent_run_id: str | None = None
    task_scope: tuple[str, str | None, str] | None = None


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


@dataclass(frozen=True)
class Evidence:
    """验证者提交的结构化证据；只描述证据，不描述结论。"""

    evidence_id: str
    producer: str
    producer_role: str
    kind: str
    content: dict
    relates_to: str | None

    def payload(self):
        return {
            "schema_version": EVIDENCE_SCHEMA_VERSION,
            "evidence_id": self.evidence_id,
            "producer": self.producer,
            "producer_role": self.producer_role,
            "kind": self.kind,
            "relates_to": self.relates_to,
            "content": self.content,
            "source_certainty": "agent",
            "produces_verdict": False,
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


def scope_segment(value):
    if isinstance(value, str) and value not in (".", "..") and re.fullmatch(r"[\w.-]+", value):
        return value
    return None


def task_key(project_id, change_id, task_id):
    task = scope_segment(task_id.strip() if isinstance(task_id, str) else None)
    if not _project_path_id(project_id) or not task:
        return None
    if change_id is not None and (not scope_segment(change_id) or change_id == "archive"):
        return None
    return project_id, change_id or "", task.lower()


def card_task_key(relative_card):
    parts = Path(relative_card).parts
    if not parts or parts[0] != "workspaces" or parts[-3:-1] != ("tasks", "cards"):
        return None
    if len(parts) == 5:
        return task_key(parts[1], None, Path(parts[-1]).stem)
    if len(parts) == 8 and parts[2:4] == ("openspec", "changes"):
        return task_key(parts[1], parts[4], Path(parts[-1]).stem)
    return None


def scoped_run_start(events):
    starts = [event for event in events if event.get("type") == "run_started"]
    if len(starts) != 1:
        return None
    start = starts[0]
    if (start.get("certainty") == "machine" and scope_segment(start.get("run_id"))
            and isinstance(start.get("payload"), dict)):
        return start
    return None


def run_task_key(relative_run, started, review=None):
    parts = Path(relative_run).parts
    if len(parts) == 4 and parts[0] == "workspaces" and parts[2] == "runs":
        project = parts[1]
        if started.get("project_id") not in (None, project):
            raise ValueError("run project_id conflicts with its directory")
    elif len(parts) == 2 and parts[0] == "runs" and started.get("project_id") is None:
        project = None
    else:
        raise ValueError("run path conflicts with its project scope")
    # 缺失表示归属未知；只有显式 null 表示项目根旧卡。
    change = started.get("change_id", _UNKNOWN_CHANGE)
    task = started.get("task_id")
    if review is not None:
        reviewed_project = review.get("reviewed_project_id", project)
        reviewed_change = review.get("reviewed_change_id", change)
        reviewed_task = review.get("reviewed_task_id")
        expected_task = task.strip().lower() if isinstance(task, str) else None
        if (project is not None and reviewed_project != project
                or change is not _UNKNOWN_CHANGE and reviewed_change != change
                or expected_task and (not isinstance(reviewed_task, str)
                                      or reviewed_task.strip().lower() != expected_task)):
            raise ValueError("reviewed task scope conflicts with run_started")
        project, change, task = reviewed_project, reviewed_change, reviewed_task
    return task_key(project, change, task)


def read_indexed_events(path):
    events = []
    bad = 0
    try:
        with Path(path).open(encoding="utf-8", errors="replace") as handle:
            for lineno, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                except (ValueError, RecursionError):
                    bad += 1
                    continue
                if not isinstance(event, dict):
                    bad += 1
                    continue
                events.append((lineno, event))
    except OSError:
        return [], bad + 1
    return events, bad


def _validate_provenance(actor, role, parent_run_id):
    """provenance 是机器事实：校验取值，拒绝调用方自述非法身份。"""
    if not isinstance(actor, str) or not actor.strip():
        raise ValueError("actor must be a non-empty string")
    if role not in ACTOR_ROLES:
        raise ValueError(f"unsupported actor role: {role!r}")
    if parent_run_id is not None:
        if (
            not isinstance(parent_run_id, str)
            or not _PROJECT_ID_RE.fullmatch(parent_run_id)
            or parent_run_id in (".", "..")
        ):
            raise ValueError("parent_run_id must be a valid run id or None")
    return actor.strip(), role, parent_run_id


def _reject_verdict_keys(value, path="content"):
    """递归拒绝判定类字段：evidence 不得夹带 verdict / passed / status 等结论。"""
    if isinstance(value, dict):
        for key, item in value.items():
            name = str(key).lower().replace("-", "_").strip()
            if name in EVIDENCE_FORBIDDEN_KEYS:
                raise ValueError(
                    f"evidence {path}.{key} carries a verdict-like field"
                )
            _reject_verdict_keys(item, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _reject_verdict_keys(item, f"{path}[{index}]")


def _event_line(event_type, run_id, payload, now=None):
    if event_type not in EVENT_TYPES:
        raise ValueError(f"unsupported event type: {event_type!r}")
    if not isinstance(payload, dict):
        raise TypeError("event payload must be a dict")
    event = {
        "type": event_type,
        "ts": _iso_now(now),
        "run_id": run_id,
        "certainty": EVENT_CERTAINTIES[event_type],
        "payload": payload,
    }
    return json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"


def _append_event(path, event_type, run_id, payload, now=None, create=False,
                  run=None):
    """单行追加；create=True 时独占创建，绝不覆盖既有运行记录。

    run 提供时，机器权威地把 provenance 覆盖注入 payload。调用方即使自己写了
    provenance 字段也会被覆盖——事实层不接受 agent / 调用方自述。
    """
    if run is not None:
        payload = dict(payload)
        payload["provenance"] = {
            "actor": run.actor,
            "role": run.role,
            "parent_run_id": run.parent_run_id,
        }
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
              cwd=None, now=None, actor="cli", role="orchestrator",
              parent_run_id=None, task_id=None, change_id=_UNKNOWN_CHANGE):
    """Write run_started; omit unknown change IDs, use None only for project-root cards."""
    if project_id is not None and not isinstance(project_id, str):
        raise TypeError("project_id must be a string or None")
    if task_id is not None and not isinstance(task_id, str):
        raise TypeError("task_id must be a string or None")
    if change_id is not _UNKNOWN_CHANGE and task_key(project_id, change_id, task_id) is None:
        raise ValueError("invalid project, change, or task scope")
    actor, role, parent_run_id = _validate_provenance(actor, role, parent_run_id)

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
            actor=actor,
            role=role,
            parent_run_id=parent_run_id,
            task_scope=(project_id, change_id, task_id) if change_id is not _UNKNOWN_CHANGE else None,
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
        if task_id:
            payload["task_id"] = task_id
        if change_id is not _UNKNOWN_CHANGE:
            payload["change_id"] = change_id
        try:
            _append_event(
                jsonl_path,
                "run_started",
                run_id,
                payload,
                now=now,
                create=True,
                run=context,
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
    _append_event(
        run.jsonl_path, "prompt_prepared", run.run_id, payload, now=now, run=run
    )


def record_agent_launched(run, command, launcher_pid=None, now=None,
                          skills=None):
    if not isinstance(command, str) or not command:
        raise ValueError("launcher command must be a non-empty string")
    if skills is not None and (
        not isinstance(skills, (list, tuple))
        or not all(isinstance(s, str) and s for s in skills)
    ):
        raise TypeError("skills must be a list of non-empty strings")
    payload = {
        "launcher_command": command,
        "launcher_pid": launcher_pid,
        "launch_cwd": str(run.cwd),
        # P0-3：记录本轮真正注入的 skill，供 tools/run-log.py check 比对。
        "skills": list(skills or []),
    }
    _append_event(
        run.jsonl_path, "agent_launched", run.run_id, payload, now=now, run=run
    )


def latest_run_file(workspace_root, project_id=None):
    """返回最新一份 run JSONL 文件；没有 run 时返回 None。

    只读文件系统，按 mtime 选择，便于 `run-log.py trailer` 打印最近一次
    run 的 trailer，不改变任何事件或状态。
    """
    workspace = Path(workspace_root).resolve()
    if project_id:
        safe_project = _project_path_id(project_id)
        runs_dirs = [workspace / "workspaces" / safe_project / "runs"]
    else:
        runs_dirs = [workspace / "runs"]
        workspaces = workspace / "workspaces"
        if workspaces.is_dir():
            runs_dirs.extend(sorted(workspaces.glob("*/runs")))
    candidates = []
    for runs_dir in runs_dirs:
        if runs_dir.is_dir():
            candidates.extend(runs_dir.glob("*.jsonl"))
    if not candidates:
        return None
    return max(candidates, key=lambda path: path.stat().st_mtime)


def read_events(path):
    """读取 run 事件：path 可为单个 .jsonl 文件或包含 .jsonl 的目录。"""
    target = Path(path)
    if target.is_dir():
        files = sorted(target.rglob("*.jsonl"))
    elif target.is_file():
        files = [target]
    else:
        raise FileNotFoundError(f"run log path does not exist: {target}")
    if not files:
        raise FileNotFoundError(f"no .jsonl event files under: {target}")

    events = []
    for file in files:
        text = file.read_text(encoding="utf-8", errors="replace")
        for line_no, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{file}:{line_no}: invalid JSON event: {exc}"
                ) from exc
            if not isinstance(event, dict):
                raise ValueError(f"{file}:{line_no}: event must be an object")
            events.append(event)
    return events


def recorded_skills(events):
    """汇总 agent_launched 事件里的 skills（跨事件取并集、保持顺序）。"""
    skills = []
    for event in events:
        if event.get("type") != "agent_launched":
            continue
        payload = event.get("payload")
        if not isinstance(payload, dict):
            continue
        for skill in payload.get("skills") or []:
            if isinstance(skill, str) and skill and skill not in skills:
                skills.append(skill)
    return skills


def record_agent_launch_failed(run, command, error, now=None):
    if not isinstance(command, str) or not command:
        raise ValueError("launcher command must be a non-empty string")
    payload = {
        "launcher_command": command,
        "error_type": type(error).__name__,
        "error_message": str(error)[:500],
    }
    _append_event(
        run.jsonl_path, "agent_launch_failed", run.run_id, payload, now=now, run=run
    )


def record_artifact_snapshot(run, phase, artifacts, now=None):
    """记录一次产物快照（phase=before/after）。

    每条产物只保留最小集：相对路径 path、字节数 size、sha256 摘要。
    只描述机器看到的事实，不判断产物是否合格。
    """
    if phase not in ("before", "after"):
        raise ValueError("phase must be before or after")
    if not isinstance(artifacts, (list, tuple)):
        raise TypeError("artifacts must be a list")
    normalized = []
    for item in artifacts:
        if not isinstance(item, dict):
            raise TypeError("artifact entry must be a dict")
        path = item.get("path")
        size = item.get("size")
        digest = item.get("sha256")
        if not isinstance(path, str) or not path:
            raise ValueError("artifact path must be a non-empty string")
        if not isinstance(size, int) or size < 0:
            raise ValueError("artifact size must be a non-negative integer")
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(ch not in "0123456789abcdef" for ch in digest.lower())
        ):
            raise ValueError("artifact sha256 must be a 64-char hex digest")
        normalized.append({"path": path, "size": size, "sha256": digest})
    payload = {
        "phase": phase,
        "count": len(normalized),
        "artifacts": normalized,
    }
    _append_event(
        run.jsonl_path, "artifact_snapshot", run.run_id, payload, now=now, run=run
    )


CARD_VERIFY_SOURCE = "aic-card-verify"


def card_verification_exit_codes(run, commands):
    if run.task_scope is None or run.jsonl_path.resolve() != run.jsonl_path:
        return None
    indexed, _ = read_indexed_events(run.jsonl_path)
    start = scoped_run_start(event for _, event in indexed)
    if start is None or start["run_id"] != run.run_id:
        return None
    try:
        scope = run_task_key(run.jsonl_path.relative_to(run.workspace_root), start["payload"])
    except ValueError:
        return None
    if scope is None or scope != task_key(*run.task_scope):
        return None
    exit_codes = dict.fromkeys(commands)
    for _, event in indexed:
        if (event.get("type") != "tool_observed" or event.get("certainty") != "machine"
                or event.get("run_id") != run.run_id):
            continue
        payload = event.get("payload")
        if not isinstance(payload, dict) or payload.get("source") != CARD_VERIFY_SOURCE:
            continue
        command, code = payload.get("command"), payload.get("exit_code")
        if isinstance(command, str) and command in exit_codes and type(code) is int:
            exit_codes[command] = code
    return exit_codes


def record_tool_observed(run, command, exit_code, duration_ms, now=None, *, source=None):
    """记录一次工具/子进程观测：命令、退出码、耗时（毫秒）。"""
    if not isinstance(command, str) or not command:
        raise ValueError("command must be a non-empty string")
    if exit_code is not None and not isinstance(exit_code, int):
        raise TypeError("exit_code must be an integer or None")
    if not isinstance(duration_ms, int) or duration_ms < 0:
        raise ValueError("duration_ms must be a non-negative integer")
    payload = {
        "command": command,
        "exit_code": exit_code,
        "duration_ms": duration_ms,
    }
    if source is not None:
        payload["source"] = source
    _append_event(
        run.jsonl_path, "tool_observed", run.run_id, payload, now=now, run=run
    )


def record_session_closed(run, exit_code, duration_ms, close_reason, now=None):
    """记录 agent 会话关闭事件。

    close_reason 取值：exited（正常退出）/ interrupted（用户中断）/
    launch-failed（子进程启动失败，OSError 路径）。provider 会话关闭不代表
    任务完成，本事件不产生 completed/verdict。
    """
    if close_reason not in ("exited", "interrupted", "launch-failed"):
        raise ValueError(
            "close_reason must be exited, interrupted or launch-failed"
        )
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
        run.jsonl_path, "agent_session_closed", run.run_id, payload, now=now, run=run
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
        run.jsonl_path, "diagnostic_checked", run.run_id, check.payload(),
        now=now, run=run,
    )
    return check


def make_evidence(producer, kind, content, producer_role="verifier",
                  relates_to=None, evidence_id=None):
    """构造结构化证据；递归拒绝判定类字段，绝不产出 verdict。

    这是纯数据结构，不验证证据内容真伪、不代表机器已认可该证据。
    角色只能是 ACTOR_ROLES 中的身份，防止自造「判定者」角色。
    """
    if not isinstance(producer, str) or not producer.strip():
        raise ValueError("producer must be a non-empty string")
    if not isinstance(kind, str) or not kind.strip():
        raise ValueError("kind must be a non-empty string")
    if not isinstance(content, dict):
        raise TypeError("evidence content must be a dict")
    if producer_role not in ACTOR_ROLES:
        raise ValueError(f"unsupported producer role: {producer_role!r}")
    if relates_to is not None and (
        not isinstance(relates_to, str) or not relates_to.strip()
    ):
        raise ValueError("relates_to must be a non-empty string or None")
    if evidence_id is None:
        evidence_id = "ev-" + secrets.token_hex(8)
    elif not isinstance(evidence_id, str) or not evidence_id.strip():
        raise ValueError("evidence_id must be a non-empty string")
    _reject_verdict_keys(content)
    return Evidence(
        evidence_id=evidence_id,
        producer=producer.strip(),
        producer_role=producer_role,
        kind=kind.strip(),
        content=content,
        relates_to=relates_to,
    )


def record_evidence(run, evidence, now=None):
    """记录「某生产者提交了这份证据」的机器事实；不验证真伪、不产出判定。"""
    if not isinstance(evidence, Evidence):
        raise TypeError("evidence must be an Evidence")
    _append_event(
        run.jsonl_path, "evidence_recorded", run.run_id, evidence.payload(),
        now=now, run=run,
    )


def resolve_recorded_run_id(path, run_id=None):
    """校验目标 run 日志存在且含 run_started；返回（并核验）该文件的 run_id。

    P102 P2：agent / user 事件只能追加到真实存在的 run 记录里——目标文件必须存在，
    且文件内 run_started 的 run_id 与调用方声明的 run_id 一致（防止向陌生/跨域文件追加）。
    """
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"run log path does not exist: {target}")
    events = read_events(target)
    started = next(
        (event for event in events if event.get("type") == "run_started"), None
    )
    if started is None:
        raise ValueError(f"no run_started event in {target}")
    actual = started.get("run_id")
    if not isinstance(actual, str) or not actual:
        raise ValueError(f"run_started event missing run_id in {target}")
    if run_id is not None and run_id != actual:
        raise ValueError(
            f"run_id {run_id!r} does not match run_started {actual!r} in {target}"
        )
    return actual


def _record_certain_event(path, event_type, payload, certainty, run_id=None, now=None):
    """按写入路径写入 agent/user 事件；certainty 由路径固定，不接受 payload 自述。"""
    expected = EVENT_CERTAINTIES.get(event_type)
    if expected is None:
        raise ValueError(f"unsupported event type: {event_type!r}")
    if expected != certainty:
        raise ValueError(
            f"event type {event_type!r} requires certainty {expected!r}; "
            f"{certainty!r} write path cannot produce it"
        )
    if not isinstance(payload, dict):
        raise TypeError("event payload must be a dict")
    if "certainty" in payload:
        raise ValueError(
            "payload must not set certainty; certainty is fixed by the write path"
        )
    _reject_verdict_keys(payload, "payload")
    actual_run_id = resolve_recorded_run_id(path, run_id)
    _append_event(path, event_type, actual_run_id, payload, now=now)
    return actual_run_id


def record_phase_event(path, payload, run_id=None, now=None):
    """Agent 写入路径：记录 phase_event（certainty 固定 agent）。"""
    return _record_certain_event(
        path, "phase_event", payload, "agent", run_id=run_id, now=now
    )


def record_plan_approved(path, payload, run_id=None, now=None):
    """用户写入路径：记录 plan_approved（certainty 固定 user）。"""
    return _record_certain_event(
        path, "plan_approved", payload, "user", run_id=run_id, now=now
    )
