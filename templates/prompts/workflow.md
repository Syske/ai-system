# AI Coding Workflow

# Operating Rules

Load and obey {{ai_system_root}}/governance/AI_OPERATING_RULES.md before execution.

Change control levels (L1 / L2 / L3) and workspace discipline apply to this run.

On completion OR abort, WRITE a diagnostic record to `{{workspace_root}}/logs/`
per `{{ai_system_root}}/templates/runtime/runtime-diagnostic-log.md`. A trailing
`Runtime Log` block is authoritative (`run_id`, `diagnostic_path`); otherwise use
`<workflow>-<YYYYMMDD-HHMMSS>.md`. Keep the Run ID; never claim a machine-verified
task completion; report the write failure explicitly if writing fails.

# Path Anchor

All relative references in the body below (`ai-system/...`, `extensions/...`,
`workspaces/...`, `workspaces/_artifacts/...`) resolve against these two absolute roots:

- AI System root: `{{ai_system_root}}`
- Workspace root: `{{workspace_root}}`

---

{{workflow_definition}}

---

{{runtime_definition}}

{{phase_contract}}

{{external_capabilities}}

{{language_discipline}}

---

# Task

## Workflow

{{workflow_name}}

## Inputs

{{inputs}}

---

Begin execution.
