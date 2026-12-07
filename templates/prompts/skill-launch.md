# Skill Invocation

You are about to execute a task using one or more specialized skills.

## Skills

{{skill_list}}

## Execution Rules

1. Load each skill's full instructions from its SKILL.md at the location above
   using the platform skill tool (`skill({ name: "<skill-name>" })` or
   equivalent) before starting.
2. Follow the skills' instructions strictly.
3. Do not skip validation or guardrail steps defined by the skills.
4. Do not invent missing information; stop and ask when required input is
   unavailable.

## Diagnostic Record

On completion OR abort, WRITE a diagnostic record following the runtime diagnostic
log template. A trailing `Runtime Log` block is authoritative (`run_id`,
`diagnostic_path`); otherwise use `skill-session-<YYYYMMDD-HHMMSS>.md`.
Keep the Run ID; never claim a machine-verified task completion; report the
write failure explicitly if writing fails.

## Task

{{task}}

## Agent

{{agent}}

---

Begin execution.
