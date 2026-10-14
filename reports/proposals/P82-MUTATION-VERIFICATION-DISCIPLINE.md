# Change Proposal: P82 — 变异验证纳入质量纪律（接线层零覆盖缺口）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Standards（质量纪律增补）+ Skill（验证策略增补） |
| Author | AI Maintainer |
| Created | 2026-10-13 |
| Reference | `logs/ops-handover-20261013.md` §4 建议 1（真实项目运维交接，本仓 git 外）；`governance/standards/common/task-quality-checklist.md`；本 run 实测 grep 核验 |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 事实：5 项关键不变量做变异验证，3 项零覆盖且测试全绿

`logs/ops-handover-20261013.md` §4 建议 1 记录：变更 `202610-public-security-storage-no-ai-parse-optimization`
的 T-022 对 5 项关键不变量做变异验证（改坏代码，看测试是否失败）：

| 变异 | 原单测结果 |
|---|---|
| `selectFileSwitchingCandidates` 去掉 `file_type='OTHER'` 条件 | **全绿（无感）** |
| 判型被内联退回 `contentType` | **全绿（无感）** |
| `batchInsertItems` 去掉 `file_type` 列 | **全绿（无感）** |

三项共性：**都发生在 SQL / 接线层**，而单测的 mapper 与 entity 均被 mock。

该缺陷已在生产暴露 —— T-023（VOD 源媒资未被清理）即「引用校验在中央库查企业分库表，
异常废掉整段清理」的线上问题，属同一「接线层未被真实覆盖」族。

### 1.2 本仓现状核实：纪律中不存在变异验证

```
grep -rl "变异\|mutation" governance/standards/ skills/   →  （空）
```

`governance/standards/common/task-quality-checklist.md` 存在但无任何变异验证要求。
即：**「测试全绿」在本仓被当作测试有效的证据，而没有任何环节质疑这一等价关系。**

### 1.3 能力不对称（本提案最重要的一节）

本仓**对自己的门禁**长期使用变异取证，且已形成成熟方法论：

- P79 附二 `format-check` Result Contract：**Failure-Proof 7/7 变异全被捕获**，
  其中「破坏 6 首轮未被捕获，暴露真实测试缺口」
- P79 附三 `format-jdt-c2`：**8/8 变异全被捕获**，其中「破坏 6 首轮未被捕获，暴露 wrapper
  失败路径无任何测试」
- 两处均记录了同一条教训：「**单测全绿与变异全挂都不足以单独作为证据，必须与源文件指纹三者互证**」

而同一套方法论**对业务代码从未使用**。业务侧的实际状况是：1157 个 CLI 回归单测、
零变异验证、mock 密集（与 T-022 同构）。

> **这才是问题的本体**：我们把「测试全绿 ≠ 测试有效」这个结论，在自己的门禁上验证了三次，
> 却在日常交付的业务代码上默认它成立。

---

## 2. Root-Cause

**根因一（覆盖模型错位）**：测试分层按「类/方法」组织，而缺陷发生在「SQL 文本 /
mapper 参数 / 判型分支」这类**接线层**。当 mapper 与 entity 被 mock，接线层在测试中
根本不存在 —— 不是断言写错，是被测对象缺失。

**根因二（证据标准缺位）**：`task-quality-checklist.md` 与 develop 验证门禁把
「单测全绿」当作完成证据，无第二类证据要求。而本仓在门禁侧已经证明单测全绿是不够的。

**根因三（方法已有、范围未推广）**：变异取证的方法论与失败取证经验都在 P79 里，
但从未被提升为 standards 层的通用要求 —— 它被当作「P79 实施过程的验证手段」，
而非「系统级质量纪律」。这是典型的**知识未跨提案沉淀**（与 P71 知识生命周期同源问题，
但此处是已实施提案的经验未外溢）。

---

## 3. Options

| 选项 | 内容 | 成本 | 收益 | 风险 |
|---|---|---|---|---|
| **A（推荐）** | 定向强制 + 接线层断言模板：对**新增状态机状态 / 新增扫描查询 / 新增判型与分类逻辑**强制变异验证；纯逻辑改动豁免。checklist 附接线层断言范式（即已落地的 `MapperXml*GuardTest` 模式） | 中（改 standards + skill，判定规则本身需可操作） | 直接堵住本次缺口 | 判定「什么算新增状态机状态」需一次定义，否则变成自由裁量 |
| **B** | 泛化强制：所有新增逻辑都做变异验证 | 极高（每卡成本翻倍，且多数改动不值得） | 覆盖最全 | **不可持续**，必然被绕过 —— 与 P81 揭示的「门禁天天红就有人绕过」同因 |
| **C** | 不改纪律，仅把接线层断言写成 checklist 条目（照搬已落地的 3 个 Guard 测试模式） | 最低 | 成本最低，直接可用 | 只治接线层，不覆盖「判型/分类」这类纯代码缺陷（本次 3 项中第 2 项正是纯代码判型） |
| **D** | 自查优先：先量化本仓 1157 个测试的变异盲区，用数据决定要不要立规 | 中（需要抽样方法） | 避免「给别人开药方而自己没病检」 | **可能无限期搁置** —— 需同时限时，否则变成不做 |
| **E（新增）** | **改变测试分层本身**：不再 mock mapper/entity，改用轻量真实库（内存库 / Testcontainers）跑接线层 | 高（引入测试基建） | 直击根因，**这是成熟实践的首选答案** | 基建成本与 CI 时长上升；Java 侧落地路径需先验 |

---

## 3.1 外部成熟实践（调研结论，避免闭门造车）

> 本节先于选项结论。**采用什么、不采用什么、为什么**，均给出外部依据；
> 「不采用」的部分与「采用」同等重要 —— 盲从成熟方案在本仓同样是风险。

### 3.1.1 本问题在工业界是已知现象，不是孤例

| 来源 | 关键结论 | 对我们的意义 |
|---|---|---|
| **Facebook / ICSE-SEIP 2021**《What It Would Take to Use Mutation Testing in Industry》(Beller et al.) | 15,000+ 变异体中**过半存活于其「单元+集成+系统」三层严格测试套件**；26 名开发者案例中 **除 2 人外全部认为该变异暴露了测试缺失**，其中约半数会真的去补测试 | 交接日志发现的「零覆盖且全绿」**不是个案**，是工业界普遍现象。用它立规有充分先例 |
| 同上 | 全量变异在工业规模下不可行；工业系统**不计算变异充分度**，而是**每次呈现极少数变异作为具体测试目标** | 我们的纪律形态应是「**逐个变异 → 看测试是否失败 → 补测试**」，**不是**「算一个变异分数并设阈值」 |

### 3.1.2 我们的「定向 + 仅新增」是行业既有技术，不是妥协

| 来源 | 技术名 | 结论 |
|---|---|---|
| **ICSE 2022**《Prioritizing Mutants to Guide Mutation Testing》(Kaufman et al.) | 「**已知工业应用中没有任何一个使用、甚至计算变异充分度**」，而是迭代呈现极少变异作为具体测试目标；关键是**挑出少量有用变异**而非全跑 | 支撑「不设分数门槛、只跑关键不变量」 |
| Cachia et al.（SLR 引述） | **incremental mutation testing —— 只测新修改的代码** | **与我们的「仅新增改动强制」几乎同构** —— 这是有名字的成熟技术，不需要为「为什么不全跑」辩解 |
| Mathur → Offutt 的 **selective / N-selective mutation** | 2-selective：变异分数 99.99%，变异体减少 24%；**6-selective：分数 88.71%，变异体减少 60%** | 成本可砍 60% 而有效性损失有限 → 定向范围是**成本可控的定向要求**，不是全面加码 |

### 3.1.3 反面依据：不要盲从 PIT

| 来源 | 结论 |
|---|---|
| **ICST 2017**《Assessing and Improving the Mutation Testing Practice of PIT》(Laurent et al.) | PIT 的**默认变异算子集过于宽松、更易被杀死**，对 35%–70% 的被研究类，其默认算子得出的测试得分**统计上更低**；扩展算子比 PIT 默认集有效 **+23%**。作者结论：**这引发了对使用 PIT 的变异实验之**有效性的**严重质疑** |

→ **不引入 PIT（或任何框架）作为本提案的落地路径**，理由从「成本超出范围」升级为
**「默认算子集本身的有效性存在学术质疑」**。我们采用**人工挑选关键不变量**的方式，
恰好绕开了「依赖工具默认算子」这个已被证伪的风险。

### 3.1.4 关于 mock ORM / mapper：成熟共识反对，真实库才是首选

这是本次调研**推翻我原方案**的一节。原 C 选项主张「用 SQL 文本断言替代 mock 断言」，
但成熟实践的首选答案是更上游的：

| 来源 | 结论 |
|---|---|
| **Martin Fowler**《Self Testing Code》 | 「覆盖率作为**测试有多好**的数字化陈述**几乎无用**」→ 我们不能把「变异分数」变成下一个虚荣指标 |
| Fowler《Mocks Aren't Stubs》(2007) | 基于交互的 mock 断言在真实行为未被覆盖时给出**虚假信心** —— 正是 T-022 的形态 |
| Software Engineering SE / c2.com 社区共识 | mock ORM/数据库层基本无用：「ORM 与数据库紧密绑定，重点**恰恰在于查询是否正确**」；「mock DB 层本质上等于自己写一个 JDBC driver」；推荐**轻量真实库**（如 HypersonicSQL，或在测试 setup 中建 schema） |

→ 因此**新增选项 E**：根治方向是**不在该层使用 mock**，而非「更聪明地写 mock 断言」。
SQL 文本断言（`MapperXml*GuardTest` 模式）**降级为备选**：仅在团队无法引入测试库时使用。

### 3.1.5 明确不采纳

| 不采纳 | 理由 |
|---|---|
| PIT / mutmut / Stryker 等框架 | 3.1.3 默认算子有效性受质疑；且引入依赖与 CI 时长成本超出本提案 |
| 变异分数 / 变异充分度作为门禁阈值 | 3.1.1 + ICSE 2022：工业界无此实践；换成一个新指标是**从一个虚荣指标换到另一个**（Fowler 覆盖率警告） |
| 代码覆盖率指标 | 同上。本仓当前无覆盖率指标，**不应因本次改动引入** |
| 全量变异 | 3.1.2 成本数据；Facebook 明确不可行 |

---

## 4. Recommendation

**采纳 A + E。** **A 立即启动，不以 D 为前置**；D 独立推进且结论**只扩不缩**。
E 分两步走（先 SQL 断言止血，再评估真实库基建）；否决 B、C 单独作为终局方案；不引入任何变异测试框架。

**A 与 D 回答的是两个不同问题** —— 这一点是 2026-10-13 复核后的关键修正：

| | 回答的问题 | 证据状态 |
|---|---|---|
| **A** | 业务侧要不要做定向变异验证？ | **已证实**（T-022 三项零覆盖 + T-023 线上问题）—— 不需要 D 背书 |
| **D** | 我们自己的范围是不是还不够宽？ | 待查 —— 只影响 A 的**宽度**，不影响 A 的**有无** |

因此让 D 挡在 A 前面，等于用一个待办卡住一个已证实的动作。

理由：

1. **A 的定向范围有证据支撑，且有行业技术背书**。T-022 三项零覆盖全落在「状态机 / 扫描查询 /
   判型分类」三类；§3.1.2 证明「只测新修改代码 + 只跑关键不变量」是成熟技术（incremental /
   selective mutation），**成本可控**，不是妥协。
2. **B 否决**：全量变异在工业规模已被明确否证（Facebook 15,000+ 变异过半存活、
   规模上不可行）。且成本失控的门禁必然被绕过 —— 与 P81 揭示的
   「门禁天天红 → 有人绕过 → 纪律作废」同因。
3. **C 单独不足**（§3.1.4）：本次 3 项零覆盖中「判型被内联退回 `contentType`」是**纯代码缺陷**，
   SQL 断言范式捕获不到。且 mock 断言本身就是成熟实践反对的对象。
4. **E 是根因方向，但成本高**。故两步：本次先用 C 的 SQL 断言范式**止血**（成本低、
   已在 T-022 落地、可直接复用），**真实库基建的可行性另评**（不塞进本提案，避免提案膨胀）。
5. **D 独立推进，且设一条不可协商的边界**：

   > **D 的结论只能扩大 A 的范围，不能把 A 缩到低于 handover 已证明的基线。**

   无此边界，D 会被当作「我们查过了、没问题」的挡箭牌 —— 这正是 R3「只治别人不治自己」
   的失效路径。限时 **2 周**约束的是「**得出结论**」，不是「开始」。
6. **A 必须与 P79 的教训绑定**：变异取证的三者互证原则（源文件指纹 / 变异是否真被加载 /
   测试结果）必须写进 checklist，否则会重演 P79 附二记录的「假验证」——
   `__pycache__` 按秒级 mtime 误判缓存有效，导致源文件未变却报失败。
7. **不设分数门槛**（§3.1.5）：纪律要求是「变异是否被捕获」，**不是**「变异分数达到 X%」。
   这一条必须写进 standards，否则实施时大概率退化为设阈值。

---

## 5. Proposed Changes

### 5.1 `governance/standards/common/task-quality-checklist.md`（Standards 层）

新增一节「接线层与变异验证」：

1. **不 mock 数据层**：涉及 mapper / SQL / 判型分支的测试**不得以 mock 作为唯一手段**
   （外部依据见 §3.1.4：成熟实践共识认为 mock ORM/DB 层基本无用，重点恰在查询是否正确）。
   首选**轻量真实库**；暂不具备条件时，用 SQL 文本 / 落库行为断言**过渡**
   （范式取自已落地的 `MapperXmlOrigSnapshotGuardTest` / `MapperXmlOtherBranchGuardTest` /
   `testSubmit_PersistsFileTypeAtInsert`）。
2. **定向变异验证义务**：新增状态机状态 / 新增扫描查询 / 新增判型与分类逻辑 →
   **必须**做一次变异验证并记录结果；纯逻辑改动豁免。
   （对应成熟技术 incremental / selective mutation testing，§3.1.2）
3. **不设分数门槛**：纪律要求是「**该变异是否被测试捕获**」，**不是**「变异分数达到 X%」。
   工业界无计算变异充分度的实践（§3.1.1 ICSE 2022），设阈值即引入新的虚荣指标
   （Fowler 对覆盖率的同一警告）。
4. **三者互证纪律**：变异取证前须校验源文件指纹、确认改动真被加载（清缓存），
   避免 P79 附二记录的假验证。
5. **失败即阻塞**：变异未被测试捕获时，视为测试缺口，须补测试而非标注豁免。
6. **不引入变异测试框架**（§3.1.3 PIT 默认算子有效性受学术质疑）—— 人工挑选关键不变量。

### 5.2 `skills/implement/`（Skill 层）

- 验证策略增补：Stage 6 Validation 增加「本次改动是否命中定向变异验证范围」的判定；
  命中则执行变异验证并把结果写入完成报告的验证节。
- **不新增 runtime Phase** —— 属实现知识，不属执行生命周期，避免越过
  AI_DEVELOPMENT_CONTRACT 的分层边界。

### 5.3 本仓自查（对应选项 D，独立推进，限时 2 周）

**与 A 解耦**：D 不阻塞 A。限时约束的是「得出结论」，不是「开始」。

**第一步已确定（2026-10-13 复核，成本降数量级）**：

原设想「抽样变异 → 测盲区」，成本为 N×M 次实验。复核发现**存在成本低得多的等价第一步**：

> 对 `tools/checks/` 下 **15 项 check 逐项做「禁用 / 改坏 → 相关测试是否失败」验证**。

理由：本 run 实测 15 项 check 在 `cli/tests/` 中**均有引用**（workflow 23 处 / menu 14 /
memory 4 / task_card 3 / secret_scan 3 / phase_contract 2 / protected_paths 2 / adr 2 /
bugfix_modes 2 / config_yaml 1 / jdt_ignore 1 / misc 1 / reports_scope 1 / source_scope 1 /
tests_collected 1）—— 但**「有引用」不等于「禁用后会失败」**，这与 T-022 中
「单测存在但改坏代码仍全绿」是**同一形态的盲区**。成本 ≈ 15 次实验，而非 N×M 次。

- 第二步（在第一步结论之后）：从覆盖度盘点转入变异抽样，范围依第一步结论裁定。
- 产出：门禁自检覆盖度报告 + 变异盲区自查报告（若有必要）+ 依结果对本提案范围的调整建议。
- **边界（不可协商）**：本仓自查**只能扩大**本提案范围，**不得**把范围缩到低于
  handover 已证明的基线（§4 理由 5）。
- **对称义务**：若自查发现同类缺口，按同一纪律处理 —— 本仓不因「给自己开药方」而豁免。

### 5.4 非目标

- 不引入变异测试框架/工具（PIT 等）—— 成本与依赖超出本提案范围。
- 不对历史卡做回溯变异验证。
- 不改变 runtime 阶段结构、不新增门禁项。

---

## 6. Validation Plan

| # | 项 | 判据 |
|---|---|---|
| V1 | 提案门禁 | `check.py` PASS；`proposal-audit` Status/索引一致 |
| V2 | checklist 改动可操作 | 定向范围能被第二人独立判定「我的改动命中了吗」，不需问提案作者 |
| V3 | 接线层范式可用 | 以 T-022 已落地的 3 个 Guard 测试为样本，checklist 条目能覆盖其共性 |
| V4 | 自查可执行 | D 的抽样方法能在 2 周内产出结论；**不能**退化为无限期调研 |
| V5 | 不越层 | `skills/implement/` 改动限于验证策略；runtime 零改动 |

---

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | **变成自由裁量** —— 「新增状态机状态/判型分类」边界模糊，实际执行时各卡各判 | 5.1 给判定示例；V2 以「第二人可独立判定」为准；边界不清时从严（先执行再申诉） |
| R2 | **变异验证被形式化** —— 做了但没认真做，或只做等长变异 | 绑定 P79 三者互证；记录变异内容而非仅结论 |
| R3 | **只治别人不治自己** | 5.3 自查与对称义务；限时避免搁置 |
| R4 | 成本上升拖慢日常交付 | 定向范围 + 纯逻辑豁免；不接受 B 的泛化 |
| R5 | 与既有 checklist 条目重复或冲突 | 实施时先读现文件，避免第二套真源 |

---

## Review Log

| 日期 | 裁定 | 说明 |
|---|---|---|
| 2026-10-13 | **Proposed** | 来源为运维交接日志 §4 建议 1；经 sizing triage 判定属 standards + skill 变更，走提案路径（非 L1 就地修）。 |
| User (AI Maintainer operator) | **Approved（实施 P42/P82 中的 P82）** | 2026-10-14 |
| 2026-10-13 | **A/D 解耦裁定** | **裁定：A 立即启动，不以 D 为前置**。理由：二者回答不同问题 —— A 回答「业务侧要不要做」（已由 T-022 三项零覆盖 + T-023 线上问题**证实**），D 回答「我们的范围够不够宽」（只影响宽度不影响有无）。**D 设不可协商边界：结论只能扩大 A 的范围，不得缩到低于 handover 已证明的基线** —— 否则 D 会沦为「查过了没问题」的挡箭牌。限时 2 周约束的是「**得出结论**」而非「开始」。**D 第一步已降级**为「15 项 check 逐项做禁用/改坏 → 测试是否失败」验证（成本 ≈15 次 vs 抽样变异 N×M），因实测 15 项 check 在 cli/tests 中均有引用但「有引用≠禁用后会失败」与 T-022 是同一形态盲区 |

## Implementation Progress (2026-10-14)

The user approved implementation. §§5.1–5.2 were applied to the task-quality checklist and implement validation skill. The §5.3 self-audit was widened to the 16 current `tools/checks/` modules; an uncovered mutation in `misc.check_tuple_return_arity` led to three direct positive/negative/nested-return tests. Targeted baseline: 240 tests passed (2 skipped); mutation audit: 16/16 disabled checks were detected.

**V1 closure verified (2026-10-14)**: a fresh `HOME=/tmp/p82-validation-home GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.quotePath GIT_CONFIG_VALUE_0=false python3 tools/check.py` run from an independent writable copy exited 0: 1204 CLI tests passed (4 skipped), with only two existing proposal/action-item warnings. The earlier E5 was caused by the test subprocess resolving a symlinked source tree back to the protected repository build directory; the isolated copy fixed that path. The remaining initial test failure depended on Git's `core.quotePath` setting, so the verification process explicitly matched the machine setting without changing repository or global configuration. Status is **Implemented**.

## Implementation Record (2026-10-14)

- `governance/standards/common/task-quality-checklist.md`: added targeted mutation evidence and wiring-layer assertions to the task quality rules.
- `skills/implement/validation.md`: added the corresponding targeted mutation verification procedure.
- `cli/tests/test_r4_tool_consistency.py`: added positive, negative, and nested tuple-return coverage after the self-audit found a surviving mutation in `misc.check_tuple_return_arity`.
- Self-audit: all 16 current `tools/checks/` modules were mutation-probed and detected by tests (16/16); focused suite 240 passed, 2 skipped.
- V1: independent writable-copy `tools/check.py` passed with exit 0; 1204 CLI tests, 4 skipped; 2 warnings are existing open proposals/action items. The verification environment isolated HOME/JDT build-dir and explicitly matched `core.quotePath=false`; no system gate or global configuration was modified.
- Scope: A was implemented and D self-audit completed. The audit found and closed one uncovered tuple-return branch. No mutation framework, score threshold, workflow/runtime change, or historical-card backfill was introduced.
