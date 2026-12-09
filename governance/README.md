# Governance

Quality gates, policies, naming conventions, and review standards for the AI repository.

## Core Rules

| File | Purpose |
|------|---------|
| `AI_OPERATING_RULES.md` | Global AI behavior rules. Binding for all Workflows. (Version lives in the file itself — not duplicated here, to avoid index drift.) |
| `SOURCE_OF_TRUTH.md` | Authoritative priority hierarchy of all information sources. |
| `CONTEXT_LOADING.md` | Minimal, deterministic context loading strategy. |
| `CONTEXT_RETENTION.md` | Cross-tool context retention: Keep/Drop priorities + handoff template. |
| `ATTENTION_MANAGEMENT.md` | Attention decay signals, mid-task checkpoints, interruption rules. |
| `REPOSITORY_FIRST.md` | Search-before-create principle. Reuse over rewrite. |
| `REFLECTION_RULES.md` | Mandatory reflection at every Workflow completion. |
| `LANGUAGE_CONVENTION.md` | English for AI flow control, system language (`config/menu.yaml → locale`) for user-facing text. Enforced by `repo-lint.py check_language` (Rule 1-3). |
| `AI_USER_RESPONSIBILITY_CONTRACT.md` | AI/user division of labor, decision rights matrix (D1-D10), escalation ladder, interaction protocol (per ADR-0009). **Reference only — not always-loaded (P1-6).** |
| `outputs-convention.md` | Outputs directory convention — two-layer structure (domain + per-session {date}-{descriptor}), report format, scope (non-operational commands). |

## Always-Load Resident Set (P1-6)

The always-load resident set is the single list in `loaders/standards-loader.md` under `### Always Load`. It is the only place the resident set is defined. Two tools read it:

- `python3 tools/prompt-metrics.py --stack --workflow develop` — prints the always-load segment (per-file `chars`/`lines`/`token` and the total) next to the compiled-prompt and runtime segments.
- `python3 tools/check.py` — runs `tools/checks/context_stack.py` in the change profile, report-only: it prints `[INFO]` totals, warns above `AI_CONTEXT_STACK_THRESHOLD` (default 120000), and only errors when `AI_CONTEXT_STACK_GATE=1`.

Current resident members and their character cost (char proxy for tokens; `chars/4` ≈ token count):

| # | File | chars |
|---|------|------:|
| 1 | `governance/AI_OPERATING_RULES.md` | 18,987 |
| 2 | `governance/SOURCE_OF_TRUTH.md` | 5,040 |
| 3 | `governance/CONTEXT_LOADING.md` | 7,468 |
| 4 | `governance/standards/common/ai-coding-rules.md` | 6,610 |
| 5 | `governance/standards/common/output-discipline.md` | 4,288 |
| 6 | `governance/standards/common/artifact-hygiene.md` | 3,512 |
| | **Total (6 files)** | **45,905** |

**Budget: 15,000 tokens** (≈60,000 chars at `chars/4`). The current six-file set is 45,905 chars ≈11.5K tokens — P1-6 down from 56,771 chars / ≈14.2K tokens (a 19.1% drop; target ≤12K tokens and ≥15% drop).

**On-demand (reference only, moved out of the resident set in P1-6):** `governance/REPOSITORY_FIRST.md`, `governance/REFLECTION_RULES.md`, `governance/LANGUAGE_CONVENTION.md`. Each is listed under `### On Demand (reference only)` in `loaders/standards-loader.md` with its trigger, and each file carries a `Reference only` marker + back-pointer; content unchanged.

**Index validation:** after editing the resident set, run `python3 tools/prompt-metrics.py --stack --workflow develop` and confirm the always-load total stays within the 15K-token budget, then run `python3 tools/check.py --profile change` and confirm no `context-stack` warning. `config/main-chain-capabilities.yaml` → `standards.always_load` must list the same six files: it feeds the compiled prompt's `## Standards` pointer index in `cli/services/prompt_builder.py`.

**Registering / demoting a resident standard:** add a new file to both `### Always Load` in `loaders/standards-loader.md` and `standards.always_load` in `config/main-chain-capabilities.yaml`, then re-run the two validation commands. To demote, move the file to `### On Demand (reference only)` and add a `Reference only` marker + back-pointer — never delete content.

**Reference-only governance documents (S1–S5, P1-6):** `karpathy-guidelines.md`, `contracts/AI_DEVELOPMENT_CONTRACT.md`, `AI_USER_RESPONSIBILITY_CONTRACT.md`, `DIRECTORY-RESPONSIBILITY.md`, `standards/common/clean-code.md`, `standards/common/code-graph-tools.md`. Each keeps its content as the single source but is loaded on demand instead of every turn (each file carries a `Resident set: reference only` marker line).

## Quality & Review

| File | Purpose |
|------|---------|
| `repo-lint.md` | Structural naming rules for all components |
| `review-standard.md` | Skill review workflow and checklists |
| `violation-rules.md` | Violation severity classification |
| `karpathy-guidelines.md` | Coding guidelines — **reference only, not loaded** (binding: `standards/common/ai-coding-rules.md`) |
| `DIRECTORY-RESPONSIBILITY.md` | Per-directory responsibilities, new-asset decision tree, violation handling. **Reference only — not always-loaded (P1-6).** |

## Policies

| File | Purpose |
|------|---------|
| `policies/quality-gates.md` | BLOCKER/ERROR/WARNING/INFO quality definitions |
| `policies/skill-policy.md` | Skill creation and contribution guide |
| `policies/skill-lifecycle.md` | Skill lifecycle stages (Draft → Proposed → Active → Deprecated → Archived) |
| `policies/security-policy.md` | Security practices and review gates |
| `policies/report-write-guard.md` | Check-before-write for report artifacts (consumed by review/verify runtimes) |
| `policies/proposal-policy.md` | Proposal format, lifecycle, external-practice research (§1.2), reports index & ownership discipline (§6) |
| `policies/phase-contract.md` | Phase machine contract — identity / activation / dependency / declares (P76) |
| `policies/issue-policy.md` | Issue record contract — registry, status×disposition, registration authorization, dedup (P88) |

## Adding Governance Documents

New governance documents (policies, standards, rules) follow this structure:

```markdown
# <Topic> <Type>            # e.g. Cache Policy / SQL Standard
## Purpose                  # one sentence: what this document enforces
## Scope                    # which runtimes, workflows, or components it applies to
## <Rules>                  # numbered rules or tables (the binding content)
## Enforcement              # automated checks, tools, or review that enforce it
## Violations               # severity + handling (referencing violation-rules.md)
```

Rules:
- File name is kebab-case and reflects the content (`repo-lint.md`).
- Written in English (AI-internal governance layer, per `LANGUAGE_CONVENTION.md`).
- Register the file in this index (`governance/README.md`).
- Active standards only; obsolete standards move to `governance/archive/`.

## Language Enforcement (LANGUAGE_CONVENTION)

Language rules are enforced automatically by `repo-lint.py check_language`,
run by `tools/check.py` after every change:

| Rule | Scope | Requirement |
|---|---|---|
| 1 | `cli/commands/aic-*.md` Steps/Guardrails | English (flow control) |
| 2 | `cli/**/*.py` + `tools/*.py` comments | Chinese (documentation.md) |
| 3 | `governance/*.md` (excl. archive/, standards/, README, policies) | English (AI-internal) |

When adding a new governance document, keep it English and expect Rule 3 to
verify it on the next `check.py` run. See `tools/README.md` for the tool
coverage note.
