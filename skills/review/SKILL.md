---
name: review
description: >
  Formal quality gate review. Assesses implementation quality against
  engineering standards. Produces Design / Code / Quality review reports
  and routes the task to verify, develop, bugfix, or spec re-entry.
produces: report
artifact_target: artifacts
---

# Review Skill

## Purpose

Evaluate engineering quality of a completed implementation before verification.

The Review Skill assesses:

- Design quality (architecture, layers, dependencies)
- Code quality (readability, naming, complexity, error handling)
- Standards compliance (coding, documentation, testing)
- Quality attributes (security, performance, maintainability)

The Skill produces a structured review with classified findings and a routing decision.

---

## Responsibility

This Skill is responsible for:

- Design Review
- Code Review
- Standards Compliance Review
- Quality Review
- Finding Classification (Critical / Major / Minor / Suggestion)
- False Completion Detection
- Routing Decision (Approved → verify / Changes Required → develop)

---

## Non-Responsibility

This Skill does NOT:

- Modify code
- Fix bugs
- Implement suggestions
- Modify Specifications or Contracts
- Replace `review-changes` (knowledge-graph-driven lightweight analysis)

---

## Execution

Review execution is defined by `templates/runtime/runtime-review.md`.

Phases:

1. Review Preparation — collect Task Card, Plan, Spec, Implementation, Test Results
2. Design Review — architecture consistency, layer responsibilities, dependency direction, domain boundaries
   - Grilling Method: tree-walk design decisions, one decision per turn (`AI_OPERATING_RULES` §One Decision Per Turn), codebase-first
3. Code Review — readability, naming, complexity, duplication, error handling, logging
   - Necessity Verification: every new module / dependency / option / abstraction must
     answer "does this need to exist?" before its shape is judged — check against the
     ladder in `governance/standards/common/clean-code.md` §Existence Before Structure
     (already in this codebase → stdlib / platform → installed dependency → one line →
     minimum that works). A feature nobody asked for is a finding, not "flexibility".
     Recorded deliberate shortcuts must carry `shortcut: <limit>, <when to upgrade>`.
   - False Completion Detection: verify every [x] in Task Card against actual implementation
   - Return-Granularity Verification (P49): return semantics of new/changed methods — failure branches distinguishable (boolean-collapse anti-pattern → enum / reason code with user-facing mapping)?
   - Implementation-Layer Reuse Verification (P49): new methods re-invent existing
     implementations instead of reusing/delegating existing behavior (Single Source
     of Truth)? Check by action semantics (source-fetch / upload / query / convert):
     a self-built adapter that duplicates an existing method's semantics is a finding
     (T-009 实证 2026-09-09: 119-line buildSourceAdapter → reuse queryVideoPlayInfo)
4. Standards Review — coding standards, documentation standards, testing standards
5. Quality Review — security, performance, compatibility, maintainability
6. Review Summary — classify all findings
7. Task Card Verification — update Review Result status

### Branch-Level Review (cross-task, aggregate)

Per-task review only sees one task's delta. Two defects are invisible there and must be checked whenever the
review covers a branch rather than a single task (absorbed 2026-10-18 from the Experience Inbox):

1. **Cross-task stacking.** Several tasks touching one shared primitive compose into behavior no single task
   review can see (e.g. task A adds "delete old rows by file_id", task B batches writes — together they delete
   all rows then partially rewrite, and the write still returns success). Check interactions between the
   branch's tasks on shared write primitives, shared parameters, and destructive operations. Union of per-task
   PASS results is not a branch verdict.
2. **Merge / release semantics.** `git merge-tree` reporting zero conflicts does not mean the merge is
   behavior-preserving: the merged tree can take the other side's `pom.xml`, dependency versions, build
   config or test-exclusion sets, changing the build baseline without a conflict block. Review the merged
   tree's build/dependency config and cross-side references to deleted symbols, not only the conflict count.

Review conclusions are bound to a commit: record the reviewed SHA in the report. When the branch head moves
after the review, the conclusion is stale for the new revision — require an incremental re-review instead of
reusing the earlier approval. Collect evidence against that SHA via `aic evidence-pin` (not from a
workspace whose working tree may move): `aic evidence-pin show <sha> <path> --repo <repo>` prints
sha256 + first lines of a file at the SHA, `aic evidence-pin checkout <sha> --repo <repo> [--dir <dir>]`
gives a clean detached worktree for command evidence, and `aic evidence-pin cleanup <dir> --repo <repo>`
removes it (a dirty worktree needs `--force`, which echoes what will be removed).

### Evidence Levels (证据等级) in Findings

Every review finding that asserts a fact (code location, behavior, impact,
compatibility) must carry an evidence level: `E1` 代码事实（文件:行）/ `E2` 文档事实
（文档+章节）/ `E3` 推断 / `E4` 假设。依据在对应检查步骤已实测的代码/文档位置。
未标等级的事实性 finding 视为 E4；证据不足时写 `⚠️ 待确认: {owner}/{deadline}`
占位符，不得编造（见 governance/standards/common/evidence-levels.md）。

### Adversarial Verification (isolation contract)

The reviewer is a **second process**: it must try to falsify the implementation,
not confirm it. Before recording any PASS, work through this checklist:

- [ ] Every acceptance item is backed by evidence external to the executor —
      an artifact, the diff / reviewed commit SHA, or command output produced by
      a separate process.
- [ ] **executor self-report is not evidence** — no claim is accepted from the
      producing agent's narrative, chat summary, or session memory.
- [ ] A counter-example was attempted (what input or edge would break it?) and
      its result recorded, not assumed.
- [ ] The reviewed commit SHA is recorded; a later head move makes the verdict
      stale (see Branch-Level Review).
- [ ] Evidence was pinned to the reviewed SHA first: file content read with
      `aic evidence-pin show <sha> <path> --repo <repo>`, command evidence run in
      an `aic evidence-pin checkout <sha> --repo <repo>` worktree, not read from a
      shared worktree whose working tree may move.

### Independence Gate (hard rule)

- Run the review in a **separate session/subagent** from the implementation
  session. Self-review is void: `independence = false`, and the verdict can never
  be `passed`.
- Input whitelist: contract/Task Card, the diff + reviewed commit SHA, raw evidence
  from a separate process (command/gate output), and the files needed to judge the
  diff. Producer self-report, narrative or chat summary is **not** evidence — with
  only that material the verdict is `UNDETERMINED`.
- Pin the reviewed commit before collecting that evidence: run `aic evidence-pin`
  first (`show <sha> <path> --repo <repo>` for file content; `checkout <sha>
  --repo <repo>` for a clean detached worktree to run commands in). Evidence taken
  from a worktree whose HEAD may move is not bound to the reviewed SHA.
- Record the reviewed SHA and the round. When the branch head moves after the
  review, the verdict is stale for the new revision.

### Review State Machine (only `passed` advances)

`review_state ∈ pending | in_progress | passed | needs_revision | rejected`.

- `passed` — the only state that routes to verify.
- `needs_revision` — back to develop with `round + 1`; never completed, never
  forwarded.
- `rejected` — stop and escalate to the user (not fixable / out of contract).
- Cap = **2 revision rounds** (`round` 0 = first review, 1–2 = re-review). The next
  `needs_revision` escalates with all rounds' findings — never auto-approve.

### Evidence Event (review_completed)

Close every review by appending exactly one event:

```bash
python3 tools/run-log.py review-completed \
  --reviewed-task-id <task-id> \
  --verdict pass|changes_required|reject \
  --review-state passed|needs_revision|rejected \
  --round <0|1|2> \
  --independence \
  --reviewed-path <repo-relative-path> [--reviewed-path ...]
```

Payload: `reviewer_run_id` / `reviewed_task_id` / `verdict` / `review_state` /
`round` / `independence` / `reviewed_paths`. Env-gated by `AIC_RUN_JSONL` +
`AIC_RUN_ID` (launcher); outside a run nothing is written and a repeat call for the
same (reviewer, task, round) does not duplicate. `--independence` is required for
`passed`.

### UNDETERMINED Conclusion

When the external evidence needed to decide is missing (no artifact, no diff,
no command output), the conclusion is `UNDETERMINED` — never `PASS`. Record what
evidence is missing and who must supply it. A verdict resting on `executor
self-report` alone is `UNDETERMINED` by definition.

---

## Output

产物目录（P116，`produces: report`）——**先取目录再写文件**：

```bash
python3 tools/artifacts.py new review <kebab-描述>
```

返回 `workspaces/_artifacts/review/{yyMMdd}-{描述}/`，下列四个报告写在其中（跨会话可追溯）。
不得自行拼 `_artifacts` 路径。

- Updated Task Card (Review Result appended)
- review-report.md
- design-review.md
- code-review.md
- quality-review.md

**Artifact Hygiene** (`governance/standards/common/artifact-hygiene.md`): the four phase reports
above stay (they are the review contract), but each records only its own phase's checks — it does
not restate another phase's findings. The finding table is maintained **once** in
`review-report.md`; the Task Card keeps the routing decision and result summary only, and the chat
reply does not re-render the report. Do not add further report files or appendices beyond the list
above without a concrete need.

## Routing

| Finding Type | Action |
|---|---|
| Approved, no action items | → verify |
| Minor observations | → verify + optional issue |
| Implementation issues | → develop (fix + re-review) |
| Genuine defect | → bugfix |
| Requirement gap | → spec re-entry |
| Code quality problems (lint, naming, style) | → develop |

`needs_revision` routes to develop with `round + 1` (cap 2 rounds, then escalate);
`rejected` stops and escalates to the user instead of re-routing.
