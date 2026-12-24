---
name: propose-openspec
description: Create an OpenSpec change with all required artifacts. Use when running aic-propose, or when the user asks to create a new OpenSpec change. Carries the full creation procedure (project guardrail → scaffold → artifact loop → status) so the aic-propose command stays a thin trigger.
produces: report
artifact_target: project
---

# OpenSpec Change Creation

## Steps

0. **Confirm project context.** `openspec` uses cwd and creates changes under `./openspec/changes/<name>/`.
   - Wrong directory: ask which project, then switch. Missing `openspec/`: prompt `openspec init`.
   - Read the Preparation Report if present. Formal requirements use prepare → spec; standalone use is only for small, low-risk changes.

1. **If no input was provided, ask what to build** using an open-ended AskUserQuestion in the system language:
   > "您想要处理什么变更？请描述您想要构建或修复的内容。"

   Derive a kebab-case name (e.g. `add-user-auth`). Do not proceed without a goal.

2. **Create the change directory** with `openspec new change "<name>"`.

3. **Get artifact build order** with `openspec status --change "<name>" --json`.
   Parse `applyRequires` (artifacts needed before implementation) and `artifacts` (their status and dependencies).

4. **Create artifacts in dependency order** and track progress with TodoWrite.

   a. For each artifact with no pending dependencies:
      ```bash
      openspec instructions <artifact-id> --change "<name>" --json
      ```
      Read `dependencies` and `instruction`, apply `context`/`rules` without copying them, and write `template`-structured output to `outputPath`.
      Show progress: "Created <artifact-id>".

   b. Re-run status after each artifact until all `applyRequires` are `done`.

   c. If an artifact needs user input, use AskUserQuestion before continuing.

   d. **`specs` artifact = delta 语言（英文结构标记 + 中文正文）**
      `openspec instructions specs` 给的 `template` 结构标记必须照用英文标题
      （`## ADDED Requirements`、`### Requirement:`、`#### Scenario:`——上游 `openspec`
      `validate` 只认英文标记）；需求/场景的描述正文用中文：

      ```markdown
      # <capability> 增量规范

      ## ADDED Requirements

      ### Requirement: <一句话行为>

      <需求正文：中文，含 SHALL 或 MUST，≤500 字符>

      #### Scenario: <名称>
      - **WHEN** …
      - **THEN** …
      ```

      字段名/类型/必填/枚举/上下限/默认值 → `contracts/`（不写进 spec）。
      写完后跑 `openspec validate "<name>" --no-interactive`，必须零 ERROR；
      硬规则（场景、≤500 字符、`skip_specs: true` 等）见 `skills/spec-updater/SKILL.md` → `Delta 语言`。

5. **Show final status**
   ```bash
   openspec status --change "<name>"
   ```

## Validation

- All `applyRequires` artifacts created with `status: done`
- Artifact files follow the schema `template`; no `context`/`rules` leaked
  into artifact content (manual-only — human judgement; evidence: the generated openspec/changes/<name>/ artifact files)
