# Change Proposal: P84 — 归档 `aic propose` + `verify` 契约维度显式降级

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural（归档命令+技能 · runtime 行为变更） |
| Author | AI Maintainer |
| Created | 2026-10-13 |
| Reference | 用户 2026-10-13 报障后讨论结论（「aic propose 是早期设计，考虑归档」+ 裁定采纳方案 A）；**2026-10-13 收敛**：lite/full 分级与 schema 驱动迁移经实测证伪后移除（见 §0）；`cli/commands/aic-propose.md`；`skills/propose-openspec/SKILL.md`；`templates/runtime/runtime-verify.md` Phase 3；`outputs/comparison/20260917-ai-system-vs-sen-backend-spec.md` §1 |
| Process | OPERATIONS §12 Change Management |

---

## 0. 收敛记录（2026-10-13，实施前复核）

原稿曾包含两项，**实测后移除**：

**① lite/full 分级 —— 移除。** 依据来自上游实测：`openspec-cn` 的 `spec-driven` schema
**只定义 4 个产物**（`applyRequires: ["tasks"]`；artifacts = proposal / design / specs / tasks）。
与主链 `spec` 的七项对照，**Contracts 与 Scenarios 不在 schema 内** —— 是我们自加的
（`contracts/migration.contracts.md`、`scenarios.md`）。若改由 schema 驱动生成，
会**直接丢掉契约** —— 那不是「迁移能力」是以能力换整洁。契约是本系统定位本体，不作此交易。
（用户裁定：**不考虑升档**。）

**② schema 驱动产物生成 —— 移除，转出为 P85。** 依赖 `instructions` / `status`，
而两者**均要求变更名以字母开头**（实测），当前活跃项目 `202610-public-security-storage-…` 正在违反
→ 迁移被阻断。该阻断的根因是缺少工具抽象层与约束执行载体，已单独立 **P85**；
本提案不再包含迁移，等 P85 落地后按 P85 的 `capabilities` 声明重新评估。

**本提案收敛为两项**：§5.1 归档 `aic propose` 与 `propose-openspec` · §5.4 `verify` 契约维度显式降级。
两项**互相独立**：归档与否，`verify` 降级都应实施（§1.2 的断裂不依赖归档）。

## 0.1 范围收窄记录（2026-10-25，用户裁定）

**撤回**：§5.1「归档 `aic propose` 与 `propose-openspec`」部分 —— **与已批 P105-A1 冲突实证**：P105（2026-10-25 Approved-with-conditions）的 A1 简报契约落点包含 `cli/commands/aic-propose.md`；两案在同一落点并行将互相抵消（P84 实施归档 → P105 该落点失效）。P105 评审在先，本部分前提被取代，撤回。

**保留**：§5.4「`verify` 契约维度显式降级」部分 —— 独立成立（上节明示两项互相独立），维持 Proposed 待独立评估。

**授权护栏**：P105 获实施授权并实施前，**P84 保留部分不得实施**；保留部分后续实施仍需单独授权。撤回/保留/冲突证据全文以本节 + Review Log 2026-10-25 行为准（审计轨迹双载体，不依赖索引摘要）。

---

## 1. Problem

### 1.1 `aic propose` 跳过的是 spec 层，不是「重的部分」

`cli/commands/aic-propose.md` 声明产出三项：`proposal.md` / `design.md` / `tasks/cards/`。
主链 `spec` 工作流的 Outputs 是七项：

| 主链 `spec` 产出 | `aic propose` |
|---|---|
| Proposal | `proposal.md` ✓ |
| Design | `design.md` ✓ |
| **Specification**（增量规格） | — ❌ |
| **Contracts**（服务间契约） | — ❌ |
| **Scenarios** | — ❌ |
| **Global Plan**（任务依赖编排） | — ❌ |
| Task Cards | `tasks/cards/` ✓（无 blocking 边 / 垂直切片） |

命令自述用途为「small, low-risk changes」，但**判定依据是主观的**（「小而低风险」无成文判据）。

### 1.2 断裂点在下游：verify 无条件要求契约

`templates/runtime/runtime-verify.md:129` 的 Phase 3「Contract Verification」**没有任何「契约不存在则跳过」的分支**，
且 `# Outputs` 把 `contract-verification.md` 列为必出产物。

因此任何经捷径产生的变更集，走完 `develop → review → verify` 后，AI 面对不存在的契约只有三条路：
自行编造（违反反捏造纪律）／ 报「无契约可验」（但产物必出）／ 静默跳过（漏验维度）。

**这是路径上的真实断裂，且与 `aic propose` 是否归档无关** —— 任何绕过 `spec` 的路径都会触发。

### 1.3 使用证据

- `logs/` 全历史 **0 条** propose 运行记录（2026-09-24 事故后数据，为下界）
- 该命令已在 `config/menu.yaml → hidden_commands`（与 `explore` / `external-review` 同列）
- 归档牵连 **5 处活引用**：`skills/explore/SKILL.md`（:52、:145）、
  `cli/commands/aic-explore.md`（:7、:29）、`cli/commands/aic-trace.md`（:54）、
  `OPERATIONS.md`（:53）、`skills/README.md`（:50）

---

## 2. Root-Cause

**根因一（时代错位）**：`aic propose` 建立在「规格层可选」的早期假设上。
契约驱动成为主链定位（ADR-0001 集成 OpenSpec）后，契约与场景成为 `verify` 四维验证的两个维度，
捷径的前提消失，而命令与 skill 未随之演进。

**根因二（上游机制未采纳）**：OpenSpec 本身提供 lite/full 分级（见 §3.1），
我们集成它时**只用了变更集结构，未采用其「渐进严谨度」概念** ——
`grep -i "lite spec|progressive rigor"` 在 `config/ workflows/ skills/` 零命中。
于是自造了一个语义不同的捷径（跳过 spec 层 ≠ lite spec）。

**根因三（缺降级态）**：`verify` 的四个验证维度没有「不适用」这一态。
缺失维度的正确表示是 `N/A + 依据`，而非失败或静默跳过 ——
这与我们 P83 引入的三态判定（PASS/FAIL/MANUAL）是同一类问题的两种表现。

---

## 3.1 外部成熟实践（proposal-policy §1.2）

### 采纳

| 外部做法 | 出处 | 对本提案的意义 |
|---|---|---|
| **Keep It Lightweight: Progressive Rigor** —— 「用能让变更可验证的**最轻**档位」；**Lite spec（默认）**：行为优先需求 + 明确范围与非目标 + 少量具体验收检查；**Full spec（高风险）**：跨团队/跨仓、API/契约变更、迁移、安全隐私、歧义将导致昂贵返工 | `Fission-AI/OpenSpec` `docs/concepts.md`（**我们 ADR-0001 已集成的上游**） | **本提案的骨架**。lite/full 两档、判定按**风险维度**而非规模、lite 仍保留 requirements —— 全部来自上游，我们只做采纳 |
| 规范成文要求：「keep specs lightweight by default and **scale rigor only when risk or coordination complexity demands it**」 | `Fission-AI/OpenSpec` `openspec/specs/openspec-conventions/spec.md` | 把上条从惯例升为 **SHALL**，是 R3「lite 蔓延」的防线依据 |
| **逃逸口**：变更范围 > 5 文件或 > 1 天 → 提示升级到完整生命周期 | GAIA `/gaia-quick-spec`（gaiastudio-ai） | §5.2 的**可检查兜底阈值** —— 把「小而低风险」的主观判断换成可执行数 |
| **单向 promote**：`--light` 变更长大了用 `--promote` 升为全量；**保留 tasks.md 与 HARD-GATE 审批门，只拆分 requirements/design 文档，不另起流程** | willbots Orchestrator「Lightweight Spec Track」 | §5.3 的直接依据。关键设计：**只拆文档、保留审批**，避免升档等于重做 |
| 轻量档并非第二套方法论，而是**同一流程的 MODE**（原文：「a leaner MODE of the same spec workflow — not a competing methodology」） | 同上 | 支持 §5.2 把分档落在 `spec`（同一工作流）而非新增工作流 |
| 小任务不该付全流程成本：实测给一个按钮生成 **30 个文件 / <20 行实际代码**；社区已有 BMad Quick Spec Flow 先例 | `github/spec-kit` issue #1174（已完成） | 为 lite 档的存在必要性提供外部量化依据 —— 说明小需求确实会被全流程淹没 |

### 不采纳

| 不采纳 | 理由（结合本系统实际） |
|---|---|
| 自动复杂度路由（LLM 分类器自动决定 lite/full） | spec-kit issue 中的提议。**判错代价不对称**：误判 full 只是多写文档，误判 lite 会产生无契约变更集直达 verify —— 与 §1.2 同类的虚假安全感。**保留显式选择 + 用户确认**，不做自动路由 |
| 把 lite 做成独立工作流 / 独立命令 | willbots 明确是「MODE of the same workflow」。我们已有 16 个工作流，再加一个会加剧菜单负担，且重演 `aic propose` 的老问题 |
| 引入 OpenSpec `schema` 能力承载分档 | 本机 `openspec-cn schema` 自标 **[实验性]**。依赖实验能力会让分档随上游变动而漂移；先用文档层判据（§5.2），待 schema 稳定再考虑 |
| 采纳 spec-kit / GAIA 的具体产物格式（单文件 spec、5 段式） | 我们已有 OpenSpec 变更集结构与 `tasks-template.md`。换格式等于迁移全量产物，收益不匹配 |

### 映射

- §5.1 归档落在 **CLI 命令 + Skills 层**；§5.2 分档落在 **Workflow（`spec`）+ Runtime（`runtime-spec`）**；
  §5.4 降级落在 **Runtime（`runtime-verify`）**；§5.5 门禁落在 **`tools/checks/`**。
- **不新增 Runtime Phase**（分档是同一工作流内的档位，不是新阶段）；
  **不新增 Workflow**（16 个保持不变）。
- 复用既有：`openspec-cn new change` 建变更集 · `tasks-template.md` 卡结构 ·
  P83 的三态判定（PASS/FAIL/MANUAL）—— §5.4 的 N/A 与之同构。
- 受既有约束：`RFC-0003` workflow 100 行门禁（`spec.md` 当前 101 行，升档判据的表述须计入行数预算）。

---

## 3. Options

| 选项 | 内容 | 成本 | 评价 |
|---|---|---|---|
| **A（推荐）** | 归档 `aic propose` + `propose-openspec`；改用 OpenSpec 原生 lite/full 分级落在 `spec`；lite 单向 promote 为 full；`verify` 契约维度对 lite 判 N/A + 依据 | 中（归档 2 资产 + 清 5 引用 + spec 分档 + verify 分支 + 门禁） | 修根因，且不与上游概念平行造轮子 |
| B | 仅归档 `aic propose`，小变更一律走完整主链 | 低 | 断裂点（§1.2）未修；小需求跑 7 段，与上游 progressive rigor 理念相悖 |
| C | 仅修 `verify` 降级，保留 `aic propose` | 低 | 断裂被掩盖而非解决；捷径与契约驱动定位方向相反 |
| D | 把 `aic propose` 升级为完整 spec（补 contracts/scenarios） | 高 | 在 skill 里复制 `spec` 职责 → 两套规格流程，违反单一来源 |

---

## 4. Recommendation

**采纳 A。否决 B（断裂未修）、C（掩盖而非解决）、D（复制 spec 职责）。**

1. **B 的缺陷是它没解决 §1.2**。断裂点在 `verify`，与是否归档无关。
2. **C 掩盖而非解决**：契约缺失被标为「已知」后，捷径会继续产生无契约变更集，
   与「契约驱动」这一定位方向相反。
3. **D 制造第二套规格流程**：`spec` 是规格与契约的唯一出处，
   在 skill 里复制一份等于让两条路径各自演化（这正是本 run 在
   `path-audit` / P38 上反复遇到的「文档与实现双源」问题）。
4. **A 与上游同构**：OpenSpec 已定义 lite/full，本提案是**采纳**而非发明，
   未来上游演进时我们不会产生平行概念。

---

## 5. Proposed Changes

### 5.1 归档 `aic propose` 与 `propose-openspec`

- `cli/commands/aic-propose.md` → `archived/commands/`
- `skills/propose-openspec/` → `archived/skills/propose-openspec/`
- 清理 5 处活引用（§1.3），逐处按语义改写：
  - `skills/explore/SKILL.md` + `cli/commands/aic-explore.md` 的出口改为 **主链 `prepare`**
  - `cli/commands/aic-trace.md` 的流程引用改为 `openspec-cn new change`（不绑定具体入口）
  - `OPERATIONS.md:53` 改为「spec 阶段通过 `openspec-cn new change` 建变更集」
  - `skills/README.md` 移除登记
- 归档记录进 `reports/`，说明归档理由与替代路径（**不静默删除**）

### 5.2 `verify` 契约维度显式降级（本提案**独立成立**，不依赖归档）

- 变更集标记为 lite 且无契约 → Phase 3 产出 `contract-verification.md`，
  内容判 **N/A + 依据（为何不适用 + 升档条件）**，**不得**编造、不得静默跳过
- full 变更集无契约 → **仍判失败**（现状不变，不放宽）
- 三态与 P83 一致：PASS / FAIL / **N/A**

### 5.3 非目标

- 不删除 `openspec-cn` 的 `schema` 能力（实验性；分档方案已移除，见 §0）
- 不改 `develop` / `review` / `release` 行为
- 不为 lite 变更降低「不得编造」「验证必须实跑」等既有纪律

---

## 6. Validation Plan

| # | 项 | 判据 |
|---|---|---|
| V1 | 归档完整性 | `grep -rln "propose-openspec\|aic-propose"` 在活跃资产中零命中（reports/rfc 等历史记录豁免） |
| V2 | explore/trace 出口可用 | 归档后实测 explore → 「开始实施」路径可达主链 `prepare` |
| V3 | verify 降级生效 | 造一个**无契约**变更集 → verify 产出 `contract-verification.md` 判 **N/A + 依据** 且整体 PASS |
| V4 | full 不被误放行 | 「有 Prepare 完成标记但无契约」的变更集 → **仍判失败**（降级只对显式标记生效） |
| V5 | 不编造 | N/A 报告必须含「为何不适用 + 何时需要补契约」，缺一即失败 |
| **V6** | **补偿措施（因 Q2 裁定为「维持现状」而增设）** | N/A 报告的「为何不适用」**不得为空、不得为「不知道 / 无」等无信息内容**；此类应判 **FAIL** 而非 N/A —— 用可观测性补偿「无契约」与「忘了写契约」的不可区分（R8） |

---

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | **归档后小需求体验变差** | §5.2 的 lite 档保住；逃逸口是双向的（full 可显式声明不需要契约的场景吗？**待裁定**） |
| R2 | 判据依赖人判断 | 借 GAIA 的可检查阈值（>5 文件 / >1 天）兜底；§5.5 反向漂移检测 |
| R3 | lite 蔓延成默认、规避契约 | full 判据写成 SHALL；V4 Failure-Proof 必测 |
| R4 | `verify` 降级被当成放行后门 | N/A 必须附依据与升档条件；full 仍失败；不可覆写 |
| R5 | 归档牵连面遗漏 | V1 机械校验 + `workflow-command-audit`/`check.py` 复跑 |
| **R8** | **「无契约」与「忘了写契约」不可区分** —— 用户裁定**维持现状**（不引入 `- **Contract**: skipped (<reason>)` 显式标记），故歧义保留。注意 `spec` 对 Prepare **有**同等标记，说明这不是机制不存在，而是本次选择不采用 | 补偿见 **V6**：N/A 必须写明理由，理由无信息即判 FAIL。**该风险为已知残留，不因补偿而消除** —— 若实测出现「忘写契约被判 N/A 通过」，应重开本项 |
| **R9** | N/A 理由可能变成模板化应付（「本次无需跨服务契约」） | V6 的「无信息即 FAIL」只挡空理由，挡不了套话。**留待实测**：若出现套话通过，追加要求理由须引用变更集的**具体事实**（如「本次仅单服务内部改动，见 proposal.md 范围」） |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-10-13 |
| User (AI Maintainer operator) | **范围收窄**：「归档 aic propose」部分撤回（与已批 P105-A1 冲突实证——P105 简报落点含 aic-propose，前提被取代，证据见 §0.1）；「verify 契约维度显式降级」部分保留，维持 Proposed 待独立评估。护栏：P105 获实施授权前保留部分不得实施，后续实施另需单独授权 | 2026-10-25 |

**待裁定项**：

1. 归档动作是否需要先在 `reports/` 出具一份归档说明供业务方知会
2. V3 的 N/A 判定是否需要在 `tasks/cards/` 或变更集里有一个**显式标记**（如 `- **Contract**: skipped (<reason>)`），
   以免「无契约」与「忘了写契约」无法区分 —— 与 `spec` 现有 `- **Prepare**: skipped (<reason>)` 机制同构