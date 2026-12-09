# Single Source of Truth

Version: 1.0

---

## Purpose

Define the authoritative priority of all information sources in the AI Runtime.

When two sources conflict, the higher source always wins.

The hierarchy is a **single total order** (below). There is no second priority table
anywhere in the system; any other document that appears to rank sources is a partial
view of this one.

---

## Priority Hierarchy

```
1. Governance              (highest — the rules about the system itself)
       ↓
2. RFC                     (approved architecture decisions)
       ↓
3. Contract
       ↓
4. Specification
       ↓
5. Task Card
       ↓
6. Workflow
       ↓
7. Skill
       ↓
8. Playbook / Knowledge
       ↓
9. Template
       ↓
10. Example                (lowest)
```

### One Dimension, Not Two

Judgment: the "rule" order (Governance → RFC → Workflow → Skill → Playbook →
Knowledge → Templates) and the "artifact" order (Contract → Specification → Task
Card → Workflow → Skill → Template → Example) are **the same dimension**, not two
axes. Basis: every pair that both lists order, they order identically; each list
simply omitted the other's rows, so the pair (Governance, Contract) had no defined
order while both documents asserted an absolute winner. Merging the two partial
orders leaves no inverted pair — it only fills the gap.

### Why Governance Outranks Contract

Governance defines the constraints under which any contract is written, approved, and
amended; a contract is an instance produced under those constraints, so the constraint
outranks the instance. RFC sits between them because an approved RFC amends the
architecture that governance constrains and that implementation must follow. Workflow,
Skill, Playbook / Knowledge, Template and Example all rank below Contract / Specification
/ Task Card because they are *how* work is executed, never *what* is required.

This also settles the former prose collision: "Governance always overrides
implementation" (`OPERATIONS.md` §13) and "Contract is Supreme" (Rule 1) describe
different rows of the same order, not two competing absolutes.

**Procedure, not priority**: a governance document that contradicts an approved contract
is a defect in the governance corpus, not a license to silently rewrite the contract.
Amend the contradicting document — or the contract, through L3 Change Control — never
edit either side as a side effect.

---

## Rules

### 0. External Inputs are Unverified (External AI Conclusions)

Conclusions produced by an **external AI / analyst / share link** are **unverified
inputs**, NOT sources of truth. They do not sit anywhere in the hierarchy above and
never override Contract / Specification / Task Card / repository evidence.

Before any external conclusion may enter reports, memory, or deliverables, it must
pass the checkpoint in `templates/prompts/external-ai-review.md` (claim-by-claim
KEEP / REVISE / REJECT / UNVERIFIABLE with evidence). Conflicts between an external
conclusion and internal evidence are arbitrated by the user
(`AI_USER_RESPONSIBILITY_CONTRACT` D10 / E2).

### 1. Contract is Supreme Within the Change Chain

A Contract defines the exact interface between systems.

If any lower source contradicts a Contract, the Contract wins.

A Contract ranks below Governance and RFC (see Priority Hierarchy): those constrain how a
contract is written, approved and amended, and they outrank it when they conflict. Within
the change chain — Specification → Task Card → Workflow → Skill → Template → Example — the
Contract is absolute.

Contracts are NOT modified during implementation (L3 Change Control).

### 2. Specification Defines Behavior

A Specification defines what the system must do.

If a Task Card or Workflow contradicts a Specification, the Specification wins.

Specifications are NOT modified during implementation (L3 Change Control).

### 3. Task Card is Implementation Scope

A Task Card defines the exact scope of one implementation unit.

Do not expand beyond the Task Card scope, even if lower sources suggest additional work.

### 4. Workflow Defines Process

A Workflow defines what process should be executed and in what order.

Skills execute within Workflow boundaries, never outside them.

### 5. Skill Defines Method

A Skill defines how a specific activity is performed.

Templates contain reusable patterns, not authoritative rules.

### 6. Template is a Pattern

Templates are reusable scaffolds. They are never authoritative over Skills or Workflows.

### 7. Example is Illustrative

Examples demonstrate patterns. They are never authoritative and may be outdated.

---

## Enforcement

Every Runtime must obey this hierarchy.

Governance documents and RFCs are not Runtime content; they sit above it and constrain it.

When in doubt, escalate to the next higher source.

Never resolve conflicts by guessing.

---

## Reference

This document is referenced by `governance/AI_OPERATING_RULES.md`.

Every Runtime Template must include:

```
Source of truth: governance/SOURCE_OF_TRUTH.md
```
