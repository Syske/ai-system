# AI Command

# Operating Rules

Load and obey {{ai_system_root}}/governance/AI_OPERATING_RULES.md before execution.

Change control levels (L1 / L2 / L3) and workspace discipline apply to this run.

On completion of this run, WRITE a per-run diagnostic record to `{{workspace_root}}/logs/`
per `{{ai_system_root}}/templates/runtime/runtime-diagnostic-log.md` (fields mirror the
Completion Report + Reflection checklist; failures carry root cause + reproduction;
normal runs keep a one-page summary, splitting out detail on demand). Filename:
`<command>-<YYYYMMDD-HHMMSS>.md`. Do not declare completion without writing it.

# Path Anchor

All relative references in the body below (`ai-system/...`, `extensions/...`,
`workspaces/...`, `workspaces/_artifacts/...`) resolve against these two absolute roots:

- AI System root: `{{ai_system_root}}`
- Workspace root: `{{workspace_root}}`

{{workspace_scope}}

---

{{command_definition}}

---

# Task

## Command

{{command_name}}

## Inputs

{{inputs}}

---

Begin execution.
