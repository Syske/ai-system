---
name: review
description: Review engineering quality.
workflow:
  inputs:
    required: []
    optional:
      - name: Project ID   # auto-derived (wizard-selected project)
      - name: Task ID      # auto-derived (from Task Card)
  next: [verify, develop, bugfix, spec]
  outputs:
    base: "workspaces/<project-id>/"
  phases:
    - id: "1"
      name: "Review Preparation"
      # Phase 1 only loads context (Review Scope); the observable fact is the
      # Task Card it must have read.
      pass_criterion: "cmd: test -f workspaces/<project-id>/openspec/changes/<change-id>/tasks/cards/<task-id>.md"
    - id: "2"
      name: "Design Review"
      pass_criterion: "artifact_exists: workspaces/<project-id>/review/<task-id>/design-review.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/review/<task-id>/design-review.md"
      skills: [review]
    - id: "3"
      name: "Code Review"
      pass_criterion: "artifact_exists: workspaces/<project-id>/review/<task-id>/code-review.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/review/<task-id>/code-review.md"
      skills: [review]
    - id: "4"
      name: "Standards Review"
      # The standards-compliance findings are folded into the Review Report
      # (there is no separate standards-review.md in the Outputs section).
      pass_criterion: "cmd: grep -qi 'standards' workspaces/<project-id>/review/<task-id>/review-report.md"
    - id: "5"
      name: "Quality Review"
      pass_criterion: "artifact_exists: workspaces/<project-id>/review/<task-id>/quality-review.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/review/<task-id>/quality-review.md"
      skills: [review]
    - id: "6"
      name: "Review Summary"
      pass_criterion: "artifact_contains: workspaces/<project-id>/review/<task-id>/review-report.md :: ## Review Result"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/review/<task-id>/review-report.md --requires-section '## Review Result'"
      skills: [review]
    - id: "7"
      name: "Task Card Verification"
      # The Review Result is appended to the Task Card; its presence is the
      # observable fact that the verification wrote back.
      pass_criterion: "cmd: grep -q 'Review Result' workspaces/<project-id>/openspec/changes/<change-id>/tasks/cards/<task-id>.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/review/<task-id>/review-report.md"
      skills: [review]
    - id: "8"
      name: "Validation Status Check"
      # The compile/unittest validation markers are recorded in the Review Report.
      pass_criterion: "cmd: grep -qi 'compile' workspaces/<project-id>/review/<task-id>/review-report.md"
---
# Workflow: Review

## Purpose

Review engineering quality before verification.

## When to Use

Use `review` when:
- A task has passed `develop` or `bugfix` self-check
- You need a formal quality gate before `verify`
- The task has a complete Task Card with acceptance criteria

Use `review-changes` (skill) instead when:
- Assessing risk/impact of uncommitted local changes
- Quick knowledge-graph-driven analysis (not a full gate review)
- Exploring codebase impact of an idea before writing a spec

## Runtime

- templates/runtime/runtime-review.md

## Phases

Phase execution contract is defined by the workflow configuration.
The configured Phase contract MUST match the Runtime Phase structure.

## Preconditions

- Develop or BugFix completed for the task
- Task Card marked complete and implementation changes available

## Inputs

Required:

(None — all auto-derived from main-chain context)

Optional:

- Project ID
- Task ID

## Context

Load in this order, only what the review requires:

- Task Card → Specification → Contracts → Applied Standards
- Implementation changes and test results for the task

## Review Hard Gates

Contract fields from the Task Card are **hard review items**, not advisory:

- **In Scope coverage**: list the card's **In Scope** entries and confirm each was delivered; every changed path must sit inside In Scope ∪ Out of Scope.
- **Verify all pass**: run every task-card **Verify** command and confirm each passes; record the per-command result in `review-report.md`.
- **Out-of-scope judgement**: any scope_guard WARN (a changed path outside In Scope ∪ Out of Scope) is a hard finding — explain it or require a revert.

## Outputs

- Updated Task Card (Review Result appended)
- review-report.md
- design-review.md
- code-review.md
- quality-review.md
- **Location**: reports → `workspaces/<project-id>/review/<task-id>/` (per-task subdir); Task Card → `workspaces/<project-id>/openspec/changes/<change-id>/tasks/cards/`

## Exit Criteria

Success:

- Review Status = Approved for Verification
- Hard gates satisfied: In Scope coverage verified, every Verify command passed, no unexplained out-of-scope change

Stop:

- Critical findings exist → Review Status = Changes Required
- Optional recap: reusable lesson this run? → run `memory-capture` skill; none → skip
## Next

- verify — on approved
- develop — on changes required
- bugfix — when the review finds a bug (routing: approved→verify / bug found→bugfix / spec gap→spec re-entry)
- spec — on spec gap (re-entry; same routing line as above)
