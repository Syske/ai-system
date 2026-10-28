# Change Proposal: P108 — writing-for-agents 写作杠杆吸收（skill-author 增补式派生）

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural（skills/skill-author 增补；零新工具 / 零行数预算改动 / 零三方文件复制） |
| Author | AI Maintainer |
| Created | 2026-10-28 |
| Reference | 用户授权（2026-10-28 接受建议并要求二次核查）；评估来源 `reports/skill-sources/skill-source-2026-10-27-mattpocock-skills/skill-source-report.md`（高价值增量项）；二次核查 = 本提案 §8（11 项主张逐条取证，含修正 A/B/C 与 1 项证据强度限定） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

skill-author（6 文件）覆盖「如何造技能」的工程流程与治理（6 阶段流程 / TDD 驱动 / 环境配置纪律 / 尺寸预算），但缺「agent 文案写作学」杠杆层。缺口有自查审计实证：10-18 负约束专项审计实测治理语料 **74 文件 / 8,727 行**，**86 条祈使句中 67 条（78%，启发式口径，人工复核未逐条属 E3）** 同句内无可观测判据（K7 空判据），19 个机器门禁模块全部在结构/格式/安全面、行为面 0。写作层没有治疗这类缺陷的词汇与判据体系。

## 2. Root-Cause

authoring 校验维度集中在结构与体积（单职责、行数、重复、触发词），未校验「文案可执行性」（完成判据清晰度 × 需求强度）与「负载经济」（context/cognitive 双预算、no-op、sediment）——即「写什么/多大」有门禁，「怎么写才可被 agent 可靠执行」无纪律。

## 3.1 外部成熟实践

（全部经 2026-10-28 二次核查逐字确认，非转述；核查矩阵见 §8。）

**采纳**（有出处）：

| 杠杆 | 出处（writing-for-agents SKILL.md / SKILL-MECHANICS.md，raw fetch 2026-10-28） | 采纳什么 |
|---|---|---|
| 完成判据 clarity × demand | §Steps and completion criteria（"A vague bound invites premature completion"；"The strongest criteria are both checkable and exhaustive"） | 步骤收口判据双属性 + 防提前完成机制（后续步骤可见性提供拉力，判据清晰度提供阻力） |
| 信息层级三级阶梯 + branching 取舍 + co-location + sprawl | §Information hierarchy（"Branching is the cleanest disclosure test: inline what every branch needs, and push behind a pointer what only some branches reach"） | 结构性放置判据，补纯阈值启发式之缺；区分散落（scattering）与重复（duplication） |
| 剪枝：no-op 模型相对判据 / environment-as-cache / sediment | §Pruning（"settle it by running the document, not by debate"；重述环境的文档是 cache，只在查询昂贵时值得） | 语料瘦身与防膨胀纪律 |
| leading words + negation 失败模式 | §Leading words（"a made-up word recruits no priors"；"Prompt the positive"） | 写作杠杆 + 禁令改写纪律 |
| 两条调用边角规则 | SKILL-MECHANICS.md（"model-invocation always includes user reach"；invocation-cut splitting："independent reach has to be worth it"） | invocation 权衡表补不对称性；按 leading word 触发价值的拆分判据 |

**不采纳**（理由）：

| 不采纳 | 理由 |
|---|---|
| 其 TDD / 压力测试机制 | 不存在（SKILL.md + SKILL-MECHANICS.md 全文核对无测试性内容，2026-10-28）；本仓已有更强的 TDD-driven authoring（design.md），保留 |
| AGENTS.md/CLAUDE.md 双包与 harness 特定元数据（agents/openai.yaml） | 本系统单一 AGENTS.md 体系 + aic 命令层，harness 约定不同 |
| user-invoked 共享引用外推规则照搬 | **条件规则**（修正 A）：本仓 user-invoked 技能仅 1 个（index-project），规则需 ≥2 才适用；登记条件，不当前落地 |
| 尺寸门禁重复实现 | 本仓已有机器执行门禁（repo-lint `check_skill_size`，单文件 >1000 行）+ skill-author 编写预算，无需引入 |

**映射**：落 **skills/skill-author**（design.md 增补杠杆节 + SKILL.md 校验规则扩充 + workflow.md 同步）；治理语料写作规范联动仅以引用挂既有 standards（不在本提案展开，防范围扩大）；skills/ 不在语言门禁 Rule 3 扫描面（governance/rfc 限定），新节用英文与文件现状一致；零新工具。

## 3. Options

| 选项 | 内容 | 判定 |
|---|---|---|
| **O1（推荐）** | 增补式派生进 skill-author（design.md 杠杆节 + 校验规则 #11 + workflow 同步 + 调用边角两规则） | 缺口有自查审计背书；最小改动面；无新资产 |
| O2 | 独立新技能 writing-discipline/ | 无独立消费方（写作时由 skill-author 加载即可）——Evolution Principle：无消费者复杂度 |
| O3 | 不吸收 | 缺口已由 10-18 审计证实（78% 空判据），维持 = K7 类继续无治疗词汇 |

## 4. Recommendation

**O1**。三条独立证据链汇聚：①外部杠杆体系完整且逐字核实（§8-1~5）；②本仓自查审计独立证实同一缺口（§8-6，10-18 审计早于本次评估 10 天）；③leading word 技法在本仓语料已有成功先例（feedback-loop.md 的 `tight` / `goes red`，§8-9 修正 C）。

## 5. Proposed Changes

1. `skills/skill-author/design.md` 增补「Writing levers for agent-facing documents」节（英文）：completion criteria（clarity × demand / premature completion / post-completion pull）、information hierarchy ladder + branching disclosure test + co-location + sprawl、pruning（no-op 模型相对判据 / environment-as-cache / sediment）、leading words + negation 改写纪律。
2. `skills/skill-author/SKILL.md` 校验规则追加 **#11 completion-criteria check**：每阶段 Output 必须含可判定判据（产物 / 命令 / 数值至少其一），并引用新节。
3. `skills/skill-author/workflow.md` Stage 4（Generate）与 Stage 5（Validate）各加一步应用杠杆（生成时写判据；校验时跑 no-op 与判据检查）。
4. `skills/skill-author/design.md` invocation 节补两条边角规则：asymmetric reach + invocation-cut 拆分判据；user-invoked 共享引用外推登记为**条件规则**（触发：user-invoked 技能 ≥2，当前 1）。
5. 零新工具、零行数预算改动、零三方文件复制；anti-patterns.md 改写**不在本提案范围**（修正 B：其否定式占比 3/71，非痛点；治理语料禁令改写待 V3 观察契约验证后另行评估）。

## 6. Validation Plan

| # | 验收标准（可观察） |
|---|---|
| V1 | 修改后 language 门禁零新增告警（skills/ 描述区校验通过）；repo-lint `new 0` |
| V2 | check.py 全绿 |
| V3 | 观察契约（D-EFFECT 五字段）：Claim = 写作杠杆降低治理/技能语料空判据与膨胀复发；Metric = 维护期对新产出文档按杠杆抽检的空判据占比（口径与 10-18 基线一致：同句内无路径/命令/数值/产物名的启发式）；Baseline = 67/86 = 78%（E3：人工未逐条）；Window = 连续 2 个维护周期；Decision rule = 新产出抽检空判据占比显著下降（每次 ≤1 处）→ 保留；无改善 → 提案回评审。产出引用判据同 P106 W1（维护报告注明来源 + 当轮诊断日志佐证） |
| V4 | 本提案 §8 二次核查矩阵随提案留档，评审时逐条可溯源 |

## 7. Risks

| 风险 | 缓解 |
|---|---|
| 新增规则自身成 no-op / 自报禁令（K1 的自指讽刺） | 每条新规则自带可观测判据（自指要求）；V3 观察契约兜底 |
| 与五问 / Value-Burden / K1-K7 分类概念重叠 | design.md 增补节写明分工：五问 = 单次运行质量；Value-Burden = 存量去留；K1-K7 = 负约束分类；本节 = 写作层杠杆 |
| 翻译损耗 | leading word 术语保留英文原文（tight / red / pointer / ladder） |

## 8. 二次核查记录（2026-10-28，用户要求；一手来源逐条取证，不采信转述）

| # | 主张 | 来源 | 结论 |
|---|---|---|---|
| 1 | completion criteria 杠杆存在且要点属实 | writing-for-agents SKILL.md（raw fetch 2026-10-28） | ✅ 逐字确认 |
| 2 | 信息层级阶梯 / co-location / sprawl | 同上 | ✅ 逐字确认 |
| 3 | pruning 三纪律（no-op / environment-as-cache / sediment） | 同上 | ✅ 逐字确认 |
| 4 | leading words + negation 失败模式 | 同上 | ✅ 逐字确认 |
| 5 | SKILL-MECHANICS 规则（asymmetric reach / invocation-cut） | SKILL-MECHANICS.md（raw fetch 2026-10-28） | ✅ |
| 6 | 内部缺口证据（78% 空判据 / 74 文件 8,727 行 / K7） | `reports/maintenance/MAINTENANCE-2026-10-18.md` L18 / L144 / L162 / L168 | ✅ + **证据强度限定**：启发式口径、人工复核未逐条（E3），引用须保留限定 |
| 7 | 「我们确有 user-invoked 技能并存」 | skills/**/SKILL.md 全量 grep `disable-model-invocation` | ⚠️ **修正 A**：仅 1 个（index-project），原表述有误；SKILL-MECHANICS 共享引用外推规则降级为条件规则 |
| 8 | 「anti-patterns.md 是否定式清单」 | anti-patterns.md 条目取证：71 条目，否定式开头仅 3 | ⚠️ **修正 B**：主张不成立；negation 杠杆内部证据改锚 10-18 审计 K1（自报禁令）/ 负约束七类 |
| 9 | 「leading word 本仓先例为 red-capable」 | `skills/bugfix/feedback-loop.md` L19-20 / L38 | ⚠️ **修正 C**：本仓用词为 **tight / goes red**；red-capable 是上游 diagnosing-bugs 原文用词 |
| 10 | 尺寸门禁机器执行 | `tools/repo-lint.py` L315 `check_skill_size`（单文件 >1000 行） | ✅ |
| 11 | TDD / 配置纪律 / 库治理为本仓独有 | design.md + SKILL.md 全文 vs writing-for-agents 两文件全文 | ✅ |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-10-28 |

---

## Implementation Record (待实施授权后追加)

未开始。立项获批 ≠ 实施授权；实施须在 Review Log Approved 后单独授予（四段纪律同 P105-P107）。
