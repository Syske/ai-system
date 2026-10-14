# Change Proposal: P91 — Issue 记录指针统一参照系（ai-workspace 根 · 代码证据 checkout 定位）

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Contract（issue-policy §2 record-contract 的 source/evidence 书写规则增补 + 只读检测对接；不改注册表结构 / 状态机 / 词表；不触碰冻结语义） |
| Author | AI Maintainer |
| Created | 2026-10-14 |
| Reference | 用户裁定（2026-10-14：独立小 P · 不重开 P89 · 统一根帧 · 代码 checkout 定位 · 旧条目兼容边界 · 零新语法）；现状盘点与检测面测绘见 §1（全部为本仓实测） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 指针混帧：同一注册表内多种参照系并存（ISSUE-20261014-04 实证）

`reports/ISSUES.md` 的 `source` / `evidence` 字段在书写时未规定解析基准，导致同一 issue 内横跨多种参照系（修复前原文，2026-10-14 照录）：

- **ai-system 仓帧**（无顶层前缀）：ISSUE-01～03 的 `reports/proposals/P87-…`、`templates/runtime/runtime-verify.md` 等写法；
- **ai-workspace 根帧**：ISSUE-04 的 `outputs/change-impact/…`、`logs/change-impact-20261014-160436.md`；
- **OpenSpec 变更目录帧**：ISSUE-04 的 `contracts/migration.contracts.md`（省略 `workspaces/<project-id>/openspec/changes/<change-id>/` 前缀）；
- **代码 checkout 帧**：ISSUE-04 的 `knowledge-common/src/…/MigrationErrorConstants.java:38`（未标识仓库与 checkout；同名相对路径在 knowledge-api 的多个 worktree 中均可存在）。

代码提交号 `8240cefde` / `24e8fcc76` 未标识所属仓库。读者无法从指针本身机械判定「从哪个根解析」，只能人工猜测——同名相对路径不能判定为同一文件。

### 1.2 机械面缺口（实测，2026-10-14）

- `tools/path-audit.py` 的扫描面（`STANDARD_SCAN_DIRS`，tools/path-audit.py:10-20）不含 `reports/`；reports/ 仅经 P74 S2 的 `reports_markdown_link_errors` 检查 **Markdown 链接语法**（方括号文本 + 圆括号目标的链接写法）。
- `reports/ISSUES.md` 的 source/evidence 指针为**反引号裸路径**，当前不在任何解析 / 存在性检测面内 → `issue-policy` §5 Validate 第 3 步「source / evidence point at real artifacts」**无机械执行载体**（指针可验证性完全依赖人工）。
- `path-audit.py` 的顶层词表（tools/path-audit.py:122-129）不含 `outputs` / `logs` / `contracts`；输出只有 broken / OK 二元，无「定位信息不足」分级概念，无仓库 / 分支 / 提交概念。

### 1.3 现状盘点（01～04 待修正指针 → 真实目标；8/8 实测存在，从 ai-workspace 根逐条 `test -e`）

| # | 字段（修复前） | 现书写（帧） | 真实目标（根帧写法） | 实测 |
|---|---|---|---|---|
| 01 | Source | `reports/proposals/P87-ENVIRONMENT-CONTEXT-ATTRIBUTION.md`（ai-system 仓帧） | `ai-system/reports/proposals/P87-ENVIRONMENT-CONTEXT-ATTRIBUTION.md` | OK |
| 02 | Source | `reports/proposals/P88-ISSUES-MECHANISM.md`（ai-system 仓帧） | `ai-system/reports/proposals/P88-ISSUES-MECHANISM.md` | OK |
| 02 | Evidence | `grep … templates/runtime/runtime-verify.md`（命令内目标文件） | `ai-system/templates/runtime/runtime-verify.md` | OK |
| 03 | Source | `reports/proposals/P88-ISSUES-MECHANISM.md`（ai-system 仓帧） | `ai-system/reports/proposals/P88-ISSUES-MECHANISM.md` | OK |
| 03 | Evidence | `grep … templates/runtime/runtime-develop.md`（命令内目标文件） | `ai-system/templates/runtime/runtime-develop.md` | OK |
| 04 | Source | `outputs/change-impact/261014-ipd-security-migration-merge/change-impact-report.md`、`logs/change-impact-20261014-160436.md`（根帧） | 不迁移（已合规） | OK |
| 04 | Evidence | `contracts/migration.contracts.md` §6（OpenSpec 帧） | `workspaces/202610-public-security-storage-no-ai-parse-optimization/openspec/changes/202610-public-security-storage-no-ai-parse-optimization/contracts/migration.contracts.md` §6 | OK |
| 04 | Evidence | `knowledge-common/src/…/MigrationErrorConstants.java:38`（无 checkout 定位） | `knowledge-api` worktree（见下）内同路径 | OK |
| 04 | Evidence | 提交 `8240cefde` / `24e8fcc76`（无仓库标识） | `knowledge-api` 仓库提交（worktree `workspaces/202610-public-security-storage-no-ai-parse-optimization/worktrees/knowledge-api-cc20260902_ipd_security-migration_knowledge-api/` 内 `git cat-file -e` 可解析） | OK |

## 2. Root-Cause

1. **契约未定义书写参照系**——`issue-policy` §2 只给出 source/evidence 的含义与示例（`logs/review-…`），未规定解析基准；跨工作流运行时（develop / review / verify / change-impact / maintain）各自在不同 cwd 下书写引用，按「当下上下文」落笔。
2. **无机械反馈面**——ISSUES.md 不在任何路径检测扫描面内（§1.2），混帧从不产生告警；「声明存在但无执行载体」的既有病理在指针书写上重演。
3. **跨仓 / 跨 checkout 证据无定位约定**——同名相对路径不能判定同一文件；代码证据的仓库、checkout、分支、提交要素无书写要求。
4. **兼容边界未定义**——若不先冻结「既有条目怎么办」，旧写法与新写法将长期并存，形成事实多帧。

## 3.1 外部成熟实践

> 采纳 / 不采纳 / 映射三部分齐备（proposal-policy §1.2）。出处为 2026-10-14 当次抓取的官方可核内容。

### 采纳

1. **RFC 3986 §5 / §5.1（相对引用解析与 base URI）**——出处：rfc-editor.org。原文：*"A relative reference refers to a resource by describing the difference within a hierarchical name space between the reference context and the target URI."*；*"A base URI must be established by the parser prior to parsing URI references that might be relative."* 采纳点：**解析之前必须先确立唯一基准**——相对写法离开基准不可解析；「统一根帧」即 base URI 的文本对照物。
2. **Bazel labels（跨包引用的显式化）**——出处：bazel.build 官方文档（Labels 页）。原文：*"Relative labels cannot be used to refer to targets in other packages; the repository identifier and package name must always be specified in this case."* 采纳点：**跨边界引用必须显式声明归属**；对跨仓库代码证据要求显式仓库标识，同源。
3. **SLSA provenance v1（构件的可追溯定位）**——出处：slsa.dev / SLSA provenance 规范。原文：*"resolvedDependencies captures these dependencies, if known."*（digest 字段示例：`sha256`、`gitCommit`）。采纳点：**依赖 / 证据以摘要定位**（提交号 = git 对象摘要）；「优先提交号」与之一致。

### 不采纳

1. **自定义 URI / 前缀语法**（如 `repo://…`、新增标记）——无既有消费面；与 git / 文件原生引用及「文件 + diff + 人工可读」纪律冲突。书写继续使用**自然路径 + 自然语言标注**。
2. **绝对文件系统路径**——跨机器 / CI checkout 不可移植；本仓 `path-audit.py` 的 FALSE_POSITIVES 已有 `D:\…`、`~/.config/…` 类引用误报前科（tools/path-audit.py:38-82），绝对路径是噪声源。
3. **代码索引 / SCIP / LSP 级定位体系**——形态与收益不成比例（沿用 P89 §3.1「不引入依赖、不建服务」纪律）；本仓版本化中心就是 git。

### 映射

| 外部实践 | 落到本系统哪一层 | 复用 / 约束 |
|---|---|---|
| base URI 先于解析（RFC 3986 §5.1） | source/evidence 书写规则：统一根帧 | 复用 issue-policy §5 Validate 第 3 步；不引入新语法 |
| 跨包显式归属（Bazel） | 代码证据的仓库 / checkout 标识 | 复用 git（仓库 + worktree + branch + commit）；自然语言标注 |
| 摘要定位（SLSA digest） | 代码证据优先提交号 | 复用 `git cat-file -e` 可机械核验 |
| 校验左移 + 只读检测 | 检测对接：ISSUES.md 指针解析纳入只读检测 | 复用既有 `path-audit.py` / `check.py` 框架（实测可挂载）；不自动修复 |

## 3. Options

| 选项 | 内容 | 评估 |
|---|---|---|
| A 纯文档纪律 | 只写用法约定，不做检测 | 不足：重复「声明无执行载体」病理（§2-2）；混帧仍不可机械发现 |
| **B 契约增补 + 复用既有检测框架（本提案）** | source/evidence 书写规则入 issue-policy（获批后实施）；指针解析纳入只读检测（获批后） | 采纳：零新语法、零依赖、零注册表结构变化；完全兼容 P88 冻结面 |
| C 独立语法 / 新注册表体系 | 引入专用引用语法或独立索引 | 否决：与 P88 单一注册表裁定冲突；过度设计 |

## 4. Recommendation

**采纳方案 B**。五项固化设计：

| # | 规则 | 要点 |
|---|---|---|
| ① | **统一书写参照系** | 所有 `source` / `evidence` 指针以 **ai-workspace 根目录** 为书写参照系，保留目标顶层目录前缀（`ai-system/`、`workspaces/`、`outputs/`、`logs/` …）。统一的是**书写参照系**，不是要求证据同仓——跨仓证据仍属其所在仓，但路径从根写起 |
| ② | **代码证据 checkout 定位** | 代码证据必须显式标识：所属仓库 + checkout 定位信息（worktree 相对路径）+ 分支或提交号（**优先提交号**，保证历史可追溯）。仅凭相同相对路径不得判定为同一文件 |
| ③ | **检测分级** | 四层检测：①路径可解析（帧唯一可判）②目标确实存在 ③checkout 定位信息完整（代码证据）④分支 / 提交下证据可验证（git 对象存在）；输出三分：**路径不存在 / 路径存在但定位信息不足 / 证据定位有效**。「文件存在」≠「证据有效」 |
| ④ | **兼容与迁移** | 既有条目（ISSUE-20261014-01～04）**一次性迁移、不设 grandfather**；例外的唯一合法来源 = 契约明示裁定且须写明适用范围；**例外不得成为新条目默认写法** |
| ⑤ | **边界** | 不重开 P89、不扩其范围；不改注册表结构 / 状态机 / 处置词表；不改 `target` 词表与语义；不引入新指针语法；检测为只读、不改变任何 Gate 判定 |

范围声明（用户裁定原话）：统一 Issue Registry 的证据指针参照系，使现有治理机制能够机械验证证据定位，同时保持单一注册表和 P89 既定边界。

## 5. Proposed Changes

**本立案批不修改已冻结的 `issue-policy` 本体，不修改任何检测器**；下列 1–4 为拟变更（获批后实施），5 随本立案批执行。

| # | 变更（拟） | 落点 | 批次 / 状态 |
|---|---|---|---|
| 1 | §2 表格 `source` / `evidence` 两行 Rule 增补：统一参照系句 + 代码证据 checkout 定位句 | `governance/policies/issue-policy.md` | 待评审（获批后实施） |
| 2 | §5 Validate 第 3 步增补：「按统一参照系可机械解析；代码证据定位信息完整」 | 同上 | 待评审 |
| 3 | §8 Enforcement 表新增一行：source/evidence 指针解析（分级输出）挂只读检测 | 同上 | 待评审 |
| 4 | 检测实现：新增 `tools/checks/` 领域子模块（暂名 `issue_pointers.py`）并在 `run_all()` 登记；含 ③④ 层 Git 校验；不变更 `path-audit.py` 输出契约、不新增 pre-commit 闸（Q2 裁定见 §8） | `tools/checks/` | 获批后实施（前置：§9 条文审批在先） |
| 5 | 既有条目迁移：01～04 按①②③补写（一次性；不设 grandfather） | `reports/ISSUES.md` | **随本立案批执行**（见注册表迁移提交） |

### 5.1 明确不做

- 不修改 P88 裁定的任何冻结面：字段集 / 状态机 / 处置词表 / 单一注册表 / 授权规则（`issue-policy` §2–§4 语义零触碰）。
- 不重构注册表、不拆分 issue、不引入新指针语法、不改 `target` 词表。
- **不重开 P89**、不扩大其 V1 范围。P89 现状（2026-10-14 复核：Status=Proposed、Review Log Pending；`config/registry-index.yaml` 不存在、全仓零引用、无实施提交——「已落地」的印象确认为误，实为 P74 S2 报告目录迁移及其检测配套）。检测对接复用**既有** `check.py` 线性聚合框架（可复用机制复核见 §8.4）；Q5 已裁定独立实施、后续按需登记（§8.4）；本提案不修改 P89 文本、不预设其裁定。
- 检测只读：不自动修复、不批量改写存量、不改变任何 Gate 判定（P88 裁定④延伸）。

## 6. Validation Plan

**立案批（本批执行，2026-10-14）**：

1. 盘点：§1.3 全部目标从 ai-workspace 根 `test -e` 8/8 通过；提交号在 knowledge-api worktree 内 `git cat-file -e` 通过。
2. 迁移：01～04 按①②③补写后，全部指针从根帧可解析（逐条复测）。
3. 门禁：`check.py` / `proposal-audit` / `path-audit` 复跑，**文件化脚本捕获真实退出码**（`proposal-audit` exit 1 为 leftover 常态，告警归零 ≠ 退出码归零）。

**实施批（获批后）**：

1. 四层检测实现并按③输出三分 + 未覆盖 / 未分类计数（不映射 error / warn；§8.2）；**失效证明**：构造样例（不存在路径 / 存在但缺定位标注 / 有效定位 / 无指针 evidence），输出必须可区分。
2. 存量不炸：迁移已完成（本批），检测上线以 0 新增 ERROR 为准入。
3. 行为验收：新登记条目违反参照系 → 检测报出；合规条目 → 不报；任何检测不改变既有 Gate 判定。
4. 契约先行核验：实现不得引入 §9 条文未规定的判定规则——检测器不发明规则（边界 1）。

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | 规则上线后与历史条目冲突 | 迁移策略先于检测上线（④）；01～04 本批完成；检测以「存量不炸」为准入 |
| R2 | 帧歧义残留（同一相对路径在两处存在） | 根帧唯一化 + ③层输出「帧不可判」；代码证据要求 checkout 定位（②），杜绝「同名即同一」 |
| R3 | 例外条款被滥用为默认写法 | 例外唯一合法来源 = 契约明示裁定 + 适用范围必须写明；**例外不得成为新条目默认写法**（④） |
| R4 | 被误读为扩围 / 重开 P89 | §5.1 显式边界；本提案不触碰 P89 文本与其待裁定项 |
| R5 | 命令内路径与指针的边界争议 | 规则只定义 source/evidence 中「产物指针」写法；命令原文保持证据忠实性；边界口径列入评审待裁定（见下） |

---

## 8. Q2 / Q5 裁定记录与冻结方向（2026-10-14，用户裁定）

三条边界（贯穿 Q2 / Q5）：

1. **契约先于实现**——检测器只执行已批准的判定规则，不自行发明规则；四层判定语义、③层识别口径、标注形式、非路径证据处理策略均须先入契约（拟条文见 §9）。
2. **独立上线，不扩大 P89**——本检测属 `issue-policy` 域；后续若统一检测登记管线适合承载，再做登记适配，不反向扩大 P89 V1。
3. **最小侵入**——复用现有检查框架；不改变 `path-audit.py` 既有输出契约；不顺带新增 pre-commit 闸。

### 8.1 四层判定语义（冻结方向）

| 层级 | 判定问题 | 通过条件 |
|---|---|---|
| ① 根帧 | 指针是否遵循统一参照系？ | 使用 ai-workspace 根帧，保留顶层目录前缀 |
| ② 路径存在性 | 指针能否解析到实际对象？ | 按指针类型解析，目标存在 |
| ③ 定位充分性 | 是否足以确定目标对象或代码证据所在的 checkout？ | 满足获批契约规定的最小定位标注 |
| ④ 提交可验证性 | 声明的代码版本能否通过 Git 验证？ | 仓库、分支或提交标识满足契约，且声明的提交可验证 |

④层细则：不得简单要求每条代码证据同时具备仓库、分支、提交三项——按契约允许的组合分别验证（如「仓库 + 提交」或「仓库 + 分支」）；分支存在不必然证明证据对应的具体代码版本，是否要求固定提交由契约明确（拟条文见 §9.1）。

### 8.2 三分输出与闸门等级（初始映射，最终以契约为准）

| 检测结果 | 等级 | 含义 |
|---|---|---|
| 定位有效 | 不输出错误或警告 | 所有适用层级均满足 |
| 定位不足 | `warn` | 能识别证据，但无法依据当前信息确认定位充分性 |
| 明确违反契约 | `error` | 根帧错误、路径不存在，或明确违反已批准的版本定位规则 |

- 「定位不足」与「检测器无法判定」不得自动等价：前者 = 证据确实缺少契约要求的信息；后者 = 检测器无法可靠判断。两者是否合并输出，由契约明确。
- 第一版只接入 `check.py` 既有检查流程；**暂不新增 pre-commit 闸**——仅在实际运行结果证明维护期检查不足以控制风险时，再单独评估提交期拦截。

### 8.3 实现约束（Q2 裁定附带）

- 落点：`check.py` 的 `checks/` 子模块；沿用现有线性聚合模式新增一个领域检测模块（暂名 `issue_pointers.py`）。
- 不抽象通用指针框架、不改造现有检测项、不变更 `path-audit.py` 输出契约（`BROKEN (N)` 行与 `BROKEN` / `ABSOLUTE` 分区被既有工具与测试消费）。
- 检测对象为 `ISSUES.md` 的 `source` / `evidence` 字段（结构化抽取），非全仓路径 token 扫描。
- 独立模块容纳路径解析与必要 Git 验证，Git 依赖集中于本检测项（`path-audit.py` 现为纯文件系统工具，零 Git 调用）。
- 检测逻辑与登记方式分离，便于未来检测管线适配。

### 8.4 Q5 裁定：独立实施，后续按需登记

- P91 获批且 Q2 实现与判定口径明确后，可在既有 `check.py` 框架内独立实现、测试、上线——**不以 P89 的评审或登记为前置条件**；该裁定不因 P89 状态而变化（不预设 P89 状态）。
- 未来若存在统一检测登记机制，再进行适配；**登记适配不得改变检测规则本身**。
- 实施前复核 P89 实际状态与可复用登记 / 调用机制（2026-10-14 复核：P89 Proposed 未实施，见 §5.1；可复用机制 = `check.py` → `checks/__init__.py` 的 `run_all()` 线性聚合 + 子模块 `check_*(c)` 形态），不因状态描述冲突重开 P89。
- 存量条目的迁移与兼容策略按 P91 获批契约执行（拟条文见 §9.2；一次性迁移已随立案批完成）。

---

## 9. 补齐草案：③层识别口径与旧条目兼容策略（拟条文，待契约审批）

按边界 1「契约先于实现」——以下为 ③ 层与兼容策略的最小判定规则草案，经审批后并入 `issue-policy` 增补（§5 拟变更 1–3 的实施内容）；检测器只执行下列规则，不自行发明。

### 9.1 ③层最小识别口径（拟条文草案）

**(a) 代码证据的可识别性**（不以直觉猜测；本条钉死识别面）：

- 指针目标位于代码 checkout 容器内（`workspaces/<id>/worktrees/…`，及未来等价的 `projects/` / `repositories/` 容器）→ 代码证据；
- 或指针显式携带仓库 / 版本标识（形态见 (b)）→ 代码证据；
- 其余指针按一般产物指针判定（① 根帧 + ② 存在性），不施加 (b) 要求。

**(b) 定位标注的最小形式**：

- **完备定位 = 仓库 + 提交号**：提交号须可通过 Git 对象验证（`git cat-file -e`，仓库标识用于收束解析范围）；通过即 ③「定位有效」。worktree 路径与分支为增强信息，可省略（提交号在场时允许有条件省略——Q3 的裁决方向）。
- **过渡定位 = 仓库 +（worktree 路径）+ 分支**（提交产生前的在途证据）：③ 判「不足」（warn），提示提交产生后补录提交号；分支存在不证明证据对应版本，不以分支单独构成完备定位。
- 缺仓库标识的代码证据 → ③ 判「不足」（warn）；无任何可识别标识 → 按 (c) 处理。
- 说明：本草案选择「提交号为完备认定」（分支仅过渡）；备选口径「仓库 + 分支」定为可接受形态未被采纳，该选择随契约审批最终裁定。

**(c) 标注形式与词表（不新增语法）**：

- 沿用自然语言标注 + 反引号指针；关键字面固定为「仓库」「worktree」「分支」「提交」四词（含等价英文词形），值以反引号包裹；提交号形态为 7–40 位十六进制。
- 不引入新的标记语言、特殊 token、额外字段（零新语法）；除上述词表外检测器不得发明新的识别规则。

**(d) 非路径证据与无法判定内容**（不把不确定性伪装成错误，也不伪装成通过）：

- `evidence` 无任何指针（如纯命令输出）→ **不判失败、不判有效**；跳过并计入「未覆盖」计数（诊断输出，不映射 error / warn），作为检测边界记录。
- 检测器无法可靠分类的内容 → 输出「无法判定」（不默认通过）；与「定位不足」是否合并输出随契约审批明确（§8.2）。
- 当前无法可靠识别的情形先记为检测边界，检测器**不得自行扩大检测范围**。

### 9.2 旧条目兼容策略（拟条文草案）

- **一次性迁移已完成**（ISSUE-20261014-01～04，随立案批，2026-10-14；迁移仅补参照系与定位标注，不改 issue 身份与实质内容）。
- **不设 grandfather**：契约生效后全部条目（含 2026-10-14 前登记）适用同一判定规则；检测上线以「存量 0 新增 error」为准入（存量违规基线 = 0，已由迁移达成）。
- **例外的唯一合法来源 = 契约明示裁定**，且须写明适用范围；**例外不得成为新条目默认写法**。
- 未来无法迁移或存在争议的条目：不设自动豁免；按 `issue-policy` triage / 评审流程裁定，结论按既有维护纪律在条目内留一行理由。

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Q2 / Q5 裁定通过**——Q2：检测实现落点为 `check.py` 的 `checks/` 子模块（四层语义与口径方向见 §8.1–8.3）；Q5：独立实施、后续按需登记，不绑定 P89 评审进度（§8.4）。Q1 / Q3 / Q4 随 §9 条文补齐后随契约审批 | 2026-10-14 |

**待裁定项状态（2026-10-14 修订）**：

1. 迁移策略确认：已按指示执行——01～04 一次性迁移、不设 grandfather，随立案批完成（`acb6c81` / `e11a1ee`）；**兼容条文拟于 §9.2**，随契约审批。
2. 检测实现落点：**已裁定**（Q2）——`checks/` 子模块；实现约束见 §8.3。
3. checkout 定位完备写法：方向已冻结（§8.1 ④层细则）；最小形式与省略规则拟于 §9.1，随契约审批。
4. 命令与指针的边界：**仍待裁定**——迁移中已按「目标路径按根帧书写、命令参数保持原文」执行（如 `-s cli/tests`、`PYTHONPATH=tools`）；该口径是否升格为条文待评审（与 §9.1 (a) 识别面相关）。
5. 检测上线时机：**已裁定**（Q5）——独立实施、后续按需登记；见 §8.4。
