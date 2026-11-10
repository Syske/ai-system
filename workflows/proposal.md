---
name: proposal
description: Discuss an optimization and produce a solution document.
workflow:
  inputs:
    required: [Topic]
    optional:
      - name: Projects
      - name: Branch Mapping
      - name: Related Materials
      - name: Output Directory
  next: [None]
  outputs:
    base: "workspaces/_artifacts/proposal/{yyMMdd}-{title}/"
  phases:
    - id: "1"
      name: "Background Collection"
    - id: "2"
      name: "Option Generation"
    - id: "3"
      name: "Trade-off Analysis"
    - id: "4"
      name: "Solution Recommendation"
    - id: "5"
      name: "Risk Identification"
    - id: "6"
      name: "Solution Document"
---
# Workflow: Proposal

## Purpose

Discuss an optimization or ad-hoc idea and produce a solution document.

## Runtime

- templates/runtime/runtime-proposal.md

## Phases

Phase execution contract is defined by the workflow configuration.
The configured Phase contract MUST match the Runtime Phase structure.

## Preconditions

- None. Standalone workflow.

## Inputs

Required:

- Topic

Optional:

- Projects
- Branch Mapping
- Related Materials
- Output Directory

## Context

Load only:

- The declared Topic
- Related Materials when provided
- The selected projects on their declared branches, when relevant

When projects are selected, resolve and record, per project:

- Base Branch
- Target Branch

Never load content outside the discussion scope.

## Outputs

- solution.md

Documents are written to `workspaces/_artifacts/proposal/{yyMMdd}-{title}/` under the workspace root.
`{title}` is a kebab-case descriptor of the session (≤30 chars); same-day reruns on the
same title append `-N`.
The document records any referenced code as `project:branch`.
The document is written in the system language (config/menu.yaml → locale, per governance/LANGUAGE_CONVENTION.md).

## Exit Criteria

Success:

- solution.md generated with a recommended solution

Stop:

- Information insufficient to form a solution → generate clarification questions and stop
- Optional recap: reusable lesson this run? → run `memory-capture` skill; none → skip
## Next

- None
