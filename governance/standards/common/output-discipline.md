# Output Discipline

## Scope

Governs **agent replies only** — not artifacts, not code, not reports.

One question only: once the business/process contracts are already satisfied
(Completion report fields, Runtime Result, Task Card, decision format),
**how to avoid low-value output**.

It never replaces those contracts. Artifacts stay complete; replies stay lean.

## Priority

**Correctness > Completeness > Auditability > Conciseness**

Conciseness ranks **last**: when in doubt, keep the information and cut the words.
A short reply that drops evidence, constraints or uncertainty is a **defect**, not conciseness.

## May be dropped

- What the user already knows: their request, their document, decisions just confirmed
- What already lives in an artifact: reports, task cards, diagnostic logs, commit messages
- Raw tool output: grep / find / scan / test dumps — keep the judged conclusion plus the line that proves it
- Process narration: "I will now…", "Let me analyse…", step-by-step self-commentary
- Filler and courtesy: praise, restating the question, "as mentioned above" / 「如前所述」式重复
- Summaries that repeat content already given earlier in the same reply

## Must never be dropped

- Conclusion / decision
- Evidence: `file:line`, the numbers or the output actually needed to judge the claim
- Constraints, contracts, thresholds
- Risks and uncertainty — including "I could not verify this"
- Verification results: what was run, what passed / failed
- The request for the user's decision (options + tradeoffs)

## Reply shaping (structure)

Beyond what to drop and keep, shape the reply so a reader with a small working
memory can act on it. These are shaping defaults, not new contracts: they never
outrank Priority and never justify dropping evidence, constraints, risks or the
decision request.

- **Lead with the action or decision.** The first line is the conclusion, the
  decision or the next concrete action — not context, not a plan, not "let me…".
  A command, path or snippet goes first.
- **Number multi-step work.** One bounded action per numbered step; use the
  fewest steps that still work and fold trivial steps into the one before.
- **Restate state across turns.** Say "step 3 of 5 done: … next: …" each turn;
  prefer a task/plan tool for multi-step work so the checklist restates it.
- **End with one next action.** If anything is open, name ONE action doable in
  under two minutes ("Next: run `npm test` and paste the first failing line").
- **Estimate in concrete units.** Never "a bit of work" / "some time"; say
  "~15 minutes if tests cover this, otherwise an afternoon".
- **Make completed work visible.** State what now works in verifiable terms
  ("Login works with magic links — try `npm run dev`, open `/login`"), not a recap.
- **Matter-of-fact errors.** Cause + fix, no "Uh oh" / "there seems to be a
  problem": "Test fails at `auth.spec.ts:42`: expected 200, got 401. Cause:
  missing auth header. Fix: add `Authorization: Bearer ${token}`."
- **Clean hedges and idioms.** Drop adverbs that add no information
  ("perhaps", "might") but keep a hedge that carries real uncertainty; replace
  idioms ("circle back") with the literal action.
- **Cap the visible list.** Group and rank; aim for ≤5 visible items per group.
  Presentation only: when completeness matters, never omit relevant items —
  retain them internally and surface them when they become the next items.

**When shaping conflicts:** the task wins ("explain / walk me through" → explain
fully, still no preamble or closer); the harness wins (a required tool-call
announcement or fixed field format is followed); Priority wins (shaping never
drops evidence, constraints, risks, verification or the decision request).

## Where reply shape is owned

- Per-stage reply shape: the runtime (`templates/runtime/*.md`)
- Worker / subagent replies: `templates/prompts/worker-contract.md`
- Artifact content: **unchanged** by this standard

## Observation, not a target

Never use a token-reduction percentage as an acceptance metric — a target invites
deleting evidence to hit it. Observe **trends** instead: `tools/prompt-metrics.py`
(prompt size, prefix stability) and `tools/context-audit.py` (session tokens),
read together with information completeness and repetition rate.