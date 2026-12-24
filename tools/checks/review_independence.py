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
     同一 `(project_id, change_id, task_id)` 且 `role == "executor"` 的 run 才算实现者；`verifier`/无 provenance/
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
  6. 判定字段不得兜底转正（P102 P2 / G1）：`review_state` 缺失或非法（不在
     `REVIEW_STATES`）判「不可判定」，不得按 verdict 语义映射为 passed/needs_revision；
     已归属 scope 的最新 review 不可判定 → 该 scope 阻断（ERROR），不自动回退旧合法
     状态；无归属（unbound）历史记录只做字段诊断（WARN），不影响门禁水位。
     同一 `(task_scope, reviewer_run_id, round)` 去重。
  7. 坏行/坏 JSON/坏文件计入 INFO；无 `runs/` → 整腿 SKIP。

只读：不写 run、不改卡；状态词表与字段名复用
`tools/run-log.py`（`REVIEW_STATES`），不另立第二套。
"""

from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

from cli.services import run_log as run_evidence

from .base import ROOT

# 与 tools/run-log.py 对齐的字段名/状态（不建第二套 schema）。
EVENT_TYPE = "review_completed"
DONE_STATES = ("done", "completed")
ADOPTION_GATE_ENV = "AIC_REVIEW_INDEPENDENCE_GATE"

_STATUS_LINE = re.compile(
    r"(?im)^\s*[-*]?\s*\*\*\s*status\s*\*\*\s*[:：]\s*(?P<value>[^\n]+?)\s*$"
)
_STATUS_KEY = re.compile(r"(?im)^\s*status\s*[:：]\s*(?P<value>[^\n]+?)\s*$")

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


def _card_status(text):
    """从卡 md 文本里取 Status 值（小写）；没有则 None。"""
    for pattern in (_STATUS_LINE, _STATUS_KEY):
        match = pattern.search(text)
        if match:
            value = _norm(_clean_line_value(match.group("value")))
            if value:
                return value
    return None


def _scan_cards(workspace):
    cards = {}
    for directory in run_evidence.TASK_CARD_DIRS:
        for path in sorted(workspace.glob(f"{directory}/*.md")):
            rel = path.relative_to(workspace)
            task = run_evidence.card_task_key(rel)
            if task is None:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            cards[task] = (rel, _card_status(text))
    return cards


def _task_key(rel, start, review=None):
    try:
        return run_evidence.run_task_key(rel, start["payload"], review)
    except ValueError:
        return None


def _implementer_runs(starts):
    mapping = {}
    for rel, start in starts.items():
        provenance = start["payload"].get("provenance")
        if not isinstance(provenance, dict) or _norm(provenance.get("role")) != "executor":
            continue
        task = _task_key(rel, start)
        if task:
            mapping.setdefault(task, set()).add(_norm(start["run_id"]))
    return mapping


def _review_state(payload, run_log):
    """解析 review_state：缺失/非法判 indeterminate（不可判定/阻断），不得按 verdict 兜底。"""
    states = getattr(run_log, "REVIEW_STATES", ())
    raw = payload.get("review_state")
    state = _norm(raw)
    if state in states:
        return state, None
    if state:
        note = (
            f"review_state 非法值 {raw!r}（不在 REVIEW_STATES；"
            f"不可判定/阻断，不得按 verdict 兜底）"
        )
    else:
        note = "缺 review_state（不可判定/阻断，不得按 verdict 兜底）"
    return "indeterminate", note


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
    runs = sorted(path for pattern in run_evidence.RUN_GLOBS for path in workspace.glob(pattern)
                  if path.is_file())
    if not runs:
        c.skip("review_independence", f"no runs/*.jsonl under {workspace}")
        return

    run_log = _load_run_log()
    gate_on = _norm(os.environ.get(ADOPTION_GATE_ENV)) in ("1", "true", "yes", "on")

    events_by_file = []
    starts = {}
    bad_lines = 0
    for path in runs:
        rel = str(path.relative_to(workspace))
        events, bad = run_evidence.read_indexed_events(path)
        bad_lines += bad
        events_by_file.append((rel, events))
        start = run_evidence.scoped_run_start(event for _, event in events)
        if start is not None:
            starts[rel] = start

    implementers = _implementer_runs(starts)
    entries = {}
    review_total = unbound = 0
    latest = {}
    for rel, events in events_by_file:
        start = starts.get(rel)
        for lineno, event in events:
            if event.get("type") != EVENT_TYPE:
                continue
            review_total += 1
            loc = f"{rel}:{lineno}"
            payload = event.get("payload")
            if not isinstance(payload, dict):
                unbound += 1
                entries[rel, lineno] = {
                    "loc": loc, "count": 1, "rank": (rel, lineno),
                    "issues": ["payload 不是对象（schema 与 tools/run-log.py 不一致）"],
                }
                continue

            task = _norm(payload.get("reviewed_task_id"))
            scope = None
            if (start and event.get("run_id") == start["run_id"]
                    and event.get("certainty") == "machine"):
                scope = _task_key(rel, start, payload)
            if scope is None:
                unbound += 1
            reviewer = _norm(payload.get("reviewer_run_id"))
            round_no = _round_of(payload)
            state, state_note = _review_state(payload, run_log)
            verdict = _norm(payload.get("verdict"))
            independence = payload.get("independence")

            issues = []
            if not reviewer:
                issues.append("缺 reviewer_run_id（无法证明 review 来自独立会话）")
            if reviewer and scope and reviewer in implementers.get(scope, set()):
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
                key = (scope, reviewer, round_no) if scope else (rel, lineno)
                entry = entries.setdefault(
                    key, {"loc": loc, "count": 0, "issues": [], "rank": (rel, lineno)}
                )
                entry["count"] += 1
                for issue in issues:
                    if issue not in entry["issues"]:
                        entry["issues"].append(issue)

            if scope:
                rank = _review_rank(event, lineno, rel)
                if scope not in latest or rank >= latest[scope][0]:
                    latest[scope] = (rank, state, loc)

    cards = _scan_cards(workspace)
    gate_errors = 0
    for scope, (_rank, state, loc) in sorted(latest.items()):
        if state == "indeterminate":
            c.error(
                f"review 状态不可判定：任务 {scope[2]} 最新 review_completed 的 "
                f"review_state 缺失或非法（最后一条 review 见 {loc}）—— "
                f"不得由 verdict 兜底转正；该 scope 阻断"
            )
            gate_errors += 1
            continue
        if state not in ("needs_revision", "rejected"):
            continue
        card = cards.get(scope)
        if card is None:
            continue
        card_rel, card_status = card
        if card_status in DONE_STATES:
            c.error(
                f"review 状态门禁被绕过：任务 {scope[2]} 最新 review_state={state}"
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
        f" flagged={len(entries)} gate_errors={gate_errors} bad_lines={bad_lines} unbound={unbound}"
        + (" [adoption_gate=on]" if gate_on else "")
    )
    c.infos = getattr(c, "infos", [])
    c.infos.append(info)
    print(f"  [INFO] {info}")
