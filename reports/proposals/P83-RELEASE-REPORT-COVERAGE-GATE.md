# Change Proposal: P83 — release 退出条件补报告覆盖门禁（每卡 review/verify 齐备性）

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural（workflow 退出条件 + 新增门禁检查项） |
| Author | AI Maintainer |
| Created | 2026-10-13 |
| Reference | `logs/ops-handover-20261013.md` §5 产物索引（T-023 review/verify「尚未生成」）+ 本 run 实测覆盖扫描 |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 事实：发布流程带着 2 张卡的报告空洞进入运维窗口

`logs/ops-handover-20261013.md` §5「相关产物索引」自陈：

| 类型 | 状态 |
|---|---|
| `review/T-023/` | ⏳ **尚未生成**（T-023 review 已完成并闭环，报告待补写） |
| `verify/T-023/verification-report.md` | ⏳ **尚未生成**（前置：DDL v4 须先执行） |

本 run 对该项目全量卡片做覆盖扫描（19 张卡）：

| 缺报告的卡 | review/ | verify/ | 性质 |
|---|---|---|---|
| T-016 / T-017 | 缺 | 缺 | 前端/集成测试**交接单**，可能本就不该有（需裁定，见 §5.4） |
| **T-021** | 缺 | 缺 | **真实缺口** |
| **T-023** | 缺 | 缺 | **真实缺口**（交接日志已确认） |

即：**4 张卡缺报告，其中至少 2 张是真缺口**，而 release 流程已经走到运维窗口。

### 1.2 机制缺口（定位）

`workflows/release.md` 的 Exit Criteria 只规定了 Release Readiness BLOCKED 的处理：

> Release Readiness = BLOCKED → report missing items; resolve them, then re-run this workflow

**没有任何一条退出条件要求「每张 Task Card 都具备 review 报告与 verify 报告」。**
`skills/release/` 的发布就绪清单聚焦环境矩阵（6 条 FAIL 即 BLOCKED）、SQL、配置、依赖、
回滚 —— **产物齐备性不在其内**。

结论：报告缺失不是被执行者遗忘，是**流程从未要求**。它靠人写一份交接日志兜住，
而交接日志本身是我们流程外的产物。

---

## 2. Root-Cause

**根因一：退出条件只描述「发布包内容」，不描述「变更集完备性」。**
release 的 Exit Criteria 关心的是「这次发布要带的东西齐了吗」，
而「这次变更涉及的所有卡，评审与验证都做完了吗」属于**变更集完备性**，两者是不同的关。

**根因二：无机器校验。** 即使补了退出条件，若无门禁项，缺失仍只能靠人/AI 自觉核对 ——
与 P81 揭示的同一模式：纪律写在文档里，无机器强制则必然漂移。

**根因三：例外类型没有定义。** T-016/T-017 这类「交接单型卡」是否需要 review/verify 报告，
当前无成文规则，因此「缺报告」这件事无法被判对错，也就无从门禁。

---

## 3. Options

| 选项 | 内容 | 成本 | 收益 | 风险 |
|---|---|---|---|---|
| **A（推荐）** | release 补退出条件 + 新增齐备性门禁项，并**先定义卡的例外类型**（交接单型豁免） | 中（改 workflow + 新增 check + 定义例外） | 堵住流程级缺口，且例外可判 | 门禁需容忍「合理缺失」，否则误报即被绕过 |
| **B** | 仅补 workflow 退出条件，不加门禁 | 低 | 文档层补齐 | **无机器强制 = 不改行为**，重复 path-audit / P81 的失败模式 |
| **C** | 加门禁但不改 workflow | 中 | 能查出缺失 | 门禁与流程声明不一致，出现「门禁要求但流程没说要」的错位 |
| **D** | 在 release 产物包内生成「报告齐备性附录」，由人勾选 | 低 | 留痕 | 与交接日志同等性质 —— 仍是自觉，且我们刚因自觉漏过一次 |
| **E（新增）** | 三态判定（PASS / FAIL / **MANUAL**）+ 空载荷防护 + 豁免清单由卡属性推导 | 中 | 使「无法机器分类」成为门禁的**设计内状态**而非阻塞项 | 三态需在 workflow 与报告中一致呈现 |

---

## 3.1 外部成熟实践（调研结论，避免闭门造车）

> **采用什么、不采用什么、为什么**，均给外部依据。成熟方案的具体机制不可整套照搬
> —— 多数来自 CI 体系，我们没有对应运行时。

### 3.1.1 「必需产物缺失即阻断」是行业既定做法

| 来源 | 结论 |
|---|---|
| claude-code-sdlc `gate-system.md`（Gate 1: Artifact Integrity — file existence, non-empty） | **「Severity: Always MUST. A missing required artifact is an immediate blocker.」** |
| VERGIL「CI Evidence Convention」 | 「Incomplete or failed evidence **hard-fails the release before publish**；没有完整证据的发布不发布任何东西」 |
| GitLab / GitHub 的 required status checks 机制 | 「必需检查」清单与「产物存在性」绑定，是主流 CI 的基线能力 |

→ 支撑本提案的核心主张：**报告缺失应当是硬阻断，不是提醒**。

### 3.1.2 三态判定 —— 解决了本提案的实施前置

| 来源 | 结论 |
|---|---|
| claude-code-sdlc 渲染契约 | 判定值为三态：**[PASS] / [FAIL] / [MANUAL]**；「**None 结果意味着需要人工验证** —— 门禁标出该项，由人或 CI 确认」 |
| VERGIL 分类原则 | 按 check-name 前缀分级：能阻断构建的门禁才是一等证据；「sanity check」与「低信号」项缺失**不**使发布失败 |

→ **这直接解掉 §5.4 的实施前置问题**：当一张卡**无法被机器分类**为「豁免」时，
正确行为不是猜，也不是阻塞，而是**返回 MANUAL** 并显式列出待人工裁定。
本提案原方案把「豁免识别」当成上线阻塞项；三态判定把它变成门禁的**设计内状态**。

### 3.1.3 空载荷防护 —— 直接对应本提案 R4

VERGIL：「**Completeness requires the report payload, not merely the artifact**
—— 一个必需门禁的产物若只有 `evidence.json` 外壳而没有报告文件，即判完整度失败
（空载荷守卫）」。

→ 我们已有**同构的实测证据**：P79 实测 `public-security-storage` 的 `completion-reports/`
目录累积 **16 份兄弟报告**，目录级存在性检查会产生假阳性。
「目录非空即过」不是我们的担心，是已证实会出错的模式。

### 3.1.4 豁免清单应推导，不应手工维护

VERGIL：「**The set of gates that MUST emit evidence is not a hand-maintained list.**
它由驱动分支保护的同一份真源计算得出」。

→ 我们的豁免类型必须**从卡的既有属性推导**（如卡类型、状态标识），**不得**维护一张
人工维护的豁免名单 —— 后者会与实际卡集合漂移，且无机制发现漂移。

### 3.1.5 分阶段收紧有成功先例

VERGIL 记录了「该门禁通过 **warning → enforcing 生命周期**达成 enforcing 模式」。

→ 支撑本提案 §5.5 的存量豁免策略：**先 warning 期再 enforcing**，这是被走通过的路径，
不是我们发明的折衷。

### 3.1.6 门禁不得采信自我声明

AI Conductor（gates / evidence model）：**「An agent cannot declare its own step complete」** ——
引擎在步骤后**从磁盘证据重算**是否完成并写入判定文件；从未运行的步骤也会留下判定。

→ 与我们 P79 Contract Evaluator 的设计同源：判定必须由门禁**重算**，
不得读取执行者自写的「已完成」标记。

### 3.1.7 明确不采纳

| 不采纳 | 理由 |
|---|---|
| evidence-gate 的哈希清单 / 时间戳溯源 / lineage 机制 | 其自身文档明写「**Not a CI runner / Not a replacement for branch protection**」，且 v0.1.0 的哈希支持**仅为存在性检查、不校验摘要**。我们无 CI runner，引入即是无消费者的复杂度 |
| 产物内容的语义判定 | 三方成熟实践一致把「语义是否达标」交给 coherence-check 类独立环节，不塞进完整性门禁（AI Conductor 明确「gate 只做集合比较，语义判断由 coherence-check 记录」）→ 与本提案 §4.4 的克制一致 |
| 把报告质量纳入本门禁 | 同上 |

---

## 4. Recommendation

**采纳 A + E。否决 B（无机器强制）、C（声明与门禁错位）、D（重复本次失效模式）。**

1. **B 的失败模式我们有直接证据**：本 run 修复的 `path-audit` 缺陷正是「参数被声明、被忽略、
   无人察觉」；P81 更是「Rule 2 纪律存在但提交期零覆盖，122 条经全绿提交进入仓库」。
   只改文档不改机器，是在复现已知的失效路径。
2. **C 会造成职责错位**：门禁报错但流程没要求，开发者无法判断该修报告还是该忽略门禁。
   workflow 是「做什么」，门禁是「怎么验」，两者必须同源。
3. **例外类型必须先定义**：T-016/T-017 说明「不是所有卡都需要 report」。
   门禁若不区分合法缺失与真实缺失，首次误报就会被整体绕过 —— 这是 P81 已验证过的
   「门禁天天红 → 有人绕过 → 纪律作废」链条。
4. **范围克制**：本提案只管**报告齐备性**（review + verify），不扩到 SQL/配置/环境矩阵
   （那些 release 已覆盖）。完备性是独立一关，不是把现有清单加长。

---

## 5. Proposed Changes

### 5.1 `workflows/release.md`（Workflow 层）

Exit Criteria 增一条：

> **变更集完备性**：本变更涉及的**每张 Task Card**（扣除 §5.4 定义的豁免类型）
> 均具备 `review/<task-id>/` 评审报告与 `verify/<task-id>/verification-report.md` 验证报告；
> 缺失即 BLOCKED，列明缺哪张卡的哪份报告。

Preconditions 同步补一条自检入口（不新增 Phase —— Phase 结构属 runtime 边界，不越层）。

### 5.2 新增门禁检查项

- 新增 `tools/checks/release_coverage.py`（或并入既有 `misc` —— 实施时裁定，
  倾向独立文件以便可单独 `--project` 调用）。
- 判定：读 `workspaces/<project>/openspec/changes/<change>/tasks/cards/*.md`，
  逐卡比对 `review/<id>/` 与 `verify/<id>/verification-report.md` 是否存在。
- 输出：缺失清单（卡 ID + 缺哪份），非零退出。
- **不做**内容质量判定 —— 存在性可机械判，内容质量仍归 review/verify 工作流。

### 5.3 例外类型的定义位置

放 `governance/`（属分类规则，非 workflow 实现细节），与 `reports_scope`
（P74 的归属门禁）同构：有成文分类 + 机器校验，而不是散在各处。

### 5.4 豁免类型的判据（**2026-10-13 复核修正**）

> 原稿称「豁免卡如何机器识别」为实施前置。复核发现**判据已部分存在**，前置可降级。

**事实修正（原 §5.4 两处不准确）**：

1. T-016 / T-017 **在 `tasks/cards/` 下是有卡的**，不是「交接单型卡」—— 不能靠路径区分。
2. **T-021 的卡里已有可判据的字段**：

   ```
   **类型**: 运维 / 安全协同动作（**不走 develop**，不产生业务代码）
   ```

   语义**已经写在卡里**，只是未被规范化成门禁可读的判据。

**落地动作（三项）**：

| # | 内容 | 依据 |
|---|---|---|
| 1 | **`tasks-template.md` 增 `**类型**` 字段**，枚举 `develop` / `handoff` / `ops`；由 task-splitter 写入 | T-021 现有写法即先例；VERGIL 明写「required 清单**不应是手工维护的列表**」，须从卡属性**推导** |
| 2 | **判定采用三态 PASS / FAIL / MANUAL** —— 无法机器分类时返回 **MANUAL** 并列出待人工裁定，**不猜、不静默通过** | §3.1.2：claude-code-sdlc `[MANUAL]`（None 结果需人工验证）、VERGIL 分级 |
| 3 | 门禁 scope 只覆盖 `develop` 类卡；非 develop 类卡判 **MANUAL** 而非 FAIL | 字段补齐前门禁**不误杀** |

**不做**：一上来就设计多维度分类。**先加单字段**；若仍判不出即降级 MANUAL，由人裁定一次
并回填字段 —— 避免预支复杂度（Evolution Principle）。

**仍需人裁定的一项**：T-016 是「纯前端需求、后端两仓零改动」，其豁免理由目前是**散文**
（卡内文字），不是结构化字段。`handoff` 枚举是否覆盖此类，或需另设维度，
待 `tasks-template.md` 修订时一并裁定。

### 5.5 存量豁免策略

存量项目已普遍缺失（T-016/T-017/T-021/T-023）。建议门禁**只对新变更集启用**，
存量走一次性人工确认 + 记录，避免首次运行即产出大量失败。

### 5.6 非目标

- 不判定报告**内容**质量。
- 不扩展到 SQL / 配置 / 环境矩阵（release 现有清单已覆盖）。
- 不新增 runtime Phase、不改 `skills/release/` 的环境矩阵逻辑。

---

## 6. Validation Plan

| # | 项 | 判据 |
|---|---|---|
| V1 | 门禁项自身有效性 | **Failure-Proof**：构造缺报告场景 → 门禁必须捕获；构造齐备场景 → 必须放行（不得只测正例） |
| V2 | 误报率 | 在 T-016/T-017 形态存在时，若豁免规则未定义，**必须能报出**（说明门禁工作）；规则定义后必须正确豁免 |
| V3 | 声明与门禁同源 | `workflows/release.md` 的退出条件与门禁判定**逐条对应**，无「门禁要求但流程未声明」 |
| V4 | 不越层 | runtime 零改动；Phase 结构不变 |
| V5 | 存量策略 | 存量项目运行门禁不产生阻断级失败（或仅一次性确认记录） |

---

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | **豁免规则未定义即上线门禁** → 首轮大量误报 → 被绕过 | §5.4 三条落地动作（类型字段 + 三态 + scope 只覆盖 develop 卡）；判不出即 **MANUAL**，门禁**不误杀**。原「实施前置」表述已按 2026-10-13 复核降级 |
| R2 | 门禁与 workflow 退出条件漂移（改一处忘另一处） | V3 逐条对应校验 |
| R3 | 存量项目被阻断，损害可用性 | 5.5 存量豁免 + 一次性确认 |
| R4 | 被简化为「目录非空即可过」 | V1 明确逐卡 + 具体文件存在性；P79 实测证明目录级检查会产生假阳性（`public-security-storage` 16 份兄弟报告） |
| R5 | 范围蔓延到报告内容质量 | §4.4 明确克制；内容质量归 review/verify 工作流 |

---

## Review Log

| 日期 | 裁定 | 说明 |
|---|---|---|
| 2026-10-13 | **Proposed** | 来源为运维交接日志 §5 自陈的报告缺口 + 本 run 全量覆盖扫描实证；sizing triage 判定触及 workflow + 门禁，走提案路径。 |
| 2026-10-13 | **§5.4 修正裁定** | 复核发现**豁免判据已部分存在**（T-021 卡内已有「**类型**: 运维 / 安全协同动作（不走 develop）」），原「实施前置」降级为「规范化动作」。**裁定**：① `tasks-template.md` 增 `**类型**` 字段（`develop`/`handoff`/`ops`）② 判定采用**三态** PASS/FAIL/MANUAL，无法机器分类即 MANUAL 不猜不静默通过 ③ 门禁 scope 只覆盖 `develop` 卡。**同时纠正原稿两处不准确**：T-016/T-017 在 `tasks/cards/` 下**有卡**，不能靠路径区分。**待裁定剩余项**：`handoff` 枚举是否覆盖 T-016 的「纯前端/后端零改动」形态 |