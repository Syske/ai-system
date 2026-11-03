# DeepSeek Super Agent 原型源码级架构研究 / DeepSeek Super Agent Source-Level Architecture Research

| Field | Value |
|---|---|
| 类型 | 只读源码研究（research，非提案、非实施） |
| 日期 | 2026-11-03 |
| 分析对象 | `git@github.com:deepseek-ai/dsh-superagent-prototype.git` |
| Commit SHA | `6337fc823ce20251c8de8085948165c81aaa701e`（`refs/heads/main`，单提交 `feat: add the dsh-superagent research prototype`，2026-10-31 20:05:39 +0800） |
| 本体 | 216 文件 / 4.0 MB（含 `.git`）；`src/` 15,205 行；`tests/` 14,960 行 / 59 spec / 820 用例 |
| 证据类别 | 【源码事实】= 代码可验证；【文档声明】= 项目文档自述；【推论】= 研究者推断；【建议】= 对 AIC 的方向建议 |
| 研究性质 | 只读。未修改 AIC 生产代码 / 提示词 / 工作流 / 技能 / 治理契约 / 测试，未修改原型仓库，未安装依赖，未启动原型。 |
| 关联 | 与 `MAINTENANCE-2026-11-03-on-demand-deepseek-source-research.md` 同批次产出 |

---

## 1. Executive Summary

1. **它是一个"单仓库常驻主动式 Agent"，不是 Agent 框架。** 整个系统只服务一个 GitHub 仓库（可选 Feishu），领域核心 2,088 行（`src/core/`），围绕 10 个领域对象 + 1 个持久化副作用队列构建。【源码事实】

2. **架构骨架是"事务型领域核心 + 单一写者 Engine + 持久化副作用队列"，不是事件驱动架构。** `DomainEvents`（`src/core/ports.ts:86`）没有任何总线、没有事件存储、没有订阅方注册；它的唯一消费者是 `Runtime` 构造时传入的 `emit` 回调（`src/app/runtime.ts:138-153`），该回调在**同一事务内**把事件翻译成 `notice` / `relay` 副作用行。**没有 Outbox 表、没有 Event Bus、没有 Event Log。** 真正"出事务"的是 `effect` 表和 `outbox` 收据表（`src/app/store.ts:80-82,77`）。【源码事实】

3. **Router / Worker 的分离是真实的、但不是对称的。** 主 Session（`orchestrator`）与每个工单的 Worker Session（`worker-<ticketId>`）是**两个独立 DSH Agent 会话**，各自上下文、各自工具集、各自模型（`src/app/sessions.ts:137-153`）。但"Router 不碰代码"这条边界**是提示词约束，不是工具限制**——项目文档自己写明这一点（`docs/007-architecture.md`，`Why Avoiding code reads is a prompt rule, not a tool restriction`）。【源码事实】+【文档声明】

4. **Task 与 Session 解耦是通过"Ticket 持久化自己的状态 + Assignment 作为一次性绑定 + Session 按 ticketId 命名且跨 Assignment 常驻"实现的**，而不是通过每个任务新建会话。一个 Ticket 可以有多代 Assignment，但只有一个长期存活的 Worker Session（`src/executor/dsh.ts:28,437`）。这正是"一个任务 ≠ 一个永久执行实例"的机制来源。【源码事实】

5. **最值钱的机制有三个**（详见 §12）：(a) **内容派生的幂等身份链**（`key()` 哈希 + "同 id 即同事实"全链路去重）；(b) **Effect 队列 = 事务内入队、提交后执行、单 kind 单行合并 + `generation` 保护**（`src/app/effects.ts:61-66,130-146`）；(c) **结构化 Report + 单一 `ticketStage()` 派生函数**作为"任务现在等谁"的唯一事实源（`src/core/stage.ts:9-26`）。【源码事实】

6. **最不该照搬的是"以 SQLite State Store 为中枢"的整体形态**：它成立的前提是"单机、单进程、单仓库、进程锁 + WAL"（`src/app/runtime.ts:93`、`src/app/store.ts:64`），与 AIC 的"仓库即资产、运行时在客户端会话内、无自有常驻进程"根本不同构。详见 §13。【推论】/【建议】

7. **测试可信度中等偏上但被高估**：820 个用例、真实 `node:sqlite` 存储（非 mock）、schema 迁移有 539 行专项测试；但"重启恢复"绝大多数是**进程内 `resume()` 调用**而非真重启，只有 3 个用例真正 `runtime.stop()` + 新 `Runtime`；`core-engine.spec.ts` 用内存仓储 + 桩 Assessor/Executor，端到端投递不在其覆盖内。【源码事实】

8. **本研究未能获取"此前 DeepSeek Super Agent 调研"原文**（检索范围见 §11.1，全工作区 0 命中）。§11 的验证矩阵是针对 **AIC 自身已归档的技术判断**重建的，并逐条标注了"重建"性质，未假装完成对原文的逐条比对。

---

## 2. 研究范围、版本与证据标准

### 2.1 获取与可复现性

| 项 | 值 |
|---|---|
| 获取方式 | `git clone git@github.com:deepseek-ai/dsh-superagent-prototype.git` → `<workspace>/temp/deepseek-superagent-research/repo`（独立目录，未覆盖任何既有目录） |
| 远程 HEAD | `6337fc823ce20251c8de8085948165c81aaa701e`（`git ls-remote` 与本地 `rev-parse HEAD` 一致） |
| 分支 | `main`（单分支单提交，无历史可回溯） |
| 工作树状态 | 克隆后干净，全程未修改 |
| 磁盘 | 克隆前确认可用 867G，实际占用 4.0 MB |

**复现命令**：`git -C <clone> rev-parse HEAD` 应输出上述 SHA；本文所有 `file:line` 引用均以该 SHA 为准。

### 2.2 证据分级（全文强制）

| 标记 | 含义 | 判定方式 |
|---|---|---|
| 【源码事实】 | 代码可验证 | 读 `src/**`、`tests/**` 的实现与断言 |
| 【文档声明】 | 项目文档自述，**未**经代码验证 | `README.md`、`docs/000..008` |
| 【推论】 | 研究者基于源码的判断，代码未直接断言 | 显式标注推断链 |
| 【建议】 | 面向 AIC 的方向意见 | §12、§13 |

**纪律**：本文不因变量名为 `event` / `queue` / `outbox` 就推断架构属性；每一个架构结论必须有调用链或数据表落点。

### 2.3 明确未执行的动作（证据缺口来源）

| 未执行 | 原因 | 影响 |
|---|---|---|
| `pnpm install && pnpm test` | 仓库无 `node_modules`，本机无 `pnpm`；任务边界禁止为跑通测试安装依赖 | 测试结论全部为**静态分析**（读断言与夹具），未取得绿色/红色实测 |
| 启动原型 / 接入 GitHub、Feishu | 边界禁止安装与外部服务接入 | Sources 行为只做静态还原 |
| 运行 DSH harness | `peerDependencies` 为 `@deepseek-ai/*` alpha 版，宿主为闭源发行物 | 会话/工具/权限层的运行时行为不可实测 |

**旁证（只读网络查询，非安装）**：`npm view @deepseek-ai/dsh-agent` 返回 `0.1.0-rc.6` 为 `latest`，版本列表含 `0.2.1-alpha.2`（与 `package.json` 的 `engines.dsh: ^0.2.1-alpha.2` 匹配）。即：**依赖在公开 registry 可解析**，"跑不起来"不是版本不存在导致的，而是本研究有意不安装。这条区分很重要——否则会把"我没跑"误报成"跑不了"。

### 2.4 阅读范围

- **全量精读**：`src/core/**`（全部 14 文件）、`src/app/{store,effects,outbox,passes,runtime,assessment,sessions,intake 相关}.ts`、`src/executor/{dsh,background}.ts`、`src/policy.ts`、`src/sources/{kind,registry}.ts`、`src/infra/environment.ts`、`src/index.ts`、`prompts/*.md`；
- **定向读**：`src/core/{tickets,evals}.ts` 生命周期函数、`src/app/tools/main.ts` 工具面、`src/app/notices.ts`、`src/client/*`（仅确认是独立 UI 入口，不纳入架构结论）；
- **文档**：`docs/001-domain.md`、`docs/002-authorization.md`、`docs/003-execution.md` 全文；`docs/007-architecture.md` 的 Store / Effects / Sources / DshExecutor / Dependency rules / Persistence / Model-facing interfaces 各节；
- **测试**：59 个 spec 的 `describe`/`it` 分布、夹具（`tests/fixtures/host.ts`）、`store`/`effects`/`outbox`/`core-engine`/`runtime` 的断言实质；
- **未读**：`src/client/locales.ts`（770 行 UI 文案）、`src/app/migration.ts`（616 行 schema 10→11 迁移细节，只读接口与测试覆盖）、`pnpm-lock.yaml`。

---

## 3. 总体架构

### 3.1 真实依赖关系（来自 import 图，不是文档概念图）

```
                        ┌──────────────────────────────────────────────┐
    DSH Harness（闭源）  │ @deepseek-ai/dsh-agent / dsh-session         │
    peerDeps ^0.2.1-α2  │ dsh-session-persistence / dsh-tools          │
                        │ dsh-subprocess / dsh-skill / dsh-workspace   │
                        │ dsh-permission-presets / dsh-system-prompt   │
                        │ dsh-api-session-controller / client-ui-*     │
                        │ cordis (插件/服务容器) + schemastery + zod    │
                        └───────────────▲──────────────────────────────┘
                                        │ ctx: Context（服务注入）
┌───────────────────────────────────────┴───────────────────────────────────┐
│ src/index.ts  apply(ctx, config)  ── 唯一 DSH 插件入口（index.ts:10）       │
│        └── new Runtime(ctx, machine, restart)   ← Composition Root         │
├────────────────────────────────────────────────────────────────────────────┤
│ src/app/  （应用层：装配 + 适配器 + 查询）                                  │
│   Runtime(59)  Store(51)  Effects(46)  Outbox(22)  Passes(22)              │
│   Sessions  MasterAssessor(89)  Prompts  Settings  setup/http/api/views    │
├────────────────────────────────────────────────────────────────────────────┤
│ src/core/  （领域层：零 I/O，仅 import node:crypto，见 ids.ts:2）           │
│   Engine(24) → Intake / Evals / Tickets / Assignments / Replies            │
│   model.ts(领域对象)  ports.ts(端口)  stage.ts(阶段派生)  memory.ts(内存仓储)│
├────────────────────────────────────────────────────────────────────────────┤
│ 适配器（向外，均实现 core 端口）                                           │
│   src/executor/dsh.ts     → Executor 端口（DSH 会话/工作目录/槽位）        │
│   src/sources/*           → Source 插件 + SourceScope                      │
│   src/infra/*             → 进程环境 / CLI shim / 健康板                   │
│   src/policy.ts           → Policy 端口（gate / revalidate）               │
│   src/client/*            → 独立 React 面板入口（package.json exports ./client）│
└────────────────────────────────────────────────────────────────────────────┘
```

**依赖方向的关键事实**：
- `src/core` 不 import 任何 `src/app` / `src/sources`（`docs/007` Dependency rules 亦如此声明；代码侧 `src/core/index.ts` 全部为相对同层导入可证）。【源码事实】
- `src/sources` 不 import `src/app`；Source 只能经 `SourceHost` / `SourceContext` 触达引擎（`src/app/runtime.ts:51` 的 `declare module` 声明 `Context.orchestrator: SourceHost`）。【源码事实】
- 领域层对上层只暴露**角色化 `Pick` 接口**，共 5 个：`EngineForSources`(261) / `EngineForMainSession`(263) / `EngineForPeople`(265) / `EngineForSettings`(267) / `EngineForExecutor`(269)。这是全仓最强的边界设计。【源码事实】

### 3.2 核心模块职责表

| 模块 | 行数 | 职责 | 关键符号 |
|---|---|---|---|
| `src/core/engine.ts` | 270 | 唯一事务入口；把 Sources / 主 Session / 人 / Executor / Settings 的命令分发到 5 个 part | `Engine`、5×`EngineFor*` |
| `src/core/intake.ts` | 63 | 去重 → 作用域过滤 → 扇出到订阅工单 → 排队 Eval | `Intake.receive` |
| `src/core/evals.ts` | 340 | 批量 Eval、deadline、决策落库、accept 建单 | `Evals.start/decide/expire` |
| `src/core/tickets.ts` | 423 | 工单生命周期：create/bind/attach/resume/retry/restart/end/letGo | `Tickets`、`newAssignment`(381) |
| `src/core/assignments.ts` | 140 | 记录 Executor 与 Worker 的"事实"（started/delivered/read/report/interrupted） | `Assignments.report`(99)、`interrupted`(83) |
| `src/core/replies.ts` | 95 | 出站消息排队与撤回 | `Replies.reply` |
| `src/core/stage.ts` | 26 | **把工单状态派生成"在等谁"** | `ticketStage`(9)、`canRetry` |
| `src/app/store.ts` | 291 | SQLite 仓储 + KV + 设置版本 + 出站收据 + 生成列工作集 | `Store.atomic`(140)、`afterCommit`(159) |
| `src/app/effects.ts` | 161 | 持久化副作用队列（6 种 kind） | `Effects.enqueue`(61)、`attempt`(130) |
| `src/app/outbox.ts` | 52 | 收据 + 顺序 + 逐会话保序 | `Outbox.send/deliver` |
| `src/app/passes.ts` | 69 | 2 秒定时 + 事件触发的合并调度器 | `Passes.pump`(56) |
| `src/app/sessions.ts` | 352 | 主/Worker 会话创建、装饰、投递去重、`noWait` 守卫 | `ensure`(138)、`permissionPresets.set`(152) |
| `src/app/assessment.ts` | 282 | `Assessor` 端口实现：把候选卡**转投**给主 Session，并服务有界读 | `MasterAssessor`(89) |
| `src/executor/dsh.ts` | 673 | `Executor` 端口实现：每工单会话 + 目录 + 槽位 + 事件监听 + 恢复 | `DshExecutor`(207)、`WorkerSlots`(171) |
| `src/policy.ts` | 242 | Policy 设置 schema + `gate()` + `revalidate()` + 版本哈希 | `settingsPolicy`、`policyEffects` |
| `src/sources/registry.ts` | 138 | Source kind 注册/实例/健康/作用域 | `SourceRegistry` |
| `src/sources/github.ts` + `feishu*` | ~1.6k | 两个真实 Source 实现（轮询 + push） | — |

### 3.3 Composition Root 的装配顺序（`src/app/runtime.ts:87-169`）

`Runtime extends Service`（Cordis 服务），构造期固定顺序建对象，**顺序本身承载依赖约束**：

```
mkdir stateDir(91) → lockSync(stateDir, stale:30s)(93) → new Store(stateDir/orchestrator.sqlite)(98)
→ Setup(99) → Prompts(103) → masterId（持久化，KV.runtime.masterId）(104)
→ Commands(106) → Effects(108) → SourceRegistry(109) → Sessions(121) → Settings(126)
→ DshExecutor(128) → MasterAssessor(131) → Outbox(134) → Engine(137) ← 最后装配，持有各端口
→ Passes(157) → SourceContext 依赖(159) → toolHost(162) → ready = initialize()(164)
```

`initialize()`（`runtime.ts:195-215`）在 setup 通过后：装 HTTP 路由 → `sessions.install()` → `executor.install()` → 确保主会话存在 → 同步 Source 成员表 → `executor.resume()`（恢复）→ `passes.start()` → `effects.start()` → 置 health=ready。

**设计要点（值得注意）**：`Engine` 是**最后**装配的，因为它是唯一同时需要 `assessor` / `executor` / `outbox` / `policy` / `scope` 的对象；反向依赖被 `get engine(){ return runtime.engine }` 这种惰性 getter 打断（`runtime.ts:128,131`）。【源码事实】

### 3.4 Engine 的职责与边界

`Engine` 既不是调度器也不是运行时，它是**唯一写事务的边界**（`src/core/engine.ts:19-23` 自述，代码相符）：

- 每个公开方法 = `this.repo.atomic(() => <part>.method(...))`，例如 `receive`(48)、`decide`(100)、`report`、`assignments.interrupted`(240-242)；
- 方法分三类：**请求**（祈使动词，可被拒绝，抛 `UserError`）与**事实**（过去式，如 `assignmentStarted` / `inputsDelivered` / `turnEnded` / `deliveryFailed`）——这条命名纪律在 `docs/007` Dependency rules 明确声明，代码 100% 遵守；
- **边界：Engine 不启动子进程、不建会话、不发网络请求**。它只写仓储 + 通过 `Executor` / `Assessor` / `Outbox` 三个端口"排队"，真正的执行由 `Effects` 在提交后拉起。

### 3.5 外部 Harness 依赖清单（哪些是 DSH 提供，哪些是原型自己实现）

| 能力 | 归属 | 证据 |
|---|---|---|
| Agent 会话生命周期、inbox、turn、`agent/status`、`agent/inbox/claimed`、`session/event`、`agent/error` 事件 | **DSH** | `src/executor/dsh.ts:501-534` 订阅 `ctx.on(...)`；`Sessions.ensure` 调 `ctx.sessionController.*`（`sessions.ts:140-152`） |
| 会话持久化 | **DSH** | `ctx.sessionPersistence.flush()`（`runtime.ts:243`）；`peerDependencies: dsh-session-persistence` |
| 工具注册与守卫 | **DSH**（+ 原型注入 14/6 个应用工具） | `agent.ctx.tools.guard(...)`（`sessions.ts:264`）；工具定义在 `src/app/tools/*` |
| 权限预设 | **DSH** | `ctx.permissionPresets.set(session, 'danger-full-access')`（`sessions.ts:152`） |
| 工作目录/工作区注册 | **DSH** | `ctx.workspaceRegistry.create(cwd)`（`sessions.ts:142`） |
| 子进程 | **DSH** | `ctx.subprocess`（`dsh.ts:239`）；`infra/environment.ts` 的 `runAsWorker` |
| 后台 job / subagent 注册表 | **DSH** | `src/executor/background.ts:12-25` 定义 `Jobs` / `Subagents` 接口，取自 `ctx.get('jobs')` / `ctx.get('subagents')` |
| **领域模型、事务、幂等身份、决策/阶段/授权** | **原型** | `src/core/**`（2,088 行，0 外部 import） |
| **持久化（SQLite schema、迁移、生成列工作集）** | **原型** | `src/app/store.ts`、`migration.ts` |
| **副作用队列、出站收据、调度 pass** | **原型** | `effects.ts` / `outbox.ts` / `passes.ts` |
| **GitHub / Feishu Source（读、游标、去重、回复）** | **原型** | `src/sources/**`（~1.9k 行） |
| **Policy 门禁与 Mandate 复核** | **原型** | `src/policy.ts`、`src/admission.ts` |
| 管理面板（React） | **原型** | `src/client/**`（27 文件） |

**结论【推论】**：原型承担的是"业务领域 + 状态 + 编排"三件事，Harness 承担的是"会话/工具/进程/权限"四件事。**即：它没有自建 Agent Runtime，它是寄生在 Harness 之上的一层"领域内核 + 副作用调度"**。这一点决定了它的架构形态无法直接平移到一个没有等价 Harness 的环境（AIC 即如此）。

---

## 4. 领域模型与身份关系

### 4.1 十个对象的还原（问题 / 生命周期 / 关系 / 可恢复性）

| 对象 | 解决什么问题 | 生命周期 | 与谁关联 | 可恢复? |
|---|---|---|---|---|
| **Trigger** | 把"外部发生了一件事"变成不可变的事实单元，并成为**幂等锚点** | 只创建、不修改（`model.ts:23`，`intake.ts:30` 只 save 一次） | `threads[]`（1..n）、`actor`、`channel`、`meta` | ✅ `trigger` 表 |
| **Thread** | 让 Eval 有串行视窗，让订阅/上下文有归属 | 懒创建（`part.ts:69-71`），长期存活；`pending`/`evaluating` 是瞬态字段 | `subscriptions[]`、`context[]`、`correlated[]`、`meta` | ✅ `thread` 表（含在飞的 `evaluating`） |
| **Decision** | 一次 Eval 的审计结论 | 只创建；可被 `dismissed` 标记 | `evalId`、`threadKey`、`ticketId?` | ✅ `decision` 表 |
| **Ticket** | "被授权的工作项"，**自己拥有状态，不跟随 Session** | open → ended（completed/merged/closed/dropped/stopped）；可被人工消息 resume 回 open | `mandate`、`channels`、`assignments[]`、`inputs[]`、`follows[]`、`origin` | ✅ `ticket` 表 |
| **Assignment** | 把"一次执行尝试"与工单解耦；让"谁在执行"进入领域 | pending → running → ended；**同一时刻只有最后一个可处于 pending/running**（`store.ts:33-35` 生成列注释） | `ticket.assignments[]`（数组下标即世代） | ✅ 内嵌 `ticket.value` JSON |
| **Input** | 把"到达工单的上下文"统一成可投递单位 | 创建 → `undelivered` → delivered → read（`readAt` 三态：undefined/null/时间） | `ticket.inputs[]` / `ticket.undelivered[]` | ✅ 内嵌 ticket |
| **Report** | Worker 对工单的结构化表态（6 态） | `progress/waiting/ready/blocked/failed/dropped`；覆盖式写入 `assignment.report` | Assignment | ✅ 内嵌 assignment |
| **Session** | DSH 的执行容器 | 每 Ticket 一个，命名 `worker-<ticketId>`，**跨 Assignment 常驻** | 与 Ticket **一对一**（不是与 Assignment） | ⚠️ 由 DSH 持久化，**不在本仓 SQLite 内** |
| **Subscription** | 让后续讨论不必重新 @ 也能到达执行者 | Thread 上的 `subscriptions[]` / `context[]` 两个列表；工单结束时**保留**（`tickets.ts:345+` 只 `letGo` 未投递的） | Thread ↔ Ticket 多对多 | ✅ 内嵌 thread |
| **Mandate** | 记录"凭什么可以做这件事、可以做到哪" | **不可变**（`model.ts:126` 注释）；仅"人工 stop"撤回、"Policy 不再成立"使失效 | `ticket.mandate`；`basis` 记录 gate 来源 | ✅ 内嵌 ticket |

**辅助对象**（同样关键）：`Evaluation`（在飞的 Eval，含 `deadline`，`model.ts:136`）、`TriggerDisposition`（`model.ts:42`：`fanout` / `context` / `handbacks` / `acked` / `requeued` / `filtered` / `evalId` / `decisionId`）、`Attention`（待人工回答的问题）、`Follow`（工单跟随的 PR 线程及关闭态）。

### 4.2 身份如何产生

**唯一身份原语**：`key(...values) = sha256(JSON.stringify(values)).slice(0,32)`（`src/core/ids.ts:3-5`）。**所有 id 都是内容派生的**，因此"同输入必同 id"，这是全系统幂等性的根。

| 对象 | 派生式 | 证据 |
|---|---|---|
| Trigger | 由 Source 决定：`key('github-issue', number)`、`key('github-comment', html_url, id, version)`、`key('github-ci', ...)`、`key('feishu', messageId)` | `github-trigger.ts:68,83,94,99,104`；`feishu-trigger.ts:18` |
| Thread | `` `${source}:${id}` ``（非哈希，可读） | `model.ts:12` |
| Eval | `key('eval', threadKey, policyVersion, at, ...pendingTriggerIds)` | `evals.ts:107` |
| Decision | `key('decision', evaluation.id)` | `evals.ts:329` |
| **Ticket** | `key('ticket', evaluation.id)` —— **由 Eval 派生，故"同一 Eval 不能建两张单"在结构上成立** | `evals.ts:311` |
| Assignment | `key('assignment', ticketId, String(assignments.length))` —— **世代序号** | `tickets.ts:381-382` |
| Input | `key('input', ticketId, 'trigger', triggerId[, 'attached'/'note', at])` | `intake.ts:50`；`tickets.ts:130,140,143` |
| Attention | `key('attention', ticketId, question, at)` | `assignments.ts:115` |

**关键设计收益【推论】**：`ticketId = f(evalId)` 使"重复决定"天然合并（`evals.ts:194-206` 直接返回已有 Ticket 的 Decision）；`assignmentId = f(ticketId, 世代)` 使"旧 Assignment 的迟到回调"可被无歧义丢弃（`assignments.ts:136-139` 的 `running()` 同时校验 `liveTicket` 与 `latestAssignment.id`）。

### 4.3 Task 与 Session 是否真正解耦？通过什么机制？

**是真正解耦的，但方向容易被误读。** 机制是三句话：

1. **Ticket 定义自己的状态**：`model.ts:277` + `stage.ts:9`。工单的"在等谁"由 `ticket.delivery / ticket.attention / latestAssignment.report / assignment.state` 纯函数派生，**完全不读 Session 状态**。【源码事实】
2. **Assignment 是一次性绑定**：`newAssignment` 每次 push 新元素（`tickets.ts:381`），retry/restart/resume 都产生**新世代**；旧世代 `state='ended'` 后其一切回调被 `running()` 拒绝。
3. **Session 键是 `ticketId` 而非 `assignmentId`**：`workerSessionId = ticketId => \`worker-${ticketId}\``（`dsh.ts:28`），`ensure()` 幂等（`sessions.ts:140` 先 `resolveAgent`，not-found 才 create）。所以**多代 Assignment 复用同一会话**——上下文连续、成本低；Session 被外部删除时 `deliverQueued` 会重建（`dsh.ts:335-337`）。

**反例校准**：`docs/001` Rejected concepts 明确拒绝 "Ticket state that follows the DSH Session" 与 "一个 Thread 只能有一个活 Ticket"。代码与之相符。【文档声明】→ 已核实为【源码事实】

### 4.4 Ticket 与 Assignment 的关系，以及为什么不是"一个任务一个永久执行实例"

| 维度 | Ticket | Assignment |
|---|---|---|
| 语义 | 被授权的工作项（凭什么 + 做到哪） | 一次执行尝试（谁在做 + 做到哪了） |
| 数量 | 1 | 0..n（数组，按世代递增） |
| 结束条件 | 结果/PR 关闭/dropped/人工 stop | 替换、停止、失败、reported ready/dropped |
| 谁创建 | `Evals.decide` → `Tickets.create` | `Tickets.newAssignment`（create/retry/restart/resume） |
| 幂等锚点 | `evalId` | `(ticketId, 世代下标)` |

**为什么不是 1:1 永久实例**（三条代码级理由）：

1. **恢复语义要求"重开一轮"而非"复活旧实例"**：`Assignments.interrupted`（`assignments.ts:83-92`）只在"最近报告属已沉淀态（waiting/ready/blocked/failed）且其后无新输入"时才保留原 Assignment；否则 `tickets.restart(...)` 生成新 Assignment 并注入 `RECOVERY_NOTE`（`assignments.ts:21`）。若 Assignment 永久，就无法表达"上一轮被重启切断、需带恢复提示重来"。
2. **一次失败/阻塞可能只影响一轮**：`retryTicket` 明确"结束当前 Assignment，在同一会话/目录/分支/PR 上开新的一轮"（`engine.ts` 注释 + `tickets.ts:168-179`）。
3. **并发与槽位以 Assignment 为释放单位**：`stop()` 在 `afterCommit` 里回收槽位与后台工作（`dsh.ts:389-401`），`launchQueued` 先 `slots.reserve` 后 `slots.free`；槽位生命周期 = 一轮执行，而非任务寿命。

---

## 5. Router / Worker 协作机制

### 5.1 角色与真实职责

| 角色 | 载体 | 做什么 | 不做什么（谁保证） |
|---|---|---|---|
| **主 Session**（`orchestrator`，`masterId`） | 单个长期 DSH 会话，持久化 id 存 `KV.runtime.masterId`（`runtime.ts:104`） | 接收候选卡 / follow_up 通知 / worker report relay / 系统 notice；用 14 个工具做 accept / attach / stop / ignore / reply / note / request_status / retry / requeue / settings | 不读代码（**提示词约束**，`prompts/orchestrator.md`；文档自认 `not a tool restriction`）；不写实现计划（提示词）；不等待（`noWait` 守卫是**代码**） |
| **MasterAssessor** | `src/app/assessment.ts:89` | 实现 `Assessor` 端口：把候选卡经 `assessment` effect **转投**给主 Session（`limit: 4`）、给主 Session 提供**有界只读上下文**（`read`）、把主 Session 的判定转成 `AssessmentOutcome` 并交 `Engine.decide` | **不做判定**。判定由主 Session 的 LLM 出，MasterAssessor 只做 schema 校验（`AssessmentSchema`，`assessment.ts:21-34`）+ 转译 + 边界强制 |
| **Executor Session**（`worker-<ticketId>`） | 每工单一个 DSH 会话 + 一个工作目录 | 读上下文、实现、验证、`orchestrator_report`（6 态 + 结构化 `human_action`）、`orchestrator_trigger_handback`、`orchestrator_thread_follow/unrelated`、`orchestrator_ack` | 不路由、不建单、不给别人派活（工具集里没有） |
| **DshExecutor** | `src/executor/dsh.ts:207` | 会话/目录/槽位/launch/deliver/stop/resume；把 DSH 事件翻译成 `EngineForExecutor` 的**事实**调用 | 不做业务判断（不决定工单该不该结束） |

### 5.2 Assessor 与 Executor 是否属于不同的决策层？——**是，且层次不同质**

- **Assessor 的决策是"要不要开始/要不要停"**，产物是 `Decision`（accept/ignore/stop/unavailable），落在 Thread 上，铸出 `Mandate`。【源码事实】
- **Executor 的决策是"这件事该不该由我这张单做"**，产物是 `Report`（6 态）+ 可选 `handback`，落在 Assignment 上。【源码事实】
- 两者**不可互换**：`Evals.decide` 里有硬门 —— `if (outcome.kind !== 'stop') this.leftToWorkers(trigger)`（`evals.ts:196-197`），即"工单已拥有该消息时，主 Session 只能 stop，不能 accept/attach/ignore"。反向亦然：worker handback 后 `Part.handBack` 才 `queueForEval`（`part.ts:42-48`）。

**这是本原型最精致的一处设计【推论】**：用 `followupOwners()`（`model.ts:75-89`，纯函数、只读仓储）把"谁来决定这条消息"从人的判断变成**可计算事实**，从而让两个 LLM 角色不会互相抢活。

### 5.3 五个必答问题

**Q1. Router 是否真正负责调度，而不是仅仅生成 Prompt？——部分是，且只有一半是程序化的。**

- 程序化部分：`decide()` 之后的建单/订阅/排队/启动全自动（`evals.ts:311` → `tickets.create` → `executor.start` → `launch` effect）；主 Session **不负责**"下一个谁跑、跑几次、跑多久"。
- 非程序化部分：**"要不要接这一单"完全由 LLM 判定**。`MasterAssessor` 无任何规则引擎兜底（`assessmentOutcome` 只做"必须逐条评估所有启用规则 / 必须给 intent_evidence / 非 auto 模式降级为 would_accept"，`policy.ts:37-60`）。
- 所以准确表述是：**Router = LLM 判定 + 确定性状态机执行**。它调度的是"授权"，不是"算力"。

**Q2. Worker 是否拥有独立执行上下文？——是，三重独立。**

1. **会话独立**：`worker-<ticketId>` 是独立 DSH Agent，独立引擎档（`WORKER_PRESET`）、独立模型（`settings.executor.model`，`sessions.ts:149`）。
2. **目录独立**：`ticket.execution.directory`（`dsh.ts` `ticketExecution`），`prepare` 命令在工作树父目录跑一次、10 分钟超时（`PREPARE_TIMEOUT_MS`）。
3. **工具集独立**：Worker 额外有 `orchestrator_ack/report/thread_unrelated/thread_follow/trigger_handback`（6 个），主 Session 有 14 个但**没有** `report`；两者共用 `WORK_TOOLS`（`sessions.ts:61-62`）。

**Q3. Router 能否在不持有 Worker 执行上下文的情况下管理任务？——能，机制是"只读卡片 + 有界引用"。**

- 主 Session 收到的一切都是**投影**：候选卡（`cards.ts` + `candidateCard`）、`follow_up` 通知（`notices.ts` `followupNotice`）、`report` relay（`resultRelay`）、`ticket_ended` 收据（`notices.ts:50-53`）。
- 需要细节时只能**按引用拉取**：`orchestrator_read`（主 Session 版）读工单卡片/触发原文；`orchestrator_eval_read` 读**评估期**有界窗口（`TRIGGER_CHARS=4000 / NEAR_CHARS=1200 / WINDOW_CHARS=400 / STUB_CHARS=50`，`assessment.ts:37`）。
- **它永远拿不到 worker 的会话历史**——代码里没有任何 API 让主 Session 读 `worker-*` 会话事件；只有 `Sessions.relay` 单向注入文本。

**Q4. Worker 的汇报如何转化为系统可识别的状态？——三段式：工具 → 端口事实 → 纯函数派生。**

```
worker 调 orchestrator_report(state, summary, human_action?, answers?)
  → src/app/tools/executor.ts → engine.report(ticketId, WorkerReport)        【请求】
  → Assignments.report (assignments.ts:99-134)：
       assignment.report = {state, summary, at}
       attention 增/删/替换（并撤回未发出的旧 reply，:121）
       blocked/failed → 丢弃未投递的自动输入（:126）
       dropped → end(outcome) / ready → followsDone 判定后 end（:129-132）
  → 主 Session 侧由 relay effect 收到文本；UI/工具侧由 ticketStage() 派生展示态
```
**要点**：系统"可识别"的只有 `state` 这个 6 值枚举 + `attention` 这个结构化字段；`summary` 是给人看的自由文本，**没有任何程序消费它**。`docs/001` Rejected concepts 里也明确拒绝"从报告自由文本推断 waiting"。【源码事实 + 文档声明一致】

**Q5. 分离带来的收益与复杂度**

| 收益（有代码依据） | 代价（同样有依据） |
|---|---|
| 主 Session 上下文恒定小：只见卡片与摘要，不受 worker 长上下文污染 | 两个 LLM 角色的边界靠提示词维持，**无工具级强制**（`docs/007` 自认 "prompt rule, not a tool restriction"） |
| Worker 可长时间跑、可被重启而不污染 Router | 每次跨角色沟通都要落盘 + 过 effect 队列（relay/notice 各 1 并发、保序），延迟与写放大 |
| 授权与执行分离 → Mandate 可复核、可撤回 | 需要 `followupOwners` 这类"谁拥有这条消息"的判定，规则复杂（`model.ts:75-89`，注释比代码长） |
| 并发以 Worker Slot 为唯一闸门（`WorkerSlots`，171-199） | 槽位状态是**内存**的（`starting` Map），重启即丢；靠 `resume()` 重算 |
| 人工始终有一条"直接进 Worker 会话"的通道（`agent/inbox/claimed`，`dsh.ts:512-516`） | 这条旁路不进 Ticket 记录，需要 `personal` Map 单独记账（同样内存态） |

---

## 6. 执行生命周期

### 6.1 完整链路（逐跳有落点）

```
[1] Trigger 接收
    Source → passes.receive(trigger)                        passes.ts:34-39
      → engine.receive = repo.atomic(intake.receive)         engine.ts:48
      → 去重: triggers.get(id) 存在即 'duplicate'            intake.ts:23
      → SourceScope: !listened → 存 trigger + filtered 处置  intake.ts:25-29
      → 存 trigger；每 thread 更新 lastAt/correlated         intake.ts:30-48
      → 对每个 subscribed ticket: addInput(human?/context?)  intake.ts:49-52
      → disposition{fanout,context} 落盘                     intake.ts:53-55
      → 若无任何 ticket 拥有它 → queueForEval                intake.ts:58
      → emit('trigger.received')                             intake.ts:60

[2] Eval（由 Passes 2s 定时或 receive 触发）
    engine.evaluateDue()                                     engine.ts:75-85
      → threads.active() 中 evaluating 的过 deadline → expire/requeue（最多 REQUEUES=2 → unavailable）
      → pending 且无 evaluating → evals.start()
    Evals.start: 批 pending → 逐条 policy.gate() → 取最强 strength
      → 生成 evalId、deadline；assessor.request(candidate)    evals.ts:88-118
      → [effect: assessment, limit 4] → MasterAssessor 转投主 Session
      → 主 Session 收到卡片 → engine.candidateDelivered(evalId) → deadline 从此刻起算（evals.ts:53-60）

[3] Decision
    主 Session tool → MasterAssessor.decide → assessmentOutcome → engine.decide
      → Evals.decide（evals.ts:180-207）：
         已建过单 → 直接返回旧 Decision（不可重复建单）
         !stop 且工单拥有 → UserError('workerDecides')
         inferred 且 !admitsInferred → UserError('notExplicit')
         → decideEval → 记录 Decision → emit('decision.recorded')

[4] Ticket 创建 / 关联
    accept → Tickets.create(id=key('ticket',evalId))          evals.ts:311 / tickets.ts:38-56
      → 收集 channels、prepareTicket（Executor 填 execution）
      → newAssignment（世代 0）→ save → 按 trigger.threads 订阅
      → 有 acknowledgement → replies.acknowledgeAccepted
      → executor.start（enqueue launch）→ emit('ticket.created')
    attach → evals.withdraw + tickets.attach + evals.routed   engine.ts:109-120

[5] Assignment 启动
    [effect: launch]，limit = 空闲槽位，paused 时为 0        dsh.ts:225-227
      → launchQueued: 校验 live + 仍是 latest + pending       dsh.ts:243-247
      → slots.reserve(ticketId,'launch')                      dsh.ts:248
      → launch: 目录不存在 → prepareDirectory（10min 超时）    dsh.ts:427-434
      → sessions.ensure(worker-<id>, dir, title,'worker')      dsh.ts:437
      → 清除会话里"上一轮遗留的待投消息副本"                    dsh.ts:443-445
      → sessions.prompt(...,'queue') → engine.assignmentStarted ×2（authorize + 正常路径）

[6] Input 投递
    assignmentStarted → 若有 undelivered → executor.deliver    assignments.ts:41
      → [effect: delivery, limit 4, quiet]                     dsh.ts:230
      → deliverQueued：逐条重读工单状态（工单结束/换代即停）    dsh.ts:262-296
      → 唤醒空闲 worker 占槽（人工消息可用 +1 保留槽）         dsh.ts:275-282
      → deliverInput → sessions.prompt(worker, inputId, text,'steer')
      → engine.inputsDelivered → 清 delivery 失败、置 deliveredTo

[7] Executor 执行
    Worker 会话内 turn 开始/结束由 DSH 事件驱动：
      agent/status(running) → 中止"闲置观察"
      agent/status(idle)    → workerIdle(): 后台 job/subagent 仍在 → 继续占槽；否则 report waiting
      session/event(user/message, source='dsh-superagent') → engine.inputsRead（读确认）
      agent/error → transient() 判定 → 3 次指数退避后 failed

[8] Report → 人工介入 / 继续 / 结束
    report(ready)  → 无 follows → end('completed')；有 follows → 等 PR 关闭
    report(dropped)→ end（或按已关闭 PR 的 outcome）
    report(blocked|failed) → 置 attention? + 扣住自动输入 → 等人工
    PR merged/closed → source.threadClosed → tickets.threadClosed → followsDone → end(outcome)
    人工回复 → intake fan-out → 若工单已 ended 且未被人工 stop → resume（新 Assignment + resumed input）
    人工 stop → mandate 撤回，工单 end('stopped')，此后不再接收
```

### 6.2 Ticket Stage 的派生方式

**唯一派生函数** `ticketStage(ticket)`（`src/core/stage.ts:9-26`），**自上而下第一条命中即返回**，8 行代码覆盖 `docs/003` 的阶段表：

| 顺序 | 条件 | 结果 |
|---|---|---|
| 1 | `ticket.ended` | `ended` |
| 2 | `ticket.delivery` | `person/delivery` |
| 3 | `ticket.attention` | `person/answer` |
| 4 | `latestAssignment.report.state === 'ready'` | `person/review` |
| 5 | report ∈ {blocked,failed} 且 `waitsForPerson` | `person/{blocked,failed}` |
| 6 | 无 assignment 或 `state === 'pending'` | `working/queued` |
| 7 | report `waiting` 或 `state === 'ended'` | `idle` |
| 8 | 其它 | `working` |

**性质【推论】**：阶段是**零存储的派生投影**——没有任何 `status` 字段写库。这使"重启后阶段一致"自动成立（数据在则阶段在），代价是每次读取都要重算（用 SQLite 生成列 `active`/`open` 缩小候选集，`store.ts:30-44`）。

### 6.3 Assignment 的创建 / 结束 / 重试 / 替换

| 动作 | 触发 | 是否新世代 | 旧世代处理 |
|---|---|---|---|
| 创建 | accept（`tickets.ts:50`） | 世代 0 | — |
| 重试 | `retryTicket`（人） | ✅ | `executor.stop(...,'retried')` |
| 重启 | `assignmentInterrupted` 且未沉淀 | ✅ | `endAssignment` + `requeueUntaken` 把未读输入放回队首 |
| 恢复 | 人工消息 resume 已 ended 工单 | ✅ | 旧世代已 ended |
| 结束 | report ready/dropped、PR 关闭、人工 stop | — | `endAssignment` 记录 `endedReason` |

`requeueUntaken`（`tickets.ts:326-334`）= **"已投递但未被 Session 取用的消息"必须重发**，且 `launch` 前会把会话里仍挂着的副本移除（`dsh.ts:443-445`），从而避免"同一消息两份"。

### 6.4 Worker Slot 与并发限制

`WorkerSlots`（`dsh.ts:171-199`）：

- `used()` = 正在跑槽的工单 ∪ 正在启动的预约 —— **启动即占槽**（含 prepare 阶段），避免 prepare 期间超发。
- `launches()` = `max − (running ∪ 非 launch 型预约)`，作为 `launch` effect 的 `limit()`（`dsh.ts:226`）。
- **人工消息可 +1 超发**：`reserve(ticketId,'person')` 允许 `used >= max+1` 才抛 `Later`（`dsh.ts:192-195`）。`docs/003` 解释为"新工作不能挡住一个人继续自己的工单"。这是刻意的公平性倾斜。
- 无槽 → 抛 `Later`（`effects.ts:5`），**不计失败次数**，5 秒后重试（`retry: [5000, 300_000]`）。

### 6.5 后台 Job 与 Subagent 生命周期

- Worker turn 结束后若有 job/subagent 仍在跑，**继续占槽**且不上报 waiting（`dsh.ts` `workerIdle` + `settling` Map）。
- 上限 `BACKGROUND_LIMIT_MS = 30min`：超时杀 job、上报 waiting，subagent 允许继续。
- **handoff（ready/blocked/failed + 无新输入）立即释放槽**，subagent 停止，shell job "留给人工"（如起个服务给人看），不受 30 分钟限制，且**不唤醒** worker（`dsh.ts` `handOff`）。
- Assignment 结束时：杀 job（不唤醒）、释放 subagent、丢弃其唤醒的 turn；关停最多等 `SHUTDOWN_STOP_MS=10s`。

### 6.6 中断与进程重启恢复

`DshExecutor.resume()`（`dsh.ts:537-550`）按 `createdAt` **最旧优先**遍历 open 工单：

| 情形 | 动作 |
|---|---|
| 有 running Assignment | 取消本进程内会话（`keepInbox:true`）→ `stopWork` → `engine.assignmentInterrupted` |
| 最新 Assignment pending 且 `!waitsForPerson` | 重新 `start`（补早期版本漏在 effect 队列之外的） |
| 最新 report 已沉淀 | `Assignments.interrupted` 不重启，只投递等待中的输入（`assignments.ts:89-91`） |
| 未沉淀 | `tickets.restart` + `RECOVERY_NOTE`（要求先查 worktree / git / GitHub，勿重复外部操作） |

**恢复的真实边界【源码事实 → 重要】**：`resume()` 恢复的是**领域层**；以下 Runtime 状态**重启即丢**且不重建或重建不完整：`Effects.tasks`（在跑的 effect 由 DB 行重试）、`WorkerSlots.starting`、`DshExecutor.transient`（transient 重试计数）、`resuming`、`settling`、`stopping`、`left`、`personal`、``cancelled` (WeakSet)、`joins` (WeakMap)。这些丢失的后果被封在 `Later` / 幂等 id 之内，不是数据损坏，但**"3 次 transient 重试"的计数会重置**——即重启可能把一次 3 次退避变成再来 3 次。

### 6.7 重复投递、消息丢失、重复执行：四层防线

| 层 | 机制 | 强度 |
|---|---|---|
| 外部事件重复 | 确定性 Trigger id（`github-trigger.ts:68-104`）+ `cursorAt = started − 5000ms` 重叠窗（`poll.ts:15-16`） | **强**（内容寻址，重叠安全） |
| 消息重复投递 | `Sessions.prompt(requestId)` → `AgentDelivery` 按 `messageId(key(requestId))` 去重（`sessions.ts:162-169`）；`agent.inbox.remove` 清遗留副本（`dsh.ts:443-445`） | **强** |
| 外部副作用重复 | **无程序化去重**。仅 `RECOVERY_NOTE` 提示词（`assignments.ts:21`）+ PR 绑定按"分支最后一段 = 工单短名"（`docs/003`） | **弱（提示词级）** |
| 出站消息重复 | `outbox` 收据 `INSERT OR IGNORE`（`store.ts` `receipts.add`）+ `settle` 时若无 pending 行则**重建**收据以防重排队（`receipts.settle`） | **强** |

**必须明确区分**：`docs/003` 的 "Restart" 一节**承认**恢复依赖 Agent 遵守恢复提示词（"Do not repeat an already completed external operation"）。这是设计者已知的、写在文档里的边界，不是遗漏。

### 6.8 四类状态的分离（沿任务书要求）

| 类别 | 内容 | 落点 |
|---|---|---|
| **已持久化的事实** | Trigger、Thread、Decision、Ticket（含 assignments/inputs/follows）、effect 行、outbox 收据、KV（游标/设置版本/masterId） | SQLite 表 + `kv` |
| **运行时状态** | 槽位预约、transient 计数、settling/stopping/left/personal Map、在跑的 effect task、DSH 会话内存态、job/subagent 注册表 | 进程内存 / DSH |
| **由持久化记录推导的状态** | `ticketStage`、`waitsForPerson`、`canRetry`、`readUntil`、`followupOwners`、`followsDone`、`readBefore`、生成列 `active/open` | 纯函数 + SQL 生成列 |
| **仅靠 Agent 遵守的约束** | 不重复外部操作、不擅自合并 PR、主 Session 不读代码、不自行返工、auto-merge 条件、只以部署账号行动 | `prompts/*.md`（见 §10.3 清单） |

---

## 7. 状态、事务、事件与副作用

### 7.1 SQLite 数据模型（`src/app/store.ts:71-87`）

| 表 | 主键 | 内容 | 写者 |
|---|---|---|---|
| `trigger` | `id` | Trigger JSON + `at`（ISO 归一化，使时间可字典序比较） | Engine |
| `disposition` | `id` | fanout/context/handbacks/acked/requeued/filtered/evalId/decisionId | Engine |
| `trigger_thread` | `(thread,id)` | 时间线索引（含 `human` 位），支持 `<at>|<id>` 游标分页 | Store |
| `thread` | `key` | 聚合 JSON + 生成列 `active`/`subscribed` | Engine（`meta` 由 Source 写） |
| `ticket` | `id` | 聚合 JSON + 生成列 `open`/`active` | Engine |
| `decision` | `id`（+ `thread` 索引） | Decision JSON | Engine |
| `effect` | `(kind,key)` | `value,seq,generation,attempts,error,due,since` | Effects |
| `outbox` | `id` | 收据 JSON + 生成列 `pending`（`ticketId + ' ' + channel.thread`）/`dropped` | Outbox |
| `kv` | `key` | 其余全部（游标、设置版本、会话 prompt 版本、masterId） | 各所有者 |

**SQLite 配置**：`journal_mode=WAL; synchronous=FULL`（`store.ts:64`）；文件 `0o600`、目录 `0o700`（`store.ts:59,63`）。

**生成列工作集**是本原型一个被低估的工程技巧：用 JSON 生成列 + partial index 把"活跃工作集"下推到数据库（`store.ts:30-44`），使 `evaluateDue()` 每 2 秒不必全表扫描。生成列定义变化时自动 DROP+ADD（`store.ts:103-120`）。【源码事实】

### 7.2 Engine 单写入者设计

不是"锁"，而是**结构**：

1. 所有领域写都在 `Engine` 的公开方法里，而每个方法都是 `repo.atomic(...)`（`engine.ts` 全文，无一例外）；
2. 上层只能拿到**角色化 `Pick`**（261-269），拿不到裸 `Store`——`SourceContext` / `tools` / `http` 都只拿到所需方法；
3. **已知的三处越界**（作者自己写在文档与代码注释里）：
   - Source 直接写 KV 游标（`SourceContext.state`，`source-context.ts:48-51`）；
   - Source 直接写 `thread.meta`（`threads.describe` / `patchMeta`，`store.ts:212-231`）；`feishu-loops.ts:32` **每收到一条消息就写一次** thread meta（热路径写放大）；
   - `migration.ts` 在启动期直接写各表。
   三者均不触碰 Trigger/Ticket/Decision 的语义字段，故未破坏聚合不变量。【源码事实】

### 7.3 每个聚合的事务边界

- **一个工单更新 = 一个事务**：`evaluateDue()` 对**每个** thread/ticket 单独 `this.repo.atomic(...)`（`engine.ts:77,80,83`），不做一个大事务。
- **一条 Trigger 的全链路 = 一个事务**：`receive` 一个 `atomic` 内完成 去重→存储→扇出→排队→处置头→emit（`engine.ts:48`）。
- **accept = 一个事务**：建单 + 建 Assignment + 订阅 + ack 排队 + emit（`evals.ts:311` → `tickets.create`）。`store.spec.ts` 有对应断言（"accept atomicity（ticket+subscriptions+ack or none）"，`core-engine.spec.ts:136`）。

### 7.4 `afterCommit` 的作用与实现

`Store.atomic`（`store.ts:140-157`）用 **SAVEPOINT 嵌套**，`committed` 是**按层级的回调数组**：

```ts
const level = this.depth++            // 层级
this.committed[level] = []            // 每层独立收集
SAVEPOINT / operation() / RELEASE      // 成功
catch → ROLLBACK TO + RELEASE → throw  // 失败：本层回调随层丢弃
finally → 取出本层 actions：level>0 则上抛合并，否则逐条执行（错误只 report，不失败已提交事务）
```

**语义**：`afterCommit` 在**最外层提交后**执行；**回滚的层级其回调永不执行**；回调抛错只上报（`report`，默认 `ctx.logger.warn`，`runtime.ts:97`）。`store.spec.ts` 有 4 条针对性断言（commit-only、rollback-discard、error-isolation、nested parity）。

**为什么要它**：`DshExecutor.stop` 必须在"工单确实结束"之后才取消会话 turn（`dsh.ts:389-401` 注释："so a rollback leaves the worker working, and a launch the same transaction queued starts after it"）。这是"**内存动作不能先于持久化事实**"的经典解法。

### 7.5 Effects 队列（本原型最可移植的机制）

**六种 kind**（`effects.ts:11-24`）：`assessment`(4) / `launch`(槽位) / `delivery`(4,quiet) / `relay`(1,ordered) / `notice`(1,ordered) / `reply`(1)。

| 属性 | 实现 |
|---|---|
| 事务内入队 | `enqueue` 直接写 `effect` 表，随后 `kick()`（`queueMicrotask`），真正执行仍在提交后（`effects.ts:61-66,84-88`） |
| 同 kind+key 合并 | `ON CONFLICT(kind,key) DO UPDATE`，保留 `seq`（队列位次不变）、**`generation+1`**、`attempts=0`、`due=now`（`effects.ts:62-63`） |
| 防"运行中覆盖" | `attempt` 的 DELETE/UPDATE 都带 `kind,key,seq,generation` 四元组（`effects.ts:134-144`）——**运行中被替换的行不会被旧结果误删** |
| 顺序语义 | `ordered` kind 只取 `ORDER BY seq LIMIT 1`，且**失败即堵住后续同 kind**（`effects.ts:109-113`） |
| 背压/暂停 | `limit()` 返回 0 → 完全不启动（pause 期间全部以 0 处理） |
| 退避 | `delay = min(max, base * 2^min(attempts,16))`；`Later` 例外：不计失败、按 `retry[0]` 重排 |
| 关停 | `drain()` 停止启动、等在跑；**运行中的行不删、不标失败**（`effects.ts:136-137`），下次启动重试 |
| 健康 | 每 kind 一个 health 条目；连续 3 次失败 → `error`；`quiet` kind（delivery）不上报 |

**为什么把副作用放在事务提交后**：因为副作用不可回滚（发消息、开会话、起进程），而领域写入可以回滚；把二者绑在同一事务里会导致"回滚了但消息已发出"。Effect 队列是**事务与外部世界之间的唯一接缝**。

### 7.6 Outbox 与消息回执

`Outbox`（`src/app/outbox.ts:22-52`）是**在 Effects 之上的一层业务保序**：

- `send`：先 `receipts.add`（`INSERT OR IGNORE`，**同 id 只入一次**），成功才 `enqueue('reply', id)` —— 同一 `atomic` 内完成（`outbox.ts:29-34`）；
- `deliver`（reply handler）：paused/未安装 Source → `Later`；**同工单同会话前序未发完 → `Later`**（`receipts.behind(id, 3)`，`store.ts` 的 `behind` 查询）；channel 被忽略 → `settle('channelIgnored')`；`gone` → `settle('channelGone')`；成功 → `sent`；
- `withdraw`：删 pending 收据 + `cancel('reply', id)`；**正在发送时撤回**→ `settle` 会**重建**收据（`store.ts` `receipts.settle` 的 `INSERT OR IGNORE` 兜底），防止 id 被再次排队（`runtime.spec.ts:1210-1216` 有断言）。

**这是"收据表 + effect 行"双写**：收据管幂等与终态，effect 行管重试计数与 due 时间。二者分工清晰。【源码事实】

### 7.7 失败重试与退避总表

| 层 | 退避 | 上限 | 耗尽后 |
|---|---|---|---|
| Effect（通用） | 2s × 2^n | 60s | 持续重试 + health error（不丢弃） |
| launch | 5s × 2^n | 300s，**3 次** | 工单 `failed`，等人工 |
| reply | 5s × 2^n | 300s | 持续 + 成为系统问题 |
| Worker turn transient | 15s × 2^(n-1)，3 次 | — | `failed` |
| Feishu 消费者重启 | 1s → 60s | — | 跑满 60s 后重置 |
| Feishu backfill / 群名 | 固定 60s | — | 不阻塞其它群 |
| GitHub 轮询 | **无指数退避**，固定间隔；仅 health 升级 | 24h 后放弃单个重试项 | 记 `pollError` 于 thread |
| Eval 超时 | `REQUEUES=2` | — | `unavailable` Decision |

### 7.8 `DomainEvents` 的真实消费者

**唯一消费者**：`Runtime` 传给 `Engine` 的 `emit` 回调（`runtime.ts:138-153`）。它做三件事，全部在同一事务内：

1. 非静默期（`quiet===0`）→ `eventNotice(event)` → `sessions.notify(...)` → **enqueue `notice` effect**（只对 `ticket.ended` / `trigger.requeued` / `thread.unsubscribed`）；
2. `trigger.received | ticket.resumed | trigger.followup` → `followupNotice(...)` → `sessions.relay(...)` → **enqueue `relay` effect**；
3. `ticket.ended` → `pullEndNotices(...)` → `outbox.send(...)`（给 IM 线程发 PR 结局通知）。

**结论【源码事实】**：`DomainEvents` 是**进程内的同步通知枚举**，不是事件溯源、不是总线。它没有：持久化事件流、多订阅方注册、跨进程投递、重放能力。**它的价值仅限于"让 Runtime 不用轮询就能知道该发什么通知"**。`docs/007` 甚至没给它独立小节，与代码实际情况一致。

### 7.9 Passes 的调度机制

`Passes`（`passes.ts:22-68`）：`setInterval(2000)` + 事件触发（`receive` 落库成功即 `request()`）。**同一时刻只有一个 pump**，并发调用者被合并为"跑完再跑一次"（`pumpAgain`，`passes.ts:59-61`）。`pumpOnce` = `effects.kick()` + `engine.evaluateDue()`。失败只改 health，不中断循环。

**注意**：这是**轮询式调度**（2 秒粒度），不是精确定时。Eval deadline 精度 = 2 秒 + 事务耗时。【源码事实】

### 7.10 进程锁、启动与关闭

- **单进程**：`lockSync(stateDir, { stale: 30_000, onCompromised })` 在**打开 SQLite 之前**（`runtime.ts:91-93`）；锁失效 → `runtimeHealth=error` + `stopped.abort()`。
- **启动**：`ready = initialize()`（164）→ setup 未通过则停在 `paused/setupPending` 并**仍注册 HTTP**（便于人在 UI 里修配置，`runtime.ts:196-200`）。
- **关闭**（`shutdown`，217-250）：置 closing → `passes.stop()` → abort lifetime → `assessor.stop()` → 对所有会话 `agent.cancel({kind:'user'}, {keepInbox:true})` → `Promise.allSettled([passes, effects.drain(), agents.whenIdle()])` → `executor.shutdown()/dispose()` → `sessions.dispose()` → 释放 HTTP → `sessionPersistence.flush()` → `store.close()` → **最后**释放目录锁（顺序注释在 `runtime.ts:246-248`：先关库再放锁，防止别的进程在写中途开库）。

### 7.11 六个必答问题

**Q1. 是否存在独立 Event Bus？——不存在。** 无总线、无订阅注册表、无跨进程通道。见 §7.8。

**Q2. `DomainEvents` 与持久化 `Effects` 是否同一种机制？——不是。**
`DomainEvents` 是**同步、易失、枚举型通知**（emit 完就没了）；`Effects` 是**异步、持久、可重试的行**。二者的唯一连接点是：`emit` 回调**在事务内**把事件翻译成 effect 行。若无 `Effects`，事件就只是内存通知；若无 `emit`，Effect 行就没人创建。

**Q3. 哪些是权威事实，哪些是派生投影？** 见 §6.8 表。一句话：**JSON 聚合行是权威**，生成列、`ticketStage`、`waitsForPerson`、`followsDone`、`active/open` 全是投影。

**Q4. 为什么把外部副作用放在事务提交后？** 见 §7.5 末段。核心：**不可回滚的动作不能与可回滚的写入同事务**。

**Q5. Outbox 如何处理崩溃与发送失败？**
崩溃：`effect` 行仍在（`drain` 不删运行中的行）→ 下次 `start()` 依 `due/seq` 重放；收据 `pending` 保持 → 幂等可重入。
发送失败：退避重试到 300s 上限、持续重试；`attempts` 记在 effect 行、`error` 前 1000 字符留存；连续 3 次成为系统问题（`FAILURES_BEFORE_ERROR`）。不可达（gone/ignored）→ `settle` 成 `dropped` 并保留下次不再排队。

**Q6. 它是"事件驱动"还是"事务型领域核心 + 持久化副作用队列"？**
**后者，且是教科书式的一次实现。** 判定依据：(1) 无事件存储/重放；(2) 无多订阅方；(3) 状态变更的**驱动源**是外部调用（Source push/poll、工具调用、2 秒 pump），不是事件流；(4) 唯一的异步机制是副作用队列，服务于"外部动作"，不服务于"领域决策"。若用"事件驱动"描述它，会导致后续所有架构类比失真。【推论】

---

## 8. 授权与安全

### 8.1 四层必须分开讲的"授权"

| 层 | 机制 | 谁强制 | 强度 |
|---|---|---|---|
| **业务授权** | Gate（`policy.ts` `gate()`）+ Admission 表 + Mandate + `revalidate()` | **代码**（确定性，可测） | 强 |
| **Agent 指令约束** | `prompts/*.md`（"不读代码"、"不合并 PR"、"只以部署账号行动"、"不重复外部操作"） | **LLM 自律** | 弱 |
| **Harness 工具权限** | 角色工具集（主 14 / Worker 6 + `WORK_TOOLS`）；`tools.guard(noWait)`；`permissionPresets = 'danger-full-access'`（`sessions.ts:152`） | **代码/宿主** | 中（工具面收窄，但**权限档是最高档**） |
| **OS/进程级边界** | `blockedCommands` → `worker-bin` shim（按名失败）；`git` 隔离（`GIT_CONFIG_NOSYSTEM`、清 token、`GIT_ASKPASS:''`）；独立工作目录 | **PATH 级 shim** | 弱（文档自认） |

**必须强调**：`docs/003:80` 明写 "These wrappers and directories establish defaults, not a security boundary. A worker can still execute a program by absolute path."（`src/infra/environment.ts:1-6` 同义）。**即：Agent 层的"我不该做"没有任何强制力，只有业务授权层有。**

### 8.2 Policy / Gate

`gate(trigger, thread, tickets)`（`policy.ts:191-215`）分层：

```
非人类 → machineGate：只允许 (a) 在 bots 列表里的机器人（→ inferred）或 (b) 无 actor 的系统/CI 事件；
                            且必须"被 @ 到"或"该作用域 observe 全部消息"；否则 not_human
人类   → allowed 且 addressed            → explicit（via 'addressed'）
       → 计算 admission cell（listed×addressed 三格）
       → 不可 addressed 且作用域不 observe → ignore
       → cell === 'explicit'             → explicit
       → 工单已参与该 thread 且 (allowed 或 mode≠off) 且非"私聊+未授权" → followup（explicit|inferred）
       → cell === 'inferred' 且 mode≠off → inferred
       → 否则 not_a_member / admission_ignored / no_mention
```

**要点**：`source scope` 不属于 Policy（`ports.ts:17` 注释明确："Source scope is not part of Policy"），它由 `SourceScope` 端口独立提供并在 **Intake 里先于 gate** 生效（`intake.ts:25-29`）。这是"渠道可达性"与"谁有权限"的分离。

### 8.3 Mandate 与 revalidation

- Mandate 不可变，含 `strength / policyVersion / basis / actor / scope`（`model.ts:126-133`）；`basis.via ∈ {addressed, followup, admission, listed, bot}`，每种的复核规则不同（`policy.ts:224-241`）。
- **何时期复核**：`settingsPolicy().revalidate` 在 `policyEffects` 里对每个 open ticket 计算（`policy.ts:141-168`），并在"已 ended 工单被人工消息 resume 前"校验（`tickets.ts` resume 路径）。
- **Policy 变更不吊销 Mandate，而是投递差异**：`policyEffects` 产出 `{rules:[{change:'changed'|'disabled',instruction}], proactive:false, requesterAllowed:false}`，经 `tickets.policyChanged` 变成一条 `policy-changed` Input，worker 读到 `policyMessage()` 生成的自然语言指令（`dsh.ts:186-196`）。**这是"通知"而非"收回"**——`docs/001` Rejected concepts 明确拒绝 "Cancelling running Tickets on a Policy change"，理由是"取消会留下半成品"。【源码事实 + 文档一致】

**推论（重要）**：这意味着**授权层可以在工单存活期间不再成立，但工单不会自动停止**，只能靠 worker 读指令后自行 `dropped`。程序化保证到此为止。

### 8.4 人工批准 vs 自动接纳模式

`accept mode` 三值（`model.ts:104` / `policy.ts:86`）：`off` / `observe` / `auto`。

| 模式 | inferred 候选 | explicit 候选 |
|---|---|---|
| `off` | 不可准入（除 explicit admission cell） | 正常 |
| `observe` | 可评估，accept 降级为 `ignore` + `audit.would_accept`（`policy.ts:48-52`） | 正常 |
| `auto` | 可接受，但**必须**有 ≥1 条启用规则被匹配且 `directionAllowed` | 正常 |

**`directionAllowed`** 是本原型最"产品化"的一条判据（`policy.ts:29-32`）：accept 必须同时满足 `implementation_requested && target_basis !== 'undetermined' && !requires_design_decision`。即：**"方向未定 → 只能观察，不能开工"**，且必须给出 `evidence`（≤700 字符）与 `intent_evidence`。【源码事实】

### 8.5 Worker 工具权限与执行隔离

- 工具集：Worker 有 `ack/report/thread_unrelated/thread_follow/trigger_handback` + `orchestrator_read`（6 个），**没有** route/note/retry/settings（`docs/007` Executor tools 表；`src/app/tools/executor.ts`）。工单结束后工具调用被拒（`docs/007`）。
- 权限档：**两个角色都是 `danger-full-access`**（`sessions.ts:152`）。即工具面收窄是"给不给这个工具"，不是"这个工具能否越过权限"。
- 目录：每工单一个 `executionRoot(settings, stateDir)/<name>`，`prepare` 命令 `sh -c` 在父目录跑、10 分钟超时、失败即 `PrepareFailed`（**不自动重试**，因为"目录已存在即视为已准备"，`dsh.ts:36-42` 注释——这是一个真实的、被注释清楚的设计权衡）。
- 命令限制真实强度：`blockedCommands` 写进 `worker-bin` 前缀 shim，**按名拦截**（`environment.ts:102`）；`WORKER_COMMANDS = ['gh','git','lark-cli']` 不可屏蔽（`environment.ts:17`）；**绝对路径可绕过**。
- 环境隔离：剥离 `GH_TOKEN/GITHUB_TOKEN`、清 `GIT_DIR` 等定位变量、禁交互式凭据、清 operator 身份变量（`environment.ts:47-62`）。这防的是"误用宿主仓库/身份"，防不了"恶意"。

### 8.6 外部消息来源的身份验证

- **无 webhook、无签名校验**：全仓无 `hmac` / `signature` / `x-hub-signature` 符号；唯一 HTTP 面是 loopback 管理 API（`http.ts:230-237`）。
- GitHub：真实性来自**出站已认证的 `gh api` 读取**（`commands.api`），payload 不做二次校验；actor 身份**按 API 返回值记录**，`isHumanLogin` 只是命名约定（`!/\[bot\]$/ && type==='User'`，`github-trigger.ts:44-47`），文档自认"review bot 用个人账号也算 human，靠提示词分辨"。
- Feishu：只过滤机器人自己的消息（`feishu-trigger.ts:33`），其余一律信任；`sender_type==='user'` 是**对方自述**，无名册校验。
- 因此：**这是"对声称身份做授权"，不是"验证身份"**。授权层（§8.2）拿到的是不可信输入里的 `actor.id`。

---

## 9. Source 扩展机制

### 9.1 接口

**`SourceKind`**（`src/sources/kind.ts:85-114`）：**必填只有 4 项**——`kind`、`schema`(zod)、`fields`、`health`。其余全可选且**按存在性门控**：`facts?` / `scope?` / `channel?` / `threadContext?` / `find?` / `repliesTo?` / `policy?` / `refreshLabels?` / `environment?`。

**唯一入域门**：`SourceContext.receive(trigger)`（`host.ts:41-42`）。注释明确契约："callers should await completion before advancing read cursors"。

### 9.2 SourceRegistry

- 以 `kind.kind` 字符串为键，**一 kind 一实例**；重复注册**抛错**（`registry.ts:21`）；
- 健康条目由注册独占：`sync:` 前缀被拒（22-25），已占用则拒绝整个注册并回滚（28-32）；
- 实例启用 = 存储 `enabled` **且** 配置能解析；配置非法 → **静默禁用 + 回到默认值**（`registry.ts:134-137`）——这是一个**可观测性陷阱**（配置坏了看起来像关掉了）；
- 孤立实例（kind 未安装）保留并显示，`scope()` 返回 `source_not_installed`（47, 126）。

### 9.3 外部事件如何进入（两条链路）

**GitHub = 纯轮询，无 webhook**（`github.ts:127-311`）：

```
watch → loop → pollRound（每轮固定顺序、各自独立失败）
  pollNotifications  → readNotified（逐 Issue/PR 读）
  pollRepository     → readStream(issues|comments|review-comments)
  pollBranchCi       → 默认分支 CI
  pollTicketPulls    → 已订阅工单的 PR
  pollThreads        → 已订阅 thread
  末尾：failures 非空则 throw（健康升级），否则 sleep 到下一轮
每次读到事件 → ctx.receive(trigger) → Engine
```

**Feishu = push 为主 + 轮询补偿**（`feishu-loops.ts:18-19`）：`event consume` 子进程 stdout 逐行 JSON → `feishuTrigger` → `receive`；`backfillLoop`（60s）按群/主题补历史；`chatNamesLoop` 拉群名。

### 9.4 Trigger ↔ Thread 的关联

| Source | thread id 规则 | 证据 |
|---|---|---|
| GitHub | Issue/PR 用 `github:<number>`；默认分支 CI 用合成线程 `github:ci:<branch>` | `github-trigger.ts:69,85,100` |
| Feishu | `feishu:<chatId>:<rootId ?? messageId>`（主题=root，否则消息自身） | `feishu-trigger.ts:16,37-38` |

Thread 由 Engine **懒创建**（`part.ts:69-71`）。回复地址用 `ChannelRef{source,thread,address}`；`repliesTo` 让 Feishu 的回复链映射到父 Trigger（`feishu.ts:70-71`）。

### 9.5 去重、失败处理、游标

- **去重**：确定性 trigger id（§4.2）；`poll.ts:15-16` 的 `cursorAt = started − 5s` 刻意重叠，靠 id 幂等吸收。
- **游标**：全部落在 `kv`（`src/kv.ts:40-57`），共 12 类键：`github-since` / `github-retry` / `github-cursor:<n>` / `github-stream:<id>` / `github-branch-ci` / `github-ci:<n>` / `feishu-chats` / `feishu-history:<chat>` / `feishu-history-threads:<chat>` / `thread-seen:<thread>` / `thread-initialized:<thread>` / `source-labels:<source>`。
- **唯一事务化游标推进**：`github.ts:341`（`since` + `retries` 同事务写）。其余为裸 `set`，**推进与 `receive` 不同事务**——正确性靠"id 幂等 + 5 秒重叠"兜底，而不是原子性。
- **失败**：410 视为 dropped 不再失败；404 **刻意重试**（私有库权限丢失）；中断流式读取**不推进游标**（`github.ts:230,394,441`）；单条坏数据**跳过并计数**（`commands.ts:42-48`），越界/分页不前进则**硬错**（`feishu-loops.ts:188-193`）。

### 9.6 Source 与 Engine 的写入边界（实测越界清单）

| 越界写 | 位置 | 频率 |
|---|---|---|
| `state.set/get`（KV 游标） | `source-context.ts:48-51` | 每轮 |
| `threads.describe`（label/url/facts） | `store.ts:212-220` | 事件级（`feishu-loops.ts:32` **每条消息**） |
| `threads.patchMeta`（Source 自有键） | `store.ts:222-231` | 事件级（`pollError` 每轮） |
| 正确入域的三个（经 Engine） | `tickets.bindThread` / `threadClosed`（`source-context.ts:62-63`）、`notify`→Outbox（66） | — |
| 完全只读 | `admission-context.ts`（无写） | — |

### 9.7 是否真正解耦？——**部分解耦【推论】**

**成立的部分**：领域核心零 Source import；新渠道只需实现 `SourceKind` 并注册（`docs/008` Cookbook 就是"加一个 Source"）；`SourceScope` 让"可达性"与"授权"分离。

**不成立的部分（作者自己列在 `docs/007` "Source-specific dependencies"）**：

| 泄漏点 | 位置 |
|---|---|
| Outbox 里硬编码 Feishu 字数限制 | `outbox.ts` `checkedImText`（`message.channel.source === 'feishu'`） |
| `links.ts` 解析 Feishu 消息链接；Runtime 读 `feishuSettings` | `src/app/links.ts` |
| `cards.ts` 用 `pullOf`（GitHub 概念） | `src/app/cards.ts` |
| Runtime 发 `pullEndNotices` | `runtime.ts:151` |
| Executor 工具用 `readPull`/`claimPull`（GitHub context） | `src/app/tools/executor.ts` |
| MasterAssessor 用 `readRepositoryPath`（GitHub 读文件） | `assessment.ts:11` |
| Sessions/Prompts 只注册 GitHub/Feishu 内置技能 | `src/app/prompts.ts` |
| Setup 只探测两个 Source 的账号字段 | `SETUP_FIELDS` |

**判断**：这是"一个部署两个渠道"的合理取舍，不是可复用框架。若 AIC 想借鉴，只能借**接口形状**（4 必填 + 可选能力按存在门控 + 唯一 `receive` 门 + 健康条目独占），**不能借这 8 处泄漏的现状**。

---

## 10. 测试与工程可信度

### 10.1 规模与分布

| 指标 | 值 |
|---|---|
| spec 文件 | 59 |
| 用例 `it/test` | 820 |
| `describe` 块 | 75 |
| 测试代码 | 14,960 行（≈ 源码 1:1） |
| 最大三个 | `runtime.spec.ts` 1,796 / `core-engine.spec.ts` 1,621 / `sources.spec.ts` 1,407 |

### 10.2 真实度（不是数量）

**强项**：

1. **用真库**：`Store` 是 `node:sqlite` 的 `DatabaseSync`（`store.ts:2,60`）；`store.spec.ts` / `effects.spec.ts` 全部用 `mkdtempSync` 下的**真实文件**，不用 mock。
2. **重启用真重启**（但仅 3 处）：`runtime.spec.ts:105` 的 `restart()` = `runtime.stop()` → 读同一 sqlite 目录 → **新 Context + 新 Runtime**；夹具同构（`tests/fixtures/host.ts:247-253`）。
3. **迁移专项**：`migration.spec.ts` 539 行，覆盖 schema 10→11 的每条记录形态与"拒绝过旧/过新库"。
4. **反例测试**：`core-engine.spec.ts` 有"过期 Eval 被拒""已建单的 Trigger 重放返回旧 Decision""迟到启动的被替换 Assignment 是 no-op"等**失败路径**断言。
5. **`store.spec.ts` 对 afterCommit 的 4 条语义断言**（只在提交后跑、回滚丢弃、回调抛错隔离、嵌套与 SQLite/内存一致）——这是最容易写假的地方，写实了。

**弱项（决定"可信度没有数字看起来那么高"）**：

| 弱项 | 证据 |
|---|---|
| `core-engine.spec.ts` 用 `MemoryRepositories` + 桩 Assessor/Executor/outbox，`settle()` 手写 launch+delivery（`core-engine.spec.ts:16-60`）→ **端到端投递/启动不在其覆盖内** |
| "恢复"多数是**进程内** `runtime.executor.resume()`（`runtime.spec.ts:525,804,809,1610,1634`；`runtime-concurrency.spec.ts:544,600,689,705,717`），只有 `runtime.spec.ts:1454,1668,1756` 真重启 |
| `effects.spec.ts` 的"重启"= 同一 `Store` 上 `new Effects(...)`（`effects:114,183`），既非新进程也非新库 |
| 中断靠直接调 API 模拟（`runtime.engine.assignmentInterrupted(...)`，`runtime.spec.ts:1425`），不是杀进程 |
| `outbox.spec.ts` 仅 2 个用例；**没有"同一 id 在真实通道上发两次只发一次"的断言**（幂等只在收据层 `INSERT OR IGNORE` 有覆盖） |
| 顺序/去重类断言多依赖 `JSON.stringify(mock.calls)` 的间接证据（`outbox.spec.ts:17-28`） |
| 少数 `it` 体量极薄（`runtime-concurrency.spec.ts:355,358,361` 一行体） |

### 10.3 只有提示词约束、没有程序化保证的重要行为（清单）

| 行为 | 载体 | 程序化保证 |
|---|---|---|
| 主 Session 不读代码/日志 | `prompts/orchestrator.md`、`shared.md`；`docs/007` 自认 "not a tool restriction" | ❌（工具仍给 `bash`/`read`） |
| 不擅自合并 PR / 不开 auto-merge | `prompts/orchestrator.md`、`worker.md`、Delivery requirements | ❌ |
| 不重复已完成的外部操作 | `RECOVERY_NOTE`（`assignments.ts:21`） | ❌ |
| 不自行扩大工单范围 | `mandateInstructions`（`dsh.ts:90-97`） | ❌ |
| Router 不把请求改写成实现计划 | `prompts/dispatch.md` | ❌ |
| 不等待（sleep/长 job wait） | `noWait` 守卫（`sessions.ts:77-86`）+ `tools.guard` | ✅ **是唯一被代码强制的提示词纪律** |
| 校验评估 schema（逐条规则、intent_evidence） | `AssessmentSchema` + `assessmentOutcome` | ✅ |

### 10.4 有测试但生产路径不调用的机制

| 机制 | 状态 |
|---|---|
| `SourceContext.notify`（Source 主动发消息） | 暴露且被测试/实现，但**当前两个 Source 都不调用**（`source-context.ts:66`） |
| `orchestrator_eval_read` 的 `image` 资源 | 仅 Feishu 有实现；GitHub 无 |
| `sync:<id>` 健康通道 | 仅为 `policy.sync` 存在的 kind 启用；两个内置 kind 中只有 GitHub 走 |
| `admission-context.ts` 的 `threadWindow` | 只被 `MasterAssessor` 的评估期读取用，非通用路径 |

**未发现明显的"死代码"**——这点比多数原型好。

---

## 11. 与此前调研的交叉验证

### 11.1 检索范围与结果（必须先说清，否则后面的矩阵是假的）

| 检索面 | 范围 | 结果 |
|---|---|---|
| 全工作区全文检索 | `grep -ril "superagent\|super-agent\|super agent"`，排除 `.git`/`node_modules`/克隆目录 | **0 命中** |
| `ai-system/reports/**` | 含 `PROPOSALS.md`(106 项)、`ISSUES.md`(16 项)、`maintenance/`、`analysis/`、`assessments/`、`incidents/` | 无 DeepSeek 专题 |
| `outputs/**` | 含 `explore/`、`comparison/`、`analysis-*` | 无 |
| `workspaces/**`、`docs/**` | 全量 `*.md`/`*.yaml` | 无 |
| `ai-external-memory/**` | 独立 git 仓（outreach/projects/self） | 无 |
| `logs/**`（336 份运行日志） | 含 5 份 `research`/`*-research` 日志 | 无 DeepSeek Super Agent 专题 |
| 关键概念检索 | `Router/Worker`、`MasterAssessor`、`主 Session` | **0 命中** |

**结论**：**本研究无法获得"此前 DeepSeek Super Agent 调研"原文。** 该调研可能存在于对话历史或工作区之外，未在本仓归档。

**因此 §11.2 改为**：以 **AIC 自身已归档的技术判断**（与本议题强相关的 5 份）为对照面，逐条比对"原判断 vs 源码证据"。**所有条目均标注为"重建比对"，不代表原文措辞。**

### 11.2 验证矩阵（重建比对）

| # | AIC 侧原有判断（出处） | 源码证据 | 验证结论 | 修正意见 |
|---|---|---|---|---|
| V1 | "AIC 今天不是 Runtime，是 **Prompt 编译器 + 启动器 + 只读审计器**；AIC 从不执行任何 phase、从不调用任何 gate、从不读取执行结果"（`MAINTENANCE-2026-11-02-on-demand-aic-mvp-phase0.md` §3.1-3.2） | 对照面：Super Agent 有 `Engine` 单写事务 + `Effects` 持久队列 + `Passes` 调度 + `WorkerSlots` 并发（§3、§7） | **已证实（作为差异基线）** | 保持。该判断描述的是 AIC 的**执行控制面**缺失，与本原型存在执行控制面正好互补，不是"谁对谁错"。A1/A2 已补"完成可判定"，但**执行面仍未建**（`MAINTENANCE-2026-11-02-mvp0-a1a2-delivery.md` §一） |
| V2 | "**Task / Session / workflow 三层语义不能直接合并**"（`P104:44-52`，phase0 §五引） | `Ticket`（任务）/ `Assignment`（一次执行）/ `Session`（DSH 会话）三者**显式分离**，且 `ticketStage` 用持久化字段派生、不读 Session（`stage.ts:9-26`、§4.3-4.4） | **已证实（且更强）** | 原判断是"不能合并"；本原型给出**可合并的反面样板**：三层各有独立身份（`key('ticket',evalId)` / `key('assignment',ticketId,世代)` / `worker-<ticketId>`）与独立生命周期。可作为 P104 后续设计的参照，但**不构成 AIC 需要新建这三层的理由** |
| V3 | "进程退出 ≠ 任务终态；会话生命周期与任务语义正交"（`P104:20-21`） | `DshExecutor.resume()` 明确把 running Assignment 转为"中断"而非"失败"（`dsh.ts:537-550`）；`Assignments.interrupted` 区分"沉淀态"与"未沉淀态"（`assignments.ts:83-92`） | **已证实** | 保持。可补充一条更强的形式化：**"进程状态"只允许影响 `Assignment`，永不影响 `Ticket` 的终态**——本原型在代码层面就是这么写的 |
| V4 | "P102 可信事件采集 = run 日志 + resume 原型；当前只有 `machine_calls.py`，0 生产调用方、不落盘"（phase0 §3.5） | 对照面：本原型的 `effect` 表是**可重放的持久动作队列**，但**不是事件流**（§7.8） | **已证实（并澄清边界）** | **重要澄清**：本原型的 Effect 队列**不能**充当 P102 的"事件采集"替代物——它记的是"待执行动作"，不是"已发生事实"。P102 若需要事实流，仍需独立的事件写入器。二者只能共享"持久化 + 幂等 key"的实现经验 |
| V5 | "P103 AI Notify = 提示词层接线；`task.failed`/`agent.idle` 无调用方；跨进程可靠性非硬保证"（phase0 §3.5） | 对照面：本原型 `Outbox` 有收据表 + 逐会话保序 + 3 次失败升级（§7.6） | **部分证实** | 可借鉴的是**收据 + 保序 + 不可达即终态**三件套，而不是把 P103 改造成 Outbox。注意本原型**同样**没有跨进程发送保证（依赖 `lark-cli`/`gh` 子进程） |
| V6 | "P79 冻结的是 Result/Execution/Runner 契约 + 1 of 42 phase 的 evaluator；未实现持久化、并发、gate 依赖、重试"（phase0 §3.5） | 对照面：本原型的"完成"判定是 **`Report.state` 6 值枚举 + `followsDone` + PR 关闭事实**（`assignments.ts:99-134`、`tickets.ts:threadClosed`） | **已证实（差异明确）** | **不可互换**：本原型判定的是"Agent 自己报了什么 + 外部事实（PR 关闭）"，**没有任何产物级 criterion**。AIC 的 Criterion + Evidence 恰恰补的是这块。反向借鉴不成立 |
| V7 | "不新建持久化机制；P102 P2–P5 范围扩展未获授权"（phase0 §七、§十三 D-2） | 对照面：本原型为状态建了完整 SQLite schema + 迁移 + 生成列工作集 | **已证实（作为反面证据）** | 该判断**被本原型反向支持**：连一个单机单仓库原型都需要 schema 版本、迁移、生成列三个工程件才能撑住状态层；AIC 若建 State Store，成本远高于本原型（多项目、多客户端、无常驻进程）。**维持"不新建"** |
| V8 | "Router/Worker 分离"（本工作区**无**该判断的记录） | §5 全文 | **无证据（原文缺失）** | 若此前调研确有该判断，请提供原文以便逐条比对；本报告只能提供**源码侧事实**：分离真实、但边界靠提示词、且以"每工单常驻会话"为前提 |
| V9 | "事件驱动架构"（本工作区**无**该判断的记录） | §7.8 / §7.11-Q6 | **无证据（原文缺失）+ 源码侧否定** | **建议直接纠正**：本原型不是事件驱动。任何以"事件驱动"为名引用本原型的论证都应收敛为"事务型领域核心 + 持久化副作用队列" |
| V10 | "异步执行 / Watchdog / 后台任务监控"（本工作区**无**该判断的记录） | 本原型**没有 Watchdog**：`Passes` 是 2 秒轮询（`passes.ts:28`）；后台 job 有 30 分钟上限与 `agent/error` 退避，但无守护进程、无心跳、无 supervisor | **无证据 + 源码侧否定"有 Watchdog"** | 若旧调研称其有 Watchdog，应判为**不成立**。真实机制是"轮询 pass + 事件订阅 + 超时上限"三件套 |
| V11 | "任务恢复与生命周期"（本工作区**无**该判断的记录） | §6.6 / §6.8 | **无证据（原文缺失）** | 源码侧要点：**恢复是领域层的、不是执行层的**；外部副作用不保证不重复（提示词级） |

**自我限制声明**：V8–V11 为"原文缺失 + 源码侧事实"，不构成对旧调研的"推翻"，只提供可复核的证据面。V1–V7 的"原有判断"均来自 AIC 已归档报告，可逐字复核。

---

## 12. 对 AIC 的借鉴价值矩阵

**AIC 现状基线**（先核实，再映射；来源均为本仓文件）：

- 无自有执行面：CLI 只生成 prompt 并启动客户端，退出码不回传（`MAINTENANCE-2026-11-02-on-demand-aic-mvp-phase0.md` §3.1-3.2）；
- 有：16 workflow + 115 phase 契约（数据层）+ `machine_calls`（P102-P1）+ `gate-invoke.py` 生产路径（A1）+ 3 种 criterion 形态（A2）+ `contract-eval.py` append-only JSONL；
- 无：Status Store、run 事件流、`aic resume`、任务状态表（phase0 §3.5；A1/A2 交付报告 §五 明示"未新建状态存储、无第二状态写面"）。

| # | 领域 | Super Agent 实际实现 | AIC 当前对应能力 | 同一问题? | AIC 真实缺口? | 引入成本 / 新增复杂度 | 与现有契约冲突? | 现在做? | 分类 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | **任务身份与幂等** | 全部 id 内容派生（`ids.ts:3`）；`ticketId=f(evalId)`、`assignmentId=f(ticketId,世代)`；"同 id 即同事实"贯穿 intake→建单→投递→出站（§4.2） | task card id 手写/编号（P109 Task Item Contract）；task 内 `[ ]` 勾选；无"事实级"幂等 id | 部分（都要防重复） | **中**：AIC 无"同一事实重复到达即同一结果"的机制，重跑 develop 会产出第二份 completion report | 低（纯约定 + 一个 hash 工具函数） | 需小幅扩展 P109（新增派生字段），非破坏 | **可评估** | **可直接借鉴** |
| 2 | **单一派生阶段函数** | `ticketStage()` 8 行纯函数，零存储（`stage.ts:9-26`）；UI/工具/报告共用 | phase 契约有 `declares`/`activation` 但**只被静态校验、从不求值**（phase0 §3.3） | **是**（都要回答"现在卡在哪") | **是**：AIC 的"任务现在等谁"只能靠人读 markdown 判断 | 低（复用 phase 契约数据，加一个求值函数） | 与 phase 契约**兼容**（是它的消费者） | **可评估** | **可直接借鉴** |
| 3 | **持久化副作用队列（Effect）** | 同 kind+key 单行合并 + `generation` 防覆盖 + `ordered` 阻塞 + `Later` 不计失败 + drain 保留（`effects.ts:61-146`） | P103 notify 为提示词接线；`machine_calls` 内存态不落盘 | **是**（都要"动作至少执行一次"） | **是**：AIC 无任何"已排队但未完成"的持久记录 | **中高**（需一张表 + 一个 dispatcher + 健康面） | **冲突**：phase0 §七"不新建持久化机制"；需 D2 级裁定 | **否（暂不）** | **需要适配**（先只借语义，不建表） |
| 4 | **结构化 Report + 6 态枚举** | `ReportState` 6 值（`model.ts:197-199`）；`state` 是唯一可程序消费字段，`summary` 纯人读 | Completion Report 是**自由 markdown**；A2 的 criterion 读的是**产物存在性** | 部分 | **中**：AIC 无法区分"做完了"与"卡住了"（ISSUE-20261030-01 即此类：宣称完成但无判定记录） | 低（模板加一个枚举字段 + 一个校验门） | 与 P79 criteria **互补**，不冲突 | **可评估** | **需要适配** |
| 5 | **恢复语义（领域层恢复，非执行层）** | `resume()` 只处理 Assignment 状态，不猜 Ticket 终态；`interrupted` 区分沉淀/未沉淀（§6.6） | 无 resume（P102 P2-P5 未授权）；会话用 `--session-id` 可续（phase0 §3.6 实测） | **是** | **是**：AIC 中断后没有"该重开还是该继续"的判据 | 中（需先有状态面） | 冲突：同上"不新建" | **否（暂不）** | **暂不引入** |
| 6 | **Router/Worker 双 LLM 角色分离** | 主 Session 判定 + Worker 执行；`followupOwners` 计算"谁拥有这条消息"（§5） | AIC 单 Agent 会话内跑完整个 workflow；人做路由 | **否**（AIC 的"路由"是人 + 菜单，不是 LLM） | **无**：AIC 的问题是"完成不可判定"，不是"路由不够智能" | 极高（每角色一个会话 + 一套协议 + 一套授权） | **严重冲突**：需通用 Agent Runtime（phase0 明确反对先建） | **否** | **不建议引入** |
| 7 | **DomainEvents 通知枚举** | 同步 emit → 翻译成 notice/relay effect（§7.8） | P103 notify 两触发点是提示词调用；无事件面 | 部分 | 小 | 低（若只做"几个点主动调 notify"） | 兼容 | **可评估** | **可直接借鉴**（仅借"通知清单化"，**不借事件机制**） |
| 8 | **Gate / Mandate / 准入表**（业务授权分层） | 确定性 gate + 不可变 Mandate + 5 种 basis + revalidate + 三种 accept mode + `directionAllowed`（§8） | D1-D10 决策权矩阵 + Change Control L1/L2/L3 + 人工确认 | **否**（AIC 是"人对 AI 的授权"，原型是"人对 Agent 的工作授权") | **无** | 高 | 语义不同，硬套会破坏 D-DECIDE 纪律 | **否** | **不建议引入** |
| 9 | **Source 插件接口（4 必填 + 能力存在门控 + 健康独占 + 唯一 receive 门）** | `kind.ts:85-114`、`registry.ts:21-34`（§9.1-9.2） | AIC 无"外部事件源"概念（workflow 由人触发） | **否（当前）** | **无**（无需求） | 中 | 与 Evolution Principle 冲突（"不引入当前项目不需要的能力"） | **否** | **暂不引入** |
| 10 | **DSH Harness 适配层**（Session/工具/权限/子进程） | 全部外包给 Harness，原型不自建（§3.5） | AIC Adapter 只有 7 个 agent 元数据、无 launch args（phase0 §3.6） | **是** | **是**：AIC 拿不到结构化回传 | 中（P102 已论证） | 兼容（P102-P2 已立项） | **可评估**（但属 P102 范围，不在本研究授权内） | **证据不足**（需 D-2 裁定） |

**矩阵小结**：10 项中 **可直接借鉴 3 项**（#1 幂等身份 / #2 派生阶段 / #7 通知清单化）、**需要适配 2 项**（#3 Effect 语义 / #4 结构化 Report）、**暂不引入 3 项**（#5 恢复 / #9 Source 接口 / #10 待裁定）、**不建议引入 2 项**（#6 Router-Worker / #8 业务授权分层）。

---

## 13. 明确不建议照搬的设计

| # | 不建议照搬 | 理由（含证据） | 若被误用的后果 |
|---|---|---|---|
| N1 | **把 SQLite Store 等同于 AIC 应建 State Store** | 它成立的前提是 `lockSync(stateDir, stale 30s)` + 单进程 + 单机 + WAL（`runtime.ts:93`、`store.ts:64`）；AIC 无常驻进程，任务在**客户端会话**内执行（phase0 §3.6） | 会在错误的位置建一个"没人写的库"，重演 phase0 §七 指出的"机器可读层与判定层之间没有连线" |
| N2 | **把 Ticket/Assignment 直接映射为 AIC 的 task / run / execution_id** | `Assignment` 的存在前提是"执行者是需要被槽位调度的长驻会话"（`WorkerSlots`，`dsh.ts:171`）。AIC 没有可调度的执行者 | 会为了自圆其说而先建 Worker 池 → 直接违反"不提前建通用 Agent Runtime" |
| N3 | **把 `DomainEvents` 等同于 P102 Trusted Event Collection** | `DomainEvents` 无持久化、无重放、无多订阅方（§7.8）；它记的是"该发什么通知"，不是"发生了什么事实" | P102 的核心诉求（可信事实流）会被一个易失枚举"满足"掉，审计面归零 |
| N4 | **把 Outbox/Effects 等同于 P103 AI Notify** | P103 是跨平台通知接口（`notify.ps1/notify.sh`，0/1/2 退出契约）；本原型 Outbox 是**单机内**出站队列，交付依赖本地 CLI 子进程（`lark-cli`/`gh`） | 会把"跨进程可靠性"问题降级成"本地队列重试"，在无 CLI 的平台上直接失效 |
| N5 | **用它的完成规则替换 MVP-0 的 Criterion + Evidence** | 它的"完成"= Agent 自报 `ready` + PR 关闭事实（`assignments.ts:129-132`）；**零产物级判据**。A2 的 3 种 criterion（产物存在性等）恰是它能缺的那块 | 会退化成"Agent 说完成就完成"，正是 ISSUE-20261030-01 的复发形态 |
| N6 | **为了 Router/Worker 而提前建通用 Agent Runtime** | 该分离依赖：常驻主会话 + 每任务常驻 worker 会话 + 槽位调度 + 授权状态机 + 双套工具/提示词（§5）。成本与本原型全部业务逻辑同量级 | 违反 phase0 §六 判断 2（"Task Runtime 应当最后建"）与 Evolution Principle |
| N7 | **照抄 `danger-full-access` + 提示词级安全边界** | 两个角色都是最高权限档（`sessions.ts:152`）；`blockedCommands` 是 PATH shim，文档自认可被绝对路径绕过（`docs/003:80`） | 把"Agent 自律"当成"安全控制"，在 AIC 这种会操作真实业务仓的场景里不可接受 |

---

## 14. 结论与后续研究建议

### 14.1 三个最值得 AIC 借鉴的机制（按"性价比 × 契合度"排序）

**① 内容派生幂等身份链（`key(...)` + "同 id 即同事实"）**

- 为什么：AIC 的重复执行成本是**真实**的（重跑 develop 会再生成一份 completion report、再改一次代码）。本原型用**一个 3 行哈希函数**把"同一事实"变成"同一 id"，再让每一层（intake 去重 `intake.ts:23`、建单 `evals.ts:311`、投递 `sessions.ts:162-169`、出站 `receipts.add`）都以 id 为门。这是**零基础设施**的一致性。
- 成本：一个工具函数 + 一条命名纪律 + 一处校验（"如已存在则返回原结果"）。
- 与 AIC 契约的关系：P109 Task Item Contract 已有 id 概念，**增补派生规则属兼容性扩展**。

**② 单一派生阶段函数（`ticketStage()`）**

- 为什么：AIC 最痛的诊断是"任务宣称完成但无法判定"（ISSUE-20261030-01）。本原型证明**"现在等谁"可以是零存储的纯函数**——只要状态字段完备。AIC 已有 115 个 phase 的 `activation` 语法（可解析、C1-C8 已校验），缺的正是"求值"这一步。
- 成本：一个求值函数 + 把 phase 数据补全；**不新建存储**。
- 与 AIC 契约的关系：**是 phase 契约的消费者**，与 A1/A2 的完成判定同向；与"不新建状态存储"约束**一致**（零存储）。

**③ 结构化 Report 的最小化（6 值 `state` + 1 个结构化人工字段）**

- 为什么：本原型把"Agent 的自我陈述"拆成**一个可程序消费的枚举** + **一个可结构化的人工请求**，其余自由文本**不进任何程序**。这恰好是 AIC 当前最缺的一刀：Completion Report 是自由 markdown，gate 只能查"文件在不在"。
- 成本：模板加字段 + 一个校验门（可以并入现有 `check.py` 家族）。
- 与 AIC 契约的关系：与 P79 的 Result Contract **互补**（P79 判 gate 结果，这里判任务自述），不替换 Criterion+Evidence。

**明确不进入此清单的**：Effect 队列（语义值得借，机制暂不建，见矩阵 #3）、恢复（前置条件未满足）、Source 插件（无需求）。

### 14.2 后续研究建议（不启动实施）

| # | 建议研究的问题 | 为什么需要单独研究 |
|---|---|---|
| R-1 | **AIC 的"事实"粒度到底是什么？**（task 级 / phase 级 / 命令级） | 决定幂等 id 的派生式；本研究只能确认"内容派生可行"，不能替 AIC 定义内容边界 |
| R-2 | **phase `activation` 求值需要哪些新数据？**（现 115 phase 中有多少可机械求值） | 决定"派生阶段"落地成本；需实测统计，本研究未做 |
| R-3 | **结构化 Report 与 Completion Report 是替换还是并列？** | 涉及 P79 冻结契约边界，需 D 级裁定 |
| R-4 | **Effect 语义能否在"无常驻进程"下成立？**（例如落到 `metrics/`/`logs/` 由下次 run 消费） | 这是矩阵 #3 从"暂不"变"可"的唯一通道；需先证明"谁在何时消费队列" |
| R-5 | **"不重复外部操作"在 AIC 有无程序化替代？**（本原型只靠提示词） | 若 AIC 也不打算程序化，应在契约里**明写承认**，而不是默认安全 |

### 14.3 本研究**未**做的事（边界声明）

- 未修改 AIC 任何生产代码 / 提示词 / workflow / skill / 治理契约 / 测试；
- 未修改原型仓库；
- 未安装依赖、未运行原型、未接入任何外部服务；
- 未创建提案、未启动实施、未重开 P79/P102/P103、未裁定 D-2、未启动 MVP-0 B/C/D；
- 研究到此停止。

---

## 15. 源码证据索引

### 15.1 架构与装配

| 结论 | 文件:行 / 符号 |
|---|---|
| 插件入口 + Composition Root | `src/index.ts:10-24`；`src/app/runtime.ts:59,87-169` |
| 装配顺序（Engine 最后） | `src/app/runtime.ts:98-164` |
| 状态目录锁（单进程） | `src/app/runtime.ts:93` |
| 核心零 I/O（仅 node:crypto） | `src/core/ids.ts:2`；`src/core/index.ts` |
| 角色化 `Pick` 接口（5 个） | `src/core/engine.ts:261,263,265,267,269` |
| 关停顺序（先关库再放锁） | `src/app/runtime.ts:217-250` |
| Source 经 `SourceHost` 服务接入 | `src/app/runtime.ts:51`；`src/sources/host.ts:23-66` |

### 15.2 领域模型与身份

| 结论 | 文件:行 / 符号 |
|---|---|
| 身份原语 `key()` = sha256 前 32 hex | `src/core/ids.ts:3-5` |
| Thread key = `source:id` | `src/core/model.ts:12` |
| Trigger/Mandate/Evaluation/Thread/Decision/Assignment/Input/Ticket | `model.ts:23,126,136,157,192,218,235,277` |
| `ticketId = key('ticket', evalId)` | `src/core/evals.ts:311` |
| `assignmentId = key('assignment', ticketId, 世代)` | `src/core/tickets.ts:381-382` |
| 重复 accept 返回旧 Decision | `src/core/evals.ts:194-206` |
| "工单已拥有 → 主 Session 只能 stop" | `src/core/evals.ts:196-197`（`leftToWorkers`），`src/core/part.ts:32-35` |
| 谁拥有这条消息（纯函数） | `src/core/model.ts:75-89` `followupOwners` |
| 幂等投递（requestId→messageId） | `src/app/sessions.ts:162-169`；`src/executor/dsh.ts:443-445` |
| 出站收据幂等 | `src/app/store.ts` `receipts.add/settle/withdraw` |

### 15.3 Router / Worker

| 结论 | 文件:行 / 符号 |
|---|---|
| 每工单会话名 | `src/executor/dsh.ts:28-30` |
| 主/Worker 角色与会话创建 | `src/app/sessions.ts:137-153` |
| 两角色均 `danger-full-access` | `src/app/sessions.ts:152` |
| Worker 工具集 | `src/app/sessions.ts:61-62` `WORK_TOOLS` |
| 唯一被强制的提示词纪律（`noWait`） | `src/app/sessions.ts:77-86,264` |
| MasterAssessor 只转投不判定 | `src/app/assessment.ts:89,96-104,279-282` |
| 候选卡字符预算 | `src/app/assessment.ts:37` |
| 主 Session 提示词（不读代码等） | `prompts/orchestrator.md`、`prompts/shared.md`、`prompts/dispatch.md` |
| Worker 提示词（汇报/交接） | `prompts/worker.md`、`prompts/handoff-worker.md` |

### 15.4 生命周期与恢复

| 结论 | 文件:行 / 符号 |
|---|---|
| 阶段派生（8 行，零存储） | `src/core/stage.ts:9-26` |
| Report 写入与 attention/结束语义 | `src/core/assignments.ts:99-134` |
| 恢复：沉淀态判定 | `src/core/assignments.ts:83-92` |
| 恢复调度顺序（最旧优先） | `src/executor/dsh.ts:537-550` |
| 恢复提示词（不重复外部操作） | `src/core/assignments.ts:21` |
| 重试：新世代 + 未读输入放回 | `src/core/tickets.ts:168-179,326-334` |
| 槽位（含人工 +1 保留槽） | `src/executor/dsh.ts:171-199,192-195` |
| 后台 job/subagent 与 30 分钟上限 | `src/executor/dsh.ts:34-40`；`src/executor/background.ts` |
| prepare 失败不自动重试（权衡注释） | `src/executor/dsh.ts:36-42,427-434` |

### 15.5 状态 / 事务 / 事件 / 副作用

| 结论 | 文件:行 / 符号 |
|---|---|
| 表结构 | `src/app/store.ts:71-87` |
| 生成列工作集 | `src/app/store.ts:30-44,103-120` |
| WAL + synchronous=FULL | `src/app/store.ts:64` |
| SAVEPOINT 嵌套 + 分层 afterCommit | `src/app/store.ts:140-157` |
| `afterCommit` 语义文档 | `src/app/store.ts:155-161` |
| Effect 表结构 / 合并 / generation 保护 | `src/app/effects.ts:61-66,134-146`；`store.ts:80-82` |
| `Later`（不计失败） | `src/app/effects.ts:5,138-139` |
| 退避公式 | `src/app/effects.ts:141-143` |
| drain 保留运行中行 | `src/app/effects.ts:99-102,136-137` |
| Outbox 保序 + 终态 | `src/app/outbox.ts:22-52`；`store.ts` `receipts.behind` |
| DomainEvents 定义（仅枚举） | `src/core/ports.ts:86-104` |
| emit 的唯一消费者（→notice/relay/PR 通知） | `src/app/runtime.ts:138-153`；`src/app/notices.ts:48-60` |
| Passes 2 秒轮询 + 合并 | `src/app/passes.ts:28,56-68` |
| 12 类游标键 | `src/kv.ts:40-57` |

### 15.6 授权与安全

| 结论 | 文件:行 / 符号 |
|---|---|
| Gate 分层逻辑 | `src/policy.ts:191-215`（`settingsPolicy().gate`） |
| Mandate revalidate（5 种 basis） | `src/policy.ts:224-241` |
| `directionAllowed`（方向未定不许开工） | `src/policy.ts:29-32` |
| Policy 变更 → 差异通知（不吊销） | `src/policy.ts:141-168`；`src/executor/dsh.ts:186-196` |
| admission 三格与默认值 | `src/policy.ts:135-139`；`src/admission.ts` |
| 无 webhook/签名校验 | 全仓无 `hmac`/`signature` 符号；唯一 HTTP 面 `src/app/http.ts:230-237` |
| 身份是"声称"（`isHumanLogin` 仅命名约定） | `src/sources/github-trigger.ts:44-47,62-63` |
| `blockedCommands` = PATH shim，可绕过 | `src/infra/environment.ts:17,79-110`；`docs/003:80` |
| 环境隔离（剥 token / git 定位） | `src/infra/environment.ts:47-62` |

### 15.7 Source

| 结论 | 文件:行 / 符号 |
|---|---|
| `SourceKind` 4 必填 + 能力存在门控 | `src/sources/kind.ts:85-114` |
| 唯一入域门 `receive` | `src/sources/host.ts:41-42`；`src/app/source-context.ts:46` |
| 注册去重 / 健康独占 / 非法配置静默禁用 | `src/sources/registry.ts:21-34,134-137` |
| GitHub 纯轮询（无 webhook） | `src/sources/github.ts:127-311` |
| 确定性 trigger id | `src/sources/github-trigger.ts:68,83,94,99,104`；`feishu-trigger.ts:18` |
| 5 秒重叠游标 | `src/sources/poll.ts:15-16` |
| 唯一事务化游标推进 | `src/sources/github.ts:341` |
| Source 越界写（KV / thread meta） | `src/app/source-context.ts:48-57`；`src/app/store.ts:212-231`；`src/sources/feishu-loops.ts:32` |
| Source 泄漏点清单 | `docs/007-architecture.md` "Source-specific dependencies"；`src/app/outbox.ts`（Feishu 字数）；`src/app/links.ts`；`src/app/cards.ts` |

### 15.8 测试

| 结论 | 文件:行 / 符号 |
|---|---|
| 真重启（仅 3 处） | `tests/runtime.spec.ts:105,1454,1668,1756` |
| 夹具同构重启 | `tests/fixtures/host.ts:247-253` |
| 内存仓储 + 桩 | `tests/core-engine.spec.ts:16-60` |
| afterCommit 4 条语义断言 | `tests/store.spec.ts:147-179,220-241` |
| Effect 退避/健康/关停 | `tests/effects.spec.ts:85-103,105,114,183` |
| Outbox 仅 2 用例 | `tests/outbox.spec.ts:17,30` |
| 迁移专项 | `tests/migration.spec.ts`（539 行） |
| 断言薄用例 | `tests/runtime-concurrency.spec.ts:355,358,361` |

### 15.9 文档声明（未经代码验证或部分验证）

| 声明 | 位置 | 状态 |
|---|---|---|
| "不是生产就绪产品 / 与内部版不同" | `README.md:3-5` | 已知边界，与本文一致 |
| "wrappers 不构成安全边界" | `docs/003:80` | **已验证**（代码与之一致） |
| "避开代码读是提示词规则，不是工具限制" | `docs/007`（Main Session tools 末段） | **已验证** |
| "一个 Ticket 一个会话一个目录" | `docs/003` The Executor 节 | **已验证** |
| "Policy 变更不吊销 Mandate，只投递差异" | `docs/001` Policy 行 | **已验证** |
| "恢复只靠提示词避免重复外部操作" | `docs/003` Restart 节 | **已验证**（`assignments.ts:21`） |
| 文章《Exploring Super-agent Design》描述的内部实现 | 不在此仓 | **无法验证**（README 自认原型与文章不同） |

---

## 附录 A：整体数据流一页图（真实代码关系）

```
外部世界                    原型边界内                                          
─────────                  ────────────────────────────────────────────────────
GitHub poll ─┐             ┌─────────────── Sources（自实现）────────────────┐
Feishu push ─┼─ Trigger ──▶│ SourceKind.scope → SourceScope                  │
             │             │        │ receive（唯一门）                      │
             │             └────────┼────────────────────────────────────────┘
             │                      ▼
             │             ┌── Engine.receive（atomic）──────────────────────┐
             │             │ Intake: 去重 → 过滤 → 扇出 → queueForEval       │
             │             └────────┬───────────────────────────────────────┘
             │                      ▼
             │             ┌── Passes（2s）──▶ Engine.evaluateDue ──────────┐
             │             │ Evals.start: gate → 最强 strength → evalId     │
             │             └────────┬───────────────────────────────────────┘
             │                      ▼ enqueue('assessment')
             │             ┌── Effects（提交后执行）────────────────────────┐
             │             │ assessment(4) / launch(槽位) / delivery(4)      │
             │             │ relay(1,ord) / notice(1,ord) / reply(1)         │
             │             └──┬────────────────────┬───────────────────┬────┘
             │                ▼                    ▼                   ▼
             │        MasterAssessor         DshExecutor           Outbox
             │        （转投候选卡）          （会话/目录/槽位）     （收据+保序）
             │                │                    │                   │
             ▼                ▼                    ▼                   ▼
        人（GitHub/Feishu）◀── 主 Session  ◀──── Worker Session ──▶ gh / lark-cli
                                │  (orchestrator)   (worker-<id>)
                                │ 14 tools           6 tools
                                └── engine.decide → Decision → Ticket → Assignment
```

---

*报告结束。所有结论均标注证据类别；未标注【源码事实】者不得作为技术事实引用。*
