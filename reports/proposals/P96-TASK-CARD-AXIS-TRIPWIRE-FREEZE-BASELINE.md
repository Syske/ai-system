# Change Proposal: P96 — Task Card 轴标记 tripwire 的冻结前基线化（消除与新建卡规范的互斥）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（门禁语义修正 + 新增基线 fixture；不改模板规范、不改卡片内容、不改执行引擎） |
| Author | AI Maintainer |
| Created | 2026-10-16 |
| Reference | 业务侧交接报告 `outputs/scan/261016-task-card-axis-tripwire-conflict/task-card-axis-tripwire-conflict-report.md`（提请人：aic-explore → develop → review → verify 链，2026-10-15/16）；`logs/review-20261015-214611.md` F-①；本仓巡检报告 `MAINTENANCE-2026-10-16.md` M2（连续第 3 轮复现） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 现象

`check.py` 持续报 1 个 error（2 条断言失败），根因是 `T-027.md` / `T-028.md` 两张卡带有轴标记：

```
FAIL: test_existing_cards_have_no_axis_marker      (cli/tests/test_task_card_eligibility.py:219-222)
FAIL: test_real_cards_have_no_branch_point_field  (cli/tests/test_task_card_baseline.py:145-151)
```

### 1.2 交接报告已确证的事实（owner 侧独立复核通过）

| # | 断言 | 复核结果 |
|---|---|---|
| F1 | 两条断言扫描范围 = `(REPO.parent / "workspaces").rglob("cards/*.md")`，断言 `with_marker == []` | ✅ 原文逐字核对 |
| F2 | `CODE_WORK_MARK`(`:58`) / `BASELINE_MARK`(`:176`) 常量定义 | ✅ |
| F3 | 全工作区带标记的卡**仅** T-027 / T-028 | ✅ `grep -rl` 双标记各恰好返回这 2 张 |
| F4 | 模板 `tasks-template.md:85-87` 自述「本模板只约束**新生成**的卡片」，`:17/:33/:43/:46` 要求新卡**必带**两标记 | ✅ 逐行 `sed` 核对 |
| F5 | 选项 Ⓒ（删标记）的功能代价成立：`classify()` 在 `code is None` 时返回 `UNDETERMINED`（`tools/checks/task_card.py:137-142`）⇒ T-028 的 develop 资格自动化失效 | ✅ |
| F6 | 「26/26 vs 2/2」的计数 | ⚠️ **应为 25/25 vs 2/2** —— 该变更目录实为 **27 张卡**（无 T-007）。计数偏差不影响结论 |

### 1.3 交接报告未找到的根因（本提案补充）

报告把问题定性为「触发器过宽，把历史快照当成全树不变量」。这准确，但**没有回答「为什么偏偏是现在引爆」**。git 史给出答案：

```
2026-10-01  f182c38  feat(governance): ③ impl-a —— Task Card 补「External Work」轴   ← 规范侧
2026-10-01  f26c97c  feat(governance): ③ impl-c —— 起点提交（branch point）记录常规化  ← 规范侧 + 触发器侧
2026-10-01  40be3a4  feat(governance): ③ impl-b —— Task Card develop 资格的结构化判定  ← 触发器侧（新建 test_task_card_eligibility.py）
```

**两条测试与它们所禁止的规范在同一天、同一治理批次落地。** 测试从未经历过「先绿后红」—— 它出生时就已与规范互斥，只是靠「树里恰好还没有合规卡」侥幸维持绿色。它必然在**第一张合规卡出现时**引爆，与任何人为选定的时点无关。

⇒推论：**「2026-10-01 冻结时点」不是启发式猜测，而是模板与触发器自身的 git 日期**，天然机器可判，且这一日期可由 `git log` 复现而非人工声明。

## 2. Root-Cause

单因，但分两层：

1. **表层（触发器过宽）**：tripwire 的**本意**（依其 message 自述「若非空说明被批量改过」/「说明发生了批量回填」）是侦测「有人批量改写历史卡」；**实现**却是全树零标记的全局断言，无法区分「批量改写历史卡」与「合法新建合规卡」。
2. **深层（落地时序）**：规范侧与触发器侧同日同批次落地，**未做互斥检查** —— 没有任何环节验证过「新建一张合规卡会不会引爆这条 tripwire」。这是本仓**门禁自证缺失**的又一例（与 `gate-self-verification.md` 记录的既往案例同族）。

> 说明：深层属既往批次的流程缺陷，**不在本提案修复范围**（修它需要回溯 10-01 批次）；本提案只解决「当前红灯 + 保证该 tripwire 在后续批次中持续有效」。

## 3.1 外部成熟实践

### 采纳

| # | 外部做法（可查出处） | 为什么适合本系统 |
|---|---|---|
| 1 | **ESLint bulk suppressions**（v9.24.0，2025-04-04 发布；eslint.org/docs/latest/use/suppressions + 官方博客 Introducing bulk suppressions）：官方定位为「enabling a new rule as *error* 时存量违规无法自动修复」的解法 —— 把**存量违规记录进一个提交到版本库的独立文件**（默认 `eslint-suppressions.json`），此后**规则只对新增违规生效**，存量按自己的节奏清理 | 与本问题**结构完全同构**：规范（rule as error）新落地 + 存量资产（历史卡）不具备该属性。本系统对应物 = 一份提交入库的「冻结前卡路径基线」文件。ESLint 官方明确其价值在于「prioritizes preventing new violations while providing a clear path to incrementally improve existing code」——正是我们要的两件事 |
| 2 | **ESLint suppression 的计数语义**：文件按 `{ "src/file1.js": { "no-undef": { "count": 1 } } }` 结构记录；官方说明「若某文件某规则原有 2 条被抑制、现在出现 5 条，**ESLint 会把 5 条全部报出**」——即**存量基线不吸收新增违规，只在违规数恶化时报** | 直接给出本 tripwire 的正确语义：基线不是「白名单豁免」，而是「**恶化即报**」。避免把 tripwire 退化成纯豁免（那样就等于删了门禁） |
| 3 | **RuboCop `--auto-gen-config` → `.rubocop_todo.yml`**（docs.rubocop.org/rubocop/latest/usage/auto_gen_config.html）：为「overwhelming amount of offenses」的代码库生成 TODO 清单并 `inherit_from`，条目可逐条摘除 | 同构的第二成熟实现，证明「基线文件 + 逐步摘除」不是 ESLint 一家之言。rubocop/rubocop 自身仓库即以 `inherit_from: .rubocop_todo.yml` 运行（其 `.rubocop.yml` 首行） |
| 4 | **ratchet vs re-baseline 的显式区分**（RuboCop 官方文档，`--report-unused-todo-entries` 条目）：原文「Unlike `--regenerate-todo` it never absorbs new offenses, which makes it **safe as a CI ratchet**」；并警告 `--regenerate-todo`「run in CI, it would legitimize every newly introduced offense」 | **本提案最关键的一条设计依据**：基线文件必须**永不自动吸收新违规**。它给出了一个被官方点名的反模式（CI 里 re-baseline），我们据此把基线设计成**写一次即冻结**、只允许显式删条目 |

### 不采纳

| # | 不采纳项 | 理由（具体） |
|---|---|---|
| 1 | **按日期阈值划分基线**（`< 2026-10-01` 为存量，之后为增量） | 实测在本系统**不可靠**，三条候选判据全部失效：① 卡的 `**Date**` 字段 **150 张中大量缺失**（本变更目录 5/27 缺失：T-019/021/022/025/026），且**可变** —— T-027 的 Date 已被改写为「**Date**: **2026-10-16**（verify 第 1 轮；实现/评审于 2026-10-15）」；② 文件 mtime **混淆「创建于冻结后」与「冻结后被编辑」** —— T-008 `Date=2026-09-11` 但 mtime `2026-10-10`、T-013 `Date=2026-09-04` / mtime `2026-10-12`、T-017 `Date=2026-09-14` / mtime `2026-10-12`，这 3 张是**冻结前历史卡**却会被判为冻结后而被豁免；③ 工作区**不是 git 仓**（`fatal: not a git repository`），无版本史可依。日期判据还会与该测试自身声明的「不重新解析自然语言」边界冲突 |
| 2 | **RuboCop 式「抬高阈值」**（`Metrics/MethodLength: Max: N` 而非路径清单） | 有损：阈值不区分**是哪张卡**，一旦某张冻结前卡被加上标记，只要全树总数不超过阈值就不会报 —— tripwire 的溯源能力归零。我们需要的是**可点名到具体文件**的基线（ESLint 的 per-file 结构正是为此） |
| 3 | **内联抑制注释**（`// eslint-disable-next-line`） | 需修改卡内容 —— 卡在**业务工作区**（`workspaces/<project>/`，非本仓），ai-system 无权也不应改业务侧产物；且内联注释会在卡片被人重写时丢失 |
| 4 | **stylelint `--suppress` / microsoft `eslint-bulk`** | 与采纳项 1 同构，无增量信息；`eslint-bulk` 的 `prune` 语义已在采纳项 4 覆盖 |
| 5 | **在 CI 中定期 `--regenerate-todo` 式重基线** | RuboCop 官方文档点名其为反模式（会 legitimize 新增违规）。本提案采纳其反面：基线**写一次即冻结** |

### 映射

| 外部原则 | 落到本系统哪一层 | 复用既有机制 | 受何约束 |
|---|---|---|---|
| 存量基线文件 + 规则只对新增生效（ESLint） | 门禁层（`cli/tests/`）+ 新增 fixture | 既有 `skipTest("workspaces 不可用")` 约定；unittest 原生 | 本仓不得写业务工作区；fixture 须提交入库（对齐 ESLint「commit this file」） |
| 恶化即报，不吸收（ESLint count 语义） | 门禁语义 | 既有 message 措辞（「若非空说明被批量改过」） | 必须保持**零容忍**语义：冻结前卡出现**任意一个**标记即 ERROR，不设计数容差 |
| 基线可逐条摘除（RuboCop） | 门禁层 | `tools/check.py` 既有检查编排 | 摘除须显式（改 fixture），禁止自动重生成 |
| ratchet 而非 re-baseline（RuboCop 官方） | 门禁层 | —— | **禁止**任何自动吸收路径；基线只减不增 |
| 不采纳日期阈值 | —— | —— | 前置条件在本系统**不成立**（无可靠创建时间来源，见上表 3 条实测） |

## 3. Options

| 方案 | 内容 | 优势 | 代价 |
|---|---|---|---|
| **A. 冻结前基线 fixture（推荐）** | 两条断言改为：仅对**冻结前卡集合**（显式路径清单，提交入库）断言零标记；集合外的卡（新卡）不参与该断言 | 保住 tripwire 原意（历史卡未被批量改写）；T-027/T-028 自然转绿；`check.py` 恢复全绿；不碰模板与卡内容 | fixture 约 **148 条路径**（全工作区 150 张卡减去 T-027/T-028）；需处理条目失效（卡被归档/重命名） |
| B. 反转断言为正向要求 | 断言改为「冻结后新建卡**必须**带标记」 | 直接编码模板规范；自动覆盖未来所有卡；无 fixture 维护 | **会把 T-025 / T-026 变成新失败**（二者同样无标记且晚于冻结），需连带裁定其合规性 —— 把一个红灯换成另一个红灯，且把问题推给业务侧 |
| C. 放宽阈值（同 RuboCop `Max:`） | 允许全树 N 张卡带标记 | 改动最小 | 溯源能力归零；同采纳表不采纳项 2 |
| D. 删除两条断言 | 承认 tripwire 无价值 | `check.py` 全绿 | **等于删门禁**，无任何替代防护；不采纳 |
| E. 从新卡删标记（报告选项 Ⓒ） | 改 T-027/T-028 内容 | 立即全绿 | **有实证功能代价**：`classify()` 依赖标记（`task_card.py:137-142`），删后 T-028 的 develop 资格自动化失效；且违反模板 `:17/:43/:46` |

## 4. Recommendation

**方案 A**。理由：

1. **它是唯一不产生新红灯、也不牺牲门禁能力的选项。** B 把问题转嫁给业务侧（T-025/T-026 合规性裁定），C 牺牲溯源，D 删门禁，E 有实证功能代价。
2. **有双重成熟实践背书**（ESLint bulk suppressions / RuboCop auto-gen-config），且两者独立收敛到同一形态 —— 不是单点经验。
3. **基线是闭集且写一次即冻结**（采纳表第 4 条）：不会再有 2026-10-01 之前创建的卡，故基线**永不增长**，只需在卡被归档/改名时删条目。这直接规避了「fixture 无限膨胀」。
4. **保留 tripwire 原有防线**：交接报告担心红灯常态化会「诱导他人顺手删标记」（选项 Ⓒ）。方案 A 让 T-027/T-028 的合规状态**合法化**，从根上消除该诱导路径 —— 比单纯压掉红灯更治本。

## 5. Proposed Changes

### 5.1 新增基线 fixture

- **路径**：`cli/tests/fixtures/task-card-pre-freeze-baseline.txt`
- **格式**：每行一个 workspace 相对路径（`rglob` 口径，如 `202610-public-security-storage-no-ai-parse-optimization/openspec/changes/.../cards/T-001.md`）；`#` 开头为注释行；文件头注释记录冻结基准（`f26c97c` / `f182c38` / `40be3a4`，2026-10-01）与「本文件写一次即冻结，只允许删条目」的纪律。
- **内容生成**：实施时按「**2026-10-01 之前已存在的卡**」全量枚举。**每条须有可追溯依据**（`Date` 字段 / `回填说明` / 命名连续性）；**无法判定的卡不得默认归入**——按 `git log` 无法回溯（工作区非 git 仓），此类条目须在实施记录中逐张列出判定依据，不得静默猜测。

### 5.2 修改两条断言

| # | 文件 | 改动 |
|---|---|---|
| 1 | `cli/tests/test_task_card_eligibility.py:216-224` | 扫描集 = 基线卡集合（而非全树）；断言语义与 message 同步改为「**冻结前**卡不应带轴标记」；**保留** `:224` 的 `classify()` 抽样断言但改为对**基线卡**抽样（消除该测试对 `rglob` 顺序的依赖 —— 交接报告 §2 提到的附带脆弱性） |
| 2 | `cli/tests/test_task_card_baseline.py:148-153` | 同上，扫描集改为基线集合；message 同步 |
| 3 | 新增共享 helper | 两个测试文件共用「读基线 + 定位卡路径」逻辑，避免同一判据两份实现漂移 |

### 5.3 明确不做

- 不改 `templates/prompts/tasks-template.md`（规范侧正确，无需改）
- 不改 `skills/task-splitter/workflow.md`
- 不改任何卡片内容（T-027/T-028 保持现状 —— Q3 裁决「保持」）
- 不改 `tools/checks/task_card.py`（`classify()` 语义正确）
- 不裁定 T-025 / T-026 的合规性（属方案 B 的连带范围，本方案不涉及）

## 6. Validation Plan

| # | 验证 | 方法 | 通过标准 |
|---|---|---|---|
| V1 | 基线文件自洽 | 断言 fixture 中每条路径**实际存在**；且**覆盖全树除 T-027/T-028 外的所有带标记卡** | 0 条失效路径；T-027/T-028 **不在** fixture 内 |
| V2 | 原始症状消除 | 跑两条测试 | 由 2 failures → **0 failures** |
| V3 | **门禁自证（关键）** | **变异验证**：向一张**冻结前卡**（如 T-013）注入 `CODE_WORK_MARK` → 测试必须失败；还原 → 必须通过 | 「弄坏→必报」「还原→必过」双向成立。**本项不可省略** —— 否则无法区分「基线化」与「删门禁」 |
| V4 | 不误伤新卡 | 向一张**非基线卡**（T-027）注入标记 → 测试必须**仍然通过** | 基线不吸收新违规的语义正确（对齐 ESLint / RuboCop） |
| V5 | 顺序无关性 | 打乱 `rglob` 返回顺序（构造夹具） | `classify()` 抽样断言结果不变（消除交接报告 §2 的附带脆弱性） |
| V6 | 门禁跑批 | `check.py` / `repo-lint` / `path-audit` / 全量单测 | `check.py` **0 error**；全量单测 0 failures |

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | **fixture 规模与维护面**（约 148 条；`archived/` 下 22 张卡会随归档流转） | ① 基线**只减不增**（闭集）；② 条目失效（路径不存在）判为 **WARN 而非 ERROR**，避免归档/重命名造成红灯 —— 但**「带标记」仍为 ERROR**（R2 的零容忍不被削弱）；③ 提供条目摘除说明于 fixture 头注释 |
| R2 | **基线退化为纯豁免**（把门禁悄悄关掉） | V3 变异验证为**强制门禁项**（§6 标注不可省略）；对齐 ESLint 的「恶化即报」语义：冻结前卡出现**任意一个**标记即 ERROR，不设计数容差 |
| R3 | 基线条目遗漏（某张冻结前卡未被登记 → 后续被批量加标记时漏报） | V1 强制核对「全树带标记卡 ⊆ 非基线卡」；实施时逐张记录判定依据，遗漏项在实施记录中可审计 |
| R4 | 交接报告 §8 担心的**诱导错误修复**（他人见红灯而删标记） | 本方案使 T-027/T-028 转绿即从根上消除诱因；**不**额外加文档说明（避免制造「此处曾有异常」的新记忆负担） |
| R5 | 深层流程缺陷（同批次落地未做互斥检查）未修 | **显式登记为留债**，不在本提案范围；建议后续在门禁 authoring 纪律中补「新增断言须验证不会与新规范互斥」一条（可另立提案） |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-10-16 |
| User (AI Maintainer operator) | 裁定方向（2026-10-16，maintain on-demand 收尾 M2 时求证）：采纳**解读甲**（触发器过宽）+ **冻结前集合 fixture**，即 §3 方案 A。owner 侧同时给出三项证据结论：① 根因补充 = 模板与两条触发器**同日同批次落地**（`f182c38`/`f26c97c`/`40be3a4` @ 2026-10-01），测试从未「先绿后红」；② Q2（机器可判据）**日期类判据全部实测失效**（`**Date**` 大量缺失且可变、mtime 混淆创建与编辑、工作区非 git 仓），闭集 fixture 是唯一满足该测试「不重新解析自然语言」边界的方案；③ Q3（T-027/T-028 是否调整）**保持现状** —— 删标记会使 `classify()` 失效 | 2026-10-16 |
| User (AI Maintainer operator) | **批准实施**（2026-10-16）：裁决方向后指示「实施」。实施前 owner 已明确提示卡点 —— §5.1 要求逐张判定「哪些卡属冻结前」，而工作区非 git 仓、5 张卡无 `**Date**`，**该判定无法在不猜测的前提下完成**；owner 指示实施后，收尾侧以「观测口径」化解（见 Implementation Record 的偏离登记），未回到用户重问 | 2026-10-16 |

---

## Implementation Record

### 批 1（2026-10-16）

| 文件 | 变更 |
|---|---|
| `cli/tests/fixtures/task-card-axis-baseline.txt`（新） | 148 条零标记卡路径 + 头注释（背景 / 观测口径 / 只减不增纪律 / 失效条目处理） |
| `cli/tests/task_card_baseline_scope.py`（新） | 共享判据：`baseline_relpaths()` / `baseline_cards()`（返回存在 + 失效两类）/ `cards_with_marker()`。两个测试共用，避免同一判据两份实现漂移 |
| `cli/tests/test_task_card_eligibility.py` | ① 扫描面 `rglob` 全树 → 基线集合；② 原 `:224` 单张抽样 → **遍历全部基线卡**（消除顺序依赖）；③ 新增 `test_axis_baseline_detects_injected_marker`（V3 门禁自证） |
| `cli/tests/test_task_card_baseline.py` | 扫描面同上收敛，message 同步 |

### 偏离登记：§5.1 的「按 2026-10-01 前枚举」改为「观测口径」

§5.1 原文要求「按 **2026-10-01 之前**已存在的卡全量枚举，每条须有可追溯依据」。实施时该要求**在不猜测的前提下无法完成**——这正是 owner 实施前明确提示的卡点。实际采用的口径：

> **基线 = 当前不含任何轴标记的全部卡**（实测 148 张），不做任何创建时间推断。

**为何这是偏离而非降级**（三条理由）：

1. **对 tripwire 行为等价**：该 tripwire 关心的是「现有零标记卡是否被批量加上标记」，观测口径精确覆盖该语义。
2. **严格更保守**：日期口径下若对 5 张无 `Date` 的卡猜错并排除，猜测失误的卡将**失去保护**；观测口径 148 张**全保护**，不存在需要判断的个体。
3. **更贴合 §1.2 的门禁边界**：`test_task_card_eligibility` 声明边界 2「不重新解析自然语言」——观测口径**完全不做时间解析**，比日期口径更贴合。

**代价（明示）**：基线语义从「冻结前的历史卡」变为「当前未带标记的卡」。若将来某张**新卡被创建为无标记**（模板违规，属选项 B 范围，本提案未选），它不会进入基线 —— 即 tripwire 不覆盖「新卡漏写标记」。该覆盖缺口与本提案 §5.3「不裁定 T-025/T-026 合规性」一致，属**已知未覆盖范围**，非本方案缺陷。

### 验证（V1–V6 全跑）

| 项 | 方法 | 结果 |
|---|---|---|
| V1 基线自洽 | 逐条核对存在性 + 覆盖率 + 带标记数 | 148 条 / 去重后 148 / **0 失效** / 覆盖 148-of-150；非基线卡**恰为** T-027 / T-028；基线内带标记 **0** |
| V2 症状消除 | `check.py` | `FAIL: 1 error` → **`PASS: 2 warning(s)`**（2 warn 为开放提案/开放项提示类） |
| **V3 门禁自证** | 对**真实**基线卡 T-013 注入标记 → 跑测试 → 还原并校验 sha256 | 注入 `CODE_WORK_MARK` → **2 例失败**；注入 `BASELINE_MARK` → **1 例失败**；还原后 sha256 `18eab4a0…` **与原始逐字节一致**（`cmp` 通过，卡内 0 残留） |
| V4 不误伤新卡 | 非基线卡带标记 | 2 张（T-027/T-028）带标记且**不触发**断言 ✅ |
| V5 顺序无关 | 200 次随机排列 | 判定结果集合 `{True}` = **顺序无关**；并**实证报告 §2 的脆弱性属实** —— 合成「带标记且 Code Work 已完成」的卡置于组首/组尾，旧 `cards[0]` 抽样分别得 `not_eligible` / `undetermined`，同组卡仅顺序不同结果即不同 |
| V6 门禁跑批 | 全量单测 + 三工具 | 全量单测 **1268 项 / 0 失败**（三轮以来首次全绿）；`repo-lint` 0/0/209；`path-audit` 0 broken；`workflow-command-audit` 0-0-0 |

### 过程中的一次操作失误（已纠正，留痕）

还原校验首次输出 `RESTORE_FAIL` —— 原因是把 `$BEFORE` 变量跨 `shell` 进程使用（每次调用是独立进程，变量为空），**并非文件未还原**。重新用 `sha256sum` + `cmp` 独立校验：备份与当前卡 sha256 完全一致、`cmp` 通过、卡内 0 命中。

教训：**验证证据不得依赖跨进程的环境变量** —— 校验必须能由本次调用自身重算得出，否则「验证」本身就成了不可复现的断言。

---

### 批 2 · 反向缺陷修正（2026-10-16 晚，提交后经外部评估发现）

**发现路径**：批 1 的实现引入了一个**方向相反**的缺陷 —— 由用户在追问 §5.1「每条须有可追溯依据」的背景与目的时暴露，**不是由批 1 的 V1–V6 验证发现的**。

**缺陷**：批 1 的观测口径把两个语义相反的群体合并为「须保持零标记」——

| 群体 | 零标记的含义 | 正确动作 | 批 1 基线 |
|---|---|---|---|
| 冻结前卡 | **正确**（模板从未适用） | 保持无标记 | ✓ |
| 冻结后卡（T-025 等 14 张） | **违规** | **补上标记** | ✗ 被错误豁免且惩罚修复 |

**实测证据**：给 T-025（冻结后创建、模板要求带标记）补上轴标记 → `FAILED (failures=2)`，即**按模板正确修卡被判违规**。危害方向与业务侧交接报告 §8 担心的「红灯催生删标记的错误修复」互为镜像 —— 本次红灯催生的是「别去修这张卡」。

**批 1 验证为何全部通过**：V1–V6 每一条问的都是「实现是否按设计工作」，**没有一条问「设计是否正确」**。V3 变异自证只验**触发性**（判据仍会触发），不验**语义等价性**（判据是否仍是原来的判据）—— 而本缺陷是语义错误，不是触发失效。

**修正**：基线口径由「观测：当前零标记的全部卡」改为「**可证冻结前**」。

| 项 | 批 1 | 批 2 |
|---|---|---|
| 纳入判据 | 当前零标记即纳入（148 张） | `Date < 2026-10-01`（28 张）**或** 无 `Date` 且 `mtime < 2026-10-01`（106 张）= **134 张** |
| 不可判者 | 无此概念（全部纳入） | 移出基线，显式登记于 `cli/tests/fixtures/task-card-axis-pending.txt`（**14 张**，tripwire 对其不做判定） |

**识别出的关键性质（批 1 遗漏）**：文件 mtime 是**单向可靠**的过滤器 —— `mtime < 冻结日` 可证「冻结后未被编辑过 ⟹ 必为冻结前卡」；但 `mtime ≥ 冻结日` **不可**证「冻结后创建」（可能是老卡在冻结后被编辑）。批 1 因未识别此性质，误判整条日期路径全堵死，遂转向了一个**语义错误**的替代方案。

**修正后验证**：冻结前卡 T-013（`Date=2026-09-04`，在基线内）补标记 → `FAILED (failures=2)`（该拦的仍拦住）；不可判卡 T-025 补标记 → `OK`（不再惩罚正确修复）。基线记账：134 + 14 pending + 2 合规新卡（T-027/T-028）= 150 全树卡，新增条目为空（只减不增），两集合 diff 完全一致。

**F4 闭合**：批 1 的 §5.2-3 承诺「两个测试共用共享 helper，避免同一判据两份实现漂移」，实际两份测试各自手写判据、helper 仅被自证用例使用。批 2 已改为两处均调用 `task_card_baseline_scope.cards_with_marker()`，`grep` 确认 `cli/tests/` 内该判据实现仅剩一处。

### 越界与撤回（2026-10-16，外部独立评估裁定）

**评估裁定**：新增 develop 取卡闸（`tools/task-card-gate.py` + `runtime-develop.md` Phase 1 Card Gate (A0)）属**未获授权的范围扩展**，要求**停止推进、恢复到已授权范围**，明确**不建议事后追认**（追认会把「实现已存在」误当「实现本已获授权」）。

**核实 10-01 原始约定**（评估者未读仓库，其依据为转述；此处补一手证据）：

| 提交 | 原文 |
|---|---|
| `40be3a4`（impl-b） | 「新增 tools/checks/task_card.py（**task governance，非 Gate**）」+「**未碰 Runtime / Registry / Stage 6 / Gate**」 |
| `f26c97c`（impl-c） | 「**不接入 develop 前置判定**，只解决『baseline 信息如何可靠记录』」+「未碰 Runtime / Registry / Stage 6 / Gate」 |

⇒ 原作者**显式标注该模块「非 Gate」并显式回避了 Runtime**。把 `classify()` 接入 Runtime 硬规则直接违背该显式范围声明，裁定成立。

**处置**：已 `git checkout --` 还原 `templates/runtime/runtime-develop.md` 与 `tools/README.md`，删除 `tools/task-card-gate.py` 与 `cli/tests/test_task_card_gate.py`。还原经 `diff` 对 HEAD 校验**逐字节一致**。批 1 / 批 2 的 P96 授权内容**保留不动**。

**遗留**：取卡闸的准入语义（`undetermined` 在 develop 中如何处置、历史卡是否硬阻断、baseline 对账是否升级为拒绝）**仍待独立裁定**。若日后要实施，须先立提案明确上述语义，不得由维护操作直接写入 Runtime。