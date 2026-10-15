# Change Proposal: P93 — Session/Task Handoff 治理契约（交接触发 · 职责边界强制 · 跨会话承接；与 P68 分案互补）

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural（governance 治理契约 + 既有 runtime 修订 + 入口登记；**不新增 workflow / runtime / command / Registry / 状态机**；交接载体复用 P68 与既有资产） |
| Author | AI Maintainer |
| Created | 2026-10-15 |
| Reference | 用户 2026-10-15 立案裁定（六项 + 「批准立案，不等于批准执行行为变更」）及同日入册批授权（吸收实验修正、保留 §4.1 待裁定）；外部建议书（用户提供，2026-10-15，Session Handoff 三层机制设计）；P68-WORKQUEUE-HANDOVER（Proposed，载体契约互补案）；P88-ISSUES-MECHANISM（Implemented）；`governance/CONTEXT_RETENTION.md`；`governance/CONTEXT_LOADING.md`；Review→Fix 交接实验（2026-10-15：源 `outputs/code-review/261015-qa-manage-batch-insert-2/review-report.md`；交付记录 `logs/code-review-20261015-102355.md` 追加 7 :352-383，Handoff ID `RH-261015-qamanage-write-path-01`） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 现状事实（2026-10-15 实测）

| # | 事实 | 证据 |
|---|---|---|
| F1 | 交接触发表只认「New large task」一种事件（上下文压力语义）；**职责边界变化（Review→Fix）、主任务切换、同一任务续接、暂停恢复**均无触发路径 | `governance/CONTEXT_LOADING.md:182-186` |
| F2 | 职责边界只有半条：review runtime「默认不修改业务实现」+ 用户显式授权 Fix-Apply 扩展（**同会话执行**：Sync → Fix-Apply → Build/Check → Commit & Push → Record 五步） | `templates/runtime/runtime-code-review.md:16-18,215-231`；`workflows/code-review.md:113-114` |
| F3 | 载体层已有案未定稿：P68（Proposed，2026-09-23 立案，Review Log 自立案起 **Pending 未裁定**）= work-queue 交接 9 节契约模板 + handoff 技能模式划分 + 两处入口登记，Option B 推荐未批 | `reports/proposals/P68-WORKQUEUE-HANDOVER.md`（§3.2；Review Log :143） |
| F4 | context-summary 半边已存在：Keep/Drop 优先级 + Handoff Summary 模板 + 40/60/80 触发 | `governance/CONTEXT_RETENTION.md:12,42-55`；`governance/ATTENTION_MANAGEMENT.md:43-45,84` |
| F5 | 主链链内已有机器形态交接：run 记录 + artifact handoff slots（loose coupling + explicit handoff record） | `cli/services/chain.py:6`；`cli/services/chain_launcher.py:6-11` |
| F6 | 问题登记已有独立车道：Issue Registry（status×disposition 正交，自动登记 ≠ 修复授权） | `governance/policies/issue-policy.md`（P88，Implemented） |
| F7 | **通用交接载体 Skill 已存在且可用**：触发五类（任务切换 / compact / 收尾 / 跨工具 / 上下文 ≥50%）；P0/P1 六项采集（Task/Done/Decisions/Leftovers/Contract changes/Notes）+ 降噪 + 模板 ≤~50 行 + 持久化 `workspaces/<project_id>/contexts/session-state.md`（≤60 行，**显式覆盖语义**）+ 恢复流程 + 验证清单 | `skills/handoff/SKILL.md:2-3,15-21,25-34,48,59-61,84,86-92`（P68 §1.1/§3.2 即以该 Skill 为扩展基础） |
| F8 | **交接能力存在 ≠ 交接会发生（实验反向实证）**：2026-10-15 Review→Fix 交接实验中，Handoff 仅在**用户显式要求**（外部提供 10 节模板）时才产生；Review 会话按现行契约的默认收尾形态即 `review-report.md` §17（收尾状态与交接要点），不生成任何交接记录。若用户未要求，F1 的职责边界变化不会触发任何交接 | 交付记录 `logs/code-review-20261015-102355.md:352-383`（「按用户提供的 10 节模板生成」）；默认收尾形态 `outputs/code-review/261015-qa-manage-batch-insert-2/review-report.md` §17（§17.2/§17.3 为散装交接要点，非结构化交接记录） |

### 1.2 需求（用户原话，2026-10-15）

> 「还有个思考，系统是否应该引入交接入口，这样方便两个会话之间传递信息，同时避免，一个会话同时处理多个不通任务，导致上下文污染，最终影响输出质量。比如，我完成了review，reivew的修复不应该在review会话中进行，应该新起会话，继续开发」

### 1.3 用户裁定（2026-10-15，立案批）

| 决策项 | 裁定 |
|---|---|
| 是否立案 | **通过**（载体与强制触发规则尚未闭环） |
| P93 与 P68 关系 | **分案，互相引用**：P68 = 交接载体契约（记录包含什么）；P93 = 交接治理契约（何时交接、哪些职责边界强制、如何承接） |
| Review → Fix | 第一优先场景；**必须处理既有 Fix-Apply Extension** |
| Fix-Apply Extension | **保留现行契约作为基线**；是否改为跨会话交接列为待裁定项——不能仅凭新提案废除已实施行为 |
| 交接状态 | **不新增独立状态机**；复用既有队列、Issue、载体状态语义 |
| CLI 自动化 | 不纳入 V1（先验证治理规则与现有资产能否闭环） |
| 授权范围 | **仅立案和方案评审，不授权实施**；契约审批完成前保持现有工作流行为不变 |

### 1.4 载体层缺口评估（2026-10-15 补，经 handoff Skill 实测；实验后修订）

通用 Skill 已具备交接基本能力（F7），但对照 Review→Fix 场景存在载体缺口——**这些缺口属 P68 载体批与验证范围，不预置进本案治理条款**：

| 缺口 | 现有 Skill 表现 | Review→Fix 的额外要求 |
|---|---|---|
| 交接路由 | 记录下一步待办 | 明确进入 Fix / Spec / 暂无法判断 |
| Review 结论 | 归纳结论 | 保留原始 Finding 编号、严重程度、证据引用 |
| 处理范围 | 记录 Leftovers | 区分已接受 / 已排除 / 待确认的 Finding |
| 决策约束 | 记录 Decisions | 区分已批准契约 vs 仅 Review 建议 |
| 验收要求 | 记录 next step | 每个已接受问题有可验证验收标准 |
| 证据版本 | 允许记提交哈希 | 明确 Review 对应仓库、分支、提交（P91 参照系） |
| 职责边界 | 通用任务交接 | **Fix 会话不得扩大范围、不得把建议当批准**（此条属治理层，入本案 policy） |
| **落盘位置与命名**（实验后增补，P68 评审输入） | 会话交接有 `session-state.md` 既定路径；任务交接无任何规则 | Review→Fix Handoff 全文**未落盘**（§1.5 缺口 G1）——交付时核查三处候选（workflow Outputs 只声明 `review-report.md` / handoff Skill 语义不同 / `logs/` 有 `ops-handover-20261013.md` 先例但无命名规则）均无既定位置 |
| **承接回执可寻址性**（实验后增补，P68 评审输入） | 无承接回执概念 | 承接方的确认/核验过程零持久化（§1.5 缺口 G2），无法事后验证承接纪律是否执行 |

关键区分：**上下文交接 ≠ 任务授权**；**Review 发现问题 ≠ 已批准修改方案**。载体能力存在不等于治理问题已解决——P68/P93 不因该 Skill 的存在视为已批或已完成。

### 1.5 实验证据与证据缺口（2026-10-15 Review→Fix 交接实验，入册批吸收）

实验产生两项**独立证据缺口**（证据等级标注：〔实测〕= 第三方会话 fresh 验证；〔材料〕= 依据原始材料核对；〔声明〕= 仅会话声明，未持久化）：

| # | 缺口 | 事实 | 证据等级 |
|---|---|---|---|
| G1 | **Handoff 全文未落盘** | 10 节正文仅 inline 交付于 Review 会话对话中，无任何持久化文件；交付记录自述「未落盘，仅 inline 交付」且「保存位置决策仍悬」。后果：任何第三方会话无法读到 Handoff 原文，还原核查不可独立复验 | 交付记录 :352-383〔材料〕；全工作区 grep `RH-261015` 仅命中交付记录本身〔实测〕 |
| G2 | **承接回执未落盘** | 接手侧的承接过程（是否读正典、如何核验、是否冲突澄清）零持久化证据；全工作区无接手确认报告文件。「接手验证」相关表述只能停留于声明级 | 同上 grep〔实测〕 |

实验附带事实（供评审参考，均〔材料〕级，源自交付记录与源报告）：

- **确认语义须分层**：实验中「用户确认」为**交付侧内容确认**（log:383），不等于**承接侧就绪确认**（DoR 式输入完备核验）；两者被混用一词。
- **行号锚点抗漂移**：诊断 log 在源报告冻结后仍持续追加（log 终写 11:57 vs 报告 11:34），交接内容若以「log :N」为证据指针，行号随追加漂移，须同时锚定追加节名。
- **接手侧证据不足声明**：本实验**不能**作为「承接纪律可执行」或「Fix 会话角色边界已验证」的证据（G2）。
- **共享工作区限制**：本实验在共享工作区环境下进行，**未验证**跨会话隔离恢复（session-state 机制未被使用，见验证 g）。
- 实验暴露的载体字段候选（Handoff ID / Verdict / Route / Finding 编号沿用 / 范围三态 / 验收标准 / Status / 可并行项 / 证据参照系 / 否决记录等）**不固化为正式字段**，仅作为 P68 载体批评审输入；其中 `blocked` 状态与裁定「不新增状态机」存在张力，列入 P68 评审议题而非预置结论。

## 2. Root-Cause

1. **触发层缺契约**：CONTEXT_LOADING 触发表按上下文压力（40/60/80）组织，职责与任务语义事件（边界变化/任务切换/续接）从未进入触发表；F8 实证仅靠用户记得要求，交接不会发生。
2. **职责边界有默认无承接路径**：review 的 fix-apply 逃生门是「同会话继续」形态——审查者授权后亲自修改并自我背书（Build/Record 均同会话），不存在「授权后经交接由独立会话承接」的形态。
3. **载体与治理从未分层**：P68 立案时正确地把范围收窄为「不新增 workflow/runtime」，代价是治理半边（触发/强制/承接）从此无案可落——两类问题被混为一件事后，各自都无法闭环。

## 3.1 外部成熟实践

### 采纳

| 外部做法 | 出处 | 对本提案的意义 |
|---|---|---|
| 审查独立性**机器强制**：必需审查规则下「拉取请求作者无法批准自己的拉取请求」；规则集可配置「要求最近的可评审推送必须得到**推送者以外**的其他人批准」 | GitHub Docs《批准需要审查的拉取请求》（enterprise-server 3.19）；GitHub Docs《规则集的可用规则》（2026-10-15 实测检索确认原文） | 结构上分离「判断者」与「改动者」且由平台强制而非靠自觉——正是 Review→Fix 跨会话强制的外部对应物；佐证方案 A（授权后交接）优于仅口头纪律 |
| 交接（handover）是独立文档类型 + 指针优先不复制 | Diátaxis handovers；Microsoft Azure Well-Architected 记录写作原则（**P68 §3.1 已核实来源**，本案复用其边界不重复引证） | 支撑分案边界：P68 管记录形态（载体），本案管触发与强制（治理）；两案各自引用同一外部类型边界 |
| 「Definition of Ready」式承接前置核验：新执行者启动前确认输入完备，缺项先澄清不自行补造 | 敏捷 DoR 实践（通用工程惯例） | 对应承接纪律（§4.1-⑤）第 3-4 步：核验来源/状态/验收仍有效、冲突先报告；并支撑**交付侧确认 ≠ 承接侧就绪确认**的语义分层（§1.5） |

### 不采纳

| 不采纳 | 理由 |
|---|---|
| 引入外部会话管理器 / 多代理编排框架 | V1 是治理契约，不依赖执行器；用户裁定 V1 无 CLI、无会话管理器 |
| 强制所有操作跨会话（机械拆分） | 同一职责内连续操作（develop 中编辑→测试→修测试）是同一任务的自然步骤；外部建议书同此判断 |
| 第三方 handoff 状态机（ready/in-progress/completed） | 与 P88 status×disposition、P68 队列状态形成第三套状态；用户裁定复用既有语义 |

### 映射

落在 `governance/policies/handoff-policy.md`（新，治理契约）+ 既有 runtime 修订（按裁定结果）+ 三处入口登记；**复用** P68 载体模板（唯一权威，本案只引用）、P88 Issue Registry、CONTEXT_RETENTION 模板、chain artifact slots。不引入任何外部工具。

## 3. Options

### 3.1 Option A — 不做（维持现状）

否：F1/F2 触发与承接均缺；F8 实证交接不会自发发生；Review 会话自我背书的形态无替代路径；上下文污染场景（用户原话）无契约约束。

### 3.2 Option B — 治理契约分案（**推荐**）

P93 管「**什么时候必须交接 + 哪些职责不得混用 + 如何承接**」；P68 管「**交接记录长什么样**」。P93 引用 P68 载体模板，不复制定义；P68 不因本案扩展到治理层。V1 = 治理契约 + 入口登记 + 既有资产衔接，第一强制场景 Review → Fix。

### 3.3 Option C — 并入 P68 扩展范围

否：P68 Type 明确「**不新增 workflow/runtime**」，治理层必须动 runtime 语义，Type 不同；且 P68 自 2026-09-23 Pending 至今，扩范围等于重启已收敛的评审。分案后两案可独立推进。

### 3.4 Option D — 新增 handoff workflow/command（P61 形态）

否：同 P68 Option A 的裁定理由——交接是会话收尾时 AI 产出，非用户发起命令，形态不匹配（P68 已裁定排除；本案不翻案）。

## 4. Recommendation

采用 **Option B**。预期效果：Review 发现需修复问题后，会话以「审查结论 + 交接记录」收尾；修复在新会话按承接纪律执行、独立验证；主任务切换/续接/暂停恢复有明确去处；同一职责内操作不被机械拆分。

### 4.1 待裁定子决策（每条附建议；**审批前均不实施**）

| # | 决策 | 建议 | 理由 |
|---|---|---|---|
| 1 | **Fix-Apply 执行边界（核心）** | **方案 A**：授权语义不变（仍须用户显式授权），执行方式改为交接——授权后 Review 会话生成交接记录并收尾，由新会话承接修复；用户倾向 A。方案 B：保留同会话 fix-apply，跨会话交接仅为推荐路径 | A 直接解决审查独立性与自我背书（外部独立性强制同向）；但**改变现行契约执行行为**，须评审后裁定，且需确认五步扩展（Sync/Build/Commit/Record）在新会话中的归属；**基线 = 现行契约不动** |
| 2 | 与 P68 的定稿顺序与唯一权威 | 载体分层唯一权威：**通用载体 = 现有 handoff Skill（复用，本案不改）**；work-queue 契约 = P68 载体模板；治理条款唯一权威在本案。载体字段缺口（§1.4 前六行 + 实验增补两行）**不预置入本案**——先经验证 b 实测现有模板承载能力，证实不足再经 P68 载体批最小扩展；职责边界缺口（§1.4 末行）属治理层，入本案 policy。两案**独立评审、互不阻塞**（P93 引用 P68 提案文本为占位）；若 P68 被否决，载体引用回退为 `CONTEXT_RETENTION`/handoff Skill 最小扩展 | 避免两案并行修改同一契约 + 避免因发现 Skill 而重复建设（用户裁定「复用优先」）；P68 现状 = Proposed/Pending（F3），不应默认其先实施 |
| 3 | 强制粒度 | **V1 唯一硬边界 = Review→Fix**（有显式授权事件作为锚点）；主任务切换 / 同一任务续接 / 暂停恢复为「应交接」（推荐 + 入口可达），**不设机器强制** | 无机器可执行判据的硬条款即伪契约（P79 R1 教训：声明而无消费者）；「不必交接」清单显式入契约防过度拆分 |
| 4 | 入口登记位置 | 三处各一行引用：`CONTEXT_LOADING.md` 触发表新增「职责边界变化 / 主任务切换」行、`OPERATIONS.md` 续接处、受影响 runtime（review / develop）内联一句 | 与 P68 的两处入口登记（:89）合并考虑，避免同一文件两批各插一行 |
| 5 | 承接纪律 | 采外部建议书五步入 policy：读交接记录 → 加载引用正典与代码 → 核验来源/状态/验收仍有效 → 冲突或缺失**先报告澄清不补造** → 只执行交接范围；**不得扩大范围、不得把 Review 建议当批准**；**承接侧就绪确认与交付侧内容确认显式分层**——交付方/用户的「已确认」不替代承接方第 3 步核验（实验 G2 + §1.5 确认语义分层） | 与 REPOSITORY_FIRST / UNDETERMINED 纪律同向；交接记录是入口导航，**不凌驾于正典**（外部建议书原则，采纳） |
| 6 | `session-state.md` 覆盖行为（并行任务恢复） | V1 policy **只登记引用不扩载体**；「多任务并行/切换后旧任务恢复依据是否丢失」列为验证 g 实测；若证实丢失且业务需要，历史保留语义另立载体批（不塞进本案） | `SKILL.md:59` 显式「Overwrite the previous state (it is the *current* state, not a log)」——单文件当前态语义，与多任务并行恢复存在张力；先验证后扩展 |

## 5. Proposed Changes（V1）

| # | 文件 | 变更 |
|---|---|---|
| 1 | `governance/policies/handoff-policy.md`（**新**） | 触发条件三类（强制 / 应交接 / 不必交接）+ 职责边界条款（Review→Fix 第一硬边界，执行形态按裁定 ①）+ 承接纪律五步（裁定 ⑤）+ 状态与载体引用规则（不新增状态机）。形态对齐 `issue-policy.md` 先例（P88） |
| 2 | `templates/runtime/runtime-code-review.md` | Fix-Apply Extension 段按裁定 ① 结果修订（A：授权后转为交接产出；B：增「推荐跨会话承接」一句）。**审批前不动** |
| 3 | `templates/runtime/runtime-develop.md` | 承接段一句：从交接记录加载任务时按 `handoff-policy` 承接纪律核验。**审批前不动** |
| 4 | `governance/CONTEXT_LOADING.md` + `OPERATIONS.md` | 入口行各一（裁定 ④；与 P68 的入口登记合并执行以免冲突） |
| 5 | `reports/PROPOSALS.md` + `reports/README.md` | 本案索引登记 |

### 5.1 明确不做

- **不改 `skills/handoff/SKILL.md`**（通用载体复用优先；字段扩展先经验证 b 实测，证实不足再走 P68 载体批最小扩展）；
- 不新增 workflow / runtime / command / Registry / 状态机；
- 不定义交接字段表（唯一权威分层见裁定 ②；P68 未定稿前引用其提案文本为占位；实验暴露的字段候选仅作 P68 评审输入，不固化）；
- 不实现 CLI 自动化、会话管理器、上下文摘要服务、路由引擎；
- 不把所有操作机械拆成新会话（「不必交接」清单显式入契约）；
- **审批前不改变任何既有工作流行为**（含 Fix-Apply 同会话执行）；
- 不修改 P68 文本（互引若需 P68 侧加一行，属裁定 ② 的执行细节，另行小批）。

## 6. Validation Plan

| # | 场景 | 期望 |
|---|---|---|
| a | 契约自洽交叉核对 | handoff-policy 与 REPOSITORY_FIRST / CONTEXT_LOADING / AI_OPERATING_RULES / issue-policy 无条款冲突 |
| b | 真实场景 dry-run（**先验证后扩展**） | 按用户建议四步：① 现有 review 结果由 **现有 handoff Skill**（不改）生成交接摘要 → ② 新会话只喂摘要 + 引用正典，判断应进入 Fix / Spec / 无法判断 → ③ 核查能否准确还原问题、证据、已批准范围、未决事项、验收标准 → ④ **记录模板承载缺口清单**（§1.4 逐项实测），作为 P68 载体批输入——**不在本案预置字段**。**现状受阻（实验 G1）**：2026-10-15 实验的 Handoff 全文未落盘，第 ②③ 步对该次交付不可独立复验；重跑前须先解决落盘可寻址性（P68 载体批），否则重复实验仍产生不可寻址产物 |
| b2 | 方案 A 交接链路推演（裁定 ① 通过后） | 审查结论 → 交接记录（P68 占位模板）→ 新会话承接五步 → 独立验证；承接侧就绪确认须有持久化回执（实验 G2 缺口的闭合判据） |
| c | 唯一权威核对 | P93 与 P68 交叉引用各恰好一处定义点（双向 grep 可验证） |
| d | 门禁 | `tools/check.py` PASS；repo-lint / path-audit / proposal-audit 全绿；runtime 修订后 `prompt-metrics` prefix 稳定 |
| e | 语言纪律 | policy 中文（issue-policy 同）；runtime 修订英文（repo-lint Rule 4） |
| f | 行为回归 | 审批前批次 diff **不含**任何 runtime/workflow 行为变更（git 边界核对，逐文件） |
| g | `session-state.md` 覆盖行为实测（裁定 ⑥） | 构造两任务并行/切换场景：确认单文件覆盖语义（`SKILL.md:59`）下旧任务恢复依据是否丢失；结论记入实施/评审材料，**不在本案改载体**。**前提现状（2026-10-15 实测）**：`workspaces/` 下 **0 个 session-state.md**——该机制从未被使用，验证 g 无既有产物可考，**须先构造场景** |

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | 两案并行修改交接契约，出现两个权威 | 唯一权威条款（§4.1-②）+ 双向 grep 核对（验证 c） |
| R2 | 硬边界写成伪契约（无判据、无消费者） | V1 仅 Review→Fix（有显式授权事件锚点）；其余降为「应交接」推荐级（§4.1-③） |
| R3 | 交接被滥用为「什么都新开会话」 | 「不必交接」清单显式入契约；触发三类分明 |
| R4 | P68 被否决导致悬空引用 | 裁定 ② 回退路径：CONTEXT_RETENTION 模板最小扩展 |
| R5 | 与 P73（code-review 历史重入）概念摩擦 | 方向相反不冲突：P73 = 载入历史会话**继续审**，P93 = 审毕**交给**新会话修；条款互指不改 P73 |
| R6 | 方案 A 改变 Fix-Apply 行为后用户习惯断裂 | 授权语义不变（仍须显式授权）；wizard/命令面零改动；变更前后对照在实施记录列明 |
| R7 | `session-state.md` 单文件覆盖语义丢失并行任务恢复依据（`SKILL.md:59` 显式 overwrite，非历史日志） | 裁定 ⑥：V1 不改载体；验证 g 实测；若证实且业务需要，历史保留语义另立载体批 |
| R8 | 交接记录不可寻址（实验 G1/G2 实证）导致交接链路不可审计 | 落盘位置与命名、承接回执可寻址性列为 P68 载体批评审输入（§1.4 增补两行）；在 P68 定稿前，本 proposal-audit 门禁侧不新增检查（避免为未定稿载体预置机器规则） |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **立案通过**（六项裁定见 §1.3：分案互引 / Review→Fix 第一优先 / Fix-Apply 基线保留 + A·B 待裁定 / 不新增状态机 / V1 无 CLI / 仅立案不实施；「批准立案，不等于批准执行行为变更」） | 2026-10-15 |
| User (AI Maintainer operator) | **入册批授权**：吸收 Review→Fix 交接实验修正（F8 / §1.5 缺口 G1·G2 / §1.4 增补两行 P68 评审输入 / 裁定 ⑤ 确认语义分层 / 验证 b·g 受阻标注）；§4.1 待裁定维持不变，Fix-Apply 方案 A/B 不预决 | 2026-10-15 |
| 待裁定 | §4.1 六项子决策（核心 = ① Fix-Apply 执行边界） | — |
