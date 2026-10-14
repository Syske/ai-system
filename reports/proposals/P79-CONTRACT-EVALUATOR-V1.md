# Change Proposal: P79 — AIC Contract Evaluator V1（develop Phase 4 单点验证）

| Field | Value |
|---|---|
| Status | **Implemented**（V1 完成，2026-09-30） |
| Type | Evaluation / Experiment（验证「AIC 能否对一个明确、可机械判定的 Phase Contract 做独立求值」，**不含业务完成性判定**） |
| Author | AI Maintainer |
| Created | 2026-09-29 |
| Reference | 三方评委建议 + 用户逐项裁定（D1–D5）· 现状证据见 §2 · 前置提案 `reports/proposals/P76-PHASE-CONTRACT.md`（Phase schema）· `reports/proposals/P77-HINDSIGHT-EVALUATION.md` §13.4（「有实测数字的错误结论比无结论更危险」） |

---

## 1. 核心验证问题（锁定）

> **AIC 能否对 `develop` Phase 4 的一个明确、可机械判定的 criterion，进行独立求值，并稳定产生 `completed` / `not-satisfied` / `undetermined` 三态结果与 JSONL 审计记录？**

首个 criterion：

> **Completion Report 存在** —— `workspaces/<project>/openspec/changes/<change>/completion-reports/` 下有文件。

**明确声明**：这只证明**产物 Contract 满足**，不证明**工程任务已完成**。措辞纪律见 §8。

---

## 2. Scope / Repository Boundary

本提案**仅针对当前实际存在并经实测验证的结构**：

```text
<workspace>/
├── ai-system/        # CLI · tools/checks/ · templates/runtime/ · workflows/ · governance/
├── workspaces/       # 机器层运行态与 OpenSpec 产物
├── logs/             # 运行诊断（机器层，仓库外）
└── metrics/          # 指标快照（机器层，仓库外）
```

**不作为实施对象的路径**（原提案提及但本仓不存在）：

| 路径 | 状态 |
|---|---|
| `aic/` | **不存在** |
| `ai-runtime/` | **不存在**（runtime 模板在 `ai-system/templates/runtime/`） |
| `ai-system/projects/` | **不存在**（业务代码在工作区层 `~/ws/ai-workspace/projects/`） |

本文件明确写入此边界，避免日后有人按原提案路径重新产生歧义。

---

## 3. 现状证据（全部实测）

### 3.1 Phase 状态：无存储

- `tools/checks/phase_contract.py` 是**编写期静态门禁** —— 它校验 `phase("6.5").passed` 引用的 id 是否声明了 `pass_criterion`，**不读取任何运行期状态**
- `cli/services/prompt_builder.py:_phase_contract_section` 把 Phase 表**渲染进 prompt**，Activation 条件由 **Agent 自己求值**
- `grep -rln "phase_status|completed_at" cli/ tools/ config/` → **零结果**
- `runtime-base.md` 声明的 5 态（Initialized/Running/Paused/Failed/Completed）在 `cli/` `tools/` 中**零引用**

### 3.2 门禁看不到运行期产物（结构性根因）

| 事实 | 证据 |
|---|---|
| Runtime 产物落在 `workspaces/<project>/openspec/changes/<id>/completion-reports/` | `runtime-develop.md:338` |
| `workspaces/` 在**仓库外** | 实测仓库内无 `workspaces/` |
| `check.py` 扫描根 = 仓库根 | `checks/base.py: ROOT = HERE.parent` |

**推论**：18 项门禁全部只读仓库内 tracked 文件。Completion Report、Task Card 勾选状态、Phase 进度 —— **没有任何门禁把它们当输入**。

### 3.3 Phase Contract 覆盖率极低

| 事实 | 值 |
|---|---|
| 带 `phases:` 块的 workflow | **6** 个 |
| Phase 总数 | **42** 个 |
| 有 `activation` 的 | **5**（11.9%） |
| 有 `pass_criterion` 的 | **1**（2.4%） |

唯一实例（`workflows/bugfix.md:39`）：

```yaml
- id: "6"
  name: "Regression Verification"
  pass_criterion: "Verification Status = PASS (runtime-verify Phase 7/8 criteria)"
```

> 这直接决定了 V1 的规模：**求值器建好后只能对 1 个 Phase 工作**，其余 41 个需要先撰写可判定 criterion —— 属 V1 之外的延后项（§7）。

### 3.4 运行频次（用于选择试点）

| workflow | 运行次数 | 有 `phases:` 块 |
|---|---|---|
| maintain | 24 | — |
| spec | 23 | **✗** |
| **develop** | **18** | ✓ |
| prepare | 9 | ✓ |
| change-impact | 6 | **✗** |
| review / release / bugfix | 2 各 | bugfix ✓ |

`develop` 是**最高频且有 `phases:` 块**的 workflow。`spec` 频次第二但无 Phase 块（P76 未覆盖它）。

### 3.5 `change-id` 不可从 project-id 推导

`workflows/develop.md` 的 Inputs 为「all derived from main-chain context」，但实测 `workspaces/<project>/contexts/project-context.yaml` **只含 `project.id`，无 `change-id`**。

实测 3 个真实目录：

| project-id | change-id | 同名 |
|---|---|---|
| `202610-cool-italent-sync-plus` | `202610-cool-italent-sync-plus` | ✓ |
| `202609-rpc_log-graceful_shutdown` | `202609-rpc_log-graceful_shutdown` | ✓ |
| `202609-housekeeping-log-volume-reduction` | `log-volume-reduction` | **✗** |

> **同名是 3 样本中的多数现象，不是契约。** 第三行是明确反例。

### 3.6 本仓已有的三档退出码约定（V1 必须遵守）

| 工具 | 约定 |
|---|---|
| `comment-lint.py:1086` | `2 if failures else (1 if reviews else 0)` |
| `format-check.py:609` | `2 if has_fail else (1 if has_warn else 0)` |

两处完全同构，且 `1 = 较软` / `2 = 较硬`。**V1 不引入 `exit 2`**，避免仓内出现两套「2」的语义。

### 3.7 JSON 作为输出格式已有先例

6 个工具提供 `--json` 输出：`comment-lint` / `context-audit` / `extensions-lint` / `knowledge-metric` / `maintain-delta` / `prompt-metrics`。

**JSON 在本仓是既有的机器可读*输出*格式，不是协议。**

---

## 4. 已裁定约束（D1–D5，不再开放讨论）

| 决策 | 选择 | 结论 |
|---|---|---|
| **D1** | A‴ | 试点 = `develop` Phase 4 Completion **单个 Phase**（高频可评判 + 最小） |
| **D2** | A | 执行记录 = 追加式 JSONL；**写入者是 AIC 求值器，非 Agent** |
| **D3** | A′ | 三终值 `completed` / `not-satisfied` / `undetermined`；**不引入 MUST/SHOULD/MAY**；`undetermined` **不可静默通过** |
| **D4** | A″ | V1 只有 AIC 侧求值器，**不建 Agent Tool 表面** |
| **D4.1** | A′ | **不改变全仓既有 exit code 语义**；不引入 `exit 2` |
| **D5** | A″ | stdout 人读 + 严重度前缀；**结构由 JSONL 承载**；V1 **不提供 `--json`** |

### 4.1 D3 的来源与一处实质修正

D3 采纳**三方评委建议 → 我方采纳**。其中一处是 AI 原分析遗漏的：

> `undetermined` 不是「弱完成」，不能静默通过 —— 它必须**阻断**依赖该 criterion 的 Phase 完成判定。

AI 原方案是「只暴露、不预防」，存在逃逸路径：

```text
criterion 不可判定 → undetermined → Agent:「无法判断，继续」→ 下一 Phase
```

该路径使可靠性增益归零。修正为：**V1 不在写入时预防，但判定时必须阻断。**

### 4.2 一条被采纳的原则

> **状态不是义务等级。**
> `MUST/SHOULD/MAY` 描述「要求有多强」= 规则语言；`completed/not-satisfied/undetermined` 描述「系统能确定什么」= 执行状态。

否决 MUST/SHOULD/MAY 的三条依据：

1. 本仓实际使用 `MUST` **82** 次，`SHOULD` / `MAY` 各 **4** 次（≈20:1:1）—— 事实上是二元
2. `pass_criterion` 是**单一字符串**，不是义务集合 —— 求值器不需要「哪几条是 MUST」
3. `gates.optional` 已存在「声明了语义但无消费者」的问题（`main_chain_caps.py` 唯一接口读 `capabilities:`，**不读 `gates:`**）—— 不应再引入同类未落地语义

### 4.3 职责分离（V1 与后续门禁不混）

```text
V1 Runtime           → 如何面对 undetermined（不静默通过）
Future phase_contract 门禁 → 如何防止不可判定 criterion 进入运行期
```

---

## 5. Input Contract

```text
AIC Evaluator
  required inputs:
    project
    change
    task

  missing any of the three
    → verdict=undetermined
    → reason=input-missing
    → exit 1
```

求值器**不得推导** `change-id` 或 `task-id`，二者均为显式入参。

| 入参 | 来源 | 依据 |
|---|---|---|
| `project` | 显式传入 | 现有 workflow input |
| `change` | 显式传入 | §3.5 —— project-id 与 change-id 同名只是 3 样本中的多数现象，`202609-housekeeping-log-volume-reduction` / `log-volume-reduction` 构成明确反例 |
| `task` | 显式传入 | **复用** `workflows/develop.md` 已声明的 Task ID input（`auto-derived (read from Task Card)`），**非新概念** |

| 方案 | 判定 | 理由 |
|---|---|---|
| 显式 `project + change + task` | ✅ | 最小、确定、无猜测；让「入参缺失」成为 `undetermined` 的**真实触发路径** |
| 从 project 推导 change | ❌ | 把偶然命名规则升格为契约 |
| 建立 change-id 权威映射 | ❌ | 超出 V1（属 dev-setup / prepare 职责） |
| 判定「目录非空」而不需要 task | ❌ | **确定性假阳性** —— 见 §12 |

---

## 12. Criterion 可判定性审查（2026-09-29 实测）

criterion 写入后按四条判据审查。**前三条不足以排除缺陷** —— 审查过程中正是漏掉第四条，产出了一个确定性假阳性。

### 12.1 四条判据

| # | 判据 | 含义 |
|---|---|---|
| 1 | **Observable** | 能观察到客观事实 |
| 2 | **Deterministic** | 不依赖 LLM / Agent 自述 |
| 3 | **Mechanically Evaluatable** | 能由求值器机械判断 |
| 4 | **Execution-Isolated** | **历史状态不能伪造本次执行成功** |

第 4 条由用户裁定追加。没有它，「文件存在 → completed」会被读成「本次 Phase 产生了文件 → completed」，而 P79 的全部目的恰恰是后者。

### 12.2 第一版 criterion 被判不通过（保留记录）

```yaml
pass_criterion: "Completion Report Directory Non-Empty (...)"
```

**实测证据**：

| change | 文件数 | 日期跨度 |
|---|---|---|
| `202610-cool-italent-sync-plus` | 14 | Sep 2 – Sep 4 |
| `202609-rpc_log-graceful_shutdown` | 8 | Sep 29 – Sep 30 |
| `202610-public-security-storage-…` | 16 | Sep 4 – Sep 28 |

文件名为 `T-001`…`T-045` —— **一个 change 跨多张 Task Card，目录在第 45 张卡跑完后仍非空**。

**后果**：本次 Phase 4 完全未执行时，求值器仍返回 `completed`。这是**确定性假阳性** —— 比 `undetermined` 更危险，因为它携带 exit 0。

判据 1/2/3 全部通过，**仅判据 4 不通过**。

### 12.3 Task → Completion Report 映射的实测核查

| 问题 | 答案 |
|---|---|
| Task Card 的 ID 形式 | **两套**：`T-NNN.md` **116** 个 · `<n>.<m>.md` **18** 个（全部集中在 `202610-qa-housekeeping-optimization`，且与 `T-` 系**同目录并存**） |
| Completion Report 命名 | **两套且与 Card 同构**：`T-NNN-completion-report.md` 44 个 · `2.x-completion-report.md` 4 个 · 另有 2 个非 report 文件（`T-011-L3-check-log.md`、`completed-cards-walkthrough-log-20260909.md`） |
| 能否机械确定映射 | **结构上能**：`<change>/tasks/cards/<task-id>.md` ↔ 同 change 下 `completion-reports/<task-id>-completion-report.md`，ID 原样透传 |
| 是否有**成文**命名规则 | **没有**。`grep -rn "completion-report" governance/ templates/ workflows/ skills/` 只命中**路径**；`runtime-develop.md:337-339` 只规定存放目录，**未规定文件名** |
| `T-{task}-…` 可否当契约 | **不可**。116:18 两套并存，假设 `T-` 前缀会在 `qa-housekeeping` 类项目上失效 |

用户担心的「T-011 对 2.4 只能人工理解」**不存在** —— 两套 ID 是项目级差异，各自内部严格同构。

### 12.4 `not-satisfied` 是真实可达状态

`202609-rpc_log-graceful_shutdown` 实测：11 张 Task Card、8 份报告，**T-009 / T-010 / T-011 无报告**；反向（报告无 Card）为零。

故三态在真实数据上均可达，不是理论构造。

### 12.5 最终 criterion

```yaml
pass_criterion: "Completion Report for <task> exists (workspaces/<project>/openspec/changes/<change>/completion-reports/<task>-completion-report.md)"
```

**严格匹配是刻意的**（裁定 A1）：宽松匹配（`*<task>*report*.md`）会违反判据 2（Deterministic）。

**已知代价**：命名不合规（如 `T-011-report.md` 漏 `-completion`）会产生**假阴性** —— 实际已完成但求值器返回 `not-satisfied`。该代价**记入 §9.2 Layer 2，不在此处绕过**。补命名规则属 runtime 职责，**本轮不改 runtime**。

---

## 6. 求值结果模型

### 6.1 四层职责

| 层 | 形态 | 职责 |
|---|---|---|
| Exit code | `0` / `1` | 门禁是否通过 |
| stdout | 文本 + `[PASSED]` / `[NOT-SATISFIED]` / `[UNDETERMINED]` 前缀 | 人、Agent、日志 |
| JSONL record | 结构化 `verdict` + `reason` | AIC 巡检 + 后续机器处理 |
| `--json` | **不提供** | 待真实机器消费者出现 |

> **stdout 前缀是稳定的人类可读标识，不是机器协议。** 因此不会出现「巡检脚本去解析 stdout 文本」—— 与 P77 §14.4 判为不可取的「门禁读自由文本字段」保持一致。

### 6.2 术语

```text
exit 0  verdict=completed

exit 1  verdict=not-satisfied     reason=<诊断>

exit 1  verdict=undetermined      reason=input-missing | criterion-not-evaluable | ...
```

> **exit code 表达过程/门禁结果；`verdict` 表达 Contract 判定结果。**
> 不使用 `result` 作为第二套术语（会与 D2 的 JSONL 字段 `verdict` 冲突）。

### 6.3 `undetermined` 的两个 reason

```text
undetermined
├── input-missing            输入不完整（project/change 缺失）
└── criterion-not-evaluable  输入完整，但 Contract 本身无法判断
```

两者同为 `undetermined`，**原因可区分**。`reason` 是诊断信息，**不是第四种 verdict**。

它们分别验证 D3 的两个不同边界：**输入不完整导致无法判断** vs **输入完整但 Contract 本身无法判断**。

### 6.4 执行记录格式

```json
{"execution_id":"...","project":"...","change":"...","phase":"...",
 "verdict":"completed|not-satisfied|undetermined","reason":"...",
 "evidence":[],"ts":"..."}
```

落点遵循 `tools/runtime_state.py` 已自述的 SSOT：**工作区层、仓库之外**（2026-09-24 事故后确立）—— 任何 `git clean -fdx` 结构性碰不到。

追加式、含 watermark 语义的先例见 `metrics/by-machine/<id>/knowledge-runs.jsonl`（P71）。

---

## 7. V1 明确不做

| 不做 | 归入 |
|---|---|
| AgentAdapter Contract | 延后。无 Extension 时无独立价值；`config/providers.yaml` + `cli/services/agent_detect.py`（7 个已知 agent）已满足 Agent Independence |
| Tool API（MCP / JSON-RPC） | 延后。Agent↔AIC 之间**无结构化通道**（`cli/main.py:291` 用 `subprocess.call(shell=True)` + 剪贴板），且 0 个真实调用方 |
| Execution 一等实体（ID + 5 态 + 迁移） | 延后。V1 只需回答「判定过没有」 |
| MUST/SHOULD/MAY 义务模型 | **否决**（§4.2） |
| `--json` 输出 | 延后（§6.1） |
| `exit 2` | **否决**（§3.6） |
| `criterion 必须可判定` 静态门禁 | 延后至 `phase_contract` 候选门禁 |
| 为其余 41 个 Phase 撰写 criterion | 延后 |
| 为 develop Phase 1/2/3 撰写 criterion | 延后（见 §8.2） |
| MCP / Pi / DSh / Qocder Extension | 本轮禁止 |
| 改 `runtime-base.md` 的 8 个 Runtime API | 本轮禁止 |

---

## 8. 措辞纪律（写入代码注释与报告）

### 8.1 criterion satisfied ≠ Phase completed

求值器得到 `completed` 时，表达的是：

> **Contract criterion satisfied**

**不是**：

> Agent 的开发任务已经正确完成

否则 V1 会把「文件存在性」偷偷升级成「业务完成性」—— 这违反本提案自身的 Contract 设计。

**禁止的表述**：「Phase 4 已完成」。**正确的表述**：「Phase 4 的 criterion 满足」。

### 8.2 develop Phase 1/2/3 为何延后

| Phase | 名称 | 有无客观锚点 |
|---|---|---|
| 1 | Resolve Development Context | ✗ 「上下文解析正确」是语义判断 |
| 2 | Planning | ✗ 「计划被批准」是语义判断 |
| 3 | Invoke Implement Skill | ✗ 「技能被调用」是语义判断 |
| **4** | **Completion** | ✅ **产物存在性可机械判定** |

> 4 个 criterion 里有 3 个在 V1 阶段**必然返回 `undetermined`**，那将得到「3 个 undetermined + 1 个 completed」—— **看起来有结论，其实没验证到求值能力**。故 V1 只取 Phase 4。

### 8.3 `undetermined` 不得降级为 warning

```text
exit 1 + verdict=undetermined  → BLOCK + 暴露 Contract Gap
```

**不允许**出现「`undetermined` → warning → continue」。**退出码相同，不代表执行语义相同。**

---

## 9. 成功标准

### 9.1 Layer 1 —— Evaluator 能力（12 项：10 场景 + 2 异常分支，全部必配必失败负例）

场景集为**并集重分层**（2026-09-30 裁定）：原 §9.1 偏机制行为、F.1 偏输入边界，
两份各持一半。合并为 10 项并按「判定路径」而非「发现顺序」分层，避免只保留一份
再次出现「测试已覆盖但提案未完整表达」。

**A. 判定路径（criterion 可判定时）**

| # | 场景 | 期望 | 覆盖的裁定 |
|---|---|---|---|
| 1 | Completion Report 存在 | `completed` / exit 0 | D3 主路径 |
| 2 | Completion Report 不存在 | `not-satisfied` / exit 1 | D3 第二终值 |
| 3 | 历史 / 兄弟 report 污染（目录已有其他报告） | **不得误判 `completed`** | **判据 4** |

> 第 3 项是本提案最重要的真实发现：`rpc_log-graceful_shutdown` 实测同目录有 **8 份**
> 兄弟报告时，无报告的 `T-011` 仍判 `not-satisfied`。目录级检查会误判为 `completed`。

**B. 输入与契约边界（判定条件无法建立时）**

| # | 场景 | 期望 |
|---|---|---|
| 4 | `project` 缺失 | `undetermined` / `input-missing` |
| 5 | `change` 缺失 | `undetermined` / `input-missing` |
| 6 | `task` 缺失 | `undetermined` / `input-missing` |
| 7 | `workspace` / path 无法解析（含入参含分隔符） | `undetermined` / `input-missing` |
| 8 | criterion 不可判定（Phase 不存在 / 无 criterion / 文本被改） | `undetermined` / `criterion-missing` \| `criterion-invalid` |

**C. 机制性质（求值之外的承重断言）**

| # | 场景 | 期望 |
|---|---|---|
| 9 | 重复求值确定性 | 相同输入 → 相同 `verdict` / `evidence` / `execution_id`；JSONL 追加而非覆盖 |
| 10 | 审计记录落盘 + stdout 前缀一致 | 记录与判定同源；前缀与 `verdict` 恒定对应；stdout 无可解析结构 |

**D. 异常分支（fail-closed 原则）**

| # | 场景 | 期望 |
|---|---|---|
| 11 | evaluator 自身异常 | `undetermined` / `evaluator-error` / **记录仍写入** / exit 1 |
| 12 | 记录写入失败 | `undetermined` / 末条 `record-unwritable` / **首条保留原始 evidence** / exit 1 |

第 11、12 项验证的是 D3 最核心的 fail-closed 原则：

> **Evaluator 自己无法完成判定时，也绝不能让系统表现为 `completed`。**

两者均经**反向验证**（破坏后测试确实挂），非仅正向通过：

| 破坏方式 | 结果 |
|---|---|
| 把 record 失败的兜底改回覆盖 verdict | **4 个测试挂** |
| 把 crash 兜底改成返回 `completed` | **2 个测试挂** |

### 9.1.1 `evaluator-error` 的复核结论（2026-09-30）

复核发现：**该分支原先完全未被测试** —— 把它改成假通过（返回 `completed`）后，
原 37 个测试**仍然全绿**。经查，两处「引用」均未触达真实兜底：一处只是闭集清单
`EVIDENCE_TYPES` 的元素，一处是 monkeypatch 的**桩值**。

> **这与 `runtime-base.md` 的 8 个 Runtime API、`gates:` 注册表是同一种失败模式 ——
> 声明了，没有消费者。** 它一度被写入报告却未验证是否真会触发。

**已补两个真实测试**（注入异常 → 断言 exit 1 + `[UNDETERMINED]` + `evaluator-error`，
并断言**崩溃后记录仍存在**）。补后：再改成假通过 → **2 个测试挂**。

**保留必要性**：无该分支时，未捕获异常虽会以 exit 1 偶然 fail-closed，但
① **stdout 不会有任何前缀**，违反裁定 12（每个路径都必须发出三前缀之一）；
② **不产生审计记录**，Contract Gap 不可见。故正式纳入 Layer 1 异常分支。

### 9.2 Layer 2 —— 明确不验证（实验边界，非「V1 的不足」）

> **V1 的目标不是证明 develop Phase 4 的业务完成性，而是证明一个具有明确、可机械判定 criterion 的 Phase，可以被 AIC 独立求值，并产生可持久化、可审计的判定结果。**

V1 **不**证明 AIC 能判断：

- 代码是否正确
- 需求是否真正完成
- 测试是否充分
- Agent 是否进行了正确的工程行为

这些都需要更完整的 Phase Contract。

特别是：

- **`Task Card fully checked`（Exit Criteria 的另一半）无判定语义** —— 谁都能打勾、无人验证。V1 **不**触碰它。
- **报告文件名不合规导致假阴性**（§12.5）—— 严格匹配是判据 2 的代价。命名规则属 runtime 职责，本轮不改。
- **Task ID 两套形态**（`T-NNN` / `<n>.<m>`，§12.3）—— 求值器原样透传，不假设 `T-` 前缀。若某项目引入第三套命名，criterion 会失效并需重裁。

### 9.3 验证方式

每条 Layer 1 场景一个**必失败**的负例测试（`policies/quality-gates.md` §Writing a Gate That Can Be Proven to Fail）：逐条禁用求值路径 → 对应用例必须失败 → 还原全绿。**不可省。**

---

## 10. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | **伪 Contract** —— 造出第二个 `runtime-base.md`（8 个 API / 零实现）。本仓已生产过三次此类声明：①`runtime-base.md` 的 8 个 Runtime API ②Phase `activation` 条件由 Agent 求值 ③`gates:` 注册表无消费者 | V1 交付**可运行的求值器 + 必失败负例**，而非 schema。第 4 条清单在 §9.1 |
| R2 | **`undetermined` 被静默通过** —— 可靠性增益归零 | §8.3 明确 BLOCK；场景 3/4 必测 |
| R3 | **措辞失守** —— 把「criterion 满足」写成「Phase 完成」 | §8.1；代码注释与报告须用规定表述 |
| R4 | 单点结论被外推 —— 用 1 个 criterion 宣称「AIC 能判定完成」 | §9.2 的 Layer 2 须与 Layer 1 同等显著；P77 §13.4 的判据（有数字的错误结论最难被识别） |
| R5 | `change-id` 归属漂移 | §5 要求显式传入，不推导；`reason=input-missing` 使漂移可见 |
| R6 | 记录丢失（`logs/` 曾被误删约 200 份） | §6.4 落工作区层、仓库外，遵循 `runtime_state.py` SSOT |
| R7 | 求值器被后续误当作通用执行框架 | 试点限于单一 criterion 形态（产物存在性）；V1 不接受第二类 criterion 而不重新裁定 |

---

## 11. 若 V1 成功

顺序**必须**是：

```text
Phase 4 稳定求值
      ↓
更多真实 criterion（逐个，每类形态单独验证）
      ↓
phase_contract 静态门禁（criterion 必须可判定）
      ↓
其他 Phase
      ↓
更强的完成性判定
```

**不得**在 V1 成功后一次性铺满 42 个 Phase —— 每类 criterion 形态（存在性 / 状态值 / 内容匹配）需要**分别验证求值器**。

---

## Review Log

| Role | Verdict | Notes |
|---|---|---|
| 外部评委（三方） | **建议** | 提出「来源与裁定严格分开」；并给出 D3 的关键修正：`undetermined` 不能静默通过，否则 Agent 会说「无法判断，继续」，可靠性增益归零 |
| User | **Approved（D1–D5 + Input Contract + 措辞纪律）** | 2026-09-29 逐项裁定：D1 A‴（develop Phase 4 单点）· D2 A（追加式 JSONL，写入者为求值器）· D3 A′（三终值，不引入 MUST/SHOULD/MAY）· D4 A″（不建 Tool API）· D4.1 A′（不改全仓 exit code 语义）· D5 A″（stdout 人读 / JSONL 机器读 / 不提供 --json）· Input Contract A（显式 project+change，禁止推导 change-id）· 措辞纪律（criterion satisfied ≠ Phase completed）· Layer 2 写成有意识的实验边界 |
| User | **裁定 criterion 审查结论** | 2026-09-29：①criterion 方向采纳 **A**（task 级），但**先核查 Task→Report 的机械映射，不允许 AI 假设 `T-{task}-…` 就是契约** ②Input Contract 扩为 `project + change + task`（`task` 复用已有声明，非新概念）③**不引入 mtime / watermark** ④**不补命名规则**（runtime 职责）、不改 runtime、不写 evaluator、不提交 ⑤**采用 A1**：严格匹配 `<task-id>-completion-report.md`，假阴性记入 Layer 2 ⑥**evaluability 判据升级为四条**，新增 **Execution-Isolated**（历史状态不得伪造本次执行成功）—— 用户指出原三条「不足以排除这类缺陷」 |
| AI | **criterion 审查（已应用）** | 首版「Directory Non-Empty」按原三条判据会判通过，**但实测出确定性假阳性**（目录跨多张卡累积，最多 16 文件）→ 补第 4 条判据后改写为 task 级。Q1–Q4 核查见 §12.3：Task ID **两套**（116:18）、Report 命名两套且与 Card 同构、**无成文命名规则**（仅规定目录）、`T-` 前缀不可假设；`not-satisfied` 在真实数据上可达（11 卡 8 报告）。门禁：check.py PASS、test_phase_contract 15/15 OK |
| AI | **Proposed** | 证据见 §3。**两处更正自身先前结论**：①「117 个 Phase 都有 pass_criterion」错误 —— 实测 42 个中仅 1 个（2.4%），D1 因此从「4 个 Phase」收敛到「1 个」②「JSON 在本仓无位置」错误 —— 6 个工具已有 `--json` 输出，先例存在（D5 据此调整表述） |

---

## Implementation Record (2026-09-30) — V1

### 交付物

| 文件 | 内容 |
|---|---|
| `workflows/develop.md` | Phase 4 唯一 `pass_criterion`（task 级精确匹配） |
| `tools/contract-eval.py` | 求值器：Input Resolver · Criterion Resolver · Evaluator · Recorder · CLI |
| `cli/tests/test_contract_eval.py` | 37 例，含逐条短路自证 |
| `tools/README.md` | 工具登记 |

### 裁定落点

| 裁定 | 实现 |
|---|---|
| D1 A‴ | 单 Phase 单 criterion；`KNOWN_CRITERION` 常量逐字比对 |
| D2 A | `metrics/by-machine/<id>/contract-eval.jsonl`，追加式；`execution_id = sha256("project\|change\|task\|phase")[:16]`（派生值，非实体） |
| D3 A′ | 三终值；`evidence[].type` 为**唯一**诊断分类；**无 `reason` 字段** |
| D4 A″ | `tools/` 独立脚本 —— 非 `aic-*` 命令、非门禁、无 Tool/MCP |
| D4.1 A′ | 仅 exit `0` / `1` |
| D5 A″ | stdout 三前缀；**无 `--json`**（有负例断言传入即 SystemExit） |
| Input Contract | `project` + `change` + `task` 全显式，**零推导**；`workspace` 可缺省取 `runtime_state.workspace_root()` |
| criterion 归属 | 求值器**自行读取** frontmatter 并逐字校验，**不接受调用方注入**（有测试断言 `evaluate()` 签名无 `criterion` 参数） |
| 解析复用 | 复用 `checks/phase_contract._frontmatter/_parse_phases` —— Phase 定义只有一份 |

### 测试抓到的真实 bug：记录失败时的假通过

`finalize` 原为：

```python
payload = dict(result)          # ← 复制了 verdict
...
failed.update({k: v for k, v in payload.items() if k != "evidence"})
```

`payload` 携带 `verdict`，`update` 把它**覆盖回 `completed`** —— 即**记录写入失败时仍返回 `completed` / exit 0**。

这是 `test_record_unwritable_never_yields_completed` 抓到的。**它正是裁定 3（记录成功是判定生效前提）要关闭的那扇门**，而实现自己把它推开了。修正为排除 `verdict` 与 `evidence` 两键。

> 该 bug 在纯人工审阅下不会暴露 —— 三个断言（verdict 变 undetermined / 最后一条是 record-unwritable / 首条保留原始 evidence）中前两个都会通过，只有第三个会失败。

### 实测（真实 workspace，非 fixture）

| 场景 | 输出 | exit |
|---|---|---|
| `T-001`（Card+Report 都在） | `[PASSED] … report-found` | 0 |
| `T-011`（Card 在、无 Report，同目录另有 8 份兄弟报告） | `[NOT-SATISFIED] … report-missing` | 1 |
| `T-999`（Card 不存在） | `[UNDETERMINED] … task-card-missing` | 1 |
| 缺 `task` | `[UNDETERMINED] … input-missing task` | 1 |
| `2.1`（第二套 ID 形态） | `[PASSED] … report-found` | 0 |

**判据 4（Execution-Isolated）实证**：同目录 8 份兄弟报告存在时，`T-011` 仍判 `not-satisfied` —— 目录级检查会误判为 `completed`。

**第二套 ID 形态实证**：`2.1` 判 `completed`，证明未假设 `T-` 前缀。

**确定性实证**：`T-011` 连续两次求值产生同一 `execution_id`（`de1619d104cc4a79`），JSONL 追加两行。

### 偏离设计稿的一处（实现更严格）

设计稿 §1.3 预测「`--task "T-001 "` 原样透传 → `not-satisfied`」。实现改为**显式拒绝** → `input-missing`。

两者都不是静默修正，但拒绝在**输入边界**指出了真实问题（入参格式错误），优于透传后在下游报「产物缺失」。测试与实现取一致，并记录该偏离。

### 已知限制（如实记录）

| 限制 | 说明 |
|---|---|
| 报告文件名不合规 → **假阴性** | §12.5 已声明；测试 `test_non_conforming_filename_is_a_known_false_negative` 显式断言其为 `not-satisfied`，使其可见而非退化为 bug report |
| `execution_id` 不含时间 | 同一任务的多次判定靠 `ts` 排序区分；Execution 实体属 V1 之外 |
| append 原子性 | 保证仅为「单次 `write()` 调用」这一实现事实，**非**跨进程锁契约。全仓 `open(…,"a")` 此前零命中 —— 这是 V1 引入的新机制 |
| Task ID 第三套形态 | 若引入，`criterion` 求值会失效并需重裁 |
| `evaluator-error` 为 8 类 evidence 之一 | 由用户给的 7 类扩展而来（崩溃无类型可用）；属**最小扩展**，可撤销 |

### 门禁

全量单测 **786 OK**（749 → 786，+37）· check.py PASS（2 WARN 既有基线）·
workflow-command-audit 0/0/0 · quick-check OK/findings 0 · path-audit 0 broken ·
repo-lint 0 BLOCKER / 0 ERROR · 短路自证 11/11（已固化为 4 个常驻测试）

---

## P80 裁定：No-Go（2026-09-30）

对 `bugfix` Phase 6 的 `pass_criterion` 做 **SSOT 审查**（只查不改），结论 **不成立**。
本节记录 No-Go 及其重开条件，避免同一议题被反复重开。

### 被审查的 criterion

```yaml
# workflows/bugfix.md:39
pass_criterion: "Verification Status = PASS (runtime-verify Phase 7/8 criteria)"
```

### 四问的答案

| 问 | 答案 | 证据 |
|---|---|---|
| PASS 事实存在哪里 | `workspaces/<project>/verify/<task>/verification-report.md` 的**一行 Markdown 文本**。无独立状态文件、无 schema、无 frontmatter 字段 | 55 份产物；`grep -rln "verification_status" --include=*.py/*.yaml/*.json` → **零命中** |
| 谁产生 | **Agent**。`runtime-verify.md:298` 的 `## Verification Status` 是**空标题模板** —— 无取值规定、无格式、无产出指令 | 该行是给 Agent 填充的槽位 |
| 谁消费 | **无人**。`grep "Verification Status" tools/ cli/` → **零消费者**；`runtime-bugfix.md:390` 仅在 `Return:` 中列出该字段名 | 无机器读取方 |
| 能否脱离 Agent 自述确定性读取 | **不能** | 见下 |

### 决定性证据

54 份含该字面量的产物中，状态行有 **7 种散文形态**：

| 形态 | 份数 |
|---|---|
| `Verification Status: **PASS**` | 24 |
| `Verification Status: PASS**` | 12 |
| `Verification Status**: ✅ **PASS**` | 9 |
| 带尾注（`（零改动核验卡）`、`（批量版）`、`→ M4 全链收口`、`（1 待办转发布清单…）`） | 各 1 |

**且有一份的行内同时含 `PASS` 与 `FAIL`**：

```
workspaces/202610-cool-italent-sync-plus/verify/T-021/verification-report.md:7
## Verification Status: **PASS**（含一轮 FAIL→develop→复验闭环）
```

任何基于 `PASS`/`FAIL` 子串的判定器都会误判。另有 1 份（55 份中）完全无该行。

### 四维验证中三维无机器证据

| 维度 | 机器可生成的事实 |
|---|---|
| Specification Verification | ❌ Agent 逐条判断 MUST/SHALL |
| Contract Verification | ❌ Agent 判断 |
| Scenario Verification | ❌ Agent 判断 |
| Test Verification | ⚠️ 底层有 surefire XML，但 Phase 5 指令为 `Verify: …` + `Generate: Test Verification Report` —— **仍是 Agent 写报告** |

即使退到底层，`projects/*/target/surefire-reports/` 是 `target/` 下的**构建产物**（gitignored），**不与 task/change 绑定**，且不含其余三维。**无法从中确定性推出 `Verification Status = PASS`。**

### 判据核对

| 判据 | 结论 |
|---|---|
| 1 Observable | ⚠️ 可观察到，但观察到的是散文 |
| 2 Deterministic（不依赖 LLM / Agent 自述） | ❌ **产出者即 Agent** |
| 3 Mechanically Evaluatable | ❌ 7 种格式 + 尾注 + 内嵌 FAIL |
| 4 Execution-Isolated | 不适用（未到该层） |
| 5 输入与状态来源有明确 SSOT | ❌ **零机器消费者** |

### 关键：98% 覆盖率不是问题

**54/55 份含该字面量（98%）—— 但这 98% 全部是 Agent 生成的非结构化文本。**

> 覆盖率衡量的是「Agent 有多常写这一行」，不是「是否存在机器可判定的状态」。

必须连同此句一并留档，否则日后有人看到 `54/55` 极易误判为「已具备机器判定基础」。

### 硬边界

> **不得通过解析历史 `verification-report.md` 中的 Agent 自述来构造 P80 evaluator。**

违反该边界将把自述固化成契约，且 55 份历史产物中那 1 份内嵌 `FAIL` 的会立刻成为不合格样本 —— 而它正是需要保留的反例。

**同时明确不做**：❌ 改造 `runtime-verify` 以配合 P80 · ❌ 为 P80 增加解析规则 · ❌ 进入 evaluator。

### 重开条件（任一满足）

1. 出现**机器生成且 task/change 绑定**的验证状态
2. 四维验证中出现足够的机器可判定锚点
3. `Verification Status` 获得 **schema + 生产者 + 消费者 + 格式门禁**（使 7 种形态收敛为 1 种，且尾注被排除）

### 审查方法上的一处自我更正

审查中我一度统计「198 份中仅 19 份有状态行」并准备据此断言覆盖率极低。**该数字错误** —— 198 是所有 verify 相关文件（含 `specification-verification.md` 等），非 `verification-report.md`。

精确值：**55 份 `verification-report.md`，54 份含该字面量，1 份缺失**。

覆盖率其实很高，**但结论不变** —— 问题不在覆盖率，而在**产出者与格式**。高覆盖率不等于可机械解析。

（这是本会话第二次因未验证即下结论而报错，第一次是 P79 之前误判 `last_findings` 为单值字段。）

---

# 附：Gate Result Contract V1（Frozen，2026-09-30）

P79 之后的下一步。经多轮只读审查，**Schema 已冻结**；两个 Contract 的实现均未开始。

## 1. 冻结的 Schema

```yaml
gate: <gate-id>

stage:      input | check | env | unclassified
outcome:    passed | warned | failed | not-applicable
facts:      {}     # Runner 判定依据 —— 必须
diagnostics: {}    # 审计/排障 —— Runner 不得依赖
```

### 硬约束

| # | 约束 | 依据 |
|---|---|---|
| 1 | **Gate 自己产生机器事实** | Runner 不替 Gate 发明业务语义 |
| 2 | **Runner 不解析 stdout/stderr 猜语义** | 否则重建 P80 |
| 3 | **exit code 是进程通信机制，不是 Result Contract** | 三个 Gate 全部存在跨 gate 与 **单 gate 内** 的 exit 二义 |
| 4 | **`stage` 与 `outcome` 正交** | `input+failed` / `check+warned` / `check+failed` / `env+failed` 是不同事实 |
| 5 | **每条执行路径必须能确定性产生 Result，或落入 Execution Contract 的 `execution-error` / `not-executed`** | — |

### `unclassified` 的定位

**不是业务状态，是 Contract Gap 的显式机器状态。**

Runner 遇到 `stage: unclassified` **必须产生 Contract Error，不得自行映射为 `env` / `check` 或任何值**。

它与普通 gate failure **不得混同**：

```text
Gate failed            → machine decision = block
stage=unclassified     → Contract Error → 不得正常完成 workflow
```

## 2. Gate 现状

| Gate | Result Contract | 说明 |
|---|---|---|
| `comment-lint` | ❌ **NOT CONFORMANT**（原判 READY，**已更正**） | 有唯一 JSON 出口（`:1093`）与 `summary.DELETE/REVIEW` 判定事实，Failure-Proof 亦存在；**但其 `--json` 顶层键与本 Schema 完全不重叠** —— 实测顶层键为 `actionable/candidates/comments/dropped/java_doc/mode/parser/summary/verdicts`，**5 个必需键 `gate/stage/outcome/facts/diagnostics` 一个都没有**。按附四 R3（键集不符 = Runner Execution Failure）**不可进入 V1 Runner** |
| `format-check` | 🟡 **可实现** | 内部事实完备（`findings`，severity 仅 `FAIL`/`WARN` 两值域）；4/4 路径可归类；缺出口 |
| `format-jdt-c2` | 🟡 **可实现** | 15 路径中 12 可归类；缺出口 |
| `checkstyle-gate` | ⏸ **V1 排除** | 形态不同（`java -jar`）且环境依赖独立 |

### 已核验的逐路径事实

**`format-check`（4 个返回点，4/4 可归类）**

| 路径 | exit | stage | outcome | facts |
|---|---|---|---|---|
| `:557` 源目录不存在 | 2 | `input` | `failed` | `{}` |
| `:566` 无改动 `.java` | 0 | `check` | `not-applicable` | `changed:0` |
| `:600` 无 findings | 0 | `check` | `passed` | `FAIL:0 WARN:0` |
| `:609` 有 findings | 2/1/0 | `check` | `failed`/`warned`/`passed` | `FAIL:n WARN:m` |

**`format-jdt-c2`（15 个返回点）**

12 条可确定归类；`DIFF_WARN_MAX_FILES = 5`（`:42`）→ `differ==0` passed / `1..5` warned / `>5` failed。

### 附一勘误（2026-09-30，Schema 冻结后回检）

`comment-lint` 曾被判为 **READY**。该判定发生在**本 Schema 冻结之前**，依据是「有唯一 JSON 出口 + 判定事实 + Failure-Proof 存在」—— 这些是**冻结前**标准。

Schema 冻结后**未回检**此判定。回检结论：**其 `--json` 输出与本 Schema 完全不兼容**（5 个必需键全缺），故由 READY 更正为 **NOT CONFORMANT**。

> **过程教训**：Schema 冻结是**破坏性事件** —— 它使所有先前的「READY / GAP」判定失效，必须**逐个回检**。附二/附三 是在冻结后实现的，天然一致；只有附一之前评估的 `comment-lint` 未被回检。
>
> **规则**：**冻结任何 Contract 后，必须回检所有基于更早标准做出的能力判定。**

## 3. 已知死代码（显式留档）

`format-jdt-gate.py:207-208`：

```python
if rc == 3:
    return 3
```

**该分支永不可达。** 核验依据（一手）：

- `JdtFormatCheck.java` 的 `System.exit` **仅 2 处**：`:35`（`args.length < 2` → **2**）与 `:135`（`apply ? 0 : (differFiles==0 ? 0 : 1)` → **0/1**）
- **wrapper 从不退出 3**

同文件 `:285` 的判断是正确的：`if r.returncode not in (0, 1) … return 3` —— 它正确处理了 wrapper 的**全部** exit。

> **wrapper 的实际异常出口是 `rc=2`（用法错误）→ gate `stage=env` / `outcome=failed`。**
>
> **留档目的**：日后有人看到 `rc == 3` 时，不会重新把它当作一个待定义的 Contract 状态。

**处置**：**不修**（修它需改 `format-jdt-gate.py`，超出「冻结 Contract」职责边界）。不可达分支不产生错误事实。

## 4. 已裁定的归属

| 路径 | 归属 | 理由 |
|---|---|---|
| checksum 不匹配（`:328`） | `env` / `failed` | 工具链产物/环境异常，非业务代码质量 |
| 用户中止（`:426`） | **`unclassified`** / `failed` | 既非输入错误、非质量失败、非环境失败 —— 当前 Contract 无合理归属 |
| wrapper `rc=2` | `env` / `failed` | 用法错误 → 工具启动失败 |
| apply 模式（`:291`） | ⏸ 延后 | 写回完成 ≠ 检查通过；不混入 V1 judge Result Contract |

## 5. 与 P79 Evaluator 的边界（不合并）

| | AIC Evaluator（P79，已 Implemented） | Gate Runner（未开始） |
|---|---|---|
| 输入 | criterion 文本 | gate 定义 + resolved inputs |
| 判定对象 | 产物存在性 / 状态值 | 外部工具的检查结果 |
| 是否执行命令 | **否** | **是** |
| 输出 | `completed`/`not-satisfied`/`undetermined` | `block`/`pass` |

## 6. 冻结后的推进顺序

```text
Gate Result Contract（已冻结）
   ↓
format-check / format-jdt-c2 补结构化出口（只增输出，不改检查规则与 exit 语义）
   ↓
Failure-Proof（故意改坏 → 测试必挂）
   ↓
Gate Execution Contract（仍 BLOCKED）
   ↓
Gate Runner
```

**两条禁止（已裁定）**：
- **Runner 不得通过 exit code 或文本输出猜测 Gate 业务语义**
- **Runner 不得根据 `facts` 重新推导 `outcome`** —— Gate 定义「发生了什么」，Runner 只定义「是否阻断」

## 7. 本节的事实更正记录

审查过程中 AI 有两处判断错误，均已核验更正：

| 错误 | 实际 |
|---|---|
| 「`format-jdt-c2` 从不返回 1，exit 语义无二义」 | **错**。`:299` / `:231` 是**条件表达式** `return 0 if differ==0 else (1 if … else 2)`，`grep "return 1$"` 漏计。`exit 2` 同时表示「差异>5」与「源目录不存在」—— **与 `format-check` 同类** |
| 「`:426` 是用户跳过 → 3」 | **错**（grep 上下文错位）。`:424` 是用户跳过 → **0**；`:426` 是用户中止 → **3** |

（第三次同类失误：此前有 `last_findings` 类型误判、`54/55` 计数误判。共同点均为**未穷举即下结论**。）

---

# 附二：format-check Gate Result Contract 落地（Implemented，2026-09-30）

冻结序列第 2 步已完成。**`format-check` Result Contract 已落地并通过 Failure-Proof。**
`format-jdt-c2` 与 Gate Execution Contract 仍未开始。

## 改动范围（4 个文件）

| 文件 | 性质 |
|---|---|
| `tools/format-check.py` | 新增 `--json` 出口（+35 / -11） |
| `cli/tests/test_format_check.py` | 新增 9 例 Failure-Proof |
| `reports/proposals/P79-CONTRACT-EVALUATOR-V1.md` | 附节一（Schema 冻结）+ 附节二（本节） |
| `reports/README.md` | 索引同步 |

**未改**：`config/main-chain-capabilities.yaml`（Registry）· `tools/check.py` · `tools/pre_commit_gate.py` · `tools/format-jdt-gate.py` · `tools/comment-lint.py` · `tools/jdt-format-gate/`。

## 出口设计

```
format-check --json      stdout: 仅一行 JSON（Result Contract）
                         stderr: 原有人类可读输出（改道，不删减）
不带 --json              行为与 exit 与改动前完全一致
```

`--json` 与 `comment-lint` 的既有约定一致（唯一 READY gate 的先例），使 Result Contract 出口在 Gate 间同构。

**4/4 路径逐项验证**（`stage` × `outcome` 正交生效）：

| 路径 | exit | stage | outcome | facts |
|---|---|---|---|---|
| 源目录不存在 | 2 | **`input`** | `failed` | `{}` |
| 本 change 无改动 `.java` | 0 | `check` | `not-applicable` | `{"changed":0}` |
| 无 findings | 0 | `check` | `passed` | `{"FAIL":0,"WARN":0}` |
| 有 findings | 2/1/0 | `check` | `failed`/`warned`/`passed` | `{"FAIL":n,"WARN":m}` |

> **`exit=2` 的二义已消除**：`input`+`failed`（facts 空）与 `check`+`failed`（`FAIL≥1`）由 `stage` + `facts` 双重区分，不再需要靠 exit 猜测。
> 本 gate **不产生 `unclassified`**（4/4 路径可确定归类）。

`facts` = 判定依据（仅计数，Runner 可依赖）；`diagnostics.findings[]` = 逐条明细（仅审计，Runner 不得依赖）。**未引入哨兵值** —— 曾加 `scanned: -1` 表示「全量模式未统计」，因属编造事实已移除。

## Failure-Proof：7/7 变异全部被捕获

| # | 故意破坏 | 结果 |
|---|---|---|
| 1 | `input` 路径删掉 Result 出口 | FAILED (2) |
| 2 | `input` 谎报 `stage=check`（exit 二义回归） | FAILED (2) |
| 3 | `not-applicable` 路径删掉 Result | FAILED (1) |
| 4 | `facts` 混入明细（职责互换） | FAILED (1) |
| 5 | exit 语义被改动 | FAILED (3) |
| 6 | `passed` 路径 `facts` 键集被删减 | FAILED (1) ← **补断言后** |
| 7 | `passed` 谎报为 `warned` | FAILED (1) |

> **破坏6 首轮未被捕获 —— Failure-Proof 发现了真实测试缺口**：只有 `failed` 路径断言了 `facts` 键集，`passed` 路径无人断言。已在 `test_check_passed` 补 `set(facts)=={"FAIL","WARN"}` 后捕获。
>
> **这正是 Failure-Proof 的用途：不是"测试通过"，而是"测试能区分正确与错误实现"**。

### 取证方法论（重要）

首轮取证出现**假失败**：破坏5（`2`→`1`）是**唯一等长变异**，还原后与变异共享同一秒 mtime，`__pycache__` 按 (mtime 秒, size) 判定缓存有效 → 加载陈旧字节码 → **源文件 md5 未变却报破坏5 的失败签名**。

处置：每次取证前 `find . -name __pycache__ -type d -exec rm -rf {} +`，并对每次还原做 md5 校验。修正后 7/7 结果可信。

> **教训**：单测全绿与变异全挂**都不足以**单独作为证据 —— 必须与「源文件指纹」三者互证。

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **797 OK**（788 → 797，+9） |
| `check.py` | PASS（2 既有 WARN） |
| `proposal-audit` | 72 proposals（既有 Leftover 提示） |
| `workflow-command-audit` | 0 blockers / 0 errors / 0 warnings |
| `repo-lint` | 0 BLOCKER / 0 ERROR |
| `path-audit` | 0 broken |
| `language-gate` | 改动的 3 个 md 文件 PASS；`format-check.py` WARN **改动前后同为 `cjk_ratio=0.12`（既有，非本次引入）**；测试文件提示语前后相同（既有） |

## 现状

```
Gate Result Contract
  comment-lint    READY（既有）
  format-check    ✅ IMPLEMENTED（本次）
  format-jdt-c2   GAP（缺出口；2 条 unclassified 待裁定归属）
  checkstyle-gate V1 排除

Gate Execution Contract   → 仍 BLOCKED（等 format-jdt-c2 + 跨 gate 消费方落地）
Gate Runner               → 未开始
```

**下一阶段**：`format-jdt-c2` Result Contract 出口（同样只增输出、不改检查规则与 exit 语义）。其 2 条 `unclassified` 需先给出确定性归属，否则会重演「为 schema 好看而编造语义」。

---

# 附三：format-jdt-c2 Gate Result Contract 落地（Implemented，2026-09-30）

冻结序列第 3 步完成。**`format-jdt-c2` Result Contract 已落地并通过 Failure-Proof。**
Gate Execution Contract 仍 BLOCKED，Runner 未开始。

## 改动范围（2 个文件）

| 文件 | 性质 |
|---|---|
| `tools/format-jdt-gate.py` | 新增 `--json` 出口；**15 个返回点全部绑定**（纯增量） |
| `cli/tests/test_format_jdt_gate.py` | 新增 17 例（20 → 37） |

**未改**：`config/main-chain-capabilities.yaml`（Registry）· `tools/check.py` · `tools/pre_commit_gate.py` · `tools/comment-lint.py` · `tools/format-check.py` · `tools/jdt-format-gate/JdtFormatCheck.java`。

## 出口设计

```
format-jdt-c2 --json    stdout: 仅一行 JSON（Result Contract）
                       stderr: 原有人类输出（[jdt-gate] 前缀输出改道，不删减）
不带 --json            行为与 exit 与改动前完全一致
```

实现方式：模块级 `_JSON_MODE` + `emit_result(stage, outcome, facts, diagnostics, code)`，**原样返回既有 exit code** —— 不新增、不改写 exit 语义。15 个返回点逐一改为 `return emit_result(...)`。

## 15 个返回点的冻结映射

| 位置 | 路径 | exit | stage | outcome |
|---|---|---|---|---|
| main | 源目录不存在 | 2 | `input` | `failed` |
| main | 本 change 无改动 `.java` | 0 | `check` | `not-applicable` |
| main | `--setup` 缺 JDK | 3 | `env` | `failed` |
| main | `--setup` 成功 / 失败 | 0 / 3 | `env` | `passed` / `failed` |
| main | 非交互缺 JDK（`--skip`） | 0 | `check` | `not-applicable` |
| main | 非交互缺 JDK（无 `--skip`） | 3 | `env` | `failed` |
| main | EOF 按 skip 语义 | 0 | `check` | `not-applicable` |
| main | 用户选择跳过 ×2 | 0 | `check` | `not-applicable` |
| main | **用户主动中止 ×2** | 3 | **`unclassified`** | `failed` |
| main | 非交互缺闭包（`--skip`） | 0 | `check` | `not-applicable` |
| main | 非交互缺闭包（无 `--skip`） | 3 | `env` | `failed` |
| main | **`--json` + `--apply`** | 2 | **`unclassified`** | `failed`（`diagnostics.deferred`） |
| incr | `rc==0`（恒等价 `differ==0`） | 0 | `check` | `passed` |
| incr | `new_diff_files==0`（存量基线全豁免） | 0 | `check` | `not-applicable` |
| incr | `1≤new_diff_files≤5` / `>5` | 1 / 2 | `check` | `warned` / `failed` |
| dry | javac 失败 | 3 | `env` | `failed` |
| dry | **wrapper 失败**（`rc∉{0,1}` 或缺 `files=`） | 3 | **`env`** | `failed` |
| dry | apply 写回（双保险） | 0 | `unclassified` | `failed` |
| dry | `differ==0` / `1..5` / `>5` | 0/1/2 | `check` | `passed`/`warned`/`failed` |

`:227` 的 `if rc == 3: return 3` **死代码原样保留**（冻结裁定：V1 不处理）。

### `--json` + `--apply` 的处理

apply 模式的 Result Contract 已明确延后。**不编造 stage/outcome** —— 以 `unclassified` + `diagnostics.deferred` 显式标记 Contract Gap，Runner 遇之必须产生 Contract Error。该 flag 组合此前不存在，故不改变任何既有行为。

## Failure-Proof：8/8 变异全部被捕获

| # | 故意破坏 | 结果 |
|---|---|---|
| 1 | `input` 路径无 Result | FAILED (3) |
| 2 | `input` 谎报 `stage=check` | FAILED (1) |
| 3 | **user abort 塞进 `env`** | FAILED (1) |
| 4 | `differ=0` 谎报 `failed` | FAILED (1) |
| 5 | `facts` 混入非判定字段 | FAILED (3) |
| 6 | **wrapper 失败误判为 `check`** | FAILED (2) ← **补测试后** |
| 7 | `--skip` 语义被短路 | FAILED (1) |

> **破坏6 首轮未被捕获** —— 与 `format-check` 同类：wrapper 失败路径**无任何测试**。已补 2 例（`rc=2` 与 stdout 缺 `files=`）后捕获。
>
> **这是第二次同类缺口**（前次：`format-check` 的 `passed` 路径 facts 无断言）。两次都由 Failure-Proof 而非测试全绿发现 —— 印证「测试能区分正确与错误实现」才是证据。

取证沿用 `format-check` 的教训：每次清 `__pycache__` + 还原做 md5 校验（等长变异会导致陈旧字节码假失败）。

## 新发现：既有缺陷（**未修，仅记录**）

`--setup` 分支存在真值判断缺陷：

```python
ok = setup_environment(java)
return 0 if ok else 3        # 改动前
```

`setup_environment` 在 **checksum 不匹配** 时返回 `3`（`:364`）。而 `3` 为**真值** → 走 `0 if ok` 分支 → **退出 0 并报成功**。

- **影响面**：仅 `--setup` 环境配置模式；judge 路径（`--changed` / 全量）**不调用** `setup_environment`，不受影响。
- **未修**：修复会改变既有 exit 行为，超出「只增输出、不改 exit 语义」的职责边界。
- **本实现未放大该缺陷**：`stage=env` 分类正确；`outcome` 忠实镜像既有 exit（0→passed / 3→failed）。
- **待裁定**：是否单独修复（属实现债，非 Result Contract 范畴）。

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **814 OK**（797 → 814，+17） |
| `format-jdt-gate` 既有 20 例 | 20/20 无回归 |
| `check.py` | PASS（2 既有 WARN） |
| `workflow-command-audit` | 0 blockers / 0 errors / 0 warnings |
| `repo-lint` | 0 BLOCKER / 0 ERROR |

## 现状

```
Gate Result Contract
  comment-lint    READY（既有）
  format-check    ✅ IMPLEMENTED（Checkpoint 1）
  format-jdt-c2   ✅ IMPLEMENTED（本次）
  checkstyle-gate V1 排除

Gate Execution Contract   → 仍 BLOCKED
Gate Runner               → NOT STARTED
```

**下一阶段**：Gate Execution Contract（Registry 命令模板解释器 + `execution_status` 判定 + `result_policy`）。前置条件已满足 —— 三个 gate 均有确定性 Result 出口，其中 `format-jdt-c2` 提供了 `unclassified` 的真实样本。


---

# 附四：Gate Execution Contract V1（FROZEN，2026-09-30）

**Contract 已冻结。Runner 未开始。** Q1–Q6 全部裁定，Q6 经重构后采纳。

## 1. 十条核心规则（冻结）

```text
 1. Registry 定义 Gate 能力；Runner 不猜测、不补能力。

 2. Runner 只消费合法的 Result Contract JSON。
    缺失 / 非法 / schema 越界 = Runner Execution Failure。

 3. stage 是事实分类，不参与默认执行决策。

 4. outcome 是 Gate 结果。
    passed  → 不阻断
    warned  → 默认继续
    failed  → 默认阻断

 5. 所有 failed 默认同等阻断，包括 env/failed。

 6. unclassified 是合法 stage。
    Runner 必须显式处理，禁止映射成其他 stage。
    未覆盖的枚举值必须 fail-loud。

 7. enabled Gate 无 Result Contract → Contract Error。
    禁止静默跳过。

 8. 单 Gate failed 不立即停止。
    默认执行完所有可执行 Gate，再统一聚合。

 9. Gate Failure 与 Runner Execution Failure 分离审计。

10. optional 不改变 Gate 的 outcome。
    optional 不得自动把 failed 降级为 warned/passed。
    是否继续由显式 execution policy 决定。
```

## 2. 职责边界（冻结）

```text
              Gate Result Contract
                      │
           ┌──────────┴──────────┐
           │                     │
         stage                 outcome
       「为什么」              「结果是什么」
                                 │
                  passed / warned / failed
                                 │
                                 ▼
                        Execution Policy
                             「怎么办」
```

> **Result Contract 回答「Gate 发生了什么」，Execution Contract 回答「Runner 怎么办」。两者不合并。**

## 3. 三项决定设计走向的真实事实

| # | 事实 | 影响 |
|---|---|---|
| 1 | **Registry 4 条 `cmd` 无一条含 `--json`** | 3 个 gate 已有 Result Contract，但 Registry 从不请求 —— **出口存在却无人调用** |
| 2 | `comment-lint` 的 `optional: false` 与其 `cmd` 的 `--report-only` 冲突 | 「声明阻断」与「实际不阻断」矛盾 |
| 3 | `checkstyle-gate` `enabled: true` 但**无 Result Contract**（V1 排除） | Runner 面对「声明启用但无契约」的 gate |
| 4 | 全仓**无** `execution_status` / `execution_policy` 任何既有定义 | 纯新增 |

`cmd` 模板另有两类无解释器语法：`{src}` / `{repo}` / `{checkstyle_java}` / `{checkstyle_jar}` 占位符，与 `[--flag]` 可选标记。

## 4. ① Gate 如何被调用（request）

```yaml
request:
  gate: <gate-id>        # Registry name，唯一
  mode: judge            # V1 仅 judge；apply / setup 不在 V1（见附三）
  target: <resolved>     # 已解析的 src 绝对路径
  options: [ … ]
```

**Registry 声明的是 Runner 可依赖的能力契约，不是 Runner 的参数生成建议：**

```yaml
gates:
  develop:
    - name: format-check-a
      supports_json: true      # 能力契约：此 gate 产出 Result Contract
      cmd: "… --json …"        # 且 cmd 必须实际携带 --json
```

> **Q1 冻结**：Registry 显式声明 `supports_json: true` **且** `cmd` 含 `--json`；Runner **校验**，缺失即**拒绝执行**。
>
> **否决**：Runner 自行追加 `--json` 后「试试看能不能跑」—— 那会重新引入**隐式能力探测**，并使 Failure-Proof 无法定义。**Runner 无权知道 `checkstyle-gate` 是否支持。**
>
> **否决**：把 Registry 声明当作「参数生成建议」再由 Runner 补全 —— 同上，Runner 不猜能力。

## 5. ② Gate 如何返回

Runner 的**唯一**输入是 stdout 上的那一行 JSON。

| 规则 | 内容 |
|---|---|
| R1 | **不得由 exit code 推断 `stage` / `outcome`** |
| R2 | **不得解析 stdout / stderr 的其他内容** |
| R3 | JSON 缺失、不可解析、键集不符、`gate` 不匹配、枚举越界 → **Runner Execution Failure** |
| R4 | `stage=unclassified` → Contract Error → **Runner Execution Failure** |
| R5 | 校验通过 → 交由第 6 节的 outcome 规则处理 |

> **R3 的归属是关键**：跑完却没产出 Result 的 gate 是**契约违反**，不是「检查失败」。二者必须可区分。

## 6. ③ outcome 的执行语义

| `outcome` | V1 默认行为 |
|---|---|
| `passed` | 继续 |
| `warned` | 继续 + 记录 |
| `failed` | **阻断** |
| `not-applicable` | 继续 + 记录（未作判断，**不等于通过**） |

**Q2 / Q3 冻结**：

- `warned` 与 `failed` **语义正交** —— `warned` 默认继续，不等于 `failed`。
- **所有 `failed` 默认同等阻断，包括 `env/failed`。**

> `check/failed` = 检查发现代码存在问题；`env/failed` = 检查环境无法满足执行条件。
> **原因完全不同，但对 Runner 的动作相同：阻断。**
>
> 一旦出现 `if stage == "env": continue`，就是让 `stage` 偷偷参与决策，**Schema 正交性即被破坏**。若未来要让环境类走 best-effort 放行，**必须由 policy 显式表达**，不得靠 `stage` 隐式分流。

## 7. ④ `unclassified`

**合法 stage，但不得被解释。**

```
stage=unclassified → Contract Error → Runner Execution Failure → 阻断 + 审计
```

**明确禁止**映射为 `env/failed` 或 `check/failed` —— 映射即等于替 Gate 编造语义，正是附一要防的根因。

**非假想场景** —— `format-jdt-c2` 已有两个真实产出点：

| 产出点 | 场景 | exit |
|---|---|---|
| 用户主动中止 | 交互式选择终止 | 3 |
| `--json --apply` | apply 模式延后 | 2 |

**实现要求（冻结）**：`stage` / `outcome` 分派**必须穷举枚举并以 `else: raise` 收尾** —— 未知值必须抛错，**不得有兜底默认分支**。

## 8. ⑤ Runner 自身的失败

| 事实 | 类别 | 后果 |
|---|---|---|
| gate 启动并产出合法 Result，`outcome=failed` | **Gate Failure** | 阻断 |
| gate 无法启动 / 无 Result / Result 非法 / `unclassified` / **无 Result Contract 却 enabled** | **Runner Execution Failure / Contract Error** | 阻断 |

```
format-check failed           → Gate Failure,          outcome=failed
Runner 无法启动 format-check  → Runner Execution Failure
无契约的 enabled gate         → Contract Error
```

**Q4 冻结**：**拒绝执行 + Contract Error**，禁止静默跳过 —— 与普通 Gate Failure 分离审计（规则 9）。

## 9. 聚合（Q5 冻结）

**跑完再聚合**，不因单个 gate 失败而中止。

**追加边界（冻结）**：

> **一个 Gate failed 不得改变后续 Gate 的输入，也不得让 Runner 修改后续 Gate 的执行语义。**

```
Gate A → failed
Gate B → 仍按原 request 执行
Gate C → 仍按原 request 执行
        ↓ aggregate
```

**否决**：`A failed` → Runner 改 B 的参数 / 降级 B / 跳过 B。V1 **不引入** dependency / 隐式降级。

## 10. `optional` 与 execution policy（Q6 重构后冻结）

**`optional` 是「参与资格」属性，不是「失败语义」属性。**

```yaml
# Registry / request 层 —— 参与资格
enabled:  true | false
optional: true | false      # 该 Gate 是否必须参与本次执行

# Policy 层 —— 显式失败处理
execution_policy:
  on_failed: block | continue
```

语义：

| 情形 | 结果 |
|---|---|
| `required` + `failed` | **阻断** |
| `optional` + gate 未参与 | 允许不参与（**必须记录原因，不得静默**） |
| `optional` + gate 执行且 `failed` | **仍是 `failed`**，记录为 `failed`；是否阻断由 `on_failed` 决定 |

**明确否决两种简化**：

```text
optional=true → failed 自动变 warn      ✗ 把 Gate 事实与 Runner 策略耦合
optional=true → failed 自动继续        ✗ 后门：绕过 failed 阻断
```

> `optional` 绝不可成为绕过 `failed` 阻断的隐式后门。

## 11. Runner 实现前的前置条件（尚未满足）

| # | 前置条件 | 状态 |
|---|---|---|
| 1 | Registry 声明 `supports_json: true` 且 `cmd` 含 `--json` | ❌ **未做**（事实 #1）；**但现仅 2 个 gate 符合**（见下） |
| 2 | `checkstyle-gate` 处置 | ✅ **已裁定**：移出 develop 执行集合（详见 §11.1） |
| 3 | `comment-lint` 处置 | ⏸ **裁定受阻** —— 先决问题是它是否为真 Gate（详见 §11.2） |
| 4 | `{src}` / `[--flag]` 模板语法解释器 | ❌ **不存在** |
| 5 | 「未参与」事实的记录方式（`not-executed`?） | ❌ **留待 Runner 设计** |

### 11.1 #2 裁定：`checkstyle-gate` 移出 develop（已定案）

**现状**：`enabled: true` + 无 Result Contract → 按规则 7 直接 Contract Error。

**三个候选方案并不等价**：

| 方案 | 与 V1 Contract 的关系 |
|---|---|
| **移出 develop / `enabled: false`** | ✅ **一致** |
| `supports_json: false` | ❌ **不能解决问题** |
| 补 Result Contract | ⏸ 可行，但等于重新纳入 V1 Gate 范围 |

> **`supports_json: false` 为何无效**：它回答的是「Runner 能否以 Result Contract 方式调用」，而规则 7 回答的是「一个 `enabled` Gate 是否必须具备 Result Contract」。`enabled: true` + `supports_json: false` + 无契约 → **仍然 Contract Error**。它并未绕过规则 7，只是换了个字段描述同一事实。

**裁定**：`checkstyle-gate` **V1 移出 develop 执行集合**（`enabled: false`）。

**保留**：其 Registry 元数据与实现**均不删除**，标记为 **V1 excluded / dormant**。重新启用路径：

```text
补 Result Contract → 声明 supports_json: true → Failure-Proof → 重新 enabled
```

> 不为让 Runner 跑通而临时制造半成品 Contract。

### 11.2 #1 的现状更正：仅 2 个 gate 契约一致

原以为「3 个 gate 补 `--json` 即可」，回检后**不成立**：

| Gate | Schema 一致 | 说明 |
|---|---|---|
| `format-check` | ✅ | 附二实现 |
| `format-jdt-c2` | ✅ | 附三实现 |
| `comment-lint` | ❌ | **5 个必需键全缺**（附一勘误）；`--json` 与 `--report-only` 不互斥，可组合 |
| `checkstyle-gate` | ❌ | 无出口（§11.1 移出） |

> **V1 实际只有 2 个契约一致 Gate。** #1 因此不能一次做完 —— `comment-lint` 需先**适配 Schema**（新增 5 键），属实现工作，不在 Registry Alignment 范围内。

### 11.3 #3 裁定：`comment-lint` 是 develop V1 的正式 Gate（已定案）

> **参与 Gate Decision ≠ Gate 自己负责决定是否阻断。**

**裁定内容**：

| 项 | 裁定 |
|---|---|
| Gate 身份 | **`comment-lint` 是 develop V1 的正式 Gate，参与 Gate Decision** |
| `optional` | **`false` 保留**（正式参与）；`optional` 不改变 outcome（规则 10） |
| `--report-only` | **不再承担「是否阻断」语义**；阻断由 `execution_policy.on_failed` 决定 |
| Schema | **必须适配**统一 Result Contract；`--json` 须产出**单行** Schema 一致 JSON |
| exit 2→1 封顶 | 属 **comment-lint 的实现债 / 适配项**，**不是 Runner 的兼容逻辑** |
| `:27` 文档不一致 | 适配时一并**核实**，但**不得为文档一致性自行假设 exit 3 语义** |

**为何选「是」**：`comment-lint` 的 JSON 载荷**已包含 Gate 判断所需的真实事实**（`summary.DELETE/REVIEW/KEEP`），缺的只是**按冻结 Schema 输出**。不因适配未完成而将其降级为非 Gate。

**为何必须移除 gate 内的封顶**：

```text
Gate --report-only → exit 2 封顶为 1 → Runner 误认为只是 warned
```

这等于把 **Execution Policy 偷偷塞回 Gate**。正确分层：

```text
comment-lint 检测事实 → Result Contract(outcome=failed)
                                  ↓
                    execution_policy.on_failed: block | continue
```

**`--report-only` 的去留（刻意不冻结）**：已知 `--json` + `--report-only` 可共存且 JSON 载荷不变。故**先不冻结删除** —— 待统一 Result Contract 输出真实 `outcome` 后，再判定它是否仍有其他业务用途：有则重定义为纯输出/展示选项，无则可移除。

### 11.4 修正后的推进顺序

```text
① Result Contract Schema          ✅ 附一（+ 勘误）
② format-check                   ✅ 附二 (8607da7)
③ format-jdt-c2                  ✅ 附三 (a3e2d9c)
   ③b --setup checksum bugfix    ✅ (0ef9477)
④ Gate Execution Contract        ✅ 附四（已冻结）
⑤ #2 checkstyle-gate 移出 develop ✅ §11.1（裁定已定，Registry 未改）
⑥ #3 comment-lint 裁定            ✅ §11.3（本节）
⑦ comment-lint Result Contract 适配 + Failure-Proof   ⬜ **下一步**
⑧ Registry Alignment（#1）                            ⬜
⑨ Template Interpreter（{src} / [--flag]）            ⬜
⑩ 「未参与」记录形态                                  ⬜
⑪ Runner 设计                                          ⬜
```

> **现在不做 Registry Alignment** —— `comment-lint` 未适配前，#1 的范围尚未确定。

### 11.5 过程规则：Schema Freeze 触发 Capability Revalidation

> **每次冻结任何 Contract，都必须触发一次能力重估（Capability Revalidation）—— 不得沿用冻结前的 READY / GAP 判定。**

**来源**：`comment-lint` 的 READY 判定发生在 Schema 冻结**之前**，依据均为冻结前标准；Schema 冻结后未回检，直到本轮实测才发现其 `--json` 与 Schema 完全不兼容。附二 / 附三 因在冻结后实现，天然一致，故未暴露此问题。

**规则化**：冻结动作的完成条件包含「**所有基于更早标准做出的能力判定已逐个回检**」。

> 本规则**仅约束后续冻结流程**，不扩大当前实现范围。

## 11.0 附：#3 的原始问题与事实（保留备查）

`comment-lint` 当前 `optional: false` + `cmd: --report-only` 看似是「`optional` 与 `--report-only` 冲突」，实则**两者维度不同**：

```text
optional      → 是否参与执行（参与资格）
--report-only → Gate 自身的运行模式
```

**不能用 `optional: true` 解决** —— 规则 10 已冻结：`optional` 不得改变 outcome、不得成为绕过 `failed` 的后门。

**先决问题（需裁定）**：

> **`comment-lint` 在 develop V1 中，是不是一个真正参与 Gate Decision 的 Gate？**
>
> - **是** → `--report-only` 本身需重新审查（它把「只报不拦」烤进了 gate，与 Q6 的 `execution_policy` 分层冲突）
> - **否** → 不应以当前 `enabled: true` + `optional: false` 进入 Runner 阻断链

**相关事实**（本轮回检所得）：

| # | 事实 |
|---|---|
| 1 | `--report-only` **只把 exit 2 封顶为 1**（`:1087`），**JSON 载荷完全不变** → 即 **exit code 低报真实结果** |
| 2 | 若 gate 改为如实输出 `outcome=failed`，则「只报不拦」应由 `execution_policy.on_failed: continue` 表达，而非 gate 内部封顶 |
| 3 | 文档不一致：`:27` 称 `--report-only` 时 exit 3 也封顶为 1，但代码只封顶 `exit_code == 2` —— **exit 3 实际不被封顶** |

> **第 5 项刻意不在本 Contract 中预设** —— 规则 10 只要求「必须记录原因、不得静默」，具体记录形态属 Runner 设计范畴，不在此处编造。

## 12. 冻结后的推进顺序

```text
① Result Contract Schema          ✅ 附一
② format-check                   ✅ 附二 (8607da7)
③ format-jdt-c2                  ✅ 附三 (a3e2d9c)
   ③b --setup checksum bugfix    ✅ (0ef9477)
④ Gate Execution Contract        ✅ 本节（已冻结）
⑤ Registry 前置条件落地          ⬜ 未开始（第 11 节 1–4 项）
⑥ Gate Runner 设计               ⬜ 未开始
⑦ Runner Failure-Proof           ⬜ 未开始
⑧ 整体 Gate Execution            ⬜ 未开始
```

---

# 附五：comment-lint Gate Result Contract 落地（Implemented，2026-09-30）

冻结序列第 ⑦ 步完成。**三个 Gate 的 Result Contract 全部落地且 Schema 一致。**
Registry 仍未修改。

## 改动范围（3 个文件）

| 文件 | 性质 |
|---|---|
| `tools/comment-lint.py` | `--json` 产出统一 Schema 单行 Result；移除 `--report-only` 封顶 |
| `cli/tests/test_comment_lint.py` | 既有 45 例迁移至新 Schema + 新增 12 例（→ 57） |
| `reports/proposals/P79-CONTRACT-EVALUATOR-V1.md` | 附一勘误 · 附四 §11 · 本节 |

**未改**：`config/main-chain-capabilities.yaml`（Registry）· `tools/format-check.py` · `tools/format-jdt-gate.py` · `tools/check.py` · `tools/pre_commit_gate.py`。

## 三项裁定的落地

| 裁定 | 实现 |
|---|---|
| ① 解析通道不可用 → `env/failed` | `_emit_result("env","failed",…)`，`facts={}`，`diagnostics.error` |
| ② `fix` + `--json` → `unclassified/failed` + `deferred` | main 中拦截；原 `fix` 专属 JSON payload 分支随之移除（已不可达） |
| ③ **移除 `--report-only` 的 exit 2→1 封顶，保留 flag** | `outcome` 与 `exit_code` 均由 `facts` 确定性推导，二者恒一致 |

### ③ 的核心：消除 facts 与 outcome 的自相矛盾

```text
移除前：facts.DELETE>0 → exit 2 → --report-only → exit 1 → outcome=warned
                                  ↑ facts 说有 DELETE，outcome 却说 warned
```

> 那不是「策略差异」，而是 **Gate Result 自身语义不一致**，且等于把 Execution Policy 偷藏进 Gate。
> 移除后：`facts.DELETE>0 → outcome=failed / exit=2`；是否阻断由 `execution_policy.on_failed` 决定。
>
> `--report-only` flag **保留**（Registry 仍在用），help 已如实改为「V1 起不再封顶退出码、不改变 outcome」。**是否删除该 flag 属独立决策，未在本次处理。**

## 枚举绑定（V1 只覆盖 judge）

| 路径 | exit | stage | outcome | facts |
|---|---|---|---|---|
| 路径不存在 | 3 | `input` | `failed` | `{}` |
| 解析通道不可用 | 3 | `env` | `failed` | `{}` |
| judge · `DELETE>0` | 2 | `check` | `failed` | `DELETE/REVIEW/KEEP/actionable/comments` |
| judge · `REVIEW>0` | 1 | `check` | `warned` | 同上 |
| judge · 无发现 | 0 | `check` | `passed` | 同上 |
| `fix` + `--json` | 2 | **`unclassified`** | `failed` | `{}` + `diagnostics.deferred` |

`input` 与 `env` **同为 exit 3**，由 `stage` 区分 —— exit 无法反推，已由测试钉住。

**非 JSON 模式不是另一套 Result Contract**：保持既有 CLI 行为（人类输出、`fix` 预演文本），仅 `--json` 路径承担 Result Contract。

## Failure-Proof：7/7 变异全部被捕获

| # | 故意破坏 | 结果 |
|---|---|---|
| 1 | `input` 路径无 Result | FAILED (2) |
| 2 | `env` 路径无 Result | FAILED (1) |
| 3 | `input` 谎报 `stage=check` | FAILED (1) |
| 4 | **`DELETE` 谎报为 `warned`** | FAILED (3) |
| 5 | `fix --json` 退回旧 payload | FAILED (2) |
| 6 | `facts` 键集被删减 | FAILED (5) |
| 7 | **单行 JSON 变多行** | FAILED (1) |

破坏7 值得单列：Result Contract **必须单行**，否则 Runner 不得不做文本拼接解析 —— 那是规则 R2 明令禁止的。

## 既有测试的契约变更（非回归）

15 项既有测试因 Schema 变更需迁移，已逐项更新并**在测试内注明裁定出处**：

| 变更 | 原因 |
|---|---|
| `payload["summary"]["DELETE"]` → `payload["facts"]["DELETE"]` | `facts`/`diagnostics` 分层（附一） |
| `payload["candidates"]`/`["mode"]`/`["parser"]` → `payload["diagnostics"][…]` | 同上：明细属审计层 |
| `test_fix_json_payload` → `test_fix_json_is_deferred_not_a_result_contract` | 裁定 ② |
| 新增 `test_fix_without_json_keeps_legacy_behavior` | 守住「非 JSON 保持既有行为」 |
| `test_report_only_caps_exit_at_warn` → `test_report_only_no_longer_caps_exit` | 裁定 ③ |

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **830 OK**（818 → 830，+12） |
| `comment-lint` 套件 | 57 OK（45 → 57） |
| `check.py` | PASS（2 既有 WARN） |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |
| `language-gate`（comment-lint.py） | 提示**改动前后一致**（既有，非本次引入） |

## 现状：三个 Gate 全部 Schema 一致

| Gate | Schema | Result 出口 | Failure-Proof |
|---|---|---|---|
| `format-check` | ✅ | `--json` | 7/7 |
| `format-jdt-c2` | ✅ | `--json` | 8/8 |
| `comment-lint` | ✅ | `--json`（单行） | 7/7 |
| `checkstyle-gate` | ❌ | 无 | V1 excluded（§11.1） |

**推进顺序更新**：

```text
①–④ Contract 与 Schema      ✅
⑤ checkstyle-gate 移出       ✅ 裁定
⑥ comment-lint 身份裁定      ✅
⑦ comment-lint 适配 + FP     ✅ 本节
⑧ Registry Alignment         ⬜ **下一步**（4 条 cmd 全部仍无 --json）
⑨ Template Interpreter       ⬜
⑩ 「未参与」记录形态          ⬜
⑪ Runner 设计                ⬜
```

---

# 附六：删除 `--report-only` + Registry Alignment（Implemented，2026-09-30）

冻结序列第 ⑧ 步完成。**Registry 已对齐，Runner 仍未开始。**

## 1. 删除 `--report-only`

**裁定**：删除该 flag（含代码 / help / 测试 / README 登记）。它已成 **no-op** —— `outcome` 严格由 `facts` 推导，是否阻断由 `execution_policy.on_failed` 决定，Gate 层无任何职责残留。

**理由**：V1 目标是「最小、稳定、可验证」，而非最大兼容。保留一个不改变行为的参数，会让后续维护者追问「它到底影响什么」，这正是要避免的隐含语义。

**取代的旧裁定**：`P69-AI-COMMENT-SLOP-GATE.md` §"是否去掉 `--report-only` 翻 FAIL"（用户裁定 2026-09-23：**维持现状，先观察一段时间**）—— **本次裁定取代之**。

> **观察入口未丢失**：P69 记录观察入口为「`comment-lint --diff --report-only` 的 DELETE/REVIEW 计数」。该计数现由 Result Contract 的 `facts.DELETE` / `facts.REVIEW` 提供 —— **入口迁移且更精确**（stdout 单行 JSON，不受 exit 封顶影响）。

**测试变更**：`test_report_only_no_longer_caps_exit` → 拆为两例：

| 新测试 | 作用 |
|---|---|
| `test_report_only_flag_is_removed` | 删除后不得再被接受（`SystemExit`） |
| `test_outcome_is_never_downgraded_from_facts` | 防回归：任何「只报不拦」式 outcome 降级都不允许 |

## 2. Registry Alignment

| Gate | `enabled` | `supports_json` | `cmd` 含 `--json` |
|---|---|---|---|
| `format-check-a` | `true` | `true` | ✅ |
| `comment-lint` | `true` | `true` | ✅ |
| `format-jdt-c2` | `true` | `true` | ✅ |
| `checkstyle-gate` | **`false`** | 不参与 V1 | ❌（无契约） |

同时在 Registry 顶部写入两条硬约束注释：`supports_json <=> cmd 含 --json`、`enabled 必须具备 Result Contract`。

**`checkstyle-gate` 保留全部元数据**（`cmd` / `env` / `optional`），仅置 `enabled: false` 并注明重新启用路径 —— 移出执行集合 ≠ 删除定义。

## 3. Registry Alignment 校验（新增 9 例，`cli/tests/test_gate_registry_alignment.py`）

把「Registry 只声明能力，不由 Runner 推断」这条边界**钉成可执行断言**：

| # | 断言 | 守护的边界 |
|---|---|---|
| 1 | `supports_json` ⟺ `cmd` 含 `--json`（双向） | Runner 不得自行追加 `--json` |
| 2 | `enabled: true` 必须声明 `supports_json` | 规则 7：enabled 却无契约 = Contract Error |
| 3 | V1 排除的 gate 必须 `enabled: false` 且不声明 `supports_json` | §11.1 |
| 4 | V1 排除的 gate **必须保留 `cmd` / `env`** | 防止「移出」被误做成「删除」 |
| 5 | **声明 `supports_json` 的 gate，其 CLI 必须真的接受 `--json`**（实跑 `--help`） | 契约一致性是**可执行事实**，不是声明 |
| 6 | 出现「未登记工具的 enabled gate」时失败 | 强制补齐，避免漏检 |
| 7 | `comment-lint --json` 端到端产出冻结 Schema 键集 | 端到端最小校验 |

> **第 5 项是关键**：它把「能力声明」与「实际可执行」绑定。若某个 gate 声明了 `supports_json: true` 但 CLI 不接受 `--json`，CI 立即失败 —— 而非等到 Runner 运行时。

### Failure-Proof：3/3 变异全部被捕获

| # | 故意破坏 | 结果 |
|---|---|---|
| 1 | 删 `supports_json`（`cmd` 仍有 `--json`） | FAILED (3) |
| 2 | 声明 `supports_json` 但 `cmd` 无 `--json` | FAILED (2) |
| 3 | `checkstyle-gate` 被重新 `enabled: true` | FAILED (3) |

## 4. 未处理项（受保护路径，需单独确认）

`templates/runtime/runtime-develop.md`（**受保护路径**）的散文仍提及 `--report-only`：

| 行 | 内容 |
|---|---|
| `:202-203` | 「P69 MVP runs it **report-only**, i.e. it never blocks the task」+ 命令行含 `--report-only` |
| `:209` | 「`--report-only` caps FAIL at 1」 |

该文件**不在本次授权范围内**，故**未修改**。删除 flag 后这三行已与实现不符，需单独确认后修正。

> 另：`reports/P69-*.md` 作为**历史提案记录**保持原样不改写 —— 改写历史是错的；取代关系记录于本节。

## 5. 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **840 OK**（830 → 840，+9 ＋ 1 拆分） |
| `comment-lint` 套件 | 58 OK |
| `check.py` | PASS（2 既有 WARN） |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |

## 6. 现状

```
Result Contract
├─ format-check       ✅   FP 7/7
├─ format-jdt-c2      ✅   FP 8/8
└─ comment-lint       ✅   FP 7/7
   checkstyle-gate    ⏸ V1 excluded / dormant（enabled: false，元数据保留）

Registry Alignment   ✅ 3 个 V1 Gate（supports_json + --json 双成立）

Runner               ❌ NOT STARTED
```

**推进顺序更新**：

```text
①–⑧ Result Contract + Registry   ✅
⑨ Template Interpreter（{src} / [--skip] / [--check-commit]）  ⬜ 下一步
⑩ 「未参与」记录形态                                        ⬜
⑪ Runner 设计                                              ⬜
```

---

# 附七：Template Interpreter Contract V1（FROZEN，2026-09-30）

**只冻结模板语法，不实现解释器。Runner 仍未开始。**

（编写时点：⑧ 完成、⑨ 待做。**「Runner 仍未开始」是当时的时点陈述** ——
现已实现，见 `tools/gate-runner.py` 与 `test_gate_runner.py`。）

## 0. Registry 中实际存在的模板语法（穷举，非推测）

> ⚠️ **本表是冻结时点（2026-09-30）的快照，不是现行 Registry。**
>
> **现行事实以 `config/main-chain-capabilities.yaml` 为唯一来源**，
> 由 `test_capability_matrix.py::test_adopted_cells_match_registry_exactly`
> 机械校验。
>
> 本表**冻结的是词汇表**（占位符 4 个 + 可选片段 2 个），该词汇表与
> `tools/gate-template.py` 的 `PLACEHOLDERS` / `OPTIONAL_FLAGS` 由
> `test_gate_template.py::test_frozen_doc_vocabulary_matches_interpreter` 钉住 ——
> **这一项不会漂移，因为 cmd 里的字面 flag（如 `--changed`）不属于模板词汇。**
>
> 表中**具体 cmd 文本**已发生两处变化（见下方「快照漂移」）。

| Gate | enabled | `cmd`（**冻结时点快照**） | 占位符 | 可选片段 |
|---|---|---|---|---|
| `format-check-a` → 现 `format-check` | `true` | `… format-check.py {src} --changed --json [--check-commit]` | `src` | `--check-commit` |
| `comment-lint` | `true` | `… comment-lint.py {src} --diff --json` | `src` | — |
| `format-jdt-c2` | `true` | `… format-jdt-gate.py {src} --batch --json [--skip]` | `src` | `--skip` |
| `checkstyle-gate` | **`false`** | `{checkstyle_java} -jar {checkstyle_jar} -c {repo}/checkstyle.xml {src}` | `checkstyle_jar` · `checkstyle_java` · `repo` · `src` | — |

#### 快照漂移（V1 收口盘点发现，2026-09-30）

| 位置 | 冻结时点 | 现行 | 性质 |
|---|---|---|---|
| 第 1 行 gate 名 | `format-check-a` | `format-check` | 早已改名（Result Contract 阶段，R3/E5） |
| 第 3 行 `cmd` | `--batch --json [--skip]` | `--batch --changed --json [--skip]` | 门禁语义裁定 B 后 Adoption |

**两处都不影响冻结的词汇表**，故 Interpreter Contract 无需改动。
但它们曾让「冻结文档」看起来像现行规格 —— 故加上述警示框与机器校验。

**全部占位符（4 个）**：`src` · `repo` · `checkstyle_java` · `checkstyle_jar`
**全部可选片段（2 个）**：`--check-commit` · `--skip`

> **enabled 的三个 gate 只用到 `{src}`**；其余 3 个占位符全部属于 `enabled: false` 的 `checkstyle-gate`。

**两处易被实现错的事实**：

1. **`{repo}/checkstyle.xml` —— 占位符后紧跟字符**。`{repo}` 与 `/checkstyle.xml` 位于**同一个 argv token**。故替换必须是 **token 内子串替换**，不能按整 token 匹配 `{xxx}`。
2. **`{checkstyle_java}` 位于 token 首位置**（`argv[0]`），即解释器产出的是 **argv 数组**（含可执行文件），不是 shell 字符串。

## 1. 职责边界（冻结，最重要一条）

> **Template Interpreter 只负责「模板 → argv」，不负责 Gate 能力判断、Result Contract 判断或 Execution Policy。**

```text
Registry
   │  cmd template
   ▼
Template Interpreter
   │  argv
   ▼
Gate Process
   │  Result JSON
   ▼
Result Contract
   ▼
Execution Policy
```

> 解释器**不**判断 `supports_json` · **不**解析 Result · **不**决定阻断。
> 否则 Runner 会退化为同时解释 Registry / 模板 / Gate Result / Policy 的「大杂烩」。

## 2. 两类语法（冻结）

| 语法 | 语义 | 规则 |
|---|---|---|
| `{name}` | **必填位置参数占位符** | 取值由 `request` 提供的 `inputs` 决定 |
| `[--flag]` | **可选参数片段** | 出现则**原样**作为一个 argv token；不出现则**干净移除** |

**硬规则**：

| # | 规则 |
|---|---|
| T1 | 解释器**不得自行猜测**其他 `{xxx}` / `[xxx]` 语义 |
| T2 | **未识别的占位符必须失败**，不得原样执行（`{srcc}` → 静默当字面量 = 灾难） |
| T3 | 必填占位符在 `inputs` 中缺失 → **失败** |
| T4 | 可选片段缺失时**干净移除**：不得留多余空格、不得产生孤立参数或空 token |
| T5 | 替换为 **token 内子串替换**（支持 `{repo}/checkstyle.xml`） |
| T6 | 产出为 **argv 数组**（`argv[0]` = 可执行文件），**不经 shell**（不 `shell=True`、不拼字符串） |
| T7 | 未知语法（未闭合 `{`、未闭合 `[` 等）→ **失败** |
| T8 | 解释器**不校验** `inputs` 的值是否合法（如路径是否存在）—— 那是 Gate 自己的事（表现为 `stage=input`） |

> **T2 的理由**：`{srcc}`（拼写错误）若被当字面量，命令会带着一个诡异参数执行，产生**无法解释的结果**。宁可启动失败。
>
> **T8 的理由**：`{src}` 指向不存在的目录时，**正确行为是让 Gate 自己报 `stage=input` / `failed`** —— 若解释器抢先校验，就等于把 Gate 的 `stage` 语义搬到了 Runner，重新破坏职责边界。

## 3. 可选片段的取值来源（已冻结）

`[--skip]` 与 `[--check-commit]` 的出现条件**当前 Registry 未定义**。「不出现时干净移除」只规定了**移除行为**，未规定**谁决定出现**。

| 方案 | 说明 | 评价 |
|---|---|---|
| (a) `request.options` 显式列出 | Runner/request 层决定传哪些可选参数 | 显式，但 Runner 需知道 gate 的可选参数 |
| (b) Registry 声明条件 | 如 `optional_flags: {--skip: env.jdt.available}` | 声明式，但需引入条件语言 |
| (c) 恒定出现 | 总是传 | `--skip` 会使 gate 永远跳过 —— **不可接受** |

**裁定：采用 (a) `request.options` 显式控制。**

```text
options.skip = true         -> 展开 [--skip]
options.check_commit = true -> 展开 [--check-commit]
未提供 / false              -> 删除对应可选片段
```

**否决 (c) 恒定出现**：`--skip` 是**真实行为控制参数**，默认展开等于把可选参数变成默认行为 —— 属于**隐式改变 Gate 执行语义**。

**配套硬规则**：

> **Registry 不负责声明这两个 option 的默认值；Template Interpreter 只消费已解析好的 `request.options`。**

否则解释器会开始承担 Request Schema 的职责（又一次职责上移）。

## 4. 模板校验范围（已冻结）

`checkstyle-gate` 为 `enabled: false`，但其模板含 3 个占位符与 `{repo}/` 紧邻形态。

| 方案 | 说明 | 评价 |
|---|---|---|
| (a) 校验**全部**模板（含 disabled） | 语法错误在 CI 即暴露 | disabled 模板的占位符语义无消费者，可能过度约束 |
| (b) 只校验 **enabled** 模板 | 只保证会被执行的模板正确 | `{repo}/` 这类紧邻形态在 V1 **完全不被验证** |
| (c) 全部**语法**校验 + enabled 额外**求值**校验 | 语法 universally 检查；求值只对 enabled | 折中 |

**裁定：采用 (c) 全查语法 + 仅 enabled 查求值。**

```text
所有 Registry Gate  ->  Template Syntax Validation
                       ├─ {xxx} 是否属于已知占位符
                       ├─ [...] 是否属于已知可选片段
                       └─ token / 子串规则是否合法

enabled Gate         ->  Template Evaluation
                       ├─ 所需 inputs 是否齐备
                       └─ request.options 是否足以完成求值
```

因此 `checkstyle-gate`（disabled）：**必须检查模板语法**，**不验证本次执行所需 inputs**，**不真正展开执行**。

> **两个层次不得混在一起** —— 语法是 Registry 自身的静态一致性；求值是本次执行的动态条件。

## 5. 冻结后的推进顺序

```text
①–⑧ Result Contract + Registry Alignment   ✅
   ⑧b runtime-develop.md 契约对齐           ✅（受保护路径，已授权）
⑨ Template Interpreter Contract            ✅ 本节（语法已冻结）
⑨b §3 / §4 裁定                           ✅（本节已冻结）
⑩ Runner 设计                               ⬜ 附八（设计，不实现）
```

> **本节不含任何实现。** 解释器代码、Runner 代码均未开始。


---

# 附八：Gate Runner Contract V1（FROZEN，2026-09-30）

**设计已冻结。Runner 与 Interpreter 均未实现。**

## 0. 三项真实事实（冻结依据）

| # | 事实 | 处理 |
|---|---|---|
| 1 | Registry 原**无任何 policy 字段**（仅 `name/cmd/enabled/env/optional/supports_json`） | 已新增 `execution_policy.on_failed` |
| 2 | 顶层仅 `version`/`capabilities`/`gates`，`version: 1` | policy 作为 **gate 级字段**加入，不改顶层结构 |
| 3 | 本仓**无 `metrics/` 目录** | **V1 不落库**（见 §5） |

## 1. 职责边界（冻结）

```text
Registry ──► Template Interpreter ──► Gate ──► Result Contract ──┐
   │                                                                ▼
   └──────────── execution_policy.on_failed ────────────────►  Runner ──► Aggregate
```

**Runner 不做的事**（逐条归属，防止大杂烩）：

| 不做 | 归属 |
|---|---|
| 猜 gate 能力 / 补 `--json` | Registry 声明（附四 规则 1） |
| 模板语法判定 | Template Interpreter（附七） |
| 由 exit code 推断 `stage`/`outcome` | Gate 自己（附四 R1） |
| 解析 stdout 文本 | 只读那一行 JSON（R2） |
| 校验 `{src}` 是否存在 | Gate 自报 `stage=input`（附七 T8） |
| 重新推导 `outcome` | Gate 已给出，Runner 只消费 |
| **重新复制** `stage`/`facts`/`diagnostics` | 原样透传 gate 的 Result（§4） |

## 2. 裁定 ①：`execution_policy.on_failed` 进入 Registry

```yaml
execution_policy:
  on_failed: block | continue
```

**理由**：阻断策略是 Gate 的**执行契约**，不是 Gate Result。

**否决「由调用方传入」**：同一份 Registry 在不同调用者下产生不同执行语义 → 「谁决定阻断」在审计上变模糊。

**Runner 不得猜测**（三条全部钉死）：

```text
optional  ≠ continue
warned    ≠ policy
report-only 更不能承担 policy（该 flag 已删除）
```

> **`on_failed=continue` 只改变聚合阻断结果，绝不改变 gate 自己的 `outcome=failed`。**

**已写入 Registry**：4 个 gate 均声明 `on_failed: block`（`checkstyle-gate` 虽 disabled 亦声明，保持 schema 统一）。

## 3. 裁定 ②：`execution_status` 三态（不进 Result Contract）

```text
execution_status:
  executed            Runner 实际调用 Gate，并拿到合法 Result
  not-participating   Runner 根据 Execution Contract 决定不调用 Gate
  execution-failed    Runner 尝试执行，但执行契约失败
```

> **刻意不叫 `skipped` / `failed`** —— `failed` 会与 Gate 的 `outcome=failed` 混淆。

**四类互斥事实（边界冻结）**：

| 事实 | 载体 |
|---|---|
| Gate 没调用 | `execution_status = not-participating`（**无** `stage`/`outcome`） |
| 调用了，gate 自判无适用对象 | Result Contract：`stage=check` + `outcome=not-applicable` |
| 调用了，gate 判失败 | Result Contract：`outcome=failed` |
| 调用了，Runner 拿不到合法 Result | `execution_status = execution-failed` |

> **`not-participating` ≠ `not-applicable`**：前者是 **Runner 是否调用 gate** 的决定（gate 自己并不知道自己没被调用 → 属 Execution Contract）；后者是 **gate 跑了但无对象可判**（gate 自报 → 属 Result Contract）。**混用即破坏职责边界。**

### Execution Failure 六类（E1–E6，冻结）

| # | 类别 | 触发条件 | 阶段 |
|---|---|---|---|
| E1 | `contract-missing` | `enabled: true` 但无 `supports_json` | 执行前 |
| E2 | `template-invalid` | 语法非法 / 未知占位符 | 执行前 |
| E3 | `input-missing` | 必填占位符在 `inputs` 中缺失 | 执行前 |
| E4 | `spawn-failed` | 进程无法启动 | 执行后 |
| E5 | `result-invalid` | 无 JSON / 不可解析 / 键集不符 / `gate` 不匹配 / 枚举越界 | 执行后 |
| E6 | `stage-unclassified` | `stage=unclassified` | 执行后 |

**E1–E3 = 「gate 根本没跑」；E4–E6 = 「跑了但违约」** —— 与 Gate Failure 构成三类互斥事实。

### 关键钉死点：`execution-failed` 不得伪造 Gate Result

> E1–E6 发生时，`gates[].result` **应为空 / 不存在**，**不得制造 `stage`/`outcome` 去冒充 Gate 的结果**。

否则会把「门禁没跑起来」污染成「门禁判了失败」—— 恰是附四 规则 9 要防的混淆。诊断信息放 `gates[].diagnostics`。

## 4. 裁定 ③：Runner 输出与 exit 语义（冻结）

### 4.1 Runner Result（单行 JSON，**不重新复制 gate 字段**）

```json
{
  "runner": "develop-gates",
  "decision": "block | pass",
  "gates": [
    { "gate": "...", "execution_status": "executed",
      "result": { "gate": "...", "stage": "...", "outcome": "...",
                  "facts": {}, "diagnostics": {} } },
    { "gate": "...", "execution_status": "not-participating",
      "diagnostics": { "reason": "..." } },
    { "gate": "...", "execution_status": "execution-failed",
      "diagnostics": { "error": "E5", "detail": "..." } }
  ],
  "diagnostics": {}
}
```

**只冻结四要素**：`runner` 身份 · 整体执行决策 · per-gate `execution_status` · executed gate 的**原始** Result Contract。

> **不设计统计字段**（计数、比率等）—— 那是 Audit/Metrics 范畴，V1 不引入。
> **`result` 内为 gate 原样透传**，Runner 不裁剪、不重算、不重命名。

### 4.2 exit 语义（冻结）

| exit | 含义 |
|---|---|
| `0` | Runner 成功完成执行，且无 policy 阻断 |
| `1` | Runner 成功完成执行，但最终被 `execution_policy` 阻断 |
| `2` | Runner Execution Failure / Contract Failure |

| 情况 | Runner exit |
|---|---|
| 所有参与 gate `passed` | `0` |
| `warned` + policy continue | `0` |
| `failed` + policy **continue** | `0` |
| `failed` + policy **block** | `1` |
| optional gate 未参与 | `0` |
| E1–E6 任一 | `2` |

> **钉死**：**`exit 1` 不是「Gate failed」的机器映射**，而是「**聚合后的执行决策被阻断**」。`exit 2` 才代表「Runner 自己没完成合法的 Gate 执行」。
>
> 故 `failed` + `on_failed: continue` → **exit 0**：gate 确实判了失败，但执行契约允许继续。**这不是矛盾，是 policy 的定义。**

### 4.3 不提供 `--json` 开关（冻结）

```text
Gate CLI --json  ->  Result Contract   （能力要求）
Runner           ->  Runner Result    （本身即机器接口，无需模式切换）
```

> 再做 `runner --json` 会产生**两个输出协议**，无必要。

## 5. 审计落库：**V1 不落库**（冻结）

```text
执行 → 聚合 → stdout JSON → exit code
```

不引入 `metrics/` / Audit Store / Metrics 子系统。事实 #3 已确认本仓无 `metrics/`，**不为 P79/P71 的历史约定提前建立**。

> 否则 V1 会膨胀为：`Runner + Result Contract + Execution Contract + Template Interpreter + Audit Store + Metrics` —— 明显超边界。
>
> 若后续确需历史审计，**单独设计 Audit/Metrics Contract**，不在本轮。

## 6. 推进顺序

```text
①–⑧  Result Contract + Registry        ✅
⑧b   runtime-develop.md 对齐            ✅
⑨    Template Interpreter Contract     ✅ 附七
⑩    Runner Contract                   ✅ 本节
⑪    Interpreter 实现                  ⬜ 未开始
⑫    Runner 实现                       ⬜ 未开始
⑬    Runner Failure-Proof              ⬜ 未开始
```

> **⑪ 之前不得实现 ⑫** —— 先把模板 → argv 做成可独立验证的纯函数，再谈编排。
> **本节及附七均无任何实现。**

## 7. 一项待确认（不阻塞）

**`comment-lint` 的 `on_failed` 取值**：P69 MVP 立场是「只报不拦」，其载体 `--report-only` 已按裁定删除。现 Registry 写 `block`，**会反转 P69 立场**。

- 该字段**当前无任何消费者**（Runner 未实现），故写入 `block` 不产生即时行为变化
- 若需延续 P69 观察 stance，改为 `continue` 即可（**一词之改**）
- 已加测试 `test_optional_is_not_a_policy_alias` 防止 `optional` 与 `continue` 绑成同值（否则 `optional=true` 会成为绕过 `failed` 的后门）

---

# 附九：Template Interpreter 实现（Implemented，2026-09-30）

冻结序列第 ⑪ 步完成。**Runner 仍未实现**（附八规定 ⑪ 之前不得实现 ⑫）。

## 改动范围

| 文件 | 性质 |
|---|---|
| `tools/gate-template.py` | **新增** —— 纯函数，模板 → argv |
| `cli/tests/test_gate_template.py` | **新增** 25 例 |
| `cli/tests/test_gate_registry_alignment.py` | +2 例集成断言（共 15 例） |
| `tools/README.md` | 登记 |

**未改**：任何 Gate 实现 · Registry · `config/` 其余部分 · Runner（尚不存在）。

## 职责边界（实现层面已锁死）

```text
template + inputs + options  ->  argv[]
```

| 不做 | 归属 |
|---|---|
| 启动进程 | Runner |
| 检查路径是否存在 | Gate（自报 `stage=input`） |
| 判断 enabled / `supports_json` | Registry + Runner |
| 读 Result / 推导 outcome / 判 block | Runner / Gate / policy |

**验收标准已由测试钉住**：`{src}` 指向 `/no/such/dir-xyz` 时，Interpreter **仍产出**
`["python3", "g.py", "/no/such/dir-xyz", "--json"]` —— 「目录不存在」不是解释器的错误。

## 冻结语法的实现要点

| 规则 | 实现 |
|---|---|
| T1 不猜测其他语法 | `PLACEHOLDERS` / `OPTIONAL_FLAGS` 为显式冻结集合 |
| T2 未知占位符必须失败 | `validate_syntax` 对不在集合内的 `{xxx}` 抛 `TemplateSyntaxError` |
| T3 必填缺失即失败 | `MissingInputError`（区别于 `TemplateSyntaxError`，对应 E2 / E3） |
| T4 可选片段干净移除 | **按 token 丢弃**，不做字符串切割 → 天然不留空 token |
| T5 token 内子串替换 | `_PH.sub` → `{repo}/checkstyle.xml` → `/repo/checkstyle.xml` |
| T6 不经 shell | 产出 `list[str]`；**只有模板被分词，替换进去的值整体留在同一元素** |
| T7 未知语法失败 | 括号计数 + 独立 token 校验 |
| T8 不校验值合法性 | 值为任意字符串均可（`""`/`~/x`/`/dev/null` 都有测试） |

**两级错误类型**：`TemplateSyntaxError`(E2) 与 `MissingInputError`(E3) 分开 —— 前者是模板自身非法，后者是本次 inputs 齐备性问题。

## 测试：25 例 + Failure-Proof

覆盖附七要求的 10 项，另加**职责边界守卫**（不测 Gate 行为）与**纯函数性**两组。

### Failure-Proof：8/8 真实变异全部被捕获

| # | 故意破坏 | 结果 |
|---|---|---|
| 1 | 未知占位符被接受（T2 失效） | FAILED (1) |
| 2 | 可选片段恒定展开 | FAILED (1) |
| 3 | 可选片段恒定移除 | FAILED (1) |
| 4 | 不做替换（占位符原样透传） | FAILED (7) |
| 5 | **产出字符串而非 argv**（回到 shell 模型） | FAILED (10) |
| 6 | 缺失 input 不失败（T3 失效） | FAILED (2) |
| 9 | **替换后再按空格拆分**（真正的 shell 语义） | FAILED (3) |
| 10b | 去掉独立-token 校验 + `fullmatch`→`match` | FAILED (1) |

### 两个等价变异（已核实，非测试缺口）

| 变异 | 为何等价 |
|---|---|
| `argv.append(tok)` → `argv.extend(tok.split())` | 该处 `tok` 是 `{src}` 本身（不含空格），`split()` 是空操作 |
| `fullmatch` → `match`（单独） | 独立-token 语法校验已拦住 `x[--skip]`，两者对合法输入同解 |

> 两者代表的**真实风险**已由变异 9 与 10b 覆盖并被捕获。故判定为等价变异，非缺口。

## Registry ↔ Interpreter 集成（新增 2 例）

使**冻结语法集合与 Registry 实际模板成为同一事实源**：

| 断言 | 守护 |
|---|---|
| 每条 `cmd` 必须通过 `gt.validate_syntax` | Registry 出现未知 `{xxx}`/`[...]` 时 CI 立即失败，而非等 Runner 运行时 |
| enabled gate 的模板在 inputs 齐备时可求值且无残留占位符 | 模板与冻结语法不失配 |

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **871 OK**（844 → 871，+27） |
| Interpreter + Registry 套件 | 40 OK（25 + 15） |
| `check.py` | PASS（2 既有 WARN） |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |
| `language-gate`（gate-template.py） | **PASS**（cjk_ratio 0.27） |

## 推进顺序

```text
①–⑧  Result Contract + Registry      ✅
⑧b   runtime-develop.md 对齐          ✅
⑨    Template Interpreter Contract   ✅ 附七
⑩    Runner Contract                 ✅ 附八
⑪    Interpreter 实现                ✅ 本节
⑫    Runner 实现                     ⬜ 未开始
⑬    Runner Failure-Proof            ⬜ 未开始
```

---

# 附十：Gate Runner 实现（Implemented，2026-09-30）

冻结序列第 ⑫ 步完成。**Runner V1 端到端跑通。**

## 改动范围

| 文件 | 性质 |
|---|---|
| `tools/gate-runner.py` | **新增** —— 编排 + 聚合 |
| `cli/tests/test_gate_runner.py` | **新增** 34 例（**Contract 测试先于实现落地**） |
| `cli/tests/test_gate_registry_alignment.py` | 同步 gate 改名 |
| `config/main-chain-capabilities.yaml` | `format-check-a` → `format-check` |
| `templates/runtime/runtime-develop.md` | 同步改名 |
| `tools/README.md` | 登记 `gate-runner.py` |

**未改**：任何 Gate 实现（`format-check.py` / `format-jdt-gate.py` / `comment-lint.py`）· Interpreter。

## 实施中发现并修正的两处真实不一致

### ① Registry gate 名与工具自报名不符

| 来源 | 名字 |
|---|---|
| Registry | `format-check-a` |
| `format-check.py` 自报 | `format-check` |

按附四 R3（`gate` 名不匹配 → E5），`format-check-a` **永远无法执行**。该名是 Result Contract **之前**的「A 层」遗留命名。

**处置**：Registry 改名为 `format-check`（并留注释说明原因），`runtime-develop.md` 同步。

> 这是 §11.5「Schema Freeze 触发 Capability Revalidation」的又一实例 —— 命名同样是契约的一部分。

### ② Registry `cmd` 的路径基准从未被规定

`cmd` 写作 `python3 ai-system/tools/format-check.py` —— 这是**工作区根相对**路径（`ai-system` 的父目录）。附八从未规定相对哪个目录，结果三个 gate **全部**因脚本找不到而 E5。

**处置**：`spawn` 固定 `cwd = ai-system 的父目录`（`WORKSPACE_ROOT`）。**这不是 Runner 在猜能力** —— 路径基准是 Registry 自身的书写约定，Runner 只是遵从。

## 三条不可让步的规则（实现层已锁死）

| 规则 | 实现 |
|---|---|
| 三态严格保持 | `EXECUTION_STATUS = ("executed", "not-participating", "execution-failed")` |
| **E1–E6 不得伪造 Gate Result** | `_failed()` 只写 `diagnostics`，**不写 `result`** |
| `on_failed` 只参与聚合 | 聚合处读 `on_failed`，**从不回写 `result["outcome"]`** |

### 参与资格（附八 §4 的触发条件 —— 契约原未定义）

`not-participating` 的**触发**在冻结时未定义。实现采用**显式声明 + 必填原因**：

```text
not_participating = {gate_name: reason}
```

| 约束 | 理由 |
|---|---|
| **仅 `optional: true` 的 gate 可声明** | `optional` 是参与资格；mandatory 报 `participation-denied` |
| **reason 必填** | 附四规则 10：未参与必须记录原因、不得静默 |
| **Runner 不探测环境** | 那等于重新实现 gate 语义（`format-jdt-c2` 的 JDT 就绪判断属于 gate） |

## 端到端实测（真实 gate，非替身）

```text
exit = 1 | decision = block
  format-check     executed   check/passed
  comment-lint     executed   check/failed     ← 检出可删注释
  format-jdt-c2    executed   check/passed
```

`exit 1` 而非 2：gate 全部正常执行并给出合法 Result，聚合因 `comment-lint` 的 `failed` + `on_failed: block` 而阻断。

## Failure-Proof：8/8 变异全部被捕获

| # | 故意破坏 | 结果 |
|---|---|---|
| 1 | **`execution-failed` 伪造 Gate Result** | FAILED (4) |
| 2 | E6 `unclassified` 被放行为 `executed` | FAILED (1) |
| 3 | 忽略 `on_failed=continue` | FAILED (2) |
| 4 | **`exit 1` 被吞**（阻断不报错） | FAILED (2) |
| 5 | gate 名不匹配被放过 | FAILED (1) |
| 6 | mandatory gate 可声明不参与 | FAILED (1) |
| 7 | **单行 JSON 约束失效** | FAILED (1) ← 补隔离测试后 |
| 8 | **gate Result 被裁剪** | FAILED (2) |

### 破坏7 的测试隔离问题（记录）

首版测试用 `indent=2` 的多行 JSON，但**首行是 `{` 会先解析失败**，走不到行数检查 —— 变异因此未被捕获。

改为「**首行合法 JSON + 尾随噪声**」后才真正隔离出行数检查本身。这与 Interpreter 阶段的 `__pycache__` 假失败同源：**测试通过不等于测试有区分力**。

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **906 OK**（871 → 906，+35） |
| Runner 套件 | 34 OK |
| `check.py` | PASS（2 既有 WARN） |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |
| `language-gate`（gate-runner.py） | WARN（`cjk_ratio` 偏低，docstring 为中文、标识符为英文，**与 Interpreter 同类**） |

## 现状：V1 闭环完成

```text
Result Contract   3 gate 全部 Schema 一致 + Failure-Proof
Registry          3 gate 能力声明双成立 + on_failed + 校验 15 例
Interpreter       纯函数 + Failure-Proof 8/8（25 例）
Runner            编排 + 聚合 + Failure-Proof 8/8（34 例）
```

**下一步 ⑬ Runner Failure-Proof 的更深层验证**：真实工作区故障注入（如 gate 被删、jar 缺失、stdout 污染）下的分类正确性。

**V1 明确未做**（按冻结边界）：持久化 · metrics · 并行 · Gate dependency · 重试 · 动态 policy · 新增 Result 字段。

---

# 附十一：Runner 真实故障注入 Failure-Proof（⑬，2026-09-30）

**V1 Gate Runtime Failure-Proof 闭环完成。** 全部使用**真实进程与真实文件系统故障**，
不使用替身 spawn。**未改任何实现代码**（仅新增测试）。

## 核心原则：本阶段唯一要证明的事

> **故障发生在哪一层，就由哪一层负责报告。**

| 组 | 故障层 | 报告者 | 期望 |
|---|---|---|---|
| **A**（12 例） | **Runner 层**（起不了进程 / 拿不到合法 Result） | Runner | `execution-failed` + E1–E6 + exit 2 |
| **B**（7 例） | **Gate 层**（gate 自查发现环境/输入/质量问题） | **Gate** | `executed` + `stage`/`outcome` + 由 `on_failed` 决定 exit |
| **C**（2 例） | 输出与 exit 契约 | Runner | 单行 JSON 仍成立；exit 优先级正确 |

**B 组是本阶段的关键** —— 若 Runner 把 B 组误判为 E4/E5，就等于**越界替 gate 解释故障**。

## 一个反直觉但必须钉死的边界

```text
python3 /不存在的脚本.py   ->  解释器成功启动，stdout 为空  ->  E5（不是 E4）
/不存在的可执行文件        ->  连进程都没起                ->  E4
```

> **「脚本不存在」不等于 E4。** E4 的定义是**进程无法启动**，不是「gate 没跑成功」。
> 若混淆，Runner 就会变成一个「聪明的故障解释器」。

（由该边界直接产出了一条防回归测试 `a3_missing_script_via_python_is_e5_not_e4`。）

## A 组实测结果（12 例全通过）

| 故障 | 分类 | 关键验证 |
|---|---|---|
| 可执行文件不存在 | **E4** | `execution-failed`，不伪造 Result |
| 权限拒绝（无执行位） | **E4** | spawn/exec 层失败 |
| 脚本不存在（经 python3） | **E5** | 反直觉边界，见上 |
| stdout 混入日志 | **E5** | Result 无法合法解析 |
| JSON 后有尾随内容 | **E5** | 单行契约仍有效 |
| 非法 JSON / 空 stdout | **E5** | 不产生 fabricated Result |
| gate 名不匹配 | **E5** | `gate` 自报名受校验 |
| `stage=unclassified` | **E6** | 不自行推导 stage/outcome |
| enabled 无 `supports_json` | **E1** | — |
| 模板含未知占位符 | **E2** | — |
| 必填 input 缺失 | **E3** | — |

## B 组实测结果（7 例全通过，**真实 gate**）

| 用例 | 真实故障 | 期望 | 实测 |
|---|---|---|---|
| b1 | `format-check` 源目录不存在 | `executed` + `input`/`failed` + **exit 1** | ✅ |
| b2 | `format-check` 真实违规（单行 Javadoc） | `executed` + `check`/`failed` + exit 1 | ✅ |
| b3 | `format-check` 干净代码 | `executed` + `check`/`passed` + exit 0 | ✅ |
| **b4** | **`format-jdt-c2` 的 JDT 不可用** | **`executed` + `env`/`failed` + exit 1（不是 E4/exit 2）** | ✅ |
| b5 | `comment-lint` 检出可删注释 | `executed` + `check`/`failed` + exit 1 | ✅ |
| b6 | `format-jdt-c2 --skip` | `executed` + `not-applicable` + exit 0 | ✅ |
| b7 | 三个真 gate 同时跑 | 全部 `executed`，无任何伪造 Result | ✅ |

> **b4 是整组的核心**：JDT 不可用时 **gate 成功启动并自报 `env`/`failed`**。
> 若 Runner 记为 E4，等于把「环境不可用」误判为「进程起不来」—— 正是
> **Gate Failure ≠ Runner Execution Failure** 的核心分界。

## C 组：输出与 exit 契约（2 例）

| 用例 | 验证 |
|---|---|
| 两个 gate 同时故障 | Runner Result **仍为单行**；`decision=error`；两个 `execution-failed` |
| 一个 gate 正常 failed(block) + 一个契约失败 | **exit 2 而非 1** —— Runner 自身失败**优先于**聚合阻断 |

## 区分力验证：6/7 越界被捕获

首次运行 21/21 **全过** —— 对故障注入套件这是**可疑信号**，故必须验证其有区分力：

| # | 故意越界 | 结果 |
|---|---|---|
| 1 | stdout 空被误判为 E4 | FAILED (1) |
| 2 | 无输出被误判为 E4 | FAILED (2) |
| 3 | E6 判定写法变更 | **等价变异**（见下） |
| 3b | **E6 分支被完全移除** | FAILED (1) |
| 4 | `execution-failed` 伪造 Gate Result | FAILED (5) |
| 5 | exit 2 被降为 exit 1 | FAILED (8) |
| 6 | gate 名不匹配被放过 | FAILED (1) |

> **越界3 是等价变异**：改为 `if stage not in ("check","input","env")` 后，`unclassified` 仍落入 E6
> （非法 stage 已被更早的枚举校验拦下），对全部输入同解。移除分支后（3b）立即被捕获。

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **927 OK**（906 → 927，+21） |
| 故障套件 | 21 OK（A 12 + B 7 + C 2） |
| `check.py` | PASS（2 既有 WARN） |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |
| **工作区完整性** | **仅新增 1 个测试文件，无任何残留改动** |

## V1 闭环总览

```text
Result Contract    3 gate Schema 一致 + Failure-Proof
Registry           能力声明双成立 + on_failed + 15 例校验
Interpreter        纯函数 + Failure-Proof 8/8（25 例）
Runner             编排 + 聚合 + Failure-Proof 8/8（34 例）
Runner 故障注入     真实进程 + 真实 OS 故障，21 例 + 越界 6/7
```

**⑬ 未引入**（按冻结边界）：自动重试 · fallback command · 自动修复环境 ·
Runner 自行判断 gate 可用性 · 由 stderr 猜 `stage` · 由退出码猜 `outcome` ·
把 spawn failure 转成 Gate Result · 并行 · metrics / persistence。

> **下一步不是继续堆功能，而是基于真实运行结果做一次整体审查。**
