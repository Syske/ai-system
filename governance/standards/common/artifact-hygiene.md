# Artifact Hygiene

**Single source** for how artifacts are produced, scaled, reused and retired across skills,
runtimes and workflows. Any skill, runtime or policy that needs these rules **references this
file** and never restates them.

## Scope

Applies to **artifacts**: files, reports, plans, specs, task cards, checklists, generated data,
and intermediate outputs that outlive the session.

Deliberately out of scope (each owned elsewhere):

| Concern | Owner |
|---|---|
| Agent replies / chat shape | `governance/standards/common/output-discipline.md` |
| Where artifacts live, directory naming | `governance/outputs-convention.md` |
| Overwrite protection for report files | `governance/policies/report-write-guard.md` |
| Deletion authorization, protected paths | `config/protected-paths.yaml` + `AI_OPERATING_RULES.md` §Protected Paths |

## Principle

Produce the minimum sufficient artifacts required to complete the task, support the next workflow step, and preserve necessary evidence.

## Rules

1. **No unnecessary artifacts**
   - Do not create standalone documents, files, scripts, or reports unless they have a clear purpose.
   - Do not create an artifact merely to demonstrate that work was performed.

2. **Minimum sufficient output**
   - Scale artifact detail to task complexity.
   - Prefer concise conclusions, actionable steps, and verifiable evidence over exhaustive explanations.
   - Do not populate optional sections without a concrete need.

3. **Reuse existing artifacts**
   - Update or reference the existing authoritative artifact instead of creating duplicate copies.
   - Do not reproduce content already available to the next workflow step.

4. **Separate process from deliverables**
   - Keep intermediate reasoning, discarded alternatives, and temporary diagnostics out of final deliverables.
   - Preserve intermediate evidence only when it is required for debugging, audit, or future decisions.

5. **Artifact lifecycle**
   - Treat temporary files and intermediate outputs as task-scoped.
   - Do not promote temporary artifacts into persistent knowledge or project documentation without explicit justification.
   - Never delete or overwrite protected, user-owned, or authoritative artifacts without authorization.

6. **Final output**
   - Report only the outcome, relevant changes, verification evidence, unresolved issues, and required user decisions.
   - Do not repeat the full plan, source material, or execution history unless explicitly requested.

## Completion Check

Before finishing, verify:

- Every created artifact has a clear purpose.
- No unnecessary duplicate artifact was created.
- Temporary outputs are not presented as authoritative results.
- The next workflow step can proceed using the delivered artifacts.

## Standalone use (optional, never a prerequisite)

On an explicit request ("检查产物 / artifact hygiene review"), this file may be applied on its
own: read it, run the Completion Check against the artifacts in scope, and report findings.
It is **not** a stage, a gate, or a prerequisite step for any skill or workflow.

## Relationship to existing contracts

Mandatory artifacts stay mandatory — task cards, review reports, diagnostic logs, verification
reports, release packages and OpenSpec artifacts are contracts, not overhead. This standard
constrains **volume, duplication and lifecycle**; it never waives a contract, never turns an
optional section into a required one, and never authorizes deleting logs, evidence or user data.
