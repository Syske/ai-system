# Change Proposal: P113 — Skill 内容质量三维度规范吸收（darwin-skill H1：失败路径 / 约束明确性 / 操作边界）

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural（RFC-0002 规范增补 §1.9 + quality-gates Gate 5 检查项增补 + skill-author/checklists.md 操作项增补；**零新工具 / 零自动化检查 / 零新资产 / 零存量技能改写**） |
| Author | AI Maintainer |
| Created | 2026-11-04 |
| Reference | 用户 2026-11-04 指令（按 skill-source 评估 H1 编制正式提案，仅限 A/B/C 三维度）；来源评估 `reports/skill-sources/skill-source-2026-11-04-darwin-skill/skill-source-report.md` §五 H1；外部依据 SkillLens（arXiv 2605.23899） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 背景与来源

用户于 2026-11-04 完成三方来源 `alchaincyf/darwin-skill` 的评估（`reports/skill-sources/skill-source-2026-11-04-darwin-skill/skill-source-report.md`）。该报告把来源分解为 9 个能力单元，判定其中 H1「meta-skill 三个内容维度」为高价值（填补真实缺口、方法论可吸收、落点成本低），H2/M1-M3/L1-L4 为不吸收或待触发。

本提案只承接 **H1**，且只承接其**三个内容维度**，其余一概不引入（见 §9 非目标）。

### 1.2 来源能力摘要与本次吸收边界

来源 H1 的三个维度（〔S〕来源事实，`SKILL.md` 519 行快照 `8a8b662`）：

| 来源维度 | 来源原表述要点 | 本次吸收 | 本次**不**吸收 |
|---|---|---|---|
| dim3 失败模式编码 | skill 必须显式写「如果 X 失败 → Y」；只写正向流程扣分 | 要求「失败路径必须有处理」，按能力/风险分级 | 扣分制、9 维评分、dim 编号、强制"完整异常清单" |
| dim5 可执行具体性 | 禁止「建议/可以考虑/根据情况」等软化措辞，≥3 处扣分 | 要求「强制约束可判定 + 条件性语句写明条件 + 分支写明依据」 | **通用禁词表**、**词频统计**、**软化词正则 / repo-lint 检查** |
| dim9 反例与黑名单 | skill 必须有独立「绝对不要做什么」章节，列禁 rm / reset --hard / force push | 要求「有写/删/Git/部署/外部系统能力的 skill 声明操作边界」 | **强制独立黑名单章节**、**每个 skill 重复维护统一黑名单**、黑名单条目本身 |

判定依据：来源的**方法论内核**（三条维度各自对一个真实失败面）可采纳；来源的**执行形态**（评分、禁词计数、强制章节）恰恰是本仓已有教训所禁止的（见 §3.1 不采纳）。

---

## 2. Root-Cause

### 2.1 逐维度现状核查（〔A〕AIC 实现事实，逐条读原文，不以字面 grep 代替语义判断）

> 证据标签：〔S〕来源事实 ·〔A〕AIC 当前实现事实 ·〔J〕分析判断 ·〔D〕拟议设计 ·〔P〕待裁定

| 维度 | 现有覆盖（实测原文） | 判定 | 真正缺什么 |
|---|---|---|---|
| **A 失败路径** | `rfc/RFC-0002:71-75` §1.7 Stop 要求「Normal completion (success) / Failure modes (**insufficient evidence, user cancel, unrecoverable error**)」；`RFC-0002:257` §6 与 `quality-gates.md:59` Gate 5 各有一行「Stopping conditions defined」 | **部分覆盖** | ① 只要求"存在终止条件"，不要求**每条可达失败路径有处理**；② 三类固定模式不随能力/风险变化；③ 无"必须停止并交还用户"作为一等分支；④ 无按 skill 能力（纯文本 / 写文件 / 外部系统）分级 |
| **B 约束明确性** | `RFC-0002:64-69` §1.6 要求"at least one stopping condition / delegation rule / scope-narrowing rule"；`skills/skill-author/design.md:118`「Conditional paths are explicit — not hidden in prose」（作者指引，非规范条款） | **部分覆盖（语义近邻，非等价）** | ① 无「强制约束须可判定」的规范要求；② 无「条件性建议须写明适用条件」；③ 无「分支须写明选择依据」；④ 全仓 MUST/SHOULD 大写规范词**无声明调用**（P94 已实测并裁定不采用 BCP 14） |
| **C 操作边界** | 全局已有：`AI_OPERATING_RULES.md:396-420` §Protected Paths/Destructive Operations（禁 `git clean -f*` / `reset --hard` / `rm -rf`，须 dry-run + 用户确认）；`AI_USER_RESPONSIBILITY_CONTRACT.md` D1-D5（用户所有决策）/E4（重复失败须停止升级）；`security-policy.md`（Secrets/Code/Prompts/Release）；`artifact-hygiene.md` Rule 5（未授权不得删除/覆盖） | **全局覆盖充分，逐 skill 覆盖为空白** | 无任何资产要求"**具备写/删/Git/部署/数据变更/外部系统能力的 skill** 声明其操作边界（禁止自动 / 须授权 / 须先验影响面 / 失败须停止上报）"。最近邻是 `skill-author/SKILL.md:83-84` 的 `## Configuration` 能力触发式声明约定（能力→必须声明），但对象是配置获取，不是操作边界 |

### 2.2 根因

`RFC-0002` 与 `quality-gates.md` 的内容检查集中在**结构与体量**（frontmatter、行数、重复、触发词、禁 Maven、绝对路径）。三项内容质量维度中，A 被压缩成一个"存在性"判据，B 从未进入规范层，C 只有全局兜底而无"能力即义务"的声明要求。因此现状是：**一个 skill 可以通过全部现有门禁，同时完全不说明"失败时怎么办""哪些操作它绝不自动做"。**

### 2.3 证据强度与限定（纠正上一轮报告的证据口径）

〔J〕上一轮报告曾以「`grep -rInE "建议|可以考虑|视情况|根据情况|灵活"` → 0 命中」作为 H1 缺口证据。**该证据只能支持"这三个字面在目标文件中不存在"，不能支持"三类语义要求完全缺失"**。本次核查改为逐条读原文：结论是 **A/B/C 均为"部分覆盖"而非"零覆盖"**（§2.1），缺口是「处理方式」与「适用范围/分级」，不是「从未提及」。这一口径修正直接影响本提案的设计——见 §5（不重写 §1.7、不推翻现有条款，只做**增补**）。

---

## 3.1 外部成熟实践（proposal-policy §1.2 MANDATORY）

### 采纳（有出处）

| 采纳项 | 出处 | 为什么适合本系统 |
|---|---|---|
| 三个内容维度本身（failure-mechanism encoding / actionable specificity / high-risk action blacklist） | SkillLens, *From Raw Experience to Skill Consumption: A Systematic Study of Model-Generated Agent Skills*, arXiv:2605.23899（Microsoft Research + 复旦 + 上交，2026-05-22）；代码 `github.com/microsoft/SkillLens`（含 `data/meta_skills/quality_rubric_3dim.md`）。论文自述三者为"validated dimensions"，"each individually raising better-rate above 64%"，成对判定准确率 46.4% → 73.8% | 三维度各自对应本仓可观察的失败面（无失败处理 / 约束含糊 / 破坏性操作无边界），且都是**文字层要求**，不引入工具或运行时依赖 |
| 按能力/风险分级而非一刀切 | 本仓既有同构先例更权威：`artifact-hygiene.md` Rule 2「Scale artifact detail to task complexity」；`skill-author/SKILL.md:83-84`「具备某能力的 skill **MUST** 作出某声明」的能力触发式约定 | 复用既有模式，避免新增"所有 skill 同一套要求"的过度治理 |

### 不采纳（理由须具体，不得写"不适合"）

| 不采纳 | 具体理由 |
|---|---|
| 9 维 100 分评分体系 / 扣分制（dim3 扣 ≥3 分等） | 来源自己在 v2.1 把绝对分降级为"仅 triage"，实测同一份未改文本换 judge 可掉 8.5 分；本仓 `REFLECTION_RULES` 已于 2026-10-18 **刻意删除**数值自评（190 次运行零使用 + 自我偏好偏差）。采纳会与本仓已作出的删除决策直接冲突 |
| 通用禁词表 / 软化词词频统计 / 软化词正则 lint | ① 中文治理语料中「建议/可考虑」在**非约束段落**正常出现（本提案自身即有），正则必然误报；② `quality-gates.md` 自设纪律「a gate that has never been observed to fail is indistinguishable from silently broken」——无法构造"只违反该规则"的负向夹具的检查不应入库；③ 用户本轮已明确排除 |
| 每个 skill 强制独立「绝对不要做什么」章节 | 与本仓单一事实源原则冲突：高风险操作禁令的权威在 `AI_OPERATING_RULES` §Protected Paths + `config/protected-paths.yaml`（P72）。逐 skill 复制会形成 N 份会漂移的副本 |
| 声明 RFC 2119 / BCP 14 | P94（Proposed）F4 已实测"全仓 `RFC 2119` 零命中"，并在 §待裁定 ② 裁定 **否（V1）**：「全仓大小写审计成本高、收益低；R3 已消歧解读」；P79 亦明确"不引入 MUST/SHOULD/MAY"。本提案不重开该裁定 |
| validation-gated 编辑循环 / hill climbing / git ratchet / results.tsv / 评分执行器 | 同源能力已于 2026-08-17 按 Value-Burden 归档（`reports/decisions/VALUE-BURDEN-DECISION-skill-optimizer-2026-08-17.md`：~10k 行服务零使用痕迹），归档前提（缺质量评测执行器）至今未变 |

### 映射（落到本系统哪一层、复用什么、受什么约束）

| 外部做法 | 本系统落点 | 复用 | 约束 |
|---|---|---|---|
| 三维度内容要求 | **RFC-0002 §1.9**（规范层，`SOURCE_OF_TRUTH` 优先级 2） | 既有 `§1.6/§1.7` 契约、`SOURCE_OF_TRUTH` 层级 | 只增补不改写；英文（`governance/`+`rfc/` 为英文区） |
| 检查要求 | **quality-gates.md Gate 5**（检查层） | 既有 Gate 表结构与严重度列 | 明示为**评审执行**，不做机器执行、不加 lint |
| 操作边界内容 | 引用 **`AI_OPERATING_RULES` §Protected Paths + `config/protected-paths.yaml` + `AI_USER_RESPONSIBILITY_CONTRACT` D1-D5/E4 + `artifact-hygiene.md` Rule 5** | 全部复用，不复制正文 | 单 skill 重复维护全局黑名单本身判为缺陷 |
| 操作指导 | **skill-author/checklists.md**（操作层） | 既有 Design/Validation 清单 | 该文件 ≤100 行（RFC-0002 §2.2）；skill-author 总行数已达 856（超 800 编写预算）→ 增补须 ≤10 行 |

### 三判据自检（proposal-policy §1.2.2）
1. **有出处** ✅ arXiv 2605.23899 + 官方代码仓 + 本仓既有先例（artifact-hygiene / Configuration 约定）。
2. **有取舍** ✅ 上表"不采纳"5 项，各有具体理由（冲突既有决策 / 无法构造负向夹具 / 单一事实源 / 已归档）。
3. **有映射** ✅ 上表逐项写明层与复用点，并写明前提：本仓有全局高风险规则与能力触发式声明先例——二者均实测存在。

---

## 3. Options

| 选项 | 内容 | 判定 |
|---|---|---|
| **O1（推荐）** | 三处最小增补：RFC-0002 新增 §1.9（规范）+ §6 一行指针 + quality-gates Gate 5 三行（检查）+ checklists.md 两项清单（操作），合计 ≈48 行 | 职责分层清晰、无重复正文、零新资产、零自动化 |
| O2 | 仅改 RFC-0002 §1.9，不动 quality-gates / checklists | 最小，但评审与作者两侧无操作抓手 → 规则大概率成为纸面条款（本仓已记录同类失效：`quality-gates.md` §"Writing a Gate That Can Be Proven to Fail"） |
| O3 | 新建独立标准 `governance/standards/common/skill-content-quality.md` | 否决：违反"已有资产能承载则优先扩展"；且需 `standards-loader.md` 接线，新增常驻加载面（CONTEXT_LOADING 预算） |
| O4 | 不吸收（维持现状） | 否决：§2.1 已实测三项均为"部分覆盖/空白"，且 A 的空白有可观察后果（skill 通过全部门禁仍无失败处理） |

---

## 4. Recommendation

**O1**。理由：三个维度分别落在**规范 → 检查 → 操作**三层，各自只写自己那一层的话（规范写"要求什么"，检查写"查什么"，清单写"怎么自查"），正文只在 RFC-0002 出现一次；其余两处只做**指针 + 可判问题**，满足"三处不得重复维护完整规则正文"。同时因为**零 lint、零新工具、零存量改写**，负担可控（§7 负担表）。

---

## 5. Proposed Changes

### 5.0 职责分层（先定边界，再定内容）

| 资产 | 唯一职责 | 本提案在其中写什么 | 明确不写什么 |
|---|---|---|---|
| `rfc/RFC-0002-skill-specification.md` | **规范要求**（what must be true） | 新增 §1.9 全文（含能力分级表、失败路径表、约束形式条款、操作边界表）；§6 表加 1 行指针 | 不写检查方法、不写自查问题、不复述全局黑名单 |
| `governance/policies/quality-gates.md` | **检查要求**（what a reviewer/linter looks at） | Gate 5 加 3 行 + 1 行执行性质说明 | 不写规则正文（只引用 §1.9.x）、不新增 lint、不写操作步骤 |
| `skills/skill-author/checklists.md` | **操作指导**（how an author self-checks） | Design 清单 +1 项、Validation 清单 +2 项 | 不写规范正文、不复制失败路径表 |
| `governance/review-standard.md` §2 | 评审者核对清单 | **本提案不改**（列入 §11 决策事项 Q2） | — |

### 5.1 拟议条款正文（RFC-0002 新增 §1.9，英文，置于 §1.8 之后）

> 〔D〕拟议设计，**未生效**；逐字落盘时以此为准。

```markdown
### 1.9 Content Quality Requirements (capability-proportional)

These requirements apply to every Skill, but **not equally**. §1.9.1 assigns each
Skill a capability class; each later subsection applies only to the classes named.

Applicability: this section binds a Skill when that Skill is **created or materially
modified** after this section takes effect. Existing Skills are not re-validated by
it, and no retroactive rewrite is implied.

#### 1.9.1 Capability Class

| Class | Operations the Skill actually performs | Typical examples |
|---|---|---|
| **T — Text** | reads its input, produces analysis/text; writes nothing outside the reply | review, grilling, task-splitter |
| **M — Mutating (local)** | creates or modifies files or artifacts in a workspace or project repository | implement, bugfix, spec-updater |
| **X — External / irreversible** | VCS writes, deploys, data mutation, or calls to external systems | mr-feedback, repo-ensure |

Rules:
- Classify by the operations actually performed, **including scripts the Skill runs**.
- When two classes describe the same act, the higher class applies.
- The declaration lives in the Skill body (Decision Rules or Stop). It MUST NOT be
  added to frontmatter — §3 rejects unknown keys and this section adds none.

#### 1.9.2 Failure-Path Coverage (extends §1.7; does not replace it)

§1.7 requires an explicit termination condition. This subsection requires a stated
**handling** for the failure paths the Skill's class makes reachable.

| Class | Failure paths that MUST be handled |
|---|---|
| T | input insufficient or ambiguous; conclusion unreachable with available evidence; user cancels |
| M | all of T, plus: write target is protected or conflicting; change written but validation fails; partial write |
| X | all of M, plus: irreversible action requested without authorization; external call fails or returns partial success; operation would exceed its declared blast radius |

A handling is either (a) a stated action (retry / narrow scope / revert / stop), or
(b) a pointer to the file that owns the rule (`AI_OPERATING_RULES` §Protected Paths,
`AI_USER_RESPONSIBILITY_CONTRACT` D9/E4, `ATTENTION_MANAGEMENT`). Restating an owned
rule is not required and is discouraged.

Where the failure is user-decidable (D1-D5), the handling MUST be "stop and return
the decision to the user".

**A Skill is not required to enumerate every conceivable exception** — only the
paths its class makes reachable.

#### 1.9.3 Mandatory-Constraint Form

A constraint that binds execution states exactly one of three semantics: obligation,
prohibition, or conditional (condition → action). In addition:

- A conditional requirement names the condition under which it applies.
- A branch states the basis on which the branch is chosen.
- A vague qualifier may accompany a stated rule; it MUST NOT be the rule.

ai-system does **not** declare RFC 2119 / BCP 14, and this subsection does not
introduce it: an undeclared modal verb reads as an ordinary modal verb, and binding
strength comes from the position of the containing contract (SOURCE_OF_TRUTH). No
forbidden-word list, word counting, or static check is implied by this subsection.

#### 1.9.4 Operation Boundary (class M and X only)

A Skill of class M or X declares, in its own body, the following four items and
nothing more:

| Must declare | Meaning |
|---|---|
| Never automatic | operations the Skill will not perform unless explicitly asked |
| Authorization required | operations that need an explicit user decision before execution |
| Verify impact before executing | operations whose scope must be read back / reported before acting |
| Stop and report on failure | operations that, on failure, must stop and report rather than retry |

The declaration states only what is **specific to this Skill's capability**. It MUST
NOT restate workspace-wide prohibitions — those are owned by
`AI_OPERATING_RULES` §Protected Paths (+ `config/protected-paths.yaml`),
`AI_USER_RESPONSIBILITY_CONTRACT` D1-D5 / E4, `security-policy.md`, and
`standards/common/artifact-hygiene.md` Rule 5. A per-Skill duplicate blacklist is a
**defect, not compliance**.

A class T Skill declares "no operation boundary (class T)" and is complete.
```

RFC-0002 §6 表新增 1 行（指针，不复述）：

```markdown
| Content quality (§1.9) | Class declared; requirements of §1.9.2-§1.9.4 satisfied for that class |
```

### 5.2 适用范围与例外（四条，明确写进 §1.9）

| 情形 | 处理 |
|---|---|
| 纯文本/分析型 skill（class T） | 只需处理 T 行失败路径 + 声明"no operation boundary"；不要求操作边界表 |
| 具备写/删/Git/部署/数据变更/外部系统能力的 skill（M/X） | 须处理对应行的失败路径 + 声明四类操作边界 |
| 已有等价表述的 skill | 表述等价即可，不要求采用本节的标题与措辞——本提案**不规定格式**，只规定内容覆盖 |
| 存量 40 个 skill | **不追溯**（见 §11 Q3 与 §10 S1）；仅在 skill 被实质修改时适用 |

### 5.3 拟修改文件与具体修改意图

| # | 文件 | 修改意图 | 预算 | 为什么落这里（而不是别处） |
|---|---|---|---|---|
| 1 | `rfc/RFC-0002-skill-specification.md` | 新增 §1.9（≈44 行，含表）；§6 表 +1 行 | +45 | 规范层单一权威；`SOURCE_OF_TRUTH` 中 Specification 高于 Skill/Checklist |
| 2 | `governance/policies/quality-gates.md` | Gate 5 新增 3 行检查项（各引用 §1.9.x，不复述）+ 1 行说明"以下三项为评审执行、无 lint" | +5 | 该文件自述职责即"gates ... enforced by repo-lint **and by the repository-governor Skill**"——评审类检查在此有合法位置 |
| 3 | `skills/skill-author/checklists.md` | Design 清单 +1（能力分级）；Validation 清单 +2（失败路径覆盖、操作边界声明） | +8 | 操作层；该文件已是作者自查入口，`workflow.md:Stage 5` 已引用它 |
| **合计** | **3 个文件** | | **≈+58 行** | 零新文件、零新工具 |

`quality-gates.md` Gate 5 新增三行（英文，指针式）：

```markdown
| Failure-path coverage (§1.9.2) | SKILL.md declaring class M or X | A reachable failure path for that class has no stated handling |
| Constraint form (§1.9.3) | Every SKILL.md | A binding rule exists only as a vague qualifier, or a conditional/branch names no condition/basis |
| Operation boundary declared (§1.9.4) | SKILL.md declaring class M or X | The four-item declaration is missing, or it restates a workspace-wide prohibition instead of referencing its owner |
```

`skills/skill-author/checklists.md` 新增三项（以表格列出拟新增行的原文，避免与提案自身的行动项语法混淆）：

| 清单位置 | 拟新增行（原样落盘） |
|---|---|
| Design Checklist | `- [ ] Capability class declared (T text-only / M local mutation / X external-irreversible), by operations actually performed — highest class wins on doubt` |
| Validation Checklist | `- [ ] Every failure path reachable from the declared class has a stated handling (or a pointer to its owner)` |
| Validation Checklist | `- [ ] If class M or X: operation boundary declares the four items, and references (does not restate) the global high-risk rules` |

### 5.4 明确不做的实施细节

- 不新增 frontmatter 键（§3 拒绝未知键，加键需同时改 lint → 属另一提案）。
- 不新增 repo-lint 检查、不新增 `tools/checks/` 模块、不新增测试（本轮用户明确排除；且无法构造"只违反该规则"的负向夹具）。
- 不改 `skills/skill-author/design.md` / `SKILL.md` / `workflow.md`（避开 P108 落点，见 §8）。
- 不改 `governance/review-standard.md`（见 §11 Q2）。

---

## 6. Validation Plan

| # | 验收标准（可观察） |
|---|---|
| V1 | `python3 tools/check.py` → Repository 层 0 error（WARN 数不高于实施前基线） |
| V2 | `python3 tools/repo-lint.py --repo-root .` → `new 0`（不新增告警；存量数不变） |
| V3 | `python3 tools/proposal-audit.py` → 本提案无新增 ERROR/WARN；PROPOSALS.md 与提案 Status 一致 |
| V4 | **无新增自动化**：`git diff --stat` 不含 `tools/`；`tools/checks/*.py` 模块数不变（实施前实测 **21**），`check.py` Repository 层 items 不变（实施前实测 **33**） |
| V5 | **正反双例人工走查（替代机器负向夹具）**：取 1 个 class T（`grilling`）与 1 个 class M（`implement`），按 §5.3 的清单逐项走查并留记录——期望：T 仅需 1 行声明即通过（**证明不强制 M/X 复杂度**）；M 缺边界声明即判不通过（**证明规则可失败**）。记录写入实施报告 |
| V6 | 语言规范：`rfc/` + `governance/` 属 `check_language` Rule 3 英文区 → 新文本用英文且门禁 PASS；`skills/` **不在** Rule 3 扫描面（仅 governance/rfc 限定，与 P108 §3.1 映射结论一致），新清单沿用文件现状英文；本提案报告文件 `language-gate` PASS |

**观察契约（D-EFFECT 五字段，依据 AI_OPERATING_RULES）**

```
Claim        : 三维度入规范后，新/改 skill 的"失败时怎么办"与"哪些操作绝不自动做"有明文可查，减少执行期临场决策与越界操作
Metric       : 后续新建或实质修改的 skill 评审记录中，被指出"失败路径未覆盖 / 无边界声明"的条目数（沿用既有评审记录可数，不新建指标）
Baseline     : 未测量（本轮记录即为首期基线：存量 40 个 skill 未按 §1.9 校验，计数不适用）
Window       : 覆盖 3 个新/改 skill 的评审（或连续 2 个维护周期，先到者为准）
Decision rule: 若 3 个 skill 评审中该类条目为 0 **且** 无人在评审/复盘中引用 §1.9 → 判为 no-op，按 Value-Burden 回退（删除 §1.9 与 Gate 5 三行，保留 §10 记录）；出现 ≥1 次真实拦截 → 保留并进入常态
```

---

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | **评审类检查无机器执行 → 纸面化**（本仓已多次发生：gate 从未被观察到失败） | V5 正反双例走查 + 观察契约的 no-op 回退条款；不加 lint 是**有意选择**（无可构造负向夹具时不装门禁） |
| R2 | **能力分级被自评下调**（作者把 X 声明成 T 以少写内容） | §1.9.1 两条硬约束："按实际操作分类（含 skill 运行的脚本）"+"两类别同时描述时取高者"；评审在 V5 中抽查 |
| R3 | **与 P94 的规范性用词裁定冲突** | §1.9.3 明确不声明 BCP 14、不引入大小写规范词阶梯，只要求"义务/禁止/条件"三语义可区分；与 P94 R3「未声明 → 按普通情态动词解读」一致。且本提案**不依赖** P94 是否获批（P94 被拒时 §1.9.3 仍独立成立） |
| R4 | **与既有全局高风险规则重复**（P72 / D1-D5 / security-policy / artifact-hygiene） | §1.9.4 明文：逐 skill 复制全局黑名单是缺陷；只允许声明"本 skill 特有的部分"并以引用指向 owner |
| R5 | **过度治理**：所有 skill 都被要求写失败路径全清单 | §1.9.2 结尾明文"不要求穷举"；§1.9.1 把 T 级降到 1 行成本；§5.2 表把例外写死 |
| R6 | **skill-author 编写预算已超**（当前 856 行 > 800 预算；`design.md:200`） | 增补限制在 `checklists.md` ≤+8 行（该文件 78 行，RFC 单文件上限 100）；不因本提案触发 skill-author 拆分——拆分属独立决策（另行评估） |
| R7 | RFC-0002 无版本/变更记录机制，改动追溯薄 | 以本提案 + Implementation Record 作为追溯记录；**不在本提案内新增变更历史机制**（避免范围膨胀） |
| R8 | 存量 40 个 skill 若被追溯，形成大规模返工 | §5.2 + §10 S1 明确不追溯；仅对新建/实质修改生效 |

**负担表（Value-Burden 口径）**

| 项 | 量 |
|---|---|
| 新增规范正文 | ≈44 行（RFC-0002 §1.9） |
| 新增检查项 | 3 行 + 1 行说明（quality-gates） |
| 新增操作项 | 3 条（checklists，≈8 行） |
| 新增工具 / 检查 / 测试 / 资产 | **0 / 0 / 0 / 0** |
| 常驻上下文成本 | **0**（RFC/policy 按需加载，非 Always Load） |
| 维护面 | 3 个既有文件的增量；无 CI 接线、无 CLI 入口、无跨文件同步义务 |

---

## 8. 与现有治理规则、提案的关系

| 对象 | 关系 | 说明 |
|---|---|---|
| `RFC-0002` §1.6/§1.7/§6 | **增补，不推翻** | §1.7 原文与三类失败模式保持不变；§1.9.2 明示 "extends §1.7; does not replace it"；§6 只加 1 行指针 |
| `quality-gates.md` Gate 5 | 增补 3 行 | 该文件自述"gates ... enforced by repo-lint **and by the repository-governor Skill**"，评审类检查有合法落位；同时补 1 行"评审执行 / 无 lint"以免读者误以为已机器执行 |
| `governance/AI_OPERATING_RULES.md` §Protected Paths (P72) | **被引用，不修改** | §1.9.4 直接指向它，不复制其禁令清单 |
| `AI_USER_RESPONSIBILITY_CONTRACT` D1-D5 / D9 / E4 | **被引用，不修改** | "user-decidable → stop and return" 直接挂 D1-D5；失败重试/升级挂 D9/E4 |
| `artifact-hygiene.md` Rule 5 | 被引用 | 删除/覆盖须授权 |
| `security-policy.md` | 被引用 | 凭据/发布面 |
| **P94**（知识分类与规范用词，Proposed） | **不冲突、不依赖** | P94 §待裁定 ② 裁定"不为本仓声明 BCP 14"；本提案 §1.9.3 遵守该裁定且不重开。P94 被拒时本提案仍成立 |
| **P108**（writing-for-agents 写作杠杆，Proposed） | **零文件重叠** | P108 落 `design.md` / `SKILL.md` / `workflow.md`；本提案落 `RFC-0002` / `quality-gates.md` / `checklists.md`。两者均触及"可判定性"但对象不同：P108 #11 = **各阶段 Output 的完成判据**；本提案 B = **约束语句本身的语义形式**。若两者均批，两处规则并存且不重叠 |
| **P107**（retro 回路，Proposed） | 无交集 | 不同主题（复盘→环境资产） |
| 已归档 `skill-optimizer` / `iterative-optimizer` | **不复活** | 本提案零评分、零优化循环、零快照/回滚机制（§3.1 不采纳） |

---

## 9. 非目标（明确不在本提案范围）

1. H2 Paired 同-judge 比较 + 奇数多数决（继续等待真实"版本选优"争议）。
2. M1 加权短板诊断 / M2 `eval_mode` 与 dry_run 比例 / M3 视觉检查点标记。
3. 来源 L1-L4 低价值能力（结果卡片 / 版本自检 / runtime 中立性 gate / 整套优化 harness）。
4. 9 维 100 分评分体系与任何扣分制。
5. Skill 质量评测执行器（带/不带 skill 跑同一 prompt）。
6. 自动优化循环、hill climbing、`results.tsv`、Git ratchet。
7. 任何自动化禁词检测、软化词正则、新增 `repo-lint` / `tools/checks/` 检查或测试。
8. 通用禁词表、词频统计、"建议/可以考虑"类词语的合规判定。
9. 要求所有 skill 建立独立"绝对禁止"章节或重复维护统一黑名单。
10. 声明 RFC 2119 / BCP 14（遵 P94 裁定）。
11. 存量 40 个 skill 的追溯改写；`skills/skill-author/design.md|SKILL.md|workflow.md` 的修改；`review-standard.md` 的修改（后者列为 Q2）。
12. 复活已归档的 `skill-optimizer` / `iterative-optimizer`。

---

## 10. 实施步骤（获批并单独授予实施授权后执行）

| S | 步骤 | 产出 | 回滚点 |
|---|---|---|---|
| S0 | 实施前快照：`check.py` / `repo-lint` / `proposal-audit` 基线；`tools/checks/` 条目数 | 基线记录入实施报告 | — |
| S1 | 落 RFC-0002 §1.9 + §6 一行；在 §1.9.1 内写明"不追溯存量，仅适用于新建或实质修改的 skill" | RFC-0002 diff | `git revert`（不 reset） |
| S2 | 落 `quality-gates.md` Gate 5 三行 + 执行性质说明 | diff | 同上 |
| S3 | 落 `skills/skill-author/checklists.md` 三项 | diff | 同上 |
| S4 | 跑 V1-V6，把 V5 正反双例走查记录写入实施报告 | 实施报告 | — |
| S5 | 更新本提案 Status → Implemented + Implementation Record；同步 `PROPOSALS.md` / `reports/README.md` | 索引一致 | — |
| S6 | 观察契约起算（3 个 skill 评审 / 2 个维护周期） | 维护报告引用 | 若按 Decision rule 判 no-op → 回退 §1.9 + Gate 5 三行 |

---

## 11. 决策事项（待用户裁定，本提案不自作决定）

| # | 待裁定 | 选项 | 推荐 | 推荐理由 |
|---|---|---|---|---|
| **Q1** | 是否采用三处增补（O1），还是仅改 RFC-0002（O2）？ | O1 / O2 | **O1** | O2 会让规范无操作抓手，重演"gate 从未失败"的纸面条款失效形态 |
| **Q2** | `governance/review-standard.md` §2 评审清单是否同步加 1 行指针？ | 加 / 不加 | **不加** | 加则出现第 4 处重复；评审者已按 RFC-0002（`skill-policy.md` §1 要求先读）核对。若你认为评审者不会读 RFC，则改为加 1 行 |
| **Q3** | 存量 40 个 skill 是否追溯校验？ | 不追溯（推荐）/ 全量追溯 / 分批追溯 | **不追溯** | 全量追溯是 40 个 skill 的返工，属重大独立的 L3 事项；按 Evolution Principle 先让规则在新建/改动中验证有效性 |
| **Q4** | 能力分级用 3 类（T/M/X）还是 2 类（只读 / 有写能力）？ | 3 类 / 2 类 | **3 类** | X 的失败面（不可逆、外部半成功）与 M 本质不同，且本仓已有 P72/E4 可按 X 区分；2 类会让"部署/外部系统"与"改本地文件"共用一套边界 |
| **Q5** | 是否接受"**不设任何自动化检查**、仅评审执行"，并接受由观察契约兜底 no-op 回退？ | 接受 / 要求至少 1 项机器检查 | **接受** | 无法构造"只违反该规则"的负向夹具（`quality-gates.md` Rule 1）；强行上 lint 会产出必然误报的检查 |
| **Q6** | H1 是否需要等 P94（规范用词裁定）先落地？ | 不等 / 等 | **不等** | §1.9.3 不依赖 P94 结论，遵守其既有裁定即可 |

---

## 12. 自检与声明

### 12.1 证据分级声明（五类分离）

| 类别 | 本提案中的位置 |
|---|---|
| **来源事实**（darwin-skill / SkillLens 原文与仓库存续） | §1.2、§3.1 采纳表；均带出处或快照 commit |
| **AIC 当前实现事实**（仓库实际内容） | §2.1 每条均给 `file:line` + 原文；§8 关系表；V4 的两条实测计数（`tools/checks/*.py` = 21、`check.py` Repository items = 33）；§7 负担表 skill-author 实测 856 行 |
| **分析判断** | §2.2 根因、§2.3 证据口径修正、§3 Options 判定、§4 结论 |
| **拟议设计**（未生效） | §5.1 全部条款正文、§5.3 三处 diff 草案、§10 步骤 |
| **尚待用户裁定** | §11 Q1-Q6；Review Log 为 Pending |

**未将任何未批准设计写成已生效规则**：§5.1 用 "> 〔D〕拟议设计，**未生效**" 显式标注；RFC-0002 / quality-gates / checklists 三个文件本轮**零修改**。

### 12.2 任务 §八 十项自检

| # | 检查项 | 结果 |
|---|---|---|
| 1 | 符合仓库现有提案格式 | ✅ proposal-policy §1 固定序 §1 Problem → §7 Risks 齐全；§3.1 外部实践就位；`Status`/`Review Log`/`Implementation Record` 机器可读字段齐全（P108 同构） |
| 2 | 三个维度区分了规范要求与操作建议 | ✅ 规范要求只在 §1.9（RFC）；quality-gates 只写检查项（指针）；checklists 只写自查问句。三层无正文重复 |
| 3 | 明确了风险适配原则 | ✅ §1.9.1 能力分级（T/M/X + 取高者 + 按实际操作含脚本）+ §1.9 开头的分级限定措辞（"applies only to the classes named"）+ §5.2 例外表 |
| 4 | 避免了通用禁词检测 | ✅ §1.9.3 末段明文；§9-7/§9-8 非目标；§3.1 不采纳表给出理由 |
| 5 | 避免了要求所有 skill 重复维护高风险黑名单 | ✅ §1.9.4 "a per-Skill duplicate blacklist is a defect, not compliance"；只允许声明本 skill 特有部分并引用 owner |
| 6 | 与现有授权和安全规则无重复 | ✅ §1.9.4 只引用 `AI_OPERATING_RULES` §Protected Paths / D1-D5/E4 / `security-policy.md` / `artifact-hygiene.md` Rule 5，无一条禁令被复制 |
| 7 | 与 P108 或其他提案无冲突 | ✅ 与 P108 **零文件重叠**（§8 逐文件对照）；与 P94 不冲突不依赖；无其他提案覆盖 A/B/C（实测 grep：无） |
| 8 | 未误将 H2 / M1-M3 / L1-L4 纳入 | ✅ §9 非目标 1-3 逐项列明；§3.1 不采纳 5 项含"优化循环/评分体系" |
| 9 | 未产生提案之外的文件修改 | ✅ 本轮仅新增本提案文件 + 提案索引登记（proposal-policy §3 step 3 / §6 强制登记）；`rfc/`、`governance/`、`skills/`、`tools/`、`cli/`、P108 均未修改（见交付说明的 `git status`） |
| 10 | 缺口判断有证据 | ✅ §2.1 每条 `file:line`；§2.3 主动纠正上一轮 grep 口径（把"零命中"降级为"仅字面证据"，结论改为"部分覆盖"） |

### 12.3 已知未闭合项（诚实登记）

1. RFC-0002 §2.2/§2.3 与仓库现实存在**既有漂移**（小写 `skill.md` vs 实存 `SKILL.md`，且 §2.3 把 `SKILL.md` 列为禁止文件）；`governance/policies/skill-policy.md` 同样 stale。**属既有缺陷、不在本提案范围**，实施时**不得顺带修**（避免混入未批准变更）。
2. 观察契约的 Metric 为"评审记录可数"，非工具产出；按 P106 W1 惯例，实施后引用时须附当轮评审记录 + 诊断日志佐证，不得只报结论。
3. V5 的正反双例走查是**人工**证据，强度低于机器负向夹具；这是 Q5 的直接后果，已在 R1 登记。

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-11-04 |

---

## Implementation Record (待实施授权后追加)

未开始。**立项获批 ≠ 实施授权**：本提案当前状态 `Proposed`，§5.1 条款正文为拟议设计；RFC-0002 / quality-gates / checklists 三个目标文件在本轮**零修改**，须在 Review Log 记录 Approved 后单独授予实施授权方可执行 §10。
