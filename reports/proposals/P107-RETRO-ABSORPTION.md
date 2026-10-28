# Change Proposal: P107 — retro 会话复盘→环境资产回路吸收（skill-source 派生扩展）

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural（governance 反思回路增补；零新工具 / 零新门禁 / 零新文件类目） |
| Author | AI Maintainer |
| Created | 2026-10-28 |
| Reference | 用户授权（2026-10-27「授权执行 skill-source 吸收立项」）；评估来源 `reports/skill-sources/skill-source-2026-10-27-mattpocock-skills/skill-source-report.md`（§四高价值 / §七触发条件）；触发实证 = `reports/maintenance/MAINTENANCE-2026-10-27-on-demand-gate-closure.md` H1（检查应存在而不存在）+ `reports/maintenance/MAINTENANCE-2026-10-26.md` 转义陷阱第 4 次复发 |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

会话级摩擦 → 环境资产的转化回路缺失。现状两层：

- REFLECTION_RULES 五问只回答「单次运行做没做好」，不回答「环境应如何改变以避免同类摩擦」；诊断日志「下一步建议」字段是悬空钩子（记录了无人消费，无转化纪律）。
- 转化动作（补检查 / 立规范 / 加导航指针）依赖临场判断，无分类纪律：机械违规与判断题混同，导致该进门禁的没进门禁、该写规范的写成了临时备注。

重复摩擦实证（评估报告 §七触发条件「同类摩擦 ≥2 次」已满足）：

1. 2026-10-26 周检：转义与内联计数陷阱**第 4 次复发**未被捕获（登记候选 coding-memory）。
2. 2026-10-27 H1：「检查应存在而不存在」——P71 Inbox 豁免落在 `checks/memory.py` 但 `repo-lint` check_language Rule 3 漏配，中文草稿击中冻结基线；靠 ad-hoc 修复闭环（`a443f66`），无复盘产物结构沉淀。

## 2. Root-Cause

反思层缺「环境演化」半区：五问（单次运行质量）与 Value-Burden Check（资产存量去留）之间没有「从运行摩擦到资产变更」的转化纪律。ad-hoc 修复能闭环单次问题，但同类摩擦的制度性预防（确定性检查 / 规范条目）没有强制出口，只能依赖临场自觉。

## 3.1 外部成熟实践

**采纳**（有出处）：

| 实践 | 出处 | 采纳什么 |
|---|---|---|
| 复盘对象 = agent 环境而非代码；改进候选按严重度排序呈现 | mattpocock/skills `skills/engineering/retro/SKILL.md`（快照 commit `59db609e`，2026-10-27；评估报告 §四高价值项） | 复盘纪律本体：navigation / automated checks / coding standards 等类目化扫描环境 |
| 机械违规 → 确定性检查优先；判断题 → 规范文档（原文："a mechanical one gets a deterministic check, full stop"；"a repo with no guardrail is a finding"） | 同上 | 违规先分类再落地：机械类一律进 linter / 门禁 / CI，规范文件只留真判断题，防规范文件膨胀 |
| 落检查前先核对既有（原文："a check that already exists but sits unwired or silently broken is the finding, not a reinvention"） | 同上 | 复盘第一步核对既有门禁（repo-lint / check.py / CI），已存在但失联或失效本身就是发现，防重复造检查 |

**不采纳**（理由）：

| 不采纳 | 理由 |
|---|---|
| 七类目全套照搬（tool economy / information access / no-ops 专项扫描） | 本系统已有等价机制：CONTEXT_LOADING 上下文预算审计、path-audit、10-18 负约束专项评估（K1-K7 分类）。先吸收核心三纪律，其余类目出现真实摩擦再增补（Evolution Principle：不预置无消费者复杂度） |
| `CODING_STANDARDS.md` 独立文件约定 | 本系统落点为 `governance/standards/` 体系 + repo-lint 门禁；引入平行文件 = 第二事实源 |
| 以 `writing-for-agents` 技能调用为复盘前置步骤 | 该技能未吸收（评估报告：触发条件未满足）；本系统以 skill-author 既有规范替代 |
| 会话日志全量检索机制 | 本系统 `logs/` 一运行一档、当轮诊断日志直接可引；机制可借形，检索设施不可假设存在 |

**映射**：落 **governance 层**（REFLECTION_RULES 增补小节）；复用既有机制 = proposal-policy / issue-policy 两条既有落地通道 + 诊断日志载体；受语言门禁约束（governance 英文区）；受 §1.1 sizing triage 约束——复盘只产「候选」，绝不直接改资产。

## 3. Options

| 选项 | 内容 | 判定 |
|---|---|---|
| **O1（推荐）** | REFLECTION_RULES 增补「复盘→环境资产」小节：机械违规→确定性检查 / 判断题→规范提案 / 导航指针；落地一律走既有 proposal/issue 通道 | 最小改动；与五问正交互补；零新工具；复盘点已内嵌于维护节奏 |
| O2 | 原生重写独立 `skills/retro/`（用户主动调用的复盘命令） | 新增技能资产 + 触发面；当前无独立消费方（Evolution Principle：无消费者复杂度）；且复盘时机已由维护与缺陷闭环节奏自然覆盖 |
| O3 | 不吸收，维持 ad-hoc | 触发已实证 ≥2 次；维持 = 放任同类摩擦以 ad-hoc 方式重复闭环，且无沉淀结构 |

## 4. Recommendation

**O1**。触发条件（评估报告 §七）已实证满足；O1 与五问分工明确（五问 = 单次运行质量，本节 = 跨会话环境演化），并与 Value-Burden Check 衔接（复盘产出的候选最终由 Value-Burden 纪律衡量去留，不因「存在」而豁免价值审查）。

## 5. Proposed Changes

1. `governance/REFLECTION_RULES.md` 增补一节（英文，语言门禁区内）「Retrospective → environment assets」：
   - (a) 复盘时机：维护 run 收尾、重大缺陷闭环后；
   - (b) 三纪律：先核对既有检查（存在但失联/失效即为发现）；机械违规 → 确定性检查（对接 repo-lint / check.py / CI 既有门禁体系）；判断题 → standards 提案；
   - (c) 产出物 = 候选清单（按严重度排序），**只产候选**，落地走 proposal/issue 既有通道；
   - (d) 与五问的分工声明（单次质量 vs 环境演化）。
2. `templates/runtime/runtime-diagnostic-log.md`「下一步建议」字段补一行指引（引用上述新节）；行预算以 P99 golden 实测为准，超预算则不改动模板、仅保留 REFLECTION_RULES 单点（实施期核定）。
3. 无新工具、无新门禁、无新文件类目、无提示词语义新增（若触碰模板，按 P99 答案回放验证）。

## 6. Validation Plan

| # | 验收标准（可观察） |
|---|---|
| V1 | REFLECTION_RULES 增补后 language 门禁零新增告警（governance 英文区）；repo-lint `new 0` |
| V2 | check.py 全绿；若触碰 runtime-diagnostic-log 模板，按 P99 golden 四步实测（行预算不超既有上限） |
| V3 | 观察契约（D-EFFECT 五字段）：Claim = 复盘纪律降低同类摩擦复发；Metric = 维护报告「复盘候选产出数」与同类摩擦复发次数；Baseline = 候选 0 / 转义陷阱 4 次、豁免缺配 1 次；Window = 连续 2 个维护周期；Decision rule = 周期内 ≥1 条候选被实际引用并进入 proposal/issue 通道 → 保留；连续 2 周期零候选 → 提案回评审评估回退。产出引用判据同 P106 W1（维护报告注明来源 + 当轮诊断日志佐证） |

## 7. Risks

| 风险 | 缓解 |
|---|---|
| 复盘产出绕过变更管理直接改资产 | 条文写死「只产候选」；protected paths 默认拒绝；落地必经 proposal/issue 门禁 |
| 新纪律条目本身成为 no-op（无消费方） | V3 观察契约：连续 2 周期零候选即回评审；与 Value-Burden Check 对齐 |
| 与五问语义重叠导致执行混乱 | 增补文本显式分工声明；五问本身不动 |
| 模板行预算超限 | 规划期即内置「不动模板」退路（§5.2） |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-10-28 |

---

## Implementation Record (待实施授权后追加)

未开始。立项获批 ≠ 实施授权；实施须在 Review Log Approved 后单独授予（四段纪律同 P105/P106）。
