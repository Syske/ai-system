# Change Proposal: P75 — runtime 模板体量治理（体量门禁 + 报告模板外提 + 契约下沉 base）

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural（模板层资产体量契约）+ Fix（门禁缺口） |
| Author | AI Maintainer |
| Created | 2026-09-28 |
| Reference | 用户 2026-09-28 指示「逐个巡检超过 10k 的运行时模板，给出优化建议和方案」；`templates/README.md`（P59 作者纪律：token 不是杠杆、不得为 token 折行）；`rfc/RFC-0003` §体量门禁（workflow 侧 100 行）；`cli/services/prompt_builder.py:502-600`（`_merge_runtime_base` + `_skeletonize_runtime` + `@keep` 机制）；`governance/REFLECTION_RULES.md`（Reflection SSOT） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem（巡检事实，带证据）

### 1.1 盘面：`templates/runtime/` 18 个文件，5 个超 10K 字节

| 文件 | 字节 | 行 | Phase 数 | 结构完整度 | 骨架化后进 prompt |
|---|---|---|---|---|---|
| `runtime-release.md` | 14721 | **641** | 9 | Outputs✓ Completion✓ Reflection✓ | 1100 字符 |
| `runtime-develop.md` | 13989 | 335 | 4 | Outputs✓ **Completion✗** Reflection✓ | 728 |
| `runtime-dev-setup.md` | 12488 | 497 | 10 | Outputs✓ Completion✓ Reflection✓ | 1219 |
| `runtime-spec.md` | 10991 | 485 | 8 | Outputs✓ Completion✓ Reflection✓ | 1432 |
| `runtime-bugfix.md` | 10358 | 381 | 7 | Outputs✓ **Completion✗** Reflection✓ | 1838 |

余 13 个文件 171–346 行，均在合理区间。

### 1.2 事实一：token 早已不是问题（**先排除错误动机**）

`prompt_builder._skeletonize_runtime`（`cli/services/prompt_builder.py:535-600`）把
runtime 全文压成 Phase 骨架（标题 + 每 Phase 首条要求 + 全量模板路径引用）。实测：

- 5 个大文件进 prompt 的仅 **728–1838 字符**（`release` 骨架 25 行 / `bugfix` 33 行）
- 全 16 个 workflow 提示词合计 **81152 字符**（`prompt-metrics` 2026-09-28 快照）
- `prefix_stable` 16/16

且 P59（`templates/README.md` Rule 1）已实测：全文折行仅省 41 字符 / 130975（**0.03%**）
却引入 3 处丢空格缺陷 + 200 字符长行。**「为省 token 瘦身」不成立**，
`templates/README.md` Rule 2 明写「Token size is content, not whitespace」。

→ 因此本提案的动机是**可维护性与结构一致性**，不是 token。**任何"折行/压缩措辞"
类改动明确排除**（P59 已否决且有实测数据）。

### 1.3 事实二：runtime 侧完全没有体量门禁（根因）

`RFC-0003` 为 workflow 定义定了 **100 行硬门禁**（`tools/checks/workflow.py:280-291`，
超限 **ERROR**），实测生效（`reports/P73` §5.4 记载「`workflows/code-review.md` 正文
96/100 行，空间是本提案的主要实现约束」——说明这条门禁真实约束了设计）。

但 `templates/runtime/` **无任何体量检查**：

```
grep -rn "runtime" tools/checks/*.py | grep -iE "size|line|len|100"
  → 仅 1 条无关命中（config_yaml.py 的注释里提到 "runtime" 一词）
```

`repo-lint` 对 `templates/runtime/*.md` 只做 **Rule 4 语言纪律**检查
（`tools/repo-lint.py:471-474`），无体量维度。

**后果（已可观测）**：
- `runtime-release.md` 641 行 —— Phase 1 独占 **241 行**（其中 130 行是内嵌的
  逐 Task 审查子流程 + 两份报告模板），Phase 9 独占 89 行
- `runtime-external-review.md`（181 行）**未声明 `Extends: runtime-base.md`**
  —— 16 个文件中唯二的例外（另一个是 `runtime-base.md` 自身），却仍逐字重复
  Governance 8 行 + Reflection 9 行。它继承不到 base 的契约（P45 语言门禁、
  On Complete 诊断日志、Completion Report 语言要求），是**静默的契约缺失**

### 1.4 事实三：三类异质膨胀混在一个文件里

对 5 个大文件做结构拆解（排除标题/空行/分隔）：

| 文件 | 总行 | Governance | Reflection | 内嵌 markdown 报告模板 | 剩余真实流程 |
|---|---|---|---|---|---|
| `runtime-release.md` | 641 | 8 | 9 | **100** | 524 |
| `runtime-develop.md` | 335 | 8 | 9 | 0 | 318 |
| `runtime-dev-setup.md` | 497 | 8 | 9 | 0 | 480 |
| `runtime-spec.md` | 485 | 8 | 9 | 0 | 468 |
| `runtime-bugfix.md` | 381 | 14 | 9 | 0 | 358 |

**三类性质完全不同的问题**：

- **P1 无门禁** → 模板只增不减，结构漂移无告警（`develop` / `bugfix` 缺 Completion 段
  已实际发生；`external-review` 缺 `Extends` 已实际发生）
- **P2 报告模板内嵌** → `release` 的 100 行 markdown 报告模板
  （`review-{task-id}.md` 52 行 + `release-branch-review.md` 48 行）+ SQL/Apollo 示例
  是**产物格式**，不是执行流程。当前混在 runtime 里，使 Phase 1 膨胀到 241 行
- **P3 跨文件逐字重复** → 15 个非 base 文件各重复 Governance 8 行（**126 行**）
  + 14 个各重复 Reflection 9 行（**126 行**）= **252 行逐字冗余**。且
  Reflection 的实质内容在 `governance/REFLECTION_RULES.md`（128 行 SSOT，
  含 Reflection Checklist 5 项 + Iron Law + Output Format）中**已完整存在**

重复度实测（`cat *.md | sort | uniq -c`，≥4 次且非平凡行）：

```
16 ×  - AI Operating Rules: governance/AI_OPERATING_RULES.md
16 ×  - Repository First: governance/REPOSITORY_FIRST.md
16 ×  - Source of Truth: governance/SOURCE_OF_TRUTH.md
16 ×  - Context Loading: governance/CONTEXT_LOADING.md
16 ×  - Reflection Rules: governance/REFLECTION_RULES.md
15 ×  Standards are loaded according to loaders/standards-loader.md.
15 ×  Before declaring completion, execute Reflection according to governance/REFLECTION_RULES.md.
15 ×  Record the Reflection Report in the Completion output.
15 ×  Context is loaded according to governance/CONTEXT_LOADING.md.
14 ×  Do NOT modify code during Reflection.
14 ×  1. Simpler implementation possible?
```

---

## 2. Goal

1. **P1 止血**：runtime 侧有体量门禁，超限必须响亮（治「只增不减」）。
2. **P2 归位**：报告/清单模板从 runtime 剥离到模板层专属目录（治 release 241 行 Phase 1）。
3. **P3 收敛**：base 已声明的契约不再逐字重复（治 252 行冗余 + `external-review` 契约缺失）。
4. **契约可见性不回退**：任何下沉的内容必须在 prompt 中**仍然可见**（`@keep` 机制已具备）。

**非目标**：不改 Phase 划分与执行语义（除 P2 的模板外提、P3 的逐字段移除）；
不折行/不压缩措辞（P59 已实测否决）；不改 workflow 侧文件；不动 `runtime-base.md`
的契约内容本身。

---

## 3.1 外部成熟实践（2026-10-13 补，见 proposal-policy §1.2）

> **本节为事后补做，且改变了本提案的一项核心判据。**

### 采纳

| 外部做法 | 出处 | 对本提案的意义 |
|---|---|---|
| 上下文是**有限资源、边际收益递减**；模型有 **attention budget**，每个新 token 都在消耗 | Anthropic《Effective context engineering for AI agents》 | 原提案 §1.2 断言「token 不是动机，本提案治可维护性」。**该断言需修正**：注意力预算是有物理基础的真实成本，不只是可维护性。本仓实测 runtime 全文 138,564 → 骨架 21,882 字符（省 84.2%）即是该机制的体现 |
| 「找出**尽可能小的**高信号 token 集合」 | 同上 | **这比原提案的「400 行 WARN / 600 行 ERROR」更本质**。行数是代理指标，**高信号密度**才是判据。建议以二者并存：行数作快速门禁，高信号密度作设计要求 |
| **渐进式披露（progressive disclosure）三级**：Level 0 仅名称 / Level 1 摘要（默认）/ Level 2 完整 / Level 3 含示例 | Anthropic 2025；token-budget-guard 等工程化实现 | 我们 `_skeletonize_runtime` 实测每模板只进 728–1926 字符，**已是 Level 1 默认行为** —— 提案 §1.2 的「先排除错误动机」结论依然成立（骨架化已解决 token 维度） |
| **一级披露足够，二级路由无益甚至有害** | arXiv《Is Progressive Disclosure All You Need for Long-Context Agents?》：「Progressive disclosure buys **context, not intelligence**」；「a second routing level never reproduces this gain and sometimes breaks accuracy」 | **新增边界**：本提案的「契约下沉 base」（Option C）若变成两层路由即触此警告。须在 §5 明确**只允许一级**，不得叠加 |
| U 形召回曲线：中间位置召回差 10–40%，关键约束须置于首尾 | Liu et al., *Lost in the Middle*, TACL 2024（arXiv:2307.03172）；context rot（research.trychroma.com） | 支持「契约下沉 base」把 `@keep` 关键约束保留在**骨架可见位置**；也说明**不能把最重要的约束埋进大段正文中部** |
| 典型窗口 128K–200K token | arXiv SkillReducer §II-B | 供日后讨论「聪明区」数值时参照（此前内部口头用的 250k 缺乏出处） |

### 不采纳

| 不采纳 | 理由（结合本系统实际） |
|---|---|
| 引入自动压缩 / 技能体重构工具（SkillReducer 类） | 其目标是把**单体 skill 自动拆分为分层引用**。本仓 runtime 模板是**版本化受控资产**，且骨架化已解决 84% 的问题 —— 自动重写风险大于收益 |
| 全面 prompt 压缩 / 折行 | 维持 P59 已否决的结论（实测折行收益 0.03%），外部文献也未支持「为省 token 改写措辞」 |
| 以「上下文压缩率」作为门禁指标 | 压缩率是手段不是质量；Lost in the Middle 表明压得更小不等于理解更好。门禁须判**可维护性 + 高信号密度**，不判压缩率 |

### 映射

落在 **模板层（`templates/runtime/`）+ 门禁（`tools/checks/`）**，与提案 Type 一致；
不改 Workflow、不改 Skills。复用既有 `_skeletonize_runtime` 与 `_merge_runtime_base`，不新建压缩机制。
**本节使提案 §5 的体量门禁判据从「纯行数」升级为「行数 + 高信号密度」，并在 Option C 上追加一级披露约束**。

---

## 3. Options

### 3.1 方案 A — 只补体量门禁（Fix 级，最小）

在 `tools/checks/workflow.py`（或新 `tools/checks/runtime_size.py`）加 runtime 体量检查。
阈值建议（按实际体量定标，非照搬 workflow 的 100）：

| 区间 | 动作 | 依据 |
|---|---|---|
| ≤ 400 行 | 通过 | 13/18 个文件在此区间，是当前常态 |
| 401–600 | **WARN** + 提示拆分方向 | `dev-setup` 497 / `spec` 485 在此 |
| > 600 | **ERROR** | 仅 `release` 641 超限 |

- ✅ 零内容改动、零风险；把「无告警」变成「有告警」，止血
- ❌ 不解决 P2/P3；`release` 仍需人工处置才能过 ERROR

### 3.2 方案 B — 报告模板外提（Structural）

把 runtime 内嵌的报告/清单模板移到模板层新目录，runtime 改为引用。

落点候选（**待裁定**）：
- `templates/reports/`（新目录，与 `prompts/` 平级）—— 语义最准（产物格式 ≠ 提示骨架 ≠ runtime）
- `templates/prompts/`（复用现目录）—— 但 `prompts/` 现有 8 个文件全是
  **prompt 骨架**（`workflow.md` / `command.md` / `tasks-template.md`），
  塞入报告格式会混淆两类资产（`prompt_builder` 只读 `prompts/`，误放有加载风险）

`release` 外提后可从 **641 → ~490 行**（−100 报告模板 − 若干示例），落到 WARN 区间。

- ✅ 治 P2；`release` 显著改善；产物格式有了单一权威位置
- ⚠️ 需确认外提后 agent 仍会 Read 引用文件（`_skeletonize_runtime` 已给出
  「Full runtime template: <path> (read the phase's section…)」的按需读取范式，
  报告模板同理可行）
- ⚠️ 新增目录 = 新的门禁/索引义务（呼应 P74 的教训：**新增资产位置必须同步门禁**）

### 3.3 方案 C — 契约下沉 base（Structural）

移除 15 个文件里逐字重复的 Governance 段（126 行）与 14 个文件里逐字重复的
Reflection 段（126 行），改为 `runtime-base.md` 统一规定，各文件只留差异
（如 `bugfix` 的 Iron Law、hotfix-only 分支说明）。

**可行性已实测确认**：`prompt_builder._merge_runtime_base`
（`cli/services/prompt_builder.py:502-530`）会解析 `Extends:` 并把 base 全文
追加为骨架化输入，base 中的 `<!-- @keep -->` 行**会进入 prompt 骨架**。
实测 `runtime-knowledge` 的骨架确实带上了 base 的 P45 语言门禁 `@keep` 行：

```
  Before presenting, the Runtime runs the language gate (P45):
  `python3 tools/language-gate.py <report-file>` — PASS → present; …
```

即：把 Reflection 要求写进 base 并打 `@keep`，agent 在 prompt 里**看得见**。

**必须同步的两处硬伤**：
1. `runtime-external-review.md` 补 `Extends: - runtime-base.md`（否则它继承不到任何契约）
2. `runtime-hotfix-test-doc.md` 有 Governance 但 Reflection 正文为 0 行 —— 需确认是有意省略

- ✅ 治 P3；消除 252 行冗余；顺带修 `external-review` 契约缺失
- ⚠️ **风险**：Reflection 是 completion 强制项。若从各文件删除而 base 的 `@keep`
  写得不显眼，agent 可能跳过 → 必须实测 prompt 骨架里可见
- ⚠️ 15 文件批量改动，需归一化 word-diff 复核（P59 Rule 5）

### 3.4 方案 D — 拆 Phase / 重划 runtime 边界（不推荐）

把 `release` 的 Phase 1.Y（逐 Task 分支审查，130 行）拆成独立 runtime 或 skill。
❌ 反驳：Phase 1.Y 是 release 的**质量闸门**（Exit Criteria 依赖它），
拆出去会割裂 Preconditions→Exit Criteria 契约闭环。且 P73 已显示
`workflows/code-review.md` 被 100 行门禁挤到 96/100 —— **runtime 侧也在逼近
「细节下沉」的方向，但方向应是「模板下沉」而非「Phase 拆分」**。

---

## 4. Recommendation

**三步走，A → B → C，每步独立可交付、独立可回滚**：

| 步骤 | 方案 | 层级 | 治 | 风险 | 依赖 |
|---|---|---|---|---|---|
| **A1** | 体量门禁（400 WARN / 600 ERROR） | Fix | P1 | 极低 | 无 |
| **A2** | `release` 报告模板外提（解 600 ERROR 阻塞） | Structural | P2 | 低 | B 落点裁定 |
| **B** | 全量报告模板外提 + `templates/reports/` 门禁同步 | Structural | P2 | 中 | A2 |
| **C** | 契约下沉 base + `external-review` 补 `Extends` | Structural | P3 | 中高 | C 的 `@keep` 实测 |

**理由**：

1. **先止血再优化**：A1 零风险、立即生效，且能让 B/C 的收益变成**门禁可见的数字**
   （外提后 `release` 从 ERROR 降到 WARN 是可验证的，而非"感觉清爽了"）。
2. **动机必须正名**：明确写入提案「token 不是动机」（§1.2 有实测数据）。
   否则后续执行者会误以为省 token 而做折行/压缩改动 —— **P59 已否决该路径并有数据**。
3. **A2 先于 B**：`release` 是唯一超 600 的文件，不先解它，A1 的 ERROR 会让
   门禁立刻红。最小切口是**只外提那 100 行报告模板**，不碰 Phase 1.Y 的流程逻辑。
4. **C 放最后且要实测**：Reflection 是 completion 强制项，下沉后 prompt 可见性
   必须实测验证（`_merge_runtime_base` + `@keep` 机制已有先例可用）。
5. **Minimal Change**：三步各自独立，不打包。A1 今天就能做且零风险。

---

## 5. Proposed Changes（待批准实施）

### 5.1 A1 — 体量门禁

| # | 层 | 改动 | 备注 |
|---|---|---|---|
| 1 | `tools/checks/runtime_size.py`（新） | 遍历 `templates/runtime/*.md`，去 frontmatter 后计行；>600 → `c.error`；401–600 → `c.warn` + 提示「考虑外提报告模板至 `templates/reports/`（见 P75 §3.2）」 | 新建独立 check 而非塞进 `workflow.py`（后者语义是 workflow 契约） |
| 2 | `tools/checks/__init__.py` + `tools/check.py` docstring | 接入 check.py（新增第 16 项） | 须在 pre-commit hook 可见 |
| 3 | `governance/policies/` 或 `rfc/RFC-0003` | 记录 runtime 体量口径（为何不用 100：runtime 承载多 Phase + 按需读取的产物格式） | 口径写进治理，避免后人按 workflow 的 100 硬套 |
| 4 | 测试 | ①600+ → error；②401–600 → warn；③`runtime-base.md` 自身也计入；④阈值边界（400/401/600/601） | — |

### 5.2 A2 / B — 报告模板外提

| # | 层 | 改动 | 备注 |
|---|---|---|---|
| 5 | 新建 `templates/reports/`（落点待裁定 §8-②） | 迁入 `runtime-release.md` 的 2 份报告模板（100 行）+ SQL/Apollo 示例 | 目录定位写进 `templates/README.md` Layers 表 |
| 6 | `templates/runtime/runtime-release.md` | 模板位置改为引用（`per templates/reports/release-branch-review.md`）；保留「生成什么 / 落哪」的决策句，删除格式细节 | 决策与格式分离 |
| 7 | `templates/README.md` | Layers 表新增 `reports/` 行 + 作者纪律（报告格式 vs runtime 流程的边界） | 呼应 P74 教训：新增资产位置必须同步门禁与文档 |
| 8 | 门禁 | 新目录纳入 `repo-lint` Rule 4 范围判定 + `path-audit` 引用检查 | 漏做 = 新目录成盲区（P74 R2 同类） |
| 9 | 测试 | 外提后 `release` 行数 < 600（门禁转绿）+ 引用路径存在 | — |

### 5.3 C — 契约下沉 base

| # | 层 | 改动 | 备注 |
|---|---|---|---|
| 10 | `templates/runtime/runtime-external-review.md` | **补 `Extends: - runtime-base.md`** | ⚠️ 硬伤：当前继承不到 base 的任何契约 |
| 11 | 15 个非 base 文件 | 移除逐字重复的 Governance 段（126 行） | 保留各自差异（如 `bugfix` 的 Iron Law 保留在 Governance 之后独立成段） |
| 12 | 14 个文件 | 移除逐字重复的 Reflection 段（126 行） | `runtime-hotfix-test-doc.md` Reflection 正文为 0 行 —— 需确认是有意省略还是漏写 |
| 13 | `templates/runtime/runtime-base.md` | 补统一的 Governance 声明 + Reflection 要求（打 `<!-- @keep -->`，参考既有 P45 语言门禁行的写法） | `@keep` 是 prompt 可见性的唯一保障 |
| 14 | **实测（阻塞项）** | 构建 `bugfix` / `release` / `spec` prompt，断言骨架含 Reflection 要求 | 不通过则本步不得合入（Reflection 是 completion 强制项） |
| 15 | 测试 | ①base `@keep` 行出现在各 workflow 骨架；②`external-review` 骨架含 base 契约；③`develop`/`bugfix` 补齐 `Completion` 段（治 §1.3 结构漂移） | — |
| 16 | 归一化 word-diff | 15 文件批量文本改动，按 P59 Rule 5 折叠空白后比对 | 防止丢空格 |

---

## 6. Validation Plan

**A1**：
1. 负例：临时给某 runtime 加 250 行 → check.py 报 WARN；加到 601 → ERROR
2. 真实仓库：`release` 641 → ERROR（预期！A1 落地后门禁会先红，A2 解）
3. 门禁全绿：`check.py` / 630 单测 / `repo-lint` / `path-audit` / `extensions-lint` /
   `workflow-command-audit`

**A2/B**：
4. `release` 行数 641 → **< 400**（若全部外提）或 **< 600**（仅外提报告模板）
5. `prompt-metrics` 实测 `release` 骨架变化（应**基本不变** —— 报告模板本就不在骨架内，
   这正是要验证的点：**外提不得使 agent 失去报告格式**）
6. 门禁：新目录被 Rule 4 / path-audit 覆盖（反证：往新目录放中文散文 → Rule 4 报警）

**C**：
7. **prompt 可见性（阻塞）**：断言 `bugfix`/`release`/`spec` 骨架含 Reflection 要求文本
8. 逐字等价：移除的 252 行内容确实在 base 中存在且被引用（`diff` 复核）
9. `external-review` prompt 骨架含 base 契约（P45 语言门禁行）
10. `prefix_stable` 仍 16/16；`prompt-metrics` 无异常增长

---

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | **误把「瘦身」当 token 优化** → 后续执行者做折行/压缩措辞 | §1.2 写入实测数据（P59：0.03% 收益 + 3 处缺陷）；`templates/README.md` Rule 1/2 已固化；本提案**明确列为非目标** |
| R2 | **A1 落地后门禁立即红**（`release` 641 > 600） | 预期行为；A1 与 A2 **同批合入**（或 A1 先以 WARN-only 落地观察一周，再升 ERROR）—— §8-① 待裁定 |
| R3 | **C 下沉后 agent 跳过 Reflection**（completion 强制项） | §5.3-14 实测为**阻塞项**，不通过不合入；`@keep` 机制已有实测先例（`runtime-knowledge` 骨架实测） |
| R4 | 15 文件批量文本改动引入丢空格/结构破坏 | P59 Rule 5 归一化 word-diff（§5.3-16） |
| R5 | 新目录 `templates/reports/` 成为门禁盲区 | §5.2-8 显式纳入 Rule 4 + path-audit；反证测试（放中文散文应报警） |
| R6 | 外提后 agent 不再 Read 引用文件 → 报告格式丢失 | §6-5 实测骨架 + 端到端跑一次 release 验证产物；`_skeletonize_runtime` 的按需读取范式可循 |
| R7 | 阈值定标争议（400/600 是否合理） | §8-③ 待裁定；阈值写进治理文档而非只在代码里 |

---

## 8. 待裁定子决策（每条附建议）

| # | 决策点 | 选项 | 建议 |
|---|---|---|---|
| ① | A1 门禁首版强度 | 直接 ERROR / **先 WARN-only 观察再升** / 只对 `release` 单点 ERROR | **先 WARN-only 一周**（避免 §R2 立刻红；观察真实分布后再定档） |
| ② | 报告模板落点 | 新建 `templates/reports/` / 复用 `templates/prompts/` / 就近放 `templates/runtime/reports/` | **新建 `templates/reports/`**（`prompts/` 会被 `prompt_builder` 加载，误放有风险） |
| ③ | 体量阈值 | 400 WARN / 600 ERROR / 500+600 / 其他 | **400 / 600**（依实测分布：13 个 ≤400，两个 401–600，一个 >600） |
| ④ | 三个方案全做还是只做 A | A / A+B / A+B+C | **A+B+C 分三步**（A 零风险；B 解 `release`；C 需实测） |
| ⑤ | C 方案 Reflection 是否下沉 | 下沉 / 保留各文件 | **下沉**（252 行冗余 + `external-review` 契约缺失；但以 §6-7 实测为前置条件） |
| ⑥ | `develop`/`bugfix` 补 `Completion` 段 | 补 / 不补（现状可接受） | **补**（结构漂移是 P1 的实证，且成本 3–5 行） |
| ⑦ | 阈值口径写进哪 | `RFC-0003` 扩写 / `governance/policies/` 新增 / 只在代码注释 | **`RFC-0003` 扩写一节**（体量契约的 SSOT 所在） |

---

## Review Log

| Role | Verdict | Notes |
|---|---|---|
| 2026-10-13 | **§3.1 已补**（状态不变） | 事后按 proposal-policy §1.2 评估闭门造车嫌疑：补前无外部依据 → **有嫌疑**，已补 Anthropic context engineering / Lost in the Middle / progressive disclosure；**并修正提案 §1.2「token 不是动机」的断言**。 |
| User | **Pending** | 需裁定 §8 七项子决策。**关键前置澄清**（用户 2026-09-28 讨论中提出）：本提案动机是「可维护性」而非「token」（§1.2 已实测排除 token 动机）；若真实关切是「AI 读太多」，则应改 `prompt_builder` 骨架化策略而非模板 —— 请确认关切点归属 |
| 2026-10-26 事件输入 | **评审输入（非范围扩展，无实施授权）** | 维护收尾 run 发现 P105-A2 注入致 release/prepare 骨架提示词超 9000 预算（prepare 无测试钉住；收尾仅跑 quick-check 漏检全量单测）→ 已修复（`aaf1809`），事件闭环。**用户判断：暴露「局部优化 / 全局预算约束 / 收尾核验」三层断层，构成本提案提级的直接证据**（共享模板继承关系会放大预算约束，非纯格式问题）。**带入后续评审的四项评估建议**（用户 2026-10-26 提出，供裁定、不视为本提案契约已含）：① 全量预算覆盖——每个实际生成的工作流提示词纳入预算检测，不只测代表项；② 预算余量分级——区分硬上限与建议安全余量，「低于上限」≠ 长期健康（prepare 修后 8976/9000 余 24c 即实例）；③ 变更影响检查——共享模板改动后验证全部受影响提示词，而非只验证改动文件；④ 收尾核验分级——明确 quick-check / 全量单测 / 最终验收各自能证明什么，快速检查不得当作完整验收。**边界（用户明示「不建议现在做」）**：不为更低字符数继续压缩 prepare；不为此重构 runtime-base / ai-notify；不新建独立预算治理机制（先确认本提案范围能否覆盖）；根因保留三层链完整记录，不简化为「执行者漏跑测试」。 |
| 2026-10-29 独立核验 | **状态不变（Pending）；收口正式化核验通过** | 用户 2026-10-29 重发收口评审正式文本，与上行动（2026-10-26 事件输入）逐项一致（三层根因链 / 四项评估建议 / 四项「不做」/ 收口结论），无新增裁定。AutoClaw 侧独立核验（2026-10-29）：`aaf1809`（修复）与 `c24355e`（docs）均为 main 祖先；prompt-metrics 实测 16/16 workflow prefix_stable、最大 prepare 8976/9000（余 24c）；`tools/check.py` PASS（2 warning = 开放提案清单，与本提案开放状态一致）。单测未复跑：仓库未声明跑法、系统 python 无 pytest——1406 全绿沿用维护 run 终态记录（logs/maintain-20261026-101900.md），来源已标注。本行仅登记核验与正式化确认：非批准、非实施授权、不扩范围。 |
