# Proposal Policy

Defines the format, maintenance process, and gates for ai-system change
proposals (`reports/P*.md`).

## 1. Proposal Format (Required Template)

Every proposal `reports/P<number>-<topic>.md` must contain the following header
table and sections:

```markdown
# Change Proposal: P<number> — <topic>

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural (...) / Fix / Doc |
| Author | AI Maintainer |
| Created | YYYY-MM-DD |
| Reference | Trigger source (e.g. F#/S# from a MAINTENANCE-… report; user request) |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem        # Current issue / gap
## 2. Root-Cause     # Root-cause analysis (if applicable)
## 3. Options        # At least two options compared (incl. Recommended)
## 4. Recommendation # Recommended option + rationale
## 5. Proposed Changes  # Concrete change list
## 6. Validation Plan   # How to validate
## 7. Risks             # Risks and mitigation

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | YYYY-MM-DD |

---

## Implementation Record (YYYY-MM-DD)   # appended after implementation

Applied per approval (OPERATIONS §12 → Implement → Validate):
1. … (concrete changes)
**Validation**: check.py / repo-lint / path-audit result
```

- Section order is fixed (1 Problem → 7 Risks).
- `Status`, `Review Log`, and `Implementation Record` are machine-readable fields
  (parsed by proposal-audit).
- After the Review Log records a decision, `Status` MUST be updated to the
  corresponding state (see §2) and `reports/PROPOSALS.md` index synced.

---

### 1.1 Sizing Triage

When a routine run discovers a change worth recording, triage by impact surface
(trigger rule: see the **Issue Capture** section in `AI_OPERATING_RULES` — before
recording, JIT-load per lane: proposals load this file + OPERATIONS §12; issues
load `issue-policy.md`).

| Category | Criterion | Handling |
|---|---|---|
| In-place minor fix (L1, **no P-proposal**) | Single-point doc-drift / typo / broken link / text alignment; does NOT touch structure/contract/multiple files/standards/new capability | Fix in place after confirmation + record in diagnostic-log + the maintenance report "Fix Actions" section |
| Issue (per `issue-policy.md`, **no P-proposal** unless a design decision is required) | Defect outside the current task with verifiable evidence (code/test/tooling gap, contract inconsistency); independent of the current task's scope | Register in `reports/ISSUES.md` per issue-policy — a record-only operation, never a repair authorization |
| Proposal (via §12) | Touches structure / contract / multiple files / standards / new capability | File a P-proposal per §1 template + register in PROPOSALS.md/README |

> Same threshold as the `maintain` command minor-fix bypass; this section is the
> single source of truth for it.
>
> **Retroactive evidence**: P32 (prepare workflow Outputs location, a single-line text
> alignment) belonged to the in-place minor-fix path but was filed as a full
> P-proposal — the typical over-processing that occurs when this triage rule is
> absent. Future cases of the same kind should take the in-place bypass.

## 1.2 External Practice Reference (MANDATORY)

> 立项前必须调研外部成熟方案与经验。**闭门造车与盲从是两类同等失败**：
> 前者重复已被解决的问题，后者把别人的结论脱离本系统实际照搬。

### 1.2.1 Where it goes

调研结论写入提案正文的 **§3.1 外部成熟实践**（置于 §3 Options 之前 ——
先有外部依据，再谈本系统的选项），含三部分，缺一不可：

| 部分 | 要求 |
|---|---|
| **采纳** | 外部做法 + **可查出处**（论文/会议/官方文档/成熟开源实现）+ 为什么适合本系统 |
| **不采纳** | **明确列出不采纳什么及理由**。空缺即视为未完成调研 —— 只写「我们采纳 X」而不写「我们不采纳 Y 且不采纳 Y」是本节最常见的失效形态 |
| **映射** | 外部方案落到本系统的哪一层、复用哪些既有机制、受什么既有约束限制（体量门禁、语言门禁、分层边界、存量豁免…） |

### 1.2.2 三条判据（评审与门禁的检查项）

1. **有出处** —— 结论须可追溯到具体来源，不接受「业界最佳实践」这类无源断言。
2. **有取舍** —— 必须写明不采纳的部分及理由。理由须具体（成本/前提不成立/已被证伪/与本系统约束冲突），
   不接受「不适合我们」这类空判。
3. **有映射** —— 必须指明落在哪一层、复用什么。若外部方案的前提在本系统不成立，
   须写出该前提是什么、本系统是否具备。

### 1.2.3 允许「无外部参考」，但须说明

确有内部独有问题的提案（如本仓自创机制、内部事故复盘）可无外部参考，
但必须在 §3.1 写明**为什么本问题在外部无对应实践**，不得留空。

### 1.2.4 「盲从」的具体禁止项

以下三类即使外部主流如此，也**不得直接照搬**，必须在 §3.1 给出针对本系统的理由：

- **与本系统分层边界冲突的机制**（把外部的执行层设计塞进 Runtime，或反之）。
- **前提在本系统不成立的外部结论**（外部数据来自不同规模/技术栈/流程的实践）。
- **引入无消费者的复杂度** —— 外部方案依赖的运行时（CI runner、branch protection 等）
  本系统未必具备；机制可借形，设施不可假设存在。

### 1.2.5 存量过渡

本节自 2026-10-13 起生效。存量提案（`Created` 早于该日）**不追溯**：
`proposal-audit` 仅对生效日之后创建的提案检查本节，且先以 **WARN** 起步，
经维护评审确认误报率可接受后再评估是否升级为 ERROR
（参照成熟实践的 warning → enforcing 分阶段收紧路径）。
## 2. Lifecycle

| State | Meaning | Trigger |
|---|---|---|
| `Proposed` | Filed, awaiting review | When a proposal is created |
| `Approved` | Review passed, awaiting implementation | After the Review Log records Approved; **Status should be synced** |
| `Rejected` | Review denied | After the Review Log records Rejected |
| `Implemented` | Implemented and validated | After appending an Implementation Record, Status is set to Implemented |
| `Archived` | Archived (not implemented) | When explicitly abandoned |

**Rules**:
- Status MUST be consistent with the Review Log / Implementation Record (gate-verified).
- Implemented proposals are not deleted; they are retained as history (the
  `PROPOSALS.md` status column is synced).

## 3. Process

1. **Discover issue**: a gap found in practice / during an audit → generate a
   proposal (§1 template).
2. **External practice research (MANDATORY, §1.2)**: 立项前调研外部成熟方案与经验，
   产出提案 **§3.1 外部成熟实践**（采纳 + 出处 / **不采纳 + 理由** / 落到本系统哪一层）。
   **闭门造车与盲从同等失败**：只写「业界最佳实践」而无源断言、或只写采纳而不写不采纳，
   均视为未完成本步。确无外部对应实践的，须说明原因，不得留空。
   **本步必须早于第 3 步** —— 依据会改变选项集合，在评审后才调研等于让评审基于残缺选项。
3. **Index registration**: add a row in `reports/PROPOSALS.md` (status Proposed).
4. **Review**: the user confirms direction (Approved / Rejected).
   评审时按 §1.2.2 三条判据核对：有出处 / 有取舍 / 有映射。

   **门禁 / 判据类提案另加五个检查维度**（2026-10-16 裁定采纳；源于 P96 事故：
   判据被改成了另一个东西，而全部验证依然通过 —— 详见
   `reports/proposals/P96-TASK-CARD-AXIS-TRIPWIRE-FREEZE-BASELINE.md` 批 2）：

   | 维度 | 评审要求 |
   |---|---|
   | **不变量** | 明确该门禁究竟要保护什么 —— **不以现有断言代替原始意图** |
   | **反例** | 验证「应当拒绝」**与**「应当允许」两类场景，不只验其一 |
   | **集合边界** | 若判据作用于集合，须核对**集合如何构成**、纳入与排除条件，而不只测单个元素 |
   | **语义等价性** | 修改判据后，确认它**仍表达原有不变量**（仅「仍会触发」不足） |
   | **提案闭环** | 按提案逐条核对实际实现 —— **不以测试通过代替承诺兑现** |

   **边界（重要）**：这是**评审纪律**，不是「每个测试都必须补五组用例」的要求。
   证据强度按规则的风险与复杂度选取，避免把「防止过度设计」本身变成过度设计。
   现在**不为此新建门禁或自动化**；若同类遗漏反复出现，再考虑自动化。
5. **Status update**: sync the proposal's Status + PROPOSALS.md.
6. **Implement**: OPERATIONS §12 (Analyze → Propose → Review → Approve → Implement
   → Validate).
7. **Record**: append an Implementation Record, Status → Implemented, sync
   PROPOSALS.md.
8. **Audit recycle**: every maintenance run executes `tools/proposal-audit.py`
   and evaluates leftovers (Proposed / unclosed action items; proposals filed
   since 2026-10-13 must carry §1.2).

## 4. Gate

`tools/proposal-audit.py` (wired into `tools/check.py` checks):

| Check | On failure |
|---|---|
| Proposal file must contain a `Status` field | ERROR |
| `Status` must be a legal value (Proposed/Approved/Rejected/Implemented/Archived) | ERROR |
| `Approved` but the Review Log has no Approved entry | WARN |
| `Implemented` but no Implementation Record | ERROR |
| `reports/PROPOSALS.md` index disagrees with the proposal file's Status | WARN |
| Leftovers exist (Proposed / unclosed `- [ ]` action items) | WARN (listed in the audit report) |
| **`Created` ≥ 2026-10-13 但缺 §1.2 外部实践（或未写明无外部参考的原因）** | **WARN**（生效日存量不追溯；先 WARN 后评估升级，见 §1.2.5） |

## 5. Reference

- OPERATIONS §12 (Change Management)
- AI_OPERATING_RULES (Evolution Principle / Minimal Change)

---

## 6. Reports Index Discipline

`reports/README.md` is the full classified index of reports
(proposals/maintenance/assessments/specs/migrations/analysis). All new reports
must be registered to prevent action items from going adrift:

| Report type | Registration location | Enforced |
|----------|----------|----------|
| Proposal P series | `PROPOSALS.md` (auto-verified by the gate) + README index | Required (proposal-audit ERROR/WARN) |
| MAINTENANCE / assessment / quarterly / spec / migration / analysis | `README.md` matching table | Required (proposal-audit WARN) |

**Rules**:

1. After writing a new report, register it **immediately** in the matching table
   (date / topic / file / leftover action items).
2. For reports with leftover action items, update that column in the index once
   closed.
3. The index files themselves (`reports/README.md`, `PROPOSALS.md`,
   `ISSUES.md`) are not registered.
4. `tools/proposal-audit.py` verifies: a `.md` file under `reports/` that is not
   referenced by the README index → WARN.

### 6.1 Ownership and Classification

Registration is not ownership. The index discipline above only checks that a
report is *listed*; it never checks that the report **belongs here**. A
business artifact committed into `reports/` and then registered passes every
existing check — which is exactly how one did (2026-09-28: a third-party
product's 7-file `prepare` business report entered `reports/` through a single
`chore:` commit, was fully indexed, and no gate complained).

`reports/` holds **AI System analysis and governance records**. It is not a
workspace for any other product's deliverables.

Business artifacts go to:

| Artifact | Location |
|---|---|
| A workflow run's own products | `workspaces/_artifacts/<workflow>/<yyMMdd>-<descriptor>/` |
| A project change's products | `workspaces/<project-id>/…` (per the workflow's Outputs) |
| Machine-local run records | `<workspace>/logs/`, `<workspace>/metrics/` |

#### Categories

Every entry under `reports/` belongs to exactly one category. The category
determines the naming pattern, which the gate
(`tools/checks/reports_scope.py`) enforces:

| Category | Pattern | Examples |
|---|---|---|
| `proposals` | `P<number>-<TOPIC>.md`, or `<TOPIC>-PROPOSAL.md` | `P76-PHASE-CONTRACT.md`, `SPOTLESS-FORMAT-GATE-PROPOSAL.md` |
| `maintenance` | `MAINTENANCE-<date>[-<scope>].md`, `DAILY-<date>.md`, `EXTENSIONS-MAINTENANCE-<date>.md` | `MAINTENANCE-2026-09-28.md` |
| `assessments` | contains `ASSESSMENT` / `REVIEW` / `DIAGNOSIS` / `ANALYSIS` / `REEVALUATION` / `OPTIMIZATION` / `REPORT` / `HANDOVER` (case-insensitive) | `ARCHITECTURE-ASSESSMENT-2026-07.md`, `architecture-review-2026-07.md` |
| `incidents` | `INCIDENT-<date>-<topic>.md` | `INCIDENT-2026-09-24-ignored-state-wipe.md` |
| `migrations` | `MIGRATION-<topic>.md` | `MIGRATION-PLAN-v2.md` |
| `decisions` | `VALUE-BURDEN-DECISION-<topic>.md` | `VALUE-BURDEN-DECISION-skill-sync-2026-09-23.md` |
| `standards` | `EXTENSION-STANDARDS*.md` | `EXTENSION-STANDARDS.md` |
| `analysis` | `analysis-<date>-<topic>/` (directory) | `analysis-2026-08-01-structure-governance/` |
| `skill-sources` | `skill-source-<date>-<skill>/` (directory) | `skill-source-2026-08-17-wayfinder/` |

Plus three standing index files exempt from the pattern check: `README.md`,
`PROPOSALS.md`, and `ISSUES.md` (the last is the issue registry — its record
contract lives in `issue-policy.md`).

> The `decisions` and `standards` categories were added when the gate first ran
> against the real repository (2026-09-29) and found 8 legitimate reports
> matching no declared category. Adding a category is a policy change; renaming
> a file to dodge the gate is not an alternative.


**Rules**:

5. A new entry that matches no category → the gate reports it. Either bring the
   name into a category, or extend the category table above (adding a category
   is a policy change, not a naming workaround).
6. Do not use a **workflow name** as a reports-directory prefix to mean "the
   output of that workflow". `analysis-*` is a category; `prepare-<project>-*`
   is a workflow's business output and belongs in `workspaces/_artifacts/prepare/`.
7. Before committing anything into `reports/`, state which category it belongs
   to and where its business counterpart would live. If that answer is
   "there isn't one", the artifact does not belong here.

