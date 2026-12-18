---
description: 启动 skill - 统一入口（launch 模式），选择 skill 与 agent，生成按需加载指令并启动
---

> **入口**：人走 Web、Agent 走 CLI。裸 `aic` / `aic ui` 启动本地 Web UI
> （`127.0.0.1`；`--no-browser`、`--port`）；`aic --tui` 是旧终端菜单回退（仅 TTY）。
> Agent/脚本用 `aic skill --skill <name> --print-prompt` 非交互渲染，缺参 exit 2、绝不读 stdin。
> 退出码：`0` 成功，`2` 用法/缺参，`1` 运行失败。
>
> **技能目录查询与按需加载**（P117）：走 `aic capabilities skill`（不新增
> `aic skill list/find/show` 子命令；裸 `aic skill` 仍是交互式 launcher）：
> - `aic capabilities skill list [--source SOURCE] [--detail] --json` — 递归全量 79 条
>   （core 41 / extensions 16 / coolcollege 21 / global 1，含 5 条 `main-chain:` canonical）；
>   默认紧凑 `{id, kind, name, source, path}`（不含 description），`--detail` 追加
>   `{description, aliases, triggers, produces, artifact_target}`（全量详情约 52KB）。
> - `aic capabilities skill find <query> [--source SOURCE] --json` — 按 name/description/alias
>   子串搜索；未找到 exit 0 + `items: []`。
> - `aic capabilities skill show <id|name> [--content] --json` — id 精确优先，裸名多命中 exit 2
>   并列出 `candidates`（4 组：`k8s-logs`、`codeup-submit-mr`、`yapi-openapi`、
>   `hotfix-test-doc`）；`--content` 附带完整 `SKILL.md` 文本。
> 示例：`aic capabilities skill show skill:java-maven --content --json`。

Unified skill launcher: pick skills (grouped multi-select from
`config/skill-groups.yaml`), pick an agent (opencode / pi / claude), and
generate a thin-trigger prompt — then copy it and launch the agent.

Single mode:

- **launch** (default): load selected skills on demand, with an optional task
  (replaces the archived skill-launch command)

(The former `optimize` mode ran the skill-optimizer meta-tool; that skill was
archived 2026-08-17 under the Value-Burden Check — see
`reports/decisions/VALUE-BURDEN-DECISION-skill-optimizer-2026-08-17.md`. The mode is
removed; this command is launch-only.)

**Inputs**: Mode (optional; `launch`); Agent (optional); Skill (optional); Task (launch mode).

**Steps**

1. **Select skills (multi-select, grouped)**: list ALL skills grouped per
   `config/skill-groups.yaml`: source groups (extensions/global/local) and
   custom combo groups (type `list`). Group titles from
   `config/i18n/{locale}.yaml`; each entry shows its source
   (`[ext]`/`[g]`/`[proj]`). Type to filter; Space toggles; Enter confirms.
   **Empty Enter selects the currently highlighted skill.**

2. **Preview + task**: preview details (frontmatter usage/trigger) + enter the
   task (presets from `config/skill-groups.yaml → tasks` or custom).

3. **Select the agent**: opencode / pi / claude from enabled providers
   (`config/providers.yaml`; label/icon/description from config; default
   highlighted). Reusable agent picker shared by all agent-selecting flows.

4. **Generate the prompt**: thin-trigger — lists skills by name + SKILL.md
   location. Never embeds full SKILL.md / workflow (context-bloat
   prevention).

5. **Echo + confirm**: summary (mode / skills / agent / task) shown; confirm
   to copy the prompt and launch the chosen agent.

**Output**

## Skill Launch Report

- 模式（launch）
- 所选 skill（名称 / 路径 / 来源：extensions / global / local）
- 所选 agent（opencode / pi / claude）
- 任务描述（launch）
- 提示词已复制、agent 已启动

产物写入 `workspaces/_artifacts/skill/{yyMMdd}-{descriptor}/skill-launch-report.md`（workspace 根，
对齐其他一次性任务产物规范）。`descriptor` 取首个 skill 名（≤30 字符），
同日同 skill 重跑追加 `-N`；本报告记录启动上下文，供追溯 skill 使用。

**Guardrails**

- The generated prompt references skills by name + location only, never
  embeds full content (context-bloat prevention).
- Company skills live in the config-driven `extensions/` dir and are loaded
  explicitly by this launcher — never auto-discovered by agents.
- Agent names come from `config/providers.yaml` (optional `command` field);
  an unknown agent must not be launched.
- Skill grouping/combos are config-driven via `config/skill-groups.yaml`;
  skills already placed in an earlier group are deduplicated from later ones.
- Non-TTY mode degrades to numbered-input fallbacks (existing menu behavior).
