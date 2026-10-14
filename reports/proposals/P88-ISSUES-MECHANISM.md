# Change Proposal: P88 — Issues 机制（跨工作流问题捕获与派发的最小契约）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（AIR 条款改写 + 新 policy + 注册表 + 门禁白名单与审计输出；不新增 workflow / runtime / command） |
| Author | AI Maintainer |
| Created | 2026-10-14 |
| Reference | 用户立案（2026-10-14）：任何工作流可提出 Issue，创建/处理/关闭遵循统一契约；登记不改变当前任务范围与 Gate 判定 |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 缺陷没有独立车道

运行中发现的缺陷，当前只有三条去路，每条都不对口：

| 现有车道 | 适用 | 为何接不住缺陷 |
|---|---|---|
| L1/L2/L3（AIR） | 属**当前任务**的实现调整 | 大量缺陷在任务范围外（off-scope）；登记它们不属于"调整当前任务" |
| 就地小修（proposal-policy §1.1） | 单点文档漂移 | 只覆盖文档类，接不住代码/测试/结构性缺陷 |
| P-proposal | 需设计决策 / 触及结构契约 | 重型；测试基建小修、单点代码缺陷够不上 |

**第四条通道不存在**——"有可核查证据、值得长期追踪、但不属当前任务、也够不上 P 提案"的缺陷，唯一去处是"埋进某份报告"，然后消失。

### 1.2 实证（全部本仓可复查；起草时逐条复核）

| # | 事实 | 证据 |
|---|---|---|
| E1 | `test_home_env` 裸跑 `FAILED (errors=1)`（`ModuleNotFoundError: No module named 'runtime_state'`；`PYTHONPATH=tools` 下 13/13 OK）。处置写了"留待独立提案处理"——不够格立 P 提案，也无处登记；P87 关闭为 Implemented 后随之沉没 | P87 实施记录 §实施期发现（观察项，未修）`:305-307`；本提案起草时实测复现（2026-10-14） |
| E2 | 验证运行**零捕获面**：`finding / issue / follow-up` 在 runtime-verify.md 零命中——验证中发现的范围外缺陷没有任何登记出口 | `templates/runtime/runtime-verify.md` grep 实证（2026-10-14） |
| E3 | 开发运行无 off-scope 处置：runtime-develop.md 全文 `issue` 零命中、off-scope 类条款零命中 | `templates/runtime/runtime-develop.md` grep 实证（2026-10-14） |
| E4 | `runtime-bugfix.md:91` Phase 1 Collect 列表含 `Related Issues`——**承诺收集相关 Issue，而系统从无 Issue 载体**（该输入项自诞生起恒为空承诺） | `templates/runtime/runtime-bugfix.md:91` |
| E5 | 无消费面的记录会老化：连有审计消费面的提案都挂着（P42 49 天 / P46 43 天，仍 Proposed）；散落缺陷只会消失得更快 | `reports/PROPOSALS.md` 状态与创建日期（截至 2026-10-14） |

**起草期核对（表外事项）**：① 两条拟引用的旧候选实证（`--report-only` 模板引用漂移、`--setup` checksum exit-0）实测均已被修（如 `0ef9477 fix(P79): format-jdt-c2 --setup checksum 失败曾返回成功（exit 0）`，2026-09-30）——无集中注册表时，"这条缺陷还活着吗"只能在仓库里人工重走全文，核对成本全额落在下一个起草者身上。② 随后发现**记录层未闭合**：`reports/README.md:112`（P79 行）两处文字（"`--setup` 缺陷未修·待单独裁定"、"runtime-develop 仍提及 `--report-only` 未处理"）与当前事实矛盾；`reports/README.md:116-117` P84 出现两行（旧版长文 + 收敛版并存）且 `:116` 行尾与 P78 行粘连（`||`，缺换行）。③ ②中的缺陷均属 L1 文档类（本轮为起草任务，不顺手修改），但"已修未闭合"这一形态直接作为 §4 设计点 6（闭合纪律）的输入。

### 1.3 用户裁定（2026-10-14）

> 纳入架构，尽早做最小设计，渐进接入工作流。**任何工作流都可以提出 Issue，但 Issue 的创建、处理和关闭必须遵循统一契约；登记问题不自动改变当前任务的执行范围，也不改变现有 Gate 的判定结果。**

---

## 2. Root-Cause

三件东西同时缺失，缺一不可：

1. **分流表缺车道**——P33「Issue Capture」（`AI_OPERATING_RULES.md:284-306`）已开分流门口，但两条车道全部通往变更管理（就地小修 / P 提案），缺陷没有第三条（§1.1）。E1 的"留待独立提案"正是无车道时的典型表现：写了去向，但去向下游没有形状。
2. **缺统一登记契约**——即使想记，也没有规定"记在哪、记什么字段、谁能改状态、关闭条件是什么"。E1/E2/E3/E4 四条缺陷无一条能在现行规则下获得可追溯的记录形态。
3. **缺消费面**——无巡检/工具读取这些记录，登记即腐烂（E5 先例；起草期又实测到"已修未闭合"）。根因与 P79 R1"声明而无消费者"同类。

---

## 3.1 外部成熟实践

> 依据 proposal-policy §1.2（2026-10-13 生效）。采纳 / 不采纳 / 映射三部分齐备。

### 采纳

1. **GitHub closing keywords（`Fixes #n`）**——出处：GitHub Docs《Linking a pull request to an issue using a keyword》。采纳点：**Issue 与修复动作的关联由修复方以稳定标识声明**（修复提交/报告引用 `ISSUE-<id>`），不靠事后人工对账。
2. **Jira Status vs Resolution 分离**——出处：Atlassian 官方 Jira 文档（`Status` 记录流程位置、`Resolution` 记录为什么关闭）。采纳点：**处理状态与处置结果正交**——与本仓 Gate V1 已冻结的 `stage`×`outcome` 正交同构（P79 附四）。
3. **Bugzilla / GitHub 的 duplicate 机制**——出处：Bugzilla《Closing a bug as DUPLICATE》、GitHub Docs（marking as duplicate）。采纳点：**重复是显式状态而非噪声**（保留链接指向原条，不静默删）。
4. **风险登记册（Risk Register）**——出处：ISO 31000:2018（风险管理）与 PMBOK Guide 的风险登记册实践。采纳点：登记册的价值在**捕获 → 评估 → 处置 → 周期复核四段闭环**，且 **accept-risk 是合法的处置结果**（与 P71 "No qualifying candidate is a valid outcome" 同构：不追求清零）。
5. **GTD 的 capture / clarify 两阶段与 two-minute rule**——出处：David Allen《Getting Things Done》。采纳点：**捕获零决策、澄清才分流**——"提出"低成本无判断（防"不知该不该记所以不记"）；能当场修的（two-minute rule）不进系统。

### 不采纳

1. **完整 Issue 平台功能（看板 / 指派 / 轮次 / 评分 / 通知）**——本仓无人类工作队列，消费者只有 AI 运行与巡检；引入即无消费者的复杂度（proposal-policy §1.2.4 第 3 类）。
2. **外部平台（GitHub Issues / Jira）作为 V1 存储**——前提不成立：本系统运行在本地工作区，未配置任何远程 tracker；治理状态拆两处会打破单源。`id` 与关联关键字设计可平滑平移，但不做 V1 集成。
3. **所有 Finding 强制转 Issue**——与 runtime-review 既有纪律直接冲突（"Findings with no evidence are dropped, not softened"，`runtime-review.md:288`）；强制转化会制造伪 Issue 池。
4. **severity 自动评分 / Issue 数量指标**——与 P77 §12.5 危险 KPI 禁令同构（为关闭率而关条、为处理量而立条）。severity 不进最小模型；数量仅做"未关闭计数"的提示性输出。

### 映射

| 外部实践 | 落到本系统哪一层 | 复用 / 约束 |
|---|---|---|
| capture / clarify 两阶段 | AIR「Issue Capture」节（:284-306）扩为分流总入口 | 复用 P33 触发条款与 JIT 加载纪律 |
| Status×Resolution 正交 | `issue-policy` 的 `status` × `disposition` | 复用 P79 附四正交纪律 |
| closing keywords | 修复提交 / 报告引用 `ISSUE-<id>` | 复用 P62 `T-<id>` 追溯先例 |
| Risk Register 四段闭环 | maintain 巡检消费面 + proposal-audit 未关闭计数输出 | 复用既有维护节奏，不建新节奏 |
| duplicate / accept-risk | status 枚举与处置出口 | 与 P71 合法空结果纪律一致 |

约束：不触碰 Gate V1（Registry / Runner / Interpreter）；不新增 workflow / runtime / command；reports/ 新增文件须过 P74 S1 白名单（同步 proposal-policy §6.1）。

---

## 3. Options

| 选项 | 内容 | 评估 |
|---|---|---|
| **A 维持现状** | 缺陷继续散落报告 | 否决：E1-E4 均为现行事实，起草当天又新产出记录层缺陷——缺陷在持续产生，车道为零 |
| **B 重型方案** | 新 workflow + runtime + 平台功能 + 服务代码 | 否决：违背最小变更；本仓已生产过三次"声明而无消费者"（P79 R1）；B 的多数组件在 V1 无真实消费者 |
| **C 最小契约（推荐）** | 契约（新 policy）+ 注册表（ISSUES.md）+ 触发车道（AIR 一条）+ 消费面（maintain 巡检 + proposal-audit 计数）；pilot = review + develop 观察 | 采纳：只补 §2 的三处缺失，全部挂在既有机制上；服务代码延后到第一个真实消费者出现 |

---

## 4. Recommendation

Option C。六个核心设计点：

1. **三解耦**：发现（任何工作流，运行内随手）/ 记录（独立可追溯 Issue）/ 处理（fix-now / dispatch / defer / accept-risk）互相解耦——一次运行可以只做"发现 + 记录"而后离开。
2. **"提出"与"创建"分离**：任何工作流可低成本"提出"（一行候选 + 证据指针，可先在报告/回复里）；"创建" = 满足完整字段后写入 `reports/ISSUES.md`（默认自动，含去重：近重复不新增，改记 duplicate 并链接原条）。
3. **status × disposition 正交**（对标 Jira，同构于 Gate V1）：
   - `status`：open → triaged → fixing → fixed；旁路终态 `wontfix` / `duplicate`（defer 保持 triaged，复核时重评）。
   - `disposition`：fix-now / dispatch / defer / accept-risk；open 态为 `-`，triaged 起必填。
   - 最小数据模型（10 字段）：id / title / status / disposition / source / evidence / target / boundary / acceptance / gate_baseline。**`source` = 来源**（触发工作流 + 运行/报告指针）；**`target` = 归属**（问题所属项目 / 服务 / 组件或其他明确对象；无法确定归属时**不得编造**——裁定②）。条目形态：一文件内逐条小节（`ISSUE-<YYYYMMDD>-<NN>` 标题 + 字段表）。
4. **登记默认自动、闸门放在修复动作**：捕获零决策（GTD）；`status → fixing`（领取修复）须用户确认或巡检分诊——防"登记即开工"的隐性范围扩张。（裁定③：附条件自动登记——授权五条件决策表见 Review Log，落地进 issue-policy；**自动登记 ≠ 自动修复授权**）
5. **票据 = 条目本身**：条目自包含（症状 / 证据 / 复现 / 验收 / 范围边界 / 门禁基线），载体（subagent / 新会话 / `aic bugfix`）自由选择——"避免污染当前会话"由**载体可换**实现，不新增 workflow。
6. **闭合纪律（承接 §1.2 起草期发现）**：status → fixed 必须回写引用（修复提交 / 报告指针），防"已修未闭合"的记录腐烂；不做自动过期、不自动关闭。
7. **边界（一句话版，完整表入 policy）**：与 Gate Result——登记不改变判定、不自动建 Issue；与 Task Card / OpenSpec——Issue 不是任务/变更，需设计决策者升格走 P 提案，不自动转换；与 Finding——finding 会话内、无证据即弃，升格须满足 Issue 字段完整性；与 Experience Candidates——经验 ≠ 缺陷（经验 → memory inbox；缺陷 → ISSUES.md），两者不互转。

---

## 5. Proposed Changes

| # | 文件 | 变更 |
|---|---|---|
| 1 | `governance/policies/issue-policy.md` | **新增**：契约全文——最小数据模型（10 字段）/ 状态机与转换 / 授权矩阵 / 三车道分流细则 / 边界表（与 Task Card·OpenSpec·Finding·Gate Result·Workflow Report·P-proposal·Experience Candidates）/ 维护纪律（周期复核、无自动过期、状态变更留一行依据、fixed 回写引用） |
| 2 | `governance/AI_OPERATING_RULES.md` | **局部改写**「Issue Capture」节：在现有分流表上补一条车道（缺陷：非当前任务、有可核查证据 → Issue 登记）；JIT 加载清单加 `issue-policy`（登记/处理 Issue 前加载，与 proposal-policy 同纪律） |
| 3 | `reports/ISSUES.md` | **新增**：注册表 + 首批 3 条（§5.1） |
| 4 | `tools/checks/reports_scope.py` + `cli/tests/test_reports_scope.py` + `governance/policies/proposal-policy.md` | **改**：`EXEMPT_FILES` 加 `ISSUES.md` + 负例测试；proposal-policy §6.1 豁免名单与 §1.1 分流表各同步一行（指向 issue-policy） |
| 5 | `tools/proposal-audit.py` + 对应测试（`test_proposal_audit_open_items.py` 等） | **改**：审计输出（遗留段）追加 Issues 未关闭计数（读 ISSUES.md status 列；提示性输出，非 KPI、不产生 ERROR） |

### 5.1 ISSUES.md 首批 3 条（实施时逐条复核后登记）

| id | 症状 | 证据 | 建议处置 |
|---|---|---|---|
| ISSUE-`<date>`-01 | `test_home_env` 裸跑失败（缺 `runtime_state`） | §1.2 E1 | dispatch（测试基建小修） |
| ISSUE-`<date>`-02 | runtime-verify 无捕获面（结构性） | §1.2 E2 | defer（V1 有意不改 runtime；V2 / 试点复盘评估） |
| ISSUE-`<date>`-03 | runtime-develop 无 off-scope 处置条款 | §1.2 E3 | defer（同上） |

> 首批选"P88 立项发现、但 P88 本身不修"的三条：证明注册表从第一天就有真实内容，且不与其供料者（本提案）职责混淆。§1.2 起草期发现的 README 索引层缺陷属 L1 文档类，实施时按 §1.1 分流就地处理（不占登记表位）。

### 5.2 Pilot 与观察

- **pilot = review + develop**：观察这两个工作流的运行中"提出"行为（是否产生条目、条目质量）；其它工作流**可提出**但不进入 V1 观察基线（对齐 P71"样本不足读作样本不足"纪律）。
- 效果观察只看方向不看水平，无目标带、无 KPI。
- **V1 不改任何 runtime 模板**（受保护路径 + 最小变更）；捕获面由 AIR 全局条款承担。

### 5.3 明确不做（V1）

服务代码（Create / Find / Verify 工具）· 外部平台集成 · severity 字段 · 自动过期 / 自动关闭 · Issue↔Proposal 自动转换 · runtime 模板捕获面 · `check.py` 接线（计数走 proposal-audit 输出，避免门禁噪声）。

---

## 6. Validation Plan

**机械验证（实施时）**

1. `proposal-audit` 0 ERROR；`check.py` PASS；全量单测 OK。
2. Failure-Proof（变异）：① `EXEMPT_FILES` 移除 `ISSUES.md` → reports_scope 立即 FAIL（证明白名单有效、非空转）② 手工改某条 status → proposal-audit 计数随之变化。
3. `ISSUES.md` 通过 reports_scope S1（豁免命中，而非"恰好未检查"）。

**行为验收（5 条）**

1. 发现 → 记录 → 关联 → 找回：在 review 或 develop 一次真实运行中按 AIR 车道登记 1 条（不打断当前任务）；事后仅凭 ISSUES.md 能找回并还原证据链。
2. 无重复：同一缺陷两次运行被登记 → 第二次落 duplicate 并链原条。
3. 无范围膨胀：登记前后当前任务 Task Card / 门禁基线不变化。
4. Gate 不受影响：ISSUES.md 的新增/变更不使任何既有门禁失败，也不放行任何原失败 Gate。
5. 首批 3 条走完 登记 → 分诊 → 处置；至少 1 条到 fixed（引用修复提交）或明确的 defer / accept-risk。

---

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | 许愿池噪声（登记门槛松 → 修复产能被稀释） | 捕获零决策但 triage 必给 disposition；accept-risk / defer 是合法出口，不追求清零 |
| R2 | 腐烂（登记无消费） | 消费面 = maintain 巡检 + proposal-audit 未关闭计数；E5 先例即教训 |
| R3 | 命名冲突：AIR 已有「Issue Capture」（P33 语义 = 变更分流） | 收编（该节升为分流总入口，语义对齐，既有引用零漂移）；裁定①：采纳 |
| R4 | 与 Gate V1 边界模糊 | Issue 状态与 Gate Result 零交叉；不引入"gate failed → 自动建 Issue"（同构于 P79 附八的失败语义分离纪律） |
| R5 | 与 P74 S2（reports 子目录迁移）的关系 | ISSUES.md 与 README / PROPOSALS 并列的索引文件，S1 豁免；S2 实施时随索引一并迁移，不阻塞 |
| R6 | 未 pilot 即扩面（把"可提出"原则当"已验证"） | 观察范围限定 review + develop；计数分工作流读 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved**（附条件，四项裁定见下） | 2026-10-14 |

**裁定记录（2026-10-14）**

- **① 命名收编——采纳**：`Issue Capture` 定为 AIR 的**跨工作流能力**（非独立工作流 / 阶段）；develop / review / verify / change-impact 等均可触发；统一负责问题识别、证据整理、去重与登记；修复 / 验证 / 关闭由后续工作流负责；Capture 不自动扩大当前任务实现范围。
- **② 注册表归属——采纳（单一 Issue Registry + `target`）**：单一逻辑记录集合（非 SQL 数据库），不按工作流分表；Registry 能力定义与 Issue 记录分离；**来源**由独立 `source` 字段承载（工作流 + 运行/报告指针），**归属**由 `target` 承载（问题所属项目 / 服务 / 组件或其他明确对象）；类型与格式在 issue-policy 冻结；**无法确定归属时不得编造目标值**。边界：不迁移现有 Gate Registry、不把 Issue 记录混入 Gate 配置、不引入 SQLite。
- **③ 创建授权——附条件采纳**：按下方**授权决策表**执行；**自动登记不授予自动修复权限**；阻断性缺陷（当前任务正确性 / 发布安全）仍按现有契约处理，不得以登记替代修复或验证。关键定性：**自动登记是受约束的记录操作，不是 Agent 自主决定后续工作的授权**。
- **④ proposal-audit——报告增强（批准）**：增加未关闭计数（按状态列出清单）；数据源 = 现有索引与既定状态字段；**程序机械计算，非 AI 估算**；不因数量 > 0 判失败；**不把提案计数与 Issue 数量、Gate 结果或问题严重程度混为一谈**；属可观测性增强，**非新增治理门禁**。

**授权决策表（裁定③；落地进 issue-policy）**

| 条件 | 登记动作 | 修复授权 |
|---|---|---|
| 证据充分、未发现重复、符合授权策略 | 自动登记 | 不自动授权 |
| 发现疑似重复（含无法机械确认的相似） | 关联或转人工确认 | 不自动授权 |
| 证据不足，或归属不明 | 保留草案（不写注册表） | 不自动授权 |
| 当前任务存在阻断性缺陷 | 可登记；并按现有契约处理 | 按原工作流阻断规则执行 |
| 一般旁支问题（off-scope） | 符合条件时自动登记 | 保持当前任务边界 |

> 去重语义（裁定③附款）：不得因"未找到完全相同标题"即认定不存在；**无法机械确认的相似问题，允许关联或转人工确认**——不为自动化而制造重复记录。

**实施顺序（裁定，五步）**：① 冻结最小记录契约（`target` 语义 / 来源字段 / 授权规则）→ ② 最小持久化与统一登记入口（含去重 / 校验 / 失败诊断）→ ③ 接入首批 3 条 → ④ 接入 develop / review 等 Issue Capture 入口 → ⑤ 扩展 proposal-audit 计数并验证不改变既有门禁判定。

**边界（三不等）**：Issue Capture ≠ 修复授权；Issue Registry ≠ 现有能力注册表；未关闭计数 ≠ 新增门禁。

---

## Implementation Record (2026-10-14)

Applied per approval (OPERATIONS §12 → Implement → Validate)。按 Review Log 裁定的五步顺序实施，五步全部落地。

**① 冻结最小记录契约 —— `governance/policies/issue-policy.md`（新增，全英文以过 repo-lint Rule 3）**

- §2 Record Contract (frozen 2026-10-14)：10 字段规则表；`source` = 来源（工作流 + 运行/报告指针）、`target` = 归属（`project:/service:/component:/docs:/tooling:/other:` + 名称，**归属不明不编造**）；条目头 `## ISSUE-<YYYYMMDD>-<NN> — <symptom>` 机器可解析；格式 / 状态 / 处置词表变更 = 契约变更（走 P 提案）。
- §3 status × disposition 正交；Repair gate（登记 ≠ 修复授权）；Closing discipline（fixed 须回写修复引用）；无自动过期、无自动关闭。
- §4 授权决策表（裁定③五条件）+ 去重语义（不可机械确认的相似 → 关联或转人工）+ 阻断性缺陷条款。
- §5 登记规程五步（Draft / Dedup / Validate / Write / Failure diagnostics，失败不静默丢弃草案）；§6 边界表（八个相邻机制）；§8 Enforcement（白名单 / 计数 / 人工复核）。

**② 最小持久化与统一登记入口**

- `reports/ISSUES.md`（新增）：注册表本体 + 契约指引 + 状态/处置图例（registry = record，不按工作流分表）。
- `tools/checks/reports_scope.py` + `cli/tests/test_reports_scope.py`：`EXEMPT_FILES` 加 `ISSUES.md` + 负例同步；`governance/policies/proposal-policy.md`：§1.1 分流表补 Issue 车道、§6.1 豁免名单 two → three、§6 Rules 3 同步。
- `governance/README.md`：Policies 表登记 `issue-policy.md`（顺带补齐既存缺失的 `proposal-policy.md` / `phase-contract.md` 索引行）。

**③ 接入首批 3 条（登记前逐条复核）**

- `ISSUE-20261014-01`（test_home_env 裸跑失败；`tooling: cli/tests`）· `-02`（runtime-verify 无捕获面；`component:`）· `-03`（runtime-develop 无 off-scope 条款；`component:`）；全部 `status: open` / `disposition: -`（分诊留 maintain，登记不自授处置权）。

**④ 接入工作流 Issue Capture 入口 —— `governance/AI_OPERATING_RULES.md`「Issue Capture」节改写**

- 升为跨工作流能力定义（裁定①）；JIT 加载分车道（proposals → proposal-policy + OPERATIONS §12；issues → issue-policy）；Sizing triage 增第三车道（off-scope 缺陷 → Issue 登记）；Indexing 分车道；SSOT 注记补「只负责识别/证据/去重/登记，不扩大当前任务范围」。节标题未变 → 全仓既有引用零漂移。

**⑤ proposal-audit 计数（裁定④：报告增强，非门禁）**

- `tools/proposal-audit.py`：`scan_issues()` + `ISSUE_CLOSED_STATUSES`（fixed/wontfix/duplicate）；输出新增「ISSUES NOT CLOSED (n)」段（by status 汇总）+「PROPOSALS NOT CLOSED」by status 行；`--json` 增 `issues` 键；README 索引检查豁免元组 + `ISSUES.md`。
- 退出判定段（`leftover = any(` 之后）零 Issue 引用；`check_proposal_audit`（check.py）仅按名消费 errors/warnings/proposals/open_items → 计数不改变任何 Gate 判定。
- `cli/tests/test_proposal_audit_issues.py`（新增 11 例）：解析 / 终态集合 / 缺失注册表 / 真实注册表 / 源码级钉住退出判定段；`tools/README.md` 描述行同步。

**Validation（2026-10-14 实测）**

- `python3 tools/check.py` → **PASS**（0 error；2 WARN 均为既有 open proposals / open action items，与本机制无关）。
- `python3 tools/proposal-audit.py` → 0 ERROR / 0 WARN；`ISSUES NOT CLOSED (3)`（by status: open=3）；exit 1 仍只由既有 leftover 提案 / 开放项触发（与改动前同因同码）；`--json` 含 `issues` 键（3 条）。
- 全量单测 `python3 -m unittest discover -s cli/tests` → **Ran 1201 / OK (skipped=1)**；新增测试 `test_reports_scope` 11/11、`test_proposal_audit_issues` 11/11。
- Failure-Proof（变异，双向 cmp 逐字节还原）：① `EXEMPT_FILES` 移除 `ISSUES.md` → `test_reports_scope` FAILED (failures=2，报文即 `ISSUES.md: does not match any report category`) → 还原后 OK；② 退出判定段临时接线 `if open_issues: return 1` → 钉住测试 FAILED (failures=1，`test_exit_segment_never_references_issue_data`) → 还原后 OK；③ 机械计数：临时将 `ISSUE-20261014-01` 置 fixed → `--json` 计数随之变化（1 fixed / 2 open）→ 还原一致。
- 首批 3 条证据复核（实施日复跑）：E1 裸跑 `Ran 13 / FAILED (errors=1)`、`PYTHONPATH=tools` → `OK 13/13`；E2 / E3 grep 零命中——三条登记事实全部成立。
- 起草期发现的 L1 索引缺陷（`reports/README.md` P79 两处过时文字 / P84 重复行 / P78 行粘连）按 §1.1 车道就地修正，不占登记表位。

**后续（非本次实施范围）**：首批 3 条的分诊（disposition 赋值）与 §5.2 pilot 观察属 maintain / review 后续运行职责。
