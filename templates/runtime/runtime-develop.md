# Runtime: Development

Extends:

- runtime-base.md

---

## Purpose

Implement one Specification Task in a repeatable and verifiable manner.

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

## Runtime Responsibilities

Develop Runtime coordinates the complete implementation lifecycle.

Responsibilities:

- Resolve Task Context
- Create Implementation Plan
- Invoke Implement Skill (full 10-stage lifecycle)
- Mark Task Card Complete
- Update Workspace
- Generate Completion Report

---

## Runtime Context

Environment Context (repository_root, workspaces_root) — computed by
`cli/services/environment.py` (`paths()`), rendered by the PromptBuilder;
composition documented in runtime-bootstrap.md (Environment Context
Composition).

Provided by Dev Setup Runtime:

- Project Context (services list, branches, standards)

Provided by Dev Setup Runtime:

- Workspace Context (available repositories, local paths, git status)

Provided by Runtime Base:

- Runtime Configuration
- Operating Rules
- Loaded Skills
- Loaded Frameworks
- Karpathy Guidelines (mandatory engineering principles)

Resolved by Develop Runtime:

- Task
- Related Modules
- Related Tests
- Related Contracts

---

## Phase 1 — Resolve Development Context

Load:

- Task
- Plan (`tasks/plans/{task_id}-plan.md` — if present)
- Specification
- Architecture
- Source Code
- Existing Tests

**Pointer discipline (no re-copy)**: the Task Card and Plan are the single source
of truth — implementation notes / commit messages / completion artifacts must
**reference** card id + plan path, never re-copy task content, file lists,
completion criteria or code skeletons into working documents (2026-09-17,
aligned with SenSpec pointer-reference practice).

### Plan Gate (A1 — confirmed-plan requirement)

Before any implementation, an **approved plan** must exist:

- **Plan present and approved**: verify it still matches the Task Card (scope /
  contracts / acceptance), then proceed to Phase 3.
- **Plan absent**: planning is MANDATORY. Do NOT self-decide design during
  context loading or investigation — every Task Card blank, cross-document
  design decision and contract gap must be resolved inside the plan (Phase 2)
  and confirmed by the user before any code is written.

Prohibited:

- Entering implementation with an unconfirmed, self-inferred design (the
  T-009 anti-pattern: filling card blanks + cross-reading many docs + SDK field
  research as an un-gated investigation, then implementing).
- Treating context-loading investigation as a substitute for a confirmed plan.

If the plan is missing and design gaps are found during investigation: STOP,
  write them into the Phase 2 plan, and wait for user confirmation. <!-- @keep -->

### Investigation Discipline (A2/A3 — attention & context)

During context loading / investigation:

- Checkpoint every ~3 tool steps: briefly report progress / remaining / risks to
  the user (ATTENTION_MANAGEMENT) — do NOT run a long un-briefed chain (the
  T-009 interruption anti-pattern).
- Read large source files (services / adapters > ~200 lines) by targeted
  grep / method-locator, not full-file reads; load only what the Task needs.
- Defer SDK / third-party API field verification to implementation-time
  compile checks — do not unzip jars or research APIs during investigation
  unless the confirmed plan depends on it. <!-- @keep -->

### Contradiction Stop (conflict gate)

During investigation / inference, if a **contradiction** is found — spec vs
contract vs Task Card vs existing code conflicts, missing requirements,
ambiguous behavior, or architecture uncertainty (AI_OPERATING_RULES
§Failure Handling / §Change Control):

- STOP immediately. Do NOT auto-resolve, do NOT fold it into the plan by
  self-inference, do NOT keep investigating around it.
- Present the contradiction (evidence on both sides), candidate resolutions,
  and a recommendation; wait for the user's decision, then continue.
- Contrast with F: routine self-checks (P49 / method-granularity / reuse
  verification) auto-pass; **contradictions always surface to the user** —
  never silently pick a side. <!-- @keep -->

## User Suggestions — Evaluate Before Modifying

User suggestions involving technical-effect claims or implementation
judgments require evaluation before suggestion-driven modification. Pure
direction or preference choices follow D-DECIDE without an evidence
requirement. When a preference is accompanied by a technical-effect claim,
evaluate that claim under D-EFFECT. In-scope suggestions are never
pre-validated technical decisions.

- Before any in-scope modification (technical-effect claims or
  implementation judgments), produce an explicit
  three-state conclusion: **adopt / reject / defer**, each with evidence,
  rationale, impact, and how it will be verified. Keep the analysis
  proportional to risk and complexity.
- Boundary (P97 triage): pure direction or preference choices follow
  D-DECIDE (no evidence required); a suggestion claiming technical merit
  is a D-EFFECT claim from the user — it needs evidence or an observation
  contract, regardless of who proposed it.
- Insufficient evidence → run the cheapest verification first; unresolved
  key uncertainty → defer the affected change. Never implement on the
  suggestion's authority alone.
- On conflict with an approved contract, frozen rule, or the authorized
  scope: name the conflict explicitly and seek authorization — do not
  overwrite existing constraints.
- After adoption, update the affected plan and validation requirements
  before implementing (scope stays unchanged). After rejection, keep the
  original approach; if code was already modified, confirm the diff and
  rollback impact before restoring.
- Final validation compares the actual code against the evaluation
  conclusion, the approved plan, and the gates — planned verification is
  never reported as executed.

Compact execution rule (skeleton-visible): user suggestions involving technical-effect claims or implementation judgments require evaluation before suggestion-driven modification — explicit adopt/reject/defer with evidence, rationale, impact, verification; pure direction/preference choices follow D-DECIDE; a preference plus a technical-effect claim evaluates that claim under D-EFFECT; never implement on the suggestion's authority alone; if already modified, inspect diff and rollback impact before restoring (full semantics: §User Suggestions above). <!-- @keep -->

---

## Phase 2 — Planning

Output:

- Objective
- Dependencies
- Impact Analysis
- File Changes
- Step Sequence (small, independently verifiable steps — see skills/implement/planning.md)
- Risks
- Test Strategy
- Method-Granularity Design Summary (P50): for design-critical methods (interface/contract surface) — signature, return granularity & failure-branch representation, resource/error semantics (refactor / resource-class cards extend to internal critical semantics: finally/reset, key state transitions)
- Reuse Decision (P50): every planned method marked reuse / extend / new — after a mandatory existing-implementation scan (REPOSITORY_FIRST / ai-coding-rules Rule 7 Prefer Reuse); discovered similar implementations surface an explicit reuse decision for confirmation (no silent copy or re-implementation)

Wait for confirmation. Request it in the system language (config/menu.yaml → locale), including the method-granularity design summary; self-check that summary against the P49 checklists (return granularity / non-necessary entities) before presenting. <!-- @keep -->

Notification point (decision.required): before waiting for the user, run `ai-notify decision.required "<change-id>" "development plan awaiting confirmation"`. <!-- @keep -->

Mid-task checkpoint: every ~3 steps append to <workspace>/logs/<run>.jsonl: {"event":"checkpoint","goal":"..","plan":"..","done":"..","drift":".."}; checkpoint before continuing on drift. <!-- @keep -->

After approval, persist the plan to:

workspaces/{project_id}/openspec/changes/{change_id}/tasks/plans/{task_id}-plan.md

Phase 2 completion is judged, not self-declared: once the plan is persisted, run the Phase 2
criterion evaluator once and require `completed` (exit `0`) before entering Phase 3. It asserts
only that the plan file exists at the declared path — nothing about plan quality (quality is
what the user approved):

```
python3 ai-system/tools/aic-invoke.py --capability contract-eval \
    --project <project-id> --change <change-id> --task <task-id> \
    --workflow develop --phase 2
```

Any other outcome is **not** a pass: `[NOT-SATISFIED]` means the plan is not at the declared
path (persist it again), `[UNDETERMINED]` means it could not be judged (report the evidence
type and stop). Phase 2 has no `--src`: its criterion does not involve gates.

Review and Verify compare the approved plan against the actual implementation.

---

## Phase 3 — Invoke Implement Skill

Execute Implement Skill (skills/implement/SKILL.md).

Gate-set via `aic-invoke --capability gate-set`; all gates pass before Phase 3 exit. <!-- @keep -->

The Implement Skill executes the full 10-stage lifecycle:

1. Load Task Context
2. Planning
3. Wait For Approval
4. Implementation (coding + documentation)
5. Testing
6. Validation
7. Acceptance Verification
8. Mark Task Card Complete
9. Completion (report)
10. Stop

Formatting gate (Stage 6 Validation):

- Java formatting validation does **not** rely on automatic formatting tools
  (pi-lens Java formatter and google-java-format are disabled / not installed).
- After implementation, run the manual self-check per `task-quality-checklist.md` →
  `Language: Java → Formatting (manual self-check)`: 4-space indentation, multi-line
  Javadoc, no unused imports, consistent with existing code style; the review stage
  verifies this.
- Run the development gates **exactly once**, through the **unified machine entry**
  (`tools/aic-invoke.py`, capability `gate-set`). That entry is the **only** gate
  entry point for this stage: it validates the capability and `gate_set` against the
  Registry, then calls the Runner through `machine_calls`; the Runner itself is never
  invoked directly. Gate selection, command construction, per-gate execution and
  blocking policy all live in `config/main-chain-capabilities.yaml` + `tools/gate-runner.py`.
  Do **not** invoke individual gate tools, and do **not** interpret any gate's exit code,
  finding count or text output — that is the Runtime's responsibility.

  1. Build the request. The gate set, commands, enabled flags and blocking policy are
     **not** restated here — the Registry is the single source of truth.

     **`inputs.src` is a source-root set resolved by Context, not a fixed directory
     contract.** `<worktree>/src` below is **only the single-module example**:

     | worktree shape | source roots |
     |---|---|
     | single module | `<worktree>/src` |
     | multi-module | each `<worktree>/<module>/src` |

     `src` means the **source tree**: it is **not** narrowed to `src/main/java`, and
     `src/test/java` **stays in scope** (a single-module `<worktree>/src` already
     contains it, so the multi-module form must be equivalent).

     Resolve the set from the project context (`contexts/project-context.yaml`), using
     `tools/checks/source_scope.py`. This stage **must not guess modules** and **must
     not** invent a scope:

     - **Never pass an empty string.** `""` is not "discover automatically" — the gate
       would silently widen to scanning the whole worktree.
     - **Never pass the worktree root.** It makes the gates pass while the scope is
       wrong; that failure mode is a **silent false pass**, not an error.
     - If the source roots cannot be resolved, **fail explicitly** — do not widen.

     For the single-module case:

     ```json
     {
       "gate_set": "develop",
       "inputs": { "src": "<worktree>/src" },
       "options": { "skip": false },
       "not_participating": {}
     }
     ```

     For a multi-module worktree, invoke the Runner once per resolved source root and
     require every invocation to succeed — do **not** merge them into one broader path.

     Write it to a temporary file and invoke the **unified machine entry** **once**:

     ```
     python3 ai-system/tools/aic-invoke.py --capability gate-set --request <request.json>
     ```

     `aic-invoke.py` resolves the `gate-set` capability, validates `gate_set` against the
     Registry **before** spawning the Runner, and returns one machine envelope. Its
     `result` field carries the Runner Result; `status` and `classification` are the
     transport-level mapping. The exit codes remain `0` / `1` / `2`, so the consumption
     table below is unchanged. Do **not** call `tools/gate-runner.py` or the legacy
     `tools/gate-invoke.py` directly: an unregistered `gate_set` reaches the Runner's
     empty-set branch and yields `{"decision":"pass","gates":[]}` with exit 0 — a silent
     false pass (ISSUE-20261022-03, MAINTENANCE-2026-10-29 §2.4-C).

     The entry writes **one line of JSON** to stdout (the machine envelope) and exits `0` / `1` / `2`.
     `--help` goes to stderr; there is deliberately no `--json` switch.

  2. Consume the Completion by the Runner's **exit code** — nothing else:

     | exit | meaning | develop action |
     |---|---|---|
     | `0` | Gate Decision: PASSED / NOT BLOCKED | continue to Stage 7 |
     | `1` | Gate Decision: BLOCKED | stop; do not enter Stage 7 |
     | `2` | Gate Execution: FAILED | stop; do not enter Stage 7 |

     `1` and `2` are **not** interchangeable: `1` means at least one gate reported a failing
     outcome and policy blocked the task; `2` means the gate machinery itself did not complete
     (missing capability contract, invalid template, process start failure, malformed Result,
     or a `stage` with no contract classification). Report which one occurred.

     A **rejected** request never reaches the Runner at all: stdout carries
     `{"capability":"gate-set","status":"rejected","classification":"rejected-pre-spawn","diagnostics":{...}}` —
     **no** `result`, **no** `decision`, **no** `gates` — and the exit code is `2`. That means
     *not executed*, so it is neither a pass nor a Gate verdict: read `diagnostics.reason`
     (plus `legal` for an unknown set), fix the request, and re-run. Never invent a
     `decision` to move on.

  3. Read the per-gate `execution_status` values from `envelope.result` as **machine facts**.
     Do not derive a second verdict from them, and do not build a summary structure
     (`passed_gates` / `failed_gates` / `gate_summary`) — that would re-interpret the Runtime's
     decision and create a competing source of truth.

  4. Record in the per-run diagnostic log (per `runtime-diagnostic-log.md`; like the runtime-base
     language gate) the Runner's own facts, so the chain audit can verify gates actually ran:

     ```text
     Gate Completion:
     - decision: pass | block | error
     - exit: 0 | 1 | 2
     - per-gate: <gate> = <execution_status>
     ```

- Gate scope notes (**reference only — not execution instructions**):
  - `format-check` covers one-line Javadoc, non-ASCII method names, task-id leaks,
    Map-assembled payloads, 4-space indent ratio, method visibility §Visibility, and the
    **last-commit subject check** — that last one follows `governance/standards/common/
    commit-content.md` (referenced, never restated here).
  - `comment-lint` judges each new comment in this change as `KEEP` / `DELETE` / `REVIEW` per
    `governance/standards/common/documentation.md` → Comment Content / Comment Quality
    (whitelist-first: business rule / external contract / compatibility / concurrency /
    performance / security signals are never deleted). JavaDoc is never touched.
    Item-level guidance: skill `comment-cleaner`.
  - `format-jdt-c2` checks against `tools/jdt-format-gate/eclipse-format.xml`
    (IDEA-style-family-derived profile, 375 settings, calibrated) and guarantees consistency
    *with that JDT profile* — see `reports/proposals/P65-C2-PROFILE-SEMANTICS.md`. `--changed` incremental
    (P51) is git-status driven: JDT hunks intersecting new lines are blocked, baseline hunks are
    exempt. Argument-table semantics differ from IDEA (see that report).
  - `checkstyle-gate` is **V1 excluded** (`enabled: false` in the Registry): it has no Gate
    Result Contract and therefore never runs. Do not invoke it; re-enabling it requires adding a
    Result Contract first.

- **Remediation is separate from gate execution.** The Runner executes gates; it does not
  remediate. If the Runner Result shows a `comment-lint` finding to clean up, you may run
  `python3 ai-system/tools/comment-lint.py fix <worktree>/src --diff` (dry-run, prints a unified
  diff) and only then `--apply`, committing the cleanup separately. This is a **post-execution
  remediation action**, not part of the Gate Execution Contract, and its outcome must not be
  recorded as a gate result.
- Gate enable/disable only edits `main-chain-capabilities.yaml → gates.develop`
  (enabled field); templates are not touched.
- Existing files not touched by this change MUST NOT be re-formatted wholesale
  (minimal diff).

Post-Implementation Confirmation (P50, conditional — before the final commit):

- Trigger: Task Card marked with post-implementation confirmation
  (`实现后置确认: required` — interface/contract surface,
  refactor / behavior change, cross-component / cross-repo contract — set by
  task-splitter; AI feature-detection as fallback). Mechanical cards (DTO / channel
  beans / config / docs) skip.
- Confirmation scope (F refinement): this confirmation is **non-auto-pass in the
  user-authorized development stage** — for actual implementation (authorized
  development), present the method-granularity summary and wait for user
  confirmation BEFORE committing (P50 as-is). In the **inference stage** (Phase
  1/2 planning, investigation, self-checks), the AI's self-checks (P49,
  method-granularity analysis, reuse verification) are **internal auto-pass** —
  they do NOT create user confirmation round-trips (inference must not be slowed
  by confirmation overhead).
- Present the implementation method-granularity summary and wait for user
  confirmation before committing:
  - new/changed methods + signatures
  - return granularity & failure-branch representation (P49 self-check applied)
  - resource/error semantics (refactor class)
  - reuse-decision execution (per plan reuse scan; any bypass flagged)
  - deviations vs the confirmed plan (plan-level deviations surface as L2 stop-confirm)
  - gate completion (Runner `decision` / `exit` / per-gate `execution_status`) + unit test results

- Language: confirm in system locale (config/menu.yaml); outcome logged. <!-- @keep -->

Required:

- Follow Specification
- Follow Applied Standards
- Follow Contracts

Never:

- Expand Scope
- Modify Specification
- Modify Contract

---

## Review Independence (hard rule)

Implementation and review never share a session. The canonical contract is
`templates/runtime/runtime-review.md` → `# Review Independence (hard gate)`; this
section binds it to the develop lifecycle.

- **No self-review.** The review verdict is produced in a **separate
  session/subagent**. A review started in the authoring session is void: stop and
  open an independent session (delegation unavailable → report to the user, do not
  review yourself).
- **Reviewer input whitelist.** Contract/Task Card + diff (and reviewed SHA) + raw
  evidence produced by a separate process (command / gate output) + the files
  needed to judge the diff. The developer's own narrative, chat summary or
  completion report is **not** evidence — presenting it as the review input is a
  violation (verdict `UNDETERMINED`).
- **State gate on completion.** `review_state ∈ pending | in_progress | passed |
  needs_revision | rejected`. A task may be marked complete only with
  `review_state = passed`; `pending` / `in_progress` allow neither completion nor
  advance. `needs_revision` → return to Phase 3 (fix) with `round + 1`; never mark
  the card complete and never advance to verify. `rejected` → stop and escalate to
  the user.
- **Revision cap.** 2 rounds per task (`round` 0 = first review, 1–2 = re-review);
  a further `needs_revision` stops the loop and escalates with all rounds'
  findings — no auto-approval.
- **Evidence.** The review session closes with exactly one `review_completed` event
  (`python3 tools/run-log.py review-completed ...`, fields and env gate per
  runtime-review.md Rule 4); outside a run nothing is written.

## Reflection

Before declaring completion, execute Reflection according to governance/REFLECTION_RULES.md.

Evaluate:

1. Simpler implementation possible?
2. Code duplication introduced?
3. Standards violated?
4. Over-engineering present?
5. Anything incomplete?

Record the Reflection Report in the Completion output.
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

---

# Outputs

Generate:

- Implementation changes (code and documentation)
- Test results
- Updated Task Card (Completion Definition + Code Quality Checks + Acceptance Criteria all [x])
- Task item status flips locate the definition line by C-ID (`(C-nn) [type]`): flip the bracket only — never the description; zero/multiple matches or a malformed line → stop and report (rule SSOT: tasks-template.md frozen block).
- Updated Workspace Context
- Completion Report
- **Location**: code → `projects/<service-id>/`; Completion Report + Test results →
  `workspaces/<project-id>/openspec/changes/<change-id>/completion-reports/`;
  updated Workspace Context → `workspaces/<project-id>/contexts/`;
  Task Card → `workspaces/<project-id>/openspec/changes/<change-id>/tasks/cards/<task-id>.md`

## Phase 4 — Completion

Before reporting completion, run the P79 judgment — never self-assess: <!-- @keep -->
- Run `ai-system/tools/aic-invoke.py --capability contract-eval` exactly as this Phase's full section specifies; take every argument from this run's artifacts and never invent ids or paths. <!-- @keep -->
- Judge from the exit code and machine record only: not run, failed, missing evidence, or `undetermined` must never be reported as `completed`. <!-- @keep -->
- Record the exact command and the resulting verdict in the Completion Report; no recorded verdict = not run. <!-- @keep -->
- Verdict semantics stay single-sourced in P79 Result Contract V1 (`reports/proposals/P79-CONTRACT-EVALUATOR-V1.md`); never restate or reinterpret them. <!-- @keep -->

Verify:

- Task Card updated (Completion Definition + Code Quality Checks + Acceptance Criteria all [x])
- Task item status flips locate the definition line by C-ID (`(C-nn) [type]`): flip the bracket only — never the description; zero/multiple matches or a malformed line → stop and report (rule SSOT: tasks-template.md frozen block).
- Workspace Context updated
- Completion Report generated

Completion judgment (P79 Contract Evaluator) — the only judgment for this Phase.
Run it **once** per Phase 4 attempt, with all arguments explicit (never derived):

```
python3 ai-system/tools/aic-invoke.py --capability contract-eval \
    --project <project-id> --change <change-id> --task <task-id> \
    --workflow develop --phase 4 \
    --src <source-root> [--src <source-root> ...]
```

`--src` is **repeatable** and takes the same resolved source roots Stage 6 used (multi-module
worktrees pass one per module). Phase 4's criterion is a **conjunction** that includes the
*gate set passing on those source roots* — omitting `--src` therefore does not "skip a check",
it makes the verdict `undetermined` (`source-scope-unresolved`). If the source roots cannot be
resolved, that is a finding to report and stop on: **never** drop `--src` and then declare the
Phase complete.

Consume the envelope's `status` and the process exit code:

| exit | envelope status | meaning | action |
|---|---|---|---|
| `0` | `completed` | the criterion is satisfied | continue |
| `1` | `not-satisfied` / `undetermined` | not `completed` | distinguish from the audit record; **never** treat as satisfied |
| `2` | `rejected` / `execution-failed` | the entry or evaluator itself failed | stop and report; do not proceed |

The envelope's `result` field carries the evaluator audit record; `classification` is the raw
machine classification. The machine source stays the audit record, and the exit code alone
never decides the verdict (`1` covers both not-satisfied and undetermined). On `exit 1` the
verdict comes from the machine record, never from parsing stdout.
The record is `<workspace-root>/metrics/by-machine/<machine-id>/contract-eval.jsonl`
(`<workspace-root>` = the directory that holds `workspaces/`, i.e. the value printed by the
snippet below — not the project workspace); resolve its path through the SSOT rather than
re-deriving it:

```
python3 -c "import sys,platform,pathlib;sys.path.insert(0,'ai-system/tools');from runtime_state import workspace_root;print(workspace_root()/'metrics'/'by-machine'/(platform.node() or 'unknown-host')/'contract-eval.jsonl')"
```

Read the last record and act on its `verdict`:

- `not-satisfied` — the criterion is genuinely not met (e.g. `report-missing`): produce the Completion Report, then re-run this step.
- `undetermined` — the evaluator could not judge (unresolvable inputs or source roots, criterion / task-card problem, gate machinery that did not complete, or the record could not be written): **not a pass**; report the evidence type and stop.
- no new record (an input or criterion rejection writes none), or the last record's `project`/`change`/`task`/`phase`/`workflow` do not match this run: treat as `undetermined` — the judgment cannot be attributed to this run — and stop.

What the criterion actually asserts (shapes stay single-sourced in
`tools/contract-eval.py` ⇒ `_CRITERIA`; the logic is **not** restated here): Phase 4 is a
conjunction of three legs — Completion Report exists, Task Card has no unchecked Code Work
item, and the gate set passes on the given source roots. When it holds, the decisive evidence
carries a `card_scope` field, and the two values are **not** equivalent:

- `code-work-axis` — the card declares its Code Work axis and nothing in it is unchecked
  (strong evidence; External Work items legitimately stay open).
- `all-checkboxes` — the card has no axis marker, so the only provable fact is "no unchecked box
  anywhere" (weaker evidence, typical of historical cards). Report it **as weak evidence**;
  never describe it as equivalent to `code-work-axis`.

Known limitation that survives (the report leg still asserts only that the report **file exists**,
so a report produced by an earlier run also reads as `completed`): do not present `completed` as
proof that *this* run produced the report. Record in the diagnostic log: the report path, its
mtime, this run's start time, and whether `mtime >= run start`. Flag a report older than the
run; do not reinterpret the verdict to compensate for it. Do not invent or infer evidence of any
kind, and never offer another task's artifacts as this task's evidence.

Notification point (task.completed): after the Completion Report is generated, run `ai-notify task.completed "<change-id>" "<one-line change summary>"`. <!-- @keep -->

Return Completion Report.

When committing, record the commit SHA(s) and add an `Aic-Run-Id: <run_id>` trailer from `python3 ai-system/tools/run-log.py trailer`.

**Reply shape** (Output Discipline — `standards/common/output-discipline.md`):
report only **Changed / Verified / Blocked / Uncertainty**, each one line; do **not** restate the
Task Card, the plan, or raw tool output — those already live in the Completion Report and the
diagnostic log. Do not drop evidence, verification results or risks: shorten the reply, never the facts.
