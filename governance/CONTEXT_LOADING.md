# Context Loading Strategy

Version: 1.0

---

## Purpose

Define how every Runtime loads context.

Context is expensive. Every token loaded increases noise and reduces focus.

The goal is minimal, deterministic, just-in-time context loading.

---

## Principle

```
LOAD ONLY WHAT THE TASK REQUIRES. NOTHING MORE.
```

---

## Loading Order

Context must be loaded in this priority order:

```
Task Card
    ↓
Contract
    ↓
Specification
    ↓
Affected Source Code
    ↓
Coding Standards (applied)
    ↓
Referenced Skills
```

Higher items are loaded first. If a higher item resolves the question, stop — do not load lower items.

---

## Forbidden Patterns

Never:

- Load the entire repository tree into context
- Load all Specifications at once
- Load all Task Cards at once
- Load documentation unrelated to the current task
- Load examples before the relevant standard
- Load historical memory unless the task specifically requires it

---

## Per-Runtime Rules

### spec

Load: Preparation Report → Architecture Summary → existing specs/contracts in change scope

Do NOT load: full repository source code

### dev-setup

Load: Environment Context → Workspace Metadata → repository YAML metadata → spec reference (identity only)

Do NOT load: repository source code

### develop

Load: Task Card → Specification → Contracts → Applied Standards → affected modules and tests

Do NOT load: entire repository tree

### bugfix

Load: Bug Description → Logs → Stack Trace → affected modules → related tests

Do NOT load: entire repository tree

### review

Load: Task Card → Specification → Contracts → Applied Standards → implementation changes → test results

Do NOT load: entire repository tree

### prepare

Load: Environment Context → Change Request → target repository structure and entry points

Do NOT load: entire repository tree

---

## Context Reuse

Context loaded by a prior Runtime phase is available for subsequent phases.

Do not reload the same context unless it has changed.

---

## Problem Input Delivery Path (External Inputs)

To keep problem inputs locatable and verifiable (esp. for bugfix / change-impact), use
a **standard delivery path** instead of letting inputs arrive via scattered external
channels:

1. **Logs / captures land in a convention-able place.** A live/pod capture or watchdog
   log should be saved under a known directory with a predictable name (see OPERATIONS
   diagnostic naming convention), not an ad-hoc Downloads path — so the AI can locate
   it without guessing.
2. **URLs enter the message flow as plain text.** A share link / external page URL must
   appear verbatim in the conversation (not only in a paste or external context), so it
   is reproducible and traceable.
3. **External share links favour a controlled reader.** For DeepSeek share links use
   `skills/deepseek-share-to-md` to pull the exact text; fetch from the share API rather
   than scraping JS-rendered pages (avoids WAF/rate-limiting and rendering gaps).
4. **External AI conclusions go through verification** — see
   `templates/prompts/external-ai-review.md` + `SOURCE_OF_TRUTH.md` Rule 0.

If an input can only arrive through an unstable/non-reproducible channel, say so and
ask the user to provide it via the standard path before proceeding.

---

## Context Budget Discipline

Context is a finite budget. Long sessions, verbose tool output, and MCP tool
schemas silently consume it. Follow these rules to keep headroom:

1. **Big outputs → summarize before continuing.** After a large tool result
   (compile log, full diff, search dump), replace it with a short summary in
   the working notes; do not carry the raw output forward.
2. **MCP tool schemas are the biggest lever.** Each MCP tool costs ~500 tokens
   of schema per call context; a large server (20+ tools) can outweigh all
   skills combined. Keep MCP servers to what the current task needs; disable
   unused ones.
3. **Load on demand, release after use.** Skills/rules/standards are loaded
   per task (see Loading Order); once resolved, do not keep re-reading them.
4. **Audit after changes.** When adding a skill, rule, MCP server, or long
   reference doc, estimate the token cost it adds and whether it stays under
   the session budget.
5. **Sluggishness / degraded output is a signal.** If a session feels slow or
   quality drops, audit context consumption (inventory loaded components,
   classify always/sometimes/rarely, rank token savings) before continuing.

## Read Discipline

Reading is the main token sink after MCP schemas. Four rules (2026-10-18:
the earlier "2× per Step / 1× per task" hard limits were removed — measured
across 36 sessions / 907 read calls, exact repeats were 2% while same-file
different-slice reads were 25%, so the counter targeted the wrong event and
would have blocked the legitimate majority; the limit also let a read budget
double as a reason to stop gathering evidence):

1. **Locate before reading.** Use the three-tier code search
   (CodeGraph → ast-grep → grep) before reading files — and for files over
   ~300 lines, locate the region first — then read one targeted range.
   A semantic query that answers the question replaces multiple file reads.
2. **Record the extract.** After a substantive read keep one line in working
   notes: `path:lines — conclusion` (add mtime or commit sha when the file may
   change). Cite that line later instead of reading again — it is also the
   evidence a report needs.
3. **Re-reading is legitimate** when the extract no longer holds: the file
   changed, a compaction dropped the content, or the earlier read did not cover
   the line you now need. Compare mtime/sha, not a read count.
4. **Summarize after read**: big file / search dumps are replaced by a short
   summary in working notes (see Context Budget Discipline); never carry the
   raw output forward.

## Layered Context Management

Prevention beats compression. Route work by operation type so the main
session holds only decisions + conclusions:

| Operation type | Route | Why |
|---|---|---|
| Exploration / search / audit / multi-file scan | **subagent isolation** (pi-worker style) | returns conclusions only; main context stays flat — **mandatory output contract: `templates/prompts/worker-contract.md`** (conclusions + `file:line` evidence + explicit `UNDETERMINED`) |
| Large tool output (compile, diff, log dump) | keep summary only (result + key lines) | ~70% of bloat is raw output |
| Session > 50% context | **active `/compact` with focus instructions** | pre-empts attention decay |
| New large task | **new session + handoff summary** | clean window for deep reasoning |
| Resume paused task | **read `workspaces/<project_id>/contexts/session-state.md`** | cross-session state persists; do not re-explore |

Selective retention is defined in **`CONTEXT_RETENTION.md`** (what to keep / drop by
priority, plus the handoff summary template). Follow it when compacting or
switching tasks. For pi: pass the retention priorities as `/compact` instructions.

## Session Health Levels

| Usage | Action |
|---|---|
| < 40% | Normal; deep reasoning OK |
| 40-60% | Summarize big outputs; delegate exploration to subagents |
| > 60% | Actively compact with focus; consider session boundary |
| > 80% | Split session now; keep only essential conclusions |

---

## Reference

Every Runtime Template must reference this document.

The reference line is:

```
Context loading: governance/CONTEXT_LOADING.md
```
