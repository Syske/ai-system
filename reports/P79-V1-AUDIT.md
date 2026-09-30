# V1 Gate Runtime —— 契约一致性审计报告

**日期**：2026-09-30
**范围**：P79 附一至附十一，10 个提交（`8607da7` … `c42a664`）
**性质**：只读审计。**未修改任何代码。**

| Status | **Proposed** |
**产出**：A / B / C / D 四类结论，逐项待裁定（修 / 记录 / 关闭）。

---

## 0. 审计范围与方法

审 7 个方面：①四份冻结契约互检 ②Registry→Interpreter→Runner 端到端闭环
③Gate Failure / Runner Execution Failure 边界 ④Schema Freeze 后历史遗留
⑤exit 全链路 ⑥Failure-Proof 区分力 ⑦V1 范围与遗留债。

**每条结论均附实测证据**，不接受「读代码觉得应该没问题」。

---

## A. Contract Inconsistency（已存在的契约矛盾）

### A1 —— `optional: true` 与 `on_failed: block` 语义相悖

| Gate | `optional` | `on_failed` |
|---|---|---|
| `format-check` | `false` | `block` |
| `comment-lint` | `false` | `block` |
| **`format-jdt-c2`** | **`true`** | **`block`** |

**实测**（无 JDT 的机器，调用方未声明 `not_participating`）：

```text
exit=1  decision=block
  format-check     executed  check/passed
  comment-lint     executed  check/passed
  format-jdt-c2    executed  env/failed        ← 阻断了
```

**问题**：附四规则 10 规定 `optional` 的语义是「**该 Gate 是否必须参与本次执行**」。
但实现中 `optional` 的**唯一作用点**是 `gate-runner.py:208` —— 判定「有无资格被声明为
`not_participating`」。它**完全不参与阻断判定**。

因此 `optional: true` 在实际行为上**不表达「非必须参与」**，只表达「可以被调用方声明为不参与」。
调用方若不声明，`format-jdt-c2` 在任何无 JDT 的机器上都会**阻断 develop**。

> **矛盾所在**：Registry 声明 `optional: true` 表达「这个 gate 非必须」，而冻结的聚合规则让它照样阻断。
> Registry 没有表达「JDT 不可用时不应阻断」这个意图的任何字段。

### A2 —— `not-applicable` 混淆两种来源，且均不阻断

`not-applicable` 有**两个语义完全不同的来源**：

| 来源 | 出处 | 含义 |
|---|---|---|
| 本次真的没有可检对象 | `format-check.py:583`（无改动 `.java`）· `format-jdt-gate.py:253`（存量基线全豁免）· `:444` | **正常**，「无需判断」 |
| **因环境不可用而被跳过** | `format-jdt-gate.py:466`（`--skip`） | **异常**，「检查未真正进行」 |

**实测三态**：

```text
A. options.skip=true      -> exit=0  executed          check/not-applicable   ← 环境真不可用
B. not_participating      -> exit=0  not-participating  {reason: JDT 未就绪}
C. 两者都不用             -> exit=1  executed          env/failed
```

**问题**：附四规则 4 规定 `not-applicable` → 「继续 + 记录（**未作判断，不等于通过**）」，
**不参与 `on_failed`**。于是 A 与 B **都不阻断**，但 A 把一个**真实的环境故障**呈现为
`not-applicable` —— 在聚合层看起来与「本次无改动文件」完全一样。

`diagnostics.skipped` 能区分二者，但**聚合决策层不读 `diagnostics`**（这是正确的职责边界），
因此在 `decision` 与 exit 上二者不可区分。

> **这构成一条事实上的绕过通道**：把 `options.skip=true` 传给一个环境不可用的 gate，
> 即可让 `env/failed` 变成非阻断的 `not-applicable`。
> 附四规则 10 明确禁止 `optional` 成为绕过 `failed` 的后门，但**没有覆盖 `--skip` 这条路径**。

---

## B. Implementation Drift（实现已偏离冻结契约）

### B1 —— `runtime-develop.md` 与 Registry 对 `--check-commit` 的要求相反

| 来源 | 表述 |
|---|---|
| `templates/runtime/runtime-develop.md:201` | 「`--check-commit` is **REQUIRED**（last-commit subject check）」 |
| `config/main-chain-capabilities.yaml:69` | `… --changed --json [--check-commit]` —— **可选片段** |

同时该模板 `:198` 的命令写作 `--changed --json --check-commit`（**无条件携带**），
而 Registry 用 `[--check-commit]` 交由 `options.check_commit` 决定。

**问题**：附七 §3 已裁定「可选片段只由 `request.options` 显式控制」，但运行时模板
仍按「REQUIRED + 无条件携带」描述。**这是 ⑧b 契约对齐时的遗漏** —— 当时只对齐了
`--report-only` 与 `--json`，未核对可选片段语义。

> 该模板整体仍是「Agent 手工逐个执行 gate」的命令式描述，**完全未提及 Runner**
> （`gate-runner` 提及次数 = 0）。这与 V1 已建成 Runner 的事实脱节。

---

## C. Test Blind Spot（当前测试无法证明的关键行为）

### C1 —— 空串用例被 `or` 短路，实际从未执行

`cli/tests/test_gate_template.py::test_does_not_inspect_path_existence`：

```python
for val in ("", " ", "not-a-path", "~/x", "/dev/null"):
    argv = gt.evaluate("g.py {src}", {"src": val or "x"})
    self.assertEqual(argv[1], val or "x")
```

`val or "x"` 在 `val == ""` 时返回 `"x"` —— **空串被静默替换**，该用例从未真正测过空值。

**实测**：

```text
输入=''           -> 实际传入 src='x'      ← 断言与被测对象同时被替换，恒真
输入=' '          -> 实际传入 src=' '
```

**影响**：该测试声称证明「解释器不校验值合法性」，但对**空值**这一最需要验证的输入
实际是空转 —— 且因为断言侧做了**同样的替换**，测试**永远通过**，无法暴露问题。

> 讽刺之处：这正是本项目已三次记录的「**测试通过不等于测试有区分力**」的第四次实例
> （前三次：`format-check` 的 `passed` 路径 facts 无断言 · `format-jdt-c2` wrapper 路径无测试 ·
> Runner 破坏7 的多行 JSON 未隔离行数检查）。

### C2 —— Runner 无 CLI 入口，单行 JSON 契约只在进程内被验证

`tools/gate-runner.py` 中 `main` / `__main__` / `argparse` 出现次数 = **0**。
Runner 目前**只能被 `import` 调用**。

**影响**：

| 契约 | 验证方式 | 缺口 |
|---|---|---|
| Runner Result 为**单行 JSON** | 测试直接调 `render()` | 未验证「作为工具被调用时 stdout 恰好一行」 |
| **exit 0/1/2** | 测试取 `run()` 的返回值 | 未验证进程级 exit code |
| 「不提供 `--json` 开关」 | 无测试 | 无法证明 —— 因为根本没有 CLI |

> **因此附八 4.2 的 exit 语义目前只在库层成立，尚未在进程层成立。**
> 这是 ⑬ 验收清单中「exit 0/1/2 正确」一项**未完全闭合**的部分。

---

## D. Explicit Debt（已知、有意留到 V2）

| # | 事项 | 说明 |
|---|---|---|
| **D1** | 冻结枚举无单一来源 | `RESULT_KEYS` / `STAGES` / `OUTCOMES` 仅硬编码于 `gate-runner.py:61-63`；三个 gate 各自独立产出 `stage`/`outcome` 字符串，**无共享模块**。新增枚举值需改 4 处，且无任何机制强制一致。（现有对齐测试只校验 Registry，不校验 gate 产出是否落在 Runner 枚举内） |
| **D2** | Runner 未接入任何工作流 | `runtime-develop.md` 仍指导 Agent 手工执行 gate。Runner V1 已建成但无消费者。 |
| **D3** | `format-jdt-gate.py` 缺 `exit code:` 文档行 | 另两个 gate 的模块 docstring 有 `exit code: 0=PASS 1=WARN 2=FAIL` 说明，jdt gate 没有。 |
| **D4** | P69 报告仍提及 `--report-only` | **有意保留** —— 历史决策记录，取代关系记于附六。 |
| **D5** | `--check-commit` 的 `[--check-commit]` 可选化缺乏理由 | 附七冻结了「可选片段由 options 控制」，但从未裁定 `format-check` 是否真的应该允许不带 `--check-commit`。B1 的模板与 Registry 矛盾可能正源于此。 |

---

## 逐项裁定表（待填）

| # | 类别 | 摘要 | 裁定 |
|---|---|---|---|
| A1 | Contract | `optional: true` 却不阻止 `format-jdt-c2` 阻断 | |
| A2 | Contract | `not-applicable` 混淆「无对象」与「被跳过」，且均不阻断 | |
| B1 | Drift | 模板称 `--check-commit` REQUIRED，Registry 为可选片段；模板未提 Runner | |
| C1 | Test | 空串用例被 `or "x"` 短路，恒真 | |
| C2 | Test | Runner 无 CLI 入口，exit/单行 JSON 仅库层成立 | |
| D1–D5 | Debt | 枚举 SSOT · Runner 无消费者 · 文档不一致 · 历史记录 · 可选化理由 |

---

## Review Log

| 角色 | 结论 | 日期 |
|---|---|---|
| User (AI Maintainer operator) | **proposed** —— 审计结论待逐项裁定（修 / 记录 / 关闭）；裁定前不修改任何代码 | 2026-09-30 |

---

## 审计未发现问题的方面（负向结论同样记录）

| 方面 | 结论 |
|---|---|
| 三个 gate 实际产出的 `(stage, outcome)` 组合 | **全部落在 Runner 枚举内**（`check/{passed,warned,not-applicable}` · `env/{passed,failed}` · `input/failed` · `unclassified/failed`） |
| Runner / Interpreter 是否含 Gate 业务事实 | **无**。全文检索无 `differ` / `DELETE` / `REVIEW` / `FAIL` 等 Gate 专有概念 |
| exit 全链路语义偷换 | **未发现**。Gate exit（0/1/2/3）→ Result `outcome` → `execution_status` → `on_failed` → `decision` → Runner exit（0/1/2）逐节点语义一致，无层间推断 |
| E1–E6 与三态边界 | **一致**。`execution-failed` 全程不带 `result`；`not-participating` 仅 `optional` gate 可声明；`unclassified` → E6 |
| `--skip` 是否属 `check` 阶段 | 一致 —— 是 gate 主动声明「本次不判」，非 Runner 决定 |
