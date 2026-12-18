---
name: aic
description: ai-system（AIC）工作区的入口路由——开工先跑什么命令、规则去哪读、能力（skill / workflow / check / command / hook / gate）怎么按需查而不是猜名字。当在 ai-system 工作区开始或恢复任务、要找某个命令/检查/技能/工作流、或不确定该遵循哪条规则时触发。本技能不含规则正文，只有指针。
produces: none
---

# aic

## 用途

ai-system（AIC）的**入口路由**：只用指针告诉你「去哪看、跑什么」。本文件**不写规则正文、不列能力清单**——若本文件与来源文档冲突，以来源文档为准（`governance/SOURCE_OF_TRUTH.md`）。

## 开工三步（只读）

从 ai-system 根目录执行：

```shell
# 1. 体检
python3 tools/check.py --profile=change --scope=repo

# 2. 能力路由：列 / 解析 / 校验入口
python3 cli/main.py capabilities list --json
python3 cli/main.py capabilities list --kind skill
python3 cli/main.py capabilities query skill:implement
python3 cli/main.py capabilities verify

# 2b. 技能目录：按需查 / 搜索 / 取正文（不枚举清单）
python3 cli/main.py capabilities skill list --json
python3 cli/main.py capabilities skill find <query> --json
python3 cli/main.py capabilities skill show <id|name> [--content] --json

# 3. 调用机器能力（gate-set / contract-eval / skill-artifact）
python3 tools/aic-invoke.py --capability <id> ...
```

`capabilities` 每次调用都从既有 SSOT 现算（`skills/*/SKILL.md`、`config/workflow-registry.yaml`、`tools/checks` 注册表、`cli/commands/aic-*.md`、`config/hooks.yaml`、`config/main-chain-capabilities.yaml`、`config/skill-groups.yaml` 声明的技能源），**不是第二份清单**。未知 id → exit 2；别名歧义 → exit 2 并列出候选。**不要猜名字**：查不到即不存在。

## 规则在哪（指针）

| 想知道 | 去读 / 去跑 |
|---|---|
| 怎么开工（主链 / bugfix / 打断 / 漂移） | `OPERATIONS.md` |
| 什么不能做、什么要先确认 | `governance/AI_OPERATING_RULES.md` |
| 适用哪些标准、何时加载 | `loaders/standards-loader.md` |
| 两个来源冲突时听谁的 | `governance/SOURCE_OF_TRUTH.md` |
| 会话怎么命名 | `OPERATIONS.md` §1.9 |
| 该跑哪个 workflow、有哪几个 phase | `config/workflow-registry.yaml`、`workflows/*.md` |
| 有哪些 skill、各绑到哪个 workflow | `python3 cli/main.py capabilities skill list --json`、`skills/README.md` |
| 有哪些检查项 | `tools/README.md`、`tools/checks/` |
| 某个命令怎么用 | `cli/commands/aic-*.md` |
| 受保护路径 / 破坏性操作 | `config/protected-paths.yaml` |
| 产物写到哪里 | 工作区 `AGENTS.md` → Artifact Directory Conventions |

## 使用纪律

- 规则只引用、不复制：要引用就写来源路径，不在本文件或新文档里复述正文。
- 能力不枚举：要列就 `capabilities list`（技能目录走 `capabilities skill list/find/show`，`show --content` 取正文），要详情就 `capabilities query <id>`。
- 派子代理前：用 `python3 cli/main.py prompt subagent --role <review|develop|verify|research> --task-file <path>` 生成任务书（内联 worker-contract + 规则指针），不要手写任务书。
- 命令从 ai-system 根跑（`python3 tools/check.py`、`python3 cli/main.py`）。
- `PASS: 0 error(s), N warning(s)` 不等于「没问题」——WARN 是待办清单，要读。
- `--profile=change` 是改动期快反馈；结构性改动 / 合并 / 发布前用 `--profile=full --scope=all`（默认）。
- 只看与改动相关的项：`--new-from <git-ref>` 或 `--baseline [PATH]`；不要为了变绿去写 baseline。
- 产物落 `workspaces/` 的约定目录，不写进 ai-system 仓库（各 workflow `## Outputs` 另有规定的除外）。