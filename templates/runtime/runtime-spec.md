# Runtime: Specification

Extends:

- runtime-base.md

---

## Purpose

Coordinate the complete Specification lifecycle.

The Spec Runtime never implements business code.

The Spec Runtime coordinates Skills and Frameworks to produce implementation-ready Specifications.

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

# Runtime Responsibilities

The Runtime is responsible for:

- Requirement Discovery
- Architecture Analysis
- Specification Coordination
- Contract Coordination
- Scenario Coordination
- Task Planning
- Consistency Review
- Development Readiness Assessment

---

# Runtime Context

Environment Context (repository_root, workspaces_root) — computed by
`cli/services/environment.py` (`paths()`), rendered by the PromptBuilder;
composition documented in runtime-bootstrap.md (Environment Context
Composition).

Provided by Prepare Runtime:

- Preparation Report
- Architecture Summary (when produced — on-demand)
- Impact Analysis (when produced — on-demand)
- Requirement Summary (when produced — on-demand)

Provided by Runtime Base:

- Runtime Configuration
- Operating Rules
- Applied Standards
- Loaded Skills
- Loaded Frameworks

Resolved by Spec Runtime:

- Requirement
- Existing Specifications
- Existing Architecture
- Existing Contracts
- Existing Source Code
- Existing Tests

---

## Pre-flight (Spec precondition check)

Before Phase 1, apply the **single contract** for "Prepare completed" —
`workflows/prepare.md` → `## Exit Criteria` → `### Completion Criteria (consumed by spec)`.
Do **not** restate the criteria here; this section only says how to *apply* them:

- Preparation Report present and non-empty at the canonical
  `workspaces/<project_id>/openspec/changes/<change-id>/prepare/preparation-report.md`
  → continue.
- Missing, with an explicit `- **Prepare**: skipped (<reason>)` in the change's OpenSpec
  `proposal.md` metadata → continue (the reason is the audit trail; empty reason → Stop).
- Missing otherwise → **Stop**: report the missing item and its canonical path.
  The change's OpenSpec `proposal.md` **always exists**, so it is **never** the check —
  the previous `proposal.md (or … Preparation Report)` wording made this gate a no-op
  that silently passed un-prepared changes.
- Report stored legacily in the change's `proposal.md` (H1 reads
  `Preparation Report` / `准备报告`) → treat as present, **WARN** and reconcile it to the
  canonical path before proceeding.
- Misplaced otherwise (e.g. under `workspaces/_artifacts/proposal/…`) → **Stop** and reconcile to the
  AGENTS.md main-chain convention (`workspaces/<project-id>/openspec/…`).
- Grandfathering: changes whose `proposal.md` predates the rule's effective date
  (**2026-09-23**) → **WARN** instead of Stop.

---

# Phase 1 — Requirement Discovery

Objective:

Understand the requested business change.

Invoke:

- requirement-analysis
- project-analysis

Collect:

- Business Goals
- Existing Behaviour
- Existing Specifications
- Existing Architecture
- Existing APIs
- Existing Database Design
- Existing Contracts
- Existing Tests

Identify:

- Unknown Information
- Risks
- Dependencies

If required information is missing:

Stop.

Generate clarification questions.

## Discovery Method

When requirements are ambiguous or incomplete, apply collaborative discovery:

1. **One decision per turn** (`AI_OPERATING_RULES` §One Decision Per Turn): ask one thing, provide a recommended answer, wait for feedback before raising the next. <!-- @keep -->
2. **Explore context first**: Check existing specs, contracts, and recent changes before asking.
3. **Multi-approach proposal**: When multiple design options exist, propose 2-3 approaches with trade-offs and a recommendation. <!-- @keep -->
4. **Gate**: Do NOT proceed to Phase 2 until requirements are unambiguous.

Present every question and choice to the user in the system language (config/menu.yaml → locale).

---

# Phase 2 — Architecture Analysis

Objective:

Determine implementation impact.

Reuse first (from Prepare Runtime):

- Architecture Summary
- Impact Report

Invoke only if gaps remain:

- architecture-analysis

Analyze (incremental, gaps only):

- Services
- Modules
- APIs
- Database
- MQ
- RPC
- Scheduled Jobs
- External Systems

Generate:

- Impact Analysis Report

Do not design implementation.

---

# Phase 2.5 — Design Decision Pressure Test (Optional)

Objective:

Stress-test proposed design decisions before writing the Design artifact.

When the user wants to pressure-test a design or plan, or asks to "grill" / "stress-test" the approach, invoke the `grilling` skill: walk the decision <!-- @keep -->
tree one branch at a time, one decision per turn, with a recommended answer,
and do not proceed until the user confirms a shared understanding. <!-- @keep -->

Look up facts in the environment; only decisions are put to the user.

This step is optional and does not change the Specification contract.

---

# Phase 3 — Specification

Objective:

Generate implementation-ready specifications.

Generate:

- Proposal
- Design
- Specification

The Framework determines the generated artifact format.

Do not generate implementation code.

---

# Phase 4 — Contracts

Objective:

Generate interaction contracts.

Invoke:

- contract-generation

Generate:

- API Contracts
- Data Models
- Error Definitions
- Interaction Rules
- Version Information

Contracts must remain consistent with Specifications.

If conflicts exist:

Stop immediately.

Generate Conflict Report.

---

# Phase 5 — Business Scenarios

Objective:

Describe executable business scenarios.

Invoke:

- scenario-generation

Generate:

- Business Scenarios
- Success Paths
- Failure Paths
- Rollback Paths

Scenarios must not introduce behaviour outside the Specification.

---

# Phase 6 — Task Planning

Objective:

Generate executable development tasks.

Invoke task-splitter Skill (skills/task-splitter/SKILL.md):

- T1/T2: split tasks per service (service Spec + interop_contract.yml)
- T3: orchestrate global execution plan (blocking edges, parallel pool, vertical slices)
- T4: inject contract fragments per task (automatic)
- T5: generate Given-When-Then acceptance criteria (on demand)

The task-splitter Skill is bound to the spec runtime per skills/README.md. It is
triggered not by a separate user flow but by AI decision — recommended or autonomously
decided during Task Planning, once `specs/` and `contracts/interop_contract.yml` are ready.

Generate:

- Global Plan
- Task Cards

Each Task must:

- Have one responsibility
- Be independently implementable
- Be independently testable
- Be independently verifiable

Generation uses the template from:
templates/prompts/tasks-template.md

### 6.X — Code Quality Check Derivation

When each Task Card is generated, supplement code quality checks based on context:

Baseline (General / Security / Language):
  Do not expand item by item; emit a single baseline reference line →
  governance/standards/common/task-quality-checklist.md

From repositories/{service_id}.yaml → technology:
  protocol → protocol condition checks (MQ/RPC)

From Task content:
  REST API → REST caller validation + parameter validation
  touches DB/RPC/HTTP/MQ → performance check items
  new feature → new feature check items
  modification → modify existing code check items
  deletion → deletion check items
  touches MQ → consumer idempotency + producer message body
  touches RPC → Facade version + interface signature

Generation rules:
  baseline checks → one reference line per card; rule bodies maintained only in the standards file (Single Source of Truth)
  conditional checks → expand item by item only when the condition matches
  non-applicable items → omit directly; do not stuff them into the card

### 6.Y — Task Granularity Quality Rules

Every Task Card must satisfy:

- **Single responsibility**: One task = one independently testable deliverable
- **Bite-sized**: Each step within a task takes 2-5 minutes to execute
- **Exact paths**: Every file reference includes the full repository-relative path
- **Interface contracts**: Each task declares what it Consumes (from earlier tasks) and Produces (for later tasks) with exact signatures
- **Branch rule**: Each Task Card carries a `branch` field — the branch-name
  template for the main chain (default `cc{date}_ipd_{desc}_{service}`, TBD;
  placeholders `{date}` / `{desc}` / `{service}`), fixed at requirement-
  confirmation time. Dev-setup creates/validates the service branch from it and
  freezes it (immutable after creation).
- **No placeholders**: No TBD, TODO, "add error handling", "similar to Task N", or code-free descriptions of what to write

Self-review checklist after task generation:

1. **Spec coverage**: Can each spec requirement be traced to a task?
2. **Placeholder scan**: Any TBD / TODO / vague descriptions?
3. **Type consistency**: Do signatures in later tasks match definitions in earlier tasks?

---

# Phase 7 — Consistency Review

Objective:

Verify internal consistency.

Invoke:

- consistency-review

Verify:

Requirement

↓

Proposal

↓

Design

↓

Specification

↓

Contracts

↓

Scenarios

↓

Tasks

If any inconsistency exists:

Stop.

Generate Consistency Report.

---

# Phase 8 — Development Readiness

Objective:

Determine whether implementation can begin.

Verify:

✓ Requirements complete

✓ Architecture analyzed

✓ Specification completed

✓ Contracts completed

✓ Scenarios completed

✓ Tasks completed

✓ Global Plan completed

If every item passes:

Status = Ready

Otherwise:

Status = Blocked

---

# Phase 9 — Spec Validation

Objective:

Every change-level delta spec passes `openspec validate`.

Run (from the workspace root that holds `openspec/`):

```bash
openspec validate --changes --no-interactive
```

Verify:

✓ every `specs/<capability>/spec.md` carries a delta section (`## ADDED Requirements` / `## MODIFIED Requirements` / …)

✓ every requirement has at least one `#### Scenario:`

✓ structural headings stay English; requirement/scenario prose may be Chinese

✓ zero ERROR (WARNING is allowed; only `--strict` turns them into failure)

If ERROR:

Stop and fix the delta spec (`skills/spec-updater/SKILL.md` → `Delta 语言`);
the same rule is machine-checked as `tools/checks/openspec_validate.py` (check.py item 50).

---

# Review Independence (hard gate, spec stage)

Specification artifacts are authored by one session and must be checked by
another. The canonical contract is `templates/runtime/runtime-review.md` →
`# Review Independence (hard gate)`; this section states what is spec-specific.

## Three spec checks (spec 三查) — no task card is cut on an unpassed check

Task cards may leave the spec stage (hand-off to Dev Setup Runtime) only after all
three checks pass:

1. **Consistency check** — Phase 7: Requirement → Proposal → Design → Specification
   → Contracts → Scenarios → Tasks is internally consistent.
2. **Card self-check** — §6.Y: spec coverage, placeholder scan, type consistency.
3. **Readiness check** — Phase 8: every readiness item ✓.

Any failed check → **do not cut cards** (`不切卡`): return to the failing phase,
record the reason in the Consistency Report, and re-run all three checks after the
fix. Cutting cards early and repairing them in develop is not permitted.

## Independence and review state

- The three checks above, and the review of a spec artifact produced by another
  session, must run in a **separate session/subagent**. The authoring session must
  not sign off its own spec: self-review is void (`independence = false`, never
  `passed`).
- Reviewer input = the spec artifacts under review + raw evidence from a separate
  process + the files needed to judge them. The authoring session's self-report is
  not evidence (`runtime-review.md` Rule 2); a verdict resting on it is
  `UNDETERMINED`.
- `review_state ∈ pending | in_progress | passed | needs_revision | rejected`.
  Only `passed` allows 切卡 / hand-off. `needs_revision` returns to the failing
  phase with `round + 1` (max 2 revision rounds, then escalate); `rejected` stops
  and escalates to the user.
- Close every spec review with exactly one `review_completed` event via
  `python3 tools/run-log.py review-completed` (fields and env gate as in
  `runtime-review.md` Rule 4).

---

# Outputs

The Runtime produces Specification Artifacts.

Typical artifacts may include:

- Proposal
- Design
- Specification
- Contracts
- Scenarios
- Global Plan
- Task Cards
- **Location**: → `workspaces/<project-id>/openspec/{changes,specs,tasks}/` (workspace-anchored)

The exact artifact structure is determined by the active Specification Framework.

---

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

- Requirement Summary
- Architecture Impact
- Generated Artifacts
- Consistency Report
- Development Readiness

If Development Readiness is Ready:

Recommended Next Runtime:

Dev Setup Runtime

Then:

Develop Runtime

Otherwise:

Wait for clarification. Present the clarification questions in the system language (config/menu.yaml → locale).