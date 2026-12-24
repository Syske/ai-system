# Runtime: Verify

Extends:

- runtime-base.md

---

## Purpose

Verify implementation correctness against Specification and Contracts.

The Verify Runtime provides evidence that the implementation satisfies expected behaviour.

The Verify Runtime does not perform implementation changes.

---

## Governance

This Runtime is bound by:

- AI Operating Rules: governance/AI_OPERATING_RULES.md
- Source of Truth: governance/SOURCE_OF_TRUTH.md
- Context Loading: governance/CONTEXT_LOADING.md
- Repository First: governance/REPOSITORY_FIRST.md
- Reflection Rules: governance/REFLECTION_RULES.md

Context is loaded according to governance/CONTEXT_LOADING.md.
Standards are loaded according to loaders/standards-loader.md.

---

# Responsibilities

The Runtime is responsible for:

- Specification Verification
- Contract Verification
- Behaviour Verification
- Test Verification
- Regression Verification
- Acceptance Verification
- Verification Reporting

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

Provided by Spec Runtime:

- Specification
- Contracts
- Scenarios
- Task Cards

Resolved by Verify Runtime:

- Verification Criteria
- Verification Evidence
- Verification Result

---

# Phase 1 — Verification Preparation

Collect:

- Specification
- Design
- Contracts
- Scenarios
- Task Card
- Implementation Plan (if present)
- Implementation Changes
- Test Results

### Input Whitelist (isolation contract)

Only evidence external to the executor is admissible:

- the artifacts under verification (Specification, Design, Contract, scenarios, Task Card, reports);
- the implementation diff and the reviewed commit SHA;
- test / command output produced by a **separate process**.

Pin the evidence to the commit under verification first — run `aic evidence-pin`:

- `aic evidence-pin show <sha> <path> --repo <repo>` — read file content at the
  verified commit (prints sha256 + first N lines; cite the sha256 in the report);
- `aic evidence-pin checkout <sha> --repo <repo> [--dir <dir>]` — clean detached
  worktree (`git worktree add --detach <sha>`) to run separate-process command
  evidence against a fixed HEAD;
- `aic evidence-pin cleanup <dir> --repo <repo>` — remove the worktree when done
  (a dirty worktree requires `--force`, which echoes what will be removed).

Evidence read from a shared worktree whose working tree may move is not bound to
the verified SHA and is not admissible.

Excluded — never admissible as evidence:

- the executor's own narrative and session memory (**executor self-report**);
- "I ran it and it passed" claims with no command output;
- the producing agent's chat summary or Completion Report restated as proof.

**executor self-report is not evidence.** When only self-report or session
memory exists, the conclusion is `UNDETERMINED`, never `PASS`.

Generate:

Verification Plan

---

# Phase 2 — Specification Verification

Verify:

Requirement

↓

Specification

↓

Implementation

Check:

- Required behaviour exists
- Acceptance criteria satisfied
- Scope matches Task Card
- Implementation matches the approved plan (if present); deviations recorded

### Conditional / Filter ACs — Direction Must Be Proven

When an AC depends on a predicate that selects or excludes items
(`WHERE ...`, allow / deny lists, filters, `IS NULL OR ...`), prove the
direction from the predicate's set semantics. Do not infer it from a name,
a keyword, or "not in the whitelist".

For every such AC:

- write the predicate's **passing set** and **failing set**;
- give one row / item counterexample and show which set it lands in;
- an "excluded / no longer selected" claim requires the item in the failing
  set — absent from a whitelist means the filter excludes it, not that it
  is still selected;
- record `Direction: proven / unproven / not-applicable` in the report.

A direction claim that contradicts the predicate's set semantics is a false
PASS: mark the AC FAIL (or UNDETERMINED when the counterexample is missing),
even when tests and static checks pass.

Example (T-023 AC5, ISSUE-20261016-06): predicate
`orig_clean_status IS NULL OR orig_clean_status = 0`; row `status = 2`
is outside the passing set, so the correct conclusion is "no longer
selected". The original conclusion ("not in whitelist ⇒ still selected")
was reversed.

Generate:

Specification Verification Report

---

# Phase 3 — Contract Verification

Verify:

API:

- Request
- Response
- Error Handling

Data:

- Field Definition
- Compatibility
- Version

Interaction:

- Dependencies
- Rules

Generate:

Contract Verification Report

---

# Phase 4 — Behaviour Verification

Verify business scenarios.

For every scenario:

Check:

- Trigger
- Input
- Output
- Success Path
- Failure Path
- Boundary Conditions

Generate:

Scenario Verification Report

---

# Phase 5 — Test Verification

Verify:

Test Coverage:

- Happy Path
- Error Path
- Boundary Conditions

Verify:

- Unit Tests
- Integration Tests
- Regression Tests

Generate:

Test Verification Report

---

# Phase 6 — Quality Verification

Verify:

- Build Success
- Runtime Stability
- Compatibility
- Performance Requirements

Generate:

Quality Verification Report

---

# Phase 7 — Validation Status Check

Pre-release gate: confirm the change carries an explicit validation marker
(same fields as review): `compile` and `unittest` (pass / not-run).

Rules:

- If a mandatory verification is missing and has NOT been re-run here →
  this is a **release-blocking item** (ERROR level); Verification Status
  cannot be PASS until compile + unittest are confirmed (pass or re-run).
- If the marker is present and pass → record as evidence.

---

# Phase 8 — Final Assessment

Calculate:

Verification Status:

PASS

or

FAIL

Rules:

If any mandatory verification fails (including an unresolved Phase 7
validation gap):

Status = FAIL

## Fix-Reverify Circuit (修复重验熔断)

The fix → re-verify loop for the same task is capped at **2 rounds**; on the
3rd FAIL, stop the automatic loop and present all three rounds of failures
and fixes to the user for a decision (continue / back to develop / back to
spec) — prevents verify-fix spin (2026-09-17, absorbed from SenSpec's
correction-quota idea). Every re-verify run must be fresh (new unit tests /
compile / checks); never reuse the previous round's results.

---

# Outputs

Generate:

- verification-report.md
- specification-verification.md
- contract-verification.md
- scenario-verification.md
- test-verification.md
- quality-verification-report.md (Phase 6)
- **Location**: verification artifacts → `workspaces/<project-id>/verify/<task-id>/` (per-task subdir)

## Report-Write Guard (overwrite protection)

Single source: `governance/policies/report-write-guard.md`. Applied to every report write below —
check the target path first; on conflict surface it, then suffix or back up per the user's choice,
and record the outcome in the diagnostic log. No local restatement.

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

# Completion

Return:

## Verification Summary

## Verification Status

## Evidence

## Failed Items

## Recommended Action

If PASS:

Next Runtime:

Release Runtime

If FAIL:

Return to Develop Runtime
