# D2 Integration Contract Review（只读审查）

**日期**：2026-09-30
**阶段**：D2-1（审 `runtime-develop` 当前 Gate 执行逻辑）
| Status | **Proposed** |

**性质**：**只读**。未修改任何实现文件。
**前提**：V1 Runtime Contract **Stable** —— 本阶段只建立**消费者**，不重新设计 Runtime。

---

## 0. 审查对象的事实

| 项 | 实测 |
|---|---|
| 模板 | `templates/runtime/runtime-develop.md`（362 行） |
| Gate 执行位置 | **Phase 3 → Implement Skill → Stage 6 Validation** |
| 阶段序列 | 1 Load Context → 2 Planning → 3 Wait Approval → **4 Implementation** → 5 Testing → **6 Validation** → 7 Acceptance → 8 Mark Complete → 9 Completion → 10 Stop |
| 模板中 Runner / aggregate 概念命中 | **0** |
| 诊断日志的机器消费者 | **无**（`tools/runtime_state.py:10` 与 `repo-lint.py:269` 只引用模板文件名） |

---

## 1. 当前 develop 的 Gate 执行链（现状）

```text
Phase 3 / Stage 6 Validation
    ↓
Agent 逐个手工执行 4 个 gate（命令硬写在模板里）
    ↓
Agent 自行解释每个 gate 的 exit code
    ↓
Agent 自行决定 PASS / FAIL / WARN 与「fix or justify」
    ↓
Agent 手写 per-run diagnostic log（gate name + exit/pass state）
    ↓
Phase 4 Completion
```

**关键事实**：模板中 **Registry（`gates.develop`）被引用为「配置来源」**，
但**实际执行的命令是模板里逐条复制的**。二者无机器关联。

---

## 2. 六问逐项审查

### ① Runner 的调用位置

**现状**：gate 在 **Stage 6 Validation** 执行，即 **Implementation(4) 与 Testing(5) 之后**。

```
Load(1) → Planning(2) → Approval(3) → Implementation(4) → Testing(5)
        → Validation(6, gates) → Acceptance(7) → MarkComplete(8) → Completion(9)
```

**审查结论**：**单点、末端**。这与 V1 Runner 的能力完全匹配 ——
Runner 是「一次性执行一组 gate 并聚合」的编排器，天然属于末端批量执行，
不适合在 planning 或 implementation 中间反复调用。

> **建议**：维持 Stage 6 单点。**不建议** `implement → gates → implement → gates`
> 的双跑模式 —— 那会让同一批 gate 执行两次，且两次的 `--changed` 输入不同
> （第一次的产出可能改变第二次的采集结果），语义变得难以裁定。

**待裁定**：见 §7 Q1。

### ② Runner 检查什么输入

**现状**：模板把 `<worktree>/src` 硬写进每条命令；`options` 不存在
（`--check-commit` 已在 B1 固定为无条件，`[--skip]` 由 `options.skip` 控制）。

**问题**：若把 Registry 的内容复制进 workflow，就会出现两份事实源 ——
这正是 B1 刚刚消除的那类漂移。

**审查结论**：`request` **只应包含 Registry 无法推导的内容**：

```json
{
  "gate_set": "develop",
  "inputs":  { "src": "<worktree>/src" },
  "options": { "skip": false },
  "not_participating": {}
}
```

| 字段 | 来源 | 说明 |
|---|---|---|
| `gate_set` | 常量 | `develop` |
| `inputs.src` | **调用方**（唯一真正的新输入） | Registry 无法推导 |
| `options.skip` | **调用方** | Registry 用 `[--skip]` 声明「由 options 决定」，但不提供默认值 |
| `not_participating` | **调用方**（见 ③） | — |

> **`--check-commit` 不得出现在 `options` 中** —— B1 已把它定为无条件，
> Registry 是唯一事实源。workflow 若再传一次，就重新产生了双重语义。

**待裁定**：见 §7 Q2。

### ③ `not_participating` 谁负责产生

**冻结前提**：**Runner 不探测环境**（附八）。故判断责任必须在调用方。

**现状**：模板对 `format-jdt-c2` 的描述是
「runs when the local JDT toolchain is ready — **this machine is ready**; on others use explicit `--skip`」。

**审查发现**：模板采用的是 **`--skip`**（让 gate 自己报 `not-applicable`），
而 V1 Runner 提供了**两个机制**：

| 机制 | 语义 | 归属 |
|---|---|---|
| `options.skip` | gate **被调用**，自报 `not-applicable` | Gate 产品语义 |
| `not_participating` | gate **未被调用**，Runner 记录 reason | Execution Contract |

**这两者正是审计 A2 的对象**，已裁定为 **P1 Debt、暂不改**。

**审查结论**：D2 **不应**在接入时替用户裁决 A2。接入应：

- **默认两者都不用** → `format-jdt-c2` 在无 JDT 机器上会 `env/failed` → 按
  `on_failed: block` **阻断**（这与 A1 的裁定一致：`optional` 不代表不阻断）
- 把「本机 JDT 是否就绪」作为**调用方的显式判断**留空，由人/Agent 决定

> 换言之：D2 接入**不解决**「无 JDT 机器如何不阻断」。那是 A2 + D2-2 的联合裁定，
> 不能在接入时顺手选一个机制。

**待裁定**：见 §7 Q3。

### ④ Runner exit 对 develop 的影响

**建议**（按你的裁定，不引入第四种语义）：

| Runner exit | develop 动作 |
|---|---|
| `0` | Gate execution completed, not blocked → 继续 Stage 7 |
| `1` | completed, **blocked** → **停止**，不进入 Stage 7 |
| `2` | Runner execution / contract failure → **停止** |

**审查补充**：`exit 1` 与 `exit 2` 都「停止」，但**停止的原因不同**，
必须在 Completion Report 中可区分：

- `exit 1` → 有 gate 判了 `failed`，且 policy 要求阻断 → **代码/内容问题**
- `exit 2` → **门禁本身没跑起来**（无契约 / 模板非法 / 进程起不来 / Result 违约 /
  `unclassified`）→ **工具链问题**

> 这正是附八 规则 9 的审计价值。若 develop 把两者都报成「gate failed」，
> 就丢掉了「是代码有问题还是门禁没跑起来」的可区分性。

### ⑤ Gate 输出如何暴露给 Agent

**现状**：模板要求 Agent 记录「gate name + exit/pass state」到诊断日志，
**无机器消费者**。

**审查结论**：**不重新格式化**。Agent 消费的就是 Runner 的单行 JSON：

```text
Runner stdout (单行 JSON)
    ↓
Agent / runtime 直接读取
    ↓
必要时追加 human-readable 摘要（不复制事实）
```

**明确禁止**：在 workflow 层把 `stage`/`outcome`/`facts` 重新组织成
「表格 / 另一套字段 / 自己的 PASS-FAIL 词表」。那会把 Runtime 的判定
复制到 workflow，重新产生 B1 那类漂移。

> **可讨论的一个细节**：`facts`/`diagnostics` 可能很大（`comment-lint` 的
> `diagnostics.candidates` 尤其大）。是否给 Agent 一个**摘要视图**？
> 我的判断：**不引入新格式**，而是让 Agent 按需读取 JSON 字段。
> 引入摘要视图等于新增一份「什么是重要事实」的判断，而那属于 Gate 领域。

**待裁定**：见 §7 Q4。

### ⑥ Runner 是否成为 develop 的唯一 Gate 入口

**建议裁定：成为唯一入口。**

**理由（你的判断成立）**：若 develop 既能直接执行 Registry 的 gate command、
又能走 Runner，则出现两条执行路径：

```text
develop → gate A（直接）
develop → gate B（直接）
develop → Runner → gate A/B
```

**必然漂移**：两套路径的 `--json`、exit 解释、policy 应用点都不同。
`checkstyle-gate` 就是一个现成的例子 —— 它在模板 `:236-241` 仍被完整描述为
可执行（含「Missing assets/environment → skip with a note」），
但 Registry 已在 ⑧ 把它置为 `enabled: false`。

> **这已是实际漂移，不是假设**。D2 接入必须同时删除模板中 4 条 gate 的
> 手工命令与 exit 解释，改为「执行 Runner 并消费其结果」。

**待裁定**：见 §7 Q5。

---

## 3. 接入后应删除 / 应迁移的清单

| 模板位置 | 现状 | 接入后 |
|---|---|---|
| `:196-203` `format-check` 命令 + exit 解释 + 检查项清单 | 手工执行 + 自行判 exit | **删除**，改为消费 Runner Result |
| `:204-217` `comment-lint` 命令 + exit 解释 + 判定语义详述 | 同上 | **删除命令与 exit 解释**；判定语义（`CQ-*` 规则）可保留为**参考链接** |
| `:218-229` `format-jdt-c2` 环境描述 + exit 解释 | 同上 | **删除命令与 exit 解释** |
| `:236-243` `checkstyle-gate` 完整执行说明 | 已 `enabled: false` 仍被描述为可执行 | **整段删除或标注 dormant** |
| `:244-246` 诊断日志「gate name + exit/pass state」 | Agent 手写 | 改为记录 **Runner Result 摘要**（`decision` + per-gate `execution_status`） |
| `:186-194` 手工格式自检 | 与 gate 无关（formatter 未安装） | **保留**（不是 gate） |

---

## 4. 接入后的目标链

```text
runtime-develop
    ↓
Stage 6 Validation：准备 request（inputs.src / options / not_participating）
    ↓
Gate Runner（唯一 Gate 入口）
    ↓
Registry → Interpreter → Gate → Result → aggregate
    ↓
Runner Result（单行 JSON）+ exit 0/1/2
    ↓
develop 消费 decision + per-gate execution_status
    ├─ exit 0 → 继续 Stage 7
    ├─ exit 1 → 停止（Gate Failure）
    └─ exit 2 → 停止（Runner Execution Failure）
```

> **develop 不再自己解释 Gate 的事实。**

---

## 5. 审查中发现的**新**事实（非本阶段裁定）

| # | 发现 | 证据 | 性质 |
|---|---|---|---|
| **E1** | 模板 `:236-241` 仍完整描述 `checkstyle-gate` 可执行 | Registry `:enabled false`（⑧） | **实际漂移**，⑥ 的现成证据 |
| **E2** | 模板「命令」与 Registry「`cmd`」无机器关联 | 模板逐条复制命令 | 接入即消除 |
| **E3** | 诊断日志要求「gate name + exit/pass state」**无机器消费者** | `runtime_state.py:10` / `repo-lint.py:269` 只引用文件名 | 与 P79 同类：无 SSOT 的产出 |
| **E4** | 模板已使用 `--json` 但仍按 exit 解释 | `:198` 命令含 `--json`，`:206-212` 仍写「Exit: 0 PASS / 1 WARN…」 | **契约已就位但消费方式未迁移**（⑧b 的遗留） |

---

## 6. 与已冻结 V1 契约的相容性检查

| V1 契约 | D2 接入是否触碰 | 说明 |
|---|---|---|
| Result Contract | **否** | develop 只消费，不产生 |
| Registry Contract | **否** | 接入后 Registry 反而成为**唯一**命令来源 |
| Interpreter Contract | **否** | Runner 内部使用 |
| Runner Contract | **否** | 接入只增加一个消费者 |
| `not_participating` 触发 | **可能** | 见 Q3 —— 需裁定，但**不改变**契约 |

> **结论**：D2 接入**不要求修改任何 V1 契约**。这是 V1 Stable 的直接体现。

---

## 7. 待裁定（6 项）

| # | 问题 | 我的建议 |
|---|---|---|
| **Q1** | Runner 调用位置 | **Stage 6 单点**，不双跑 |
| **Q2** | `request` 只含 `inputs.src` / `options.skip` / `not_participating`；**不含** `--check-commit` | 采纳（避免重建双重语义） |
| **Q3** | 「本机 JDT 未就绪」由谁声明 | **接入时不选机制**：默认两者都不用（会阻断，符合 A1 裁定）；A2 另行裁定 |
| **Q4** | Agent 是否消费摘要视图 | **不引入新格式**，直接读 Runner JSON |
| **Q5** | Runner 是否为唯一 Gate 入口 | **是**，并同时删除模板中 4 条手工命令 |
| **Q6** | `exit 1` / `exit 2` 的 Completion Report 措辞是否必须可区分 | **必须**（否则丢掉附八 规则 9 的审计价值） |

---

## 8. 下一步（按 D2 七步顺序）

```text
D2-1 审 runtime-develop Gate 执行逻辑      ✅ 本节
D2-2 定义 develop ↔ Runner Contract        ⬜ 依 Q1–Q6 裁定
D2-3 冻结接入方案                          ⬜
D2-4 Contract tests                        ⬜
D2-5 最小实现                              ⬜
D2-6 真实 develop 验证                      ⬜
D2-7 Failure-Proof                         ⬜
```

**本节未修改任何文件。**

---

## Review Log

| 角色 | 结论 | 日期 |
|---|---|---|
| User (AI Maintainer operator) | **proposed** —— D2-1 只读审查完成，Q1–Q6 待裁定；裁定前不修改 `runtime-develop.md` | 2026-09-30 |

---

# D2-2：develop ↔ Runner Contract（**Frozen**）

**只冻结三件事**：Request · Result · Completion。
**不重新讨论** Result Schema / Registry 能力 / Interpreter / E1–E6 / `optional` /
`stage`·`outcome` / `on_failed` —— 这些已属 **V1 Stable Contract**。

D2-1 的 Q1–Q6 **全部采纳**。Q5（删除模板手工命令）归为 **D2 实施项**，不在本节设计。

## 0. 一个措辞更正（Q6）

D2-1 曾把 `exit 1` 表述为「代码/内容问题」、`exit 2` 为「工具链问题」。**该表述不严谨**：

```text
exit 1 = Gate Execution 完成 = 聚合 decision=block
       = 至少存在 failed + on_failed:block
exit 2 = Runner Execution Failure = E1–E6
       = 至少有 Gate 未获得合法 Result
```

`env/failed + on_failed:block` 同样是 **exit 1**，而它是 **Gate Failure** 而非 Runner Failure。
故 Completion Report 采用**面向 Agent 的三分措辞**：

| exit | develop 措辞 | 严格含义 |
|---|---|---|
| `0` | **Gate Decision: PASSED / NOT BLOCKED** | 执行完成且聚合未阻断 |
| `1` | **Gate Decision: BLOCKED** | 执行完成，但聚合被 policy 阻断 |
| `2` | **Gate Execution: FAILED** | Runner 自身或契约失败（E1–E6） |

## 1. Request（Agent → Runner）

```json
{
  "gate_set": "develop",
  "inputs":  { "src": "<worktree>/src" },
  "options": { "skip": false },
  "not_participating": {}
}
```

| 字段 | 谁决定 | 说明 |
|---|---|---|
| `gate_set` | 常量 | 恒为 `develop` |
| `inputs.src` | **调用方** | 唯一真正的新输入 —— Registry 无法推导 |
| `options.skip` | **调用方** | Registry 以 `[--skip]` 声明「由 options 决定」，但不提供默认值 |
| `not_participating` | **调用方** | Q3 裁定：**接入时不使用**，恒为 `{}` |

### 明确**不**包含的字段

| 不含 | 理由 |
|---|---|
| `repo` | **三个 enabled gate 的模板均不使用 `{repo}`**（只有 `checkstyle-gate` 用，而它 `enabled: false`）。加入它等于为「看起来完整」而重建第二套 repo 语义 —— 与 N2 的边界划分冲突 |
| `--check-commit` 相关的 `options` | B1 已定为**无条件**，Registry 是唯一事实源。workflow 再传一次即重建双重语义 |
| 每个 gate 的 `cmd` / `enabled` / `supports_json` / `on_failed` | 全部由 Registry 提供，workflow **不得复制** |
| 任何「哪些 gate 必查」的表达 | 那是 Registry 的 `enabled` + `optional`，不是 workflow 的职责 |

> **若将来 `checkstyle-gate` 被重新启用**，届时才需要评估 `inputs` 是否要加
> `repo` / `checkstyle_java` / `checkstyle_jar`。**不为那一天提前重构。**

## 2. Result（Runner → Agent）

**Agent 直接消费 Runner 的单行 JSON，不做任何再加工。**

```text
Runner stdout（单行 JSON）
    ↓
Agent 读取
    ↓
必要时追加 human-readable 摘要（不复制事实）
```

**Agent 被禁止做的事**（全部已属 Runtime）：

- 解析某个 gate 的 exit code
- 判断 `DELETE` / `REVIEW` 数量
- 判断 JDT 是否可用
- 判断某个 gate 是否 `optional`
- 判断 `stage` / `outcome`
- 重新组织成表格、自己的 PASS-FAIL 词表，或任何「摘要视图」

> **Q4 裁定的理由再述**：引入摘要视图等于新增一份「哪些事实重要」的判断，
> 而那属于 **Gate 领域**。`facts` / `diagnostics` 可能很大（`comment-lint` 的
> `diagnostics.candidates` 尤其大），Agent 按需读取 JSON 字段即可。

## 3. Completion（exit 0/1/2 → develop 生命周期）

| Runner exit | develop 动作 | 措辞 |
|---|---|---|
| `0` | **继续** Stage 7（Acceptance Verification） | Gate Decision: PASSED / NOT BLOCKED |
| `1` | **停止**，不进入 Stage 7 | Gate Decision: BLOCKED |
| `2` | **停止**，不进入 Stage 7 | Gate Execution: FAILED |

**Q1 裁定**：Runner 在 **Stage 6 Validation 单点执行**，**不双跑**。

**不引入第四种语义。**

### 关于「停止」时的记录

诊断日志（`runtime-diagnostic-log.md`）当前的「each gate name + exit/pass state」
是 **Agent 手写**、**无机器消费者**（E3）。接入后应改为记录 **Runner Result 摘要**：

```text
decision: pass | block | error
exit: 0 | 1 | 2
per-gate: <gate> = <execution_status>       ← 不是 Agent 判定的 pass/fail
```

> `execution_status` 是**机器事实**；Agent 判定的「pass/fail」不是。
> 记录后者就是重新解释 —— E3 的本质问题。

## 4. 旧语义消除清单（**D2 实施项，不在本节设计**）

删除模板手工命令时，必须**同时消除**下列全部内容，否则会留下新的文档漂移
（E1 已是现成证据：Registry 早已 `enabled: false`，模板却仍在描述其可执行）：

| # | 待消除项 | 模板位置 | 备注 |
|---|---|---|---|
| L1 | `format-check` 手工命令 + exit 解释 + 检查项清单 | `:196-203` | 删除命令与 exit 解释；**检查项清单可保留为参考** |
| L2 | `comment-lint` 手工命令 + exit 解释 | `:204-212` | 同上 |
| L3 | `comment-lint fix` 修复命令 | `:217-219` | **保留** —— 见下方边界 |
| L4 | `format-jdt-c2` 手工命令 + 环境描述 + exit 解释 | `:220-229` | 删除 |
| L5 | `checkstyle-gate` 整段执行说明 | `:236-243` | **整段删除或标注 dormant**（E1） |
| L6 | 诊断日志「gate name + exit/pass state」 | `:244-246` | 改为记录 Runner Result 摘要（§3） |
| L7 | **计数/枚举式叙述**「gate results summary (… / checkstyle / unit tests)」 | `:274` | 删除或改为引用 Runner Result（E5） |
| L8 | 「Gate 自身是 read-only」之类的 gate 内部语义描述 | `:216-219` | 属 Gate 领域，模板不应复述 |

### 边界：修复 ≠ 门禁执行

`comment-lint fix`（L3）**保留**，因为：

- Registry 中**没有** `fix` 条目（Registry 只有 `check` 模式）
- `fix` 是**补救工具**，不是门禁执行
- 附三已裁定 `fix --json` → `unclassified`（V1 只覆盖 judge），但**不带 `--json` 的
  `fix` 预演**是合法的补救路径

> Q5「Runner 是唯一 Gate 入口」约束的是**门禁执行**，不约束**补救动作**。
> 这条边界必须写清，否则实施时容易把 `fix` 也删掉。

## 5. 审查新增发现

### E5 —— B1 的改名遗漏了模板的枚举叙述

`templates/runtime/runtime-develop.md:274` 仍写 **`format-check-a`**：

```text
- gate results summary (format-check-a / comment-lint / format-jdt-c2 / checkstyle / unit tests)
```

B1 当时只改了 `:197`，**遗漏了此处**。这正是 L7 要消除的「计数/枚举式叙述」——
它在 Registry 改名后成为新的事实源冲突。

> **同类记录的处置**（已核实，**不改**）：
> `config/maintenance.yaml:388` · `reports/P51-*.md` · `reports/P67-*.md` 中的
> `format-check-a` 均为**当时正确的历史记录**，与 P69 同类 —— 改写历史是错的。
> 唯一需修的是**活模板** `:274`。

## 6. D2-2 冻结后的推进

```text
D2-1 审 runtime-develop Gate 执行逻辑      ✅
D2-2 定义 develop ↔ Runner Contract        ✅ 本节（Request / Result / Completion）
D2-3 冻结接入方案                          ⬜
D2-4 Contract tests                        ⬜
D2-5 最小实现（含 L1–L8 旧语义消除）        ⬜
D2-6 真实 develop 验证                      ⬜
D2-7 Failure-Proof                         ⬜
```

**本节未修改任何实现文件。**
