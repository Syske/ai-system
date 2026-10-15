# Change Proposal: P95 — Triage 路由治理车道补齐（Inbox → Issue Registry / P Proposal · 去重核对正式注册表）

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural（既有 Triage 契约的最小补齐：路由表 +2 行 + 去重步骤一句；**不新增 workflow / runtime / command / 门禁 / 字段模板 / 独立分流文档**） |
| Author | AI Maintainer |
| Created | 2026-10-15 |
| Reference | 用户 2026-10-15 立案裁定（仅评估与立案，不实施不推送；两条草稿处理边界见 §1.3）；P71 Experience Inbox（Implemented，`governance/memory/MEMORY_GUIDELINES.md` §Triage）；P88 Issues 机制（Implemented，`governance/policies/issue-policy.md` + `reports/ISSUES.md`）；proposal-policy（`reports/PROPOSALS.md` 索引） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 现状事实（2026-10-15 实测）

| # | 事实 | 证据 |
|---|---|---|
| F1 | Triage 路由表共五车道，目的地全部是知识/能力类去向：canonical experience → `governance/memory/<category>/`、rule → `governance/standards/`、capability → `skills/`、单项目 → project workspace、Discard（记原因）。**没有任何车道通往治理登记面**（Issue Registry / P Proposal） | `governance/memory/MEMORY_GUIDELINES.md` §Triage 路由表（2026-10-15 实测五表行） |
| F2 | 去重步骤只有动作没有核对对象：「verify the source **first**, then dedupe, then route it」——未指明 dedupe 须核对哪些正式登记面；`reports/ISSUES.md`（P88 注册表）与 `reports/PROPOSALS.md`（提案索引）均不在核对要求内 | `governance/memory/MEMORY_GUIDELINES.md` §Triage 首段（同日实测） |
| F3 | 活实证：`governance/memory/drafts/` 现存 **3 条悬置草稿**（2026-10-14 一条 + 2026-10-15 两条，全部未 triage）。其中 2026-10-15 `contract-external-target-branch-inference` 所述契约缺口已被 P92 F6 覆盖（提案层面），但现行路由表**无法表达「关联现有提案 / 登记 Issue」这类去向**——草稿只能悬置或被误路由到知识车道 | `ls governance/memory/drafts/`（三条实测）；`reports/proposals/P92-CODE-REVIEW-REQUIREMENT-BRANCH-DEFAULT.md` F6；`reports/PROPOSALS.md` P92 行 |
| F4 | 三条草稿的 `Candidate Category` 各自标注为 skill / skill / standards——**知识车道在字面上可达**，但三条的真实价值都是治理发现（流程缺陷 / 契约缺口），按现行五车道只能变形为经验条目或规则条文，治理登记（可追踪、可裁定的 Issue/提案）无路可达 | 三条草稿 `Candidate Category` 字段逐条实测 |

### 1.2 Root-Cause

P71 设计时 Inbox 的候选域假定为「经验类知识」（experience / rule / capability 三分），五车道与该候选域自洽；P88（Issue Registry）与 proposal-policy（P 提案）各自定义了治理登记入口，但**与 Inbox triage 之间没有路由衔接**——治理类发现落进 drafts 后，五车道给不出合法去向。这不是两套机制的缺陷，是两者之间的**缺一段车道**。

### 1.3 用户裁定（2026-10-15，立案批）

| 决策项 | 裁定 |
|---|---|
| 是否立案 | **通过**（Proposed，仅评估与立案，不实施不推送） |
| 目标 | 补齐现有 Triage 路由缺口 |
| 修改范围 | `MEMORY_GUIDELINES.md` 路由表及必要的去重说明 |
| 预期内容 | 增加 `→ Issue Registry`、`→ P Proposal` 两条路由；明确先核对正式注册表再去重 |
| 规模 | ≤15 行作为**目标**而非硬性指标 |
| 草稿处理边界 | `branch-level-review-cross-task-stacking`：先核对正式注册表和提案目录再决定去向，**不预判**必须同时登记 Issue 和 P 提案；`contract-external-target-branch-inference`：先验证 P92 F6 覆盖关系，若确实重复则关联现有记录并按 P71 规则关闭，不重复立案 |
| 授权分离 | **立案 P95 与执行草稿 triage 是两个不同的授权动作**——本轮只授权立案，三条草稿（含 2026-10-14 第三条）留待 P95 获批后再执行 Triage |
| 成功标准 | 见 §5.1 |

## 2. Options

### 2.1 Option A — 不做（维持现状）

否：F3 活实证——草稿只能悬置；治理发现被误路由到知识车道（F4）或长期滞留，与 P71「Inbox 不是停车场」的设计意图相悖。

### 2.2 Option B — 最小补两条车道 + 去重核对句（**推荐**）

路由表 +2 行（→ Issue Registry / → P Proposal）+ 去重步骤补核对对象（`reports/ISSUES.md` 与 `reports/PROPOSALS.md`）。零新资产、零门禁、不触碰 Hard Rule。规模 ≤15 行。

### 2.3 Option C — 重构 Triage 为统一分流框架

否：P71 刚收敛、五车道对经验候选域自洽；缺口只在治理车道一段，整段重构超出缺口范围且违反最小变更纪律。

## 3. 方案 B 细则

### 3.1 车道语义（拟条文，**审批前不落文件**）

- **→ Issue Registry**：候选是「有证据、可复现的缺陷/契约缺口，够不上 P 提案」时路由；登记动作遵循 `issue-policy.md`（P88）——`target` 不可编造，**自动登记 ≠ 修复授权**。本车道只做路由，不复制 P88 条文。
- **→ P Proposal**：候选是「需要立项评审的结构性变更」时路由；登记动作遵循 proposal-policy（入 `reports/PROPOSALS.md` 双索引）。本车道只做路由，不复制提案流程条文。
- **去重核对句**：dedupe 步骤明确「先核对 `reports/ISSUES.md` 与 `reports/PROPOSALS.md`，已有登记/提案的候选**关联现有记录**，不重复立案」。
- **状态区分条款**（拟）：路由或关联到既有记录 ≠ 已修复；被提案覆盖 ≠ 已实施。去向状态由各注册表自身语义（issue status×disposition、提案 Status）承载，Inbox 草稿在 triage 记录中不得写「已解决/已修复」类结论。
- Hard Rule「Inbox Is Not Knowledge」**不变**：新车道的目的地是登记注册表（可追踪的治理票据），不是把 drafts 内容直接引用进 tracked 资产。
- 语言纪律：`MEMORY_GUIDELINES.md` 为英文治理文件，新增行用英文（repo-lint Rule 4）。

### 3.2 明确不做

- 不新增草稿字段模板（九字段建议不采纳——现行草稿格式已够用，F3 三条草稿均为既有格式且信息完整）；
- 不复制 issue-policy / proposal-policy 条文进 MEMORY_GUIDELINES（只引用，单一权威）；
- 不新增门禁、不新增独立「分流规则」文档；
- 不执行三条草稿的 Triage（授权分离，见 §1.3）；
- 不改 Hard Rule、不改五条既有车道、不改 counts mandatory 指标（P71 5.9）；
- 不把「已登记」「已覆盖」「已修复」混为一谈（§3.1 状态区分条款）。

### 3.3 待裁定子决策

| # | 决策 | 建议 | 理由 |
|---|---|---|---|
| 1 | 两条新车道的措辞 | 路由表行名用「A defect or contract gap, not an experience」「A structural change needing review」，目的地列写 `reports/ISSUES.md`（per `issue-policy.md`）/ `reports/PROPOSALS.md`（per proposal-policy） | 行名与既有五车道句式一致；目的地写具体路径可执行性最强 |
| 2 | 去重核对的时机 | 保持「verify source → dedupe（核对两注册表）→ route」现有顺序，只补核对对象，不调整步骤结构 | 最小变更；调整顺序无实证收益 |
| 3 | 第三条草稿（2026-10-14 cross-branch-merge-impact-verify）是否纳入获批后同批 triage | 纳入（同批执行、逐条独立判断去向，不预判） | 用户裁定只点名两条 2026-10-15 草稿，但第三条同为悬置实证；获批后同批处理成本最低 |
| 4 | 规模红线 | ≤15 行为目标不设硬上限，但实施批 diff 逐行核对、超出须在实施记录说明 | 与用户裁定原文一致（「目标而非硬性指标」） |

## 4. Proposed Changes（V1，**审批前不动**）

| # | 文件 | 变更 | 规模 |
|---|---|---|---|
| 1 | `governance/memory/MEMORY_GUIDELINES.md` | §Triage 路由表 +2 行（裁定 ① 措辞）；dedupe 步骤 +1 句（核对 `reports/ISSUES.md` 与 `reports/PROPOSALS.md`、关联现有记录不重复立案）+ 状态区分一句（§3.1） | ≤15 行（目标） |
| 2 | `reports/PROPOSALS.md` + `reports/README.md` | 本案索引登记（本批已完成） | 各 +1 行 |

## 5. 验证与风险

### 5.1 成功标准（用户裁定四条 + 分解）

| # | 标准 | 验证方式 |
|---|---|---|
| a | 路由表能明确表达五类既有目的地及新增两类治理目的地 | 获批实施后逐行核对路由表 = 7 车道 |
| b | 去重步骤明确核对 `ISSUES.md` 和 `PROPOSALS.md` | 条文 grep 两路径命中 |
| c | 不新增草稿字段模板、不复制现有政策、不新增门禁 | 实施 diff 逐文件核对（只动 MEMORY_GUIDELINES.md）+ check.py 无新增项 |
| d | 不把「已登记」「已覆盖」「已修复」混为一谈 | 状态区分条款入文；triage 执行批记录用语核对 |
| e | 契约自洽 | 与 issue-policy / proposal-policy / P71 Hard Rule 交叉核对无条款冲突（引用不复制） |
| f | 门禁 | check.py PASS；proposal-audit（exit 1 = leftover 常态）；refresh-index=0 |

### 5.2 风险

| # | 风险 | 缓解 |
|---|---|---|
| R1 | 新车道被当作绕过 Hard Rule 的入口（drafts 内容借「登记」直接进 tracked 资产） | 车道目的地是注册表票据（结构化登记），不是原文引用；Hard Rule 原文不动 |
| R2 | 与 P88「自动登记 ≠ 修复授权」语义摩擦 | 车道条文显式声明「登记动作遵循 issue-policy」，不另立授权语义 |
| R3 | 去重核对加重新增 triage 负担 | 只核对两份顶层索引文件，无候选重合时零成本 |
| R4 | 草稿 triage 被误认为随本案获批自动执行 | §1.3 授权分离条款显式入 Review Log；triage 另行获批 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **立案通过**（§1.3 七项裁定：Proposed 仅立案不实施不推送 / 修改范围限 MEMORY_GUIDELINES 路由表及去重说明 / 两条新车道 / 先核对正式注册表再去重 / ≤15 行为目标 / 两条草稿处理边界 / 立案与 triage 执行为两个授权动作） | 2026-10-15 |
| 待裁定 | §3.3 四项子决策（核心 = ① 新车道措辞） | — |
