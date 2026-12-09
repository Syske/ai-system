---
name: verify
description: Verify against specification and contract.
workflow:
  inputs:
    required: []
    optional:
      - name: Project ID            # auto-derived (main-chain predecessors / wizard-selected)
      - name: Task ID               # auto-derived (from Task Card)
      - name: Specification Reference  # auto-derived (change artifact path)
  next: [release, develop]
  outputs:
    base: "workspaces/<project-id>/"
  phases:
    - id: "1"
      name: "Verification Preparation"
      # Preparation loads the Task Card / spec / contracts it will verify; the
      # Task Card is the observable input.
      pass_criterion: "cmd: test -f workspaces/<project-id>/openspec/changes/<change-id>/tasks/cards/<task-id>.md"
    - id: "2"
      name: "Specification Verification"
      pass_criterion: "artifact_exists: workspaces/<project-id>/verify/<task-id>/specification-verification.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/verify/<task-id>/specification-verification.md"
      skills: [review]
    - id: "3"
      name: "Contract Verification"
      pass_criterion: "artifact_exists: workspaces/<project-id>/verify/<task-id>/contract-verification.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/verify/<task-id>/contract-verification.md"
      skills: [review]
    - id: "4"
      name: "Behaviour Verification"
      pass_criterion: "artifact_exists: workspaces/<project-id>/verify/<task-id>/scenario-verification.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/verify/<task-id>/scenario-verification.md"
      skills: [review]
    - id: "5"
      name: "Test Verification"
      pass_criterion: "artifact_exists: workspaces/<project-id>/verify/<task-id>/test-verification.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/verify/<task-id>/test-verification.md"
      skills: [review]
    - id: "6"
      name: "Quality Verification"
      # No standalone quality-verification.md in the Outputs section; the findings land
      # in verification-report.md.
      pass_criterion: "cmd: grep -qi 'quality' workspaces/<project-id>/verify/<task-id>/verification-report.md"
    - id: "7"
      name: "Validation Status Check"
      pass_criterion: "cmd: grep -qi 'compile' workspaces/<project-id>/verify/<task-id>/verification-report.md"
    - id: "8"
      name: "Final Assessment"
      pass_criterion: "artifact_contains: workspaces/<project-id>/verify/<task-id>/verification-report.md :: ## Verification Status"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/verify/<task-id>/verification-report.md --requires-section '## Verification Status'"
      skills: [review]
---
# Workflow: Verify

## Purpose

Verify implementation correctness against specification and contract.

## Runtime

- templates/runtime/runtime-verify.md

## Phases

Phase execution contract is defined by the workflow configuration.
The configured Phase contract MUST match the Runtime Phase structure.

## Preconditions

- Review completed with Status = Approved for Verification

## Inputs

Required:

(None — all auto-derived from main-chain context)

Optional:

- Project ID
- Task ID
- Specification Reference

## Context

Load in this order, only what the verification requires:

- Task Card → Specification → Contracts → Scenarios
- Implementation changes and test results for the task

## Outputs

- verification-report.md
- specification-verification.md
- contract-verification.md
- scenario-verification.md
- test-verification.md
- **Location**: verification artifacts → `workspaces/<project-id>/verify/<task-id>/` (per-task subdir)

## Exit Criteria

Success:

- Verification Status = PASS

Stop:

- Any mandatory verification fails → Verification Status = FAIL
- Optional recap: reusable lesson this run? → run `memory-capture` skill; none → skip
## Next

- release — on PASS
- develop — on FAIL
