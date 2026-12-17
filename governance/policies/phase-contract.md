# Phase Contract Policy

Defines the machine contract for **Phases** — the execution units inside a
Runtime template (`templates/runtime/runtime-<name>.md`).

A Phase answers *what exists, when it runs, what it depends on, what it
declares*. It does **not** answer *how* — that is the Runtime's Markdown.

| Field | Value |
|---|---|
| Status | Active |
| Type | Policy (machine contract spec) |
| Authority | SSOT for Phase Contract |
| Gate | `tools/checks/phase_contract.py` (check.py item 16) |
| Reference | `reports/proposals/P76-PHASE-CONTRACT.md` (proposal + decision record) |
| Related | `governance/policies/proposal-policy.md` (proposal governance) · `rfc/ADR-0006-workflow.md` (Workflow-First) · `rfc/RFC-0003` (size gate) |

---

## 1. Why

Phases are the real execution unit of a Runtime — `bugfix` has 12, `dev-setup`
10, `release` / `spec` 9. But a Phase used to exist only as a Markdown heading
inside a Runtime template, with three consequences:

1. **Conditional execution was invisible to the agent.** `runtime-bugfix.md`'
s 5 hotfix-only Phases were expressed as prose ("Activate only when …") in
   the Phase body and heading suffix. Prompt skeletoning
   (`cli/services/prompt_builder.py::_skeletonize_runtime`) injects only the
   heading and the first requirement line — neither the suffix nor the
   activation sentence reaches the prompt. The agent could not know some Phases
   might not run.
2. **Cross-Phase dependencies could not distinguish state.** Phase 6.6 required
   "the branch is committed and pushed" (execution finished) while Phase 6.7
   required "regression verification passed" (a gate succeeded). Same prose
   shape, materially different meaning.
3. **No Phase declared what it produced.** `grep "Output:|declares"` across
   `templates/runtime/*.md` returned almost nothing; only the Runtime-level
   `# Outputs` block was machine-checked against the workflow's `## Outputs`.

This policy makes all three explicit and checkable.

---

## 2. Responsibility Boundary

```text
workflow.md frontmatter
    phases:            ← Phase Contract (what / when / depends / declares)
        │  phase.id  ↕  binding
        ▼
templates/runtime/runtime-<name>.md
    ## Phase <id> — <name>
        ...            ← execution spec (how)
```

- **The structured frontmatter block decides**: which Phases exist (`id`),
  their `name`, `activation`, cross-Phase `depends` conditions, and
  `declares`.
- **The Runtime Markdown decides**: the steps, checks, gates and commands of
  each Phase.

**There is no second source.** A Phase's identity (`id`) is the join key; the
Runtime heading must match it exactly (gate C5).

**Not a source for either**: the `## Phases` section in the workflow body
(§6) is a *pointer*, never a copy of the table.

---

## 3. Schema (frontmatter block)

```yaml
---
name: bugfix
description: Diagnose and fix software defects.
workflow:
  inputs:
    required: [Project ID, Bug Description]
  next: [review, hotfix-test-doc]
  outputs:
    base: "workspaces/_artifacts/bugfix/{yyMMdd}-{descriptor}/"
  phases:
    - id: "1"
      name: Issue Analysis
    - id: "2"
      name: Reproduction
    - id: "3"
      name: Root Cause Analysis
    - id: "4"
      name: Fix Planning
    - id: "4.5"
      name: Approval Gate
      activation: "WHEN mode.approval_gate"
    - id: "4.6"
      name: Branch
      activation: "WHEN mode.phases ∋ branch"
    - id: "5"
      name: Implement
    - id: "6"
      name: Regression Verification
      pass_criterion: "Verification Status = PASS (runtime-verify Phase 7/8 criteria)"
    - id: "6.5"
      name: Commit
      activation: "WHEN mode.phases ∋ commit"
    - id: "6.6"
      name: Submit MR
      activation: "WHEN mode.phases ∋ mr ∧ phase(\"6.5\").completed"
    - id: "6.7"
      name: Doc
      activation: "WHEN mode.phases ∋ doc ∧ phase(\"6\").passed"
    - id: "7"
      name: Completion
---
```

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Phase number. Decimals allowed (`4.5`). Must equal the Runtime heading's number. |
| `name` | yes | Phase name. Must equal the Runtime heading's name. |
| `activation` | no | Defaults to `always`. Otherwise `WHEN <expression>` (§4). |
| `pass_criterion` | no | The Phase's pass/fail verdict definition (§8.1). **Required** (ERROR) if another Phase references `phase("<this id>").passed`; otherwise its absence is reported as **one aggregated INFO line** (total + per-workflow counts), never one WARN per Phase. |
| `skills` | no | Defaults to `[]`. Skills this Phase invokes, inline list (`[implement, review]`). Declaring a skill obliges a `verify` command (C10). |
| `verify` | no | The command that proves the declared `skills` produced their artifacts (§8.1). Required whenever `skills` is non-empty. |
| `declares` | no | Defaults to `[]`. File-type artifacts this Phase is **directly responsible** for producing (§5). |

`workflow.loops` (optional, workflow level — not a Phase field) declares
re-entry points as data, so a retry step is machine-checkable instead of prose
(C12):

```yaml
  loops:
    - from: "9"
      to: "3"
      reason_required: true
```

`from` / `to` are Phase ids of the same workflow; `to` must be an earlier Phase
(`to` < `from`). `reason_required: true` means a re-entry must record why it
looped back.

`pass_criterion` has three legal shapes — a machine-checkable verdict,
not a prose restatement:

- `artifact_exists: <path>` — the artifact must exist **and hold non-whitespace
  content** after the Phase runs. An empty or whitespace-only file is
  `artifact-empty` (not-satisfied), distinct from absence (`artifact-missing`).
- `artifact_contains: <path> :: <heading>` — the artifact must exist, be
  non-empty, and contain the declared Markdown heading (for example
  `artifact_contains: workspaces/<project-id>/review/<task-id>/review-report.md :: ## Review Result`).
  A missing heading is `artifact-missing-section:<heading>` (not-satisfied).
- `cmd: <command>` — the command must exit 0.

A read failure on either artifact form is `undetermined` (`artifact-unreadable`),
never `completed` and never confused with absence.

A Phase that declares `skills` must also declare `verify`, e.g.
`verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill <name> --path <path>"`.
Legacy free-text criteria (e.g. `"Verification Status = PASS …"`) are still
accepted by the gates pending the P0-1 migration; new or edited criteria MUST
use one of the two shapes above.

> Frontmatter is excluded from the 100-line body limit
> (`tools/checks/workflow.py::check_workflow_size` strips it), so a large
> `phases` block costs no body budget.

---

## 4. Activation

### 4.1 Grammar (v1 — deliberately not a general expression language)

```
activation := "always" | "WHEN " condition
condition  := atom ( " ∧ " atom )*
atom       := mode_ref | phase_ref
mode_ref   := "mode." key                  # key must exist in the mode config
phase_ref  := "phase(\"" id "\")." state   # id must exist in this phases block
state      := "active" | "completed" | "passed"
```

Examples:

```yaml
activation: always                                  # unconditional (or omit)
activation: "WHEN mode.approval_gate"               # mode config key
activation: "WHEN mode.phases ∋ branch"             # mode contains a phase
activation: "WHEN mode.phases ∋ mr ∧ phase(\"6.5\").completed"
```

**Natural language is forbidden.** A validator cannot parse
`when MR is enabled and the branch was committed in Phase 6.5`, and unparseable
conditions are how the current prose ambiguity arose.

### 4.2 State Semantics (hard rules)

| State | Meaning |
|---|---|
| `phase("<id>").active` | The Phase is enabled for this run. |
| `phase("<id>").completed` | The Phase ran its execution spec to the end. |
| `phase("<id>").passed` | The Phase's **defined** verification / gate / acceptance criterion succeeded. |

**Hard rule**: `phase("<id>").passed` may only reference a Phase that declares
`pass_criterion`.

- `passed` is **not** a synonym for `completed`. Executing to the end does not
  imply the gate passed.
- Do **not** silently degrade a `.passed` reference to `.completed`.
- Do **not** invent a new gate just to satisfy a `.passed` reference. If a Phase
  genuinely has no pass/fail verdict, that is a **contract gap** — fix the
  Phase's criterion, not the reference.

Gate **C2** has two tiers: a `.passed` reference to a Phase without
`pass_criterion` is an **ERROR**; the remaining Phases without `pass_criterion`
are reported as one aggregated **INFO** line (total + per-workflow counts), not
as one WARN per Phase — the debt stays visible without flooding the gate.

---

## 5. Declares (one-way constraint)

### 5.1 Semantics

| | Meaning |
|---|---|
| `Phase Declares` | **Direct production responsibility.** When the Phase completes, this artifact should exist or be updated. |
| `Workflow Outputs` | **Workflow-level output contract.** The public output set of the whole workflow. An artifact may be contributed by several Phases, or be a final aggregate. |

### 5.2 Constraint

```text
Phase Declares  ⊆  Workflow Outputs        ← GATE ERROR (C3)
Workflow Outputs ⊆ Phase Declares          ← NOT CHECKED
```

Rejecting a declared artifact that the workflow never promised prevents a
Phase from producing a **wild artifact** outside the workflow contract.

The reverse is **not** checked, because most workflows are
"many Phases → few Outputs" (measured: `bugfix` 12 Phases → 4 Outputs,
`external-review` 8 → 2, `code-review` 6 → 1). A Completion Report is typically
an aggregate of several Phases, not the private output of one. Forcing reverse
coverage would produce meaningless declarations written to satisfy a validator.

Only **file-type artifacts** belong in `declares` — not runtime verdicts
(`READY` / `PASS` / `BLOCKED`), which cannot be verified by comparison.

---

## 6. The `## Phases` Section (workflow body)

The workflow body carries a **fixed three-line pointer** — never the table:

```markdown
## Phases

Phase execution contract is defined by the workflow configuration.
The configured Phase contract MUST match the Runtime Phase structure.
```

Rationale: the body is under the 100-line limit (`rfc/RFC-0003`), and several
workflows already sit near it (`code-review` 99, `prepare` 94,
`external-review` 93 body lines). The table is machine data and lives in
frontmatter, which the limit excludes.

This section is **uniform across all workflows** — no per-workflow exception,
and the 100-line limit is not relaxed to make room for it.

The rendered contract is injected into the prompt at execution time (see
`reports/proposals/P76-PHASE-CONTRACT.md` §5.3 for the render step; pending in S2).

---

## 7. One Phase per Row (no range merging)

Every Phase is listed individually. Range notation such as `1–3` is **not**
part of the contract.

A range would force the machine to decide whether `1–3` means the three Phases
`1`, `2`, `3` or a single group named `1–3`. As soon as one Phase inside the
range carries its own `activation`, the range's meaning must be reinterpreted
— a "Phase Range DSL" that a simple contract does not need.

Visual compaction in the rendered table is fine (omit a repeated `always`, show
`—` for an empty `declares`); the **data** stays one row per Phase.

---

## 8. Gates

`tools/checks/phase_contract.py` (check.py item 16):

| ID | Check | Level |
|---|---|---|
| C1 | An `activation` references a `phase("<id>")` that does not exist | ERROR |
| C2 | A Phase has no `pass_criterion` | INFO (one aggregated line: total + per-workflow counts) — but **ERROR** when a `phase("<id>").passed` reference depends on it |
| C3 | A Phase `declares` an artifact not present in the workflow `## Outputs` | ERROR |
| C4 | A workflow `## Outputs` entry declared by no Phase | *not reported* |
| C5 | The `phases[].id` set differs from the Runtime's `# Phase <id>` heading set | ERROR |
| C6 | Duplicate `id`, or empty `name` | ERROR |
| C7 | `activation` is not parseable per §4.1 (natural language, unknown `mode.*` key) | ERROR |
| C8 | The `## Phases` body section is missing | ERROR (check.py) / BLOCKER (workflow-command-audit) |
| C9 | A Phase whose `name` contains `Invoke` or `Execute` has no `pass_criterion` | WARN |
| C10 | A Phase declares `skills` but no `verify` command | ERROR |
| C11 | A Review/Verify Phase whose evidence is only the executor self-report or session memory (no artifact / diff / command output) | WARN |
| C12 | A `workflow.loops` entry with a missing `from`/`to`, an undeclared Phase id, or a forward target (`to` >= `from`) | ERROR |
| C12 | A `workflow.loops` entry with an unknown key, or `reason_required` not `true`/`false` | WARN |

C2's INFO tier keeps "should have declared a verdict but didn't" visible as a
**single countable line** (e.g. `79 phase(s) in 13 workflow(s) lack
pass_criterion: …` — the counts are recomputed on every run) instead of 79 repetitive warnings; the ERROR tier preserves
the original strictness wherever a `.passed` reference would otherwise silently
degrade. C9 covers the highest-risk subset of that debt: a Phase that literally
invokes or executes something must say what proves it worked.

C11 keeps the second-process isolation honest. A Review/Verify Phase whose
evidence is only the **executor self-report** or session memory (no artifact,
diff/SHA, or command output produced by a separate process) is a WARN, never a
PASS: the reviewer must cite external evidence, and when only self-report exists
the verdict is `UNDETERMINED`. The rule text lives in
`templates/runtime/runtime-review.md` Phase 1 Input Whitelist and
`skills/review/SKILL.md` Adversarial Verification; both use the canonical phrase
`executor self-report`, which is exactly what `tools/checks/phase_contract.py`
matches.

### 8.1 `pass_criterion` forms, `skills` and `verify`

`pass_criterion` accepts three machine-checkable shapes (§3):

| Form | Example | Meaning |
|---|---|---|
| `artifact_exists: <path>` | `artifact_exists: <report path>` | The artifact exists and is non-empty after the Phase ran. |
| `artifact_contains: <path> :: <heading>` | `artifact_contains: <report path> :: ## Review Result` | The artifact is non-empty and carries the declared heading. |
| `cmd: <command>` | `cmd: python3 tools/check.py --profile change` | The command exits 0. |

The `skill-artifact` runtime path enforces the same non-empty rule and accepts
`--requires-section '<heading>'` for a required heading; its classifications are
`artifact-empty` / `artifact-missing-section` (not-satisfied) and
`artifact-unreadable` (undetermined). `artifact_exists` declarations that do not
name a heading keep their previous meaning, only now stricter about emptiness.

`skills` (inline list, e.g. `skills: [implement, review]`) names the Skills the
Phase invokes. A Phase that declares `skills` MUST declare `verify` — the
command that proves those Skills produced their artifacts (C10), e.g.:

```yaml
      skills: [implement]
      verify: "python3 ai-system/tools/aic-invoke.py --capability skill-artifact --skill implement --path <path>"
```

Without `verify`, "the skill ran" is unfalsifiable: the declared skill may have
been skipped entirely while the Phase still reports success.

**Every gate ships with a negative test** — a fixture that violates it and
asserts the gate fires. A gate that cannot be proven to fail is a gate that may
silently stop working (this repository has hit that class of defect three times
in 2026-09 alone: `proposal-audit` globbing `P*.md` instead of `rglob`,
`path-audit` not checking references inside `reports/`, and
`check_outputs_consistency` returning early when `rt_items` is empty).

---

## 9. Authoring Rules

1. `id` and `name` are **copied verbatim** from the Runtime heading
   (`## Phase <id> — <name>`). Phase identity is a join key (§2), not a
   re-description.
2. `activation` defaults to `always`. Only write `WHEN …` for Phases that can
   genuinely be skipped.
3. Add `pass_criterion` when a Phase has a real gate — and then reference it
   with `.passed`. Do not reference `.passed` speculatively.
4. `declares` is for direct production responsibility only. Leave it empty when
   the Phase produces no file of its own.
5. Adding, removing or renaming a Phase means editing **both** the Runtime
   template and the workflow frontmatter; C5 will fail if only one is done.
6. Phase ids are **stable** once referenced. Renumbering breaks
   cross-references in other Phases, in Skills, and in generated code comments
   (e.g. `Phase 4.6` is referenced by `tools/checks/bugfix_modes.py` and
   `tools/branch-parser-scaffold.py`).
7. Declare `skills` only together with `verify` — the command that proves the
   invoked Skill produced its artifact (C10). New `pass_criterion` values use
   `artifact_exists: …`, `artifact_contains: … :: <heading>`, or `cmd: …` (§8.1).

---

## 10. Validation

```bash
python3 -m unittest cli.tests.test_phase_contract   # negative tests + real repo
python3 -m pytest cli/tests -q                      # full check suite
python3 tools/check.py                              # gate item 16
```

---

## Review Log

| Date | Change | Reviewer |
|---|---|---|
| 2026-09-29 | Initial policy (P76 S1) | User (Approved S1 scope; ⑦⑧⑨ decided) |
| 2026-12-09 | P0-5/P0-6: C9 (Invoke/Execute without criterion → WARN), C10 (`skills` without `verify` → ERROR), C2 split into WARN/ERROR tiers; `pass_criterion` forms and `skills`/`verify` documented; cross-file `dup_rules` WARN added | impl-checks |
| 2026-12-09 | P2-1: C11 (Review/Verify Phase accepting only executor self-report / session memory as evidence → WARN); runtime-review Phase 1 Input Whitelist and skills/review adversarial + UNDETERMINED sections added | impl-gov |
| 2026-12-10 | C1 减法：C2 的「无人引用且缺判据」由逐条 WARN 改为结束时的**一条聚合 INFO**（总数 + 按 workflow 计数）；ERROR 档（被 `.passed` 引用）不变；无 phase 删除、无新 frontmatter 语法 | impl-checks |
| 2026-12-17 | C12: `workflow.loops` re-entry points as data (`from` / `to` / `reason_required`, policy §3); missing from/to, undeclared id or forward target → ERROR; unknown key or bad `reason_required` → WARN | impl-checks |
