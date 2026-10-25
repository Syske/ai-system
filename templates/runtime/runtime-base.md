# Runtime: Base

## Scope of this document (2026-10-18)

Only lines marked `<!-- @keep -->` are injected into a runtime prompt; every
other section describes **design intent for maintainers**, not an executed
subsystem. Measured: 2 of 276 lines survive skeletonisation (the language gate
and the Reflection observe-only rule), and the generated `develop` prompt
contains none of the sections below.

At execution time there is **no runtime object, no state machine and no
programmatic API surface** — the executing agent is the runtime, and "state"
means the artifacts it writes (report, diagnostic log, working notes). Sections
that read like an interface contract are narrative; do not implement against
them without a proposal.

## Purpose

Runtime Base defines the common execution contract for all Runtime implementations.

Every Runtime MUST inherit the behavior defined in this document.

Runtime Base itself is bound by:

- AI Operating Rules: governance/AI_OPERATING_RULES.md
- Source of Truth: governance/SOURCE_OF_TRUTH.md
- Context Loading: governance/CONTEXT_LOADING.md
- Repository First: governance/REPOSITORY_FIRST.md
- Reflection Rules: governance/REFLECTION_RULES.md

Examples:

- Dev Setup Runtime
- Spec Runtime
- Develop Runtime
- Review Runtime
- Verify Runtime

---

# Runtime Responsibilities

Every Runtime MUST:

- Validate input
- Load execution context
- Execute assigned responsibilities
- Persist execution state
- Generate runtime artifacts
- Handle failures consistently
- Return execution result

---

# Runtime Lifecycle

Every Runtime MUST follow this lifecycle:

Validate

↓

Initialize

↓

Load Context

↓

Execute

↓

Persist

↓

Complete

On Complete, every Runtime MUST persist a per-run diagnostic record to the
**workspace-level** log dir (`<workspace>/logs/`, outside every repo) per
`templates/runtime/runtime-diagnostic-log.md` (Completion
Report + Reflection fields; fails carry root cause + reproduction; normal runs one
page + pointer). Filename `<workflow>-<YYYYMMDD-HHMMSS>.md`.

On Complete, every Runtime presents its Completion Report (summary, findings,
recommendations) to the user in the system language (`config/menu.yaml → locale`),
with bilingual headings per governance/LANGUAGE_CONVENTION.md (Hybrid Bilingual
Headings section: Chinese heading first, English heading follows — the reference
sample lives in that section, not duplicated here). AI control flow stays English;
only the text shown to the user is localized.

Before presenting, the Runtime runs the language gate (P45): `python3 tools/language-gate.py <report-file>` — PASS → present; WARN → review `--list-suspicious` lines; FAIL → rewrite the user-facing text in the system language and re-run the gate; gate outcome recorded in the per-run diagnostic log. <!-- @keep -->

Decision rights single source: governance/AI_USER_RESPONSIBILITY_CONTRACT.md (§2 matrix + default rule) — reversible decisions inside the task are AI-owned (D6-D9); contract, scope, or irreversible changes default to the user (D1-D5). Never redefine matrix semantics here. <!-- @keep -->

Record every AI-owned decision (D6-D9) in the Completion Report Deviations (or the workflow's decision record) — an unrecorded autonomous decision is a violation, not a shortcut. <!-- @keep -->

Escalate to the user only for D1-D5, contradictory evidence (E2), repeated failure (E4), or irreversible external actions (E5); at each decision point use the contract §5.2 three-line format with a recommended answer, one decision per turn. <!-- @keep -->

During Reflection (per governance/REFLECTION_RULES.md), observe and record only. Do NOT modify code during Reflection. A finding is an output, not a task — carry it to the Completion Report or a follow-up Task Card; never repair it in place. <!-- @keep -->

---

# Runtime Context

Each Runtime owns a Runtime Context.

Runtime Context may include:

- Configuration
- Runtime State
- Active Workspace
- Active Specification
- Active Project
- Loaded Skills
- Loaded Frameworks
- Execution Variables

Runtime Context is read/write during execution.

---

# Runtime Configuration

Runtime MUST load configuration before execution.

Configuration sources may include:

- Runtime Templates
- Global Configuration
- Project Configuration
- Workspace Configuration

Runtime-specific configuration overrides global configuration.

---

# Runtime State

Every Runtime maintains an execution state.

> Implementation note: no state store exists. The names below are descriptive
> stages of a run, not persisted values; the durable record is the diagnostic log.

Minimum states:

Initialized

Running

Paused

Failed

Completed

State changes MUST be persisted.

---

# Runtime APIs

Every Runtime SHOULD expose common capabilities.

> Implementation note: these are responsibilities of the executing agent, not a
> callable API surface.

Required:

Load Context

Resolve Resource

Execute Skill

Execute Workflow

Record Artifact

Update State

Persist

Return Result

---

# Artifact Management

Every Runtime may generate artifacts.

Examples:

Reports

Logs

Generated Documents

Temporary Cache

Artifacts MUST be written to the current execution context.

Runtime MUST NOT overwrite source artifacts.

---

# Persistence

Runtime MUST persist:

Current State

Generated Reports

Execution Metadata

Execution Logs

Runtime Cache MAY be discarded.

---

# Error Handling

Recoverable Error

Retry if possible

Record warning

Continue execution

Fatal Error

Stop execution

Persist runtime state

Generate failure report

Return failure result

---

# Logging

Every Runtime SHOULD generate execution logs.

Minimum information:

Runtime Name

Execution Start Time

Execution End Time

Current Stage

Current Task

Execution Result

---

# Runtime Result

Every Runtime MUST return:

Status

Summary

Generated Artifacts

Warnings

Errors

Next Recommended Action

---

# Runtime Principles

A Runtime MUST:

Be deterministic

Be resumable

Be idempotent whenever possible

Persist state before exit

Never modify resources outside its responsibility

Never duplicate source data

Always record execution history

Notifications (P103): when this runtime marks a notification point, run the exact `ai-notify` command given there — after the node's obligations are met, at most once per task per event (by node uniqueness and agent discipline — not a machine-enforced idempotency guarantee). <!-- @keep -->

Contract single source: `tools/ai-notify/README.md` (events, exit codes, isolation rules); notifications are isolated side-effects — a notification failure or non-zero exit must never change the task's exit code, the Completion Report, or any Gate outcome; continue the workflow regardless. <!-- @keep -->

`agent.idle` is a client lifecycle event, never used inside AIC runtimes; do not map notifications to Gate verdicts or claim machine-verified completion; missing a notification is a known, accepted limitation (non-mandatory trigger). <!-- @keep -->