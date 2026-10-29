# Change Proposal: P110 — develop 用户建议评估与实施控制纪律（跨工作流决策质量诊断后首点落地）

| Field | Value |
|---|---|
| Status | **Approved**（Formal Approval，2026-10-29——整体提案正式批准；实施授权 Not Granted；V4 观察 Not Started） |
| Type | Structural（runtime-develop 增节；压缩规则约 10-12 行设计目标；零新工具 / 零新文件类目 / 零硬门禁） |
| Author | AI Maintainer |
| Created | 2026-10-28 |
| Reference | 用户任务授权（2026-10-28「P110 立项与跨工作流决策质量诊断」；授权范围 = 立项起草，不含实施）；诊断扫描 `logs/`（2026-10-28，18 runtime 全量 + skills 层）；事件锚 = develop 运行中用户建议未评估直接修改、经提醒后评估并撤回（会话日志）；规范来源 = 用户提供的规则草案（本提案 §5 为其压缩落地形态） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

develop 运行中，用户提出技术建议后，AI **未经证据评估直接修改代码**；用户要求提供证据后才补评估，最终撤回修改并给出不采纳原因。事件暴露三层缺陷（跨工作流诊断分类）：

1. **共性规则缺口**：全量扫描 18 个 runtime 模板（约 5,200 行），「用户建议 → 证据评估 → 采纳/不采纳/暂缓结论」的显式纪律 **18/18 均缺失**——不是 develop 独有，但 develop 是用户建议转化为代码修改的最短路径（Phase 1 收输入 → Phase 3 implement，无评估关卡）。
2. **边界未细化**：P97 变更分诊的 `D-DECIDE`（"用户的方向或偏好决定 → 直接执行，不需要证据"）若被宽解为"用户说的技术方案也是方向决定"，恰好放行本事件——用户建议中的**技术效果主张**与**纯方向/偏好选择**的边界未显式化。
3. **单次执行偏差**：既有 Validation gate（宣称须证据）在本次执行中未触发——规则缺口使偏差无制度性防线，gate 只能事后兜底。

## 2. Root-Cause

输入处理纪律缺失（规则层）+ P97 边界未细化（分诊层）叠加：AI 面对用户建议时缺少一个"必须给出三态评估结论才能动手"的强制思考步骤；P97 的 D-DECIDE 措辞被宽解后反而为跳过评估提供了依据。

## 3.1 外部成熟实践

**无直接外部对应实践**（§1.2.3 说明）：本提案治理的是本仓自创 develop 工作流的**输入处理纪律**——外部工作流体系（GitHub flow / RFC 流程 / issue triage）将建议评估隐含在 PR review 或 triage 角色中，不存在"运行时单节纪律"的对应物。本仓内可复用的同源机制：

| 复用机制 | 出处 | 复用什么 |
|---|---|---|
| D-EFFECT 观测契约 | P97 变更分诊（2026-10-22 Implemented） | 用户建议中的技术效果主张 = D-EFFECT（需证据/观测契约），与 D-DECIDE 的边界由本提案显式化 |
| Validation gate | AI_OPERATING_RULES §Validation | 「实施完成后验证实际代码与评估结论一致」——本提案不重复，仅衔接 |
| 提案-评审-修订收敛模式 | P108/P109 五轮评审实践（2026-10-28） | 评估结论的证据形态（结论三态 + 理由 + 影响 + 验证方式）已在本会话实测有效 |

## 3. Options

| 选项 | 内容 | 判定 |
|---|---|---|
| **O1（推荐）** | develop 单点落地（Phase 1/2 区压缩规则节），跨工作流诊断留档为扩展候选 | 最小改造；事件发生地先行；范围与 2.3 授权一致 |
| O2 | 一次铺开全部 18 个 runtime | 范围爆炸（18 文件 × 翻译 × 预算复核）；违反最小改造；其余工作流的事件频率未观测 |
| O3 | 不落地，维持纪律自觉 | 共性缺口 18/18 实测在案；单次偏差已发生；自觉纪律已被证明不足 |

## 4. Recommendation

**O1**。证据链：① 共性缺口 18/18 全量实测；② 单次事件实证（会话日志）；③ 落点与授权范围精确一致（2.3）；④ 跨工作流扩展留档为后续候选，不扩大本提案。

## 5. Proposed Changes

`templates/runtime/runtime-develop.md` Phase 1 区末尾（Resolve Development Context 之后、Planning 之前）新增一节（英文，约 10-12 行，压缩版；完整规则语义以本节为准）：

```markdown
## User Suggestions — Evaluate Before Modifying

User suggestions involving technical-effect claims or implementation
judgments require evaluation before suggestion-driven modification. Pure
direction or preference choices follow D-DECIDE without an evidence
requirement. When a preference is accompanied by a technical-effect claim,
evaluate that claim under D-EFFECT. In-scope suggestions are never
pre-validated technical decisions.

- Before any in-scope modification (technical-effect claims or
  implementation judgments), produce an explicit
  three-state conclusion: **adopt / reject / defer**, each with evidence,
  rationale, impact, and how it will be verified. Keep the analysis
  proportional to risk and complexity.
- Boundary (P97 triage): pure direction or preference choices follow
  D-DECIDE (no evidence required); a suggestion claiming technical merit
  is a D-EFFECT claim from the user — it needs evidence or an observation
  contract, regardless of who proposed it.
- Insufficient evidence → run the cheapest verification first; unresolved
  key uncertainty → defer the affected change. Never implement on the
  suggestion's authority alone.
- On conflict with an approved contract, frozen rule, or the authorized
  scope: name the conflict explicitly and seek authorization — do not
  overwrite existing constraints.
- After adoption, update the affected plan and validation requirements
  before implementing (scope stays unchanged). After rejection, keep the
  original approach; if code was already modified, confirm the diff and
  rollback impact before restoring.
- Final validation compares the actual code against the evaluation
  conclusion, the approved plan, and the gates — planned verification is
  never reported as executed.
```

规则语义与用户规则草案一一对应（采纳/不采纳/暂缓三态结论；证据先行；D-DECIDE/D-EFFECT 边界；冲突显式化；实施后验证），**剔除复述部分**（规则 8 ≈ 既有 Validation gate；规则 4 后半 ≈ 既有停条件），并新增边界细化（P97 衔接句）。

## 6. Validation Plan

| # | 验收标准（可观察） |
|---|---|
| V1 | 骨架预算复测：develop 渲染提示词增量 = 0（正文被骨架化，Phase 标题保留——实测确认）；release/prepare < 9000 不受影响（test_services 全量） |
| V2 | 既有 develop Gate 测试全绿（test_develop_gate_integration 等）；repo-lint `new 0`；check.py 全量 PASS |
| V3 | 新节落点抽检：Phase 1 区末尾、英文、与 §Validation 无重复表述 |
| V4 | 观察契约（D-EFFECT 五字段 + 行为顺序指标，第二轮立项复审修订）：**窗口** = 实施授权日起 2 个维护周期（起止边界在实施授权时定义：授权日 → 第 2 个周期末的维护 run）。**分类完整性约束**：每个符合触发范围的事件归入且仅归入一类，N = P + V + U。**四指标**：N = 窗口内符合触发范围的用户建议事件总数；P = 有充分证据证明评估结论先于建议驱动修改的事件数；V = 有充分证据确认未经评估直接修改的事件数；U = 顺序无法确定或现有证据不足以归入 P/V 的事件数。**P 的证据强度分级**：强证据 = 可核验的修改前状态 + 评估完成后才发生的建议驱动变更（或可信操作事件记录能确定先后顺序）→ 计入 P；弱证据 = 仅有评估记录与最终提交时间 → 不计入 P，计入 U（**提交时间只能证明提交发生，不能单独证明代码修改发生在评估之后**——先修改、被要求评估、补写结论、再提交的序列同样满足「评估早于提交」）；无法判断 → 计入 U。现有记录能力：诊断日志/会话记录提供评估结论时间；diff/提交记录提供变更内容与提交时间；**当前工具链无法直接证明实际写入时间，观测局限如实保留（不为此新增工具）**。**判定**：V > 0 → 规则未阻止复发，返回评审；N ≥ 1 且 P = N 且 V = 0 且 U = 0 → 支持保留（如实声明样本量局限，观察不中断）；N = 0 → 未观察到符合范围事件，证据不足；U > 0 → 证据不足，继续观察或改进观测方式，不自动判定规则有效。Baseline = 1 次（本事件，属运行事件证据） |

## 7. Risks

| 风险 | 缓解 |
|---|---|
| 与既有 Validation/停条件被指重复 | 压缩版已剔除复述（§5 仅衔接句）；V3 抽检确认 |
| 英译损耗 | 术语保留英文（adopt/reject/defer、D-DECIDE/D-EFFECT）；规则语义以用户草案为准逐条对应 |
| 评估结论的执行靠 agent 自觉（无机器强制） | 与 P109 S4 同款边界：措辞级纪律 + V4 观察契约计量；机器化属后续提案 |
| 跨工作流扩展被遗忘 | 诊断留档（本提案 §1 分类 + logs 扫描记录）为扩展候选清单；候选 = prepare/spec/bugfix（消费用户建议的次高频路径） |

## 8. 跨工作流诊断（任务一.2/一.3 交付，只读；不扩大本提案范围）

| 分类 | 发现 |
|---|---|
| **共性规则缺口** | 18/18 runtime 模板均无「用户建议 → 证据评估 → 三态结论」纪律（全量实测）；用户建议 → 修改的主要路径：develop（事件地）、prepare（Phase 1 需求收集）、spec（Phase 1 需求发现）、bugfix（Phase 1 报障分析）；skills 层 openspec-explore / spec-updater / task-splitter 处理用户输入同样无纪律 |
| **工作流特有缺陷** | develop：输入 → implement 路径最短（Phase 1 → Phase 3，无评估关卡）——事件发生地，故 O1 首点落地 |
| **单次执行偏差** | 本事件（用户建议 → 未评估直接修改 → 提醒后评估 → 撤回）：既有 Validation gate 与停条件在当次未触发——属于执行偏差而非 gate 缺陷；规则落地后由 V4 观察契约计量复发 |

**扩展候选（不在 P110 范围，留档待后续提案）**：prepare / spec / bugfix 三个次高频路径的同类节；skills 层三技能的输入纪律。触发条件：任一路径再现同类事件，或 V4 观察显示 develop 单点不足以覆盖。

**证据口径（三类互不替代，第一轮立项评审修订）**：

| 证据类别 | 对应内容 |
| ------ | ----------------------------- |
| 静态规则证据 | 18/18 runtime 模板缺少显式三态评估纪律（§1） |
| 运行事件证据 | 本次 develop 建议未经评估直接修改，随后评估并撤回（§1） |
| 后续观察证据 | V4 用于验证新纪律是否按正确顺序执行（上表） |

静态扫描不能单独证明其他流程在运行中一定会犯同样的错误——扩展候选的优先级以运行事件证据为准。

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved（Formal Approval）**（整体提案正式批准。评审依据 = 当前会话已审阅的完整提案文本；评审边界 = 本次结论不代表独立仓库复核；实施授权 = **Not Granted**；V4 观察 = **Not Started**——两次维护周期窗口边界待实施授权后定义） | 2026-10-29 |
| User (AI Maintainer operator) | **Approved（V4 定向复审）**（仅针对 V4 两项必修问题及其判定逻辑：① 强证据/弱证据/无法判断三级分级消除「评估早于提交 ≠ 评估早于修改」漏洞——弱证据计入 U；② N = P + V + U 分类完整性 + 保留条件 N ≥ 1 且 P = N 且 V = 0 且 U = 0，P 成为必要条件；判定规则四分支逻辑完整，未将「无违规记录」误当「证明无违规」；对工具链无法证明实际写入时间的限制采用诚实不确定性分类而非新增工具，符合轻量化边界。**非整体批准**——复审依据 f4edeff 修订摘要，提案全文与提交未独立核验） | 2026-10-28 |
| User (AI Maintainer operator) | **Pending**（Formal Approval——V4 已定向复审通过，整体提案待正式批准评审；实施授权未授予；runtime-develop.md 不得修改；跨工作流候选仍是后续诊断对象，不自动纳入本提案） | 2026-10-28 |
| User (AI Maintainer operator) | **Changes Required（第二轮立项复审）**（针对性复审，仅 V4：① P 证据定义修正——提交时间不能单独证明修改发生在评估之后，证据强度分强/弱/无法判断三级，弱证据计入 U；② 分类完整性约束 N = P + V + U（每事件归入且仅归入一类），支持保留条件收紧为 N ≥ 1 且 P = N 且 V = 0 且 U = 0。保留 2 个维护周期窗口；不新增工具；P110 实施范围不变；仅修订 V4 与 Review Log，runtime-develop.md 未触碰；修订后仅需复审 V4） | 2026-10-28 |
| User (AI Maintainer operator) | **Changes Required（第一轮立项评审）**（有条件通过，4 项批准条件：① 明确三态评估触发范围，避免误伤纯偏好选择——偏好附带技术效果主张 → 该主张走 D-EFFECT；② V4 改为可观察的行为顺序指标 N/P/V/U，零违规记录 ≠ 证明无违规；③ 定义观察窗口边界及样本不足处理；④ §8 区分静态规则证据 / 运行事件证据 / 后续观察证据三类口径。修订仅限提案文本、不触碰 runtime-develop.md；修订版附逐条响应后针对性复审，无需重新全量诊断） | 2026-10-28 |
| User (AI Maintainer operator) | **Pending**（修订后再审；正式批准待条件完成；runtime 文件修改未授权） | 2026-10-28 |

---

## Implementation Record (待实施授权后追加)

未开始。立项获批 ≠ 实施授权；实施须在 Review Log Approved 后单独授予（四段纪律同 P105-P109）。

**Implementation Authorization: Not Granted**（截至 2026-10-28）。若后续正式批准并授权实施：先定义 V4 两个维护周期的起止边界，再开始观察。

---

## Implementation Record — Limited-Trial Rollout（2026-10-29，用户授权的有限试用范围扩展）

**范围声明**：原 P110 为 develop-only 提案；本节记录的跨入口落地是**用户 2026-10-29「P110 高频入口优先的小范围实施授权」明确授权的有限试用范围扩展**（2–3 个入口、最小文件集、不 commit/push），不是原提案的历史范围——上文历史描述保持原样。

**日志统计**（口径与局限）：数据源 = `ai-workspace 级 logs/ 目录（仓库外，路径含本地用户名故不写入仓库文件）` 289 个日志（2026-08-18 → 2026-10-29，约 72 天）；按文件名前缀统计调用频次（前缀 = 记录者命名，非严格命令遥测，含子标记噪声）：maintain 38 / develop 30 / spec 27（其中 9 个为 P109 评审版本日志，口径噪声大）/ proposal 17（多为提案流程工作日志）/ explore 14 / prepare 11 / change-impact 10 / code-review 10 / verify 7 / bugfix 2。「建议评估事件」以关键词命中为弱信号未逐条人工定性：maintain 四次进入 top（20261016/1022/1019/1012）+ explore-20261019 + prepare-20260820；事件锚 = develop-T-001（本提案事故）与 maintain-20261026（P105-A2 用户裁定链）。覆盖仅本机 logs/，不虚构精确频次。

**选中入口（3/3 上限）**：① **develop**（频次第 2 + 事故锚 + 提案 §5 文本现成）；② **maintain**（频次第 1 + 用户裁定/建议事件最密集 + 自身 suggestions-only 约束与本纪律自然衔接）；③ **explore**（频次第 5 + 用户点名候选 + 预防性试用——**明确标注：基于频次与风险，非已有事故证明**）。排除：spec（频次口径噪声大）、prepare / proposal / review / verify / bugfix（频次或事件证据不足）。

**修改**（4 文件，+37 行）：① `templates/runtime/runtime-develop.md` Phase 1 区末尾（Contradiction Stop 后）新增 §User Suggestions 正文节（提案 §5 原文，骨架化剥离、不进渲染）+ Compact execution rule 单行 `<!-- @keep -->`（进渲染，骨架机制粒度 = 物理行——多行段落注入不完整被验证抓出后改为单行）；② `cli/commands/aic-maintain.md` Guardrails 尾 +1 行（command 渲染整文件进提示词、无 @keep 机制，纯文本行）；③ `cli/commands/aic-explore.md` Guardrails 尾 +1 行（同）；④ `cli/tests/golden/prompts/develop.txt` 随 develop 渲染变化由 `prompt-golden --update` 同步（6/6 一致）。三处规则语义同源（三态结论 + D-DECIDE/D-EFFECT 边界 + 证据不足最廉核验 + 已改先查 diff 回滚），表达按入口适配未改语义。

**与提案 V1 的偏离声明（五点完整记录，经用户收口评审确认）**：① 原设计要求 = 提案 V1「渲染提示词零增量」（正文骨架化剥离，规则依赖 AI 读模板全文生效）；② 渲染需增加的原因 = 本次授权 §5.1 验证标准要求「修改确实进入实际运行提示词」，纯正文节方案经骨架化剥离后规则不在渲染中，等于规则在试用入口不生效，无法通过该验证；③ 最小必要调整论证 = 满足 §5.1 的可行方案中：(a) 多行 @keep 段——骨架保留粒度为物理行，注入不完整（实测仅 +62 且内容残缺，被渲染断言抓出）；(b) base 全局注入——影响未选入口且 prepare 仅余 24 字符必超限，超出授权范围；(c) 单行 @keep 压缩——唯一同时满足「进入渲染 + 语义完整 + 预算安全 + 不影响未选入口」的方案，故为最小必要调整；④ 三入口实际预算与剩余空间 = develop 8141（余 859）/ explore 4766（余 4234）/ maintain 8173（余 827），均 < 9000；⑤ 性质声明 = 本偏离是**有限试用阶段的已知偏离并经用户收口评审确认接受**，原提案 V1 契约文本未被修改、非静默改写；正式实施授权时 V1 是否按新标准修订由后续评审裁定。

**验证（真实执行）**：渲染断言三入口关键词全命中、无 @keep 泄漏、develop 8141 / explore 4766（+290）/ maintain 8173（+415）均 <9000；`prompt-golden --check` 6/6；test_prompt_contract 8 OK；test_prompt_builder 35 OK；test_services OK（release/prepare 双钉仍绿）；check.py PASS（2 既有 warning）；repo-lint BLOCKERS 0 / ERRORS 0 / WARNINGS 199（baseline 199，**new 0**）；path-audit OK。

**已知证据局限**：develop 无预算钉（release/prepare 有，本次不新增以免扩权）；maintain/explore 无 golden 基线；日志频次为命名前缀口径非遥测。

**试用计划**：**试用起点（2026-10-29，规则进入实际渲染）与正式 V4 观察窗口严格区分——起点之后的日志不自动纳入正式 V4 统计，正式统计自窗口起止边界定义后开始**；规则已进入三入口渲染提示词，下次对应 run 即生效；V4 观察沿用 N/P/V/U 分类（N=P+V+U），无法证明修改前完成评估的事件一律计 U，不将 U 统计为成功，也不将 U 计入支持保留的证据；窗口边界待正式实施授权时定义；观察结果只用于判断规则修订或保留，不自动授权扩大到其他入口；本变更 commit/push 待用户单独授权（本次工作树 dirty=4）。
