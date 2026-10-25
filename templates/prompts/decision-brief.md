# Decision Brief Contract (A1)

Opens every high-adjudication REPORT output (explore / evaluation /
maintenance / proposal). Conversational replies are out of scope.

Position: top of the report, after the header block, before findings.

Seven elements, 1-3 lines each; anything longer goes to an appendix:

1. Problem — what this output answers or decides, one sentence.
2. Benefit — what improves if the recommendation is adopted (facts only).
3. Risks — material risks; MANDATORY; write "none" explicitly when none.
4. Recommendation — the direction-level recommendation + one-line rationale.
5. Trade-offs — only choices that need user value judgement; each carries a
   recommended option.
6. Pending decisions — every D1-D5 item: recommendation + cost + cost of
   not deciding; write "none pending" explicitly when empty.
7. Unverified — assumptions and inferences, with evidence marks.

Rules:
- Details and evidence live in appendices; the brief carries pointers only.
- The brief routes attention; it never omits risk or unresolved items.
- Target ≤3 direction-level pending decisions per task (V1).
- Contradictory evidence: present both sides (E2), never fold one away.
- Render in the system language (P45 language gate applies).

## Escalation criteria (A3 — single source: AI_USER_RESPONSIBILITY_CONTRACT.md)

| Situation | Handling | Source |
|---|---|---|
| D1-D5 (plan approval / L2 / L3 / direction / sensitive input / arbitration) | Ask the user: §5.2 format, one decision per turn, with recommendation | Contract §2 |
| Contradictory or ambiguous evidence (E2) | Present both sides; user arbitrates | Contract §6 |
| Same failure twice (E4) | Stop retrying; escalate | Contract §6 |
| Irreversible external action (E5) | Explicit approval before any action | Contract §6 |
| Contract / scope / new authorization | User | Contract §2 default rule |
| Everything else (D6-D9) | AI decides and records in Deviations | Contract §2 + §3.3 |
