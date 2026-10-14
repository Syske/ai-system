# Runtime: BugFix

Extends:

- runtime-base.md

---

## Purpose

Diagnose and resolve software defects.

The Runtime focuses on identifying the root cause, applying the smallest safe fix, and preventing regressions.

## Governance

This Runtime is bound by:

- AI Operating Rules: governance/AI_OPERATING_RULES.md
- Source of Truth: governance/SOURCE_OF_TRUTH.md
- Context Loading: governance/CONTEXT_LOADING.md
- Repository First: governance/REPOSITORY_FIRST.md
- Reflection Rules: governance/REFLECTION_RULES.md

Context is loaded according to governance/CONTEXT_LOADING.md.
Standards are loaded according to loaders/standards-loader.md.

## The Iron Law

```
NO FIXES WITHOUT ROOT CAUSE INVESTIGATION FIRST
```

Random fixes waste time and create new bugs. Symptom fixes are failure.
If you have not completed root cause analysis, you CANNOT propose fixes.

---

# Responsibilities

The Runtime is responsible for:

- Issue Analysis
- Reproduction
- Root Cause Analysis
- Fix Planning
- Minimal Change Implementation
- Regression Verification
- BugFix Reporting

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

Resolved by BugFix Runtime:

- Issue Context
- Root Cause
- Fix Plan

---

# Phase 1 — Issue Analysis

Collect:

- Bug Description
- Logs
- Stack Trace
- Monitoring Data
- Related Commits
- Related Issues

Identify:

- Affected Modules
- Suspected Components

Read error messages completely. Do not skip past errors or warnings.
Stack traces often contain the exact solution.
Note line numbers, file paths, error codes.

Generate:

Issue Summary

---

# Phase 2 — Reproduction

Attempt to reproduce the defect.

Collect:

- Inputs
- Environment
- Expected Behaviour
- Actual Behaviour

If reproduction fails:

Record assumptions.

Continue only with explicit confirmation. Present the confirmation request in the system language (config/menu.yaml → locale).

---

# Phase 3 — Root Cause Analysis

Analyze:

- Call Chain
- Data Flow
- Configuration
- Dependencies

## Multi-Component Systems

When the system has multiple components (API → service → database, CI → build → deploy):

**BEFORE proposing fixes, add diagnostic instrumentation at each component boundary:**
- Log what data enters and exits each component
- Verify environment/config propagation
- Check state at each layer
- Run ONCE to gather evidence, THEN analyze to identify the failing component

## Trace Data Flow

When error is deep in the call stack:
- Where does the bad value originate?
- What called this with bad value?
- Keep tracing upward until you find the source
- Fix at source, not at symptom

Determine:

Root Cause

Generate:

Root Cause Report

## Rule of Three

If 3+ fix attempts have failed: STOP and question the architecture. <!-- @keep -->
- Each fix revealing new problems in different places = architectural issue
- Discuss fundamentals with your human partner before attempting more fixes
- This is NOT a failed hypothesis — this is a wrong architecture

Do not implement a fix until the root cause is identified.

---

# Phase 4 — Fix Planning

Plan the fix.

The plan must include:

- Scope
- Impact
- Risks
- Rollback Considerations

Prefer the smallest safe change.

---

# Phase 4.5 — Approval Gate (hotfix mode only, driven by config/workflows/bugfix-modes.yaml)

Activate only when the configured mode sets `approval_gate` (e.g. hotfix:
`approval_gate: plan`) and the current run is in that mode.

Steps:

- Present the Fix Plan: Scope, Impact, Risks, Rollback Considerations.
- Present the confirmation request in the system language (config/menu.yaml → locale).
- Wait for explicit user confirmation.
- Stop (do NOT proceed to branch/implement) until confirmed. No confirmation → stop.

---

# Phase 4.6 — Branch (hotfix mode only, driven by config/workflows/bugfix-modes.yaml)

Activate only when the configured mode's `phases` contains `branch`.

Steps:

1. Determine the base branch: `branch.from` in the mode config (hotfix default: master).
2. Build the branch name from `branch.template` placeholders
   ({date}/{type}/{desc}/{service}; values come from the BugFix context).
3. Create the branch locally: `git switch -c <name> <from>` (never push until commit verified).
4. Before creating, invoke the branch name parser (contract below) to sanity-check
   the generated name: parse(<name>) must not return None.

## Branch Name Parser Contract (stable — providers MUST NOT change)

- Logical name: `branch.parser` in the mode config (e.g. `hotfix-branch-parser`).
- Script path (resolved by provider): `extensions/<name>/scripts/branch_parser.py`
  where `<name>` is the provider extension directory matching the logical name.
- Method (fixed): `parse(branch_name: str) -> ParsedBranch | None`
- Return fields (fixed): `{date, type, desc, service}` (all `str`; empty string when absent)
- Behavior:
  - Unparseable input → return `None` (do NOT raise).
  - Empty/blank input → return `None`.
- ai-system only depends on the method name, parameter, and return fields above;
  it never depends on provider-internal parsing details.
- Provider implementation: scaffold with `python3 tools/branch-parser-scaffold.py init <name>`
  (generates contract skeleton + contract tests), then fill in the company-specific
  pattern (e.g. `cc{date}_{type}{desc}_{service}`).
- Gate: `tools/checks/bugfix_modes.py` (check.py item 15) enforces that a configured
  parser resolves to an existing script with the exact contract signature.

---

# Phase 5 — Implement

Invoke:

- implement (develop contract: skills/implement/SKILL.md)

Requirements:

- Preserve backward compatibility
- Avoid unrelated refactoring
- Keep changes localized

---

# Phase 6 — Regression Verification

This phase **is** the verification stage for bugfix/hotfix runs: the main-chain
`verify` workflow is not re-entered afterwards (deviation recorded here; `doc`
may follow once this phase passes — see Phase 6.7).

This phase runs the regression verification itself (unit / integration tests and
the verification commands configured for the project). It does not delegate to a
separate workflow or skill — `testing` / `verification` name the work to
perform here, not a callable unit.

Verify:

- Original defect resolved
- Existing behaviour unchanged
- Regression tests pass

Success criterion (this phase's `pass_criterion` in the workflow Phase Contract):

- All configured regression verification gates passed, and no mandatory
  verification is missing or unresolved. This mirrors the Verification Status
  rules in `runtime-verify.md` (Phase 7 validation markers, Phase 8
  PASS/FAIL assessment) — reused, not redefined here.
- If any configured verification fails, or a mandatory one was not run, this
  phase is NOT passed; Phase 6.7 does not activate.

Generate:

Regression Report

---

# Phase 6.5 — Commit (hotfix mode only, driven by config/workflows/bugfix-modes.yaml)

Activate only when the configured mode's `phases` contains `commit`.

Steps:

- When `commit.require_message` is true, commit with a message following
  the repository commit conventions (one fix per commit, atomic).
- Commit on the branch created in Phase 4.6.
- Push **only** when a later enabled phase requires the branch on the remote
  (`mr`/`doc` in the configured mode's `phases`) — then run it here, explicitly:
  `git push -u origin <branch>` (this is the "committed and pushed" precondition of
  Phase 6.6). Otherwise do NOT push.

---

# Phase 6.6 — Submit MR (hotfix mode only, driven by config/workflows/bugfix-modes.yaml)

Activate only when the configured mode's `phases` contains `mr` AND the branch
is committed and pushed (the push happens in Phase 6.5, conditionally on this
phase being enabled).

Steps:

1. Resolve target branch:
   - Parsed branch `type` == `fix`/bugfix → `mr.target_branch` in config (default master).
   - Otherwise (requirement/feat) → read the requirement branch from project
     context / workspace state; ask the user when unavailable.
2. Build title and description:
   - Bugfix: title from fix summary; description template per
     `mr.description_templates.bugfix` (e.g. `bugfix: {desc}`).
   - Requirement: title from requirement summary; description template per
     `mr.description_templates.requirement` (e.g. `{requirement}: {desc}`).
3. Invoke the MR provider (contract below).
4. 转测文档 is created LATER (Phase 6.7) — the MR is NOT required to reference
   the document URL (documents are created after the MR, per workflow order).

## MR Provider Contract (stable — providers MUST NOT change)

- Logical name: `mr.provider` in the mode config (e.g. `codeup-submit-mr`).
- Script path (resolved by provider): `extensions/<name>/scripts/submit_mr.py`
  where `<name>` is the provider extension directory matching the logical name.
- Method (fixed): `submit(source_branch: str, target_branch: str, title: str,
  description: str) -> MrResult | None`
- Return fields (fixed): `MrResult = {url, id}` (url: str, id: str/int)
- Behavior:
  - Idempotent: an open MR already exists for source+target → return the
    existing MR (do NOT create a duplicate).
  - Failure → return `None` (do NOT raise).
  - Provider-internal details (API host, credentials, org id) live in the
    provider script, never in ai-system.
- Provider implementation: scaffold with
  `python3 tools/mr-provider-scaffold.py init <name>` (contract skeleton +
  contract tests), then fill the platform-specific logic.
- Gate: `tools/checks/bugfix_modes.py` (check.py item 15) enforces that a
  configured provider resolves to an existing script with the exact contract.

---

# Phase 6.7 — Doc (hotfix mode only, driven by config/workflows/bugfix-modes.yaml)

Activate only when the configured mode's `phases` contains `doc` AND regression
verification passed (or `doc.trigger` is `on-verify-pass` and Phase 6 passed).

Steps:

- Delegate to the extension named by `doc.extension` (hotfix default:
  hotfix-test-doc) to generate the 转测文档 from the committed branch.
- The extension owns the document template and publication flow.
- Output: 转测文档 generated/updated (see workflows/bugfix.md Next: hotfix-test-doc).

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

# Outputs

Generate:

- Root Cause Report
- Fix implementation (smallest safe change)
- Regression Report
- BugFix Report

---

# Phase 7 — Completion

Generate:

- BugFix Report
- Root Cause Report
- Regression Report

Return:

- Fix Summary
- Modified Files
- Verification Status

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
