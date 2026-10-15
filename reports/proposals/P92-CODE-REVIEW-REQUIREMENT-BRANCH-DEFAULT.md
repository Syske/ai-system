# Change Proposal: P92 — code-review 目标分支默认取需求分支（选项目场景；收口 P66 的 dev_branch 推断遗留）

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural (code-review 目标分支解析契约：runtime Phase 1 + workflow 正文；change-impact 同源缺口列为待裁定子决策) |
| Author | AI Maintainer |
| Created | 2026-10-15 |
| Reference | 用户反馈 2026-10-15：「当前code review，针对选择项目的情况，应该默认取需求分支，而不是master」（随附当天任务卡；同日两次运行输入均为「只给 Projects、无 Target Theme」）；P66 实施记录 #3 既有承诺「留空由运行时按 `dev_branch`/主题推断」（`reports/proposals/P66-CR-CHANGE-IMPACT-DERIVE.md:137`） |
| Process | OPERATIONS §12 Change Management |

## 1. Problem

### 1.1 现状事实（2026-10-15 实测行号）

| # | 事实 | 证据 |
|---|---|---|
| F1 | code-review 目标分支解析链在**无主题**时无任何默认：来源列 = `Target Theme fuzzy match → Branch Mapping override → ask user`，默认列 = `ask user` | `templates/runtime/runtime-code-review.md:81` |
| F2 | 主题链规则整体只覆盖「有主题」情形（"When a Target Theme is given"）；无匹配 → ASK；从未定义「无主题（仅选了项目）」的默认 | `templates/runtime/runtime-code-review.md:84-103`（:100-101 为 no-match → ASK） |
| F3 | P66（已实施）已把分支追问从前端移除，并**书面承诺由运行时推断**：容器派生时 `Branch Mapping` 不设值，理由文本「显式覆盖项：留空即由项目信息/主题推断分支」 | `cli/services/wizard/fields.py:199-200,245-248`；P66 实施记录 #3（`reports/proposals/P66-CR-CHANGE-IMPACT-DERIVE.md:137`） |
| F4 | 对照 F1/F3：P66 承诺的「主题」半边已实现，「**项目信息（dev_branch）**」半边从未在 runtime 落地 → 责任空洞（前端不问、运行时不会推、用户补位） | F1 ∧ F3 |
| F5 | 权威需求分支记录已存在且每服务一条：`workspace.yaml → repository.available[].dev_branch`（如 `cc20260910_ipd_qa-housekeeping-optimization_qa-manage`）；读取逻辑已实现 | 容器 `workspace.yaml`；`cli/services/providers.py:264-289` |
| F6 | 摩擦实证（2026-10-15 两次运行，输入均只给 Projects、无 Target Theme），**两种补位形态**：① **用户补位**——102016 轮分支解析发现两项目同主题分支，经用户显式选择收敛；② **agent 契约外补位**——102355 轮 runtime 应 ASK（F1 / `:100-101`）而未问，agent 自行按容器 `dev_branch` 采纳（两服务各单候选），且该即兴推断未记为 L1 偏差（事后补登）——F4 责任空洞的最干净实证：行为已在发生，只是不在契约里 | ① `logs/code-review-20261015-102016.md` L1-①（原文逐字）；② `logs/code-review-20261015-102355.md:226-229`（外部巡检补登，含漏记更正） |
| F7 | 同族缺口（change-impact）：`Target Branch` 默认 = `Base Branch`（=master）——未覆盖时**直接取 master**，且无主题链；同属 P66 承诺（文本同时覆盖两工作流）未落地 | `templates/runtime/runtime-change-impact.md:82,88`；`workflows/change-impact.md:60-65`（输入无 Target Theme） |

### 1.2 需求（用户原话，2026-10-15）

> 「当前code review，针对选择项目的情况，应该默认取需求分支，而不是master」

语境：随附任务卡 `Projects: housekeeping-service-api, qa_manage`、无 `Target Theme`、无 `Branch Mapping` —— 正属 F1（无主题）情形；「需求分支」即容器 `dev_branch`（F5）。

## 2. Root-Cause

1. **职责迁移只完成了一半**：P66 把「分支推断」从前端移到运行时（前端不再问），但契约只写进了前端注释与实施记录；runtime 模板没有同步修订同一条契约 → 单边契约：前端履行（不问）、运行时未履行（不推）。
2. **语义被主题链遮蔽**：主题链把 `dev_branch` 列为**模糊匹配候选来源之一**（`runtime-code-review.md:87,94`），掩盖了「`dev_branch` 本身就是无主题时的**直接答案**」这一层。
3. **稳定的契约外补位成本**：凡「只选项目」的 code-review 运行，分支信息要么由用户补（F6-①），要么由 agent 在契约外即兴采纳且不入偏差记录（F6-②）——后者证明该行为该入契约，而不是靠每次即兴（F6，2026-10-15 两次实证）。

## 3.1 外部成熟实践

### 采纳

| 外部做法 | 出处 | 对本提案的意义 |
|---|---|---|
| 评审对象 = **变更分支**（GitHub head / GitLab source）；基线（base/target）只是对照与合入目标 | GitHub Docs《Creating a pull request》：「choose the topic branch where you made your changes」；GitHub Docs《About pull requests》（head branch）；GitLab Docs《Merge requests》（source→target 模型，例「merge `feature-beta` into `feature-alpha`」） | 「默认取 master」在主流评审系统中**不存在**——评审永远是「变更分支 vs 基线」。本提案中 `Target Branch` 语义 = 承载本次需求的变更分支；`Base Branch`（master）是其对照基线，两者不可互换 |
| 发起评审时选择的起点就是**改动所在分支**（而非默认分支） | 同上（GitHub：从已推送的 topic branch 发起；GitLab：New MR 先选 source = 改动所在分支） | 本系统的对应物 = 容器元数据 `dev_branch`（每服务一条，权威记录）→ 无主题时可直接采纳为默认，无需再问 |

### 不采纳

| 不采纳 | 理由 |
|---|---|
| 每次评审强制 head/base 双下拉显式选择（GitHub/GitLab 新建评审 UI 形态） | 本系统容器元数据已持「每服务参与分支」权威记录；重复索取正是 P66（用户 2026-09-21）已裁定要消除的摩擦 |
| 以「工作区当前检出分支」推断 head（本地 CLI 发起工具的常见形态） | 本仓为多项目容器 + worktrees 并存：检出状态可能陈旧或多点；权威源 = 容器记录，非 cwd 检出 |
| 完整 patchset/多版本修订模型（Gerrit） | 超出本议题（P73 已裁定不做 findings 对账、不建多版本模型）；本提案只补默认解析，不扩张评审模型 |

### 映射

落在 `templates/runtime/runtime-code-review.md` Phase 1（表行 + 新增「Target Branch without a theme (rules)」小节）与 `workflows/code-review.md:76-80`（一句同步）；**复用**既有 `workspace.yaml → dev_branch` 读取路径（runtime 主题链 `:87,:94` 已引用同源；`providers.branch_candidates` `:264-289` 已实现同读取）。不新增字段、不改 wizard、不动 Base Branch 语义。受既有约束：workflow 正文 ≤100 行（当前 **97**，本提案 +1～+2）；runtime 无硬限（P75 拟治理中，本提案新增 ≤10 行）。

## 3. Options

### 3.1 Option A — 维持现状（无主题 → ASK）

否：F6 实证摩擦为常态；P66 承诺未履行（F4）。

### 3.2 Option B — runtime 补齐默认链（**推荐**）

`Branch Mapping` 覆盖 → 有主题走主题链（不变）→ **无主题读容器 `dev_branch`**：

- 服务在全部容器内的 `dev_branch` 去重后**唯一** → 直接采纳（记录来源）；
- **多候选**（不同容器记录了不同 dev_branch）→ 呈现候选供选择；
- **零候选**（无容器映射的裸 projects/ 克隆）→ 回退追问（never guess）。

优点：只在**权威记录无歧义**时采默认（非模糊猜测）；零新字段、零 wizard 改动；与前链优先级天然衔接。

### 3.3 Option C — 前端（wizard）在容器派生时直接填 `Branch Mapping`

否：与 P66 语义冲突（`Branch Mapping` = 显式覆盖项，**留空是设计**；默认填充等于把「覆盖」变「默认」），且多服务需前端拼接逐服务映射，引入字符串拼装与陈旧风险。

### 3.4 Option D — 默认取检出分支/本地 cc 分支

否：非权威源；检出可陈旧、本地分支多义（无法判定"需求分支"）——违背 never guess。

## 4. Recommendation

采用 **Option B**。预期效果：2026-10-15 式输入（Projects=2、无主题）重放时，分支解析**零人工**（各服务 dev_branch 唯一）；提问面收敛为「多候选/零候选」两类真实歧义。

### 4.1 待裁定子决策（每条附建议）

| # | 决策 | 建议 | 理由 |
|---|---|---|---|
| 1 | change-impact 是否同批修正 | **同批** | 同一 P66 债务（承诺文本覆盖两工作流）；规则语义同构（F7）；change-impact 正文余量 20 行（80/100）。若拆批则列为独立下一批 |
| 2 | 多候选呈现形态 | **呈现候选供选择**（与主题链「0 或多 → 呈现」一致） | 不静默、不猜测；用语与主题链统一 |
| 3 | 零候选回退 | **ASK user**（never guess） | 与既有 never guess 原则一致 |
| 4 | 报告记录分支来源 | **采纳**：报告头加 `source`（`dev_branch` / `branch-mapping` / `theme` / `user`）；采纳 `dev_branch` 时同行记与 `origin/<branch>`、与 base 的 ahead/behind（见 R1） | 支撑事后审计「默认是否误取」+ 陈旧性留痕（存在性校验挡不住「存在但陈旧」）；Phase 6 报告清单一行改动 |

## 5. Proposed Changes

| # | 文件 | 变更 |
|---|---|---|
| 1 | `templates/runtime/runtime-code-review.md` | ① :81 表行来源/默认列更新；② 主题规则小节后新增「Target Branch without a theme (rules)」（拟条文见 5.2） |
| 2 | `workflows/code-review.md` | :76-80「Target Branch Resolution」段同步（97 → 98/99 行；实现时以门禁实测为准） |
| 3 | （子决策 1 = 同批时）`templates/runtime/runtime-change-impact.md` + `workflows/change-impact.md` | 同构修正：无 `Branch Mapping` 时默认 = 需求分支（`dev_branch`）；表行与规则行同步；变化前后对照在实施记录中列明 |

### 5.1 明确不做

- 不改 `cli/services/wizard/fields.py`（P66 前端已收敛；`Branch Mapping` 保持显式覆盖项语义）；
- 不新增任何输入字段；
- 不改 `Base Branch` 默认 master（基线语义正确）；
- 不做「检出分支推断」与 patchset 模型（§3.1 不采纳）；
- 不为模板新建测试机制（runtime 为提示词模板，无既有单测机制；验证走 §6 场景重放 + 门禁）。
- 子决策 4 若被否决：报告不加来源标注，其余不变。

### 5.2 拟条文（runtime，英文正文）

```text
### Target Branch without a theme (rules)

When no Target Theme is given (e.g. a container-derived run that only declares
Projects), resolve each project's requirement branch from project information:

- The requirement branch is the `dev_branch` recorded for the project's service
  in any `workspaces/*/workspace.yaml → repository.available[]` mapping.
- A single distinct requirement branch across the containers declaring the
  service is adopted directly; record the resolution in the review context.
- Several distinct candidates → present them for user selection.
- No container records the service → ASK the user — never guess.
```

表行（`runtime-code-review.md:81`）：

```text
| Target Branch | Branch Mapping override → Target Theme fuzzy match → requirement branch via workspace container (`dev_branch`) → ask user | requirement branch when unambiguous; otherwise ask user |
```

### 5.3 拟条文（workflow，英文正文，:76-80）

```text
Per runtime Phase 1 (target resolution): `Branch Mapping` overrides; otherwise
`Target Theme` fuzzy-matches each repo's `dev_branch` + local git branches. With
no theme, the target defaults to the project's requirement branch
(`workspace.yaml dev_branch`) when unambiguous; 0/several candidates → ASK the
user, never guess.
```

（正文 97 → 99 行；若门禁实测超限，按 P76 先例压缩既有文字。）

## 6. Validation Plan

| # | 场景 | 期望 |
|---|---|---|
| a | 重放 2026-10-15 实输入（Projects=housekeeping-service-api, qa_manage；无 Target Theme） | 两服务各自 `dev_branch` 唯一 → 直接采纳；零人工；报告记录分支对（+来源，子决策 4 采纳时） |
| b | 多容器异分支（同服务两容器不同 `dev_branch`） | 呈现候选，不静默 |
| c | 零候选（无容器映射的裸 projects/ 克隆） | 追问（never guess） |
| d | 回归：提供 `Target Theme` | 主题链行为与现状逐字一致 |
| e | 回归：提供 `Branch Mapping` | 仍第一优先（override 语义不变） |
| f | （若同批）change-impact：`Branch Mapping` 缺省 | 默认 = 需求分支（当前 = base 的变化在实施记录中列明） |
| g | 门禁 | `tools/check.py` PASS（2 WARN 基线）；`tools/proposal-audit.py`（本提案登记一致）；workflow 正文 ≤100（实现时精确计数）；全量单测（wizard 零改动 → 零波及） |
| h | 语言/作者纪律 | runtime/workflow 拟条文为英文（repo-lint Rule 4）；本提案为中文（提案惯例） |

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | `dev_branch` 陈旧或与远端不符 | 保留既有存在性校验（`runtime-code-review.md:102-103`「Validate both target and base exist」；失败即报告并停该项目）；**存在性校验挡不住「存在但陈旧」** → 采纳 `dev_branch` 时把与 `origin/<branch>`、与 base 的 ahead/behind 一并记入报告头（与子决策 4 的 `source` 同行，零成本）——陈旧性留痕而非静默（2026-10-15 实为人工跑 rev-list 才确认 behind 0，属人工结论非契约产物） |
| R2 | 默认自动化降低显式确认 | 默认来源是**容器权威记录**（非模糊推断）；多义不猜；`Branch Mapping` 覆盖路径不变，仍可显式指定 |
| R3 | workflow 正文余量小（97/100） | 拟条文按 +1～+2 行控制；实现时以门禁实测；超限即压缩既有文字（P76 有 99→91 先例） |
| R4 | 与 P73（同文件在途提案）潜在合并摩擦 | 本提案 workflow 侧只动 :76-80 段，与 P73 的 frontmatter/Inputs 区不重叠 |
| R5 | （子决策 1 若同批）change-impact 行为变化面更大（其 target=base 为显式既有条文） | 同批时逐条列明变化前后对照，评审时显式确认 |

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| 外部会话（独立引用核验） | **更正采纳**：F6 第二条引用失准（102355 L1-① 实为「范围收窄」，原引措辞出自 102016 且那条本就正确）→ F6 重写为两种补位形态并**补入 F4 最强实证**（102355 无主题未问、自行采纳 dev_branch、漏记 L1 已补登 :226-229）；R1 缓解加重（采纳 dev_branch 时记 ahead/behind，陈旧性留痕）；Root-Cause #3 / §4.1-④ 同步 | 2026-10-15 |
| User (AI Maintainer operator) | **Pending** | 2026-10-15 |