---
name: mr-feedback
description: Drive a fix loop from Codeup merge-request review feedback — read unresolved review comments from an MR URL, confirm each item with the user (keep / drop / rewrite), fix on the MR's own source branch, then reply with what changed and close the thread. Supports both main-chain projects (with a workspace) and standalone daily bugfix (no workspace). MR read/reply/resolve is delegated to the codeup-submit-mr extension.
produces: code
---

# MR Feedback

Turn merge-request review comments into confirmed, verifiable fixes.

## When to Use

- A reviewer left comments on an MR and you must act on them.
- Use when the input is an **MR URL**; use `bugfix` directly when the input is a bug
  description instead of an MR.

## Inputs

- Required: **MR URL** (Codeup) — e.g.
  `https://codeup.aliyun.com/<org>/<group>/<repo>/change/<localId>`
- Optional: Workspace / Project ID — when the MR belongs to a main-chain project

## Responsibility Split

This skill owns the **orchestration, the confirmation gate and the ledger** — nothing else:

| Concern | Owner |
|---|---|
| Read comments / reply / resolve | `codeup-submit-mr` extension (`codeup-mr.py`) |
| Modify code | `bugfix` |
| Per-comment confirmation, ledger, two-scenario branching, reply format | **this skill** |
| Standard applied to every verdict | `loaders/standards-loader.md` §「Review Task」→ `governance/standards/common/review-checklist.md` + `task-quality-checklist.md` |

## Guardrails

- **Never change code before the per-comment decision.** The extension's approval gate
  covers *posting* comments; this skill adds the equivalent gate for *changing code*.
- **Never create a branch.** The MR's `sourceBranch` is a fact — push the fix to it so
  the MR gains a new patchset. (Gerrit keeps revisions of one change on the same change
  for the same reason: reviewers must not have to review several changes at once.)
- A comment is not automatically a valid defect: every item ends as `keep` / `drop` /
  `rewrite`, and `drop` records its reason. Out-of-scope findings go to the issue
  registry (Issue Capture) — never silently widened into this fix.
- **Every verdict is checked against the review standard.** Classify each comment into a
  checklist section (`Security` / `Exception` / `Performance` / `Compatibility` / `Final` …)
  before deciding `keep` / `rewrite` / `drop`; a `rewrite` is only claimed when the
  corresponding checklist item actually passes. The standard is injected at review time —
  it is never restated here.
- **Never resolve a thread unattended** — resolving affects the MR's mergeability.
- Not every comment is resolvable (global comments are not, and **another author's root
  comment is not** — Codeup returns `403 you have no access to edit this comment`):
  reply to those, leave the state alone, and report them as "待 Review 人 resolve".
- **Opaque IDs are never bound to labels by list order or memory.** `comments/list`
  returns API order, not the reviewer's `[P1-1]/[P2-1]` order, and `comment_biz_id` is
  opaque. Take the ID from the line whose excerpt matches the item (use the CLI's own
  printer / `--compact`, not an ad-hoc JSON formatter — fields are snake_case and
  camelCase silently yields `None`). Before posting a batch, put
  `root bizId | parent excerpt | intended reply` on the ledger row; pass
  `--expect-parent-contains '<label>'` on every reply; after the batch, re-list and
  assert each `parent excerpt ↔ reply content` pair.
- Keep the access token out of logs and messages (machine-layer credentials only).

## Output

- Ledger: `workspaces/_artifacts/mr-feedback/{yyMMdd}-{desc}/feedback-ledger.md` — one row per comment
  （目录经 `python3 tools/artifacts.py new mr-feedback <desc>` 取得，不自行拼路径）。
  P116 产出约定：`produces: code`——**主要产物是修复提交**，ledger 是附带追溯记录；
  校验看工作树是否有修复变更，而不是 ledger 是否存在。
- Reply summary in the chat; inside a chain, register the ledger path into
  `chain-manifest.yaml`

The chat summary carries conclusions and open items only; per-comment detail stays in the
ledger and is referenced, not re-typed (`governance/standards/common/artifact-hygiene.md`).

Detailed procedure: `workflow.md` (Stages 1–5).