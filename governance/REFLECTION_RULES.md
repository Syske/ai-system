# Reflection Rules

> **Reference only (P1-6, moved out of always-load).** Load on demand: at workflow completion when a reflection is due. Pointer: re-entry point is the `### On Demand (reference only)` section of `loaders/standards-loader.md`; this file's content is unchanged.

Version: 1.0

---

## Purpose

Every Workflow completion must include a Reflection phase.

Reflection ensures continuous quality improvement without requiring architectural changes.

Reflection outputs recommendations only. It never modifies code automatically.

---

## Iron Law

```
EVERY WORKFLOW MUST REFLECT BEFORE EXIT
```

No Workflow may declare completion without executing Reflection.

---

## Reflection Checklist

At the end of every Workflow, evaluate:

1. **Simpler Implementation**: Could this have been implemented with fewer files, fewer changes, or less complexity?

2. **Code Duplication**: Does any new code duplicate existing functionality in the project?

3. **Standards Compliance**: Did any deviation from the Applied Standards occur?

4. **Over-Engineering**: Was any unnecessary abstraction, generic framework, or future-proofing introduced?

5. **Completeness**: Are any acceptance criteria, edge cases, or documentation items incomplete?

---

## Output Format

Reflection generates a structured report:

```markdown
## Reflection Report

### Assessment

| Question | Answer | Evidence |
|---|---|---|
| Simpler implementation possible? | Yes/No | ... |
| Code duplication introduced? | Yes/No | ... |
| Standards violated? | Yes/No | ... |
| Over-engineering present? | Yes/No | ... |
| Anything incomplete? | Yes/No | ... |

### Recommendations

(Only if answers above are "Yes")

- ...
```

---

---

## Removed: Optional 5-axis self-rating (2026-10-18)

An optional "5-axis quality score" (Accuracy / Completeness / Clarity /
Actionability / Conciseness, 1–5, with an evidence rule for scores below 5)
used to live here. It was removed after measurement:

- **Zero uses** across 190 run records (`logs/`) — no report, review or verify
  step ever consumed it.
- It was resident cost on every run (`REFLECTION_RULES` is Always Load) with no
  observed consumer.
- Its shape (score yourself first, then justify the score) is the pattern where
  LLM self-preference bias is measured (Panickssery, Bowman & Feng,
  "LLM Evaluators Recognize and Favor Their Own Generations", NeurIPS 2024,
  arXiv 2404.13076).

The mandatory five-question checklist above is unchanged and remains the
reflection contract. History: introduced 2026-08-01 (`c601552`) from a
third-party skill assessment; removed under the maintenance burden review.

---

## Rules

- Reflection outputs **recommendations only**
- Reflection **never** modifies code
- Reflection **never** blocks Workflow completion
- Recommendations may be acted on in a future task or dismissed by the user
- Reflection is recorded in the Completion Report
- Reflection MUST be persisted to the workspace-level log dir (`<workspace>/logs/`, outside every repo) as a per-run diagnostic record
  (template `templates/runtime/runtime-diagnostic-log.md`) before the run is declared
  done — the on-disk copy makes any past run traceable after the session ends.

---

## Scope

Applies to all Workflows:

- spec
- dev-setup
- prepare
- develop
- bugfix
- review
- verify
- release
- analysis
- knowledge
- bootstrap
- proposal
- code-review
- change-impact
- external-review
- hotfix-test-doc

Every Runtime Template must include a Reflection step before the Completion phase.
