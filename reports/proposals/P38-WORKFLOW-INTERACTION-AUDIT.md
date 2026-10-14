# Change Proposal: P38 — 逐 aic 工作流用户交互审计（wizard 交互序列/确认节奏/呈现）

| Field | Value |
|---|---|
| Status | **Implemented**（批次 1 + 批次 2；批次 2 遗留 ③ 已于 2026-10-13 补齐，遗留 ② 部分，见 Implementation Record） |
| Type | Enhancement（wizard 交互 UX 系统化审计；触及 cli/services/wizard + 工作流提示词，走 §12） |
| Author | AI Maintainer |
| Created | 2026-08-25 |
| Reference | 用户需求：后续逐个 aic 工作流评估必填参数和用户交互情况；P37 已覆盖「必填参数」维度（评估表全 15 + 批次 1 已实施），本提案专攻「用户交互情况」维度，与 P37 互补不重叠 |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem（现状 / 缺口）

P37 解决了「**哪些**参数必填/可选/自动推导」（输入契约层），但未覆盖「**如何**与用户交互」：
每个 aic 工作流的 wizard 交互体验是**逐工作流零散演进**的，无系统性审计：

- **提示序列/数量未统一**：有的工作流 2 步收完，有的多步连环问；同一类信息（项目/任务/分支）在不同工作流问法不一。
- **确认节奏不一**：有的收完即跑，有的中途二次确认；何时 recap、何时允许 abort 无约定。
- **可选字段呈现不一**：降为可选后，是「跳过不问」还是「带默认问一句」不统一（P37 批次 1 已把 5 工作流降可选，但呈现策略未定）。
- **中途检查点缺失**：长工作流（develop/review）无 mid-task checkpoint，与 ATTENTION_MANAGEMENT 未对齐。
- 另一台机器 f3e49dd 已零散做「输入界面中文化 + 交互提示优化」，但未做逐工作流系统性交互审计。
- **（2026-08-25 用户实证补充）澄清阶段「一次一个问题」从未被体验到**：该约束在
  governance/AI_USER_RESPONSIBILITY_CONTRACT.md:124,153、skills/bugfix/workflow.md:84、
  templates/runtime/runtime-review.md:109、runtime-spec.md:184 均有定义，但**实际构建的
  spec/bugfix/review/prepare 提示词中零命中**——`_skeletonize_runtime`（cli/services/prompt_builder.py:438）
  只保留「Phase 标题 + 首行要求」，行为类约束被裁剪，设计上依赖 agent 到达阶段时按需读全量模板文件，
  实际不发生；governance 合同则从不注入提示词。→ 审计需覆盖「行为约束是否真正到达提示词层」维度，
  而非仅 wizard 字段交互。

## 2. Root-Cause（根因分析）

- **P37 只到契约层**：P37 评估表只决定字段「必填/可选/推导」归属，未规定可选字段的呈现策略与交互序列。
- **wizard 无交互规范**：`cli/services/wizard/` 有 `_field_defaults`/`_previous_value` 等机制，但无「每工作流交互模式」约定，各工作流 frontmatter `inputs` 只声明字段，不声明交互。
- 属演进累积、非单一缺陷——需逐工作流审计后定交互模式。

## 3. Options（至少两方案对比）

| 选项 | 含义 | 评估 |
|---|---|---|
| **A. 逐工作流交互审计 + 分模式处置（Recommended）** | 对每个工作流审计：提示序列/数量、确认节奏、可选字段呈现、中途检查点；产出交互评估表 + 实施 | 系统性、与 P37 评估表对齐（同 15 工作流维度）、直击体验不一 |
| B. 仅统一个别高频工作流 | 只审 develop/review | 快但不根治，无全量审计记录 |
| C. 引入全局「交互最小化」规则 | 如：可选字段一律跳过不问、仅必填问 | 原则好但需逐工作流落实，实际与 A 合并 |

## 4. Recommendation（推荐方案 + 理由）

**方案 A + C 原则**，与 P37 对齐（同一 15 工作流维度，不同轴）：

1. **立原则**：可选字段默认「带默认问一句、可空回退」（既不强制也不隐身，保留用户覆盖权）；主链工作流在 spec→develop 间设 mid-task checkpoint（对齐 ATTENTION_MANAGEMENT）。
2. **逐工作流审计**（产出下表骨架），定交互模式：
   - 提示序列/数量（必填问几步、可选是否呈现）
   - 确认节奏（收完即跑 / 中途确认 / 结尾 recap）
   - 可选字段呈现（跳过 / 带默认问 / 显式列出）
   - 中途检查点（有/无、位置）
3. **与 P37 衔接**：P37「降可选/自动推导」的字段，其呈现策略由本提案定（P37 定归属、P38 定呈现）。
4. **wizard 支持**：复用既有 `_field_defaults`/`_previous_value`，零架构改动。

### 4.1 交互评估表（2026-08-25 审计定稿；数据源：`_fields_for` 实测 + `_steps` 状态机核对）

**已定原则（P38 §4 落地）**
- 可选字段呈现 = **带默认问一句、可空回退**（现状 wizard 已符合，确认为规范）
- 必填留空 = 重问当前字段不前进（`steps.py` 已实现，确认保留）
- 行为约束（澄清节奏/checkpoint）必须**到达提示词层**：`<!-- @keep -->` 骨架白名单（批次 1 已实施）

| Workflow | 提示序列/数量（必填+可选） | 确认节奏 | 可选字段呈现 | 中途检查点 | 行为约束到达提示词 |
|---|---|---|---|---|---|
| analysis | 1+2（Analysis Target 必填） | 收尾 launch 确认 | 逐项问、可空 | 无 | n/a |
| bootstrap | 0+1（Environment 带默认） | 收尾确认 | 默认值预填 | 无 | n/a |
| bugfix | 2+4 | 收尾确认 | Mode 带默认 | 无 | ✅ **Rule of Three 已 @keep**（2026-10-13 补，批次 2 遗留 ③） |
| change-impact | 2+4 | 收尾确认 | Base Branch 带默认 | 无 | n/a |
| code-review | 1+6 | 收尾确认 | Base Branch 带默认 | 无 | n/a |
| dev-setup | 0+3（全推导） | 收尾确认 | 逐项问（批次 2：静默推导候选） | 无 | n/a |
| **develop** | 0+3（全推导） | Phase 2 计划确认 + 收尾确认 | 逐项问（批次 2：静默推导候选） | ✅ **@keep checkpoint 已加**（~3 步一检） | ✅ |
| hotfix-test-doc | 1+3 | 收尾确认 | 逐项问 | 无 | n/a |
| knowledge | 1+2 | 收尾确认 | 逐项问 | 无 | n/a |
| **prepare** | 1+6（Change Request 必填，重入预填跳过） | 收尾确认 | 逐项问、可空 | 无 | ✅ **一次一个问题 + 多方案提议 @keep** |
| proposal | 1+4 | 收尾确认 | 逐项问 | 无 | n/a |
| release | 0+3 | 收尾确认 | 逐项问 | 无 | n/a |
| **review** | 0+2 | 收尾确认 | 逐项问 | 设计树逐分支走查（既有） | ✅ **Single question + Codebase-first @keep** |
| **spec** | 1+3（Change ID 必填） | 收尾确认 | 逐项问 | 无 | ✅ **一次一个问题 + 多方案 + grilling @keep** |
| verify | 0+3 | 收尾确认 | 逐项问 | 无 | n/a |

> **批次 2 候选的最终状态（2026-10-13 核对）**：
> ① dev-setup/develop/review/verify/release 的「静默推导 + recap」✅ **已实施**（批次 2 收口时随
> `SILENT_DERIVE_WORKFLOWS` 一并落地，原脚注「defer」已过时）；
> ② 非 main-chain 工作流澄清行为约束评估 ⏳ **部分** —— bugfix 的 Rule of Three 已于 2026-10-13
> 补齐（遗留 ③ 同批），**其余非主链工作流（analysis / bootstrap / change-impact / code-review /
> hotfix-test-doc / knowledge / proposal / release）尚未逐项评估**；
> ③ bugfix「3+ 失败 STOP」@keep 化 ✅ **已完成** 2026-10-12。

## 5. Proposed Changes（具体改动清单，待批准实施）

> 仅记录提案，**不直接修改**；批准后按 OPERATIONS §12 Implement 阶段执行。建议分批（先主链高交互量工作流 prepare/spec/develop/review，再其余）。

1. 逐工作流核对 `cli/services/wizard/` 实际交互（提示序列、确认点、可选呈现），填满 §4.1 评估表。
2. 按评估表实施：可选字段呈现策略（跳过/带默认问/显式列出）、确认节奏、主链 mid-task checkpoint。
3. 文档：交互评估表归档 reports/（P38 附录或独立报告），P38 状态与 PROPOSALS.md/README 登记。
4. 不动 P37 的输入契约归属（必填/可选/推导由 P37 定）；本提案只定呈现与交互。

## 6. Validation Plan（如何验证）

- 评估表评审通过后，抽查 3 个代表性工作流（prepare/develop/review）改后 wizard 交互符合预期。
- `python -m unittest discover -s cli/tests` 全绿。
- 手测：主链 prepare→spec→develop→review，确认可选字段呈现一致、checkpoint 位置合理。
- repo-lint / check.py / path-audit 全绿。

## 7. Risks（风险与缓解）

- **与 P37 边界模糊**：可选字段「归属」（P37）与「呈现」（P38）易混淆——缓解：评估表明确「P37 定归属、P38 定呈现」，实施时双表对照。
- **过度交互化**：给可选字段加提示可能反而增负担——缓解：原则是「带默认问一句、可空回退」，不强制；若实测证明某字段该跳过则跳过。
- **改动面**：15 工作流 + wizard + 测试，分批实施（先主链 4-5 个）。

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved（落地实施）** | 2026-08-25 |

---

## Implementation Record (2026-08-25, 批次 1)

Applied per approval (OPERATIONS §12 → Implement → Validate)：

**改动清单**
1. `cli/services/prompt_builder.py` `_skeletonize_runtime()`：新增 `<!-- @keep -->` 行为约束白名单——带标记的行在骨架化时保留（剥离标记、缩进挂靠所属 Phase）；其余裁剪逻辑不变；`AIC_FULL_RUNTIME=1` 全量路径不受影响
2. 模板标记（行为约束到达提示词层）：
   - `runtime-prepare.md`：一次一个问题 + 多方案提议（2 行 @keep）
   - `runtime-spec.md`：一次一个问题 + 多方案提议 + grilling 触发与不越权确认（3 行 @keep）
   - `runtime-review.md`：Single question + Codebase-first（2 行 @keep）
   - `runtime-develop.md`：Phase 2 计划确认 + mid-task checkpoint（~3 步一检，对齐 ATTENTION_MANAGEMENT）（2 行 @keep）
3. 文档：§4.1 评估表定稿（15 工作流实测数据 + 新增「行为约束到达提示词」列）

**Validation 结果**
- 渲染断言：prepare/spec/review/develop 四提示词全部命中预期约束行；`@keep` 标记零泄漏；其余 11 工作流无污染 — ALL OK
- `python3 -m unittest discover -s cli/tests` → Ran 164 tests, OK
- repo-lint 0 BLOCKER/ERROR；quick-check OK(0)；workflow-command-audit 0 blocker
- 手测说明：checkpoint 与澄清节奏为运行时行为，需实际跑主链验证（建议下次 prepare→spec→develop→review 实战观察）

**批次 2（部分实施，2026-08-25 同日获批）**
- ✅ 已实施 ①「静默推导 + recap」：`cli/services/wizard/steps.py` 新增 `SILENT_DERIVE_WORKFLOWS` 白名单（dev-setup/develop/review/verify/release）+ `_try_derive_silent()`——满足条件（workflow 类、无必填、有项目/工作区锚点）时跳过逐项提问，默认值+推导（Task Card/git/产物路径）预填后单次 recap 确认；选「逐项修改」或 BACK 回退常规逐项流程（覆盖权保留）
- ⏳ defer ② 非 main-chain 工作流澄清行为约束评估；③ bugfix「3+ 失败 STOP」行 @keep 化
- 验证：mock 单测全路径通过（白名单外/含必填/无锚点回退 × 确认/逐项修改/BACK）；CLI 164 tests OK；repo-lint / quick-check 绿

**批次 2 收口（2026-09-17，用户反馈驱动）**
- 推导确认可读性全链路：
  1. **清屏修复**：choose() `_frame` 每帧 `\x1b[2J\x1b[H` 清屏，菜单前 print 全部被吞（字段列表
     TTY 从未显示）→ 字段列表 + 术语说明移入 `header` 槽（frame 组成部分，重绘保留）；
  2. **三分支**：Task ID 未推导（0 张/多张任务卡，无法安全猜测）→ 回退正常逐项收集（任务卡
     选择菜单）——修复批次 2 遗留：多卡场景确认「使用推导值（实际全空）」跳过收集，
     develop 在无 Task ID 下运行；已推导 → recap 确认；无可推导字段 → 静默继续；
  3. **选项说明**：推导确认两选项 + intake 确认（AI 理解/新意图）补 `— 说明`；
  4. **✏️→📝**：U+270F+U+FE0F 变体选择符渲染失败，换 U+1F4DD（其余 VS16 保留待观察）；
  5. **Task ID 选择器**：`providers.task_card_summaries` 动态读卡片标题/服务做选项概述
     （16 卡实测）；专属动作标签「⌨️ 手动输入（任务描述或指定卡片）/ ⏭️ AI 自行选择」
     （skip = develop 按执行计划自动选未完成卡，多卡建议显式选择）；
  6. **note 内联高亮**：`_paint_note` 组件（`**` 段 → bold-cyan，其余 dim；fallback 剥标记），
     Task ID / Related Issue(s) note 加详 + 关键术语高亮。
- 验证：296 OK（+2 task_card_summaries 测试）、check.py PASS、pty 实测（header 保留/无重复 manual）

**遗留补齐（2026-10-13，巡检期间发现并修复）**

巡检时按「评估现有工作流与命令」的需求回查本提案，发现批次 2 登记的 ②③ 未关闭，且脚注与实际
状态不符。处理如下：

1. **③ bugfix「3+ 失败 STOP」@keep 化 —— 已修复。**
   缺陷现象实测：`templates/runtime/runtime-bugfix.md` Phase 3 的
   「If 3+ fix attempts have failed: STOP and question the architecture」
   在骨架化后**完全消失**（`_skeletonize_runtime` 只保留 Phase 标题 + 每阶段第一句要求，
   该行位于 Phase 中部且未标记）。**AI 在 bugfix 流程中看不到这条约束。**
   处置：行尾加 `<!-- @keep -->`。验证：骨架化后命中该行、`@keep` 标记零泄漏、
   Phase 3 标题保留；骨架 1996 字符。
2. **回归测试**（`cli/tests/test_prompt_builder.py`，+2 例）：
   - `test_bugfix_rule_of_three_reaches_prompt` —— 断言该约束必须出现在提示词中
   - `test_keep_marker_never_leaks_into_prompt` —— 断言 `@keep` 不得泄漏到面向 AI 的文本
     （遍历 bugfix/develop/prepare/review/spec）
   **Failure-Proof 实测**：撤掉 `@keep` → 前者失败；加回 → 28 例全绿。
3. **② 非 main-chain 工作流澄清行为约束评估 —— 部分完成。**
   本次仅处理 bugfix 一项。**其余 8 个非主链工作流未逐项评估**：
   analysis / bootstrap / change-impact / code-review / hotfix-test-doc / knowledge /
   proposal / release。评估表「行为约束到达提示词」列仍为 n/a —— **n/a 表示未评估，
   不表示无需约束**；后续若发现其中某个确有交互规则，同样需走 @keep 路径。
4. **脚注与实际状态不符已更正**：原脚注把 ①「静默推导 + recap」列为 defer，
   但该项已在批次 2 收口时随 `SILENT_DERIVE_WORKFLOWS` 落地。**文档状态落后于实现**
   是本轮发现的第二类问题（第一类是约束未达提示词层）。

**本提案暴露的可复用教训**：`@keep` 依赖**逐行判断「哪句是交互规则」**，漏标**不会有任何
报错** —— 约束静默消失、流程照跑，只是行为不再受约束。因此新增交互类约束时，
**必须同时加一条断言「该约束出现在提示词中」**，否则等同未实现。
