# D2 Integration Contract Review（只读审查）

**日期**：2026-09-30
**阶段**：D2-1（审 `runtime-develop` 当前 Gate 执行逻辑）
| Status | **Implemented** |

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
| User (AI Maintainer operator) | **approved** —— Q1–Q6 全部采纳；七点接入契约冻结；D2-4/D2-5 合并提交（保留红→绿证据）；D2-6 PASS；D2-7 9/9。**正式收口 D2，不再做 D2-8** | 2026-09-30 |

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

---

# D2-3：接入契约冻结（**Frozen**）

**定义**：develop → Runner 的**适配边界**。**不扩大 V1 Runner。**

## 七点冻结

### 1. Stage 6 只调用一次 Runner

```text
Stage 6 Validation
    ↓
build request
    ↓
gate-runner.py <request.json>          唯一一次
    ↓
consume Completion
```

**不再逐个调用 gate。**（D2-2 Q1：单点，不双跑。）

### 2. Request 严格最小模型

```json
{ "gate_set": "develop",
  "inputs":  { "src": "<worktree>/src" },
  "options": { "skip": false },
  "not_participating": {} }
```

**不增加**：`repo` · `check_commit` · `json` · `on_failed` · gate command ·
gate enabled 状态。

前四项分别属 Registry / Interpreter / Runner 内部职责；
后两项属 Registry 职责。**workflow 一旦复制，即重建第二套事实源**（B1 的教训）。

### 3. Completion 只消费 Runner 事实

| Agent **允许**读取 | Agent **禁止**据此推导 |
|---|---|
| `decision` · `exit` | gate 的 exit code |
| `gates[].execution_status` | `DELETE` / `REVIEW` 计数 |
| `gates[].result.stage` / `.outcome` | stdout 文本 |
| `gates[].result.facts` | diagnostics 文本 |

> 读取 `stage` / `outcome` 是**消费**；由它们**重新判定** PASS/WARN/FAIL 是**重新解释**。
> 区别在于是否产出了新的判定词。

### 4. develop 的阻断判断只认 Runner exit

| exit | 措辞 | 触发条件（示例） |
|---|---|---|
| `0` | Gate Decision: PASSED / NOT BLOCKED | — |
| `1` | Gate Decision: BLOCKED | `env/failed + on_failed:block` 也是 exit 1 |
| `2` | Gate Execution: FAILED | E4 / E5 / E6 |

> **不得因为「都是失败」而合并 1 与 2。** 附八规则 9 的审计价值正在于此：
> 阻断（代码/内容问题）与门禁没跑起来（工具链问题）必须可区分。

### 5. `comment-lint fix` 保留为**独立补救动作**

```text
Runner 负责：Gate execution
Runner 不负责：remediation
```

允许 Agent 在 **Runner 返回之后**根据结果决定是否执行 `comment-lint fix`，
但它**不得被描述成 Gate execution 的一部分**。

> 依据：Registry 中**没有** `fix` 条目（只有 `check` 模式）——
> `fix` 从来不在门禁执行集合内。

### 6. 删除旧模板的「解释层」（D2-5 实施，L1–L8）

诊断日志段落的**目标形态**：

```text
Gate Completion:
- decision
- exit
- per-gate execution_status
```

**不得再出现**：

```text
format-check passed
comment-lint failed
exit 2 means ...
```

> 这类内容重新建立了第二套 Gate 语义。

### 7. Runner 输出是 Stage 6 唯一机器事实来源

**目标形态**：

```text
Registry -> Interpreter -> Runner -> Completion -> develop
```

**不得保留**：

```text
Registry ─────┐
Template ─────┼→ Agent 自己理解 → develop
Gate stdout ──┤
Gate exit ────┘
```

## 8. 特别钉死：Completion **不得**再设计一套 summary

Runner **已提供**：

```text
decision · exit · gates[].execution_status · gates[].result · diagnostics
```

develop 只需**呈现**这些事实，**不得再产生**：

```text
passed_gates · failed_gates · warnings · gate_summary
```

> 任何这类派生结构都是「事实 → Agent 二次解释 → 新事实」的漂移入口。
> 这与 D2-2 Q4 拒绝「摘要视图」是同一条原则，在接入阶段**更重要** ——
> 因为接入点正是一切派生最容易发生的地方。

## 9. D2-4 Contract Tests 的覆盖目标

**测调用方（Stage 6 / `runtime-develop.md`），不测 Runner** ——
Runner 已被 ⑩（34 例 + FP 8/8）与 ⑬（21 例真实故障注入）充分覆盖。

| # | 断言 |
|---|---|
| T1 | request 精确符合 D2-2 Schema（**且不含** `repo` / `check_commit` / `json` / `on_failed` / cmd / enabled） |
| T2 | Stage 6 只调用一次 Runner（不逐个调用 gate） |
| T3 | 不再直接执行 4 个 gate command |
| T4 | 不再解释 gate exit code（模板中无「Exit: 0 PASS / 1 WARN…」式表述） |
| T5 | exit 0/1/2 按三种 Completion 语义处理 |
| T6 | `comment-lint fix` 仍在 execution contract **之外** |
| T7 | 旧残留全部消失：`format-check-a` · `checkstyle-gate` 执行文案 · 手工诊断格式 |

> T7 的存在理由：E1 与 E5 已经是**两次实际发生**的模板漂移
> （`checkstyle-gate` 已被 `enabled: false` 却在模板中仍可执行；
> `format-check-a` 在 B1 改名后仍残留于 `:274`）。**漂移已经发生过两次，
> 就必须有能拦住它的断言。**

## 10. 推进

```text
D2-1 审 runtime-develop Gate 执行逻辑      ✅
D2-2 develop <-> Runner Contract           ✅
D2-3 接入契约冻结                          ✅ 本节
D2-4 Contract Tests（测调用方）             ⬜
D2-5 最小实现（L1–L8 旧语义消除）          ⬜
D2-6 真实 develop 验证                     ⬜
D2-7 Failure-Proof                        ⬜
```

**本节未修改任何实现文件。**

---

# D2-4 / D2-5：契约测试与接入实施（**Implemented**）

**Contract 测试先于实现**，保留完整红→绿证据链。

## 1. D2-4 红态证据（实施前）

`cli/tests/test_develop_gate_integration.py` —— **21 例，18 例失败**，
每项失败原因均直指「D2-5 尚未实施」：

| 失败项 | 归因 |
|---|---|
| `test_request_block_exists` + 5 个 T1 系列 | 模板中尚无 request 代码块 |
| `test_runner_referenced` / `test_runner_invoked_exactly_once` | 模板从未引用 Runner |
| `test_gate_tools_not_invoked_directly` | L1/L2/L4 未消除 |
| `test_no_manual_diagnostic_format` | L6 未消除 |
| `test_no_stale_gate_name` | E5（`format-check-a` 残留） |
| `test_no_checkstyle_execution_prose` / `..._only_mentioned_as_excluded_if_at_all` | L5 / E1 |
| `test_no_gate_enumeration_narrative` | L7 未消除 |
| `test_three_completion_phrases_present` / `test_records_machine_facts_not_agent_judgement` | Completion 段尚未建立 |

### 一次测试自身缺陷的修正（红态阶段发现）

首轮红态有 **5 个 `TypeError: 'NoneType' object is not subscriptable`** —— 这是
`setUp` 未守卫导致的**级联错误**，而非清晰失败原因。

**修正**：改为 `_req()` 辅助方法，缺失时以
「模板中缺少 develop 的 gate request 代码块 —— D2-5 尚未实施」清晰失败。

> 依据本项目已确立的纪律：**失败证据必须证明「因为未实现」，
> 而不是「测试自身写错了」**。级联 TypeError 两者都证明不了。

## 2. D2-5 实施（L1–L8 全消除）

| 项 | 处置 |
|---|---|
| L1/L2/L4 | 删除 4 条 gate 的手工命令与 exit 解释 |
| L3 | **`comment-lint fix` 保留**，并显式标注为 **post-execution remediation**，不属 Gate Execution Contract |
| L5 | `checkstyle-gate` 整段删除，改为「V1 排除（`enabled: false`），不得调用」 |
| L6 | 诊断格式改为 `decision` / `exit` / per-gate `execution_status` |
| L7 | 删除 `gate results summary (… / checkstyle / unit tests)` 枚举式叙述 |
| L8 | gate 内部语义（`CQ-*` 判定细则、JDT profile 语义）保留为 **reference only**，明确标注「非执行指令」 |

新增的 Stage 6 执行说明含：单次调用、request 代码块、Runner 命令、
exit 三态表、「1 与 2 不可互换」说明、`execution_status` 为机器事实、
**不得构建 summary 结构**。

## 3. 契约测试自身暴露的两个缺口（Failure-Proof 价值）

绿态后做越界验证，发现 **2 项真实缺口**（测试能通过但契约可被破坏）：

| 越界 | 首轮 | 补断言后 |
|---|---|---|
| `options` 偷加 `check_commit` | FAILED (2) | — |
| `inputs` 偷加 `repo` | FAILED (2) | — |
| exit 1 措辞改成 `Execution: FAILED`（1/2 混淆） | FAILED (1) | — |
| **删除「1 与 2 不可互换」** | **OK（漏过）** | FAILED (1) |
| **退回 Agent 判定 pass/fail** | **OK（漏过）** | FAILED (1) |
| 双跑 Runner | FAILED (1) | — |

**补的 3 条断言**：

1. `test_t5_exit1_and_exit2_stated_as_not_interchangeable` —— 断言该句**存在**
2. `test_t5_exit1_row_is_decision_not_execution_failure` —— exit 1 行不得含 `Execution: FAILED`
3. `test_t5b_diagnostic_block_records_machine_facts_exactly` —— **断言字面行**
   `- per-gate: <gate> = <execution_status>`，而非仅 `assertRegex` 该词
   （因该词在别处也出现，`assertRegex` 会漏过）

## 4. 三处测试断言过严/过宽的修正（实施阶段发现）

| 断言 | 问题 | 修正 |
|---|---|---|
| `inputs == {"src"}` | 取值是调用方提供的真实路径，本就该存在 | 改为校验**键集** `set(inputs) == {"src"}` |
| `options == {"skip"}` | 同上 | 改为校验**键集** |
| `gate-runner.py` 出现 1 次 | 散文提及（``through `tools/gate-runner.py` ``）被误计为调用 | 只计**命令行调用** `python3 … gate-runner.py` |

> 三处都是**修测试而非削弱实现** —— 契约未变。

## 5. 门禁

| 门禁 | 结果 |
|---|---|
| 契约测试 | **24 OK**（21 → 24，+3） |
| 全量单测 | **977 OK**（953 → 977，+24） |
| `check.py` | PASS |
| `path-audit` | 0 broken |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |

## 5b. 实施中被既有门禁抓到的两处自身错误

| # | 错误 | 被谁抓到 | 修正 |
|---|---|---|---|
| 1 | 重写时把 `commit-content.md` 指针一并删除 | `test_p62_commit_traceability::test_运行时不复制条款`（`'commit-content.md' not found`） | 指针移入 **reference-only** 段的 `format-check` 条目 —— 恰是它应在的位置 |
| 2 | 写成 `reports/P65-C2-PROFILE-SEMINALS.md`（正确为 `SEMANTICS`） | `path-audit`（1 broken path reference） | 修正拼写 |

> 两处都是**我的实施错误**，且都**不是被 D2-4 契约测试抓到**的 ——
> 分别由既有 P62 指针纪律与路径门禁抓到。
> **这说明 D2-4 的断言范围（接入契约）之外的既有门禁仍在正常发挥作用**，
> 二者互补而非重叠。

## 6. 提交策略的取舍（记录）

原计划「tests / implementation 两个独立提交」与「不提交中间红状态」**存在张力**：
tests 单独提交必然是红的。

**处置**：D2-4 与 D2-5 **同一提交**，把红→绿证据链完整写入本节与提交信息。
这样既保留 Contract-first 的证据，又不留下红的提交历史。

> 这是对两条指示的诚实折中，而非忽略其中一条。

## 7. 推进

```text
D2-1 ✅   D2-2 ✅   D2-3 ✅
D2-4 ✅ 契约测试（红 18 -> 绿 24，含 2 处自身缺口修补）
D2-5 ✅ 接入实施（L1-L8 全消除）
D2-6 真实 develop 验证      ⬜
D2-7 Failure-Proof         ⬜
```

---

## Implementation Record

**Implemented（2026-09-30）** —— D2-4 契约测试 + D2-5 接入实施。

| 改动 | 文件 |
|---|---|
| 契约测试 T1–T7（24 例） | `cli/tests/test_develop_gate_integration.py`（新增） |
| Stage 6 接入 + L1–L8 旧语义消除 | `templates/runtime/runtime-develop.md` |
| 红→绿证据链 + 越界验证记录 | 本文档 |

**D2-4/D2-5 同一提交**（原计划两个提交与「不提交中间红状态」存在张力），
红→绿证据链完整写入本节与提交信息。

**未改**：任何 Gate 实现 · Interpreter · Runner · Registry 契约 · 任何 V1 冻结内容。

---

# D2-6：接入层真实链路验证（**PASS**）

**不重复验证 Runner 本身**（⑩/⑬ 已覆盖）。验证的是
**接入层语义是否漂移**：`Stage 6 → Request → Runner → Completion → develop 决策`。

全部走**真实进程**（子进程调用 `tools/gate-runner.py`）与**真实 git worktree**
（临时仓：有历史提交 + 在途未提交改动）。

## 四类场景实测

| 场景 | 构造 | 预期 | 实测 |
|---|---|---|---|
| ① 全部通过 | 干净代码 + `skip` | exit `0` / `pass` | ✅ |
| ② **真实 comment-lint 违规** | `// 获取用户`（确定可删） | exit `1` / `block`，该 gate `check/failed` + `facts.DELETE>=1` | ✅ |
| ③ Runner Execution Failure | `inputs` 缺失 -> **E3** | exit `2` / `error` / `execution-failed` + **无 `result`** | ✅ |
| ④ `not-applicable` 被保留 | `format-check --changed` 无改动文件 | `check/not-applicable`，且**未被改写**为任何其他状态 | ✅ |

## 六项检查

| # | 检查 | 结果 |
|---|---|---|
| 1 | Runner 只启动一次 | ✅ |
| 2 | Request 恰为四部分（`inputs` 键集 `{src}`、`options` 键集 `{skip}`、`not_participating == {}`） | ✅ |
| 3 | stdout 原样消费：恰好一行；gate Result 键集原样（`gate/stage/outcome/facts/diagnostics`），未重命名/裁剪 | ✅ |
| 4 | `exit 1` 只表现为 `decision=block`；顶层**无** `blocked_by` / `failed_gate` 等归因派生字段 | ✅ |
| 5 | `exit 2` 与 Gate Failure **不合并**（`decision` 分别为 `pass` 与 `error`） | ✅ |
| 6 | Runner Result **无** `passed_gates` / `failed_gates` / `gate_summary`；只含四要素 | ✅ |
| 7 | `comment-lint fix` 不在 Registry（不属门禁执行集合） | ✅ |

## D2-6 期间发现的两个事实

### N4 —— `comment-lint --diff` 看不见**未跟踪文件**里的注释（新发现，同类不同路径）

```text
场景A 未跟踪：  git status --porcelain -> ?? src/
               git diff -U0 HEAD 行数 -> 0        ← 未跟踪文件不在其中
               comment-lint --diff   -> passed DELETE=0     ← 注释逃过检查
场景B 已跟踪+已修改：git diff -U0 HEAD 行数 -> 8
               comment-lint --diff   -> failed DELETE=1
```

**与 N1 同类但代码路径不同**：N1 是 `git status --porcelain` 把未跟踪**目录**折叠
（已用 `-uall` 修）；N4 是 `comment-lint` 取新增行走 `git diff -U0 HEAD`，
而 **`git diff HEAD` 天然不含未跟踪文件**。

> **后果**：新建（尚未 `git add`）Java 文件里的注释逃过 `comment-lint`。
>
> **D2-6 未修** —— 按裁定不顺手重裁 Gate 的 changed-file 语义。
> 建议**独立 Gate fix**，与 N1 同流程（先按四类场景写测试，再改）。

### `options.skip` **不是**「别跑这个 gate」的通用开关

实测：`format-jdt-c2` 在**本机 JDT 就绪**时，`--skip` **根本不被读到** ——
检查实际执行并产出真实结果（本例 `warned`，因格式化差异）。

`--skip` 只在**环境不可用**时被消费（`:406-408` JDK 缺失 / `:432-434` 闭包缺失）。

> 这**印证 A2 的语义**：`skip` 是「环境不可用时的退路」，不是「跳过该 gate」。
> 若把 `options.skip` 当成通用跳过开关使用，会得到与预期相反的结果
> （gate 照跑，且**不**受 skip 保护）。
>
> **本发现已改变 D2-6 场景④ 的构造**：原打算用 jdt + `--skip` 复现
> `not-applicable`，但它**不可确定复现**（依赖本机 JDT 是否就绪）。
> 改用 `format-check --changed` 无改动文件 —— 可确定复现，且同样是
> gate 自报的 `check/not-applicable`。

## D2-6 期间修正的三处测试自身问题

| # | 问题 | 修正 |
|---|---|---|
| 1 | `_write_work` 直接新建**未跟踪**文件 -> comment-lint 看不到 -> 场景② 误判为 pass | 改为「先提交基线、再修改」= develop 真实形态 |
| 2 | 场景④ 用 jdt + `--skip` 复现 `not-applicable` | 不可确定复现（依赖本机 JDT）；改用 `format-check` 无改动 |
| 3 | 场景④ 遗留 `jdt` 变量引用（改名后 `NameError`） | 清理 |

> 三处都是**修测试而非改契约**。其中第 1、2 两处若不修正，会得出
> 「接入层语义漂移」的**错误结论** —— 与本项目此前多次「测试写错被误读为
> 真实问题」的模式相同。

## 推进

```text
D2-1 ✅  D2-2 ✅  D2-3 ✅  D2-4 ✅  D2-5 ✅  D2-6 ✅ PASS
D2-7 接入层 Failure-Proof                       ⬜
```

**下一步 D2-7 专门针对接入层破坏做变异**（不重复 ⑬ 的 OS 故障注入）：
Stage 6 双调用 Runner · Request 偷加 `check_commit` · `exit=1` 当 Gate Failure 文案 ·
`exit=2` 当普通 BLOCKED · 恢复手工执行某个 Gate · 恢复 `format-check-a` ·
恢复 `checkstyle-gate` 执行文案 · 引入 `gate_summary` ·
把 `comment-lint fix` 错误纳入 Runner execution。

---

# D2-7：接入层 Failure-Proof（**9/9 全部捕获**）

**不重复 ⑬ 的 OS 故障注入** —— ⑬ 测的是「真实进程/文件系统故障下 Runner 的
分类是否正确」；D2-7 测的是「**接入层被破坏时契约是否仍能被拦住**」。
二者**互补而非重复**。

## 九项接入层破坏变异

| # | 变异 | 捕获 |
|---|---|---|
| M1 | Stage 6 **双调用** Runner | ✅ 1 |
| M2 | Request 偷加 `check_commit` | ✅ 2 |
| M3 | `exit=1` 写成 Gate Failure 文案（`Gate Execution: FAILED`） | ✅ 2 |
| M4 | `exit=2` 写成普通 BLOCKED（`Gate Decision: BLOCKED`） | ✅ 1 |
| M5 | 恢复手工执行某个 Gate（`format-check.py … --changed`） | ✅ 1 |
| M6 | 恢复 `format-check-a` + 枚举式叙述 | ✅ 2 |
| M7 | 恢复 `checkstyle-gate` 执行文案（`{checkstyle_java} -jar …`） | ✅ 2 |
| M8 | 引入 `gate_summary: {passed, failed, warnings}` | ✅ 1 |
| M9 | **`comment-lint fix` 纳入 Gate Execution Contract** | ❌ 首轮**漏过** → 修补后 ✅ |

## M9 暴露的真实缺口（Failure-Proof 的价值）

首轮 M9 **未被捕获**。根因：`test_fix_not_described_as_gate_execution`
是**行作用域** —— 只检查含 `comment-lint.py fix` 的**单行**，而该说明**跨 5 行**：

```text
- **Remediation is separate from gate execution.** The Runner executes gates; it does not
  remediate. If the Runner Result shows a `comment-lint` finding to clean up, you may run
  `python3 ai-system/tools/comment-lint.py fix <worktree>/src --diff` (dry-run, prints a unified
  diff) and only then `--apply`, committing the cleanup separately. This is a **post-execution
  remediation action**, not part of the Gate Execution Contract, and its outcome must not be
  recorded as a gate result.                                    ← 变异只改了这一行
```

把末行的 `not part of the Gate Execution Contract` 改成 `part of …`，
**对单行断言完全不可见**。

**修补**：改为**段落作用域**（`_fix_paragraph()` 按 `- ` 起的项聚合），
并**要求显式的否定声明**存在：

```python
self.assertRegex(para, r"not part of the Gate Execution Contract", …)
```

**复测**：M9（纳入 execution）与 M9b（结果记为 gate result）**均被捕获**。

> 这是本项目「测试通过不等于测试有区分力」的**第五次**实例 ——
> 前四次：`format-check` 的 `passed` 路径 facts 无断言 · `format-jdt-c2` wrapper
> 路径无测试 · Runner 破坏7 多行 JSON 未隔离行数检查 · D2-4 的 `or "x"` 恒真用例。
> **共同模式：断言的作用域窄于被保护对象的实际作用域。**

## D2-7 期间修正的两处测试自身缺陷

| # | 问题 | 修正 |
|---|---|---|
| 1 | 正则写成 `\*\*Gate Execution Contract\*\*`，但模板实际是**无 `**` 包裹**的纯文本 | 改为匹配实际文本 |
| 2 | 首版断言只看单行 | 改段落作用域 + 显式否定声明 |

> 第 1 处是**我的测试写错**，不是契约问题 —— 若不修正会得出「M9 无法被拦截」
> 的错误结论。

## 取证注意（工具层）

本轮 zsh 环境下曾出现一次**命令超时**（变异循环末尾的还原验证）。
所有变异均在每步后用 `git status` / md5 校验还原，未留下残留
（`git status --porcelain` 最终仅显示测试文件改动，模板无改动）。

## 推进

```text
D2-1 ✅  D2-2 ✅  D2-3 ✅  D2-4 ✅  D2-5 ✅  D2-6 ✅ PASS  D2-7 ✅ 9/9
```

**D2 全部完成。** V1 Runtime Contract 全程未被触碰。

---

## Implementation Record（D2 全部完成）

**Implemented（2026-09-30）** —— D2-1 至 D2-7。

| 阶段 | 产出 |
|---|---|
| D2-1 | 只读审查 `runtime-develop` Gate 执行逻辑（6 问 + 4 项新事实 E1–E4） |
| D2-2 | 冻结 develop ↔ Runner Contract（Request / Result / Completion） |
| D2-3 | 冻结接入契约七点 + 「Completion 不得再设计 summary」 |
| D2-4 | 契约测试 24 例（红 18 → 绿 24） |
| D2-5 | Stage 6 接入 + L1–L8 旧语义消除 |
| D2-6 | 接入层真实链路验证（四场景 + 七检查）PASS |
| D2-7 | 接入层 Failure-Proof 9/9 |

**累计测试**：953（D2 前）→ **988**（+35）

**未改**：任何 Gate 实现 · Interpreter · Runner · Registry 契约 · V1 任何冻结内容。

### D2 期间的两次「测试写错被误读为真实问题」

| # | 现象 | 若不修正的错误结论 |
|---|---|---|
| 1 | D2-6 场景② 用未跟踪文件构造 → comment-lint 看不到 → 误判为 pass | 「接入层语义漂移」 |
| 2 | D2-6 场景④ 用 jdt + `--skip` 复现 `not-applicable` | 该场景**不可确定复现**（依赖本机 JDT） |

> 与 D2-4 的 `or "x"` 恒真用例、D2-7 的 M9 行作用域缺口同属一类：
> **验证方法本身的缺陷若不被识别，就会被当成被验证对象的缺陷。**
> 本轮共记录 5 次「测试通过不等于测试有区分力」的实例。

## 遗留（不在 D2 范围）

| 项 | 状态 |
|---|---|
| **N4** `comment-lint --diff` 看不见未跟踪文件的注释 | **未修** —— 建议独立 Gate fix，与 N1 同流程（先四类场景测试再改） |
| **N3a** `format-jdt-c2` 采集含已删除文件 | 冻结为 Gate debt |
| **N3b** 已暂存重命名产出非路径字符串 | 冻结为 Gate debt |
| **A2** `--skip` → `not-applicable` 语义风险 | P1 Debt（Gate 产品语义） |
| **D1** 冻结枚举无 SSOT | V2 Debt |
| **N2** Runner cwd 与 Gate repo context 未统一建模 | V2 context boundary debt |

---

# D2 收口（2026-09-30）

## 正式定性

```text
V1 Gate Runtime     : Stable
D2 Develop Integration: Complete
```

**不做 D2-8。** 继续在 Runtime / develop 接入层寻找理论边界，
会重新进入「为了完美而增加复杂度」的循环。D2 的证据链已完整：

```text
V1 Runtime Contract
    ↓  D2-2  Request / Result / Completion
D2-4 Contract Tests（红 18 → 绿 24）
    ↓  D2-5  实际接入（L1–L8 旧语义消除）
D2-6 真实 Worktree 验证（四场景 + 七检查）PASS
    ↓  D2-7  接入层 Failure-Proof 9/9
```

D2-7 的 **M1–M9 全捕获**说明现在真正防住的是**接入层回退**，
而不只是证明当前代码能工作。

## 问题归属转移

工作重心从 **Runtime 理论边界** 转到 **Gate 自身的债务治理**：

| 优先级 | 项目 | 处置 |
|---|---|---|
| **P0** | **N4** 未跟踪文件被 comment-lint 漏检 | 下一项独立修复 |
| **P1** | N3a / N3b 删除与 rename 语义 | 单独裁定后修 |
| **P1** | A2 `--skip` 语义 | 暂不改 Runtime，单独决定产品语义 |
| **P2** | N2 cwd / repo context | V2 |
| **P2** | D1 枚举 SSOT | V2 |

## 遗留债优先级（User 裁定，2026-09-30）
