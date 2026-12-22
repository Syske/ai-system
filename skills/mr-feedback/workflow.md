# Workflow

## Stage 1: Read the feedback

**Goal:** turn an MR URL into a machine-readable list of review comments.

**Steps:**

1.1 Resolve the MR: parse `<repo>` (segment before `change`) and `<localId>`, then
`codeup-mr.py search-repos -q <repo>` → repo id, then `get -l <localId>` to confirm the
MR and capture **sourceBranch / targetBranch**.

1.2 Record the patchset context (`patches -l <localId>`): unresolved comments are anchored
to a patchset, and their line numbers drift once the fix is pushed.

1.3 List the feedback:
`codeup-mr.py -r <repoId> comments -l <localId> --resolved false --json`.
Also fetch the full list (without `--resolved`) for context; mark each entry's state.

1.4 Normalize into the ledger skeleton (Stage 5) — one row per comment, keyed by
`commentBizId`; keep `type` (GLOBAL/INLINE), `file`/`line`, `author`, and the raw text.

**Output:** `<repoId, localId, sourceBranch, targetBranch, patchset>` + ledger rows
(all columns empty except the comment identity)

---

## Stage 2: Confirm each comment (mandatory gate)

**Goal:** decide, per comment, what will actually be done — **before any code changes**.

**Steps:**

2.1 For each comment, form a position and present **exactly one group per turn**: the
anchor (`file:line` or excerpt), the reviewer's full text, and the impact of *not*
fixing it. Do not reveal later groups before the current one is decided.

2.2 STOP and wait for the user's decision per item:

| Decision | Meaning | Ledger |
|---|---|---|
| `keep` | Valid — fix it | record planned change location |
| `rewrite` | Partly valid — fix differently | record the agreed alternative |
| `drop` | Not a defect / out of scope | record the reason; if it is a real but out-of-scope defect → register an issue (Issue Capture) and reference its id |

2.3 Only after every item is decided, move on. Never batch the questions into one turn —
group-by-group is the default, not something the user must ask for.

**Output:** ledger with a decision + reason per row (no code touched yet)

---

## Stage 3: Fix

**Goal:** apply the confirmed set, on the MR's own branch.

**Steps:**

3.1 Branch rule — **the branch already exists**: check out the MR's `sourceBranch`.
Never create a branch, never rename it, never open a second MR.

3.2 Resolve the working copy by scenario:

| Scenario | Repository coordinates | Project context |
|---|---|---|
| **With workspace** (main-chain project) | project repo under `projects/` | read project / workspace context (openspec change, task card) and keep the fix traceable to it |
| **Without workspace** (daily bugfix) | **the MR URL itself** supplies `org/group/repo` + source branch → clone it | none — do not require one (a chain for this runs with `project: optional`) |

3.3 Delegate the actual change to `bugfix`; apply only the `keep` / `rewrite` items.

3.4 Validate before pushing (project gates when a workspace/project provides them; at
minimum the repository's test command for the touched module).

3.5 Commit and **push to the MR's `sourceBranch`** so the MR gains a new patchset.

**Output:** pushed commit(s) on the MR source branch; ledger gains the change location

---

## Stage 4: Reply and close

**Goal:** report the result on the MR and close what is genuinely finished.

**Steps:**

4.1 Per ledger row, reply in the thread with a **result**, not a promise:

```
【已修复】<一句话：改了什么>
- 位置：<file:line 或 符号>
- 验证：<命令 / 结果>
```

For `drop`:

```
【本次不修改】<理由>（若已登记：issue <id>）
```

4.2 Use `comment --parent-comment-biz-id <bizId>` (type and location are inherited).
Take `<bizId>` from the parent's own excerpt (`comments --compact`, or the default printer
that puts `bizId=` above the body) — never from list order or a remembered mapping. Pass
`--expect-parent-contains '<label>'` (e.g. `'[P1-1]'`) so a wrong-thread reply fails with
exit 2 instead of posting.

4.3 Mark resolved with `comment-update -c <bizId> --resolved true` **only** for items the
user confirmed as closed, and only for resolvable threads. Not resolvable: global
comments, and another author's comment (`403 you have no access to edit this comment`) —
for those reply and leave the state, reporting "待 Review 人 resolve".

4.4 After the batch, re-list (`comments --compact`) and assert every
`parent excerpt ↔ reply content` pair matches the ledger before declaring done.

4.5 Never post or resolve unattended; present the batch and submit after confirmation.

**Output:** MR threads replied; confirmed items resolved

---

## Stage 5: Ledger and idempotency

**Goal:** make the run auditable and safely re-runnable.

**Steps:**

5.1 Write `workspaces/_artifacts/mr-feedback/{yyMMdd}-{desc}/feedback-ledger.md`:

| commentBizId | type | file:line | decision | reason | change | reply | resolved | patchset |
|---|---|---|---|---|---|---|---|---|

5.2 Idempotency: on a re-run, skip any comment whose ledger row already has a `reply`
posted — keyed by `commentBizId`. Mark the MR/patchset so a new patchset is visibly a
new round.

5.3 Inside a chain, register the ledger path into `chain-manifest.yaml` so downstream
blocks (and the user) can find it without guessing.

**Output:** ledger file + registered path; re-run is a no-op for already-answered comments