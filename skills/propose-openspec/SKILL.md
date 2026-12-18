---
name: propose-openspec
description: Create an OpenSpec change with all required artifacts. Use when running aic-propose, or when the user asks to create a new OpenSpec change. Carries the full creation procedure (project guardrail → scaffold → artifact loop → status) so the aic-propose command stays a thin trigger.
produces: report
artifact_target: project
---

# OpenSpec Change Creation

## Steps

0. **Confirm project context.** `openspec-cn` uses cwd and creates changes under `./openspec/changes/<name>/`.
   - Wrong directory: ask which project, then switch. Missing `openspec/`: prompt `openspec-cn init`.
   - Read the Preparation Report if present. Formal requirements use prepare → spec; standalone use is only for small, low-risk changes.

1. **If no input was provided, ask what to build** using an open-ended AskUserQuestion in the system language:
   > "您想要处理什么变更？请描述您想要构建或修复的内容。"

   Derive a kebab-case name (e.g. `add-user-auth`). Do not proceed without a goal.

2. **Create the change directory** with `openspec-cn new change "<name>"`.

3. **Get artifact build order** with `openspec-cn status --change "<name>" --json`.
   Parse `applyRequires` (artifacts needed before implementation) and `artifacts` (their status and dependencies).

4. **Create artifacts in dependency order** and track progress with TodoWrite.

   a. For each artifact with no pending dependencies:
      ```bash
      openspec-cn instructions <artifact-id> --change "<name>" --json
      ```
      Read `dependencies` and `instruction`, apply `context`/`rules` without copying them, and write `template`-structured output to `outputPath`.
      Show progress: "Created <artifact-id>".

   b. Re-run status after each artifact until all `applyRequires` are `done`.

   c. If an artifact needs user input, use AskUserQuestion before continuing.

   d. **`specs` artifact = delta 语言（中文标题）**
      `openspec-cn instructions specs` 给的 `template` 是英文标题
      （`## ADDED Requirements`）；本仓库用中文节标题（两者等价，`validate` 都认）：

      ```markdown
      # <capability> 增量规范

      ## 新增需求

      ### 需求：<一句话行为>

      <需求正文：含 SHALL，≤500 字符>

      #### 场景：<名称>
      - **WHEN** …
      - **THEN** …
      ```

      字段名/类型/必填/枚举/上下限/默认值 → `contracts/`（不写进 spec）。
      写完后跑 `openspec-cn validate "<name>" --no-interactive`，必须零 ERROR；
      硬规则（场景、≤500 字符、`skip_specs: true` 等）见 `skills/spec-updater/SKILL.md` → `Delta 语言`。

5. **Show final status**
   ```bash
   openspec-cn status --change "<name>"
   ```

## Validation

- All `applyRequires` artifacts created with `status: done`
- Artifact files follow the schema `template`; no `context`/`rules` leaked
  into artifact content (manual-only — human judgement; evidence: the generated openspec/changes/<name>/ artifact files)
