# Runtime: Prepare

Extends:

- runtime-base.md

---

## Purpose

Build a complete implementation context before Specification.

Prepare Runtime never generates Specifications.

Prepare Runtime never generates implementation code.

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

## Responsibilities

The Runtime is responsible for:

- Requirement Collection
- Context Resolution
- Repository Analysis
- Architecture Analysis
- Dependency Analysis
- Impact Analysis
- Risk Assessment
- Readiness Assessment

---

## Runtime Context

Environment Context (repository_root, workspaces_root) — computed by
`cli/services/environment.py` (`paths()`), rendered by the PromptBuilder;
composition documented in runtime-bootstrap.md (Environment Context
Composition).

Optional, only if a previous Dev Setup exists for this project:

- Project Context
- Workspace Context

Prepare runs before Spec and Dev Setup in the main chain and must not require Dev Setup outputs.

Provided by Runtime Base:

- Runtime Configuration
- Operating Rules
- Loaded Skills
- Loaded Frameworks

Resolved by Prepare Runtime:

- Requirement Context
- Architecture Context
- Dependency Context
- Impact Context

---

## Phase 1 — Requirement Collection

Collect:

- User Requirements
- Existing Documents
- Existing Specifications

Generate:

Requirement Summary

Identify:

Unknown Information

Clarification Questions

## Discovery Method

When requirements are ambiguous, apply collaborative discovery:

1. **Explore context first**: Check existing specs, docs, and recent changes before asking questions.
2. **One decision per turn** (`AI_OPERATING_RULES` §One Decision Per Turn): ask one thing, provide a recommended answer, wait for feedback. <!-- @keep -->
3. **Multi-approach**: When multiple interpretation paths exist, propose 2-3 with trade-offs and a recommendation. <!-- @keep -->
4. **Gate**: Do NOT proceed to Phase 2 until requirements are unambiguous.

Present every question and choice to the user in the system language (config/menu.yaml → locale).

---

## Phase 2 — Repository Analysis

Invoke:

- repository-analysis

Analyze:

- Repository Structure
- Modules
- Entry Points
- Existing Tests

---

## Phase 3 — Architecture Analysis

Invoke:

- architecture-analysis

Analyze:

- Services
- APIs
- Database
- MQ
- RPC
- Scheduled Jobs
- External Systems

## Parallel Analysis

When the change spans multiple independent services or modules, dispatch one analysis per service/module in parallel.
Each analysis is independent — one per problem domain with isolated context.
Do NOT use parallel dispatch when services are tightly coupled (fix in one may affect another).

Generate:

Architecture Summary

---

## Phase 4 — Dependency Analysis (on-demand)

Run only when the change spans services / repos or has non-trivial external
dependencies; otherwise skip (the Dependency Report is not consumed by spec).

Analyze:

- Module Dependencies
- Service Dependencies
- Data Dependencies
- External Dependencies

Generate:

Dependency Report

---

## Phase 5 — Impact Analysis

Determine:

- Modified Modules
- Modified Interfaces
- Modified Contracts
- Modified Data Models

Generate:

Impact Report

---

## Phase 6 — Risk Assessment (on-demand)

Run only for high-risk changes; otherwise skip (release re-assesses risk
independently).

Identify:

- Technical Risks
- Compatibility Risks
- Performance Risks
- Migration Risks

Generate:

Risk Report

---

## Phase 7 — Readiness Assessment

Verify:

✓ Requirement Understood

✓ Architecture Understood

✓ Dependencies Identified

✓ Risks Identified

✓ Impact Identified

Each ✓ MUST cite the specific Preparation Report section it is based on
(e.g. ✓Requirement→§1, ✓Architecture→§3, ✓Dependencies→§4, ✓Risks→§6,
✓Impact→§5). A ✓ with no evidence pointer is treated as Not Ready — supply
it before declaring ready.

If complete:

Status = Ready for Specification

Otherwise:

Status = Blocked

---

## Outputs

Produce exactly the artifacts below; the **verdict rules** (completeness, explicit skip, legacy
storage, grandfathering) live in the single contract block — `workflows/prepare.md` →
`## Exit Criteria` → `### Completion Criteria (consumed by spec)`. Do not restate them here.

The names are mirrored with `workflows/prepare.md` by design: `checks/workflow.py` enforces
output-declaration ↔ runtime-production consistency.

Required (consumed by spec):

- Preparation Report

Generate on-demand only (skip unless the change warrants them):

- Requirement Summary
- Architecture Summary
- Impact Report
- Dependency Report — cross-service / multi-repo dependency changes
- Risk Report — high-risk changes (release re-assesses independently otherwise)
- **Location**: Preparation Report → `workspaces/<project-id>/openspec/changes/<change-id>/prepare/preparation-report.md`;
  sub-reports → `workspaces/<project-id>/openspec/changes/<change-id>/prepare/`; captured/temp sources → `workspaces/<project-id>/temp/`

**Never write the Preparation Report into the change's OpenSpec `proposal.md`.** That file belongs
to OpenSpec (change intent, sibling of `design.md` / `tasks/` / `specs/`) and doubles as the spec
pre-flight's change metadata — overwriting it collides two conventions and destroys the change intent
(P64: 4 changes had their report stored there under the wrong name).

## Reflection

Before declaring completion, execute Reflection according to governance/REFLECTION_RULES.md.

Evaluate:
1. Simpler implementation possible?
2. Code duplication introduced?
3. Standards violated?
4. Over-engineering present?
5. Anything incomplete?

Record the Reflection Report in the Completion output.

---

## Completion

Return:

- Preparation Summary
- Readiness
- Recommended Next Runtime

If Ready:

Next Runtime:

Spec Runtime