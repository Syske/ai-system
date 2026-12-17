"""第 48 项：review 独立性（review_independence，report-only 基线）。

背景：`tools/run-log.py review-completed` 把一次 review 的结论写成可机读的
`review_completed` 证据事件（schema 见 `tools/run-log.py` 的
`REVIEW_COMPLETED_EVENT` / `REVIEW_PAYLOAD_KEYS`）。但事件本身可以被写得很"绿"：
reviewer 为空、reviewer 就是实现者自己的 run、verdict=pass 却没有被审对象——
自审（self-review）就此冒充独立 review。本检查只读 run 历史，机械识别这三类伪独立，
并把「review 状态门禁被绕过」升格为 ERROR。

判定口径（report-only：不阻断构建，但状态门禁按 error 计）：
  1. 缺 `reviewer_run_id`（缺失或空白）→ WARN（含 `run 文件:行`）。
  2. reviewer == implementer：`reviewer_run_id` 与「实现该任务的 run」相同，或
     `independence=false` 却 `review_state=passed` → WARN（自审冒充独立）。
     实现者口径取 `run_started.payload.provenance.role`（run-log 机器注入的 provenance）：
     同一 `task_id` 且 `role == "executor"` 的 run 才算实现者；`verifier`/无 provenance/
     未知角色一律不算（report-only 期宁可漏报也不误报独立评审者）。
  3. `verdict=pass`（大小写不敏感）却无 `reviewed_task_id` → WARN。
  4. **状态门禁（硬）**：某任务最新 `review_state ∈ {needs_revision, rejected}`，而对应
     卡状态为 `done`/`completed` → ERROR（点名任务、卡、最后一条 review 的 `文件:行`）；
     最新 `passed` → 0 条。
  5. 有 run 文件但**没有任何** `review_completed` 事件 → 1 条 WARN（adoption 期不阻断；
     `AIC_REVIEW_INDEPENDENCE_GATE=1` 时升级为 ERROR，与 `context_stack` 的
     `AI_CONTEXT_STACK_GATE` 同款约定）。「有 run」指**可归属到任务**的 run
     （`run_started.payload.task_id` 非空）：一条任务都不挂的 run 历史没有 review 可核对，
     只留 INFO，不告警（否则 adoption 期会凭空多一条噪音）。
  6. `review_state` 缺失或非法（不在 `REVIEW_STATES`）时按 verdict 映射
     （pass→passed，其余→needs_revision）并在 WARN 中区分「缺」与「非法值」；
     同一 `(reviewed_task_id, reviewer_run_id, round)` 去重，只报首次位置与重复数。
  7. 坏行/坏 JSON/坏文件逐条吞掉计入 INFO，绝不抛异常；无 `runs/` → 整腿 SKIP。

只读：不写 run、不改卡、不改 schema、不新建清单；状态词表与字段名复用
`tools/run-log.py`（`REVIEW_STATES`），不另立第二套。
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
from pathlib import Path

from .base import ROOT

# 与 tools/run-log.py 对齐的字段名/状态（不建第二套 schema）。
EVENT_TYPE = "review_completed"
DONE_STATES = ("done", "completed")
ADOPTION_GATE_ENV = "AIC_REVIEW_INDEPENDENCE_GATE"
RUN_GLOBS = ("runs/*.jsonl", "workspaces/*/runs/*.jsonl")

_STATUS_LINE = re.compile(
    r"(?im)^\s*[-*]?\s*\*\*\s*status\s*\*\*\s*[:：]\s*(?P<value>[^\n]+?)\s*$"
)
_STATUS_KEY = re.compile(r"(?im)^\s*status\s*[:：]\s*(?P<value>[^\n]+?)\s*$")
_FM_ID = re.compile(r"(?im)^\s*(?:id|task_id)\s*[:：]\s*(?P<value>[^\n]+?)\s*$")

_RUN_LOG = None


def _load_run_log():
    """按文件路径加载 tools/run-log.py（文件名含连字符，无法直接 import）。"""
    global _RUN_LOG
    if _RUN_LOG is None:
        path = Path(ROOT) / "tools" / "run-log.py"
        spec = importlib.util.spec_from_file_location("_run_log_review", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _RUN_LOG = module
    return _RUN_LOG


def _norm(value):
    """规范化名字/任务号：去空白、去包裹的引号/反引号/星号、小写。"""
    if value is None:
        return ""
    text = str(value).strip().strip("`*\"'")
    return text.strip().lower()


def _clean_line_value(value):
    """去掉行值上的 markdown 装饰（`**Status**: done` → done）。"""
    text = str(value).strip()
    text = text.strip("`*_\"'")
    return text.strip()


def _read_events(path):
    """读一个 run jsonl → ([(lineno, event)], bad_lines)。永不抛异常。"""
    events = []
    bad = 0
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for lineno, line in enumerate(handle, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except (json.JSONDecodeError, ValueError):
                    bad += 1
                    continue
                if not isinstance(event, dict):
                    bad += 1
                    continue
                events.append((lineno, event))
    except OSError:
        return [], 1
    return events, bad


def _collect_runs(workspace):
    """收集所有 run 文件 → [(rel, path)]（workspace 相对路径，按路径排序）。"""
    # 只认 run-log 的规范落点（`cli/services/run_log.py:_run_paths`）：项目 run 在
    # `workspaces/<project>/runs/`，无项目 run 在工作区根 `runs/`。不用 `**` —— 否则
    # `temp/`、`projects/` 里的测试夹具会被当成历史证据。
    runs = {}
    for pattern in RUN_GLOBS:
        for path in workspace.glob(pattern):
            if path.is_file():
                runs[path] = None
    return [(str(path.relative_to(workspace)), path) for path in sorted(runs)]


def _card_status(text):
    """从卡 md 文本里取 Status 值（小写）；没有则 None。"""
    for pattern in (_STATUS_LINE, _STATUS_KEY):
        match = pattern.search(text)
        if match:
            value = _norm(_clean_line_value(match.group("value")))
            if value:
                return value
    return None


def _card_id(text, stem):
    """卡 id：frontmatter/正文 `id:` 或 `task_id:` 优先，否则文件名 stem。"""
    match = _FM_ID.search(text)
    if match:
        value = _norm(_clean_line_value(match.group("value")))
        if value:
            return value
    return _norm(stem)


def _scan_cards(workspace):
    """扫卡 → {normalized_id: (rel, status)}；坏文件跳过不崩。"""
    cards = {}
    for pattern in ("workspaces/*/openspec/changes/*/tasks/cards/*.md",
                    "openspec/changes/*/tasks/cards/*.md"):
        for path in sorted(workspace.glob(pattern)):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            rel = str(path.relative_to(workspace))
            card_id = _card_id(text, path.stem)
            cards.setdefault(card_id, (rel, _card_status(text)))
            cards.setdefault(_norm(path.stem), (rel, _card_status(text)))
    return cards


def _implementer_runs(events_by_file):
    """task → 实现该任务的 run_id 集合。

    只认 `run_started.payload.provenance.role == "executor"` 的 run：provenance 由
    `cli/services/run_log.py` 机器注入（`:216`），agent 自述覆盖不了。`verifier`
    （评审者）/ 无 provenance（老事件、夹具）/ 未知角色都不算实现者。
    """
    mapping = {}
    for _rel, events in events_by_file:
        for _lineno, event in events:
            if event.get("type") != "run_started":
                continue
            payload = event.get("payload")
            if not isinstance(payload, dict):
                continue
            provenance = payload.get("provenance")
            role = ""
            if isinstance(provenance, dict):
                role = _norm(provenance.get("role"))
            if role != "executor":
                continue
            task = _norm(payload.get("task_id"))
            run_id = _norm(event.get("run_id"))
            if task and run_id:
                mapping.setdefault(task, set()).add(run_id)
    return mapping


def _mapped_state(payload, run_log):
    """review_state 缺失或非法时按 verdict 映射（pass→passed，其余→needs_revision）。"""
    states = getattr(run_log, "REVIEW_STATES", ())
    raw = payload.get("review_state")
    state = _norm(raw)
    if state in states:
        return state, None
    verdict = _norm(payload.get("verdict"))
    mapped = "passed" if verdict == "pass" else "needs_revision"
    if state:
        note = (
            f"review_state 非法值 {raw!r}（不在 REVIEW_STATES；按 "
            f"verdict={payload.get('verdict')!r} 映射为 {mapped}）"
        )
    else:
        note = (
            f"缺 review_state（按 verdict={payload.get('verdict')!r} 映射为 {mapped}）"
        )
    return mapped, note


def _round_of(payload):
    try:
        return int(payload.get("round", 0))
    except (TypeError, ValueError):
        return 0


def _attributable_runs(events_by_file):
    """历史里声明了 task_id 的 run 数（用于 INFO 说明「无从核对」）。"""
    count = 0
    for _rel, events in events_by_file:
        for _lineno, event in events:
            if event.get("type") != "run_started":
                continue
            payload = event.get("payload")
            if isinstance(payload, dict) and _norm(payload.get("task_id")):
                count += 1
                break
    return count


def _review_rank(event, lineno, rel):
    ts = event.get("ts") if isinstance(event.get("ts"), str) else ""
    return (ts, _round_of(event.get("payload") or {}), rel, lineno)


def check_review_independence(c, root=None):
    """review 独立性检查（repo scope，change 档 report-only 基线）。"""
    workspace = Path(root or ROOT).parent
    runs = _collect_runs(workspace)
    if not runs:
        c.skip("review_independence", f"no runs/*.jsonl under {workspace}")
        return

    run_log = _load_run_log()
    gate_on = _norm(os.environ.get(ADOPTION_GATE_ENV)) in ("1", "true", "yes", "on")

    events_by_file = []
    bad_lines = 0
    for rel, path in runs:
        events, bad = _read_events(path)
        bad_lines += bad
        events_by_file.append((rel, events))

    implementers = _implementer_runs(events_by_file)

    # 每条 review_completed → 问题清单，按 (task, reviewer, round) 去重。
    entries = {}
    review_total = 0
    latest = {}
    for rel, events in events_by_file:
        for lineno, event in events:
            if event.get("type") != EVENT_TYPE:
                continue
            review_total += 1
            loc = f"{rel}:{lineno}"
            payload = event.get("payload")
            if not isinstance(payload, dict):
                key = ("", "", 0)
                entry = entries.setdefault(
                    key, {"loc": loc, "count": 0, "issues": [], "rank": ("", 0, rel, lineno)}
                )
                entry["count"] += 1
                entry["issues"].append("payload 不是对象（schema 与 tools/run-log.py 不一致）")
                continue

            task = _norm(payload.get("reviewed_task_id"))
            reviewer = _norm(payload.get("reviewer_run_id"))
            round_no = _round_of(payload)
            state, state_note = _mapped_state(payload, run_log)
            verdict = _norm(payload.get("verdict"))
            independence = payload.get("independence")

            issues = []
            if not reviewer:
                issues.append("缺 reviewer_run_id（无法证明 review 来自独立会话）")
            if reviewer and task and reviewer in implementers.get(task, set()):
                issues.append(
                    f"reviewer_run_id={reviewer} 就是实现该任务（{task}）的 run（自审冒充独立 review）"
                )
            if independence is False and state == "passed":
                issues.append("independence=false 却 review_state=passed（自审不得 passed）")
            if state_note:
                issues.append(state_note)
            if verdict == "pass" and not task:
                issues.append("verdict=pass 但没有 reviewed_task_id（无被审对象）")

            if issues:
                key = (task, reviewer, round_no)
                entry = entries.setdefault(
                    key, {"loc": loc, "count": 0, "issues": [], "rank": ("", 0, rel, lineno)}
                )
                entry["count"] += 1
                for issue in issues:
                    if issue not in entry["issues"]:
                        entry["issues"].append(issue)

            if task:
                rank = _review_rank(event, lineno, rel)
                if task not in latest or rank >= latest[task][0]:
                    latest[task] = (rank, state, loc)

    cards = _scan_cards(workspace)
    gate_errors = 0
    for task, (_rank, state, loc) in sorted(latest.items()):
        if state not in ("needs_revision", "rejected"):
            continue
        card = cards.get(task)
        if card is None:
            continue
        card_rel, card_status = card
        if card_status in DONE_STATES:
            c.error(
                f"review 状态门禁被绕过：任务 {task} 最新 review_state={state}"
                f"（最后一条 review 见 {loc}），但卡 {card_rel} 状态为 {card_status}"
                f" —— needs_revision/rejected 不得标记完成"
            )
            gate_errors += 1

    for _key, entry in sorted(entries.items(), key=lambda item: item[1]["rank"]):
        suffix = f"（共 {entry['count']} 处）" if entry["count"] > 1 else ""
        c.warn(
            f"{entry['loc']}{suffix}: review_completed 非独立/不完整 —— "
            + "；".join(entry["issues"])
        )

    attribution = _attributable_runs(events_by_file)
    if review_total == 0 and attribution == 0:
        print(
            "  [INFO] review_independence: "
            f"{len(runs)} 个 run 文件都未声明 task_id —— 没有 review 可核对，不告警"
        )
    elif review_total == 0:
        message = (
            f"有 {attribution} 个可归属任务的 run 但没有任何 review_completed 事件"
            f"（review 独立性无法机检；adoption 期仅告警，"
            f"{ADOPTION_GATE_ENV}=1 升级为 error）"
        )
        if gate_on:
            c.error(message)
        else:
            c.warn(message)

    info = (
        f"review_independence: runs={len(runs)} review_events={review_total}"
        f" flagged={len(entries)} gate_errors={gate_errors} bad_lines={bad_lines}"
        + (" [adoption_gate=on]" if gate_on else "")
    )
    c.infos = getattr(c, "infos", [])
    c.infos.append(info)
    print(f"  [INFO] {info}")