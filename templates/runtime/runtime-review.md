# Runtime: Review

Extends:

- runtime-base.md

---

## Purpose

Evaluate engineering quality before verification.

The Review Runtime assesses implementation quality against engineering standards and best practices.

The Runtime does not modify business implementation.

---

## Governance

This Runtime is bound by:

- AI Operating Rules: governance/AI_OPERATING_RULES.md
- Source of Truth: governance/SOURCE_OF_TRUTH.md
- Context Loading: governance/CONTEXT_LOADING.md
- Repository First: governance/REPOSITORY_FIRST.md
- Reflection Rules: governance/REFLECTION_RULES.md

Context is loaded according to governance/CONTEXT_LOADING.md.
Standards are loaded according to loaders/standards-loader.md.

---

# Responsibilities

The Runtime is responsible for:

- Design Review
- Code Review
- Standards Review
- Architecture Review
- Documentation Review
- Security Review
- Performance Review
- Maintainability Review

---

# Runtime Context

Environment Context (repository_root, workspaces_root) — computed by
`cli/services/environment.py` (`paths()`), rendered by the PromptBuilder;
composition documented in runtime-bootstrap.md (Environment Context
Composition).

Provided by Dev Setup Runtime:

- Project Context

Provided by Dev Setup Runtime:

- Workspace Context

Provided by Runtime Base:

- Runtime Configuration
- Operating Rules
- Applied Standards

Resolved by Review Runtime:

- Review Findings
- Review Suggestions

---

# Phase 1 — Review Preparation

Collect:

- Task Card (Completion Definition + Code Quality Checks + Acceptance Criteria)
- Implementation Plan (tasks/plans/{task_id}-plan.md, if present)
- Specification
- Design
- Implementation (the diff / commit SHA under review)
- Test Results (command output produced by a separate process)
- Documentation

### Input Whitelist (isolation contract)

Only evidence external to the executor is admissible:

- the artifacts under review (Task Card, Specification, Design, reports);
- the implementation diff and the reviewed commit SHA;
- test / command output produced by a **separate process**.

Excluded — never admissible as evidence:

- the executor's own narrative and session memory (**executor self-report**);
- "I ran it and it passed" claims with no command output;
- the producing agent's chat summary or Completion Report restated as proof.

**executor self-report is not evidence.** When only self-report or session
memory exists, the conclusion is `UNDETERMINED`, never `PASS`.

Generate:

Review Scope

---

# Review Independence (hard gate)

Independence is a precondition of the review, not a preference. A review that
violates it is **void**: `independence = false`, and its verdict can never be
`passed`.

## Rule 1 — Independent session

- The review runs in a **separate session or subagent** from the one that produced
  the implementation. One session must never review its own work.
- The producing session may prepare evidence (diff, command output) but must not
  produce the verdict, the review reports or the routing decision.
- When delegation is impossible, stop and report "review independence unavailable"
  to the user — self-review is not an acceptable fallback.

## Rule 2 — Input whitelist

Reviewer input is limited to the four admissible classes in Phase 1 (Input
Whitelist): the artifacts under review, the diff / reviewed commit SHA, raw
evidence produced by a **separate process**, and the files needed to judge the
diff. The producing session's self-report, narrative reasoning or chat summary is
**not** evidence — it may be read only to locate evidence, never to conclude it.
A verdict resting on it alone is `UNDETERMINED`, never `PASS`.

## Rule 3 — Review state machine

`review_state` is one of `pending` | `in_progress` | `passed` | `needs_revision` | `rejected`:

| state | meaning | next step |
|---|---|---|
| `pending` | not started | nothing may advance |
| `in_progress` | review running | nothing may advance |
| `passed` | approved | **only this state advances** (to verify) |
| `needs_revision` | fixable findings | return to develop, `round + 1`; completion is forbidden |
| `rejected` | not fixable / out of contract | stop and escalate to the user |

- `needs_revision` must go back to the fix loop: it may never be marked completed
  and never continue to the next stage.
- `rejected` stops the flow and escalates to the user; the reviewer must not
  re-route it silently.
- Revision rounds are capped at **2** per task (`round` 0 = first review, 1–2 =
  re-review after a fix). A further `needs_revision` is a **stop**: escalate with
  all rounds' findings — never auto-approve to break the loop. The §Fix-Reverify
  Circuit cap below states the same limit for routing.
- Every transition must be backed by the evidence event in Rule 4; a state claimed
  without it is unverifiable.

## Rule 4 — `review_completed` evidence event

At the end of the review append **exactly one** `review_completed` event to the
current run log:

```bash
python3 tools/run-log.py review-completed \
  --reviewed-task-id <task-id> \
  --verdict pass|changes_required|reject \
  --review-state passed|needs_revision|rejected \
  --round <0|1|2> \
  --independence \
  --reviewed-path <repo-relative-path> [--reviewed-path ...]
```

- Payload fields: `reviewer_run_id` (the reviewer's own run), `reviewed_task_id`,
  `verdict`, `review_state`, `round`, `independence`, `reviewed_paths`.
- The event inherits `reviewed_project_id` and `reviewed_change_id` from the run.
  Independent reviewers without a task-scoped run must provide
  `--reviewed-project-id <project>` and `--reviewed-change-id <change>` from the
  review package. Conflicts with the run are rejected. If the task scope cannot
  be established, the record is diagnostic only and cannot drive task state.
- Optional field: `reopen_reason` (`--reopen-reason`) — why a `needs_revision`
  task re-enters the fix phase; omitted on legacy events.
- Snapshot binding fields (§3.3 — pass them on the same command):
  `reviewed_commit`, `card_sha256`, `spec_sha256`, `evidence_refs` (paths must
  stay under `review/<task>/<round>/`), `parent_run_id`, and
  `payload.provenance = {actor, role, parent_run_id}`. CLI flags:
  `--reviewed-commit`, `--card-sha256`, `--spec-sha256`, `--evidence-ref`,
  `--parent-run-id` (also fills `provenance`), `--provenance-actor`.
- The launcher injects `AIC_RUN_JSONL` / `AIC_RUN_ID`. Outside a run nothing is
  written (exit 0 with a notice) — the state gate in Rule 3 still applies.
- Uniqueness key (§3.1): `(project_id, change_id, task_id, reviewed_commit, round)`.
  A repeat call for the same key does not write twice.
- `--independence` is mandatory for `review_state=passed`; a non-independent review
  is rejected at write time (Rule 1). `--self-review` exists only to record a
  non-independent run honestly — it can never pass.

## Rule 5 — Immutable review package and machine adjudication

Before launching a reviewer the machine assembles an immutable package:
`task_id`, `branch`, `reviewed_commit`, `worktree_path`, `card_sha256`,
`spec_sha256`, `in_scope_paths`, `round`, `expected_reviewer_role`,
`parent_run_id`. The reviewer may write only `review/<task>/<round>/` reports.
A reviewer's `pass` is an **input**, not an acceptance: the machine first matches
`expected_task_key` to the reviewed project, change, and task, then checks the
existing snapshot and reviewer requirements —

1. `reviewer_run_id` exists and matches the expected reviewer;
2. `parent_run_id` points at the workflow run that launched the review;
3. `reviewed_commit` equals the task's current commit under acceptance;
4. `card_sha256` / `spec_sha256` equal the current files;
5. this is the latest round for that commit;
6. every blocker is closed by a later commit with independent re-verify evidence;
7. every output evidence path is under `review/<task>/<round>/`.

If any item fails the verdict is **stale** or **invalid** and must not be used as
a basis for acceptance. `tools/run-log.py`'s `adjudicate_review_verdict(payload,
...)` implements these checks (`valid` | `stale` | `invalid`, with reasons).

---

# Phase 2 — Design Review

Review:

- Architecture Consistency
- Layer Responsibilities
- Dependency Direction
- Domain Boundaries

## Grilling Method

For each design decision discovered in the implementation, walk the design tree:

1. **Tree-walk**: Start at the highest-level decision and drill down each branch to its leaf before moving sideways.
2. **Dependency order**: Resolve dependencies between decisions one by one. Do not skip.
3. **One decision per turn** (`AI_OPERATING_RULES` §One Decision Per Turn): ask one thing, provide a recommended answer, wait for feedback before continuing. <!-- @keep -->
4. **Codebase-first**: If a question can be answered by exploring the codebase, explore instead of asking. <!-- @keep -->

The goal is reaching a shared understanding of every design trade-off, not just passing checklists.

Present every question and choice to the user in the system language (config/menu.yaml → locale).

Generate:

Design Review Report

---

# Phase 3 — Code Review

Review:

- Readability
- Naming
- Complexity
- Duplication
- Error Handling
- Logging
- Resource Management

Cross-reference against the quality checklist:

- Baseline items (General / Security / Language) → verify each item against governance/standards/common/task-quality-checklist.md to confirm actual compliance
- Conditional items (REST / MQ / RPC / Performance / Task Type) → verify each item against the Task Card inline checklist

Also scan for code smells using the smell baseline (skills/review/smell-baseline.md):
Mysterious Name, Duplicated Code, Feature Envy, Data Clumps, Primitive Obsession,
Repeated Switches, Shotgun Surgery, Divergent Change, Speculative Generality,
Message Chains, Middle Man, Refused Bequest. Each is a judgement call; a
documented repo standard overrides the baseline.

False completion detected (marked [x] but not actually satisfied):

Mark as Critical and revert the Task Card to Changes Required.

Generate:

Code Review Report

---

# Phase 4 — Standards Review

Review:

- Coding Standards
- Documentation Standards
- Testing Standards

Generate:

Standards Compliance Report

---

# Phase 5 — Quality Review

Review:

- Security
- Performance
- Compatibility
- Maintainability
- Extensibility

Generate:

Quality Report

---

# Phase 6 — Review Summary

Classify findings:

Critical

Major

Minor

Suggestion

Generate:

Review Report

---

# Phase 7 — Task Card Verification

Verify against Task Card:

- Completion Definition → all satisfied
- Code Quality Checks → all actually passed (not just marked)
- Acceptance Criteria → all covered

Generate:

Task Card Review Status

If any item is marked [x] but not actually satisfied:

Revert to [ ], classify as Critical finding.

Revert locates the definition line by C-ID (`(C-nn) [type]`): flip the bracket only — never the description; zero/multiple matches or a malformed line → stop and report (rule SSOT: tasks-template.md frozen block).

---

# Phase 8 — Validation Status Check

Verify whether the task card / completion report carries an explicit
validation marker for this change:

- `compile`: compile check result (pass / not-run)
- `unittest`: unit test result (pass + count / not-run)

Rules:

- Marker present and pass → record in the review summary.
- Marker absent (or `not-run`) → record as an explicit
  **un-validated item** in the review findings (WARN level) and recommend
  running the compile / unit-test check before merge.
- This check does not block the review itself; it only makes the validation
  obligation visible in the review record.

---

# Outputs

Generate:

- Updated Task Card (Review Result appended)
- review-report.md
- design-review.md
- code-review.md
- quality-review.md
- standards-compliance-report.md (Phase 3)
- **Location**: reports → `workspaces/<project-id>/review/<task-id>/` (per-task subdir); Task Card → `workspaces/<project-id>/openspec/changes/<change-id>/tasks/cards/`

## Report-Write Guard (overwrite protection)

Single source: `governance/policies/report-write-guard.md`. Applied to every report write below —
check the target path first; on conflict surface it, then suffix or back up per the user's choice,
and record the outcome in the diagnostic log. No local restatement.

# Reflection

Before declaring completion, execute Reflection according to governance/REFLECTION_RULES.md.

Evaluate:
1. Simpler implementation possible?
2. Code duplication introduced?
3. Standards violated?
4. Over-engineering present?
5. Anything incomplete?

Record the Reflection Report in the Completion output.

---

# Completion

Return:

## Review Summary

## Findings

## Severity

## Recommendations

**Reply shape** (Output Discipline — `standards/common/output-discipline.md`): findings first, each as
**Finding → Evidence (`file:line`) → Impact → Recommendation**; do **not** restate the reviewed code,
the spec or earlier messages. Findings with no evidence are dropped, not softened; an empty category is
reported as "no issues found" rather than padded.

Sync Review Status to Task Card:

```
## Review Result

**Status**: Approved / Changes Required
**Review State**: passed / needs_revision / rejected
**Round**: {round}
**Independence**: separate session (reviewer_run_id: {reviewer_run_id})
**Date**: {date}
**Baseline**: governance/standards/common/task-quality-checklist.md

### Findings
| Level | Item | Detail |
|-------|------|--------|

### Passed Checks

## Experience Candidates

If this run produced a reusable lesson — a proven root cause, a confirmed
solution, a non-obvious integration fact — record it as a candidate via the
`memory-capture` skill (Inbox path by default).

Qualification: **verified** (root cause proven, not hypothesised) · **reusable**
(a future session would hit it) · **experience** (a lesson, not a rule — rules
go to `governance/standards/`; not task state — that goes to the handoff
summary) · **not a duplicate** of an existing memory entry.

Write six fields: What / Why / Source / Candidate Category / Origin Workflow.
Add `- Origin Workflow:` naming the runtime that produced it (`develop` / `review` /
`bugfix` / `change-impact`). Without it the per-workflow capture rate is not
computable, and the only honest reading is the all-workflow total.
 `Source` must be
a real, checkable reference (file:line, commit, command output). Never
reconstruct one — an unverifiable citation costs triage more than a missing
entry does.

**No qualifying candidate is a valid outcome.** Do not manufacture one to
appear thorough, and do not pad the Inbox.

Language is free here; canonical memory is English, and translation is the
triage step's job, not the candidate's.
- General: {passed}/{total}
- Security: {passed}/{total}
- Java: {passed}/{total}
- REST: {passed}/{total}
- MQ: {passed}/{total}
- RPC: {passed}/{total}
- 性能: {passed}/{total}
```

If Critical findings exist:

Status = Changes Required
Review State = needs_revision (back to develop, `round + 1`; completion forbidden)
Task Card → Review Failed, return to develop

Not fixable within the task contract (out of scope / contradicts spec):

Review State = rejected → stop and escalate to the user with the findings

Otherwise:

Status = Approved for Verification
Review State = passed (only state that may advance)
Task Card → Review Approved

---

Review Result synced to the Task Card. Present the next-action choices to the user in the system language:

| 发现类型 / Finding Type | 操作 / Action |
|---|---|
| 审查通过，无待办事项 | → **verify**（继续标准闸门） |
| 有轻微问题但不阻塞通过 | → **verify**，可另行创建 **issue** 跟踪后续 |
| 实现问题（逻辑错误、行为错误） | → **develop**（在任务分支上修复；重新审查） |
| 根因是独立跟踪的真实缺陷 | → **bugfix**（审查发现意外缺陷；登记 bugfix 卡后独立验证任务） |
| 行为与预期规格不符，疑似需求缺口 | → **spec 重新进入**（L3：实现正确前可能需要更新规格/契约） |
| 代码表层质量问题（lint、命名、风格） | → **develop**（修复后重新审查） |

## Fix-Reverify Circuit (fix-reverify circuit breaker)

The reject → fix → re-review loop for the same task is capped at **2 rounds**;
on the 3rd reject, stop the automatic loop and present all three rounds of
findings and fixes to the user for a decision (continue / different reviewer /
back to spec) — prevents review-fix spin (2026-09-17, absorbed from SenSpec's
correction-quota idea). Every round's fix must be re-verified fresh (re-run the
checks); never reuse the previous round's conclusion.

Fallback: Status = Changes Required defaults to return to develop — as
`needs_revision` with `round + 1`; a third `needs_revision` escalates to the user
(no auto-approval). `rejected` never returns to develop: it stops and escalates.
