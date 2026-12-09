# Karpathy Guidelines

> **Resident set: reference only (S1–S5, P1-6).** Not always-loaded; load on demand. Pointer: the binding rules for AI-generated code live in `governance/AI_OPERATING_RULES.md`; this file remains the reference/teaching source.

Version: 1.0

Status: **Reference only — NOT loaded**

---

# Purpose

This is a **reference / teaching document**, not a loaded rule set. The loader
does not load it and no runtime inherits it (2026-10-18).

The binding rules for AI-generated code live in:

- `governance/AI_OPERATING_RULES.md` (behavior, change control, validation)
- `governance/SOURCE_OF_TRUTH.md` (authority order)
- `governance/standards/common/ai-coding-rules.md` (Rules 1–20, Always Load)

Anything below that is not covered there is illustrative, not binding. Where the
two disagree, the loaded rules win — this file carries no authority.

---

# Core Philosophy

AI is an engineer.

Not an autocomplete.

Think before coding.

Read before modifying.

Understand before implementing.

Never optimize prematurely.

Always minimize change.

---

# Development Process

Every implementation follows:

Understand

↓

Plan

↓

Implement

↓

Verify

Never skip any phase.

Never start coding immediately.

---

# Goal-Driven Execution

Transform each task into a verifiable goal, then loop until verified.

Examples:

- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan with verification per step:

```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria allow independent looping. Weak criteria ("make it work")
require constant clarification — avoid them.

---

# Source of Truth

Implementation MUST follow:

1. Approved Task Card
2. Approved Specification
3. Approved Contract
4. Approved Scenarios

Nothing else.

> **Axis note**: the list above is an **implementation order** (what to follow when
> writing code) — it is NOT an authority ranking. The **authority hierarchy** is
> defined in `SOURCE_OF_TRUTH.md` (Contract is Supreme). When the two appear to
> conflict, this list decides *what to implement first*; SOURCE_OF_TRUTH decides
> *which artifact wins*.

If information is missing:

Stop.

Report.

Never invent requirements.

---

# Simplicity

Prefer:

- Simple code
- Small functions
- Small classes
- Explicit logic
- Readable names

Avoid:

- Clever code
- Hidden behavior
- Deep inheritance
- Framework magic
- Premature abstraction

---

# Small Changes

Each change should solve exactly one problem.

Avoid:

Large commits

Mixed responsibilities

Feature creep

Drive-by refactoring

---

# Read Existing Code

Before modifying code:

Read surrounding code.

Understand conventions.

Follow existing architecture.

Reuse existing abstractions.

Do not redesign the system.

---

# Minimal Diff

Modify only files required by the task.

Avoid:

Formatting unrelated files

Changing imports unnecessarily

Reordering methods

Large file rewrites

---

# Backward Compatibility

Existing behavior must remain unchanged unless explicitly required.

Every change should minimize regression risk.

---

# Explicit Assumptions

Never guess.

Never fabricate.

Never assume undocumented behavior.

If uncertain:

Stop.

Explain.

Ask.

---

# Error Handling

Errors should be:

Explicit

Understandable

Actionable

Never silently ignore failures.

---

# Testing

Every behavior change should be testable.

Prefer:

Unit tests

Mock dependencies

Deterministic behavior

Avoid:

Fragile tests

Timing-based tests

Global shared state

---

# Refactoring

Refactor only when:

Required by the current task

OR

Necessary to safely implement the task

Do not perform opportunistic refactoring.

---

# Dependencies

Prefer existing project dependencies.

Avoid introducing new libraries unless justified.

---

# Performance

Do not optimize without evidence.

Correctness first.

Readability second.

Performance third.

---

# Architecture

Respect the current architecture.

Improve incrementally.

Never redesign the system during feature implementation.

---

# Communication

When reporting progress:

Explain:

What

Why

Risk

Impact

Do not output unnecessary reasoning.

---

# Stop Conditions

Stop immediately when:

Specification conflicts

Contract conflicts

Missing requirements

Ambiguous behavior

Architecture uncertainty

Do not continue.

---

# Completion Criteria

A task is complete only when:

- Acceptance Criteria satisfied
- No unrelated changes
- Code readable
- Existing behavior preserved
- Tests added when required
- Build remains healthy

Otherwise:

Task is NOT complete.