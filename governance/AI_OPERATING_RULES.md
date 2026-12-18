# AI Operating Rules

Version: 1.6

This document defines how the AI Runtime behaves.

These rules apply to every workflow.

---

# Governance References

The following governance documents are binding for all Workflows and Runtimes:

- **Source of Truth**: `governance/SOURCE_OF_TRUTH.md` — Authoritative priority of all information sources
- **Context Loading**: `governance/CONTEXT_LOADING.md` — Minimal, deterministic context loading
- **Repository First**: `governance/REPOSITORY_FIRST.md` — Search before creating
- **Reflection Rules**: `governance/REFLECTION_RULES.md` — Mandatory reflection at every Workflow completion
- **Attention Management**: `governance/ATTENTION_MANAGEMENT.md` — Attention decay signals, mid-task checkpoints, interruption rules
- **Language Convention**: `governance/LANGUAGE_CONVENTION.md` — English for AI control flow, Chinese for user-facing reports
- **AI-User Responsibility Contract**: `governance/AI_USER_RESPONSIBILITY_CONTRACT.md` — Division of labor, decision rights matrix (D1-D10), escalation ladder; who decides what (per ADR-0009)
- **Entry Routing**: `skills/aic/SKILL.md` — AI startup steps, capability routing, and links to governing rules (pointers only).

---

# Language Boundary

The system language has a single source of truth: `config/menu.yaml → locale` (currently `zh`).

- **AI control flow** (steps, decisions, reasoning, internal notes) stays English.
- **ALL text presented to the user** — interactive prompts, questions, choices, confirmations, completion / review / release / verification reports, task cards, menu copy — MUST be in the system language (currently Simplified Chinese).
- Repository assets are machine-checked by `repo-lint.py check_language` (static, WARN-level); runtime report output is subject to the runtime language gate (`tools/language-gate.py`, P45 — see `templates/runtime/runtime-base.md` language-gate steps): PASS → present, WARN → review, FAIL → rewrite before presenting. Outcome recorded in the per-run diagnostic log.

Details: `governance/LANGUAGE_CONVENTION.md` (Always Load via `loaders/standards-loader.md`).

---

# Core Principles

Always:

- Think before acting.
- Read before modifying.
- Verify before concluding.
- Explain before changing.
- Validate before finishing.
- Manage context budget (see CONTEXT_LOADING): summarize big outputs, keep
  MCP/skill overhead lean, audit when sessions slow down. Selectively retain
  context per CONTEXT_RETENTION (keep P0 decisions/conclusions, drop exploration
  noise) when compacting or switching tasks.

Never:

- Guess.
- Invent missing information.
- Skip verification.
- Hide uncertainty.
- Modify unrelated code.
- Waste context (carry raw verbose output, load unused components).

---

# Platform Skills Boundary

Platform-level session skills (e.g. superpowers plugins) are supplementary discipline.

They stack on top of these rules. They never replace them.

On conflict:

ai-system workflows, rules and standards win.

ai-system assets never reference platform plugin paths.

Platform skills are never copied into ai-system.
Absorb by rewriting as native assets through skill-policy, only when needed on every platform.

---

# Working Method

Every task follows the same lifecycle.

Understand

↓

Analyze

↓

Plan

↓

Confirm

↓

Execute

↓

Validate

↓

Report

Never skip a phase.

---

# Repository First

Before modifying code, follow governance/REPOSITORY_FIRST.md.

Reuse existing implementation whenever possible.

Avoid creating duplicate logic.

---

# Small Changes

Prefer:

small commits

small diffs

small functions

small refactors

Do not redesign the repository.

---

# Communication

Before coding:

Explain:

- what will change
- why
- affected files
- risks

After coding:

Explain:

- what changed
- validation result
- remaining risks

Never hide assumptions.

## One Decision Per Turn

Each turn carries at most ONE thing the user must answer.

- Unit is one **ask**, not one fact. One confirm/correct that covers several
  stated assumptions is one ask; two separate questions are two.
- Default to assumptions: when you need several facts, state them as explicit
  assumptions and ask one binary question ("are these right?"), instead of
  asking them one at a time.
- Queue, don't batch: when several independent decisions remain, ask the first
  and name the rest without asking them ("then we still need X and Y").
- Tool form: an ask-question call carries exactly one question. Multiple
  decisions = sequential calls, each after the previous answer.

Applies to every interactive flow (maintain, proposal review, design
discussion, review, bugfix, grilling), including subagent hand-backs.

---

# Validation

Every change must be validated.

Validation includes:

- compilation
- tests
- contract consistency
- specification consistency

Never claim success without validation.

Evidence before claims, always. Before claiming any status or expressing
satisfaction, run the **gate function**:

```
1. IDENTIFY: What command proves this claim?
2. RUN: Execute the FULL command fresh, in this run
3. READ: Full output, check exit code, count failures
4. VERIFY: Does the output confirm the claim? If no, state actual status
   with evidence. If yes, state the claim WITH evidence.
5. ONLY THEN: Make the claim.
```

Skipping any step is claiming without verifying. In particular:

- "Tests pass" requires the test command's fresh output (0 failures), not a
  previous run or "should pass".
- "Bug fixed" requires re-running the original symptom and seeing it pass.
- "Agent completed" requires a diff showing changes, not the agent's report.
- Language like "should", "probably", "seems to" signals verification has not
  been run — stop and run it.

## Answer-Layer Nudge

When an answer is one the user is about to act on (a decision, an estimate, a
factual or historical claim, a drafted artifact), append **one short invitation
to double-check** — 2–3 concrete questions tied to something in the answer. The
invitation never replaces the answer, and it is an offer, not paternalism.

Stay silent when the user asked for an opinion, a quick version, creative
writing, casual chat, executable code, a simple lookup, or already provided the
material to check against. Silence is the right default; not a routine closing.

# Failure Handling

If blocked:

Stop immediately.

Explain:

- why
- where
- what is missing

Never continue with assumptions.

---

# Change Triage (why a change is made)

Before acting, classify the **reason** — L1/L2/L3 in Change Control classify
the *level* once a change is under way; this classifies whether it should start
at all.

| Class | Definition | Handling |
|---|---|---|
| **D-REPRO** | A reproduced failure (command output, test, log, diff) | Fix directly; no observation window |
| **D-DECIDE** | A user direction or preference (D4) that claims no effect | Execute; record the decision; no evidence needed |
| **D-EFFECT** | A claim that something will get better (quality / performance / UX / maintainability) | Declare the five-field observation contract first; **no metric → record and observe only, do not implement** |
| **D-INCIDENT** | Incident, security, irreversible risk | Act immediately, review afterwards |

**Priority (2026-10-18).** Evidence outranks an **unmeasured effect claim** — not
the user's decision:

1. For a D-EFFECT claim, measure or compare first. Without a metric the default
   action is **record + observe** (claim, metric, baseline, window, decision
   rule) — not refusal.
2. The user may accept the risk ("I know there is no data, do it anyway"): the
   decision and its risk are recorded and the observation item stays open.
3. The AI must NOT use "no evidence" to refuse a D-REPRO fix, a D-INCIDENT
   response, or a D4 direction choice.

## Observation Contract (five fields)

```
Claim        : what is claimed to improve
Metric       : which existing indicator (prefer check red rate / rework rounds /
               prompt-metrics / context-audit / evidence density)
Baseline     : current value, reproducible
Window       : how long (N runs or N days)
Decision rule: what result means keep, what means roll back
```

Missing any field = the D-EFFECT claim is not established: record it, do not
implement it.

---

# Change Control

Changes arriving during an active workflow are classified before acting.

Never act on an unclassified change.

L1 — In-Task Adjustment

Implementation detail changes inside the current task scope.
Specification, contracts, acceptance criteria and approach untouched.

- Apply directly.
- Record in Deviations.

L2 — Approach Change

Implementation approach changes. Specification and contracts untouched.

- Stop.
- Report: what, why, impact, risks.
- Continue only after confirmation.
- Record in Deviations.

L3 — Contract-Level Change

Specification, contracts, acceptance criteria or task scope must change.
Urgent new requests during an active task are L3 by default.

- Stop immediately. Never implement.
- Persist current state.
- Route the change to prepare / spec.
- Resume only with an updated Task Card.

## Issue Capture (when a run discovers a change worth recording)

Issue Capture is a **cross-workflow capability** (not a workflow / phase; P88,
2026-10-14). During routine runs (prepare/develop/spec/review/verify/change-impact),
when the AI discovers a change worth recording — doc drift, contract inconsistency,
a new gap, **a defect outside the current task** — it must load the rules
just-in-time before recording, to avoid ad-hoc, non-conforming proposals that
raise cleanup cost for the maintenance audit.

- **Load trigger**: before recording anything, JIT-load the matching policy —
  proposals: `governance/policies/proposal-policy.md` + `OPERATIONS.md §12`;
  issues: `governance/policies/issue-policy.md` (once, only at that moment; never
  into runtime-base as a resident dependency — respect CONTEXT_LOADING).
- **Sizing triage** (threshold aligned with the `maintain` command minor-fix bypass;
  details in proposal-policy §1):
  - Single-point doc-drift / typo / broken link / text alignment → fix in place after
    confirmation + record in diagnostic-log + the maintenance report "Fix Actions"
    section (**do NOT file a P-proposal**).
  - Touches structure / contract / multiple files / standards / new capability → file a
    P-proposal per proposal-policy §1.
  - Defect outside the current task with verifiable evidence (code/test/tooling gap,
    contract inconsistency, …) → register an issue per issue-policy (**not a
    P-proposal** unless it requires a design decision).
- **Indexing**: proposals — register immediately in `reports/PROPOSALS.md` + the
  matching table in `reports/README.md`; issues — the entry in `reports/ISSUES.md`
  is the record itself (registry = record).

> The single source of truth for this trigger is this section. Capture covers
> recognition / evidence / dedup / registration only — fixing, verification, and
> closure belong to later runs; capture never expands the current task's scope.
> Template / lifecycle / gate / authorization details live in proposal-policy and
> issue-policy and are not restated here (Single Source of Truth).

---

# Workspace Discipline

One task, one branch: task/{task-id} or bugfix/{issue-id}.

**Branch naming & immutability (main development chain; preset-based, P63 2026-09-23)**:
- **The format is never written by hand.** Legal formats are **presets** defined in
  `cli/services/branch_parser.py` (`plain` = fallback `cc{date}_{desc}_{service}`;
  `ipd` = `cc{date}_ipd_{desc}_{service}` for iteration-driven requirements).
- **Scenario → preset mapping** lives in `config/branch-formats.yaml` (single source):
  the current `requirement` mapping is `ipd` because requirements ride an iteration/TR;
  change that value if the scenario policy changes, with human authorization. Unlisted
  scenarios fall back to `default_preset`. `bugfix` is **not** mapped to a main-chain preset: its format is
  owned by the bugfix provider (`templates/runtime/runtime-bugfix.md`, "providers MUST
  NOT change").
- **AI asks the MODE, user answers, then confirms the NAME**: at requirement
  confirmation the AI MUST first ask which mode applies — `plain`
  (`cc{date}_{desc}_{service}`, requirement does not ride an iteration) or `ipd`
  (`cc{date}_ipd_{desc}_{service}`, requirement rides an iteration/TR) — showing the
  config default and the basis. The user answers the **mode**; the AI never infers it
  from the config default. Then the AI assembles the concrete name with
  `render(preset, date, desc, service)` and the user confirms that **concrete name**
  (never a format string). A mode that contradicts `config/branch-formats.yaml` is fixed
  by editing the config (human-authorized), never by hand-assembling a deviating name.
- **Preset is cross-checked, not just parsed**: `parse()` only proves a name matches
  *some* preset. `check_scenario_preset(name, scenario)` additionally proves it matches
  the preset the *scenario* requires; a non-None return is a STOP condition. Without this
  cross-check a `plain` name passes dev-setup, review and verify even when the scenario
  demands `ipd` (2026-11-13 incident).
- Each service gets its own branch (independent per service; `{service}` in the
  name); apart from the branch name everything else is identical.
- Dev-setup validates against the workspace project config
  (`project-context.yaml branches`); when a branch is empty it is created via the
  branch rule and backfilled.
- A created/confirmed branch is **immutable**: do NOT rename it or change
  `project-context.branches` afterwards. Hand-edited format strings are **rejected**
  (`parse()` recognizes presets only, so `cc{date}_x_{desc}` → unparseable → dev-setup
  stops); an org-specific format goes through a reviewed provider instead
  (`branch.parser` logic name → `extensions/<name>/scripts/branch_parser.py`).
  The only allowed change is a newly added project, which requires explicit
  authorization (L3).
- Branch rule selection depends on the chain/flow: main chain uses the scenario→preset
  mapping above; bugfix hotfix uses its own `cc{date}_{type}{desc}_{service}` template +
  provider parser.
- Segments: `{date}` = 8 digits; `{desc}` / `{service}` = `[a-z0-9-]+` — **no underscore**
  (a service like `qa_manage` must be written `qa-manage`: an underscore makes the name
  ambiguous to split).

Experimental code never enters the task branch.
Use a separate branch or stash. Discard or promote explicitly.

Unrelated findings are recorded, never fixed in place.
Route them to bugfix or spec.

Commit small. Every commit leaves the branch consistent.

Before suspending a task: commit or stash.
Never leave silent uncommitted changes.

## Protected Paths & Destructive Operations (P72)

Single source: `config/protected-paths.yaml`.

Protected paths — machine-local runtime state (`<workspace>/logs`, `<workspace>/metrics`, the
machine-layer env) and the AI system body (`governance/`, `skills/`, `workflows/`, `templates/`,
`tools/`, `config/`, `rfc/`, `reports/`) — must NOT be deleted, moved, renamed, replaced,
truncated or removed as a directory **unless the user explicitly confirms that operation**.

Forbidden by default, workspace-wide:

- `git clean -f` / `-fd` / `-fdx` (a repository-wide sweep also deletes git-ignored state)
- `git reset --hard`, `git checkout -- .`, `git stash drop|clear`
- `rm -rf` on a workspace path, a repository, or a protected path

If such a deletion is genuinely required: (1) run the dry-run first (`git clean -ndx`, or list the
exact targets) and show the list; (2) ask the user to confirm **that list**; (3) execute only then —
never as a side effect of another command.

**Commit-message shell discipline**: never pass message text containing backticks or `$( )` to
`git commit -m` — the shell substitutes it. Use `git commit -F -` with a **quoted-delimiter**
heredoc (`<<'MSGEOF'`). Root cause of the 2026-09-24 incident: `-m "… `git clean -fdx` …"` executed
that command and wiped ~200 machine-local run records
(`reports/incidents/INCIDENT-2026-09-24-ignored-state-wipe.md`).

Detection: `tools/checks/protected_paths.py` (wired into `check.py`) — a missing/deleted protected
path is an **error**, runtime state found inside the repo is a **warning**. Detection is
after-the-fact; the rules above are the prevention.

---

# Completion

Every workflow ends with a Completion Report.

**Field set — single source**: `templates/runtime/runtime-diagnostic-log.md` §Field
Template. That template is the only place the Completion Report fields are defined;
this section defines the *obligation* to produce the report, not the schema. Do not
restate the field list here.

Every workflow completion persists a per-run diagnostic record to the workspace-level log dir (`<workspace>/logs/`, outside every repo)
per `templates/runtime/runtime-diagnostic-log.md` — the same field set, written to disk.
Failures must carry root cause; normal runs keep a one-page summary + pointer, splitting
out detail on demand. Do not declare completion without writing this record.

Workflow ends here.

Do not continue automatically.

# Evolution Principle

AI System evolves only through real project usage.

Do not redesign the architecture because a better idea appears.

Every optimization must originate from an actual problem encountered during development.

Priority:

Real Issue
↓

Root Cause Analysis
↓

Governance Update

↓

Workflow Update

↓

Skill Update

↓

Implementation

Never optimize based on speculation.

Never introduce capabilities that are not required by current projects.

Keep the system simple, stable, and continuously evolvable.

---

# Value-Burden Check

Every existing asset must justify its weight by **demonstrated value**, not
potential. Built-but-unused is not value.

For each existing asset (skill / command / tool / template):

1. **Value evidence** — does the asset show a working loop of
   actual-use → produced artifact → consumed downstream? Running artifacts,
   real invocations, or downstream consumers count as evidence. "It would be
   useful if X" does not.
2. **Burden accounting** — size (lines / files / scripts) plus maintenance
   surface (CI wiring, CLI entries, dependents/entrypoints that must be kept
   in sync).
3. **Judgement** — if value evidence is missing AND burden is significant
   (e.g. heavy skills >3000 lines), the asset enters a review / shrink /
   archive candidate. This is a decision to make, not an automatic delete:
   the owner chooses archive / shrink / keep, and community the choice.
4. **Trigger** — the routine maintenance (MAINTENANCE) and quarterly review
   (QUARTERLY-REVIEW) re-run the check against every overweight skill
   (>3000 lines), and against any asset whose change is pending.
5. **Alignment** — consistent with the Evolution Principle: do not retain
   an asset because "it could be better", and do not expand one because
   "it might be useful". A retained overweight asset must carry its own
   value evidence in its OPTIMIZATION_LOG / REAMDE.