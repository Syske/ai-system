---
name: develop
description: Implement one task.
workflow:
  inputs:
    required: []
    optional:
      - name: Project ID     # auto-derived (wizard-selected project)
      - name: Task ID        # auto-derived (read from Task Card)
      - name: Related Issue
  next: [review]
  outputs:
    base: "workspaces/<project-id>/"
  phases:
    - id: "1"
      name: "Resolve Development Context"
      # No pass_criterion on purpose (MVP-0 / A2, 2026-11-02): Phase 1 produces no
      # artifact and has no observable completion fact — it is a read-only context
      # load plus three STOP gates (plan gate / contradiction stop / investigation
      # discipline). Inventing an artifact for it would fabricate a deliverable;
      # its exit is a declaration the user confirms, not a machine fact.
      # Recorded as a known gap, not silently omitted.
    - id: "2"
      name: "Planning"
      # The approved plan is persisted before Phase 3 (see runtime Phase 2).
      pass_criterion: "Plan for <task> exists (workspaces/<project>/openspec/changes/<change>/tasks/plans/<task>-plan.md)"
    - id: "3"
      name: "Invoke Implement Skill"
      # The Phase's machine-checkable output is the code-quality evidence: the
      # Registry gate set must pass for every resolved source root. `src` is
      # supplied by the caller (Context layer), never widened to the worktree root.
      pass_criterion: "develop gate set passes for the task's source roots (config/main-chain-capabilities.yaml -> gates.develop)"
    - id: "4"
      name: "Completion"
      # SSOT for "what satisfies this Phase" (P76 schema: criterion lives in
      # workflow frontmatter, never in the runtime).
      #
      # States observable facts, not an engineering result (P79 §8.1):
      # "generated successfully" is excluded because `successfully` is a
      # semantic judgement no deterministic evaluator can make.
      #
      # MVP-0 / A2 (2026-11-02) widened this from "Completion Report exists" to a
      # three-legged conjunction. Reason (ISSUE-20261030-01): a report alone was
      # claimable without any completion having happened — a run declared eight
      # cards done with 0 checkboxes ticked, no report directory and no judgment
      # record, and nothing detected it. Task completion therefore requires the
      # report, a fully-checked Task Card, AND passing gates.
      #
      # Mapping is <task-id> verbatim — real Task IDs come in two shapes (`T-001`
      # 116×, `2.1` 18×), so no `T-` prefix may be assumed (P79 §5, §12).
      #
      # Strict match on purpose: loose matching (`*<task>*report*.md`) would
      # violate the Deterministic criterion. A non-conforming filename yields
      # a false negative — disclosed in P79 §9.2, not worked around here.
      pass_criterion: "Completion evidence for <task> is complete: Completion Report exists (workspaces/<project>/openspec/changes/<change>/completion-reports/<task>-completion-report.md) AND Task Card has no unchecked Code Work item (workspaces/<project>/openspec/changes/<change>/tasks/cards/<task>.md) AND develop gate set passes for the task's source roots (config/main-chain-capabilities.yaml -> gates.develop)"
---
# Workflow: Develop

## Purpose

Implement exactly one task.

## Runtime

- templates/runtime/runtime-develop.md

## Phases

Phase execution contract is defined by the workflow configuration.
The configured Phase contract MUST match the Runtime Phase structure.

## Preconditions

- Dev Setup completed (Project Context and Workspace Context available)
- Task Card exists and is not completed
- Specification and Contracts exist for the task

Never improvise around a missing precondition. Missing Dev Setup (no `contexts/`,
or no dev-setup run in `.aic-state.yaml`) → run `dev-setup` first (it is the
previous main-chain stage), then continue. Never fabricate Project/Workspace
Context; never skip the stage, even when the request said "develop".

## Inputs

Required:

(none — all derived from main-chain context)

Optional:

- Project ID
- Task ID
- Related Issue

## Context

Load in this order, only what the task requires: Task Card → Specification →
Contracts → Applied Standards, then related modules and tests.

## Outputs

- Implementation changes (code and documentation)
- Test results
- Updated Task Card (Completion Definition + Code Quality Checks + Acceptance Criteria all [x])
- Updated Workspace Context
- Completion Report
- **Location**: code → `projects/<service-id>/`; Completion Report + Test results →
  `workspaces/<project-id>/openspec/changes/<change-id>/completion-reports/`;
  Workspace Context → `workspaces/<project-id>/contexts/`;
  Task Card → `workspaces/<project-id>/openspec/changes/<change-id>/tasks/cards/<task-id>.md`

## Exit Criteria

Success:

- Task Card fully checked
- Completion Report generated

Stop:

- Plan not approved → wait for confirmation
- L2 change (approach) → stop, report, continue after confirmation
- L3 change (specification, contract or scope) → stop and route to prepare (scoped) → spec
- Optional recap: reusable lesson this run? → run `memory-capture` skill; none → skip

Change levels: governance/AI_OPERATING_RULES.md (Change Control).
## Next

- review
