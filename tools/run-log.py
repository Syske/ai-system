#!/usr/bin/env python3
"""P0-3：run 日志对外入口。

`check` 比对「phase 声明的 skill」与本次 run 的 `agent_launched` 事件里记录的
skill，缺任一即退出 1 并打印缺失项；齐全退出 0。只读事件，不重新实现日志语义。
`trailer` 打印当前/最近 run 的 `Aic-Run-Id: <run_id>` 行，供提交 commit 时粘贴。
"""

import argparse
import json
import os
import re
import subprocess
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


def _git_version_tuple():
    """返回 git 主/次版本号，取不到返回 None（供 interpret-trailers 探测）。"""
    result = subprocess.run(
        ["git", "--version"], capture_output=True, text=True
    )
    if result.returncode != 0:
        return None
    match = re.search(r"(\d+)\.(\d+)", result.stdout)
    if not match:
        return None
    return (int(match.group(1)), int(match.group(2)))


def _resolve_msgfile(repo, msgfile):
    """解析提交消息文件：显式路径优先，否则 git --git-path COMMIT_EDITMSG。

    `git rev-parse --git-path` 返回相对路径（cwd 相对，`-C repo` 时即相对
    repo 根）；必须拼回 repo 再传给 git interpret-trailers。
    """
    if msgfile:
        path = Path(msgfile).expanduser()
        if not path.is_absolute():
            path = (repo / path)
        return path
    result = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--git-path", "COMMIT_EDITMSG"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise ValueError(
            f"cannot locate COMMIT_EDITMSG: {result.stderr.strip() or 'git failed'}"
        )
    path = Path(result.stdout.strip())
    if not path.is_absolute():
        path = (repo / path)
    return path


def _inject_trailer(repo, msgfile, run_id, print_line=False):
    """把 `Aic-Run-Id: <run_id>` 写进提交消息文件（不覆盖既有文件内容）。"""
    path = _resolve_msgfile(repo, msgfile)
    if not path.is_file():
        raise ValueError(f"commit message file not found: {path}")
    version = _git_version_tuple()
    if version is None or version < (2, 2):
        # 旧 git 没有 interpret-trailers：退化为打印建议行，不失败。
        print(f"Aic-Run-Id: {run_id}")
        print(
            "INFO: git < 2.2 lacks interpret-trailers; trailer 未写入消息文件，"
            "请手工加上上一行",
            file=sys.stderr,
        )
        return 0
    result = subprocess.run(
        [
            "git", "-C", str(repo), "interpret-trailers", "--in-place",
            "--trailer", f"Aic-Run-Id: {run_id}", str(path),
        ],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise ValueError(
            f"git interpret-trailers failed: {result.stderr.strip() or 'git failed'}"
        )
    if print_line:
        print(f"Aic-Run-Id: {run_id}")
    return 0


def _trailer(args):
    """打印当前/最近 run 的 commit trailer 行；--in-place 时注入提交消息。"""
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
    if getattr(args, "in_place", None) is not None:
        repo = Path(args.repo).expanduser().resolve() if args.repo else Path.cwd()
        if not repo.exists():
            print(f"ERROR: repo path does not exist: {repo}", file=sys.stderr)
            return 1
        try:
            return _inject_trailer(
                repo, args.in_place, run_id, print_line=bool(args.print_line)
            )
        except (OSError, ValueError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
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


# ---------------------------------------------------------------------------
# check_run 事件：check.py 每完成一次执行追加 1 条，供 `check.py --stats` 聚合。
#
# `check_run` 尚未进入事实层事件枚举（cli/services/run_log.py:EVENT_TYPES，
# 该文件不在本任务范围内），因此写入不经 `_event_line` 的枚举校验；但行形态、
# 编码与落盘语义（单行、ensure_ascii=False、compact separators、flush+fsync）
# 完全沿用 `run_log._append_event`，保持 run 日志的可追加、可逐行解析。
# ---------------------------------------------------------------------------

CHECK_RUN_EVENT = "check_run"


def append_check_run(jsonl_path, run_id, payload, now=None):
    """向 run 日志追加一条 `check_run` 事件，返回写入的 event dict。

    只做单行追加：既有内容一律不改写。路径不可写 / 父目录缺失时抛 OSError，
    JSON 可序列化失败时抛 TypeError —— 由调用方决定是否吞掉（check.py 只提示
    到 stderr，不改变退出码）。
    """
    if not isinstance(payload, dict):
        raise TypeError("event payload must be a dict")
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("run_id must be a non-empty string")
    event = {
        "type": CHECK_RUN_EVENT,
        "ts": run_log._iso_now(now),
        "run_id": run_id,
        "certainty": "machine",
        "payload": payload,
    }
    line = json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
    with Path(jsonl_path).open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())
    return event


def read_jsonl_tolerant(path):
    """读取单个 JSONL 文件 → (events, bad_lines)。

    与 `run_log.read_events` 不同，这里**不抛错**：损坏的行只计数并跳过，让
    `--stats` 在历史被截断/手改过的情况下仍可用。文件不可读同样只计 1 条坏行。
    """
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [], 1
    events = []
    bad = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            bad += 1
            continue
        if not isinstance(event, dict):
            bad += 1
            continue
        events.append(event)
    return events, bad


def _count(value):
    """事件计数归一：只接受非负整数（bool 不算），其余按 0。"""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return value


def aggregate_check_runs(paths):
    """聚合若干 run 日志的 `check_run` 事件 → (per_check, meta)。

    per_check[name] = {runs_seen, fired, warnings, errors, last_fired_at}
    - runs_seen：出现过该检查的**不同 run** 数（同一 run 的重复事件只算一次）；
    - fired：该检查 warn+error>0 的 run 数；
    - warnings/errors：按 (run_id, name) 去重后的计数之和（同一 run 的重复事件
      取 ts 较新者，避免重试写两次被重复计入）；
    - last_fired_at：最近一次触发时的 ts（未触发为 None）。

    meta = {files, events, runs, bad_lines}：files 为扫描的文件数，events 为认出
    的 check_run 事件数（去重前），runs 为不同 run_id 数，bad_lines 为被跳过的
    坏行/坏事件数。空历史 → ({}, files=N, events=0, runs=0, bad_lines=0)。
    """
    meta = {"files": 0, "events": 0, "runs": 0, "bad_lines": 0}
    records = {}
    run_ids = set()
    for path in paths:
        meta["files"] += 1
        events, bad = read_jsonl_tolerant(path)
        meta["bad_lines"] += bad
        for event in events:
            if event.get("type") != CHECK_RUN_EVENT:
                continue
            run_id = event.get("run_id")
            payload = event.get("payload")
            if (
                not isinstance(run_id, str)
                or not run_id.strip()
                or not isinstance(payload, dict)
                or not isinstance(payload.get("per_check"), dict)
            ):
                meta["bad_lines"] += 1
                continue
            meta["events"] += 1
            run_ids.add(run_id)
            ts = event.get("ts") if isinstance(event.get("ts"), str) else ""
            for name, counts in payload["per_check"].items():
                if not isinstance(name, str) or not isinstance(counts, dict):
                    meta["bad_lines"] += 1
                    continue
                key = (run_id, name)
                previous = records.get(key)
                if previous is not None and previous["ts"] > ts:
                    continue
                records[key] = {
                    "warn": _count(counts.get("warn")),
                    "error": _count(counts.get("error")),
                    "ts": ts,
                }

    per_check = {}
    for (run_id, name), record in records.items():
        row = per_check.setdefault(
            name,
            {"runs_seen": 0, "fired": 0, "warnings": 0, "errors": 0,
             "last_fired_at": None},
        )
        row["runs_seen"] += 1
        row["warnings"] += record["warn"]
        row["errors"] += record["error"]
        if record["warn"] + record["error"] > 0:
            row["fired"] += 1
            last = row["last_fired_at"]
            if record["ts"] and (last is None or record["ts"] > last):
                row["last_fired_at"] = record["ts"]

    meta["runs"] = len(run_ids)
    return per_check, meta


# ---------------------------------------------------------------------------
# review_completed 事件：独立 review 会话在 review 结束时追加 1 条，作为
# 「review 必须独立」的可机检证据（SSOT：templates/runtime/runtime-review.md
# §Review Independence (hard gate)）。与 check_run 同理，该事件尚未进入
# cli/services/run_log.py:EVENT_TYPES（不在本文件范围内），因此写入不经
# `_event_line` 的枚举校验；行形态与落盘语义（单行、ensure_ascii=False、
# compact separators、flush+fsync）完全沿用 `run_log._append_event`。
# ---------------------------------------------------------------------------

REVIEW_COMPLETED_EVENT = "review_completed"

# review 状态机（SSOT：runtime-review.md §Review Independence → Rule 3）。
# 只有 passed 允许进入下一步；needs_revision 回修复；rejected 停止升级。
REVIEW_STATES = ("pending", "in_progress", "passed", "needs_revision", "rejected")

# verdict 封闭词表（P102 P2 / G1：文档口径 pass | changes_required | reject；
# 写入端按封闭枚举校验，历史 JSONL 只读不回溯）。
REVIEW_VERDICTS = ("pass", "changes_required", "reject")

# 同一任务的修订轮次上限：round 0 = 首次 review，1–2 = 修复后重审；
# 再次 needs_revision（round >= 2）即升级用户，不自动放行。
MAX_REVISION_ROUNDS = 2

REVIEW_PAYLOAD_KEYS = (
    "reviewer_run_id",
    "reviewed_task_id",
    "verdict",
    "review_state",
    "round",
    "independence",
    "reviewed_paths",
)

# 「独立 review 治理」快照绑定字段（§3.2/3.3）：reviewer 收到的不可变审查包 +
# 身份链。写入时可选（老事件没有这些字段）；机器裁决（adjudicate_review_verdict）
# 把它们当作可接受 verdict 的必要条件。
REVIEW_BINDING_KEYS = (
    "reviewed_commit",
    "card_sha256",
    "spec_sha256",
    "evidence_refs",
    "parent_run_id",
)

# 可选字段：needs_revision 重新进入修复时的原因（旧事件没有，出现即校验）。
REVIEW_OPTIONAL_KEYS = ("reopen_reason", "reviewed_project_id", "reviewed_change_id")


def next_action(review_state, round_no=0):
    """review_state（+ round）→ 下一步动作，review 门禁的唯一判定入口。

    返回值：
    - "advance"  —— 只有 passed：允许进入下一步（verify）；
    - "fix"      —— needs_revision 且 round < MAX_REVISION_ROUNDS：回到修复并
                    round+1；禁止标记完成、禁止进入下一步；
    - "escalate" —— rejected，或 needs_revision 已超轮次上限：停止并升级用户，
                    不得自动放行；
    - "stop"     —— pending / in_progress：尚未形成结论，不得完成或继续。
    """
    if review_state not in REVIEW_STATES:
        raise ValueError(f"invalid review_state: {review_state!r}")
    if review_state == "passed":
        return "advance"
    if review_state == "needs_revision":
        return "fix" if round_no < MAX_REVISION_ROUNDS else "escalate"
    if review_state == "rejected":
        return "escalate"
    return "stop"


def can_advance(review_state):
    """只有 passed 允许进入下一步；needs_revision / rejected / pending 一律否。"""
    return next_action(review_state) == "advance"


def _normalize_review_binding(payload):
    """校验并归一化 review 快照绑定字段（§3.3；均为可选，出现即校验）。"""
    binding = {}

    commit = payload.get("reviewed_commit")
    if commit is not None:
        if not isinstance(commit, str) or not commit.strip():
            raise ValueError("reviewed_commit must be a non-empty string")
        binding["reviewed_commit"] = commit.strip()

    for key in ("card_sha256", "spec_sha256"):
        value = payload.get(key)
        if value is not None:
            text = str(value).strip().lower()
            if not re.fullmatch(r"[0-9a-f]{64}", text):
                raise ValueError(f"{key} must be a 64-character hex sha256")
            binding[key] = text

    refs = payload.get("evidence_refs")
    if refs is not None:
        if not isinstance(refs, list) or not all(
            isinstance(item, str) and item.strip() for item in refs
        ):
            raise ValueError("evidence_refs must be a list of non-empty strings")
        binding["evidence_refs"] = [item.strip() for item in refs]

    parent_run_id = payload.get("parent_run_id")
    if parent_run_id is not None:
        if not isinstance(parent_run_id, str) or not parent_run_id.strip():
            raise ValueError("parent_run_id must be a non-empty string")
        binding["parent_run_id"] = parent_run_id.strip()

    provenance = payload.get("provenance")
    if provenance is not None:
        if not isinstance(provenance, dict):
            raise ValueError("provenance must be an object")
        missing = [
            key
            for key in ("actor", "role", "parent_run_id")
            if not str(provenance.get(key) or "").strip()
        ]
        if missing:
            raise ValueError("provenance missing field(s): " + ", ".join(missing))
        binding["provenance"] = {
            "actor": str(provenance["actor"]).strip(),
            "role": str(provenance["role"]).strip(),
            "parent_run_id": str(provenance["parent_run_id"]).strip(),
        }
    return binding


def _normalize_review_payload(payload):
    """校验并归一化 review_completed 的七字段 payload，非法输入抛错。"""
    if not isinstance(payload, dict):
        raise TypeError("review payload must be a dict")
    missing = [key for key in REVIEW_PAYLOAD_KEYS if key not in payload]
    if missing:
        raise ValueError(
            "review payload missing field(s): " + ", ".join(missing)
        )

    reviewer_run_id = payload["reviewer_run_id"]
    if not isinstance(reviewer_run_id, str) or not reviewer_run_id.strip():
        raise ValueError("reviewer_run_id must be a non-empty string")
    task_id = payload["reviewed_task_id"]
    if not isinstance(task_id, str) or not task_id.strip():
        raise ValueError("reviewed_task_id must be a non-empty string")
    verdict = payload["verdict"]
    if not isinstance(verdict, str) or not verdict.strip():
        raise ValueError("verdict must be a non-empty string")
    verdict = verdict.strip()
    if verdict not in REVIEW_VERDICTS:
        raise ValueError(
            f"invalid verdict: {verdict!r} (expected one of "
            f"{', '.join(REVIEW_VERDICTS)})"
        )
    state = payload["review_state"]
    if state not in REVIEW_STATES:
        raise ValueError(f"invalid review_state: {state!r}")
    round_no = payload["round"]
    if isinstance(round_no, bool) or not isinstance(round_no, int) or round_no < 0:
        raise ValueError("round must be a non-negative integer")
    independence = payload["independence"]
    if not isinstance(independence, bool):
        raise ValueError("independence must be a boolean")
    paths = payload["reviewed_paths"]
    if not isinstance(paths, list) or not all(
        isinstance(item, str) and item.strip() for item in paths
    ):
        raise ValueError(
            "reviewed_paths must be a list of non-empty strings"
        )
    # 禁止自审：非独立 review 永远不能 passed（Rule 1）。
    if state == "passed" and not independence:
        raise ValueError(
            "passed requires independence=true (self-review cannot pass)"
        )
    normalized = {
        "reviewer_run_id": reviewer_run_id.strip(),
        "reviewed_task_id": task_id.strip(),
        "verdict": verdict,
        "review_state": state,
        "round": round_no,
        "independence": independence,
        "reviewed_paths": [item.strip() for item in paths],
    }
    normalized.update(_normalize_review_binding(payload))
    reopen_reason = payload.get("reopen_reason")
    if reopen_reason is not None:
        if not isinstance(reopen_reason, str) or not reopen_reason.strip():
            raise ValueError("reopen_reason must be a non-empty string")
        normalized["reopen_reason"] = reopen_reason.strip()
    return normalized


def _review_task_key(payload):
    if "reviewed_change_id" not in payload:
        return None
    return run_log.task_key(payload.get("reviewed_project_id"), payload["reviewed_change_id"],
                            payload.get("reviewed_task_id"))


def _review_key(payload):
    if not isinstance(payload, dict):
        return None
    scope = _review_task_key(payload)
    task = scope or payload.get("reviewed_task_id")
    commit = payload.get("reviewed_commit")
    if commit:
        return (task, commit, payload.get("round"))
    return (payload.get("reviewer_run_id"), task, payload.get("round"))


def review_binding_problems(payload):
    """列出 review_completed payload 的绑定字段缺口（§3.3）。"""
    if not isinstance(payload, dict):
        return ["payload 不是对象"]
    problems = []
    for key in ("reviewer_run_id", "reviewed_commit", "card_sha256", "spec_sha256"):
        if not str(payload.get(key) or "").strip():
            problems.append(f"缺 {key}")
    if not payload.get("evidence_refs"):
        problems.append("缺 evidence_refs")
    if not str(payload.get("parent_run_id") or "").strip():
        problems.append("缺 parent_run_id")
    provenance = payload.get("provenance")
    if not isinstance(provenance, dict) or not all(
        str(provenance.get(key) or "").strip()
        for key in ("actor", "role", "parent_run_id")
    ):
        problems.append("缺 provenance（actor/role/parent_run_id）")
    return problems


def adjudicate_review_verdict(
    payload,
    *,
    expected_reviewer=None,
    expected_task_key=None,
    parent_run_id=None,
    current_commit=None,
    card_sha256=None,
    spec_sha256=None,
    latest_round=None,
    blockers_closed=None,
):
    """Require a matching task scope before adjudicating the existing snapshot checks."""
    if not isinstance(payload, dict):
        return "invalid", ["payload 不是对象"]

    reasons = list(review_binding_problems(payload))
    scope = _review_task_key(payload)
    if scope is None:
        reasons.append("缺少可核验的评审任务范围（project/change/task）")
    elif expected_task_key is None:
        reasons.append("缺少当前待验收任务的范围")
    elif scope != expected_task_key:
        reasons.append("评审任务范围与当前待验收任务不一致")
    if payload.get("review_state") != "passed":
        reasons.append(f"review_state={payload.get('review_state')!r} 不是 passed")
    if expected_reviewer is not None and payload.get("reviewer_run_id") != expected_reviewer:
        reasons.append(
            f"reviewer_run_id={payload.get('reviewer_run_id')!r} 未匹配 expected reviewer {expected_reviewer!r}"
        )
    if parent_run_id is not None and payload.get("parent_run_id") != parent_run_id:
        reasons.append(
            f"parent_run_id={payload.get('parent_run_id')!r} 不是发起 review 的 workflow run {parent_run_id!r}"
        )

    stale = False
    if current_commit is not None and payload.get("reviewed_commit") != current_commit:
        reasons.append(
            f"reviewed_commit={payload.get('reviewed_commit')!r} 不是当前待验收 commit {current_commit!r}（stale）"
        )
        stale = True
    if latest_round is not None and payload.get("round") != latest_round:
        reasons.append(
            f"round={payload.get('round')!r} 不是该 commit 的最新 round {latest_round!r}（stale）"
        )
        stale = True
    if card_sha256 is not None and payload.get("card_sha256") != card_sha256:
        reasons.append("card_sha256 与当前卡不一致")
    if spec_sha256 is not None and payload.get("spec_sha256") != spec_sha256:
        reasons.append("spec_sha256 与当前 spec 不一致")
    if blockers_closed is False:
        reasons.append("仍有 blocker 未由后续 commit 关闭并独立复验")

    task = str(payload.get("reviewed_task_id") or "")
    round_text = str(payload.get("round"))
    prefix = f"review/{task}/{round_text}/"
    for ref in payload.get("evidence_refs") or []:
        text = str(ref).replace("\\", "/")
        if prefix not in text:
            reasons.append(f"evidence_refs 路径不在 {prefix} 下：{ref!r}")

    if reasons:
        return ("stale" if stale else "invalid"), reasons
    return "valid", []


def _bind_review_scope(path, events, run_id, raw, normalized):
    requested = {key: raw[key] for key in ("reviewed_project_id", "reviewed_change_id") if key in raw}
    start = run_log.scoped_run_start(events)
    started = start["payload"] if start else {}
    workspace = started.get("workspace_root")
    if not requested and not started.get("project_id") and not workspace:
        return
    if isinstance(workspace, str) and Path(workspace).is_absolute():
        rel = path.resolve().relative_to(Path(workspace).resolve())
        if start["run_id"] != run_id:
            raise ValueError("review event run_id conflicts with run_started")
        scope = run_log.run_task_key(rel, started, {**normalized, **requested})
        if scope:
            normalized["reviewed_project_id"], change, _ = scope
            normalized["reviewed_change_id"] = change or None
            return
    if requested:
        raise ValueError("reviewed project and change require a matching scoped run")


def append_review_completed(jsonl_path, run_id, payload, now=None):
    """向 run 日志追加 1 条 `review_completed`，重复调用不重复写。

    返回写入的 event dict；同任务范围、同提交、同轮次已存在时不再写入，返回 None。
    无提交的记录按 reviewer 与任务范围/轮次去重。结构非法抛 ValueError/TypeError，路径不可写抛 OSError
    —— 由调用方决定是否吞掉（CLI 只提示到 stderr、以退出码表达失败）。
    """
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("run_id must be a non-empty string")
    normalized = _normalize_review_payload(payload)
    path = Path(jsonl_path)
    # P102 P2：写入前读取必须 fail-loud——坏行/非对象/不可读均抛错并指出 file:line，
    # 不静默跳过、不落盘（文件字节保持不变）。
    events = run_log.read_events(path)
    _bind_review_scope(path, events, run_id, payload, normalized)
    key = _review_key(normalized)
    if any(event.get("type") == REVIEW_COMPLETED_EVENT and _review_key(event.get("payload")) == key
           for event in events):
        return None
    event = {
        "type": REVIEW_COMPLETED_EVENT,
        "ts": run_log._iso_now(now),
        "run_id": run_id,
        "certainty": "machine",
        "payload": normalized,
    }
    line = json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())
    return event


def review_target(run_path=None):
    """解析 review_completed 的写入目标 → (Path, run_id) 或 None（无 env）。

    与 `check.py` 的 `check_run_target()` 同构：AIC_RUN_JSONL 决定路径、
    AIC_RUN_ID 决定 reviewer run；两者都没有时返回 None（零写入）。
    caller 未给 run_id 时可用 run_started 事件补齐（CLI 里做）。
    """
    raw_path = run_path or os.environ.get("AIC_RUN_JSONL")
    if not raw_path:
        return None
    return Path(raw_path).expanduser(), os.environ.get("AIC_RUN_ID")


def _review_completed(args):
    """把一次 review 的结论写成 `review_completed` 事件（env-gated）。"""
    target = review_target(args.run)
    if target is None:
        print(
            "INFO: review_completed 未记录：不在 run 内"
            "（AIC_RUN_JSONL / AIC_RUN_ID 未设置）",
            file=sys.stderr,
        )
        return 0
    path, run_id = target
    if not run_id:
        try:
            context, _task = _gate_run_context(path)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(
                f"ERROR: cannot resolve reviewer run id: {exc}",
                file=sys.stderr,
            )
            return 2
        run_id = context.run_id

    payload = {
        "reviewer_run_id": args.reviewer_run_id or run_id,
        "reviewed_task_id": args.reviewed_task_id,
        "verdict": args.verdict,
        "review_state": args.review_state,
        "round": args.round,
        "independence": bool(args.independence and not args.self_review),
        "reviewed_paths": list(args.reviewed_path or []),
    }
    if args.reviewed_project_id is not None:
        payload["reviewed_project_id"] = args.reviewed_project_id
    if args.reviewed_change_id is not None:
        payload["reviewed_change_id"] = args.reviewed_change_id
    if args.reviewed_commit:
        payload["reviewed_commit"] = args.reviewed_commit
    if args.card_sha256:
        payload["card_sha256"] = args.card_sha256
    if args.spec_sha256:
        payload["spec_sha256"] = args.spec_sha256
    if args.evidence_ref:
        payload["evidence_refs"] = list(args.evidence_ref)
    if args.parent_run_id:
        payload["parent_run_id"] = args.parent_run_id
        payload["provenance"] = {
            "actor": args.provenance_actor or "reviewer",
            "role": args.provenance_role or "reviewer",
            "parent_run_id": args.parent_run_id,
        }
    if args.reopen_reason:
        payload["reopen_reason"] = args.reopen_reason
    try:
        event = append_review_completed(path.resolve(), run_id, payload)
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: review_completed not recorded: {exc}", file=sys.stderr)
        return 2

    if event is None:
        print(
            f"OK: review_completed 已存在，不重复写 "
            f"(task={payload['reviewed_task_id']} round={payload['round']})",
        )
        return 0

    action = (next_action(payload["review_state"], payload["round"])
              if _review_task_key(event["payload"]) else "unverifiable")
    print(
        f"OK: review_completed 记录 run={run_id} "
        f"task={payload['reviewed_task_id']} "
        f"state={payload['review_state']} round={payload['round']} "
        f"independence={str(payload['independence']).lower()} next={action}"
    )
    return 0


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
    trailer.add_argument(
        "--in-place",
        nargs="?",
        const="",
        default=None,
        metavar="MSGFILE",
        help=(
            "Write the trailer into the commit message file "
            "(default: COMMIT_EDITMSG via git --git-path)."
        ),
    )
    trailer.add_argument(
        "--repo",
        default=None,
        help="Git repository for --in-place (default: current directory).",
    )
    trailer.add_argument(
        "--print",
        dest="print_line",
        action="store_true",
        help="Also print the trailer line when --in-place is used.",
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

    review = subparsers.add_parser(
        "review-completed",
        help="Append a review_completed event (independent-review evidence).",
    )
    review.add_argument(
        "--run",
        default=None,
        help="Run JSONL path (default: $AIC_RUN_JSONL).",
    )
    review.add_argument(
        "--reviewed-task-id",
        required=True,
        help="Task id under review.",
    )
    review.add_argument("--reviewed-project-id", help="Workspace project that owns the reviewed task.")
    review.add_argument("--reviewed-change-id", help="Change that owns the reviewed task.")
    review.add_argument(
        "--verdict",
        required=True,
        help="Review verdict text: pass | changes_required | reject.",
    )
    review.add_argument(
        "--review-state",
        required=True,
        choices=REVIEW_STATES,
        help="State machine value (only passed advances).",
    )
    review.add_argument(
        "--round",
        type=int,
        default=0,
        help="Revision round: 0 = first review, 1-2 = re-review (max 2).",
    )
    review.add_argument(
        "--independence",
        action="store_true",
        help="Reviewer ran in a separate session/subagent (required for passed).",
    )
    review.add_argument(
        "--self-review",
        action="store_true",
        help="Explicitly mark a non-independent review (can never be passed).",
    )
    review.add_argument(
        "--reviewer-run-id",
        default=None,
        help="Reviewer run id (default: $AIC_RUN_ID).",
    )
    review.add_argument(
        "--reviewed-path",
        action="append",
        default=None,
        help="Reviewed repo-relative path; repeatable.",
    )
    review.add_argument(
        "--reviewed-commit",
        default=None,
        help="Reviewed commit sha (snapshot binding, §3.3).",
    )
    review.add_argument(
        "--card-sha256",
        default=None,
        help="sha256 of the task card at review time (snapshot binding).",
    )
    review.add_argument(
        "--spec-sha256",
        default=None,
        help="sha256 of the spec at review time (snapshot binding).",
    )
    review.add_argument(
        "--evidence-ref",
        action="append",
        default=None,
        help="review/<task>/<round>/ evidence path; repeatable.",
    )
    review.add_argument(
        "--parent-run-id",
        default=None,
        help="workflow run that launched this review (also payload.provenance).",
    )
    review.add_argument(
        "--provenance-actor",
        default=None,
        help="provenance.actor (default: reviewer).",
    )
    review.add_argument(
        "--provenance-role",
        default=None,
        help="provenance.role (default: reviewer).",
    )
    review.add_argument(
        "--reopen-reason",
        default=None,
        help="optional: why the task is reopened for a fix (needs_revision).",
    )
    review.set_defaults(func=_review_completed)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
