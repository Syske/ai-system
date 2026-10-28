# Change Proposal: P110 — develop 用户建议评估与实施控制纪律（跨工作流决策质量诊断后首点落地）

| Field | Value |
|---|---|
| Status | **Proposed** |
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

User suggestions (optimization ideas, technical judgments, candidate
approaches) enter evaluation by default — they are never pre-validated
technical decisions.

- Before any modification driven by a suggestion, produce an explicit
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
| V4 | 观察契约（D-EFFECT 五字段）：Claim = 建议评估纪律消除"未评估直接修改"；Metric = 真实 develop 运行中用户建议事件的三态结论记录数（有结论 = 纪律生效）与未评估直接修改次数；Baseline = 1 次（本事件）；Window = 2 个维护周期；Decision rule = 有结论记录且零未评估修改 → 保留；未评估修改再现 → 回评审 |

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

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-10-28 |

---

## Implementation Record (待实施授权后追加)

未开始。立项获批 ≠ 实施授权；实施须在 Review Log Approved 后单独授予（四段纪律同 P105-P109）。
