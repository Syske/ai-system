# Change Proposal: P97 — 变更分诊与交互纪律（效果门 + 一决一 turn）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（governance 规则改写 + 13 处副本收敛为指针；不改代码、不改 runtime 的 `@keep` 行为） |
| Author | AI Maintainer |
| Created | 2026-10-18 |
| Reference | 用户 2026-10-18 四条准则与「演变过程应优先于用户命令」指示；`reports/maintenance/MAINTENANCE-2026-10-18.md` §十二（AI 优先再评估）§十三（包袱台账）；本机实测 `question` 调用批量率 9/74 = 12%；`AI_OPERATING_RULES` §Evolution Principle（有原则、无执行点） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 变更入口没有理由分诊

当前"要不要做"只区分有提案 / 无提案，不区分**理由类型**。于是三类完全不同的变更走同一条路：

- 有复现证据的缺陷修复（今天 R8：真实证据被判 path not found）；
- 用户的方向决定（D4，本来就不需要证据）；
- 宣称"会更好"的推测改进（四条准则里的多数条目）。

第三类没有度量就被执行时，系统无法回答"改完有没有用"，也无法回滚判断。`AI_OPERATING_RULES` §Evolution Principle 写着"不得基于推测优化"，但**没有任何执行点**——属本仓自己定义的负约束（无判据、无产物、无决策点）。

### 1.2 "一次一个"失效，且规则本身歧义

本机 opencode 会话库实测（只统计数量）：

```
question 调用 74 次；一次问多个 = 9 次（12%）：2 个 ×6、3 个 ×2、5 个 ×1
```

规则原文同时写 "Ask one question at a time" 与 "exactly one decision point per turn"——**一个问句**与**一个决策**是两种粒度，读者可自选。规则还散落在 **14 处 / 6 层**（含 3 处 `@keep`，每次运行都进 prompt），任意一处措辞变化都会造成同规则多说法。

### 1.3 效果主张没有观测契约

仓库有 `prompt-metrics` / `context-audit` / 门禁红灯率等代理指标，但**没有任何机制要求"声称改善的变更"先声明指标、基线、窗口与判定规则**。结果是变更以"实现完成"为终点，而非以"效果被观测"为终点。

### 1.4 重复面

同一条交互规则在 governance ×3、skills ×4、runtime ×3、command ×2 各写一遍。改一处必留 13 处旧表述（K3 冲突），不改则永远只在 SSOT 层生效、执行层各行其是。

---

## 2. Root-Cause

1. **单位未定义**：规则用的是"问题"，实践需要的是"决策"。一个确认覆盖多个假设 = 一次决策但含多个事实；两条独立提问 = 两次决策。定义不清时，执行方选择省事的读法。
2. **工具形状鼓励批量**：提问工具接收数组，规则却说"一个"。规则的约束力弱于工具的可供性。
3. **缺观测载体**：`Evolution Principle` 是原则而非流程——没有"claim / metric / baseline / window / decision rule"这五个字段，就没有任何东西可以被核对。
4. **授权被当成证据**：用户命令确立的是"要什么"（意图），不确立"有没有效"（效果）。二者混淆时，任何授权都被读成"证据充分"。

---

## 3.1 外部成熟实践

### 采纳

| 外部实践 | 出处 | 采纳什么 / 为什么适合 |
|---|---|---|
| **"Start with one thing per page"** | GOV.UK Service Manual, *Structuring forms* — https://www.gov.uk/service-manual/design/form-structure ；GOV.UK Design System, *Question pages* — https://design-system.service.gov.uk/patterns/question-pages/ ；GDS 2015 博文 https://designnotes.blog.gov.uk/2015/07/03/one-thing-per-page/ | 一次只要求用户做一个决定。与本系统的交互流同构（一次澄清、一次评审、一次发布确认） |
| **"thing = 任务/决定，不是输入"** | Chris Armstrong, *Designing internal services using the GOV.UK Design System*（2020-12-15）："the 'thing' isn't necessarily an input, it's a task or decision … if that thing needs multiple inputs to finish then that's fine" | 直接支撑本提案的核心修正：**单位是决定，不是问句**。一个确认覆盖三个假设 = 一个决定 |
| **Question protocol（先问为什么需要这个信息）** | GOV.UK Service Manual 同上 | 能由假设/既有证据推出的，不问。这给出"假设先行"的外部依据，而不只是省事 |
| **Error budget 的"预算 + 决策规则"形态** | Google SRE Workbook, *Implementing SLOs* / error budget policy（可度量的质量预算 + 越界时的既定动作） | 借"先定指标与判定规则，再执行"的形；本系统无 SLO，故只借形不借数值 |
| **以结果指标而非过程指标衡量变更** | DORA / *Accelerate*（change failure rate、lead time 等结果指标） | 观测契约用门禁红灯率 / 返工轮次等结果面指标，不用"写了多少文档" |
| **能力提升后重估手工脚手架** | Sutton, *The Bitter Lesson*（2019） | 支撑"随模型能力重估能力脚手架类约束"，与用户准则 1/2 一致 |
| **自评偏置** | Panickssery, Bowman & Feng, *LLM Evaluators Recognize and Favor Their Own Generations*, NeurIPS 2024, arXiv 2404.13076 | 支撑"不给自评分设证据义务"（已在 2026-10-18 删除五轴自评） |

### 不采纳

| 不采纳 | 理由 |
|---|---|
| GOV.UK 的**字面版"一个输入/一页"** | GOV.UK 自己写明内部服务可合并、需用户研究决定。本系统无用户研究流程，且"一个确认覆盖多个假设"在信息密度上更优——采纳其**原则**（一次一个决定），不采纳其**页面粒度** |
| "由用户研究决定是否合并提问" | 本系统无法在本轮内做用户研究；以**可复算的批量率**（`question` 调用中多问题占比）替代，基线 12% |
| SRE 的完整 error budget 机制（SLO + 告警 + 冻结发布） | 本系统没有服务级 SLO 与发布流水线；只借"预算 + 决策规则"的形，不引入 SLO 设施（避免"引入无消费者的复杂度"） |
| "用趋势代替度量"（P70 的既有取向） | 趋势适合观察体量（prompt/上下文），不适合判定单个变更是否有效；本提案要求**基线 + 判定规则**，趋势仅作辅助 |
| 为"一决一 turn"新增自动检测工具 | `question` 调用只存在于宿主会话库（opencode.db），pi 会话无此工具；做成工具不可移植，属"引入无消费者的复杂度" |

### 映射

| 落点 | 内容 | 复用什么 |
|---|---|---|
| `governance/AI_OPERATING_RULES.md` | §Communication 改写为 "One Decision Per Turn"；新增 §Change Triage | 既有 L1/L2/L3 变更分级、D1–D10 决策权矩阵 |
| 13 处副本 | 收敛为一句规则摘要 + 指向 SSOT（保留 `@keep` 的**行为**，只改指向） | 既有 `@keep` 机制、repo-lint 的引用完整性 |
| 观测契约 | 五字段（Claim / Metric / Baseline / Window / Decision rule） | `check.py` 红灯率、返工轮次、`prompt-metrics`、`context-audit`、证据密度 |
| 观测记录 | 挂在提案 Implementation Record 与维护报告 §十三 台账 | 既有报告与台账机制，不新增文件类型 |

---

## 3. Options

### A. 只改 SSOT（最小）

只改 `AI_OPERATING_RULES`，13 处副本不动。

- 优点：改动 1 个文件，10 分钟。
- 缺点：同规则 14 种说法，执行层继续按旧读法走；且 3 处 `@keep` 仍每次注入旧措辞 → 行为不变，等于没改。

### B. SSOT 改写 + 副本收敛 + 分诊 + 观测契约（推荐）

- 优点：把"单位/形状"定义一次，14 处收敛到 1 处；效果主张有可核对的五字段；与用户四条准则一致。
- 缺点：一次触碰 14 处（其中 3 处 `@keep`），需要一次完整回归；收敛后某些 skill 只余指针，读者需跳转。

### C. 只加分诊（不管交互）

只补 D-REPRO/D-EFFECT 分诊与观测契约，交互规则维持现状。

- 优点：改动小，先解决"该不该做"。
- 缺点：12% 的批量提问继续存在；14 处重复继续漂移；两件事本是同一场景（每次交互都在发生），拆开会在同一份文档里产生两套措辞。

---

## 4. Recommendation

**选 B**。理由：

1. 三项动作共享同一读者与同一触发场景，合并修改只有一次回归成本；
2. 只改 SSOT（A）无法改变行为，因为 3 处 `@keep` 仍在注入旧措辞——这是"改了文档但没改行为"的典型；
3. 12% 的违规率是 D-REPRO 级证据，不是推测，符合"证据充分即执行"；
4. 观测契约让后续同类变更不再依赖"用户授权"作为唯一理由。

---

## 5. Proposed Changes

### 5.1 `AI_OPERATING_RULES` §Communication → One Decision Per Turn

```markdown
## One Decision Per Turn

Each turn carries at most ONE thing the user must answer.

- Unit is one **ask**, not one fact. One confirm/correct that covers several
  stated assumptions is one ask; two separate questions are two.
- Default to assumptions: when you need several facts, state them as explicit
  assumptions and ask one binary question ("are these right?"), instead of
  asking them one at a time.
- Queue, don't batch: when several independent decisions remain, ask the first
  and name the rest without asking them ("then we still need X and Y").
- Tool form: an ask-question call carries exactly one question. Multiple
  decisions = sequential calls, each after the previous answer.

Applies to every interactive flow, including subagent hand-backs.
```

### 5.2 新增 `AI_OPERATING_RULES` §Change Triage

| 类 | 定义 | 处置 |
|---|---|---|
| D-REPRO | 有复现的失败（命令输出 / 测试 / 日志 / diff） | 直接修，不进观察期 |
| D-DECIDE | 用户的方向或偏好决定（D4），不宣称效果 | 直接执行，记录决定；不需要证据 |
| D-EFFECT | 宣称"会更好"（质量 / 性能 / 体验 / 可维护性） | 先声明五字段观测契约；无度量 → 只记录 + 观测，不进实现 |
| D-INCIDENT | 事故 / 安全 / 不可逆风险 | 立即处置，事后复盘 |

**优先级表述（替代"高于用户命令"）**：

1. 对**效果主张**，AI 必须先要求度量或对照；无度量时默认动作是**记录 + 观测**（写明指标、基线、窗口、判定规则），不是拒绝。
2. 用户可行使**风险接受权**（"我知道没数据，先做"），该决定与风险一并记录，观察项不取消。
3. AI **不得**以"无证据"拒绝 D-REPRO 的修复、D-INCIDENT 的处置，或 D4 方向决定。

### 5.3 五字段观测契约

```
Claim        : 声称会改善什么
Metric       : 用哪个既有指标（优先 check 红灯率 / 返工轮次 / prompt-metrics / context-audit / 证据密度）
Baseline     : 当前值（必须可复算）
Window       : 观测多久（N 次运行或 N 天）
Decision rule: 什么结果算保留、什么算回滚
```

无五项即视为 D-EFFECT 未成立 → 只记录，不实现。

### 5.4 13 处副本收敛为指针

| 文件 | 现状 | 改为 |
|---|---|---|
| `AI_USER_RESPONSIBILITY_CONTRACT.md:124,153` | 完整复述"one question at a time" | 一句摘要 + 指向 `AI_OPERATING_RULES` §One Decision Per Turn |
| `skills/review/SKILL.md:60` | "single question at a time" | 保留"tree-walk"，删除粒度复述 |
| `skills/bugfix/workflow.md:84`、`decision.md:22` | 完整复述 | 一句摘要 + 指针 |
| `skills/grilling/SKILL.md:3,41` | 描述级复述 | 指针（grilling 的"分支逐一"语义保留） |
| `templates/runtime/runtime-spec.md:145,195` | `@keep` 完整规则 | **行为不变**：保留"问一个、给推荐答案、等回答"，删除"one question at a time"的措辞冲突，指向 SSOT |
| `templates/runtime/runtime-review.md:110` | `@keep` | 同上 |
| `templates/runtime/runtime-prepare.md:102` | `@keep` | 同上 |
| `cli/commands/aic-task.md:14,38` | 复述 | 指针 |

> 收敛后 `grep -rn "one question at a time"` 只应命中 SSOT 一处（历史提案除外）。

### 5.5 明确不做

- 不做自动检测工具（不可移植，见 §3.1 不采纳）；
- 不改变任何 `@keep` 的**行为**（只改措辞与指向）；
- 不把"一次一个"扩展到非交互产出（报告、任务卡不受影响）。

---

## 6. Validation Plan

| 项 | 方法 | 期望 |
|---|---|---|
| 引用收敛 | `grep -rn "one question at a time"` 全仓 | 仅 SSOT 一处（历史提案除外） |
| 行为不变 | 对 3 个 `@keep` 运行时构建 prompt，比对差异 | 仅措辞变化，无动作增删 |
| 批量率 | 改后 N 个会话，重跑会话库统计（基线 9/74 = 12%） | 显著低于 12% |
| 门禁 | `check.py` / `repo-lint` / `path-audit` | PASS / 0 error / 0 broken |
| 分诊自证 | 拿本轮三项处置回放：R8=D-REPRO、②=D-EFFECT 无度量（保留观察）、③=D-EFFECT 有实测（删除） | 三类均能唯一归类 |

**诚实边界**：批量率统计依赖宿主会话库，pi 会话无法统计；因此本项**声明为人工复核项**，不假装有门禁。

---

## 7. Risks

| 风险 | 影响 | 缓解 |
|---|---|---|
| 假设先行把错误假设固化 | 用户可能只回"对"，错误前提被当成确认 | 要求把假设**显式列出**并允许一次纠正；关键假设仍需证据（E1/E2） |
| 观测期被"风险接受"绕过 | 观察项被长期搁置 | 覆盖决定必须记录，观察项保留；连续两轮不测量即升级为显式裁定 |
| 收敛指针导致 skill 失去自含性 | 单独加载某 skill 时看不到完整规则 | 保留一句可执行摘要 + 链接；`@keep` 行保留完整动作 |
| 分诊被用来拒绝工作 | 出现"证据不足"为名的推诿 | §5.2 的三条边界 + 报告须写明归类理由；归类错误按 L1 记录 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved** — "同意P97" | 2026-10-18 |

---

## Implementation Record (2026-10-18)

Applied per approval (OPERATIONS §12 → Implement → Validate):

1. **§5.1** `AI_OPERATING_RULES` §Communication → new `## One Decision Per Turn`
   (unit = one ask; assumption-first; queue-not-batch; tool form). Old
   "Ask one question at a time" + duplicate paragraph removed.
2. **§5.2** New `# Change Triage` (D-REPRO / D-DECIDE / D-EFFECT / D-INCIDENT)
   inserted before `# Change Control`, with the priority paragraph and the three
   boundaries (no "no evidence" refusal of D-REPRO / D-INCIDENT / D4).
3. **§5.3** New `## Observation Contract (five fields)` inside Change Triage.
4. **§5.4** 13 copies converged to pointers across 9 files
   (`AI_USER_RESPONSIBILITY_CONTRACT` ×2, `skills/review` ×1, `skills/bugfix` ×2,
   `skills/grilling` ×2, `runtime-spec` ×2, `runtime-review` ×1,
   `runtime-prepare` ×1, `cli/commands/aic-task` ×2). The three `@keep` lines keep
   the same action; only the label and the pointer changed.

**Validation**

| Item | Result |
|---|---|
| Copy convergence | `grep -rniE "one question at a time"` over governance/skills/workflows/templates/cli/commands → **0 hits** |
| Behaviour of `@keep` prompts | built `spec` / `review` / `prepare` / `develop` prompts: new wording present in the three that carry the line, **no action added or removed**; `develop` unchanged in this respect |
| `check.py` | **PASS** (2 warnings: open proposals / open action items) |
| `repo-lint` | 0-0-**200** |
| `path-audit` | 0 broken |

**Self-applied observation contract (this is a D-EFFECT change)**

```
Claim        : batch-ask rate drops below the 12% baseline; duplicate rule copies reach 1
Metric       : multi-question ratio in the host session store; grep hit count for the rule text
Baseline     : 9 of 74 question calls = 12% (2×6, 3×2, 5×1); 14 copies
Window       : next 5 maintenance runs or 2 weeks
Decision rule: ≥12% over the next ≥10 question calls → revisit the affordance (not the wording);
               >1 copy → the convergence regressed
```

**Honest boundary**: the batch-rate metric lives in the host session store
(`opencode.db`); pi sessions expose no such tool, so it stays a manual re-check,
not a gate. Status = Implemented (implementation validated); the observation
window is open.
