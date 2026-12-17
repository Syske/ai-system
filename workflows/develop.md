---
name: develop
description: Implement one task.
workflow:
  inputs:
    required: []
    optional:
      - name: Project ID
      - name: Task ID
      - name: Related Issue
  next: [review]
  outputs:
    base: "workspaces/<project-id>/"
  loops:
    - from: "4"
      to: "3"
      reason_required: true
  phases:
    - id: "1"
      name: "Resolve Development Context"
    - id: "2"
      name: "Planning"
      pass_criterion: "Plan for <task> exists (workspaces/<project>/openspec/changes/<change>/tasks/plans/<task>-plan.md)"
    - id: "3"
      name: "Invoke Implement Skill"
      pass_criterion: "cmd: python3 ai-system/tools/aic-invoke.py --capability gate-set --request workspaces/<project-id>/temp/gate.json && python3 ai-system/tools/run-log.py check workspaces/<project-id>/runs --skill implement"
      verify: "python3 ai-system/tools/run-log.py check workspaces/<project-id>/runs --skill implement"
      skills: [implement]
    - id: "4"
      name: "Completion"
      pass_criterion: "Completion evidence for <task> is complete: Completion Report exists (workspaces/<project>/openspec/changes/<change>/completion-reports/<task>-completion-report.md) AND Task Card has no unchecked Code Work item (workspaces/<project>/openspec/changes/<change>/tasks/cards/<task>.md) AND develop gate set passes for the task's source roots (config/main-chain-capabilities.yaml -> gates.develop)"
---
# Workflow: Develop

## Purpose

Implement exactly one task.

## Runtime

- templates/runtime/runtime-develop.md

## Phases

Phase contract comes from the workflow configuration; it MUST match the Runtime Phase structure.

## Phase Exemptions

Phase 2/4 = `PLAN_CRITERION`/`COMPLETION_CRITERION` (`contract-eval.py`), non-two-form.

## Preconditions

- Dev Setup done (Context available)
- Task Card exists, not completed
- Spec and Contracts exist for the task

Missing Dev Setup → run `dev-setup` first; never fabricate context or skip a stage.

## Inputs

Required:

(none — all derived from main-chain context)

Optional:

- Project ID
- Task ID
- Related Issue

## Context

Load in order: Task Card → Spec → Contracts → Standards → related modules/tests.

Read the Task Card's **In Scope** and **Verify** first; edit only within In Scope ∪
Out of Scope (scope_guard flags others).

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
- Every `Verify` command run and recorded; scope_guard WARNs explained or reverted

Stop:

- Plan not approved → wait
- L2 change (approach) → stop, report, wait for confirmation
- L3 change (spec/contract/scope) → stop; route prepare (scoped) → spec
- Optional: reusable lesson? → `memory-capture` skill; else skip

Change levels: governance/AI_OPERATING_RULES.md.
## Next

- review
