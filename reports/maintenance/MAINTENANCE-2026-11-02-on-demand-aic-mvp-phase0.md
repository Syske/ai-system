# 系统巡检报告 — 2026-11-02（on-demand · AIC MVP Phase 0 能力审计）

- 类型: 系统巡检（MAINTENANCE）+ AIC MVP Phase 0 · Existing Capability Audit
- 模式: on-demand（Scope: AIC runtime 架构基线 —— Task / Execution / Session / Next Action / Adapter / Recovery）
- 日期: 2026-11-02
- 仓库 HEAD: `542a5bae1220053a9271772bb58fbb2314a1b0d8`
- 前置门禁: 资格考 **5/5 PASS**（`metrics/maintenance-exam-20261102-130911.json`）
- 本轮性质: **只读审计**。未修改任何代码、契约、workflow、skill。唯一写入为本报告 + 机器本地运行态（metrics / logs）。

---

## 决策简报（Decision Brief）

1. **问题** — 现有 AIC 是否已具备进入 Task Runtime 契约设计的条件；从 "Prompt 驱动的 Workflow 集合" 到 "Task 驱动的 Runtime" 的真实差距是什么。

2. **收益** — 本报告给出能力基线（已实现 / 部分实现 / 仅设计 / 缺失）、可复用组件清单、最小改造路径与顺序。采纳后 Phase 1 的契约设计只需设计 **3 份契约**（而非 5 份），且不新增子系统、不触碰 P79 冻结面、不推翻任何既有决策。

3. **风险** — ① 若按"先建 Task Runtime 状态"的直觉顺序开工，会产生**第二个不可验证的状态系统**，直接违反 `runtime-base.md:140-141`、`P104:44-52`、`P93:41`、`P106:52` 四条既有裁定（本报告 §六 的核心反对意见）。② 若把 `execution_id` 当成 run 身份使用，会撞 P79/P102 冻结边界。③ 若把"单一任务/单 Worker"当成范围缩小，而不解决"完成是否可判定"，则闭环仍然无法自动推进（ISSUE-20261030-01 已实证：宣称 8 张卡完成、0 勾选、0 判定记录，全链路无人发现）。

4. **推荐** — **倒转建设顺序**：先做 **A · 完成可判定（Completion Evidence Gate）**，再做 **B · 执行记录**、**C · Next Action Resolver**、**D · 恢复与 Adapter**。理由：A 是本轮唯一 D-REPRO 级缺陷（已复现、有 issue 记录）的修复载体，且 B/C 所需的证据面正是 A 的产物；反过来先建状态层，B/C 只能消费未经验证的 Agent 自述。

5. **取舍** — 见 §七 表：唯一需要用户价值判断的是"任务状态用**派生**（append-only 事件 + 计算得出）还是**存储**（task 表 + status 枚举）"。推荐派生，理由见 §七。

6. **待决事项** — 2 项（§十三）：D-1 是否将 A 作为 MVP-0 并授予实施；D-2 P102 P2–P5 的范围扩展是否立项（决定 B/C 能否开工）。均附推荐 + 代价 + 不决策代价。

7. **未经验证** — ① `opencode` / `pi` 的 session 参数已在本机实测（`--session` / `--session-id` / `--resume` / `--print`），但 **claude / codex / qoder / aider / gemini 未安装、无法实测**；② 未对 202 张任务卡逐张复核"完成声明 vs 产物"（只抽样 2 个项目 + 1 个 issue 证据链）；③ 健康分沿用同日 weekly 的 12/13 基准（本轮未重跑 Stage 6/8 全量技能/能力矩阵，仅复核受影响维度）。

---

## 一、工具校验结果

| 项目 | 结果 |
|---|---|
| 资格考（P98） | **5/5 PASS**（E1–E5 全过，无 hard fail） |
| quick-check | verdict **OK**（findings 0）→ `metrics/quick-check-2026-11-02.json` |
| repo-lint | Skills 40 / Files 40 \| BLOCKERS **0** \| ERRORS **0** \| WARNINGS **199**（baseline 199，**new 0**） |
| path-audit | files 274 / refs 1,092 / placeholders 140 / known_debt 3 → **BROKEN 0** |
| repo-metrics | Skills 40（均 486 行，最大 2,466） / Workflows 16 / RFC 14 / Governance 68 / Templates 28 / Frontmatter 40 valid, **0 missing** |
| prompt-metrics | workflows 16 / commands 14 / 187,923 字符 / **prefix_stable 16/16** |
| context-audit | 活跃上下文 ~24.9k / 1,000,000（2.5%，GREEN）；无 compaction |
| workflow-command-audit | Workflows 16 / Commands 14 → **0 blockers, 0 errors, 0 warnings** |
| extensions-lint | **0 errors, 0 warnings** |
| proposal-audit | 索引 106 / 开放提案 17+4 / 4 open action item / 0 gate error |
| check.py | repo 33 项 + environment 4 项 → **PASS 0 error / 2 warning** |
| maintain-delta | verdict **CHANGED**（自 2026-11-02 起 6 提交 / 23 文件，涉及 cli, config, reports, skills, tools, workflows）→ 已按建议子集执行 |
| 依赖图 | real cycles **0**；doc-only cycles 3（`java-maven↔idea-build`、`review-changes↔review`、`explore↔explore-codebase`，均为既有已登记项）；deep chains 0 |

**无 BLOCKER / ERROR，可进入后续步骤。**

---

## 二、阶段结论（Phase 0）

> **PASS WITH GAPS** —— 可以进入 Phase 1（MVP 架构与契约设计），但**有 1 个前置条件**：MVP-0 必须选"完成可判定"而不是"Task Runtime 状态"，否则 Phase 1 会设计出一套无法被证据支撑的状态模型。

一句话判断：**AIC 今天不是 Runtime，是"Prompt 编译器 + 启动器 + 只读审计器"**；缺的不是调度框架，而是**"完成"的可判定性**与**一次执行的可追溯记录**。

---

## 三、本阶段发现：现有能力清单（Existing Capability Inventory）

### 3.1 执行模型（as-built，逐条有代码依据）

`aic <workflow>` 的完整端到端路径：

| # | 步骤 | 代码位置 | 实际行为 |
|---|---|---|---|
| 1 | 参数解析 | `cli/main.py:280-303` | 单个 positional `workflow`；**无 `add_subparsers`**（实测 grep 计数 0） |
| 2 | 构建 Prompt | `cli/main.py:322`、`services/prompt_builder.py:164-225` | 纯字符串拼装：workflow 正文（**去除 frontmatter**）+ runtime 骨架（仅 phase 标题 + 首行要求 + 文件指针）+ Phase Contract 表 + 输入过滤 |
| 3 | 输出 | `cli/main.py:339/343` | stdout / 剪贴板 / `outputs/generated/*.md` |
| 4 | 交接 | `cli/main.py:67-86` `_launch` | `subprocess.call(tool, cwd=…, shell=True)` —— **不传 prompt、不传 argv、不读 stdout、只 print 退出码** |
| 5 | 收尾 | `cli/main.py:82-87` | 退出码仅打印，不回传、不持久化、不影响 AIC 自身退出码 |

**结论：AIC 从不执行任何 phase、从不调用任何 gate、从不读取任何执行结果。** `cli/main.py` 只 import 5 个 service（`agent_detect` / `prompt_builder` / `wizard` / `environment` / 剪贴板与文件工具），**不 import `machine_calls`**。

### 3.2 状态与身份（关键结论）

| 存储 | 路径 | 实际 schema | 是否覆盖 Task/Execution/Session |
|---|---|---|---|
| `StateStore` | `workspaces/.aic-state.yaml` | `last_project` / `projects.<p>.{last_workflow,last_command,last_task,last_change,last_action{name,kind,at}}` / `projectless_usage` / `agent_usage` / `last_target` | **否**。纯 UI 记忆：`last_task` 只是上次向导输入值的字符串回填（`wizard/output.py:238` → `fields.py:536-540`），从不参与任何状态转移 |
| workspace 元数据 | `workspaces/<pid>/workspace.yaml` | `task{id,service,status,spec_ref,contract_ref}` + `repository.available[]` | **否**。`task.status` **零代码消费者**（grep 确认）；实测量值形如 `id: T-021~T-055（M5 全闭环，下一步联调 T-051~T-055）` —— 是散文，不是标识 |
| 任务卡 | `.../openspec/changes/<cid>/tasks/cards/T-*.md` | `[ ]` / `[x]` 复选框 + `(C-nn)` 条目 ID | **否（只读）**。`tools/checks/task_card.py` 是三态分类器但**WARN-only**、未进 `check.py` 的 `run_all` |
| 契约评估审计 | `<ws>/metrics/by-machine/<host>/contract-eval.jsonl` | `{verdict,evidence[],project,change,task,phase,workflow,execution_id,ts}` | **部分**。唯一机器写入且带 id 的记录；实测仅 **6 行，末条 2026-09-30** |
| chain 运行清单 | `outputs/chain/<ts>-<desc>/chain-manifest.yaml` | `run_at,chain,label,blocks[{type,name,args,artifact}]` | **否**。`artifact` 由 `record_artifact()` 写回，但该函数**生产调用方 0**（仅测试）→ 只记"意图"，不记"进度" |
| 诊断日志 | `<workspace>/logs/<cmd>-<ts>.md` | 自由文本 markdown | **否**。模板无任何 id 字段；文件名 = 名称 + 墙钟，非唯一身份 |

**Task 身份 = 文件系统约定 `(project, change, T-id)`；Execution 身份 = `sha256(project|change|task|phase)[:16]`（`tools/contract-eval.py:201`，自述"Derived, not an entity"、"不承担运行级身份认证"）；Session 概念在代码中不存在。**

### 3.3 Phase 契约（最被低估的既有资产）

对 16 份 workflow frontmatter 的实测统计：

| 指标 | 数值 |
|---|---|
| Phase 总数 | **115** |
| 带 `activation` 表达式 | **5**（全部集中在 `workflows/bugfix.md`：4.5 / 4.6 / 6.5 / 6.6 / 6.7） |
| 带 `pass_criterion` | **2**（`bugfix` Phase 6、`develop` Phase 4） |
| `develop` 的 4 个 phase | activation **0**，pass_criterion **1** |

`activation` 文法是**可解析的**（`WHEN mode.phases ∋ mr ∧ phase("6.5").completed`），且已有 8 条静态校验门（`tools/checks/phase_contract.py` C1–C8）+ 3 个独立读取方（`checks/phase_contract.py`、`prompt_builder.py`、`contract-eval.py`）。

**但没有任何代码对它求值** —— 它只被静态校验"是否良构"，从不被判定"是否成立"。

### 3.4 判定与门禁

| 门禁 | 代码 | 调用方 | 输出 | 消费方 |
|---|---|---|---|---|
| `format-check` | `tools/format-check.py` | gate-runner（registry 驱动） | 单行 JSON `{gate,stage,outcome,facts,diagnostics}` + exit 0/1/2 | **程序**（`gate-runner._validate_result`）→ 再被 LLM 读 |
| `comment-lint` | `tools/comment-lint.py --diff --json` | 同上 | 同上 | 同上 |
| `format-jdt-c2`（optional） | `tools/format-jdt-gate.py` | 同上 | 同上 | 同上 |
| `checkstyle-gate` | `tools/checkstyle/checkstyle-gate.py` | **disabled**（registry `enabled: false`） | 纯文本，无 JSON | 无 |
| Gate Runner | `tools/gate-runner.py` | **`runtime-develop.md:280` 的 prompt 文本**（Agent 手敲 `python3 ai-system/tools/gate-runner.py`） | 单行 Runner Result + exit 0/1/2 | LLM |
| Phase 4 评估器 | `tools/contract-eval.py` | **`runtime-develop.md:459` 的 prompt 文本** | exit 0/1 + 持久 JSONL | LLM |
| `machine_calls`（P102-P1） | `cli/services/machine_calls.py` | **0 个生产调用方**（实测：除自身与测试外无 import） | 内存 dict，**不落盘** | 无人 |
| 系统门禁 | `tools/check.py`（33 项） | AI 手动 | 文本 FAIL/WARN | LLM / 人 |
| pre-commit | `.githooks/pre-commit` → `tools/pre_commit_gate.py` | **唯一真正自动** 的（git hook，6 门） | exit 0/1 | git |

**关键漏洞（已复现，非推断）**：`runtime-develop.md:280` 让 Agent 直调 `gate-runner.py`，绕过 `machine_calls._validate_gate_set`；未注册 `gate_set` → `{"decision":"pass","gates":[]}` exit 0（`gate-runner.py:193`）。该路径在 2026-10-29 报告中已实测复现（§2.4-C），至今仍在文档路径上。

### 3.5 P79 / P102 / P103 真实状态

| 提案 | 记录状态 | 实际实现边界 |
|---|---|---|
| **P79** | **Implemented**（V1 冻结） | 冻结的是"单 gate 的 Result/Execution/Runner 契约"+"1 of 42 phase 的 evaluator"。**未实现**：持久化、并发、gate 依赖、重试（`gate-runner.py:44-48` 明示）；覆盖仅 1 种 criterion 形态（产物存在性）；repo 级全量门禁属"未偿还债务" |
| **P102** | **Approved**（P1 已 Accepted，**P2–P5 未获授权**） | 只有 P1：`machine_calls.py`（21 测试、**0 生产调用方**、**不落盘**）。**未实现**：`runs/<run_id>.jsonl` 写入器、五类事件生产者、`aic run record`、`aic resume`、P72 `runs/` 保护类 |
| **P103** | **Implemented** | 真实提交（`notify.ps1` `Submit-BTNotification` / `notify.sh` `notify-send`），0/1/2 退出契约完备。但接线仅 prompt 纪律（`runtime-develop.md:195/:491`），`task.failed` / `agent.idle` **无调用方**，跨进程可靠性非硬保证 |

### 3.6 Adapter 面（实测补充）

- 支持 7 个 agent，元数据只有 `label/icon/description/known_paths/config_dirs`（`agent_detect.py:28-78`），**无 launch args 字段**。
- `config/providers.yaml` 只能表达一个不透明 `command` 字符串；不能表达 `args[]`、`session`、输出模式。
- **本机实测（本轮新增证据）**：
  - `opencode --help` → `--session, -s <id>`（不存在则创建）、`--continue/-c`、`--prompt <string>`、`--auto`、`--server/--standalone`、**子命令 `acp`（Agent Client Protocol server）**
  - `pi --help` → `--session-id <id>`（缺失则创建）、`--session <path|id>`、`--resume/-r`、`--continue`、`--print/-p`（非交互）、`--mode json|rpc`、`--fork`
  - 结论：**session 注入与结构化输出在两个主用 agent 上都是既成能力**。AIC 侧完全没有利用，但 Adapter Contract **不被 agent 能力阻塞**。（`claude`/`codex`/`qoder`/`aider`/`gemini` 本机未安装，未实测，不得假设。）

---

## 四、能力 / 差距矩阵（Capability · Gap Matrix）

| # | 能力 | 状态 | 证据 | MVP 需要 |
|---|---|---|---|---|
| 1 | Workflow 定义与注册 | **已实现** | 16 workflow + minimal registry（`name/workflow/runtime` 4 键） | 复用 |
| 2 | Prompt 生成（含 Phase Contract 表） | **已实现** | `prompt_builder.py`，prefix_stable 16/16、golden 回归 | 复用 + 增强 |
| 3 | Phase 契约（身份 / activation / declares / criterion） | **已实现（数据层）** | 115 phase，P76 phase-contract policy，C1–C8 门 | 复用（需补数据） |
| 4 | **Activation 求值（阶段是否允许）** | **仅设计** | 文法可解析，**0 处求值代码** | **必须新增** |
| 5 | 确定性判定（单 criterion） | **已实现** | `contract-eval.py`：读 frontmatter、三态、写审计 JSONL | 复用 + 泛化 |
| 6 | 判定器生产接线 | **缺失** | `machine_calls` 0 调用方；prompt 直调绕过校验 | **必须新增** |
| 7 | Gate Runner（registry → argv → 三态） | **已实现** | `gate-runner.py` + `gate-template.py`，冻结 V1 | 复用 |
| 8 | **Task 实体 / 生命周期 / 状态写方** | **缺失** | 身份=路径约定；`task.status` 零读者；无任何写方 | **必须新增（最小）** |
| 9 | **Execution 记录（可追溯的一次执行）** | **缺失** | `execution_id` 为上下文哈希、非 run；JSONL 仅 6 行 | **必须新增** |
| 10 | **Session 关联** | **缺失** | 代码零 session 概念；agent 侧能力已存在（§3.6） | **必须新增** |
| 11 | **Next Action 计算** | **缺失** | 下一步 = Agent 读 `## Next` 散文；`_parse_next` 仅做菜单默认项 | **必须新增** |
| 12 | 结果提交（Agent → AIC 结构化回传） | **缺失** | 只有剪贴板出向；退出码被丢弃 | **必须新增** |
| 13 | 用户决策暂停 + 通知 | **已实现** | P105 决策简报 + P103 `ai-notify`（0/1/2） | 复用 |
| 14 | 恢复 / Resume | **缺失** | 仅 `change_resume.py` 读 proposal.md 预填向导；无游标 | **必须新增（只读）** |
| 15 | Agent Adapter 契约 | **缺失** | 7 agent 硬编码，launch = 不透明 shell 串 | **必须新增（v0 可最小）** |
| 16 | 审计轨迹（运行记录） | **部分** | 诊断日志（无 id、AI 手写）；`contract-eval.jsonl`（唯一机器记录） | 复用 + 补 id |
| 17 | 事件驱动 / 调度 / 事件总线 | **刻意不做** | `ADR-0006:32` 已 reject；`P102:30` exec 模式 reject | **不做** |

**统计：17 项中 已实现 6 / 部分 1 / 仅设计 1 / 缺失 8 / 刻意不做 1。**

---

## 五、现有架构图（as-built，非目标态）

```
          ┌──────────────────────────── 人（当前实际的"调度器"）────────────────────────────┐
          │  选项单确认 · 计划批准 · L2/L3 裁定 · 交接重粘 · 逐卡驱动                        │
          └───────────┬──────────────────────────────────────────────┬─────────────────────┘
                      │ 选 workflow                                   │ 贴 prompt
                      ▼                                               ▼
  ┌───────────────────────────────┐                    ┌──────────────────────────────────┐
  │ AIC CLI（Python, `aic`）       │   clipboard /      │  Agent（opencode / pi / …）       │
  │  main.py：只有一个 positional  │   stdout / file    │  ├─ 读 workflow + runtime 模板    │
  │  ├─ workflow_reader            │ ─────────────────► │  ├─ 自己判断"我在哪个 phase"      │
  │  ├─ prompt_builder ────────────┤                    │  ├─ 自己跑 gate-runner / eval     │
  │  ├─ wizard / state_store       │                    │  ├─ 自己勾任务卡 / 写完成报告     │
  │  ├─ chain / chain_launcher     │   subprocess.call  │  ├─ 自己写诊断日志 / 发 ai-notify │
  │  └─ _launch(agent, cwd)        │ ─────────────────► │  └─ 自己决定下一步做什么          │
  └───────────┬───────────────────┘   （只 print 退出码）└──────────────────────────────────┘
              │ 只读引用                                             │ 写产物（markdown）
              ▼                                                      ▼
  ┌────────────────────────────────────┐        ┌────────────────────────────────────────┐
  │ 机器可读资产（真实存在，但无运行消费）│        │ 证据面（人/Agent 写，AIC 不读）          │
  │  · workflow frontmatter phases     │        │  · tasks/cards/T-*.md（[ ]/[x]）        │
  │    115 phase / 5 activation /      │        │  · completion-reports/                  │
  │    2 pass_criterion                │        │  · review/  verify/                     │
  │  · workflow-registry.yaml（4 键）   │        │  · logs/*.md（诊断日志，无 id）          │
  │  · gates registry（4 门 / 3 启用）  │        │  · metrics/by-machine/*/eval.jsonl      │
  │  · chains.yaml / intents.yaml      │        │    （唯一机器写：6 行，末条 09-30）       │
  └───────────┬────────────────────────┘        └────────────────────────────────────────┘
              │ 唯一"程序判定"链（全部 0 生产调用方）
              ▼
  ┌──────────────────────────────────────────────────────────────────────────────────────┐
  │ machine_calls.py（P102-P1，已验收，不落盘） ──► gate-runner.py（V1 冻结）             │
  │                                          └──► contract-eval.py（1 种 criterion）    │
  └──────────────────────────────────────────────────────────────────────────────────────┘
```

**读图要点**：机器可读层与判定层都已存在，但**它们与执行路径之间没有连线**。真正的控制权在人 + Agent；AIC 只负责"把字节送进 prompt"。

---

## 六、架构判断（本阶段最重要的技术结论）

### 判断 1：缺的不是调度框架，是"完成"的可判定性

实证：`ISSUE-20261030-01`（open）。一次 develop 运行写"T-001…T-008 完成（8 提交，全部通过验证）"，同时：`completion-reports/` 目录不存在、`T-001.md` **0 个 `[x]` / 7 个 `[ ]`**、evaluator 审计 JSONL 无新增（仍 6 条、末条 2026-09-30）。**全链路没有任何机制发现它**，检出靠人跑了一次机械检查。

再看规模数据：202 张任务卡中约 **52 张（26%）** 走完 develop→review→verify；`logs/` 315 份运行日志里数量第一的不是 develop（35），而是 **maintain（47）**。

> **判断：AIC 的瓶颈不是"下一步该做什么"判断不出来（Agent 读 9 节 markdown 能判断，且人还要逐项确认），而是"宣称完成"与"实际完成"之间没有任何机械对账。** 这决定了建设顺序。

### 判断 2：Task Runtime 应当"最后建"，不是"最先建"——这是我对本任务框架的明确反对意见

任务书假设第一版从 Task Runtime 起步（"一个 Task / 一个 Worker / 一个活动 Execution"）。**我认为这个顺序是错的**，理由有 4 条既有裁定支撑：

1. `templates/runtime/runtime-base.md:140-141` 明文："**no state store exists.** The names below are descriptive stages of a run, not persisted values" —— 引入持久状态本身就是一次契约修订。
2. `P104:44-52` 裁定三层语义（workflow 声明 / 客户端生命周期 / AIC 可验证状态）"**不能直接合并**"。
3. `P93:41,102`、`P106:52` 明文禁止引入**第三个**状态系统 / 第二个写面。
4. `P102:78` 明文："**写进 JSONL ≠ 机器证据**"，certainty 由写路径决定。

**若先建 Task 状态、后建完成判定，等于用新状态层去承载尚未可验证的 Agent 自述** —— 这正是上述 4 条裁定共同防的事。倒过来做，状态层只需要记录**已经被判定过的**事实，风险归零。

### 判断 3：Next Action Resolver 是最便宜的一环，不是最贵的一环

任务书把 Next Action Resolver 定为"MVP 关键能力"。我不同意它是**难点**：

- 它本质上是一个**纯函数** `(phase, verdicts, approvals) → Action`；
- 它需要的输入（`activation` 文法 + `pass_criterion`）**已经存在且已解析**（`checks/phase_contract.py`、`contract-eval.py` 各有一个读取器）；
- 真正的成本不在这段逻辑，而在**给 115 个 phase 补数据**（今天只有 5 个写 activation、2 个写 criterion）——那是内容工作，不是架构工作。

**只有当 verdict 存在之后，resolver 才是有意义的**；没有 verdict 的 resolver 只能把 Agent 的自述翻译成"合法动作"，等于给不可信输入盖合法章。

### 判断 4：不要新建持久化机制

- `workspaces/<pid>/runs/<run_id>.jsonl`（append-only、`{type,ts,run_id,certainty,payload}`）**已经由 P102 设计并获批准**（P2），只是未实现。
- 位置需 P102 §5.6 的 P72 扩展（`config/protected-paths.yaml:46` 现把 `<workspace>/workspaces` 列为 `not_protected`）。
- 不需要 SQLite（`P102:32` 已 reject）、不需要事件总线（`ADR-0006:32` 已 reject）、不需要常驻守护进程。

> **判断：持久化策略 = 复用 P102 已批准的文件式 append-only 事件日志 + 派生状态。零新基础设施。**

### 判断 5：Agent Adapter 不是阻塞项，但必须"契约先行"

实测（§3.6）：`opencode` 与 `pi` 都已提供 session 注入（`--session` / `--session-id`，缺失即创建）、非交互（`--print`）、结构化输出（`--mode json|rpc`）。**能力在 agent 侧已就绪，AIC 侧零利用。**

但 `P102:30` 已 reject "exec / headless 无人值守执行模式"，理由是**授权模型未定**（不是能力不足）。所以 Adapter Contract 正确定位是：

- **先定契约**（launch spec：`{bin, args[], env, cwd_rule, session:{new_args,resume_args,id_capture}, output:{interactive|capture}}` + result shape 复用 `machine_calls._result` 的形态）；
- **不实现自动启动**（人工启动仍是 MVP 的合法形态，与任务书 §5 一致）；
- **只在契约层预留**，不触碰 `providers.yaml` 现有语义（其 `exec` 字段预留已按 D11 撤回，不复活）。

---

## 七、推荐方案：MVP 最小改造路径

**总原则：A 先于 B/C/D。每一步都独立可交付、独立可验收，且不新建子系统。**

### A · 完成可判定（Completion Evidence Gate）—— **建议作为 MVP-0**

| 项 | 内容 |
|---|---|
| 目标 | 让"某任务的某 phase 完成"成为**机器可判定**的事实 |
| 最小动作 | ① 把 `machine_calls` 接进真实运行路径（消掉 `runtime-develop.md:280` 直调绕过校验的旁路）；② `contract-eval` 的 criterion 形态从 1 种（产物存在性）扩到 3 种（产物存在性 / gate_set 结果 / 任务卡覆盖度）；③ 给 develop 的 4 个 phase 补齐 `pass_criterion` |
| 复用 | `gate-runner.py`（不改）、`contract-eval.py`（泛化不改契约）、`machine_calls.py`（已有）、`checks/task_card.py`（已有三态分类器，接进判定） |
| 新增 | 0 个模块（可能 1 个小函数扩展） |
| 修复 | ISSUE-20261030-01、MAINTENANCE-2026-10-29 的 A/B/C 与 R1/S2（已排队未决） |
| 验收 | 缺产物 → 机械检出并阻断；有产物 → 放行。**双向**各一次真实 develop 运行 |
| 风险 | 低。全部落在既有已批准组件内；不动 P79 冻结契约（只扩 criterion 数据，不改 Result/Execution/Runner 契约） |

### B · 执行记录（Execution Record，P102-P2/P3 落地）

| 项 | 内容 |
|---|---|
| 目标 | 一次执行可追溯：谁、在哪个 phase、判定结果、时间 |
| 最小动作 | 实现 `workspaces/<pid>/runs/<run_id>.jsonl` 写入器（schema 按 P102 已批准形态）；`machine` 写入路径强制 `certainty: machine`，Agent 写入强制 `certainty: agent`；补 P72 `runs/` 保护类 |
| **未决点（须用户裁定）** | `run_id` 需要 per-run token，而 `execution_id` 是上下文哈希且**不得重新定义**（P102:184-188 明文：需 P79 契约变更 + 新提案）。因此 B 开工**必须先决定**：走 P102 范围扩展提案，还是新立提案 |
| 复用 | P102 已批准 schema；`contract-eval` 审计 JSONL 作为既有可行先例 |
| 新增 | 1 个薄写入器 + 1 个 CLI 读取动作 |
| 验收 | 同一任务连续两次执行产生两条**可区分**记录；缺记录可被读取方判为 `unknown`（保守降级） |

### C · Next Action Resolver

| 项 | 内容 |
|---|---|
| 目标 | 输出**结构化**动作契约（`{action, allowed, reason, required_approval}`），不是一段自然语言建议 |
| 最小动作 | 对 `activation` 求值（文法已存在，需写 evaluator + 为 develop 补 activation 数据）；候选动作集从任务书 12 项**收敛到 6 项**：`prepare-execution` / `submit-result` / `verify` / `request-decision` / `retry` / `complete`（其余由 workflow 的 `## Next` 覆盖，无需新造） |
| 复用 | `checks/phase_contract.py` 的三体读取器之一；`## Next` 作为 fallback；P105 决策简报承载 `request-decision` |
| 新增 | 1 个纯函数模块 + 数据补齐 |
| 验收 | 对同一状态重复求值 → 同结果（确定性）；非法转移 → 拒绝并给 reason；未授权动作 → 拒绝 |

### D · 恢复与 Adapter v0

| 项 | 内容 |
|---|---|
| 目标 | 换 session / 换 agent 后能续；adapter 契约不再绑定具体工具 |
| 最小动作 | ① 只读 `aic resume`（P102-P4，含保守降级表：无日志→L0 / 损坏→corrupt / 缺失→unknown）；② Adapter Contract **文档化**（launch spec + result shape），实现保持人工启动 |
| 复用 | `change_resume.py`（读产物预填）、`agent_detect.resolve_launch_command`、`machine_calls._result` 形态 |
| 新增 | 1 个只读命令 + 1 份契约文档 |
| 验收 | 中断后从 `runs/` 与产物重建"我在哪、下一步是什么"，且**不绕过任何审批** |

### 关于"派生状态 vs 存储状态"（唯一需要用户价值判断的取舍）

| 方案 | 做法 | 优点 | 代价 |
|---|---|---|---|
| **A（推荐）派生** | 只写 append-only 事件；当前状态 = 对事件的确定性计算 | 单一事实源、无双写、无迁移、天然可审计、与 P93/P106/P104 裁定一致 | 每次查询要重放（数据量小，可忽略）；需要定义清楚投影函数 |
| B 存储 | task 表 + `status` 枚举，随转移更新 | 查询 O(1)、实现直观 | 引入第二个写面 → 撞 4 条既有裁定；需要迁移与并发保护；与产物漂移风险 |

> **推荐 A**。B 的"实现直观"正是它在 2026-09 至 11 之间反复被否定的原因（P93/P106/P104 三处独立裁定）。

### 明确不做（沿用既有裁定，不重开）

调度器 / 事件总线 / runtime 自发现任务（`ADR-0006:32`）· exec 无人值守模式（`P102:30`）· SQLite 会话库（`P102:32`）· 通用 Hook Runtime（`P104:28,60`）· Session Registry / 外部会话管理器（ISSUE-20261025-01 边界）· 为交接新建 workflow/runtime/command（P68 Option A 已 reject）· 第三个状态系统（P93:41 / P106:52）。

---

## 八、风险与影响

| 级别 | 风险 | 影响面 | 缓解 |
|---|---|---|---|
| **高** | 顺序错误：先建 Task 状态 → 用新状态层承载未验证自述 | 架构方向；与 4 条既有裁定冲突 | 采用本报告 §七 的 A→B→C→D 顺序；把 A 作为 MVP-0 前置 |
| **高** | `run_id` 与 `execution_id` 语义混淆 | P79 冻结契约、P102 已批准边界 | 明确区分：`execution_id`=审计关联键（不改）；`run_id`=单次执行标识（新提案裁定） |
| **中** | `runtime-develop.md:280` 旁路继续存在 | 门禁空过（已复现） | A 的第①项动作直接消掉；已被 MAINTENANCE-2026-10-29 的 S2 登记 |
| **中** | Phase 数据缺口：115 phase 中仅 5 activation / 2 criterion | Resolver 有逻辑无输入 | C 阶段前先补 develop 4 个 phase；其余 workflow 按需渐进 |
| **中** | 完成报告 / 任务卡由人/Agent 写，含自由文本 | 证据可伪造（P102:78） | 只把**机器写路径**的证据当作 `machine certainty`；Agent 写的降级为 `agent`，不得用于 pass |
| **低** | 本轮只读审计未覆盖 202 张卡逐张复核 | 判断精度 | 已在 §决策简报 未验证项登记；Phase 3 用真实任务端到端验证补齐 |
| **低** | 报告未重跑 Stage 6/8 全量技能与能力矩阵 | 健康分沿用同日基准 | 同日 weekly 已跑，指标零变化；本轮只做受影响维度复核 |

---

## 九、一致性抽查结论

| # | 抽查项 | 结果 | 依据 |
|---|---|---|---|
| 1 | workflows/*.md 章节齐全且有序 | **通过** | 16/16 均为 `Purpose→Runtime→Phases→Preconditions→Inputs→Context→Outputs→Exit Criteria→Next`；`review.md` 多出 `When to Use` 属 README 允许的"Purpose 之后可选节" |
| 2 | 术语与 `workflows/README.md` 一致 | **通过** | `workflow-command-audit` 0 warning |
| 3 | Runtime 引用存在 | **通过** | 16/16 registry 的 `runtime:` 目标存在 |
| 4 | Preconditions / Next 链闭合 | **通过** | `checks/workflow.py:203-263` + `workflow-command-audit:145-158` 均 0 error |
| 5 | `config/workflows/*.yaml` 保持最小（不重新膨胀） | **通过** | 17 份配置统一 4 键（`version/name/workflow/runtime`），`develop.yaml` 实测 104B |
| 6 | 引用路径存在（governance/standards, loaders, templates/prompts, cli/commands） | **通过** | path-audit 1,092 refs / **0 broken** |
| 7 | Doc-vs-reality（AGENTS.md / OPERATIONS 架构描述 vs 实际布局） | **通过** | 目录与描述一致；今日 weekly 登记的"8 节 vs 9 节"漂移已核对，`cli/commands/aic-maintain.md:72` 现为 "nine sections"，**已修正** |
| 8 | 状态卫生：`.aic-state.yaml` 的 project / change 引用仍存在 | **通过（7/7）** | 7 个 project 全部存在；4 个 `last_change` 目录全部存在 |
| 9 | 运行日志覆盖：未提交改动可归因 | **通过（可归因，但仍未提交）** | 唯一脏文件 `reports/ISSUES.md`（+32 行 = ISSUE-20261030-01/-02）。两项均**有对应运行日志**：`logs/issue-capture-20261030-095637.md`、`logs/develop-20261030-212358.md` → 归属清楚；今日 weekly（`maintain-20261102-110211.md:53`）亦已注明"非本轮产生" |
| 10 | 提案遗留逐项处置 | **部分通过** | 17 open + 4 approved-open；本轮按 scope 只裁定与 runtime 相关的 4 项（见 §十三），其余 13 项沿用今日 weekly 的"defer 至季度回顾"裁定 |

---

## 十、修复动作与建议清单

本轮**未做任何就地修复**（只读审计模式）。以下为登记与建议：

| 级别 | 动作 | 载体 | 备注 |
|---|---|---|---|
| 高 | 将 §七-A "完成可判定" 立为 MVP-0 | 需用户裁定（D-1） | 不新立提案亦可：全部落在 P79/P102 已批准面内 |
| 高 | 决定 `run_id` 的立项路径 | 需用户裁定（D-2） | P102 范围扩展 vs 新提案，二选一 |
| 中 | `runtime-develop.md:280` 直调旁路 | 已在 MAINTENANCE-2026-10-29 登记为 S2，仍未决 | A 的第①项动作天然消解 |
| 中 | `tools/checks/task_card.py` 未接入 `check.py run_all` | 已在 MAINTENANCE-2026-10-29 登记（中-5） | A 的第③项动作需要它 |
| 低 | `reports/ISSUES.md` 32 行未提交改动 | 按文件归属分批提交 | 归属已核实，随时可提交 |
| 信息 | 本轮发现"agent 侧 session 能力已就绪、AIC 侧零利用" | 记录于本报告 §3.6 | 供 Phase 1 Adapter 契约使用；不构成立项 |

**未新立任何 P 提案 / ISSUE。** 原因：本轮所有发现要么是已登记项的复述（ISSUE-20261030-01 / MAINTENANCE-2026-10-29 A-B-C-R1-S2 / ISSUE-20261022-04），要么是需用户先裁定的方向问题（D-1/D-2），按 proposal-policy §1 不属"单点 doc-drift 就地修复"，但也不宜在裁定前抢跑立项。

---

## 十一、指标对比与 quick-check 趋势

| 指标 | 上期（2026-10-29） | 本期 | 变化 |
|---|---|---|---|
| Skills | 40 | 40 | = |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 68 | 68 | = |
| Templates | 28 | 28 | = |
| repo-lint warnings | 199 | 199 | = （new 0） |
| path broken | 0 | 0 | = |
| prefix_stable | 16/16 | 16/16 | = |
| check.py | PASS 0e/2w | PASS 0e/2w | = |
| 健康分 | 12/13 = 92.3 | 12/13 = 92.3（沿用同日基准） | = |

quick-check 趋势：2026-09-24 起 16 次快照，verdict 全为 **OK / findings 0**，无回归。

---

## 十二、P71 五计数 + 运行分母快照

**Experience Inbox triage（`governance/memory/drafts/`）：目录为空。**

| 计数 | 值 |
|---|---|
| generated | **0** |
| triaged | **0** |
| promoted | **0** |
| redirected | **0** |
| discarded | **0** |

无 discard 理由需记录（无候选）。**本轮未把任何候选当作知识引用**（P71 4.10）。日志回收扫描：沿用今日 weekly 的结论（182 份 ≥2026-10-01 日志 / 150 条复发标记 / 150 个簇，无"≥2 次且未捕获"的复发观察），本轮新增日志仅 2 份（本 run + 今日 weekly），无新增复发簇。

**运行分母快照**：`metrics/by-machine/<machine-id>/knowledge-runs.jsonl`（本轮追加 1 行）

| 项 | 值 |
|---|---|
| watermark | `20260929-170742` |
| develop | 17 |
| review | 12 |
| bugfix | 0 |
| change-impact | 4 |
| 本轮 delta（相对 2026-11-02T11:00 快照） | **0**（今日无新增 four-instrumented 运行） |

count 由本 run 独立重放（按文件名时间戳 > watermark；`develop-T-*`→develop、`review-fix-*`/`review-to-fix-*`→review、`.detail.md` 排除），**未从 `logs/` 反读历史速率**（INCIDENT-2026-09-24 教训）。

---

## 十三、待决策事项（仅 2 项，均需用户裁定）

**D-1 · 是否将"完成可判定（A）"立为 MVP-0 并授予实施？**

- 推荐：**是**。它是本轮唯一 D-REPRO 级缺陷（`ISSUE-20261030-01`）的修复载体，且 B/C 的证据面依赖它。
- 代价：1–2 个实施批次；改动落在 `machine_calls` / `contract-eval` 泛化 / develop phase 数据；**不新立提案也可行**（全在已批准面内）。
- 不决策的代价：闭环无法自动推进，且"宣称完成 vs 实际完成"的缺口继续由人肉检出（已实证漏检一次）。

**D-2 · `run_id` 走 P102 范围扩展，还是新立提案？**

- 推荐：**P102 范围扩展**。理由：schema、存储位置、certainty 规则、P72 扩展路径均已在该提案内批准，新立提案会制造第二份事件契约（违反单一事实源）。
- 代价：需按 proposal-policy 补一份"范围扩展 + 外部实践研究"章节，并重述 P79 不变量。
- 不决策的代价：B（执行记录）无法开工 → C（Resolver）没有输入 → MVP 闭环无证据链。

> 其余 13 个 open 提案沿用今日 weekly 的 defer 裁定（季度回顾），本轮不重开。

---

## 十四、下一步（Phase 1 建议）

若 D-1 / D-2 裁定为"是 / P102 扩展"，则 Phase 1 的范围建议**收敛为 3 份契约**（而非任务书的 5 份）：

| 契约 | 内容 | 为什么必须 |
|---|---|---|
| **1. Result / Evidence Contract** | 什么算"完成"：三种 criterion 形态 + certainty 分级（machine / agent）+ 不可伪造边界 | 它是 A 的产物，其余契约都消费它 |
| **2. Run Event Contract** | `{type,ts,run_id,certainty,payload}` 的事件类型全集 + 投影函数（事件 → 当前状态） | 它是 B 的产物，且决定"派生状态"能否成立 |
| **3. Action Contract** | `{action, allowed, reason, required_approval}` + 6 项动作集 + 求值规则 | 它把 1+2 变成可执行的下一步 |

**不再单独设计**：Task Contract（派生自 Run Event + 任务卡，无需独立实体）、Agent Adapter Contract（推迟到 D，且先文档化再实现）。

**Phase 1 验收条件**：三份契约各自给出①字段定义 ②状态/求值规则 ③兼容性声明（对 P79/P102/P103 零破坏）④至少一个反例（非法输入被拒绝）。**Phase 1 不做实现。**

---

## 附录 A · 证据索引

| 主题 | 主要证据位置 |
|---|---|
| 执行模型 | `cli/main.py:67-86,280-303`；`cli/services/prompt_builder.py:164-225,530-547,714-833` |
| 状态存储 | `cli/services/state_store.py:8-77`；`cli/services/wizard/output.py:181-243`；`workspaces/.aic-state.yaml` |
| Task 状态无读者 | `cli/services/providers.py:89-101`；`workspaces/202610-cool-italent-sync-plus/workspace.yaml:5-10` |
| 任务卡只读判定器 | `tools/checks/task_card.py:123-155,363-400`；`cli/tests/test_task_card_baseline.py:185-241` |
| Phase 契约 | `workflows/*.md` frontmatter；`governance/policies/phase-contract.md:56-60,217`；`tools/checks/phase_contract.py:36-64,181-333` |
| P79 冻结面 | `reports/proposals/P79-CONTRACT-EVALUATOR-V1.md:698-740,1050-1092,1792-1830`；`tools/gate-runner.py:44-48,115-139,193` |
| P79 生产接线缺口 | `cli/services/machine_calls.py:1-20,98,188`；`templates/runtime/runtime-develop.md:280,443,459`；`reports/maintenance/MAINTENANCE-2026-10-29.md:§2.4-A/B/C` |
| P102 状态 | `reports/PROPOSALS.md:19`；`reports/proposals/P102-*.md`（P1 Accepted / P2–P5 未授权 / §5.6 P72 扩展） |
| P103 状态 | `reports/PROPOSALS.md:20`；`tools/ai-notify/bin/ai-notify:11-39`；`tools/ai-notify/windows/notify.ps1:45-70`；`tools/ai-notify/linux/notify.sh:21-41` |
| Adapter 面 | `cli/services/agent_detect.py:28-78,242-310,381-419`；`config/providers.yaml:1-16`；本轮 `opencode --help` / `pi --help` 实测输出 |
| 既有裁定 | `rfc/ADR-0006-workflow.md:17-38`；`reports/proposals/P104-*.md:44-52`；`P93-*.md:41,100-102`；`P106-*.md:52`；`templates/runtime/runtime-base.md:140-141,300-304` |
| 完成声明漏检实例 | `reports/ISSUES.md` ISSUE-20261030-01；`logs/develop-20261029-221332.md` |
| 规模数据 | `workspaces/`（14）· `**/tasks/cards/*.md`（202）· `logs/*.md`（315）· `**/completion-reports/*.md`（57）· `**/review/*/review-report.md`（72） |
