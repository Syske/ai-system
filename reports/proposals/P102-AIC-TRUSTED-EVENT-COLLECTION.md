# Change Proposal: P102 — AIC 可信事件采集与机器判定接线（run 日志 + resume 原型）

| Field | Value |
|---|---|
| Status | **Approved** |
| Type | Structural（新增 run 事件层 + 1 只读命令 + P72 清单最小扩展；**不改任何 V1 冻结契约 / 授权模型 / 交互式工作方式**） |
| Author | AI Maintainer |
| Created | 2026-10-22 |
| Reference | 探索报告 `outputs/explore/261022-aic-interaction-evolution/`（方案 B 用户批准 = 该报告 D8；评审四点收紧 = D11；`07-minimal-formal-proposal-draft.md` 为本文输入）；★Q1/★Q2' 用户裁定 = 同目录 `decisions/decision-log.md` **D13/D14**；缺陷承接 = `ai-system/reports/ISSUES.md` ISSUE-20261022-03/-04；运行诊断 `logs/maintain-20261022-172114.md`（含附记二 P72 可行性核查） |
| Process | OPERATIONS §12 Change Management |

---

## 3.1 外部成熟实践

### 采纳

| 外部做法 | 出处 | 为什么适合本系统 |
|---|---|---|
| **append-only run 日志 + 恢复=重放**：Pi session 为 append-only JSONL 树、跨进程恢复是核心用法 | Pi 官方 docs/README（证据 `e5-pi-runtime.md`） | AIC 缺任务运行态机器载体（G2）；恢复语义从「人肉拼装」变「机器拼装+人工确认」，与本仓文件+git 惯例一致 |
| **结构化输出协议是标配**：Pi `--mode json` 事件流、Goose `--output-format json` 终态（status/cost/verdict） | Pi docs（e5）；Goose 源码 clone `5be3f8d3`（e6） | 三家都把执行结果做成机器可读记录；AIC 是唯一例外（P79 D4 自认无结构化通道）——本提案补的就是这一层 |
| **声明式成功判定（跑完≠成功）**：Goose `retry{checks}`；Polycode 非 LLM verdict（REFUTED→机器阻断） | Goose 源码（e6）；Polycode npm tarball 源码 + Zenodo 发布报告 10.5281/zenodo.19600250（e4） | AIC 的 contract-eval（P79，三态+JSONL 审计）与 gate-runner（E1-E6 防伪造）**已实现但 0 生产调用方**——本提案实为「给既有判定器接上调用方」，复用现有契约的最小路径 |
| **声明↔实substrate 机械对账**：Polycode mutation-claim detector（声明变更但无实变更→不可判完成） | Polycode 源码 + 发布报告（e4） | 对应本仓 task-card-claims 实锤（`[x]` 声明 vs 全分支 grep 无）与 V1 实测 HEAD 漂移——两级证据不可混同（V5） |
| **certainty 分层呈现**：Polycode certainty_layer；Pi 事件按来源分区 | Polycode（e4）；Pi（e5） | 支撑 D14 信任边界设计的展示侧：machine/agent/user 三区分区，不混排 |

### 不采纳（及理由）

| 不采纳 | 理由（具体） |
|---|---|
| **exec 无头执行模式**（Pi headless / Goose run --recipe 的 exec 形态） | 当前无人值守需求证据 = 0 次记录（02 §3）；授权模型裁定未先行（治理顺序颠倒）；D11 已撤回 providers.yaml exec 字段位预留。触发条件成立时以 C 为蓝本增量实施 |
| **进程内扩展运行时 / RPC 双向长驻协议**（Pi jiti+ExtensionAPI / 双向 RPC） | AIC 是 Python，等价物=子进程/外置脚本，仿造收益低；缺的是结果收集而非常驻编排——两套协议维护负担无消费者 |
| **SQLite 全量会话库**（Goose） | Desktop 多端诉求；AIC 文件+git 惯例更合适，且 P72 禁 git clean 的教训倾向显式文件 |
| **sub_recipes/delegate 隔离子会话**（Goose） | agent 自主调度 vs 本仓 manifest 显式编排，模型冲突；experimental |
| **Rust 状态机执行内核（27+ ops）**（Goose） | 交互式 loop 设计；AIC chain 是显式步骤序列，无此复杂度诉求 |
| **非 LLM composer 替代质量判断本体 / 共识 fan-out / 上下文窗口无关架构** | Polycode 的 composer 验证「claim↔substrate 一致」而非质量；AIC 质量判断仍属 gate/review；每任务新建会话、prompt 有界，无该痛点 |

### 映射

- **落层**：`cli/`（采集与调用编排 = AIC 调用层）+ `workspaces/<pid>/runs/`（运行态，仓库外）+ `tools/`（contract-eval / gate-runner **冻结复用，本体零修改**）+ `config/protected-paths.yaml`（P72 清单最小扩展）。
- **复用**：P76 判据契约（Workflow frontmatter 判据 SSOT）、P79 判定器与 Gate Runner Contract V1（附一/四/七/八冻结）、state_store fail-loud 模式、chain-manifest、既有测试基建（test_develop_gate_integration.py / test_protected_paths.py SPEC_TEMPLATE 模式）。
- **既有约束**：P79 冻结面不动（判定器本体）；P72 保护语义（见 §5.6 如实声明）；repo-lint 体量与语言门禁；proposal-audit 状态一致性。

---

## 1. Problem

1. **判定器零调用方**：contract-eval.py（P79，三态+JSONL 审计+判据 SSOT 防伪造）与 gate-runner（E1-E6 防伪造）已冻结实现，但生产调用方为 0（探索报告 03 §G-恢复1；本 run 复核 `cli/` 下仅测试引用）；且未知 gate_set 返回空洞 pass + exit 0（`tools/gate-runner.py:193`，V3c 活体实测 = **ISSUE-20261022-03**）。
2. **执行事件无机器归档**：任务运行态四层散布（workspace.yaml / .aic-state.yaml / chain-manifest / logs/）且互不相通，中断恢复需人工重供 4 类状态（Phase 态/计划批准/gate 结果/交付事实）（V6-L0 实测四项不可得）。
3. **Agent 自述与机器证据无边界**：Task Card `[x]`、completion report 全链自报（`governance/memory/ai-system/task-card-claims.md` 实锤）；若让 agent 自行 append gate 输出，JSONL 也会沦为新的自述载体。
4. **文档宣称与实现脱节（关联缺陷）**：record_artifact 有定义、有文档宣称、无生产调用方（**ISSUE-20261022-04**，后续轮处置，不在本提案首轮）。

## 2. Root-Cause

根因高度集中：**已冻结的判定器（P76/P79）有代码、零生产调用方；执行事件无机器可读归档层**。四个状态载体各自为政，无一是「机器可信任的事件层」——完成判定依赖模型自述、中断恢复靠人、声明态与实仓漂移无检测，都是这一个缺口的不同投影（探索报告 03 差距分析 G1-G6）。

## 3. Options

| 方案 | 内容 | 七维比较结论（04 §2） |
|---|---|---|
| **A** | 仅修复经验证缺陷（chain_launcher 透传 / providers fail-loud / providers 更名） | 三个高频风险（R1 自述化/R3 人肉恢复/R5 无对账）一个不解决；修复后仍无机器可读运行态 |
| **B（推荐）** | A 全部 + ① append-only run 日志（certainty 标注）② contract-eval/gate-runner 生产调用接线（AIC 代码侧）③ `aic resume` 只读聚合 | 恢复=机器拼装+人确认；run 日志成唯一机器层；Gate Contract V1 本体不动（只加外层消费者）；估 400-700 行+测试；run 日志纯新增（删文件即回滚） |
| **C** | B + providers.yaml exec 执行模式（headless JSON 终态、per-provider 适配） | 无人值守需求证据=0；授权裁定须先行（顺序颠倒）；per-provider 契约随上游漂移维护成本最高——**过度** |

## 4. Recommendation

**方案 B**（用户方向已批准 = 探索报告 D8；评审收紧 = D11；★Q1/★Q2' 已裁定 = D13/D14）。理由：复用现有契约 + 一个新文件格式 + 两个只读入口即闭环完成判定证据链；每步独立可回滚；不触碰冻结契约与授权模型。**D14 冻结边界**：冻结「AIC 代码侧调用 contract-eval 与 gate-runner」的架构方向；具体调用入口、接口签名、错误处理细节、运行记录字段、实现顺序**不在本提案冻结**，以实施期 Spec 与实际代码核验为准；架构方向冻结 ≠ 生产接线完成，按 P1→P5 分步实施、分步验收。

## 5. Proposed Changes

### 5.1 P1 — 机器判定与 Gate 调用接线

AIC 代码调用 contract-eval 与 gate-runner（记录实际退出码 + 原始输出）；**gate_set ∈ registry 前置校验**（未注册即拒绝并列合法名单 = ISSUE-20261022-03 的修复载体，Runner Contract 本体零改动）；判据 SSOT/Runner Contract V1 零修改。

### 5.2 P2 — 最小运行事件契约及追加机制（先契约后接线）

- 文件：`workspaces/<pid>/runs/<run_id>.jsonl`（**位置 = D13 裁定**）；行 schema `{type, ts, run_id, certainty, payload}`；单行 JSON、append-only、不更新旧行。
- 信任边界由生成方式决定（07 §3.1 表）：`prompt_delivered`/`gate_result`/`contract_eval` = AIC 内部采集路径产生（**machine**，无 CLI 入口）；`phase_event`/工作说明 = Agent 经 `aic run record` 代写（**路径强制 certainty:agent**）；`plan_approved` = 用户确认后登记（**user**）。写进 JSONL ≠ 机器证据。
- 损坏处理 fail-loud（仿 state_store：load 报错、save 告警），不静默跳过、不重写文件。

### 5.3 P3 — Gate/判定结果可信采集落地

采集点入 run 日志（machine 层级）；`runtime-develop.md` 中「agent 运行 gate」措辞同步修订（走 Template Interpreter Contract 既有测试 test_develop_gate_integration.py），消除「agent 转述 gate 结果」残留路径。

### 5.4 P4 — 只读 `aic resume` 原型

聚合 run 日志 + Task Card + workspace.yaml + git 实况；certainty 三区分区呈现；保守降级语义表（无日志→L0+缺失清单 / 损坏→标 corrupt 不猜 / 事件缺失→显式 unknown 不补全 / 声明冲突→以实况为准）。不做状态写回。

### 5.5 P5 — 损坏/缺失/证据不足负例测试集

覆盖：损坏日志行、缺 prompt_delivered、缺 gate 事件、不存在任务（T-999 式）、claims 式「存在≠真伪」（V5 对照）。

### 5.6 P72 保护清单最小扩展（★Q1 裁定落地，D13）

- `config/protected-paths.yaml` 新增通配类表达（如 `<workspace>/workspaces/*/runs`，新类别 + `why` 注明语义）；`resolve()`/classes 循环最小扩展（~10 行，**非通用 glob 引擎**）；`not_protected` 注释补窄例外说明（该键当前无代码消费，纯治理注释——防 doc-vs-reality）。
- **如实声明保护能力边界（用户裁定边界 1）**：通配展开解决**路径匹配**；runs/ 位于仓库外，**不受 git status 删除/改名检测覆盖**（`relative_to(root)` 结构性限制），登记后仅享受 missing **存在性检查**（按类 missing 级 warn/error）。存在性检查 ≠ 完整删除防护——预防仍靠 AI_OPERATING_RULES P72 节「默认拒绝 delete/move/rename」行为条款，检测是事后发现层。
- 正反例测试（`cli/tests/test_protected_paths.py` SPEC_TEMPLATE + root 注入模式，3-4 例）：命中目录缺失→按类强度告警；无命中→无误报；非目标目录（workspaces 其他子树）不受影响；清单回归（workspaces 整树排除注释与新窄模式并存语义）。

### 5.7 范围外处置说明

- chain_launcher environment 透传（ISSUE-20261022-01）、providers fail-loud（ISSUE-20261022-02）：**已于 2026-10-22 maintain run 修复闭环**（`b058b9d`/`8cb6b94`），不在本提案范围。
- record_artifact 处置（ISSUE-20261022-04）：**后续轮独立裁定**（wire 或 deprecated），不在首轮。
- 明确不做（07 §7）：完整任务编排、chain 自动执行循环、exec 模式与字段位（已撤回）、`aic chain runs` 观测、对账工具及升格（Q5）、workspace.yaml schema 化、**修改任何冻结契约**、沙盒原型直接转生产（resume 以 P4 测试集为准重新实现）。

## 6. Validation Plan

### 6.0 步间依赖与分步验收支撑（评审追加核实，非仅阶段编号推定）

| 边 | 依据 | 独立可验收性 |
|---|---|---|
| P1 无前置 | contract-eval 自写 JSONL 审计含 execution_id（`tools/contract-eval.py:52,201,243-300`，V2 实测）；gate_set ∈ registry 校验是调用方本地逻辑（读 `config/main-chain-capabilities.yaml`） | ✅ P1 四条验收均不依赖 run 日志；**ISSUE-03 可随 P1 关闭** |
| P2 → P1 | `gate_result`/`contract_eval` 事件的 payload 形态取决于 P1 采集的退出码+原始输出；先定契约会空转 | P2 验收（schema/强制 certainty/`aic run record`）在 P1 形态上定义 |
| P3 → P1+P2 | 采集点 = P1 的调用 × P2 的持久化归宿（06 §6 原话「P1 的持久化归宿 = P2 日志」） | P3 验收含「无 agent 转述残留」grep，需两者就位 |
| P4 → P2+P3 | resume 聚合读 run 日志；无 P3 则 gate/eval 事件缺失，只能验 L0 降级分支 | P4 的 L1 输出验收依赖 P3 事件存在 |
| P5 → P2-P4 | 负例针对四者产物（损坏行/缺事件/不存在任务/存在≠真伪） | P5 是收敛性测试集，天然最后 |

| 步 | 验收标准（全部以实际证据计） |
|---|---|
| P1 | ①develop Phase 4 判定由 AIC 产生且 execution_id 可回查 audit JSONL；②未注册 gate_set 被拒绝并提示合法名单（**ISSUE-03 关闭条件：负例测试证明无效输入不会被判定为通过**）；③既有 P79 测试全绿；④采集的 gate 原始行与手工运行 gate-runner 输出逐字节一致 |
| P2 | schema 文档带正反例；certainty 由写入路径强制（`aic run record` 无法产生 machine 事件——负测试）；损坏行 fail-loud 不静默 |
| P3 | gate 原始 JSON 行与 contract-eval verdict 以 machine 层级入 run 日志；无「agent 转述 gate 结果」路径残留（grep + 既有集成测试过） |
| P4 | e7 V6 沙盒场景 L0/L1 输出一致；降级表五行全部有测试命中 |
| P5 | 五类负例各有断言 |
| P72 | §5.6 正反例全过；`protected_paths.py` 全量单测 OK；清单注释与 not_protected 并存语义经评审确认 |
| 门禁 | 全量 CLI 单测 OK · check.py PASS · repo-lint 0 blocker/error · path-audit 0 broken · proposal-audit 状态一致 |

**实施约束（D14）**：批准后由人工/编码 Agent 按 P1→P5 分步实施、分步验收，不一次性下发；每步以实际调用链与测试证据验收，未满足条件不因 Agent 声称完成而关闭 ISSUE-03。回滚单位=每步独立（还原调用点/删命令/删 runs 目录）；run 日志纯新增，不与既有状态互写。

## 7. Risks

| 风险 | 缓解 |
|---|---|
| **采集路径绕过**（agent 仍按旧提示词自行跑 gate 并转述）——最大技术风险 | P3 同步修订 runtime-develop.md 措辞（过既有集成测试）；resume 对缺采集事件报 unknown（fail-loud 展示） |
| **P72 保护能力被高估**（把存在性检查当作完整删除防护） | §5.6 如实声明边界：仓库外路径无 git 删除检测；提案正文、清单注释、resume 输出三处一致表述 |
| **实现细节未冻结导致 Spec 期分歧**（D14 有条件冻结的代价） | Spec 阶段（实施前）逐项确认调用入口/签名/错误处理/字段；分歧回评审，不自行取舍 |
| **runs/ 目录被误清**（2026-09-24 同类） | D13：P72 登记（存在性检查）+ Always-Load 默认拒绝条款；跨机连续性靠 workspace 层备份策略（后续评估，不在首轮） |
| **范围蔓延**（对账工具/resume 升格/exec 被顺手带入） | §5.7 明确不做清单；proposal-audit 遗留项盯防；每步验收独立 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved** | 2026-10-23 |

> **评审依据（§1.2.2 三判据 + 依赖核查，AI 执行审计、用户裁定）**：
> ①出处——P1-P5 与关键约束均有可追溯锚点（gate-runner.py:193 / contract-eval.py:52,201,243-300 /
> e1-e7 / D13/D14 / ISSUE-20261022-03/-04），探索报告描述与已核验源码证据有明确区分；
> ②取舍——采纳 5 项有出处、不采纳 7 项有具体理由；提案保持 Proposed/Pending 直至本次裁定，
> 未将探索建议直接视为实施授权；③映射——§6 验收表逐步对应证据，§6.0 补齐步间依赖
> （P1 自包含实测：contract-eval 自写 JSONL 审计；ISSUE-03 可随 P1 负例验证关闭）。
> 审计执行 = `21174e4`（§6.0 补强）；注册 = `4db4bc8`。
>
> **批准边界（裁定原文要点）**：
> - 批准范围仅限本提案定义的 P1-P5 及明确列出的 P72 最小扩展；**不得解释为一次性编码授权**。
> - 按 P1 → P2 → P3 → P4 → P5 顺序分步实施、分步验收；每步以实际代码、测试和可回查证据验收，
>   不以 Agent 自述代替证据；P1 验收失败时不因后续步骤已规划而推进 P2-P5。
> - D14 边界继续有效：架构方向冻结 ≠ 生产接线完成；具体调用契约、输入校验、结果采集、失败语义
>   按实施期 **Spec** 确认——**先 Spec，不直接编码**。
> - ISSUE-20261022-03 仅在 P1 满足既定负例测试及其他关闭条件后关闭；ISSUE-20261022-04 不在
>   本轮批准范围，继续开放、后续轮独立裁定。
> - 不得借本次批准修改冻结契约（P79 附一/四/七/八、Task Card 判定模型）或扩展至提案明确排除的事项。
>
> **裁定性质**：提案评审通过，不代表任何实施阶段已经完成。

---

# 附一：P1 Spec（**Approved** 2026-10-23 — Draft-v2；授权 P1 实施）

> 性质：D14 非冻结项的实施前契约草案。只覆盖 P1；P2-P5 设计细节不在本 Spec 冻结。
> 依据：接口实读 `tools/contract-eval.py` / `tools/gate-runner.py` / `config/main-chain-capabilities.yaml`（2026-10-23）。
> **修订 v2（2026-10-23，用户条件评审意见采纳）**：§1 不落盘边界可验证化 + 临时文件生命周期；§2 空值/类型归类明示 + 最终拒绝语义；§3 审计关联 fail-closed 四情形 + execution_id 单一来源规则；§4 每类失败分类的"非成功"断言义务；§5 负例升为调用链级 + P79 回归不受影响；§6 验收逐条映射测试。

## 0. 冻结面与待定面

| 层次 | 内容 |
|---|---|
| D14 已冻结（架构方向） | AIC 代码侧调用 contract-eval 与 gate-runner；不依赖 Agent 经提示词自判/伪造执行结果 |
| P79 已冻结（零改动） | Runner Contract V1（request 语义、stdout=单行 Runner Result JSON、exit 0/1/2、not_participating 规则=附四规则 10）、contract-eval 判定模型（三态 verdict + audit JSONL）与判据 SSOT |
| 本 Spec 提出、实施期可确认（D14 非冻结） | 模块名/位置、函数签名、超时取值、错误结果 dict 形态、调用入口接点、诊断字段增减 |
| 明确不在 P1 | runtime-develop.md 措辞修订（P3）、run 日志落盘（P3，依赖 P2）、`aic run record`（P2）、resume（P4）、P72 清单扩展（独立小项，非 P1） |

## 1. 调用边界与输入契约

- 新模块（提案名 `cli/services/machine_calls.py`，实施可改），两个入口：
  - `invoke_contract_eval(project, change, task, workflow, phase, workspace=None)`
    子进程 argv = `[sys.executable, "tools/contract-eval.py", "--project", …, "--change", …, "--task", …, "--workflow", …, "--phase", …]`；`--workspace` 仅在显式给出时附加。六参全部显式（判定器「never derived」契约，调用方不代推导）。cwd = ai-system 仓库根。
  - `invoke_gate_runner(gate_set, inputs=None, options=None, not_participating=None, ai_root=None)`
    前置校验（§2，先于任何 spawn）→ 写 request.json（`{gate_set?, inputs{}, options{}, not_participating{}}`；not_participating 的 reason 必须非空字符串——附四规则 10）至 **tempfile**（P1 不建 runs/ 目录，那是 P2/P3）→ 子进程 `[sys.executable, "tools/gate-runner.py", request_path]`。
- 返回对象（P1 内存对象，**不落盘**——06 §6 P1 产出=接线模块+测试；落盘=P3/P2）：`{tool, argv, exit_code, stdout_raw, stderr_raw, duration_ms, parsed, audit, classification, diagnostics}`。

### 1.1 「不落盘」边界的可验证表述（v2）

| 边界 | 可验证判据 |
|---|---|
| 不新增持久化 | P1 不创建 `runs/` 目录、不写任何事件日志文件；测试断言：调用前后工作区**无新增持久文件**（唯一例外 = contract-eval 自身写入的既有审计 JSONL，属被调用方行为而非 P1 落盘） |
| 临时 request 生命周期 | request.json 用 `tempfile`（mkstemp/NamedTemporaryFile）创建，`finally` 保证删除；测试断言：调用返回后临时文件**零残留**；生命周期 = 仅覆盖子进程调用期间，不跨调用复用 |
| 只读既有审计 | P1 对 `contract-eval.jsonl` **只读**（读取 ≠ 持久化）：测试断言调用方读取前后该文件 mtime 与内容不变；写入方只有 contract-eval 自身 |
| 不提前并入 P2/P3 | 不改 `runtime-develop.md`（P3）；不实现事件 schema/`aic run record`（P2）；不建任何供 P2 复用的落盘钩子——P1 与 P2 的衔接点仅为"P3 将来消费本模块返回值"，不通过文件 |
| 契约不动 | Runner Contract V1 零改动；**不把 contract-eval stdout 变成机器协议**（其"不可解析"测试保持原样） |

## 2. gate_set 注册校验与拒绝语义（N1 缓解 = ISSUE-20261022-03 修复载体）

### 2.1 输入形态归类（v2 明示，不留实现者自行决定）

**归类规则 = 类型优先**：契约要求 `gate_set: str`；先判类型，非 str 一律 Invalid-type（含空容器 `[]`/`{}`）；仅 str 再判内容（`""` → Empty）。理由：类型优先避免「空容器既是空值又是类型错」的双重归属歧义，规则稳定可测。

| 输入形态 | 分类 | reason 值 | 必须证明 |
|---|---|---|---|
| 缺失（未提供）/ `None` | **Empty** | `empty-gate-set` | 拒绝；不沿用 Runner 的 `request.get("gate_set", "develop")` 默认值——调用方语义 = 显式必填，Runner 默认值行为对调用方不可见（调用方总是显式写入 request） |
| `""`（空字符串） | **Empty** | `empty-gate-set` | 拒绝；不得空洞通过 |
| `[]` / `{}` / `123` / `True` / 任意非 str | **Invalid-type** | `invalid-type` | 拒绝；**不被默认值或隐式转换（str() 等）吞掉** |
| 非空 str 但不在 registry 键集 | **Unknown** | `unknown-gate-set` | 拒绝 + legal 名单；不得空洞通过 |
| 在 registry 键集但条目为空列表 | **Empty（registry 侧）** | `empty-gate-set` | 拒绝（unknown 与空集合同防：Runner `.get(gate_set, [])` 把两者折叠成空洞 pass） |

### 2.2 拒绝语义

- 三类（Empty / Invalid-type / Unknown）**全部 spawn 前本地拒绝**，拒绝结果机器可读且**不伪造判定**：`classification="rejected-pre-spawn"`，`diagnostics={reason, requested, legal: [实时读取的 registry 键集排序]}`。
- **最终拒绝语义（v2）**：拒绝必须断言到**调用链最终结果**——`classification ∈ 失败族`、结果不含 `passed` / `eval-completed` / 任何成功语义（见 §5 调用链级负例）；不止断言校验函数返回错误。
- 合法名单实时读取（`load_registry` 同源逻辑），不硬编码。
- 边界：registry 已知但**全部 disabled** 属 Runner 冻结语义（enabled 过滤在 Runner 内），调用方不重复实现——P1 只对「键不存在 / 空列表」设防。

## 3. 退出码、原始输出与 execution_id 审计关联

- **gate-runner**：stdout = 单行 Runner Result JSON（Runner 不提供 --json 开关，输出即 Result）→ 原样采集不截断不改写；解析成功 → `parsed`；解析失败 → `classification="unparseable-output"`（诚实边界：等价 execution-failed，不猜测）。exit 0=passed / 1=blocked / 2=error —— 调用方只**映射**不重定义 Runner 聚合语义。
- **contract-eval**：**stdout 明确非机器协议**（`tools/contract-eval.py:280-283` 注释「Not a machine protocol」+ 测试断言输出不可解析）→ stdout 仅留档、**禁止解析**；机器证据 = 审计文件尾行 `<workspace>/metrics/by-machine/<machine>/contract-eval.jsonl`（:220）——verdict 三态 completed / not-satisfied / undetermined（:11）；exit 0 当且仅当 `verdict=="completed"`（:331）。

### 3.1 审计归属与关联 fail-closed（**v3**，2026-10-23 裁定修订 —— 消解 v2 内部矛盾）

> **裁定记录（用户，2026-10-23）**：**A** 接受当前归属判定机制（窗口切片 / 进程内锁 /
> 完成性门 / 完整上下文字段比对），但不得描述为「通过 execution_id 实现运行时归属」，
> 不得宣称彻底消除跨进程归属歧义；**B** 先修订本节内部矛盾，再按修订后契约作 P1
> 最终确认；**C** P79 继续冻结，不启动 per-run token；**D** P1 最终状态更新待本修订
> 完成并核对后进行，纯文档澄清不要求重复实现或重构审计系统。

**v2 内部矛盾（本修订消解）**：v2 情形表第 3 行要求「记录 execution_id 与本次调用上下文
不一致 → mismatch」—— 该检查唯一实现途径是运行时重算（从上下文计算预期 id 比对），
与同节「调用方不在运行时重算 execution_id 作为关联键」互斥。实现选择了不重算并以上下文
字段比对替代，未提交裁定 —— 属 Spec 冲突未解决、实现自行选边。本 v3 按裁定 B 修订如下。

**归属与关联机制（两类机制分工，修订后契约）**：

- **运行级归属（结构性机制）**：进程内 `_EVAL_LOCK` 串行化（快照 → spawn → 读新增段
  全程持锁）+ 新增段切片（spawn 前记行数，追加式文件按行号切新段）+ 完成性门 +
  歧义即败。**execution_id 不承担运行级身份认证** —— 冻结工具无 per-run 唯一 token
  （execution_id 为上下文确定性计算），相同上下文的两次执行在记录内容上不可区分，
  任何调用方机制都无法提供逐记录的运行身份证明。
- **execution_id 的角色（修订明确）**：仅作为审计记录字段与下游回查信息（验收①
  「execution_id 可回查 audit JSONL」）；调用方不在运行时重算（写入方唯一计算），
  重算仅存在于回归测试（交叉验证写入方规则未漂移，非运行时依赖）。
- **上下文字段比对的角色（术语精确化，替代 v1「确定性等价且更强」的未限定表述）**：
  对**上下文一致性判定**具有等价或更强的区分能力 —— 在字段覆盖完整、比较正确的前提下，
  完整上下文比对保留比截断哈希更多的上下文差异；但**不能替代独立运行身份验证**，
  不得把上下文匹配与运行身份认证混为一谈。

**失败情形（修订后边界，触发条件互不冲突）**：

| 情形 | classification | 语义 |
|---|---|---|
| 审计文件不存在 / 无任何记录 / **完成性门未过**（stdout 为空 = 工具未走完 finalize，窗内任何记录不可归属本执行） | `eval-evidence-missing` | 失败族；不判成功 |
| 新增段记录不可解析 / 必要字段缺失（execution_id / verdict / ts 任一缺） | `eval-evidence-corrupt` | 失败族 |
| **新增记录的完整上下文字段与本次调用上下文不一致**（替代 v2 的字面 execution_id 比对） | `eval-evidence-mismatch` | 失败族 |
| 新增段存在多条记录（无法确定归属） | `eval-evidence-ambiguous` | 失败族 |

- **完成性信号适用条件（裁定 B 要求明示）**：contract-eval 当前实现中所有 finalize
  完成路径（判定成功 / 判定失败 / 记录写入失败）都会输出人读行 —— 故「stdout 为空 ⟺
  未走完 finalize」在当前工具版本成立，合法的空输出不存在于已完成执行。该耦合属
  **实现事实而非工具契约**；工具行为变化时本门需随之修订（实施期耦合，已登记）。
- 全部情形不得误判为成功；不修复、不猜内容（fail-closed，仿 Runner「自身失败优先」）。
- 原始性：stdout_raw/stderr_raw 逐字节采集（utf-8 decode、errors="replace" 并记录替换事实）。

**已知结构性残余（裁定 A 接受，不宣称已解决）**：跨进程同上下文并发 + 本执行审计追加
失败（record-unwritable）+ 外部写者恰落观测窗口 —— 三者叠加时，单条外来记录与本次记录
在内容上不可区分，当前机制不能证明该记录的运行级归属。属契约边界内已披露的剩余风险；
未来若业务要求强运行身份保证，单独提出 P79 契约变更并评审。

---

## Implementation Record (P1, 2026-10-23)

**状态：Accepted（P1 最终验收通过，用户裁定 2026-10-23）**

**依据**：Spec §3.1 v3（`9c7b6fa`）；归属补强实现（`fb91f7d`）；ISSUE-03 独立关闭
（`ce1fc0a`）；定向测试 21/21、全量测试 1378 OK、`check.py PASS (2 warnings)`、
`proposal-audit 0 error`。

**交付**：`cli/services/machine_calls.py`（invoke_gate_runner / invoke_contract_eval）
+ `cli/tests/test_machine_calls.py`（21 用例）——提交 `5e55bf1`（实现）/ `31b4dcd`
（验收③补验：真实 exit-0 车辆逐字节一致）/ `fb91f7d`（归属补强：串行化 + 完成性门 +
歧义即败 + 并发负例）。

**裁定**：P102-P1 最终验收通过。Spec §3.1 内部矛盾已修订（v3），归属判定规则与当前
实现一致，missing、mismatch、ambiguous 的边界明确，已知结构性残余如实披露。该验收
基于提交的实现、Spec 与门禁证据。

**保留约束**：

1. `execution_id` 仅作为审计记录字段及下游回查信息，不承担运行级身份认证。
2. 当前机制不能证明特定审计记录的运行级归属；跨进程并发与本次追加失败等条件叠加时，
   仍存在不可区分的结构性残余。
3. 完成性门依赖当前工具版本所有 finalize 路径均输出人读行。工具行为变化时，必须重新
   验证并视情况修订 Spec。
4. P79 继续冻结。若未来需要运行级身份的不可歧义证明，应另行提出工具侧 per-run token
   契约变更并进行提案评审。
5. P2–P5 不因 P1 验收通过而自动获准推进，仍须遵循各阶段既定的授权与验收门。

**范围声明**：ISSUE-03 的关闭仅覆盖 `gate_set` 前置校验，不代表其他问题的关闭或
P102 后续阶段的验收。

**验收结论**：P1 通过；后续阶段继续阻断，直至各自的授权条件满足。

**后续阶段待办（各自独立授权）**：P2（运行事件契约，先契约后接线）→ P3（采集落地）→
P4（`aic resume` 原型）→ P5（负例集）；P72 清单最小扩展为独立小项（§5.6）。

## 4. 失败分类与诊断

| classification | 触发 | 说明 |
|---|---|---|
| `rejected-pre-spawn` | §2 校验失败 | 不 spawn；非零语义由调用入口映射 |
| `spawn-failed` | OSError / timeout | 不伪造 gate 结果 |
| `runner-error` | gate-runner exit 2 | Runner 自报 error（E3/E5/usage 等） |
| `blocked` | gate-runner exit 1 | 至少一 gate 未过（Runner 聚合） |
| `passed` | gate-runner exit 0 | Runner 聚合语义 |
| `unparseable-output` | stdout 非单行可解析 JSON | 等价 execution-failed |
| `eval-completed / eval-not-satisfied / eval-undetermined` | contract-eval 按 audit verdict 三态 | 以审计文件为准，exit 0/1 仅辅助 |

- 诊断字段：argv（仅路径/参数，无凭据）、exit_code、duration_ms、stderr_tail（≤2000 字符）、request_path；**超时取值待实施期确定**（建议先 600s，本 Spec 不冻结）。
- 总原则：任何采集异常降级为显式失败分类，**不产生「通过」**——与 Runner「Runner 自身失败优先于任何 gate 结果」同构。
- **非成功断言义务（v2）**：上表每一失败分类（含 §3.1 四情形）在测试中必须断言**最终结果不含任何成功语义**（`passed` / `eval-completed` / exit-0 映射）——即 §6 验收表中除 `passed` 正例与 `eval-completed` 正例外的每一行都配一条「该路径不产生成功判定」的负向断言；仅验证「报了错」不算达标。

## 5. ISSUE-20261022-03 负例验证与关闭条件

- **负例（v2：调用链级——全部经公开入口 `invoke_gate_runner` / `invoke_contract_eval` 驱动，断言最终结果，不止断言内部校验函数）**：
  1. unknown gate_set（如 `nonexistent-set`）→ 最终结果 `rejected-pre-spawn` + legal 名单 + **零子进程 spawn**（spawn 探针断言）+ 结果不含 passed/成功语义；
  2. Empty 族（缺失 / `None` / `""`；registry 侧空列表注入）→ 最终结果 `rejected-pre-spawn`（empty-gate-set）+ 无成功语义；
  3. Invalid-type 族（`[]` / `123` / `{}`）→ 最终结果 `rejected-pre-spawn`（invalid-type）+ 无隐式转换痕迹（argv/request 中不得出现被转换后的值）；
  4. request 文件不可解析 → Runner exit 2（E5）→ `runner-error`，不伪造；
  5. 审计关联 fail-closed 四情形（§3.1：missing / corrupt / mismatch / ambiguous）→ 各自失败分类，**不判 completed**。
- **正例**：`develop` 最小 request → 采集 stdout 与手工运行 gate-runner **逐字节一致**（提案验收④）；contract-eval 调用后 audit 尾行 execution_id 与重算值一致（验收①，测试性交叉验证）+ 正常路径 verdict/exit 映射正确。
- **P79 回归不受影响**：`test_gate_runner*.py` / `test_contract_eval.py` 全量通过作为关闭前置（= 提案验收③）；Runner/判定器源码零改动（diff 审查）。
- **关闭条件（ISSUE-20261022-03）**：上述调用链级负例 1-3 落库并通过（证明**调用链层面**拒绝无效输入、无效输入不可能产生任何成功判定）+ 提案验收①-④证据齐 + P79 回归全绿 + 「空洞 pass 路径在调用方侧不可达」经代码审读（spawn 前置校验为唯一入口）→ 按 issue-policy §3 记修复引用后关闭。

## 6. P1 验收映射（v2：逐条对应测试/证据）

> **§3.1 补强记录（2026-10-23，P1 验收裁定后修正，`fb91f7d`）**：用户代码级审查发现
> 切片法在同上下文并发追加时无法证明记录归属（A 追加失败 + B 记录落窗 → 误认领风险）
> → 归属模型补强：①进程内 `_EVAL_LOCK` 串行化（快照 → spawn → 读新增段全程持锁）；
> ②完成性门：stdout 为空 = 工具未走完 finalize → eval-evidence-missing（只取布尔
> 事实，不解析 stdout 内容）；③新增段 ≥2 → ambiguous fail-closed（同上下文记录
> 内容不可区分，歧义即败）。**结构性残余（如实声明）**：跨进程同上下文并发 + 本执行
> 追加失败（record-unwritable）+ 外部写者恰落窗 三者叠加时，单条外来记录在内容上
> 与本次不可区分 —— 彻底消除需工具侧 per-run token（P79 冻结面，越界）；冻结工具
> 契约内无法完全关闭，已在模块 docstring 与本注记声明。并发负例：
> 同上下文交错 → ambiguous；工具未完成 + 外来记录 → missing；双线程串行化 →
> 各自认领无交叉采纳。

> **Spec 裁定（2026-10-23，用户）**：附一 Draft-v2 **Approved**，授权 P1 实施（范围 = P1 模块与测试）。
> 边界：独立于 P102 全部步骤的授权，不代表 P1 已验收；P1 验收失败停在 P1；P2-P5 本次不授权；
> ISSUE-03 仍 open，满足既定关闭条件后另行审定；P79 冻结不借 P1 改动；不落盘判据照守；
> runtime-develop.md 不提前修改。两项待确认点裁定：§2.1 类型优先**接受**（共同安全结果 =
> 拒绝 + 无成功判定 + 错误信息足以定位输入）；§3.1 运行时/测试分层**接受**
> （测试交叉验证对象 = 实际记录字段，非仅两个独立计算互等）。
> **硬性验收条件（6 项）**：①输入安全（三分法经公开入口、不被默认值吞掉、无成功判定）；
> ②审计关联 fail-closed 四情形 + 运行时不重算关联键；③成功路径逐字节一致；④P79 全量回归 +
> 冻结契约零改动；⑤无持久化副作用（tempfile 生命周期 + 不提前接 P3）；⑥ISSUE-03 关闭须
> 调用链级负例证据、满足既定条件，不因编码完成或单测通过自动关闭。

| 提案验收 | 具体测试/证据 |
|---|---|
| ① 判定由 AIC 产生且 execution_id 可回查 audit JSONL | §5 正例：audit 尾行读取 + execution_id 交叉验证（重算 == 记录）；§3.1 关联机制 |
| ② 未注册 gate_set 被拒绝并提示合法名单 | §5 负例 1（unknown + legal 名单 + 零 spawn + 非成功断言） |
| ③ 既有 P79 测试全绿 | §5「P79 回归不受影响」：全量 test_gate_runner*/test_contract_eval* 通过 |
| ④ 采集行与手工运行逐字节一致 | §5 正例：stdout 逐字节比对 |
| P72 扩展（§5.6） | 独立小项，非 P1 范围；其正反例随 P72 实施单独验收 |

Spec 不改验收标准本身，只把每条映射到可复核证据。
