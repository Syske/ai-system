# AI System — AI 编码工作流编排引擎

> Orchestration framework：Workflows（决定做什么）→ Runtimes（执行怎么做）
> → Operating Rules（约束行为）→ Standards（定义质量）→ Skills（提供方法）。

面向 AI 编码工作流的编排引擎。系统把「做什么」与「怎么做」分离，由治理与质量门禁约束
每个环节，端到端驱动变更从 `prepare` 到 `release` 落地。默认人类入口是本地 Web UI
（`aic`），Agent/脚本走非交互 CLI；`aic --tui` 保留一版终端菜单回退。

---

## 核心能力

- **双入口（人走 Web、Agent 走 CLI）**：裸 `aic` 启动本地单人 Web UI
  （`127.0.0.1`，标准库实现；`--no-browser` 抑制自动开浏览器、`--port` 指定端口）；
  Agent/脚本用 `aic <workflow|command> --flag ... --print-prompt` 非交互渲染。
  `aic --tui` 是显式终端菜单回退（仅 TTY，下一版移除）。菜单结构在
  `config/menu.yaml`，文案在 `config/i18n/{locale}.yaml`，Web 与 TUI 共用同一份配置。
- **工作流链**：`prepare → spec → dev-setup → develop → review → verify → release`，
  含 `bugfix` 并行分支与 `bootstrap` / `analysis` / `knowledge` 支撑工作流；主链拓扑唯一
  来源是 `workflows/README.md`。
- **命令体系**：`cli/commands/aic-*.md` 即插即用（`propose` / `apply` / `archive` /
  `explore` / `scan` / `trace` / `maintain` / `skill-source` /
  `command` / `workflow` / `skill-launch` / `skill-optimize`，共 13 个），支持命令生命周期
  钩子（`command_hooks`）与动态字段候选（`providers`）。
- **治理优先**：`governance/` 定义质量门禁、命名规范、变更管理（`OPERATIONS.md`）；
  工作流 / 命令 / 技能均受 `repo-lint` 校验。
- **完整性门禁**：`tools/check.py` 校验编译、菜单 / 注册表引用、Next 段机读约定、
  命令可构建、向导可运行——维护后必跑；`tools/path-audit.py` 审计文档路径引用。
- **可维护架构**：wizard 已拆分（`menu_config` / `state_store` / `workflow_reader` /
  `command_hooks` / `providers`），字段、钩子、推荐逻辑各自独立，便于后续扩展与优化。

## 工作流链

```text
prepare → spec → dev-setup → develop → review → verify → release
（`bootstrap` 是**支撑工作流**（新机/一次性准备），不在主链拓扑内）
                                              ↑ 变更 → develop
bugfix → review（并行分支）
analysis / knowledge（支撑：系统分析、知识沉淀）
```

条件跳转：`review`（Changes Required）→ `develop`；`verify`（FAIL）→ `develop`；
`release`（READY）→ deployment（系统外）。详见 `workflows/README.md`。

## 文档导航

| 文件 | 用途 | 维护 |
|---|---|---|
| `README.md` | 入口 / 概览（结构、快速命令） | 手动 |
| `OPERATIONS.md` | 运维手册 — 入口流程、lint/check 用法、菜单维护、工作流规则 | 手动 |
| `README_MIGRATION.md` | 新机器安装步骤（迁移说明） | 手动（原由 `tools/pack.py` 生成；2026-09-10 移除，git 远端即备份） |

工作流链 / 选择表：唯一来源为 `workflows/README.md`（OPERATIONS 与本文档均引用，不重复维护）。

## 快速开始

```shell
pip install -e .            # 注册 aic 命令
aic                          # 人走 Web：启动本地 Web UI 并打开浏览器
aic --no-browser --port 8765 # 同上，但不自动开浏览器、指定端口
aic ui                       # 等价的显式 Web 子命令
aic --tui                    # 回退一版：旧终端菜单（仅 TTY）
python3 -m cli.main          # 或直接运行（裸命令同样起 Web）
```

**三种入口与退出码约定**

| 入口 | 行为 | 退出码 |
|---|---|---|
| `aic` / `aic ui` | 启动本地 Web UI，只监听 `127.0.0.1`；打印 `http://127.0.0.1:<port>/` | `0` 正常退出；`1` 端口占用/绑定失败；`2` 参数错误 |
| `aic <workflow\|command> --flag ...` | Agent/脚本非交互渲染；缺必填参数直接 usage + exit 2，绝不读 stdin | `0` 成功；`2` 用法/缺参；`1` 运行失败 |
| `aic --tui` | 显式终端菜单回退（仅 TTY；下一版移除） | `0` 正常退出；`2` 非 TTY 或参数错误 |

> 原则：**人走 Web、Agent 走 CLI**。非 `--tui` 路径不会进入 `ask_text/choose` 问答。

```text
ai-system/
├── cli/          CLI（交互向导 + 命令生成），命令定义在 cli/commands/aic-*.md
├── config/       menu.yaml、workflow-registry、环境与 i18n 配置
├── governance/   质量门禁、生命周期、评审流程、命名规范
├── loaders/      按需加载策略（standards-loader）
├── rfc/          RFC 规范 + 架构决策记录（ADR）
├── skills/       Agent 技能（实现行为、决策逻辑、执行步骤）
├── templates/    Runtime / prompt / asset 模板
├── tools/        repo-lint、check、path-audit、setup 等维护脚本
├── workflows/    工作流入口契约（README 含选择表）
├── reports/      分类型的系统报告（proposals/、maintenance/、assessments/ 等）
└── archived/     已归档资产（workflows/skills/templates 等）
```

## 常用命令

```shell
# 日常修改后的轻量变更反馈（只读，不跑全量单测）
python3 tools/check.py --profile=change

# 结构性改动、合并/发布、定期运维前的完整门禁（默认 full + all）
python3 tools/check.py

# 单文件规范校验（命名 / 结构，可选）
python3 tools/repo-lint.py --repo-root . --files <file>

# 路径引用审计
python3 tools/path-audit.py

# 健康指标
python3 tools/repo-metrics.py --repo-root .

# 依赖图
python3 tools/dependency-graph.py --repo-root .
```

### 能力查询（只读 Capability Router）

不确定某个 skill / workflow / check / command / hook / gate 的入口在哪时，不要问人、不要猜名：

```shell
# 列出全部能力（每项只含指针：id/kind/entrypoint/path/status/aliases/evidence_level/verified_at）
python3 cli/main.py capabilities list --json
python3 cli/main.py capabilities list --kind skill

# 精确解析唯一入口（id 优先，其次 alias 全等）
python3 cli/main.py capabilities query skill:implement
python3 cli/main.py capabilities query implement --json

# 校验指针：id 唯一、entrypoint/path 可解析
python3 cli/main.py capabilities verify
```

注册表在每次调用时从既有 SSOT 现算（`skills/*/SKILL.md`、`config/workflow-registry.yaml`、
`tools/checks` 注册表、`cli/commands/aic-*.md`、`config/hooks.yaml`、
`config/main-chain-capabilities.yaml`），**不新建第二份清单、不写任何状态**。
`path` / `entrypoint` 均相对 ai-system 根；系统外资产显式写 `../extensions/...`。
未知 id（如 `foo:bar`）→ exit 2 并明确拒绝，绝不输出「最接近猜测」；同一别名命中多个能力
（如 `review`）同样 exit 2 并列出候选 id，请改用限定 id。`deprecated` 条目按原 id 返回自身，
不会被静默映射到替代入口。

### 子代理任务书（`aic prompt subagent`）

```shell
# 按 subagent 维度生成任务书：reviewer / worker / verifier / researcher（别名 review / develop / verify / research）
python3 cli/main.py prompt subagent --role review --task-file task.md \
  --workspace <id> --change <id> --task-id T-019 --scope <path> --skill review
```

只写 stdout（不派发、不写文件）：内联 `templates/prompts/worker-contract.md`（现读）+ 角色要求
（`templates/prompts/subagent-roles.md`）+ 规则指针（公共 3 条 + 角色 1 条，绝对路径去重）。

## 技术栈

| 项 | 说明 |
|---|---|
| 语言 | Python ≥ 3.10 |
| 交互 | `prompt_toolkit`（输入即过滤、多行编辑） |
| 配置 | `PyYAML`；`config/menu.yaml`（结构/key）+ `config/i18n/{locale}.yaml`（文案） |
| 模型 | Workflow（md 契约）→ Runtime（templates/runtime）→ Skill（skills/）分层 |

## 修改本仓库

1. **阅读 `governance/repo-lint.md`** — 了解命名规则与校验流程。
2. **遵循 `rfc/` 规范** — RFC-0001（架构）、RFC-0002（skill）、RFC-0003（workflow）、RFC-0004（playbook）。
3. **按变更类型选择检查档位** — 日常修改运行
   `python3 tools/check.py --profile=change`；结构性改动、合并/发布前运行
   `python3 tools/check.py`（full）。两档都必须 BLOCKER / ERROR 清零。
4. **改动架构时更新 `reports/`** 中的架构状态。
5. **保持工作区产物向后兼容**（`openspec/`、`.opencode/`、`.pi/`）——这些由平台管理，勿在此修改。

## 关键规则

| 规则 | 来源 |
|---|---|
| 每个 Skill 需含合法 YAML frontmatter 的 `skill.md` | RFC-0002 |
| Skill 单文件不得超过 1000 行 | RFC-0002 |
| Skill 的 Maven 执行必须委托 `java-maven` | ADR-0003 |
| Skill 不得重复共享 checklist / playbook 内容 | RFC-0002 |
| Workflow 只编排，不实现 | RFC-0003 |
| Playbook 只教育，不执行 | RFC-0004 |

## 目录索引

| 路径 | 内容 |
|---|---|
| `governance/standards/common/task-quality-checklist.md` | 任务级质量校验基线 |
| `governance/standards/common/ai-coding-rules.md` | AI 编码规则 |
| `governance/standards/common/clean-code.md` | 整洁代码约定 |
| `governance/review-standard.md` | Skill 评审流程与检查单 |
| `governance/repo-lint.md` | 全组件命名规则 |
| `governance/violation-rules.md` | 违规分级与严重度 |
| `governance/karpathy-guidelines.md` | LLM agent 编码指南 |
| `governance/AI_OPERATING_RULES.md` | 核心运行规则（所有工作流） |
| `governance/policies/quality-gates.md` | BLOCKER/ERROR/WARNING/INFO 质量定义 |
| `governance/policies/skill-policy.md` | Skill 创建与维护策略 |
| `governance/policies/skill-lifecycle.md` | Skill 生命周期阶段 |
| `governance/policies/security-policy.md` | 安全指南 |
| `rfc/RFC-0001-repository-architecture.md` | 组件定义与分层模型 |
| `rfc/RFC-0002-skill-specification.md` | 强制组件与质量门禁 |
| `rfc/RFC-0003-workflow-specification.md` | 编排规则与禁止项 |
| `rfc/RFC-0004-playbook-specification.md` | 知识层规范 |
| `rfc/ADR-0001-*.md` ~ `ADR-0007-*.md` | 架构决策记录 |
| `reports/assessments/WORKFLOW-OPTIMIZATION-REPORT-2026-07.md` | 工作流优化分析 |
| `reports/assessments/ARCHITECTURE-ASSESSMENT-2026-07.md` | 完整架构评估 |
