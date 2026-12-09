"""AIC Contract Evaluator — develop Phase completion judgment (P79 + MVP-0 / A2).

Evaluates one Phase's `pass_criterion` and emits a three-state verdict with a
durable audit record.

    python3 tools/contract-eval.py --project P --change C --task T
    python3 tools/contract-eval.py --project P --change C --task T --phase 3 --src <worktree>/src
    python3 tools/contract-eval.py --help

Verdicts: completed (exit 0) / not-satisfied / undetermined (exit 1).

Three properties are load-bearing and each has a test that would fail if it
broke:

- **Persistence is a precondition for the verdict.** A verdict that cannot be
  recorded was never issued. Writing a record and reporting the verdict are one
  operation, not two; if the write fails the result is `undetermined` with
  `record-unwritable` appended to the original evidence.
- **Evidence is ordered and the LAST entry is decisive.** Every judgment here
  emits exactly ONE entry (a conjunction reports only its failing leg), so
  `evidence[-1].type` is both the decisive and the only fact a consumer needs.
  The two-entry form exists only for a failed record write, where dropping the
  original finding would lose why the criterion came out as it did.
- **The criterion is read from the Workflow Contract, never supplied by the
  caller.** The caller supplies *inputs* (project / change / task / src), never
  the criterion. A caller that passed the criterion in could hand over an
  easier one, which would void the Phase Contract entirely. A text mismatch is
  `criterion-invalid`, never a fallback to some other check.

## Criterion shapes (MVP-0 / A2 — V1 knew exactly one)

P79 V1 implemented **one** criterion (Completion Report exists) and disclosed
that criteria for other Phases were out of scope. MVP-0 extends the *recognised
criterion set* to the three shapes the develop Phase Contract actually needs:

| Shape | What it answers | Evidence of failure |
|---|---|---|
| `artifact-exists` | a declared artifact exists and holds non-whitespace content | `<kind>-missing` / `artifact-empty` / `artifact-unreadable` |
| `artifact-contains` | an `artifact_contains: <path> :: <heading>` declaration is non-empty and carries the required heading | `artifact-missing` / `artifact-empty` / `artifact-missing-section` / `artifact-unreadable` |
| `card-complete` | the Task Card has no unchecked Code Work item | `card-incomplete` / `card-undetermined` |
| `gate-set-clean` | the Registry gate set passes for the task's source roots | `gate-blocked` / `gate-not-executed` |
| `completion-evidence` | **conjunction** of the three above — the task-completion question | the failing leg's evidence |
| `unverifiable-cmd` | a `cmd:` criterion that cannot be evaluated statically | `criterion-unverifiable` (verdict `undetermined`, never `criterion-invalid`) |

What did NOT change (P79 frozen surface, zero modification): the Result /
Execution / Runner / Template-Interpreter contracts, the three-state verdict,
the audit JSONL record, and the criterion SSOT (frontmatter, never the caller).
The recognised set stays a **closed set of verbatim texts** — the V1 pattern
(`KNOWN_CRITERION` + verbatim comparison + "mismatch is criterion-invalid, never
a fallback") is preserved; only its cardinality grew from 1 to 4 entries.

`artifact_contains: <path> :: <heading>` declarations are also recognised
syntactically (t46): the path placeholders are substituted from the caller's
project/change/task inputs, and the artifact must be non-empty and carry the
heading. Old `artifact_exists:` declarations keep their meaning, now strictly
non-empty. Both forms distinguish empty (`artifact-empty`) from absent
(`artifact-missing*`) and return `undetermined` on an unreadable artifact.

`cmd:` criteria (P0-1/P0-2 declarations such as develop Phase 3's
`gate-set-clean ∧ skill-run-recorded(implement)` conjunction) are recognised
**syntactically** by their `cmd:` prefix, not added to the verbatim map: the
command is opaque to this evaluator, so it must not be judged `criterion-invalid`.
Instead it resolves to the `unverifiable-cmd` shape and returns `undetermined`
with the dedicated `criterion-unverifiable` evidence type. That third state is
the honest answer ("a human/runner must execute it"), not a false pass and not
a false rejection. The closed verbatim map is unchanged for the statically
evaluable shapes.

`completion-evidence` deliberately re-runs the gate set rather than reading a
previous `gate-set-clean` verdict: AIC cannot yet read prior verdicts (that is
MVP-0 step C), and a completion claim must not rest on an unreadable prior run.

## Src input (fail-closed, never widened)

`gate-set-clean` and `completion-evidence` need `inputs.src`. It is resolved by
the Context layer and passed in via `--src` (repeatable) — exactly as
`runtime-develop.md` Stage 6 requires. When it is absent or unresolvable the
verdict is `undetermined` with `source-scope-unresolved`; the evaluator never
falls back to the worktree root (a wider scope still passes the gates — the
failure mode is a silent false pass).

The Phase frontmatter is parsed by `checks/phase_contract.py` rather than a
second reader, so "what Phase 4 is" has exactly one definition.
"""

import argparse
import hashlib
import json
import os
import platform
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
sys.path.insert(0, str(TOOLS_DIR))

from checks.phase_contract import _frontmatter, _parse_phases  # noqa: E402

DEFAULT_WORKFLOW = "develop"
DEFAULT_PHASE = "4"
RECORD_NAME = "contract-eval.jsonl"

# ── 已识别的判据（闭合集合，逐字匹配；见模块 docstring） ────────
# 下列文本必须与 workflows/<workflow>.md 的 `pass_criterion` 逐字节相同。
# 任何不匹配都是 `criterion-invalid`，绝不回退到其他检查。
REPORT_CRITERION = (
    "Completion Report for <task> exists "
    "(workspaces/<project>/openspec/changes/<change>/completion-reports/"
    "<task>-completion-report.md)"
)
PLAN_CRITERION = (
    "Plan for <task> exists "
    "(workspaces/<project>/openspec/changes/<change>/tasks/plans/"
    "<task>-plan.md)"
)
GATE_CRITERION = (
    "develop gate set passes for the task's source roots "
    "(config/main-chain-capabilities.yaml -> gates.develop)"
)
# Phase 4 = 「任务是否完成」这个问题本身。它刻意是合取：只有一份 Completion
# Report 正是 ISSUE-20261030-01 证明的可伪造形态 —— 什么都没发生也能宣称完成。
COMPLETION_CRITERION = (
    "Completion evidence for <task> is complete: "
    "Completion Report exists "
    "(workspaces/<project>/openspec/changes/<change>/completion-reports/"
    "<task>-completion-report.md) "
    "AND Task Card has no unchecked Code Work item "
    "(workspaces/<project>/openspec/changes/<change>/tasks/cards/<task>.md) "
    "AND develop gate set passes for the task's source roots "
    "(config/main-chain-capabilities.yaml -> gates.develop)"
)

# 判据文本 -> (形态, 产物种类)。种类是**注册判据自身的一部分**，不从 Phase 号
# 推导 —— 「Phase 4 是什么」只有一处定义，且定义在前联里。
_CRITERIA = {
    REPORT_CRITERION: ("artifact-exists", "report"),
    PLAN_CRITERION: ("artifact-exists", "plan"),
    GATE_CRITERION: ("gate-set-clean", None),
    COMPLETION_CRITERION: ("completion-evidence", None),
}

# `cmd:` 判据由执行方（runner / 人）跑，静态评估器无法求值；这里只按前缀
# 识别形态，绝不把它误判为 criterion-invalid（见模块 docstring）。
CMD_PREFIX = "cmd:"
ARTIFACT_EXISTS_PREFIX = "artifact_exists:"
ARTIFACT_CONTAINS_PREFIX = "artifact_contains:"


def _criterion_spec(text):
    """判据文本 → (形态, 种类)；未识别返回 None。"""
    spec = _CRITERIA.get(text)
    if spec is not None:
        return spec
    if text.startswith(CMD_PREFIX):
        # kind 存放原始命令文本，供 evidence 原样带出，便于人工复跑。
        return ("unverifiable-cmd", text)
    if text.startswith(ARTIFACT_CONTAINS_PREFIX):
        body = text[len(ARTIFACT_CONTAINS_PREFIX):].strip()
        path, sep, heading = body.partition(" :: ")
        path = path.strip()
        heading = heading.strip()
        if sep and path and heading:
            return ("artifact-contains", {"path": path, "heading": heading})
        return None
    if text.startswith(ARTIFACT_EXISTS_PREFIX):
        path = text[len(ARTIFACT_EXISTS_PREFIX):].strip()
        if path:
            return ("artifact-exists", {"path": path})
    return None

GATE_SET = "develop"

# 闭合集合。消费方可按这些类型聚合；本元组之外的类型永不作为 evidence 产出。
EVIDENCE_TYPES = (
    "criterion-missing",
    "criterion-invalid",
    "criterion-unverifiable",
    "input-missing",
    "task-card-missing",
    "report-missing",
    "report-found",
    "plan-missing",
    "plan-found",
    "artifact-found",
    "artifact-empty",
    "artifact-unreadable",
    "artifact-missing",
    "artifact-missing-section",
    "artifact-section-found",
    "card-incomplete",
    "card-undetermined",
    "gate-blocked",
    "gate-not-executed",
    "gate-passed",
    "source-scope-unresolved",
    "completion-evidence-found",
    "record-unwritable",
    "evaluator-error",
)

UNSAFE = ("/", "\\", "..")

# 路径一律相对 workspace 根记录：绝对路径会写入机器本地前缀，而本仓禁止把
# 机器本地路径当作唯一断言依据。
REL_PREFIX = "workspaces"


def _ev(kind, **fields):
    if kind not in EVIDENCE_TYPES:
        raise ValueError(f"undeclared evidence type: {kind}")
    out = {"type": kind}
    out.update({k: v for k, v in fields.items() if v is not None})
    return out


def _result(verdict, evidence, **meta):
    if not evidence:
        raise ValueError("a result must carry at least one evidence entry")
    res = {"verdict": verdict, "evidence": evidence}
    res.update({k: v for k, v in meta.items() if v is not None})
    return res


def _bad_input(field, value=None):
    return _result(
        "undetermined", [_ev("input-missing", field=field, value=value)]
    )


def resolve_inputs(workspace, project, change, task):
    """Validate the Input Contract.

    No derivation: project/change/task are explicit or the verdict is
    undetermined. Values are also passed through unnormalised — trimming a
    trailing space here would make "caller typo" and "artifact absent" produce
    the same verdict, which loses the diagnosis.
    """

    for field, value in (("project", project), ("change", change), ("task", task)):
        if not value or not value.strip():
            return None, _bad_input(field)
        if any(part in value for part in UNSAFE) or value.strip() != value:
            return None, _bad_input(field, value)

    ws = Path(workspace)
    if not ws.is_dir():
        return None, _result(
            "undetermined", [_ev("input-missing", field="workspace", value=str(ws))]
        )
    return ws, None


def resolve_criterion(root, workflow, phase):
    """Read the Phase's pass_criterion from the Workflow Contract (SSOT).

    Returns ((shape, kind), criterion_text, None) or (None, None, result).
    """

    wf = root / "workflows" / f"{workflow}.md"
    if not wf.is_file():
        return None, None, _result(
            "undetermined", [_ev("criterion-missing", workflow=workflow)]
        )

    fm, _body = _frontmatter(wf.read_text(encoding="utf-8", errors="replace"))

    for entry in _parse_phases(fm):
        if entry.get("id") != phase:
            continue
        text = (entry.get("pass_criterion") or "").strip()
        if not text:
            return None, None, _result(
                "undetermined",
                [_ev("criterion-missing", workflow=workflow, phase=phase)],
            )
        spec = _criterion_spec(text)
        if spec is None:
            return None, None, _result(
                "undetermined",
                [_ev("criterion-invalid", workflow=workflow, phase=phase)],
            )
        return spec, text, None

    return None, None, _result(
        "undetermined",
        [_ev("criterion-missing", workflow=workflow, phase=phase)],
    )


def expected_paths(ws, project, change, task):
    base = ws / REL_PREFIX / project / "openspec" / "changes" / change
    return (
        base / "tasks" / "cards" / f"{task}.md",
        base / "completion-reports" / f"{task}-completion-report.md",
        base / "tasks" / "plans" / f"{task}-plan.md",
    )


def _rel(ws, path):
    try:
        return path.relative_to(ws).as_posix()
    except ValueError:
        return path.as_posix()


_PLACEHOLDERS = (
    ("<project-id>", "project"),
    ("<project_id>", "project"),
    ("<project>", "project"),
    ("<change-id>", "change"),
    ("<change>", "change"),
    ("<task-id>", "task"),
    ("<task>", "task"),
)


def _declared_path(ws, raw, project, change, task):
    """把声明里的占位符替换为本次输入；替换不完整返回 None（不可判定）。"""
    text = raw.strip()
    values = {"project": project, "change": change, "task": task}
    for token, key in _PLACEHOLDERS:
        text = text.replace(token, values[key])
    if "<" in text and ">" in text:
        return None
    path = Path(text)
    return path if path.is_absolute() else ws / path


def _contains_heading(text, heading):
    """标题按行比对；声明可写 `## X` 也可只写 `X`，空白与尾部 # 归一。"""
    target = heading.strip().lstrip("#").strip()
    if not target:
        return False
    for line in text.splitlines():
        m = re.match(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$", line)
        if m and m.group(1).strip() == target:
            return True
    return False


def _artifact_content_failure(ws, path, missing_type=None, heading=None):
    """产物内容判定：不存在/空/读失败/缺小节都不算满足。

    返回 None 表示可继续判定为满足；否则返回携带决定性 evidence 的 result。
    """
    rel = _rel(ws, path)
    if not path.is_file():
        return _result("not-satisfied", [_ev(missing_type or "artifact-missing", path=rel)])
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return _result("undetermined", [_ev("artifact-unreadable", path=rel)])
    if not text.strip():
        return _result("not-satisfied", [_ev("artifact-empty", path=rel)])
    if heading is not None and not _contains_heading(text, heading):
        return _result("not-satisfied", [_ev(
            "artifact-missing-section", path=rel, heading=heading)])
    return None


# ── 各腿（leg） ────────────────────────────────────────────────
# 每条腿满足时返回 None；不满足时返回结果，携带决定性的失败 evidence。
# 腿**永不**返回 `completed`。


def _leg_artifact(ws, project, change, task, kind):
    card, report, plan = expected_paths(ws, project, change, task)
    path = {"report": report, "plan": plan}[kind]
    failure = _artifact_content_failure(ws, path, missing_type=f"{kind}-missing")
    if failure is not None:
        return failure
    return None


# 轴字段行 / 条目行的结构标记（与 checks/task_card.py 同一「轴标签」口径，
# 但**分段边界不同**：见 `_card_axis_counts` 的说明）。
_AXIS_FIELD = re.compile(
    r"^\*\*[^*\n]+\*\*（\*\*(?P<axis>Code Work|External Work) 轴\*\*）[：:]", re.M)
_FIELD_LINE = re.compile(r"^\*\*[^*\n]+\*\*[：:]", re.M)
_ITEM_OPEN = re.compile(r"^\s*-\s*\[ \]")
_ITEM_DONE = re.compile(r"^\s*-\s*\[[xX]\]")


def _card_axis_counts(text):
    """Code Work 轴的 (pending, done) 计数；轴不存在返回 None。

    **为什么不用 `checks/task_card._axis_section`（已冻结）**：它把 Markdown 标题
    也算作终止边界，而真实卡片的 Code Work 轴**内部**就用子标题分组（实测 T-030
    有 `### knowledge-api` / `### resource-manager`）。对它而言那是保守（少报待办，
    对「是否具备 develop 资格」无害）；对完成判定却是**假通过**：子标题之后的未勾选
    条目会变得不可见。两个问题不同，边界不同，此处显式声明分歧而不去改冻结模块。

    边界 = 轴字段行之后，到下一个**轴字段行** / 下一个 `**字段**:` 行 / 文末；
    子标题**不**终止（它属于轴内分组）。
    """
    m = None
    for cand in _AXIS_FIELD.finditer(text):
        if cand.group("axis") == "Code Work":
            m = cand
            break
    if m is None:
        return None

    body = text[m.end():]
    nl = body.find("\n")
    body = body[nl:] if nl >= 0 else ""

    end = len(body)
    for stop in list(_AXIS_FIELD.finditer(text)) + list(_FIELD_LINE.finditer(text)):
        j = body.find(stop.group(0))
        if 0 <= j < end:
            end = j
    body = body[:end]

    pending = len([ln for ln in body.splitlines() if _ITEM_OPEN.match(ln)])
    done = len([ln for ln in body.splitlines() if _ITEM_DONE.match(ln)])
    return pending, done


def _leg_card(ws, project, change, task):
    """Task Card 完成判定（复用 `checks/task_card.py` 的轴标签口径）。

    历史卡处置（MVP-0/A2，2026-11-02 实测裁定）：真实仓 180 张活卡中仅 **3** 张带
    `Code Work 轴` 标记，103 张「全已勾选但无标记」。若一律 `undetermined`，完成
    判定在这 103 张上将永远无法放行 —— 那不是严谨，是假阴性机器。

    故无标记卡走**更弱的确定性事实**：全卡无任何未勾选项（`[ ]` 计数 = 0）。
    这是真事实（无标记时无法区分两轴，只能要求全部勾选），而**不是**推断；
    强度差异写进 evidence 的 `card_scope`，审计可分辨：

    | 卡片形态 | 判定 | card_scope |
    |---|---|---|
    | 有轴标记、Code Work 有已勾条目且无待办 | completed | `code-work-axis` |
    | 有轴标记、有 Code Work 待办 | not-satisfied | `code-work-axis` |
    | 有轴标记、轴内一条条目都没有 | undetermined | — |
    | 无轴标记、全卡无待办 | completed（弱证据） | `all-checkboxes` |
    | 无轴标记、存在待办 | undetermined | — |

    「轴内空」不等于「轴内已完成」：空段落不是完成的证据。
    """
    from checks.task_card import _pending

    card, _report, _plan = expected_paths(ws, project, change, task)
    card_rel = _rel(ws, card)
    if not card.is_file():
        # 调用方输入问题，不是漏交付物。
        return _result("undetermined", [_ev("task-card-missing", path=card_rel)]), None

    text = card.read_text(encoding="utf-8", errors="replace")
    counts = _card_axis_counts(text)

    if counts is not None:
        pending, done = counts
        if pending > 0:
            return _result("not-satisfied", [_ev(
                "card-incomplete", path=card_rel, card_scope="code-work-axis",
                pending=pending, done=done)]), None
        if done == 0:
            return _result("undetermined", [_ev(
                "card-undetermined", path=card_rel,
                reason="Code Work 轴存在但无任何条目：空段落不是完成的证据")]), None
        return None, "code-work-axis"

    # 历史卡无轴标记：只能要求全卡无未勾选项（弱证据，但仍是确定事实）。
    all_pending = _pending(text)
    if not all_pending:
        return None, "all-checkboxes"
    return _result("undetermined", [_ev(
        "card-undetermined", path=card_rel,
        pending_any_axis=len(all_pending),
        reason="无轴标记且存在未勾选项：无法区分 Code Work / External Work")]), None


def _leg_gates(srcs, ai_root=None):
    """Run the Registry gate set once per source root; every root must pass.

    Mirrors `runtime-develop.md` Stage 6: one invocation per resolved source
    root, all must succeed. Aggregation is fail-closed — only an explicit
    `passed` counts; `blocked` is a failed criterion, every execution failure
    is `undetermined` (the machinery did not complete, so nothing is claimed).
    """
    if not srcs:
        return _result("undetermined", [_ev(
            "source-scope-unresolved",
            reason="no --src given; the evaluator never widens to the worktree root")])

    bad = []
    for src in srcs:
        p = Path(src)
        if not p.is_dir():
            bad.append({"src": str(src), "reason": "not-a-directory"})
    if bad:
        return _result("undetermined", [_ev("source-scope-unresolved", roots=bad)])

    root = Path(ai_root) if ai_root else REPO_ROOT
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from cli.services import machine_calls

    asked = []
    for src in srcs:
        asked.append(str(src))
        res = machine_calls.invoke_gate_runner(
            gate_set=GATE_SET, inputs={"src": str(src)}, ai_root=root)
        classification = res.get("classification")
        if classification == "passed":
            continue
        if classification == "blocked":
            return _result("not-satisfied", [_ev(
                "gate-blocked", gate_set=GATE_SET, src=str(src),
                decision=(res.get("parsed") or {}).get("decision"))])
        return _result("undetermined", [_ev(
            "gate-not-executed", gate_set=GATE_SET, src=str(src),
            classification=classification,
            diagnostics=(res.get("diagnostics") or {}).get("reason"))])

    return None


def evaluate(shape, kind, ws, project, change, task, srcs=None):
    """The whole judgment for one criterion.

    Card absence is `task-card-missing` / undetermined, not
    `report-missing` / not-satisfied. The difference is what the verdict
    asserts: "this run did not produce the report" versus "the task you named
    does not exist". The latter is a caller-side input problem, and reporting
    it as an execution failure would file a typo as a missed deliverable.
    """

    card, report, plan = expected_paths(ws, project, change, task)

    # `cmd:` 判据不可静态求值：三态里唯一诚实的是 undetermined，并给出
    # 专有 evidence 类型，让消费方能把「求不了」与「判据错误」区分开。
    if shape == "unverifiable-cmd":
        return _result(
            "undetermined",
            [_ev("criterion-unverifiable", criterion=kind)],
        )

    if not card.is_file():
        return _result("undetermined",
                       [_ev("task-card-missing", path=_rel(ws, card))])

    if shape == "artifact-contains":
        path = _declared_path(ws, kind["path"], project, change, task)
        if path is None:
            return _result("undetermined", [_ev(
                "criterion-invalid", workflow="artifact_contains", path=kind["path"])])
        failure = _artifact_content_failure(
            ws, path, missing_type="artifact-missing", heading=kind["heading"])
        if failure is not None:
            return failure
        return _result("completed", [_ev(
            "artifact-section-found", path=_rel(ws, path), heading=kind["heading"])])

    if shape == "artifact-exists" and isinstance(kind, dict):
        path = _declared_path(ws, kind["path"], project, change, task)
        if path is None:
            return _result("undetermined", [_ev(
                "criterion-invalid", workflow="artifact_exists", path=kind["path"])])
        failure = _artifact_content_failure(ws, path, missing_type="artifact-missing")
        if failure is not None:
            return failure
        return _result("completed", [_ev("artifact-found", path=_rel(ws, path))])

    if shape == "artifact-exists":
        failure = _leg_artifact(ws, project, change, task, kind)
        if failure is not None:
            return failure
        path = plan if kind == "plan" else report
        return _result("completed", [_ev(f"{kind}-found", path=_rel(ws, path))])

    if shape == "gate-set-clean":
        failure = _leg_gates(srcs)
        if failure is not None:
            return failure
        return _result("completed", [_ev("gate-passed", gate_set=GATE_SET)])

    # completion-evidence：合取判定，便宜的腿先跑，首个失败即终止。
    card_failure, card_scope = _leg_card(ws, project, change, task)
    if card_failure is not None:
        return card_failure
    report_failure = _leg_artifact(ws, project, change, task, "report")
    if report_failure is not None:
        return report_failure
    gates_failure = _leg_gates(srcs)
    if gates_failure is not None:
        return gates_failure
    return _result("completed", [_ev(
        "completion-evidence-found", report=_rel(ws, report), card_scope=card_scope)])


def execution_id(project, change, task, phase):
    """Derived, not an entity.

    Deterministic for the same input, which is what makes repeated evaluation
    comparable (P79 §9.1 scenario 5). It carries no timestamp by design: a
    second evaluation of the same task yields the same id and appends another
    line, ordered by `ts`. A real Execution entity with state and migration is
    explicitly out of V1.
    """

    raw = f"{project}|{change}|{task}|{phase}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def machine_id():
    return platform.node() or "unknown-host"


def record_path(ws, machine):
    return ws / "metrics" / "by-machine" / machine / RECORD_NAME


def append_record(ws, payload):
    """Single write, one trailing newline.

    POSIX appends below PIPE_BUF are atomic, but this repo has no prior
    JSONL-append code to cite, so the guarantee claimed here is the
    implementation fact "one write() call" — not a cross-process locking
    contract. Concurrency is out of V1.
    """

    target = record_path(ws, machine_id())
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except OSError:
        return False
    return True


def finalize(result, ws, **meta):
    """Attach audit metadata, persist, then return the effective verdict.

    Persistence precedes reporting: an unrecorded verdict was never issued.
    The original evidence is kept and the write failure is appended after it,
    so a `not-satisfied` that could not be recorded still shows why.
    """

    payload = dict(result)
    payload.update(meta)
    payload["ts"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    if not append_record(ws, payload):
        # 审计元数据照常带上，但**不带 verdict**：`payload` 由 `result` 派生，
        # 整体拷贝会把 "completed" 恢复回去，写失败就会返回 exit 0 —— 从本函数
        # 正是为了堵死的那扇门里跑出一次假通过。
        carried = {k: v for k, v in payload.items()
                   if k not in ("verdict", "evidence")}
        failed = _result(
            "undetermined",
            list(result["evidence"])
            + [_ev("record-unwritable", path=_rel(ws, record_path(ws, machine_id())))],
        )
        failed.update(carried)
        return failed

    return result


PREFIX = {
    "completed": "[PASSED]",
    "not-satisfied": "[NOT-SATISFIED]",
    "undetermined": "[UNDETERMINED]",
}


def report(result, workflow, phase):
    """Human-facing line. Not a machine protocol: the prose carries no
    key/value grammar, and a test asserts the output stays unparseable."""

    last = result["evidence"][-1]
    detail = last.get("path") or last.get("field") or last.get("src") or ""
    if not detail and last.get("roots"):
        detail = str(last["roots"])[:120]
    suffix = f" {detail}" if detail else ""
    print(
        f"{PREFIX[result['verdict']]} {workflow} Phase {phase}: "
        f"{last['type']}{suffix}"
    )


def run(ws, project, change, task, workflow, phase, srcs=None):
    spec, _text, failure = resolve_criterion(REPO_ROOT, workflow, phase)
    if failure is not None:
        return finalize(failure, ws)

    shape, kind = spec
    result = evaluate(shape, kind, ws, project, change, task, srcs)

    return finalize(
        result, ws,
        project=project, change=change, task=task, phase=phase,
        workflow=workflow, execution_id=execution_id(project, change, task, phase),
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", help="explicit project id (never derived)")
    ap.add_argument("--change", help="explicit change id (never derived)")
    ap.add_argument("--task", help="explicit task id (never derived)")
    ap.add_argument("--workflow", default=DEFAULT_WORKFLOW)
    ap.add_argument("--phase", default=DEFAULT_PHASE)
    ap.add_argument("--workspace", help="defaults to the machine's workspace root")
    ap.add_argument("--src", action="append", default=None,
                    help="source root, repeatable; required by gate-bearing "
                         "criteria and never derived from the worktree root")
    args = ap.parse_args(argv)

    ws_root = None
    if args.workspace:
        ws_root = Path(args.workspace)
    else:
        from runtime_state import workspace_root
        ws_root = workspace_root()

    ws, failure = resolve_inputs(ws_root, args.project, args.change, args.task)
    if failure is not None:
        ws = ws_root
    else:
        try:
            result = run(ws, args.project, args.change, args.task,
                         args.workflow, args.phase, args.src)
        except Exception as exc:  # noqa: BLE001 - fail-closed, see below
            result = _result("undetermined", [_ev("evaluator-error", problem=type(exc).__name__)])
            result = finalize(result, ws_root)
        report(result, args.workflow, args.phase)
        return 0 if result["verdict"] == "completed" else 1

    report(failure, args.workflow, args.phase)
    return 1


if __name__ == "__main__":
    sys.exit(main())
