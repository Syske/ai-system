---
name: spec
description: Create specification artifacts.
workflow:
  inputs:
    required: [Change ID]
    optional:
      - name: Requirement Documents
      - name: Existing Design
      - name: Mode
  next: [dev-setup]
  outputs:
    base: "workspaces/<project-id>"
  # Re-entry points (policy §8 C12): a failed Spec Validation returns to the
  # Specification phase and must record why (reason_required).
  loops:
    - from: "9"
      to: "3"
      reason_required: true
  phases:
    - id: "1"
      name: "Requirement Discovery"
      # Phase 1 is analysis-only: it writes no new artifact, so its completion
      # fact is "the Prepare inputs it consumes actually exist".
      pass_criterion: "cmd: test -f workspaces/<project-id>/openspec/changes/<change-id>/prepare/preparation-report.md"
    - id: "2"
      name: "Architecture Analysis"
      # Reuses Prepare's Impact Report; only gaps are analysed.
      pass_criterion: "cmd: test -f workspaces/<project-id>/openspec/changes/<change-id>/prepare/impact-report.md"
    - id: "2.5"
      name: "Design Decision Pressure Test (Optional)"
      # Explicit exemption (P0-1): this phase is optional and produces no file.
      # The `|| true` makes the skip observable instead of inventing a
      # deliverable; see "## Phase 2.5 — explicit exemption" in the body.
      pass_criterion: "cmd: test -d workspaces/<project-id>/openspec/changes/<change-id>/design-decisions || true"
    - id: "3"
      name: "Specification"
      pass_criterion: "artifact_exists: workspaces/<project-id>/openspec/changes/<change-id>/design.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill propose-openspec --path workspaces/<project-id>/openspec/changes/<change-id>/"
      skills: [propose-openspec]
    - id: "4"
      name: "Contracts"
      pass_criterion: "artifact_exists: workspaces/<project-id>/openspec/changes/<change-id>/contracts/"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill contract-maintainer --path workspaces/<project-id>/openspec/changes/<change-id>/contracts/"
      skills: [contract-maintainer]
    - id: "5"
      name: "Business Scenarios"
      # Layout varies by change: a single scenarios.md or a scenarios/ directory.
      pass_criterion: "cmd: test -f workspaces/<project-id>/openspec/changes/<change-id>/scenarios.md || test -d workspaces/<project-id>/openspec/changes/<change-id>/scenarios"
    - id: "6"
      name: "Task Planning"
      pass_criterion: "artifact_exists: workspaces/<project-id>/openspec/changes/<change-id>/tasks/global-plan.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill task-splitter --path workspaces/<project-id>/openspec/changes/<change-id>/tasks/"
      skills: [task-splitter]
    - id: "7"
      name: "Consistency Review"
      pass_criterion: "cmd: test -f workspaces/<project-id>/openspec/changes/<change-id>/consistency-report.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill spec-updater --path workspaces/<project-id>/openspec/changes/<change-id>/consistency-report.md"
      skills: [spec-updater]
    - id: "8"
      name: "Development Readiness"
      # Readiness is a decision over the Phase 6/7 artifacts; it writes no file
      # of its own, so the criterion is the observable input pair.
      pass_criterion: "cmd: test -f workspaces/<project-id>/openspec/changes/<change-id>/tasks/global-plan.md && test -f workspaces/<project-id>/openspec/changes/<change-id>/consistency-report.md"
    - id: "9"
      name: "Spec Validation"
      # Change-level spec files are delta language (## 新增需求 / ### 需求： /
      # #### 场景：) or the change declares `.openspec.yaml: skip_specs: true`.
      # Same rule as tools/checks/openspec_validate.py (check.py item 50).
      pass_criterion: "cmd: cd workspaces/<project-id> && openspec-cn validate <change-id> --no-interactive"
---
# Workflow: Spec

## Purpose

Create specification artifacts for the next task.

## Runtime

- templates/runtime/runtime-spec.md

## Phases

Phase execution contract is defined by the workflow configuration.
The configured Phase contract MUST match the Runtime Phase structure.

## Phase Exemptions

Phase 2.5 (Design Decision Pressure Test) is optional and produces no file:
the pressure-test record lives in the conversation, not in the change
directory. Its machine criterion is therefore the explicit exemption
`test -d .../design-decisions || true` — it always holds, and the reason is
recorded here rather than inventing an artifact for a phase that writes none.
Do not read that criterion as evidence that the pressure test ran.

## Preconditions

- Prepare completed for this change — **single definition**: `workflows/prepare.md` →
  `## Exit Criteria` → Completion Criteria. This workflow never restates the criteria.

## Inputs

Required:

- Change ID

Optional:

- Requirement Documents
- Existing Design
- Mode

## Context

Load only:

- Environment Context (computed by cli/services/environment.py; see runtime-bootstrap.md Environment Context Composition)
- Preparation Report, Architecture Summary, Impact Report (from Prepare)
- Existing Specifications and Contracts within the change scope

## Outputs

- Proposal
- Design
- Specification
- Contracts
- Scenarios
- Global Plan
- Task Cards
- **Location**: → `workspaces/<project-id>/openspec/{changes,specs,tasks}/`

## Exit Criteria

Success:

- Development Readiness = Ready
- Specification, Contracts, Scenarios and Tasks internally consistent
- Phase 9: `openspec-cn validate <change-id>` passes (delta specs valid)

Stop:

- Required information missing → generate clarification questions and stop
- Consistency check failed → generate Consistency Report and stop
- Optional recap: reusable lesson this run? → run `memory-capture` skill; none → skip
## Next

- dev-setup — on ready
