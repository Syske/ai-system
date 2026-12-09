---
name: release
description: Prepare release readiness.
workflow:
  inputs:
    required: []
    optional:
      - name: Workspace ID    # auto-derived (main chain has set project/workspace)
      - name: Release Version # auto-generated (git tag / derived from last version, editable)
      - name: Environment
  next: [develop]
  outputs:
    base: "workspaces/<project-id>/"
  phases:
    - id: "1"
      name: "Release Scope Analysis"
    - id: "2"
      name: "Database Change Analysis"
      pass_criterion: "artifact_exists: workspaces/<project-id>/release/sql-checklist.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/release/sql-checklist.md"
      skills: [review]
    - id: "3"
      name: "Data Migration Analysis"
      pass_criterion: "artifact_exists: workspaces/<project-id>/release/data-migration-plan.md"
    - id: "4"
      name: "Configuration Analysis"
      pass_criterion: "artifact_exists: workspaces/<project-id>/release/configuration-checklist.md"
    - id: "5"
      name: "Dependency Validation"
    - id: "6"
      name: "Dependency Analysis"
    - id: "7"
      name: "Deployment Preparation"
    - id: "8"
      name: "Risk Assessment"
      pass_criterion: "artifact_exists: workspaces/<project-id>/release/risk-report.md"
    - id: "9"
      name: "Release Readiness"
      pass_criterion: "artifact_exists: workspaces/<project-id>/release/release-checklist.md"
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill review --path workspaces/<project-id>/release/release-checklist.md"
      skills: [review]
---
# Workflow: Release

## Purpose

Prepare release readiness information before deployment.

This workflow does not execute deployment.

## Runtime

- templates/runtime/runtime-release.md

## Phases

Phase execution contract is defined by the workflow configuration.
The configured Phase contract MUST match the Runtime Phase structure.

## Preconditions

- Verify completed with Status = PASS for all tasks in the release scope

## Inputs

Required:

(None — all auto-derived from main-chain context)

Optional:

- Workspace ID
- Release Version
- Environment

## Context

Load only:

- Specification, Contracts and Scenarios for the release scope
- Git changes, completed tasks and test results in the release scope
- Configuration and database change materials
- Per-project branch diff (git diff master...HEAD --stat) for every project in the release scope

For multi-project releases, the Runtime must iterate over each project/service in scope, collect its task-branch-to-master diff, and classify changed files into: Application Code / Database / Configuration / Infrastructure / Documentation.

## Outputs

- release-checklist.md             # Overall release readiness per service
- release-change-report.md          # Per-project branch diff summary with change classification
- release-branch-review.md          # Aggregated branch diff quality review
- review-{task-id}.md               # Per-task branch diff review (one per Task Card)
- sql-checklist.md                  # DDL/DML/Scripts with order, rollback, risk
- sql/                              # Executable SQL files organized by execution order
  - {service}-{type}.sql
- data-migration-plan.md            # Data migration scripts with execution plan
- configuration-checklist.md        # Summary checklist for all configuration changes
- configuration-apollo.md           # Apollo per-namespace .properties blocks
- configuration-mq-topics.md         # MQ topic table with producer/consumer matrix + message body schemas
- configuration-canal.md            # Canal/binlog config changes for new/renamed fields
- dependency-checklist.md           # Service dependencies, RPC, MQ, deploy order
- risk-report.md                    # Risk registry with severity and mitigation
- **Location**: → `workspaces/<project-id>/release/` (release package: sql/ + checklists + reports + aggregated branch review); per-task branch-diff reviews → `workspaces/<project-id>/review/<task-id>/` (unified with review-workflow reports)

## Exit Criteria

Success:

- Release Readiness = READY

Stop:

- Release Readiness = BLOCKED → report missing items; resolve them, then re-run this workflow (loop exits on READY)
- Branch Diff Review BLOCKER → fix findings, then re-run verify + release
- Optional recap: reusable lesson this run? → run `memory-capture` skill; none → skip
## Next

- deployment — on READY (outside this workflow set)
- develop — on BLOCKED (Branch Diff Review BLOCKER: fix findings then re-run verify + release)
