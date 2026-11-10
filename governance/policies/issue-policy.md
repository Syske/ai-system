# Issue Policy

Defines the contract for **Issues**: how defects discovered during routine runs
are recorded, tracked, and closed. The trigger rule (when a run must record an
issue) lives in `AI_OPERATING_RULES.md` — **Issue Capture** section (single
source of truth); this file is the single source of truth for the record
contract, the status model, the authorization rules, and the registration
procedure. The two documents are loaded together just-in-time and do not
restate each other.

| Field | Value |
|---|---|
| Status | Active |
| Type | Policy (record contract + authorization) |

Issues are **records of problems**. They are not tasks, not fixes, not gate
results, and not proposals. Registering an issue changes neither the current
task's scope nor any gate outcome (P88 ruling, 2026-10-14).

## 1. Definition and Scope

**Issue Capture** is a cross-workflow capability — not a workflow, not a phase.
Any workflow (develop / review / verify / change-impact / prepare / ...) may
raise an issue during a run. Capture is responsible for problem recognition,
evidence collection, deduplication, and registration. Fixing, verification, and
closure belong to later runs, according to the registered disposition. Capture
never expands the current task's implementation scope.

An **issue** is a defect with:

- verifiable evidence (file:line, command output, run/report pointer), and
- tracking value beyond the current run, and
- independence from the current task's scope (it is not a current-task
  implementation adjustment).

Not issues: in-task implementation adjustments (AIR L1/L2/L3); single-point
in-place fixes (proposal-policy §1.1); design decisions needing review
(P-proposal); review findings without evidence (dropped in-session per
runtime-review discipline).

## 2. Record Contract (frozen 2026-10-14)

**Registry**: `reports/ISSUES.md` — one file, one logical record set, Git as
the fact source. Not split per workflow; not a database; no separate service.
A record's **origin** is carried by `source` and its **ownership** by `target`
— one field never carries both meanings.

Each entry is a section (the heading format is machine-parsed):

```markdown
## ISSUE-<YYYYMMDD>-<NN> — <symptom>

| Field | Value |
|---|---|
| Status | open |
| Disposition | - |
| Source | <workflow> (<run/report pointer>) |
| Evidence | <file:line / command + observed output / report pointer> |
| Target | <type>: <name> |
| Boundary | <what the fix must not touch> |
| Acceptance | <observable closure condition> |
| Gate Baseline | <gate name + result at registration> |
```

The ten fields:

| Field | Meaning | Rule |
|---|---|---|
| `id` | Stable identifier | `ISSUE-<YYYYMMDD>-<NN>` (discovery date; `NN` two digits per date). Never changes |
| `title` | One-line symptom | Heading text after the em dash; concise |
| `status` | Workflow position | `open` / `triaged` / `fixing` / `fixed` / `wontfix` / `duplicate` |
| `disposition` | Triage result | `-` while `open`; then `fix-now` / `dispatch` / `defer` / `accept-risk` |
| `source` | Where it was found | Workflow + run pointer (report / log / commit). Pointers follow the **unified reference frame** (P91): written from the ai-workspace root, keeping the top-level prefix (`ai-system/`, `workspaces/`, `outputs/`, `logs/` …; `outputs/` stays valid for historical records — frozen) |
| `evidence` | Verifiable facts | file:line, command + observed output, report pointer. **No evidence, no record**. Same unified frame as `source`; **code evidence must identify its repository + checkout locator** — the complete form is repository + commit (P91 §9.1) |
| `target` | What it belongs to | Concrete object: `project:` / `service:` / `component:` / `docs:` / `tooling:` / `other:` + name. **Never fabricate** — if ownership cannot be determined, do not register (keep the draft) |
| `boundary` | Fix scope fence | What the fix must not touch |
| `acceptance` | Closure condition | Observable condition that counts as fixed |
| `gate_baseline` | Gate state at registration | e.g. `check.py PASS @ <commit>` |

`source` example: `review (logs/review-20261014-140210.md)`.
`target` examples: `project: <project-id>`, `service: aic-cli`,
`component: tools/proposal-audit.py`, `tooling: cli/tests`.

Changing the record format, the status vocabulary, or the disposition
vocabulary is a contract change (P-proposal), not a formatting choice.

## 3. Status × Disposition

`status` records the workflow position; `disposition` records how the issue
will be handled. The two are orthogonal — the same `stage × outcome`
discipline frozen for Gate V1.

| Transition | Condition |
|---|---|
| `open → triaged` | Triage assigns a `disposition` (maintain run or user) |
| `triaged → fixing` | **Repair gate**: user confirmation, or maintain triage. Registration does NOT imply this transition |
| `fixing → fixed` | **Closing discipline**: the entry gains a fix reference (commit hash / report pointer). No reference, no `fixed` |
| any → `wontfix` | Explicit decision with a one-line rationale (accepting a defect is a legal outcome) |
| any → `duplicate` | Link to the canonical entry (`Duplicate of ISSUE-...`) |

- `defer` keeps the issue in `triaged`; it is re-evaluated at review.
- No auto-expiry, no auto-close. An issue stays until explicitly moved.

## 4. Registration vs Repair Authorization

Auto-registration is a **constrained recording operation** — it is never
authorization to proceed with any work (P88 ruling ③, 2026-10-14).

| Condition | Registration | Repair authorization |
|---|---|---|
| Evidence sufficient, no duplicate found, policy satisfied | auto-register | not granted |
| Suspected duplicate (including similarity not mechanically confirmable) | link as suspected, or escalate to human confirmation | not granted |
| Evidence insufficient, or ownership (`target`) undetermined | keep as draft (not written to the registry) | not granted |
| Blocking defect in the current task | may register; handle per the workflow's existing blocking contract | per that original contract |
| Ordinary off-scope issue | auto-register when conditions are met | current task boundary kept |

**Dedup semantics**: absence of an exact-title match is not proof that no
issue exists. Similarity that cannot be mechanically confirmed → link or
escalate; never create a duplicate record for the sake of automation.

**Blocking defects**: a defect that threatens the current task's correctness or
release safety is handled by the existing blocking contract first; registration
is additional and is never a substitute for fixing or verification.

## 5. Registration Procedure

1. **Draft** — build the entry with all ten fields (evidence first).
2. **Dedup** — search `reports/ISSUES.md` (titles, evidence pointers, target):
   exact match → link; suspected → link or escalate; none → continue.
3. **Validate** — all fields present and legal; `id` unique; `source` /
   `evidence` point at real artifacts and resolve under the unified reference
   frame; **code evidence carries a complete locator** (P91 §9.1 — repository
   + commit as the complete form; graded output: valid / insufficient / violation);
   `target` concrete, not fabricated.
4. **Write** — append the entry to `reports/ISSUES.md`; note the registration
   in the run's diagnostic log.
5. **Failure diagnostics** — a failed step must not silently drop the draft:
   keep it (run report / diagnostic log), state which step failed and why, and
   escalate to human confirmation. Registration failures are visible.

## 6. Boundaries

| Adjacent mechanism | Boundary |
|---|---|
| Task Card / OpenSpec change | An issue is not a task or a change request. Structural fixes need design decisions → escalate to a P-proposal. No automatic conversion in either direction |
| Review Finding | Findings are in-session and dropped without evidence. Becoming an issue requires the full record contract (evidence + ten fields) |
| Gate Result / Gate Registry | Zero interaction: registration changes no gate outcome; no "gate failed → auto-create issue". The Issue Registry is not the Gate Registry; gate configuration is never mixed into issue records |
| Workflow Report | Reports are narrative outputs; a draft may live in a report, but tracking lives only in `reports/ISSUES.md` |
| P-proposal (proposal-policy) | Proposal = design decision request; issue = defect record. Escalate when structure or contract is involved |
| Experience candidates (memory layer) | Experience is not a defect: experience goes to the memory inbox, defects to ISSUES.md; no cross-conversion |
| Diagnostic log | Machine-local run records; issues are repository-tracked artifacts |

## 7. Maintenance Discipline

- **Consumption**: maintain runs re-triage open issues; `proposal-audit`
  reports an unclosed-issue count section — a report enhancement, not a gate,
  not a KPI, and not comparable with proposal counts, gate results, or
  severity.
- **Status changes leave one line of rationale** (date + reason) in the entry.
- **Closure discipline**: `fixed` requires the fix reference in the entry.
  The known rot pattern is "fixed but never closed" (P79 appendix III → commit
  `0ef9477`, closed only 2026-10-14).

## 8. Enforcement

| Check | Where | Nature |
|---|---|---|
| `reports/ISSUES.md` is a standing index file, exempt from the reports ownership-pattern gate | `tools/checks/reports_scope.py` | structural |
| Unclosed-issue count (mechanical, per-status list) | `tools/proposal-audit.py` output | report enhancement — no gate verdict changes |
| `source` / `evidence` pointer frame and locator completeness in `reports/ISSUES.md` — graded (valid / insufficient / violation); uncovered / undecidable are separate diagnostic counts | read-only check aggregated by `tools/check.py` (P91) | structural |
| Registration / closure discipline | maintain review | manual policy review |

## 9. Reference

- `AI_OPERATING_RULES.md` — Issue Capture section (trigger; single source)
- `governance/policies/proposal-policy.md` — §1.1 sizing triage, §6 reports
  index & ownership discipline
- `OPERATIONS.md` §12 — Change Management (escalation path)
- `reports/proposals/P88-ISSUES-MECHANISM.md` — design rulings (2026-10-14)
- `reports/proposals/P91-ISSUE-POINTER-REFERENCE-FRAME.md` — pointer reference
  frame ruling (2026-10-14; §9 frozen judgment rules: four states, Git
  verification boundary, command boundary, uncovered/undecidable counts)
