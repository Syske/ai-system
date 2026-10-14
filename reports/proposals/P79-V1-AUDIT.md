# V1 Gate Runtime —— 契约一致性审计报告

**日期**：2026-09-30
**范围**：P79 附一至附十一，10 个提交（`8607da7` … `c42a664`）
**性质**：只读审计。**未修改任何代码。**

| Status | **Implemented** |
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

## 逐项裁定结果（2026-09-30 已裁定）

| # | 类别 | 摘要 | 裁定 | 落实 |
|---|---|---|---|---|
| **A1** | Contract | `optional: true` 却不阻止阻断 | **CLOSED —— 不是契约矛盾** | 无需改动，见下 |
| **A2** | Contract | `not-applicable` 混淆两源 | **RECORD / P1 Debt** | 记录，不改 Result Contract |
| **B1** | Drift | `--check-commit` 语义冲突 | **FIXED** | Registry 定为无条件携带 |
| **C1** | Test | 空串用例恒真 | **FIXED** | 补真实空串测试 + 纪律条款 |
| **C2** | Test | Runner 无 CLI 入口 | **FIXED** | 补极薄 CLI + 8 例进程级契约 |
| **D1** | Debt | 冻结枚举无 SSOT | **V2 Debt**（P2） | 补轻量交叉校验，不抽模块 |
| **D2** | Debt | Runner 未接入 develop | **V1 integration debt**（P1） | 记录，不接入 |
| **D3** | Debt | jdt gate 缺 exit 文档 | **FIXED**（P2） | 补 usage 段 |
| **D4** | Debt | P69 提及 `--report-only` | **CLOSED** | 历史记录不改 |
| **D5** | Debt | `[--check-commit]` 可选化无理由 | **并入 B1** | 随 B1 关闭 |

### A1 关闭的依据（审计误判）

冻结契约已规定 **`optional != continue`**、`optional` 是**参与资格**而非失败语义。
故 `optional: true` + `on_failed: block` **在契约层完全成立**：

```text
optional = 可以不参与
on_failed = 如果参与并失败，失败是否阻断
```

两条路径互不矛盾：`not-participating` → 无 Gate Result → 不产生 `failed`；
`executed` → `env/failed` → `on_failed=block` → exit 1。

> **不应为「optional Gate 不阻断」而修改 Runner。** 真正的问题是调用方是否应显式声明
> `not_participating` —— 当前设计正好支持该能力。

### B1 裁定：`--check-commit` 为无条件要求

Registry 被指定为**执行事实源**。commit subject 校验是 develop 的真实要求
（`commit-content.md §Task-branch rule`），故：

```yaml
cmd: "… format-check.py {src} --changed --json --check-commit"   # 删除 [..] 可选片段
```

`runtime-develop` 的无条件写法因此**与 Registry 一致**，无需改动。
Interpreter 的 `--check-commit` 词汇**保留**（附七已冻结），仅本 cmd 不再以可选片段使用。

### A2 记录为 P1 Debt（不改契约）

`--skip` 属 **Gate 的产品语义**，不是 Runner 问题。明确记录：

```text
--skip 是显式调用方行为
Gate 可将本次执行报告为 not-applicable
Runner 不重新解释 diagnostics
V1 不把 --skip 转换为 failed
```

> 若为防此问题而让 Runner 读取 `diagnostics.skipped`，反而会破坏刚建立的职责边界。

### C1 附带的纪律条款

> **测试输入不得经过与被测逻辑相同的归一化 / 兜底逻辑。**

修复中暴露了一个**此前未被记录的真实行为**：空串被判为「未提供值」→ `MissingInputError`(E3)，
而非替换为占位、也非当作合法空值传入。依据 T3（必填缺失即失败）—— 该行为正确，
现已由测试显式钉死（并验证有区分力：移除空串判定 / 兜底为 `"x"` 均被捕获）。

## 裁定后的分层状态

```text
V1 BLOCKERS（已全部修复）
  C2 Runner 进程级契约     -> 已补 CLI + 8 例进程级测试
  B1 --check-commit 冲突   -> Registry 定为无条件
  C1 Failure-Proof 缺口    -> 已补真实空串测试

V1 REVIEW / DECISION
  A2 --skip -> not-applicable 语义风险（P1 Debt，Gate 产品语义）

V1 DEBT
  D2 Runner 尚未接入 develop（integration debt）
  D1 冻结枚举无 SSOT（V2 Debt，已补交叉校验降低风险）

V1 MINOR（已修复）
  D3 jdt gate exit 文档缺失

CLOSED
  A1 optional + block（审计误判，非契约矛盾）
  D4 历史 P69 --report-only
  D5 -> 并入 B1
```

> **当前定义**：**Gate Runtime V1 Contract Stable** —— Execution Core 完成
> （Registry → Interpreter → Runner → Gate 闭环 + 进程级契约 + 真实故障注入）。
> **不包含** develop 接入（D2）。

---

## Review Log

| 角色 | 结论 | 日期 |
|---|---|---|
| User (AI Maintainer operator) | **approved** —— A1 关闭（非契约矛盾）· A2 记录为 P1 Debt · B1/C1/C2/D3 修复 · D1 V2 Debt · D2 integration debt · D4 关闭 · D5 并入 B1 | 2026-09-30 |

---

## 审计未发现问题的方面（负向结论同样记录）

| 方面 | 结论 |
|---|---|
| 三个 gate 实际产出的 `(stage, outcome)` 组合 | **全部落在 Runner 枚举内**（`check/{passed,warned,not-applicable}` · `env/{passed,failed}` · `input/failed` · `unclassified/failed`） |
| Runner / Interpreter 是否含 Gate 业务事实 | **无**。全文检索无 `differ` / `DELETE` / `REVIEW` / `FAIL` 等 Gate 专有概念 |
| exit 全链路语义偷换 | **未发现**。Gate exit（0/1/2/3）→ Result `outcome` → `execution_status` → `on_failed` → `decision` → Runner exit（0/1/2）逐节点语义一致，无层间推断 |
| E1–E6 与三态边界 | **一致**。`execution-failed` 全程不带 `result`；`not-participating` 仅 `optional` gate 可声明；`unclassified` → E6 |
| `--skip` 是否属 `check` 阶段 | 一致 —— 是 gate 主动声明「本次不判」，非 Runner 决定 |

---

## Implementation Record

**Implemented（2026-09-30）** —— 裁定后第一批实施：B1 · C1 · C2 · D3，
外加 D1 的轻量交叉校验。A1 / A2 / D2 / D4 按裁定记录或关闭。

| 改动 | 文件 |
|---|---|
| B1：`--check-commit` 改为无条件 + 裁定依据注释 | `config/main-chain-capabilities.yaml` |
| C1：真实空串测试 + 缺失/空值分离断言 + 纪律注释 | `cli/tests/test_gate_template.py` |
| C2：极薄 CLI（单请求文件参数）+ 显式拒绝未识别参数 | `tools/gate-runner.py` |
| C2：8 例进程级契约（exit 0/1/2 · 单行 JSON · `--json` 非受支持 · help 走 stderr） | `cli/tests/test_gate_runner_cli.py`（新增） |
| D3：补 usage 段与 `exit code:` 文档行 | `tools/format-jdt-gate.py` |
| D1：三个真 gate 产出 ⊆ Runner 冻结枚举的交叉校验 | `cli/tests/test_gate_registry_alignment.py` |

**Runner CLI 设计取舍**：请求以**单个 JSON 文件**传入，不做复杂 argparse ——
避免 CLI 参数模型演变成第二套契约；并**显式拒绝**多余参数（`--json` 传了会报错而非静默忽略），
理由与 Interpreter 的 T2 同理。

**实施中发现的行为（非缺陷，已钉死）**：空串被判为「未提供值」→ E3。
C1 的修复过程暴露了这一点 —— 原测试之所以「通过」正是因为 `or "x"` 把它替换掉了。

---

## 追加审计项（裁定后实施过程中发现）

### N1 —— `format-check --changed` 看不见未跟踪目录内的文件（既有缺陷）

**发现途径**：B1 把 `--check-commit` 改为无条件后，b3 用例需在 git 仓库中重跑，
从而暴露出与 B1 无关的既有缺陷。

**根因**（实测）：

```text
$ git status --porcelain          # src/ 为未跟踪目录
?? src/
```

`git status --porcelain` **默认把未跟踪目录折叠为单条目录条目**。`format-check.py:514-518`
的解析取 `ln[3:]` 得到 `src/`，其 `suffix` 不是 `.java` → 被过滤掉：

```python
path = ln[3:].strip().strip('"')
p = (top / path).resolve()
if p.suffix == ".java" and p.exists() and base in p.parents:
    res.append(p)
```

**后果**：全新文件（尚未 `git add`）在 `--changed` 口径下**完全不被检查** ——
即 develop 阶段最需要检查的新增文件反而逃过门禁。

**与 B1 的关系**：**无关**。B1 只是让 b3 得以在 git 仓中运行，从而暴露了它。

**处置**：**未修** —— 属 Gate 实现缺陷，不在本批（B1/C1/C2/D3）范围。
b3 已改用「已跟踪且已修改」的文件以避开该无关缺陷，保持其原有意图。

**待裁定**：修（`git status --porcelain -uall`）或记录为 Gate 实现债。

### N1 裁定与实施（已修，独立 Gate fix）

**裁定**：修，独立 Gate bugfix，**不重新打开 Runtime 契约**。

**实测复现**（全新未跟踪目录，develop 新建模块的典型形态）：

```text
git status --porcelain        -> ?? newmod/            目录条目
git status --porcelain -uall  -> ?? newmod/C.java      逐文件条目
format-check --changed        -> changed:0 / not-applicable   ← 含违规的 C.java 完全逃过
format-jdt-c2 采集            -> []                             ← 同样逃过
```

**修复**：两个 gate 的 `_changed_java_files` 采集均加 `-uall`。
**未改**：Result Contract / Registry / Interpreter / Runner / Gate API / exit 语义。
具体 Git 命令属 Gate 自身实现，**未写入 Runtime 契约**。

**测试**：13 例（`format-check` 7 + `format-jdt-c2` 6），覆盖你要求的四类场景
（未跟踪单个 `.java` · 未跟踪目录中的 `.java` · 已跟踪修改的 `.java` ·
删除/重命名按现有语义验证）+ 非 git 返回 `None` + 端到端检出。

**区分力已验证**：两个 gate 各自撤回 `-uall` → 各 FAILED (2)；还原 → OK。

### N3 —— 采集层的另外两处缺陷（**本次未修**，超出 N1 范围）

排查 N1 时顺带确认，**与 N1 是不同缺陷**，按「不顺手扩范围」原则记录：

| # | 缺陷 | 实测 | 影响 |
|---|---|---|---|
| **N3a** | `format-jdt-c2` **不检查 `p.exists()`** | 未暂存重命名时采集到已删除的 `A.java` | 已删除路径写入 `--files-list`，wrapper 可能失败并报 `env/failed` → **假阻断** |
| **N3b** | **已暂存重命名**产出非路径字符串 | porcelain 为 `R  A.java -> C.java`；`format-check` 因 suffix 非 `.java` 丢弃，`format-jdt-c2` 原样返回 `"A.java -> C.java"` | 同样会污染 `--files-list` |

> `format-check.py:519` **有** `p.exists()` 过滤，`format-jdt-gate.py` 没有 —— 两者不一致。
>
> **N1 的验证纪律在本次直接产生价值**：正是「按你要求的四类场景写测试」这一条，
> 才使 N3a / N3b 浮出水面。二者均以**现有语义**写入测试并注明「未修」，
> 而非被顺手改掉 —— 否则会再一次在 Gate 实现里做无裁定的语义变更。

### N3a / N3b 冻结为 Gate Debt（不进 D2）

**裁定（2026-09-30）**：**冻结为 Gate debt backlog，不修。**

理由：修它们会需要重新裁定 Gate 的 `--changed` 采集语义（删除的文件算不算
「本次改动」？重命名后按新路径还是旧路径？），那是**独立的语义决定**，
与 D2「建立消费者」无关。若在 D2 中顺手修，会把一次 Runtime 接入变成
Gate 行为重新裁定。

**当前状态即为最佳状态**：已被真实测试发现 · 复现条件明确 ·
有 `format-check` 的正确实现可作参照 · 未污染 Runtime 契约。

| 项 | 内容 |
|---|---|
| 位置 | Gate debt backlog（`format-jdt-c2` 采集层） |
| 复现 | 未暂存重命名（`mv A.java B.java`）→ 采集到已删除的 `A.java`；`git mv A.java C.java` → 返回 `"A.java -> C.java"` |
| 参照实现 | `format-check.py:519`（含 `p.exists()` 过滤） |
| 现有测试 | `TestJdtChangedFileCollection.test_4_deleted_java_is_collected_n3a_not_fixed` · `test_5_staged_rename_yields_garbage_rel_n3b_not_fixed` |
| 重新评估时机 | 需先裁定「`--changed` 是否应包含已删除文件 / 重命名如何归属」 |

### N2 —— Runner 的 `cwd` 与 gate 自身的 git 语境（V2 Debt，非 Bug）

审计过程中确认：Runner 固定 `cwd = 工作区根`（为解析 Registry 的
`ai-system/tools/...` 路径），而 `format-check._changed_java_files` 用
`git -C <src_dir>` **自行定位仓库**，因此**当前未产生实际冲突**。

但两者是**不同需求**：脚本路径需相对工作区根，git 语境需相对目标仓。
V1 恰好因 gate 使用 `-C` 而未冲突；若将来某个 gate 依赖 cwd 定位仓库，
就会静默查到**错误的仓库**。

**裁定：V2 Debt，记录即可**（措辞刻意精确，避免后续 AI 误判为 Bug）：

> **Runner cwd 与 Gate target-repository context 尚未统一建模。**
> V1 规定 Runner cwd 为 workspace root，用于解析 Registry command；
> **Gate 是否操作目标仓库由 Gate 自身负责**。当前 Gate 使用显式 repo context
> （`git -C <target>`），**无实际冲突**。
> V2 如出现依赖工作目录的 Gate，再定义显式 `repo_cwd` / execution context contract。

**处置**：**不改**。现在改 Runner cwd / Registry cmd 路径规则 / Interpreter / Gate API
都会扩大 V1 变更面且无当前收益。

---

## N1 Implementation Record（独立 Gate fix，2026-09-30）

**Implemented** —— 审计 N1 的修复。**独立提交，不重新打开 Runtime 契约。**

| 改动 | 文件 |
|---|---|
| 采集加 `-uall`（含缺陷成因注释，防止日后被「清理」掉） | `tools/format-check.py:501-508` |
| 采集加 `-uall`（同上） | `tools/format-jdt-gate.py:145-148` |
| 采集语义测试 7 例 | `cli/tests/test_format_check.py::TestChangedFileCollection` |
| 采集语义测试 6 例 | `cli/tests/test_format_jdt_gate.py::TestJdtChangedFileCollection` |

**覆盖场景**（按裁定要求）：未跟踪单个 `.java` · 未跟踪目录中的 `.java` ·
已跟踪修改的 `.java` · 删除与重命名**按现有 `--changed` 语义**验证 ·
非 git 返回 `None` · 端到端检出未跟踪目录中的违规文件。

**区分力**：两个 gate 各自撤回 `-uall` → 各 FAILED (2)；还原 → OK。

**顺带确认但未修**（N3a / N3b，见上）—— 以现有语义写入测试并注明「未修」，
不做无裁定的语义变更。

**门禁**：953 OK（938 → 953，+15）· check.py PASS

---

## V1 状态定性（裁定后）

```text
Gate Runtime V1
────────────────────────────────

Contract
  Result Contract       STABLE
  Registry Contract     STABLE
  Interpreter Contract  STABLE
  Runner Contract       STABLE

Execution
  Registry -> Interpreter -> Runner -> Gate     STABLE
  E1-E6                                       STABLE
  execution_status                            STABLE
  exit 0/1/2                                  STABLE
  process-level CLI                           STABLE
  real OS failures                            VERIFIED

Tests
  Failure-Proof                               VERIFIED
  cross-gate enum check                       VERIFIED
  process-level checks                        VERIFIED

Known Debt
  A2  --skip semantics                        P1
  D1  enum SSOT                               V2
  D2  develop integration                     V1 integration debt
  N2  cwd / repo context                      V2 (context boundary debt)
  N3a jdt 采集含已删除文件                     未修
  N3b 已暂存重命名产出非路径字符串              未修
```

**下一步**：D2 develop 接入**设计**（新变更阶段，不修改已稳定的 V1 Runtime）。

---

# 全仓同类扫描（2026-09-30，只读）

**目的**：N1 修复时改了 2 个 gate，N4 才发现第 3 个 —— 说明同类缺陷是
**逐个发现**而非系统性排查。本次扫描回答：「还有没有第 4 处」。

**判断标准是调用点的语义，不是字符串匹配。**

## 全部 `git status --porcelain` 活代码调用点及分类

| 站点 | 语义 | 类别 | 判定 |
|---|---|---|---|
| `tools/format-check.py:509` | 逐文件发现改动 `.java` | **A** | ✅ 已 `-uall`（N1） |
| `tools/format-jdt-gate.py:147` | 逐文件发现改动 `.java` | **A** | ✅ 已 `-uall`（N1） |
| **`tools/comment-lint.py:472`** | 逐文件发现改动 `.java` | **A** | ❌ **N4，未修** |
| **`tools/checkstyle/checkstyle-gate.py:61`** | 逐文件发现改动 `.java` | **A** | ❌ **第四处，未修（本次新发现）** |
| `tools/format-jdt-gate.py:197` | `git status --porcelain -- <rel>` | 不受影响 | 显式 pathspec 时 git **不折叠**未跟踪目录（已实测） |
| `tools/checks/protected_paths.py:51` | 只取 `D`/`R` 状态码的路径 | **B** | **记录，不改** —— 与 untracked 无关；且 `D`/`R` 本就逐文件呈现 |
| `tools/format-baseline.py:90` | 只问「worktree 是否非干净」 | **C** | **不改** —— 布尔判断，无枚举、无后缀过滤；折叠不影响「是否有改动」 |
| `tools/extensions-init.py:244` | 只问「是否有未提交内容」 | **C** | **不改** —— 同上；折叠条目仍是非空输出 |
| `interactive-worktree.py:75` | `git worktree list --porcelain` | N/A | 不同 git 子命令 |
| `workspaces/archived/ai-cli/{src,dist}` | 已归档 | N/A | 非活代码 |

## 结论：**存在第四处**

`checkstyle-gate.py:61` 的 `changed_java_files` 与已修的两处**是同一个 contract**
（逐文件发现改动/新增 `.java`，按后缀过滤）。**实测确认缺陷**：

```text
仓库含未跟踪目录 sub/，内含 sub/A.java
git status --porcelain -> ?? sub/
checkstyle-gate.changed_java_files(...) -> []        ← A.java 逃过
```

**该站点此前已被外部盲检标记过（B2-03）** —— 但那是**另一个**解析缺陷
（`startswith('"')` 跳过含引号路径），**`-uall` 缺失未被识别**。

## 重要修正：N4 的根因与 N1 **相同**

先前在 D2-6 报告中把 N4 表述为「`git diff HEAD` 天然不含未跟踪文件」——
**该表述错误**，实测已推翻：

| 场景 | `git status` | `comment-lint --diff` |
|---|---|---|
| 未跟踪 `.java` 在**仓根** | `?? Root.java` | **failed DELETE=1**（检出） |
| 未跟踪 `.java` 在**未跟踪目录**内 | `?? sub/` | passed DELETE=0（漏检） |
| 已 staged 新文件 | `A  Staged.java` | **failed DELETE=1**（检出） |

**未跟踪文件本身是被检出的**（`git_added_lines` 对空 diff 返回 `None`，
`filter_added` 见 `None` 即整文件保留）。**只有嵌在未跟踪目录内的才漏** ——
即 N1 的目录折叠缺陷。

### 语义问题已被代码自身回答

`comment-lint` 有**四处独立**声明「未跟踪应视为新增」：

| 位置 | 声明 |
|---|---|
| `:446` | 改动文件 = `git status --porcelain`（**含未跟踪**） |
| `:469` | docstring「**含未跟踪**」 |
| `:498` | 未跟踪 → `None`（**整文件视为新增**） |
| `:536` | `added is None` → **保留** |

> 四处一致 → 目录折叠是 **bug**，不是语义选择。**不需要语义裁定。**
> 也意味着「三个 Gate 对同一 worktree 的 changed-file 语义不一致」**并不存在**
> —— 意图相同，只是两个已修、两个未修。

## 处置：四个站点合并为**一个** Gate-level fix

按裁定「若是同一个 contract，就一次性处理，避免再次逐个发现」：

| 动作 | 站点 |
|---|---|
| 已修（N1） | `format-check.py:509` · `format-jdt-gate.py:147` |
| **本次一起修** | **`comment-lint.py:472`（N4）** · **`checkstyle-gate.py:61`（第四处）** |

**四类场景测试**（A tracked+modified / B untracked+Java / C staged new /
D deleted·renamed 仅确认现状）**对两个 gate 各做一套**。

**不顺手修 N3a/N3b** —— 它们属 deleted/renamed 语义，与目录折叠虽同在采集层
但不是同一缺陷。本次只确认 **untracked file enumeration 全仓一致**。

**Mutation**：移除 untracked 采集 / 恢复无 `-uall` / 恢复只处理 staged /
恢复只处理 tracked —— 每个错误实现都必须被捕获。

---

# changed-file 枚举缺陷族 —— 一次性闭合（Implemented，2026-09-30）

全仓扫描确认 **4 个**按文件枚举 changed Java 的 Gate 属**同一个 contract**。
N1 修了 2 个，扫描发现另外 2 个未修 —— 本次**合并闭合**，避免再次逐个发现。

## 修复

| 站点 | 动作 |
|---|---|
| `tools/format-check.py:509` | 已由 N1 修（**本次未改**） |
| `tools/format-jdt-gate.py:147` | 已由 N1 修（**本次未改**） |
| **`tools/comment-lint.py:472`** | **本次加 `-uall`**（N4） |
| **`tools/checkstyle/checkstyle-gate.py:61`** | **本次加 `-uall`**（第四处） |

两处均附**缺陷成因注释**（含「与本模块另外两处声明矛盾，故折叠是缺陷而非语义」
的推理），防止日后被当作冗余参数「清理」掉。

## 四处现已统一

```text
format-check.py:509            "status", "--porcelain", "-uall"
format-jdt-gate.py:147         "status", "--porcelain", "-uall"
comment-lint.py:478            "status", "--porcelain", "-uall"
checkstyle-gate.py:65          "status", "--porcelain", "-uall"
```

## 测试：四类场景 × 两个 gate（各 7 例，共 14 例）

| 场景 | 内容 | comment-lint | checkstyle-gate |
|---|---|---|---|
| **A** | tracked + modified | ✅ | ✅ |
| **B** | **untracked + Java（在未跟踪目录内）** | ✅ 回归 | ✅ 回归 |
| **B2** | untracked + Java（在 target 根） | ✅ | ✅ |
| **C** | staged new | ✅ | ✅ |
| **D** | deleted —— **只验证现状** | ✅ 仍被枚举 | ✅ 仍被枚举 |
| **D2** | renamed —— **只验证现状** | ✅ 取新路径 | ✅ 取新路径 |
| — | 非 git | ✅ 返回 `[]` | ✅ 返回 `None` |

> **场景 D 明确只验证现状**，不改变 N3a/N3b 语义 —— 二者属 deleted/renamed
> 的 changed-file 语义，与目录折叠虽同在采集层但不是同一缺陷。

## Failure-Proof：5/5 变异全部被捕获

| # | 变异 | comment-lint | checkstyle-gate |
|---|---|---|---|
| 1 | 撤回 `-uall` | **FAILED (2)** | OK |
| 2 | 撤回 `-uall` | OK | **FAILED (2)** |
| 3 | 只处理已存在于索引的路径 | **FAILED (1)** | OK |
| 4 | 只处理非 untracked 条目 | OK | **FAILED (2)** |
| 5 | 只处理非 staged 条目 | OK | **FAILED (1)** |

> 每个 gate 的测试**只捕获自己的变异**，无交叉污染 —— 说明两套测试各自
> 真正锚定了本 gate 的采集行为，而非泛泛地跑过。
>
> 变异 3 / 5 是「错误实现」而非「移除修复」：它们模拟「只处理 tracked」
> 「只处理 staged」这两类**看似合理但漏掉未跟踪文件**的实现。

## 实施边界（严格遵守）

| 约束 | 遵守情况 |
|---|---|
| 不修 N3a / N3b | ✅ 仅记录现状语义 |
| 不修改 Result Contract | ✅ |
| 不修改 Registry / Interpreter / Runner | ✅ |
| 不修改 `--changed` 整体语义 | ✅ |
| 不重构 Git 采集逻辑 | ✅ 仅加一个参数 |
| 不处理 B2-03（引号路径解析） | ✅ 独立缺陷，未碰 |

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **1002 OK**（988 → 1002，+14） |
| `check.py` | PASS |
| `workflow-command-audit` | 0 / 0 / 0 |
| `path-audit` | 0 broken |
| `repo-lint` | 0 BLOCKER / 0 ERROR |

## 缺陷族结论

```text
N1（2026-09-30）  format-check + format-jdt-gate   2 处
N4（同日）        comment-lint                    1 处
全仓扫描发现       checkstyle-gate                 1 处
                  ------------------------------------------
统一缺陷族        4 处，现已一次性闭合
```

**教训**：N1 修复时只改了「当时已知」的两处，未做同类扫描，
导致 N4 与第四处各需一轮额外往返。**同类缺陷应先扫描再修** ——
这与本项目「Schema Freeze 触发 Capability Revalidation」是同一条原则的
另一种应用：冻结/修复一个契约时，必须回检**所有**同类调用点。

---

# N3a/N3b 只读语义审查（2026-09-30）

**未改代码、未写测试。** 目标：核对四个 Gate 对六类状态的**实际**行为，
给出统一矩阵，判断能否收敛到单一 Contract。

## 统一矩阵（每场景独立全新仓库，实测）

| 场景 | `git status -uall` | `format-check` | `format-jdt-c2` | `comment-lint` | `checkstyle-gate` |
|---|---|---|---|---|---|
| clean | — | `[]` | `[]` | `[]` | `[]` |
| modified | `M src/Mod.java` | `['Mod.java']` | `['Mod.java']` | `['Mod.java']` | `['Mod.java']` |
| untracked | `?? src/New.java` | `['New.java']` | `['New.java']` | `['New.java']` | `['New.java']` |
| staged-new | `A  src/New.java` | `['New.java']` | `['New.java']` | `['New.java']` | `['New.java']` |
| **deleted** | `D  src/Keep.java` | **`[]`** | **`['Keep.java']`** | **`['Keep.java']`** | **`['Keep.java']`** |
| **renamed** | `R  src/Base.java -> src/Renamed.java` | **`[]`** | `['Renamed.java']` | `['Renamed.java']` | `['Renamed.java']` |

> `-uall` 修复已确认生效：untracked / staged-new / modified **四 Gate 完全一致**。

## 关键结论：**没有任何一个 Gate 符合提议的 Contract**

提议的 Contract：

> `--changed` 的 Gate 输入集合 = **当前工作树中发生变更且当前存在的**、符合目标扩展名的文件

| Gate | deleted | renamed | 是否符合 |
|---|---|---|---|
| `format-check` | ✅ 排除 | ❌ **整条丢弃** | **不符合** |
| `format-jdt-c2` | ❌ 包含 | ✅ 新路径 | **不符合** |
| `comment-lint` | ❌ 包含 | ✅ 新路径 | **不符合** |
| `checkstyle-gate` | ❌ 包含 | ✅ 新路径 | **不符合** |

**分歧是 1 vs 3，且两个方向相反**：

- `format-check` 独有 `p.exists()`（`format-check.py:519`）→ 排除 deleted
- 但 `format-check` **完全没有 rename 处理** → `ln[3:]` 得到
  `"src/Base.java -> src/Renamed.java"`，后缀非 `.java` → **整条丢弃**
- 其余三个**没有** `exists()` 检查 → 把已删除路径送进下游

## 下游对「已删除路径」的实际处理（实测，非推测）

用户提出的三个问题，实测答案：

| Gate | 已删除路径的下游 fate | 后果 |
|---|---|---|
| `comment-lint` | `_read_source` 返回 `None` → `continue` | **静默跳过**，无害 |
| `format-check` | 根本不进入集合（`exists()`） | 无 |
| `format-jdt-c2` | 已删除路径写入 `--files-list` → 交给 Java wrapper | **未验证**（见下） |

## 审查中发现的**新缺陷**（比 N3a/N3b 更严重）

### N5 —— `format-jdt-c2 --changed` **违反单行 Result Contract**（潜伏）

```text
$ python3 tools/format-jdt-gate.py <src> --changed --batch --json --skip
{"gate":"format-jdt-c2","stage":"check","outcome":"warned","facts":{"differ":1},...}
{"gate":"format-jdt-c2","stage":"check","outcome":"warned","facts":{"new_diff_files":1,...}}
                                    ↑ 第二行
```

**根因**：`dry_run_incremental` 调用 `dry_run(...)`（其内部 `differ` 分支
**已 `emit_result`**），返回后 `dry_run_incremental` **又 `emit_result` 一次**
（`:225` 与 `:332`）→ **同一进程输出两行 Result**。

**违反的冻结契约**：附一要求 Result 为**单行**；附四 R3 规定
「多行 → E5」。经真实 Runner 验证：`--changed` 一旦启用，该 gate 会被判
**`result-invalid`（E5）**，`decision=error`，**exit 2**。

**为何至今未暴露**：Registry 的 `format-jdt-c2` cmd **不含 `--changed`**
（`--batch --json [--skip]`）→ 走单发路径。但：

- `format-jdt-gate.py --help` **宣传** `--changed`
- `runtime-develop.md` 的 reference-only 段**描述** `--changed` 增量语义
- `--changed` 正是 develop 想要的增量口径

> **这是一颗位于 D2 目标路径上的地雷**：一旦有人「优化」Registry 加上
> `--changed`（合理动机），develop 立刻变成 exit 2 / Gate Execution: FAILED。

**D2-6 为何没抓到**：D2-6 全部场景使用 `options.skip=true`（走 `not-applicable`
早退）或 Registry 默认 cmd（无 `--changed`），**两条都没触及增量路径**。

## 处置建议（待裁定）

| 项 | 建议 |
|---|---|
| **N3a/N3b** | 先裁定 Contract 本身。**四个 Gate 全部需要改动**（`format-check` 补 rename 处理；其余三个补 `exists()`）—— 不能像 N1/N4 那样边修边发现 |
| **N5** | **独立修复，优先级高于 N3a/N3b** —— 它是 Result Contract 违反，且位于 D2 目标路径上。修法方向：`dry_run` 在被 `dry_run_incremental` 调用时**不应自行 emit**（emit 责任归最外层） |
| **A2** | 暂缓（Gate 产品语义，不影响 Runtime Contract） |
| **B2-03** | 独立处理（引号路径解析，与本轮无关） |
| **N2 / D1** | V2 |

---

# N5 修复（Implemented，2026-09-30）

`format-jdt-c2 --changed` 曾**违反单行 Result Contract**，位于 D2 目标路径上。

## 不变量

```text
一个 Gate invocation → 一个合法 Result → stdout 恰好一行 JSON
```

## 修法：emit 责任归最外层调用者

`dry_run` 增加 `emit=True` 开关，并以局部辅助 `out(...)` 约束其内部 4 个出口
（`javac 失败` · `wrapper 失败` · `apply` 延后 · `differ` 判定）；
`dry_run_incremental` 调用时传 `emit=False`，由自己统一 emit。

```text
dry_run_incremental
    └─ dry_run(..., emit=False)      ← 只返回 code，不输出
    └─ emit_result(...)              ← 唯一出口
```

**未改**：Result Schema · Registry · Interpreter · Runner · `--changed` 语义 · N3a/N3b。

## 验证：七项要求全部满足

| # | 要求 | 结果 |
|---|---|---|
| 1 | `--changed` 正常路径 → 恰好 1 行 | ✅ |
| 2 | `--changed` 无改动 → 恰好 1 行 | ✅ |
| 3 | `--changed` 有差异 → 恰好 1 行 | ✅ |
| 4 | `--batch` 非增量路径 → 不受影响 | ✅ |
| 5 | **真实 Runner 走 `--changed`** → 不再 E5 | ✅（`executed` / `check/passed`，非 `execution-failed`） |
| 6 | 删除任一 emit → 测试失败 | ✅（4 处全部） |
| 7 | 增加第二个 emit → 测试失败 | ✅（2 处全部） |

> **要求 5 的实现方式**：在**内存副本**的 Registry 上给 `format-jdt-c2` 加
> `--changed`，**真 Registry 不动** —— 测试断言了「真 Registry 当前不含
> `--changed`」作为前提。这正是 **Capability Revalidation 原则**的应用：
> **先证明能力真实可用，再决定是否接入 Registry。**

## Failure-Proof：8/8 变异全部被捕获

| # | 变异 | 结果 |
|---|---|---|
| 6-a | 删除 `rc==0` 分支的 emit | FAILED (1) |
| 6-b | 删除阈值分支的 emit | FAILED (4) |
| 6-c | 撤销 `emit=False`（**恢复双发**） | FAILED (5) |
| 6-d | 删除 `not-applicable` 分支的 emit | FAILED (1) |
| 7-a | `dry_run` 内部再加一次 emit | FAILED (6) |
| 7-b | `env`（javac）出口绕过 `out` 开关 | FAILED (1) |
| 7-c | `env`（wrapper）出口绕过 `out` 开关 | FAILED (1) |

## 修复过程中补上的三处测试覆盖缺口

| # | 缺口 | 补法 |
|---|---|---|
| 1 | `rc == 0` 增量分支**无覆盖** —— 删掉它的 emit 测试仍全绿 | 构造「两版均合规但有真实 diff」的内容，走 `rc==0` 分支 |
| 2 | `not-applicable`（存量基线全豁免）分支**无覆盖** | 提交含 tab 行的存量债，再只改动另一处干净内容 |
| 3 | `env` 失败分支的 `out()` 开关**无覆盖** —— 首版「绕过 out 开关」变异测不出 | 直接单测 `dry_run`，并**置 `_JSON_MODE = True`** |

> 第 3 处的原因值得记录：`format-jdt-gate` 的 `emit_result` 受 `_JSON_MODE`
> 门控（附三引入），首版直接调 `dry_run` 未置该标志 → `emit=True` 也不输出 →
> 变异无法被观察。**测试必须先确认被测机制在测试条件下真的生效。**

## 另一处测试自身缺陷

`NOISY` 样本原为「多余空行」，但实测 `differ=0`（不触发 JDT 重排），
使「要求 3」退化为与「要求 1」同路径。已换成确实触发重排的内容
（单行 `if`），并新增 `BASELINE_1/2` 样本。

> 与 D2-6 的两次同类问题一致：**验证样本若不真正触发目标路径，
> 测试通过但没有区分力。**

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **1013 OK**（1002 → 1013，+11） |
| N5 套件 | 11 OK |
| `check.py` | PASS |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |

## 后续顺序（按裁定）

```text
N5 修复                    ✅ 本节
Failure-Proof              ✅ 8/8
真实 Runner --changed 验证  ✅ 要求 5
        ↓
重新裁定 N3a/N3b           ⬜
        ↓
再决定是否把 --changed 接入 Registry  ⬜
```

> **不立即把 `--changed` 加入 Registry。** 先确认「Gate 宣称支持的每条执行
> 模式，都能独立通过 Result Contract + Runner」—— 与 Capability Revalidation
> 原则一致：**先证明能力真实存在，再把能力接入 Registry。**

---

# N5 关闭 + Capability Matrix 建立（2026-09-30）

## N5 正式关闭

修复已完成并通过 Failure-Proof 8/8（见上节）。**但关闭时保留一条流程记录**：

> **Gate 宣称支持的执行模式 ≠ Runner 当前实际使用的执行模式。**

N5 若未被 N3a/N3b 审查顺带发现，一旦有人「优化」Registry 加上 `--changed`，
**develop 会直接变成 exit 2 / Gate Execution: FAILED**。

## 冻结规则：Capability Revalidation（Registry 侧）

> **Registry 新增一个 command option 前，必须先对该 Gate 的该执行模式单独完成
> Result Contract + Runner 验证。**

```text
Gate mode
   ↓
独立验证（Result Contract 单独成立）
   ↓
Runner 验证（不触发 E1–E6）
   ↓
真实执行
   ↓
Failure-Proof
   ↓
能力可接入 Registry
```

**不接受的捷径**：

```text
--help 里有 --changed
   ↓
Registry 加参数
   ↓
完成            ← N5 就在这里
```

> **Registry 只声明已经证明可执行的能力，而不是 Gate 理论上拥有的所有能力。**

## Capability Matrix（每格均为实测，非推断）

| Gate | Mode | Registry | Contract | Runner | 真实执行 |
|---|---|---|---|---|---|
| `format-check` | default | ✅ | ✅ | ✅ | ✅ |
| `format-check` | `--check-commit` | ✅（B1 无条件） | ✅ | ✅ | ✅ |
| `format-check` | `--changed` | ❌ 未声明 | ✅ | ✅ **实测** | ✅ |
| `comment-lint` | default（全量） | ❌ 未声明 | ✅ | ✅ **实测** | ✅ |
| `comment-lint` | `--diff` | ✅ | ✅ | ✅ | ✅ |
| `format-jdt-c2` | default | ✅ | ✅ | ✅ | ✅ |
| `format-jdt-c2` | `--changed` | ❌ **暂不接入** | ✅（N5 已修） | ✅ **实测** | ✅ |
| `format-jdt-c2` | `--apply` | ⏸ V1 排除 | `unclassified`+deferred | — | — |
| `checkstyle-gate` | default | ⏸ disabled | — | — | — |
| `checkstyle-gate` | `--changed` | ⏸ disabled | — | — | — |

**七格「已接入或可接入」的能力全部实测通过**（Runner exit 0、`executed`、
合法 `stage`/`outcome`）。本轮**新实测**了三个此前未验证的格子：
`format-check --changed` · `comment-lint default` · `format-jdt-c2 --changed`（N5 要求 5）。

## 从「找缺陷」转向「覆盖枚举」

连续发现的缺陷已说明：**当前最大风险从「实现错误」转向「覆盖面错误」**。

```text
N1   -uall 遗漏（2 处）
N4   同族第二处
     同族第三处（扫描发现）
N5   隐藏的双 Result emit
+ 多次测试自身区分力不足
+ 模板与 Registry 漂移（E1 / E5）
+ Runner 进程级契约遗漏（C2）
```

因此工作方式从「找一个 → 修一个 → 再扫描」转为
**「契约/能力矩阵 → 全量枚举 → 每格有验证状态」**。

**本矩阵的规则化形态**：Registry 每增加一个参数，本质上就是矩阵增加一个
**已验证能力单元**；反之，矩阵中出现「Gate 支持但未验证」的格子，就是
**潜在的 N5**。

## 下一步：N3a/N3b 的最小语义裁定

**不做实现修复。** 先把 `--changed` 的 deleted / renamed 语义冻结为矩阵：

| 状态 | 是否纳入 `--changed` | 处理方式 |
|---|---|---|
| tracked + modified | ✅（现状一致） | 检查当前内容 |
| untracked | ✅（`-uall` 后一致） | 整文件视为新增 |
| staged new | ✅（现状一致） | 检查当前内容 |
| **deleted** | **待裁定** | **待裁定** |
| **renamed** | **待裁定** | **待裁定** |

**rename 需先决定它在 Gate 语义上代表什么** —— 不应把 Git porcelain 的
`old -> new` 字符串当文件路径继续向下传（`format-jdt-c2` 当前在某些
路径下正是这样，见 N3b）。

**裁定后再一次性统一四个 Gate**，然后 Failure-Proof → 重验 `--changed`
全链路 → Capability Revalidation → 再决定是否接入 Registry。

## 继续隔离（不因 N3 扩大 Runtime 范围）

| 项 | 状态 |
|---|---|
| A2 `--skip` 语义 | 隔离 |
| B2-03 引号路径解析 | 隔离 |
| N2 cwd / repo context | V2 |
| D1 枚举 SSOT | V2 |

---

# N3a / N3b 裁定与四 Gate 统一实现（Implemented，2026-09-30）

## 冻结的 Contract

> **`--changed` 检查当前工作区中发生变更且当前存在的源码文件；
> modified、untracked、staged-new 和 renamed 的新路径纳入检查，
> deleted 及 renamed 的旧路径不纳入检查。**

| Git 状态 | `--changed` 文件集合 |
|---|---|
| modified | 当前路径 |
| untracked | 当前路径 |
| staged new | 当前路径 |
| **deleted** | **排除** |
| **renamed** | **新路径** |

**关键性质**：输入集合是「**当前存在的文件路径集合**」，而不是 Git diff
**操作集合** —— 不把 `M/A/D/R` 状态暴露给 Gate。

**不采用 rename = delete + add**：那会让 Gate 拿到不存在的旧路径、同一份
当前代码可能被检查两次，且要求 Gate 理解 rename 的历史语义。

## 实施前后的矩阵

| 场景 | 实施前（1 vs 3，两个方向相反） | 实施后 |
|---|---|---|
| modified / untracked / staged-new | 四 Gate 一致 | 一致 |
| **deleted** | `[]` / `[Keep]` / `[Keep]` / `[Keep]` | **四者全 `[]`** |
| **renamed** | `[]` / `[Renamed]` / `[Renamed]` / `[Renamed]` | **四者全 `[Renamed]`** |

## 改动（4 个文件，逐 Gate 最小改动）

| Gate | 改动 |
|---|---|
| `format-check.py` | **补 rename 取新路径**（deleted 已由 `p.exists()` 排除） |
| `format-jdt-gate.py` | **补 rename 取新路径** + **补 deleted 排除**（`os.path.exists`） |
| `comment-lint.py` | **补 deleted 排除**（rename 已有） |
| `checkstyle/checkstyle-gate.py` | **补 deleted 排除**（rename 已有）；**补 `import os`** |

> `checkstyle-gate` 此前**没有 `import os`** —— 加入 `os.path.exists` 后必须补，
> 否则 `NameError`。这是实施中暴露的既有事实。

## 消除的危险链条

```text
deleted → --files-list 写入已删除路径 → wrapper → env/failed → block（假阻断）
```

现由 deleted 排除从源头消除。

## 验证

**契约测试**（新增 `cli/tests/test_changed_file_contract.py`，11 例）：
六类状态 × 四 Gate **逐一断言四者一致**，外加
`test_renamed_never_emits_arrow_string`（防御 porcelain arrow 串）
与 `test_deleted_never_reaches_files_list`（下游安全）。

**Failure-Proof：6/6 变异全部被捕获**（逐 Gate 撤回改动）

| 变异 | 结果 |
|---|---|
| 撤回 `format-check` 的 rename 处理 | FAILED |
| 撤回 `format-check` 的 deleted 排除（还原 N3a 前） | FAILED |
| 撤回 `format-jdt` 的 rename 处理 | FAILED |
| 撤回 `format-jdt` 的 deleted 排除 | FAILED |
| 撤回 `comment-lint` 的 deleted 排除 | FAILED |
| 撤回 `checkstyle` 的 deleted 排除 | FAILED |

**真实 Runner 全链路复验**（三 gate 全部 `--changed`，混合 worktree：
deleted + renamed + staged-new + untracked + modified）：

```text
exit 0  decision pass
  format-check    executed  check/passed   {'FAIL': 0, 'WARN': 0}
  comment-lint    executed  check/passed   {'DELETE': 0, ...}
  format-jdt-c2   executed  check/warned   {'new_diff_files': 4, 'baseline_files': 0, 'changed': 4}
```

> `changed: 4` = M + Renamed + Staged + Untracked ——
> **已删除的 `Keep.java` 被正确排除**，Contract 端到端生效。

## 实施边界（严格遵守）

| 允许 | 实际 |
|---|---|
| 四个 Gate 统一 collector 语义 | ✅ |
| deleted 排除 / renamed 取新路径 | ✅ |
| 四 Gate 对同一 worktree 得到一致集合 | ✅ |
| Contract tests / Failure-Proof / 真实 Runner 验证 | ✅ |

| 禁止 | 实际 |
|---|---|
| 修改 Result Contract | ✅ 未改 |
| 修改 Registry | ✅ 未改 |
| **把 `--changed` 加入 Registry** | ✅ 未加（仍待 Capability Revalidation 后的独立决定） |
| 修改 `--skip` | ✅ 未改 |
| 修改 cwd / repo context | ✅ 未改 |
| 修 B2-03 | ✅ 未碰 |
| 重构 Git 采集框架 | ✅ 仅逐 Gate 最小改动（未抽共享模块） |

## 同步更新的既有测试（5 项）

N1/N4 阶段有 5 项测试标注「**只验证现状**」以避免提前裁定 N3a/N3b。
Contract 裁定后它们**必须改为断言新语义**，否则会持续断言已被废止的行为：

| 测试 | 变更 |
|---|---|
| `test_checkstyle_gate::test_d_deleted_java_still_enumerated` | → `..._is_excluded` |
| `test_comment_lint::test_d_deleted_java_present_in_enumeration` | → `..._is_excluded` |
| `test_format_check::test_5b_staged_rename_is_not_collected_existing_semantics` | → `..._takes_new_path` |
| `test_format_jdt_gate::test_4_deleted_java_is_collected_n3a_not_fixed` | → `..._is_excluded_n3a` |
| `test_format_jdt_gate::test_5_staged_rename_yields_garbage_rel_n3b_not_fixed` | → `..._takes_new_path_n3b` |

> 这些测试**曾经是有价值的** —— 它们把「未裁定的语义」显式记录为待裁定，
> 避免了当时的 AI 顺手改语义。但一旦裁定完成，继续保留就会变成
> **持续断言废止行为**的负资产。**「只验证现状」是有保质期的。**

## 一处测试自身缺陷

新契约测试的「混合状态」用例首版用 `git add -A` 建立 Mod 基线，
把随后的 rename / staged / untracked **一并提交**，使它们不再是 changed。
已改为**只提交 Mod 本身**（`git add src/Mod.java`）。

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **1024 OK**（1013 → 1024，+11） |
| `check.py` | PASS |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |
| `path-audit` | 0 broken |

## 下一步

N3 已从「Gate debt」变为**明确的 changed-file Contract**。剩余顺序：

```text
N3a/N3b Contract 裁定 + 四 Gate 统一实现   ✅ 本节
        ↓
--changed 全链路真实 Runner 复验          ✅ 本节
        ↓
Capability Revalidation                    ⬜ 矩阵更新
        ↓
决定是否把 --changed 接入 Registry         ⬜ 独立决定
```

**继续隔离**：A2 `--skip` · B2-03 引号路径 · N2 V2 · D1 V2

---

# Capability Revalidation（2026-09-30）

**本轮不修改 Registry。** 只做矩阵治理：把矩阵从「验证状态声明」升级为
**可执行的能力事实**，并把 Capability Revalidation 规则化。

## 1. 矩阵升级为能力事实

新增 `cli/tests/test_capability_matrix.py`。矩阵以**数据**声明，并从三个
方向交叉校验 —— 文档里的矩阵会静默腐烂，代码里的矩阵不会：

| 测试 | 保证 |
|---|---|
| `test_registry_only_declares_verified_cells` | Registry 不能声明未验证的格子（**规则化**） |
| `test_verified_cells_really_execute` | 声称 `Real` 的格子必须真跑通过（**事实化**） |
| `test_adopted_flag_matches_registry` | `adopted` 必须与 Registry 实际一致（**防漂移**） |
| `test_reverse_lookup_candidates` | 反查候选并钉住名单（**反向检查**） |
| `test_no_adopted_deferred_or_disabled` | deferred/disabled 不得被 Registry 声明 |

### 最终矩阵（N3 之后全部重新实测）

| Gate | Mode | Contract | Runner | Real | Registry |
|---|---|---|---|---|---|
| `format-check` | default | ✅ | ✅ | ✅ | ❌ |
| `format-check` | `--check-commit` | ✅ | ✅ | ✅ | ❌ |
| `format-check` | `--changed` | ✅ | ✅ | ✅ | ❌ |
| `format-check` | **`--changed --check-commit`** | ✅ | ✅ | ✅ | ✅ **实际门禁** |
| `comment-lint` | default | ✅ | ✅ | ✅ | ❌ |
| `comment-lint` | `--diff` | ✅ | ✅ | ✅ | ✅ **实际门禁** |
| `format-jdt-c2` | `--batch` | ✅ | ✅ | ✅ | ✅ **实际门禁** |
| `format-jdt-c2` | default | ✅ | ✅ | ✅ | ❌ |
| `format-jdt-c2` | `--changed` | ✅ | ✅ | ✅ | ❌ |
| `format-jdt-c2` | `--apply` | deferred | — | — | ❌ |
| `checkstyle-gate` | default | disabled | — | — | ❌ |
| `checkstyle-gate` | `--changed` | disabled | — | — | ❌ |

**七格「Contract+Runner+Real 全 ✅」的能力全部经 Runner 实测通过**
（`executed`、合法 `stage`/`outcome`、exit ∈ {0,1}）。

## 2. 两个被测试抓到的真实枚举缺口

矩阵一旦可执行，立刻暴露出**此前从未被枚举过的格子**：

### 缺口一：`format-check` 的**组合模式**从未被枚举

Registry 实际声明的是 `--changed --json --check-commit` —— **两个 flag 同时**。
此前矩阵把 `--changed` 与 `--check-commit` 记为两个独立格，**没有任何一格
对应真正生效的 develop 门禁**。

> 即：**真正在跑的 develop 门禁，其确切调用形态此前没有对应的矩阵行。**
> 这与 N5 同族 —— 能力早已在用，却从未作为一个单元被验证过。

### 缺口二：`format-jdt-c2 --batch` 从未被枚举

Registry 实际声明 `--batch --json`。而 `--batch` 是**真实模式差异**：

```text
无 TTY / --batch：无法交互 → 跳过仅凭 --skip 显式声明，否则 exit 3
```

Runner 以 `subprocess` spawn（**无 TTY**），故 develop 门禁**必须**带 `--batch`。
此前矩阵的 `format-jdt-c2 default` 之所以能跑通，是因为测试传了
`options={"skip": True}` —— 掩盖了这个依赖。

## 3. 候选名单从 3 项修正为 6 项

**矩阵反查**（`Matrix → Registry`）列出的候选（能力已验证但未被声明）：

| # | 候选能力 | 状态 |
|---|---|---|
| 1 | `format-check --changed` | 能力已验证 |
| 2 | `format-check default`（全量） | 能力已验证 |
| 3 | `format-check --check-commit` | 能力已验证 |
| 4 | `comment-lint default`（全量） | 能力已验证 |
| 5 | `format-jdt-c2 --changed` | 能力已验证 |
| 6 | `format-jdt-c2 default`（全量） | 能力已验证 |

> **修正说明**：N5 时记录的候选是 3 项（`format-check --changed` ·
> `comment-lint default` · `format-jdt-c2 --changed`）。之所以少 3 项，是因为
> 那张矩阵把**「已验证」误当作「已采用」**—— 由于 Registry 实际用的是
> 组合模式（`--changed --check-commit`）与 `--batch`，**任何单 flag 格都从未
> 被采用**。补入组合模式后，真实候选才暴露出来。
>
> 教训：**当「已验证」与「已采用」由同一列表达时，其中一列一定是假的。**

**这些是候选，不是缺陷。** 是否让 develop 使用它们是产品/流程决策，本轮
只列出、不接入。

## 4. 规则化（Capability Revalidation）

> **任何 Registry command 的新增、删除或参数变化，都必须使 Capability Matrix
> 中至少一个能力单元发生对应变化，并完成该单元的
> Contract / Runner / Real / Failure-Proof 验证。**

```text
Gate Mode
   ↓
Result Contract
   ↓
Runner
   ↓
真实执行
   ↓
Failure-Proof
   ↓
Capability Matrix
   ↓
Registry          ← 最后一步，不是能力发现机制
```

**「能力可执行」≠「develop 应该使用这个能力」。** 这样就不会再次出现
「Gate 有这个参数，所以 Registry 应该加上」。

## 5. Failure-Proof：5/5 探针全部被预期测试捕获

| 探针 | 变异 | 捕获者 |
|---|---|---|
| A1 | Registry 引入**未验证的新参数** `--newmode` | `test_registry_only_declares_verified_cells` |
| B1 | Registry **静默移除** `--changed` | `test_adopted_flag_matches_registry` |
| C1 | 矩阵**谎报**（组合格退化为单 flag） | `test_adopted_flag_matches_registry` |
| D1 | 真跑断言的期望 stage 改为非法值 | `test_verified_cells_really_execute` |
| E1 | 反查候选名单**被静默删项** | `test_reverse_lookup_candidates` |

### 一个被 Failure-Proof 查出的规则漏洞

探针 A 首次运行时**未被捕获**。原因：

```python
_flags_of(cmd) = tuple(f for f in MODE_FLAGS if f in cmd.split())
```

`--newmode` 不在 `MODE_FLAGS` 里 → 被静默忽略 → 规则**形同虚设**。
一个全新 flag 只要不在已知列表里，就对矩阵完全不可见。

已修正为**取 cmd 中出现的全部 `--xxx`**（扣除中性开关 `--json` / `--skip`）：

```python
frozenset(w for w in cmd.split() if w.startswith("--")) - NEUTRAL_FLAGS
```

> 修正后探针 A 被正确捕获。**这是本轮最有价值的一次变异** —— 它证明
> 「规则化」本身也需要被验证，否则规则可能只是一个看起来很严的装饰。

### 一个无效探针（诚实记录）

最初还设计了一个探针：把 `assertEqual(execution_status, "executed")` 弱化为
`assertIn(..., ("executed", "execution-failed"))`。它**确实让测试失败**了 ——
但失败来自**其它测试**，被测断言本身从未被触发：因为所有格子实际都返回
`executed`，该变异不制造错误状态。

已替换为探针 D（把期望 stage 改为非法值），确保断言**真的生效**。
**不能制造错误状态的探针不是 Failure-Proof，只是运气。**

## 6. 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **1029 OK**（1024 → 1029，+5） |
| `check.py` | PASS |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |

**本轮未修改 Registry**（`git diff` 中 Registry 文件仅作为 Failure-Proof
探针被临时改动并已还原）。

## 下一阶段：Registry Adoption Decision（独立裁定）

不一次接入全部候选。真正接入前须逐项确认：

- `--changed` 是否就是 develop 想要的源码范围；
- 与当前 default/full 模式相比是否存在**覆盖变化**；
- 三个 Gate 的 changed scope 是否足够一致；
- 是否会改变现有 develop 的实际门禁强度；
- 接入后 Completion / Failure-Proof 是否需重新验证。

```text
N3
  ↓
Capability Revalidation   ✅ 本节（Matrix Stable）
  ↓
Registry Adoption Decision   ⬜ 单独裁定
  ↓ 若接入
重新做 develop Contract → 真实 develop → Failure-Proof
```

**继续隔离**：A2 `--skip` · B2-03 引号路径 · N2 V2 · D1 V2

---

# Capability Cell 建模纠正：组合才是能力单元（2026-09-30）

**本轮仍未修改 Registry。** 目标是把矩阵建模成能准确描述
**「系统现在实际上运行什么」**。

## ① Registry 当前每个 enabled Gate 的最终 argv（派生，非手写）

| Gate | cmd | 能力 flag | on_failed |
|---|---|---|---|
| `format-check` | `format-check.py {src} --changed --json --check-commit` | `--changed` `--check-commit` | block |
| `comment-lint` | `comment-lint.py {src} --diff --json` | `--diff` | block |
| `format-jdt-c2` | `format-jdt-gate.py {src} --batch --json [--skip]` | `--batch` | block |
| `checkstyle-gate` | `checkstyle_java -jar … {src}` | — | *disabled* |

**立即纠正一个此前的错误**：`format-check --changed` 一直被列为
「已验证但未采用的候选」—— **它是错的**。`--changed` 早已在生产中，
只是作为 `--changed --check-commit` 组合的一半。
把已采用的 flag 列为「未采用候选」，正是本轮要消除的那类混淆。

## ② Cell 的基本单位改为「实际 command 组合」

```text
--changed ✓   +   --check-commit ✓      并不证明   --changed --check-commit ✓
```

Registry 实际执行什么，那个组合就是一个 cell。单个 flag 只能作为
`auxiliary` 辅助单元存在，**不能替代组合级验证**。

矩阵 `kind` 列取代原 `adopted` 布尔列 —— 从结构上消除
「已验证」与「已采用」被同一列表达的可能（N5 与上一轮两次踩过这个坑）。

| Gate | 组合 | kind | verified |
|---|---|---|---|
| `format-check` | `--changed --check-commit` | **adopted** | ✅ |
| `comment-lint` | `--diff` | **adopted** | ✅ |
| `format-jdt-c2` | `--batch` | **adopted** | ✅ |
| `format-check` | default / `--changed` / `--check-commit` | auxiliary | ✅ |
| `comment-lint` | default | auxiliary | ✅ |
| `format-jdt-c2` | default / `--changed` | auxiliary | ✅ |
| `format-jdt-c2` | `--apply` | deferred | — |
| `checkstyle-gate` | default / `--changed` | disabled | — |

`--skip` 未被拆成独立 cell —— 它是 **Runner 运行时 option**，不是
capability flag。`[--skip]` 属于 cmd 模板的运行时分支。

## ③ 四类归类结果

| 类别 | 数量 | 单元 |
|---|---|---|
| **adopted + verified** | 3 | 三个 adopted 组合（全部已实测） |
| **adopted + unverified** | **0** | — |
| **verified + not adopted** | 6 | auxiliary 单元（候选，非缺陷） |
| **deferred / disabled** | 3 | `--apply` · checkstyle ×2 |

> **adopted + unverified = 0**，因此本轮**无需补验证**。
> 上一轮发现的两个「已采用但未建模」缺口，在本轮建模中已被补齐并实测。

## ④ 维度④的答案：三个门禁的检查范围**当前并不一致**

对同一 worktree（`A=modified` `B/C=unchanged` `D=deleted` `E=staged-new`）
用 Gate 自身 Result 取证：

| adopted 组合 | 实测 facts | 实际范围 |
|---|---|---|
| `format-check --changed --check-commit` | `{'FAIL': 0, 'WARN': 0}` | **changed**（仅 A） |
| `comment-lint --diff` | 全 0 | **hunks**（diff 新增行） |
| `format-jdt-c2 --batch` | `{'differ': 4}` | **★ full**（A+B+C+E，含未改动的 B/C） |

`--changed` 对 JDT 走的是 **P51 增量差分**（hunk × 改动行交集），
比文件级 `changed` 更细（`ADOPTED_SCOPE` 中记为 `hunks`）。

> **结论：两个门禁是变更范围，最权威的格式化器（JDT）是全量 worktree。**
> 换言之，develop 当前的**有效**门禁强度由 JDT 的全量扫描决定 ——
> `--changed` 加在 `format-check` 上并没有把门禁缩到变更范围。

**这直接回答了「是否改变 develop 门禁范围」**：

```text
format-check:  当前源码全集  →  changed
comment-lint:  当前源码全集  →  hunks
format-jdt-c2: 当前源码全集  →  全量（不变）
```

即：给 `format-jdt-c2` 加 `--changed` **才是**真正改变门禁语义的那一步，
而给另外两个加 `--changed` 只是**收紧到与 JDT 一致的范围**。

## ⑤ 采纳前必须先回答的问题（不接 `--changed` 的理由）

> **develop 的目标究竟是「本次变更代码门禁」，还是「当前整个 worktree 门禁」？**

这不是性能问题，是**门禁语义决策**。当前状态是**混合**的
（两个变更范围 + 一个全量），而这个混合态从未被显式决策过 ——
它是 `--changed` 逐个加入过程中自然形成的**残留**。

因此采纳顺序应为：

```text
先决定 develop 门禁语义（全量 vs 变更）
    ↓
再决定各 Gate 是否加 --changed（使其一致）
    ↓
最后才是 Registry Adoption
```

而不是反过来。**先接 `--changed` 会把一个未经决策的混合态固化。**

## Failure-Proof：7/7 探针被预期测试捕获

| 探针 | 变异 | 捕获者 |
|---|---|---|
| ① | 删除 adopted 组合格（只留单 flag 格） | `registry_only_declares_verified_cells` + `adopted_cells_match_registry_exactly` + `combination_cannot_be_substituted_by_components`（修正后） |
| ② | 组合格降级为 `auxiliary`（仍 verified） | `auxiliary_cells_are_never_adopted` |
| ③ | 删除 `format-jdt-c2 --batch` 格 | `adopted_cells_match_registry_exactly` |
| ④ | 抹掉 JDT 全量范围记录 | `adopted_scope_is_recorded` |
| ⑤ | 把 JDT 范围**谎报**为 `changed` | `adopted_scope_is_recorded` |
| ⑥ | 反查候选名单被删项 | `reverse_lookup_candidates` |

### 探针 ① 暴露的第三个真实缺陷：核心规则测试 **vacuous**

删除 adopted 组合格后，`test_combination_cannot_be_substituted_by_components`
**返回 OK** —— 因为它遍历的是**矩阵里的 adopted 格**，格被删除后循环体
不执行，**空循环通过**。

> 也就是说：**核心规则在最需要它的场景下失效了。**
> 同族缺陷：`Under-scoped assertion`（已登记的测试纪律）。

修正：遍历源从「矩阵的 adopted 格」改为「**Registry 实际命令**」——
Registry 是「系统实际运行什么」的唯一真相来源。修正后探针 ① 被正确捕获：

```text
AssertionError: ('format-check', frozenset({'--check-commit', '--changed'}))
  not found in {('format-check', frozenset({'--changed'})), ...}
```

> **教训**：断言的有效性不能只看「基线通过、变异失败」。
> 必须确认**断言的作用域与被保护语义的作用域一致** ——
> 循环体可能因输入为空而从不执行，而那恰恰是缺陷最可能的形态。

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **1032 OK**（1029 → 1032，+3） |
| `check.py` | PASS |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |
| **Registry** | **未修改**（diff 0 行） |

## 状态

```text
Capability Matrix  ←  能准确描述「系统现在实际运行什么」  ✅
adopted + unverified = 0                                        ✅
develop 门禁语义    ←  混合态，从未显式决策                    ⬜ 需裁定
Registry Adoption   ←  等待门禁语义裁定                      ⬜
```

**继续隔离**：A2 `--skip` · B2-03 引号路径 · N2 V2 · D1 V2

---

# 门禁语义裁定：B —— Develop 采用「本次变更代码门禁」（2026-09-30）

**Registry 仍未修改。** 本节冻结裁定 + 完成采纳前的一致性与强度验证。

## 冻结的 Contract（Registry Adoption 的前置条件）

> **Develop Gate 的检查范围 = 本次工作区发生变更且当前存在的源码文件。**

| 状态 | 纳入 | 处理方式 |
|---|---|---|
| modified | ✅ | 检查当前内容 |
| untracked | ✅ | 整文件视为新增 |
| staged new | ✅ | 检查当前内容 |
| renamed 新路径 | ✅ | 检查当前内容 |
| **deleted** | ❌ | 文件不存在 |
| **renamed 旧路径** | ❌ | 文件不存在 |
| clean / 无匹配源码 | — | `not-applicable` |

**与 N3 冻结的 `--changed` Contract 完全一致** —— 不需要创造第二套范围语义。

### 裁定理由（非「changed 更快」）

> **develop 的责任边界应该是验证本次变更，而不是替整个 worktree 做一次
> 全量质量扫描。**

当前混合态不是经过设计的架构，而是 `--changed` 逐个加入过程中
**自然形成的残留** —— 它从未被显式决策过。

选择 B **不意味着降低门禁强度**，而是消除不一致：

```text
当前混合态（未经决策）          统一后
  format-check    changed         format-check    changed
  comment-lint    hunks          comment-lint    hunks
  format-jdt-c2   full       →   format-jdt-c2   changed   ← 唯一实质变化
```

### 保留的边界

**不删除 Gate 的 full 模式**：

```text
Gate capability
├── full      （保留，Gate 自身能力）
└── changed   （develop 采用）
```

裁定的不是「Gate 以后只支持 changed」，而是
**「develop 采用 changed 作为其门禁范围」**。
未来 `release` / `baseline` / `repository audit` 可继续使用 full。

## 验证一：三 Gate changed-scope 一致性 ✅

同一 worktree（`D` deleted · `M` modified · `R` rename · `A` staged · `??` untracked）：

```text
format-check  --changed  : ['M.java', 'Renamed.java', 'Staged.java', 'Untracked.java']
comment-lint  --diff    : ['M.java', 'Renamed.java', 'Staged.java', 'Untracked.java']
format-jdt-c2 --changed : ['M.java', 'Renamed.java', 'Staged.java', 'Untracked.java']

三者一致: True    deleted 的 Keep.java 已排除: True
```

**三个 Gate 的检查对象已是同一集合**，具备收敛到统一 changed-scope 的基础。

## 验证二：门禁强度对比 ⚠️ 存在实质覆盖损失

对照实验：同一 worktree，`Changed.java` 本次变更引入违规，
`Unchanged.java` 存在**存量违规**（单行 Javadoc / 中文日志 / `Date` / 2 空格缩进）且本次未触碰。

| Gate | full | changed | 覆盖变化 |
|---|---|---|---|
| `format-check` | 命中 Changed + Unchanged | 仅 Changed | Unchanged 的违规不再阻断 |
| `comment-lint` | 命中 Changed + Unchanged | 仅 Changed | Unchanged 的注释不再检查 |
| `format-jdt-c2` | `differ: 2` | `new_diff_files: 1, baseline_files: 0` | **Unchanged 的格式差异转为基线豁免** |

> **`baseline_files: 0` 是本轮最关键的数字**：JDT 明确把未变更文件的
> 格式差异**豁免为基线**，不再计入。这不是 bug，而是 P51 增量差分的
> 设计意图（存量基线豁免、新增行拦截）。

### 结论：存量违规会永久潜伏

```text
Unchanged.java 的 4 项违规
   ↓
full  →  阻断（当前唯一覆盖来源）
changed →  豁免（baseline）
   ↓
直到有人触碰该文件，才会被门禁发现
```

**这与裁定的「历史存量问题不应因本次任务重新暴露」一致**，
是**有意的取舍**，不是缺陷。但必须把它的后果说清楚。

## ⚠️ 验证三：系统中不存在全量 / 基线门禁

全仓检索三个 Gate 的调用点：

```text
config/main-chain-capabilities.yaml:81   format-check.py   {src} --changed --json --check-commit
config/main-chain-capabilities.yaml:88   comment-lint.py   {src} --diff --json
config/main-chain-capabilities.yaml:97   format-jdt-gate.py {src} --batch --json [--skip]
templates/runtime/runtime-develop.md:272  comment-lint.py fix … --diff（remediation，非门禁）
```

> **develop Registry 是这三个 Gate 在整个系统中唯一的门禁调用点。**
> 没有任何 release / baseline / repository audit 阶段的全量门禁。

因此采纳 B 的真实后果是：

```text
当前（混合态）：JDT full 提供了「偶然的」基线覆盖
采纳 B 后    ：系统将没有任何全量范围门禁
```

**这不是「降低强度」的抽象担忧，而是一个当前不存在的兜底。**

## 采纳前必须解决 / 明确接受

| # | 事项 | 性质 |
|---|---|---|
| 1 | 存量违规豁免是**有意取舍**，需在 Registry 附近留痕，避免未来被误读为缺陷 | 文档 |
| 2 | 系统当前**无全量门禁**；`release` / `verify` 阶段是否需要补一个 full 门禁 | **待决策** |
| 3 | 若不补，需明确接受「存量问题只靠人工/专项扫描发现」 | **待决策** |

> 我不擅自决定第 2/3 项 —— 它涉及 release / verify workflow 的职责边界，
> 超出「develop 门禁范围」这一裁定的范围。**但它必须被显式决策，
> 不能沉默地被 B 覆盖掉。**

## 一处自身失误（诚实记录）

首次跑 JDT 对照时用了 `for m in "--batch" "--batch --changed"` 配合未加引号的
`$m`，得到 `unrecognized arguments: --batch --changed` —— 疑似 `--changed`
不受支持。实际是 **zsh 不对未加引号的变量做分词**，两个 flag 被当成单个 argv。

> 差点把**我的命令错误**误判成 **Gate 能力缺陷**。
> 「能力不存在」与「我的调用写错了」必须先区分开，再决定动作。

## 门禁

本节为裁定 + 验证，**未修改 Registry**。工作树仅新增本报告章节。

## 状态

```text
① 门禁语义裁定                        ✅ B（本次变更代码门禁）
② 三 Gate changed-scope 一致性验证    ✅ 三者检查对象已是同一集合
③ 全量兜底是否存在                    ⚠️ 不存在 —— 需显式决策
④ Capability Revalidation             ⬜ 采纳后重做
⑤ Registry Adoption                   ⬜ 待 ③ 决策
⑥ develop Contract / D2 Failure-Proof ⬜ 采纳后重做
```

**继续隔离**：A2 `--skip` · B2-03 引号路径 · N2 V2 · D1 V2

---

# ③④ 裁定落定 + Registry Adoption + D2 重验（2026-09-30）

## 最终裁定

| 项目 | 裁定 |
|---|---|
| Develop scope | **changed** |
| 存量违规 | **接受豁免** |
| 豁免是否留痕 | **必须**（已完成） |
| Full verification | **需要建立** |
| 是否现在实现 full workflow | **不需要** |
| 是否阻塞 Registry Adoption | **不阻塞** |
| full 能力最终挂哪里 | **后续独立裁定** |

## 留痕（`config/main-chain-capabilities.yaml`）

Develop Gate Scope Contract + Baseline Exemption + Full Verification Debt
写入 Registry，紧邻 `gates: develop`。核心措辞按裁定原文：

> `--changed` intentionally excludes unchanged files from the develop gate.
> Existing violations in unchanged files are treated as baseline and are NOT
> a develop failure. Full-scope verification is responsible for detecting
> repository-wide baseline violations.

并显式写入禁止性表述：看到 `baseline_files: 0` **不得**判为漏检 bug，
**不得**以「修复」为名把 `--changed` 改回全量。

> 留痕若只写在报告里，会在某次 Registry 编辑中丢失。
> 因此新增 `TestScopeContractTraceability`（5 项）把它**钉住**。

### Full Verification Debt（明确记录，未偿还）

> 当前系统尚无正式的 repository-wide / full-scope 门禁。develop Registry 是
> 这三个 Gate 在整个系统中唯一的门禁调用点，因此存量问题不会在 develop 中
> 暴露，只能通过后续专项 / 人工扫描发现。后续应建立独立的 full verification
> 能力（挂载位置待独立裁定）。

**不通过扩展 D2 偿还** —— 否则会把「Runtime Stable / Develop Integration
与 Gate 产品语义分离」重新混在一起。

## ④ Capability Revalidation

新 adopted 单元 `format-jdt-c2 {--batch, --changed}` 经 Runner 实测：

```text
混合 worktree（deleted+rename+staged+untracked+modified）
  exit 0  executed  check/warned  {'new_diff_files': 4, 'baseline_files': 0, 'changed': 4}
含存量违规的 worktree
  exit 0  executed  check/warned  {'new_diff_files': 1, 'baseline_files': 0, 'changed': 1}
```

`{--batch}`（full）重新登记为 `auxiliary` + verified —— **full 模式保留**
为 Gate 自身能力，裁定的只是 develop 采用 changed。

## ⑤ Registry Adoption

```text
format-check    {src} --changed --json --check-commit      （未变）
comment-lint    {src} --diff --json                        （未变）
format-jdt-c2   {src} --batch --changed --json [--skip]    ← 本次唯一改动
```

## ⑥ D2 Contract / Failure-Proof 重验

| 范围 | 结果 |
|---|---|
| D2 / Runner / Template / Faults（118 例） | **OK** |
| 真实 develop 端到端（读真实 Registry，无覆盖） | **exit 0  decision pass** |

```text
含存量违规 worktree -> exit 0 decision pass
  format-check    executed  check/warned  {'FAIL': 0, 'WARN': 2}
  comment-lint    executed  check/warned  {'DELETE': 0, 'REVIEW': 1, 'actionable': 1, ...}
  format-jdt-c2   executed  check/warned  {'new_diff_files': 1, 'baseline_files': 0, 'changed': 1}
```

> `baseline_files: 0` 出现在**通过**的 develop 中 —— 这正是契约的直接后果，
> 而非漏检。

## Failure-Proof：8/8 捕获（含两处新发现）

| 探针 | 捕获者 |
|---|---|
| 删除整段 Scope Contract 留痕 | `test_scope_contract_is_traced_in_registry` |
| 豁免措辞改成「**是** develop failure」 | `test_baseline_exemption_wording_is_explicit` |
| 谎称 Full Verification Debt **已偿还** | `test_full_verification_debt_is_recorded` |
| 谎称 Gate full 模式**已移除** | `test_full_mode_is_retained_as_gate_capability` |
| 抹掉 `baseline_files: 0` 不得判为漏检的声明 | `test_baseline_zero_is_not_a_bug` |
| Registry 引入未验证新参数 `--turbo` | `test_registry_only_declares_verified_cells` |
| 从矩阵删掉新组合格（组件冒充组合） | `test_combination_cannot_be_substituted_by_components` |
| JDT 退回 `--batch`（全量） | `test_adopted_cells_match_registry_exactly` + **新增** `test_adopted_commands_are_change_scoped` |
| comment-lint 去掉 `--diff`（全量） | **新增** `test_adopted_commands_are_change_scoped` |

### 新发现（第四处装饰性断言）

Adoption 后把 `--changed` 改回全量，`test_adopted_scope_is_recorded`
**未捕获**。原因：它只校验 `ADOPTED_SCOPE` **常量自身的自洽性，不读
Registry**；而组合检查也不失败，因为 full 组合本身也是已验证能力。

> 一个名字里带「scope is recorded」的测试，实际并不验证 scope ——
> **测试名承诺的语义必须真的被断言**。

已新增 **Registry 派生的**防回退断言：develop 的每个 enabled 门禁都必须
带变更范围标记（`--changed` / `--diff`），否则失败。修正后 JDT 与
comment-lint 两条回退路径均被捕获。

## 一处已失效的测试前提

`test_n5_single_result` 原有前提断言「真 Registry 当前不含 `--changed`」。
该前提在 N5 当时成立，**Adoption 后失效** —— 继续断言它等于要求 Registry
永久不得采纳该能力，与裁定直接冲突。已改为**幂等补齐**（Registry 若已含
`--changed` 则保持原样），保留测试目的（单行 Result + Runner 接受）。

> 前提断言与被测行为是两回事。前提被裁定推翻时，应更新前提，
> 而不是删除测试，也不是让测试继续要求旧前提成立。

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **1038 OK**（1032 → 1038，+6） |
| `check.py` | PASS |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |
| `path-audit` | BROKEN (0) |

## 状态

```text
① 门禁语义裁定 B                          ✅
② 三 Gate changed-scope 一致性            ✅ 检查对象已是同一集合
③ 存量豁免接受 + 留痕                     ✅ 含 5 项钉住测试
④ Capability Revalidation                 ✅ 新组合格实测通过
⑤ Registry Adoption                       ✅ JDT 收敛到 --batch --changed
⑥ develop Contract / D2 Failure-Proof     ✅ 118 例 OK + 真实 develop exit 0
Full Verification Debt                    ⬜ 未偿还（需独立 full verification）
```

**继续隔离**：A2 `--skip` · B2-03 引号路径 · N2 V2 · D1 V2

---

# A2 裁定：`--skip` 产品语义冻结（2026-09-30）

**未改动 D2 / Runtime。** Registry 未变（`[--skip]` 原样保留）。

## 为什么现在必须裁定

门禁语义裁定 B 之后，Registry 正式采用了它：

```text
format-jdt-c2 {src} --batch --changed --json [--skip]
```

`--skip` 已从「历史债务」变成**当前 adopted command 的产品语义**。

## 决定性发现：`[--skip]` 是从未被行使的可选片段

`templates/runtime/runtime-develop.md:209` 硬编码：

```json
"options": { "skip": false }
```

而 Interpreter 的 `[--skip]` 由 `options.skip` 决定展开或干净移除。

> **Registry 暗示存在一个「是否降级」的选择，而唯一的调用方把它钉死为
> false —— 这个选择事实上不存在。**

A2 的真正问题因此不是「skip 语义是什么」，而是
**「这个选择到底存不存在、由谁行使」**。

## 冻结的八条

| # | 问题 | 裁定 |
|---|---|---|
| 1 | `--skip` 表示什么 | **环境降级策略**（反应式），不是参与开关 |
| 2 | 谁可以设置 | **仅调用方**（`options.skip`）；Gate 不得自设，AI 不得按任务自决 |
| 3 | 何时生效 | 仅当 ① 环境探测失败 **且** ② `--batch` 生效；两分支之外永不读取 |
| 4 | env 正常时 | **必须被忽略**（已实测）；否则退化为「关掉 JDT」的通用开关 |
| 5 | `env/failed` 与 `not-applicable` 边界 | 边界是**调用方是否预先授权降级**，**不是** Gate 是否 `optional` |
| 6 | develop 是否自动传入 | **不传**（钉死 `skip: false`）；`[--skip]` 仅供操作者显式覆盖 |
| 7 | `not_participating` 是否取代 | **不取代** —— 反应式 vs 预判式 |
| 8 | 是否保留现有行为 | **保留**；A2 缺的是冻结的 Contract 与钉住的测试，不是重设计 |

## `--skip` 与 `not_participating` 的边界

| | `--skip` | `not_participating` |
|---|---|---|
| 决定者 | **Gate 自己**（探测后） | **调用方**（spawn 前） |
| 时机 | **反应式** | **预判式** |
| 进程 | 已 spawn | **不 spawn** |
| 产出 | 合法 Result（`check/not-applicable`） | 无 Result，entry = `not-participating` + reason |
| 前置条件 | `--batch` 且环境探测失败 | gate 必须 `optional: true`，reason 必填 |
| env 正常时 | **被忽略**，门禁照常执行 | 不适用 |

**选用规则**

```text
调用方已知环境不可用   -> not_participating（不 spawn，reason 必填）
调用方不知道           -> 不传 skip；Gate 自行探测 -> env/failed -> 阻断
操作者显式覆盖         -> options.skip = true（降级为 not-applicable）
```

> 第三条是**操作者级别的逃生舱**，不是 runtime 的常规路径。让 runtime 静默
> 降级格式门禁，正是本工作区一直在消除的「Task Verification 与 Repository
> Baseline 混在一起」的同族问题。

## 实测事实表（`test_skip_semantics.py` 的依据）

| 场景 | Result | execution_status | Runner exit | decision |
|---|---|---|---|---|
| env 正常 + `skip=True` | `check/warned` | executed | 0 | pass |
| env 正常 + `skip=False` | `check/warned` | executed | 0 | pass |
| env 不可用 + `skip=True` | `check/not-applicable` | executed | 0 | pass |
| **env 不可用 + `skip=False`** | **`env/failed`** | executed | **1** | **block** |
| `not_participating` + reason | — | not-participating | 0 | pass |
| `not_participating` 无 reason | — | execution-failed | 2 | error |
| `not_participating` 非 optional | — | execution-failed | 2 | error |

> **`skip=True` 与 `skip=False` 在 env 正常时 Result 完全一致** ——
> 这条「无影响」性质由 `test_skip_has_no_effect_on_result_when_env_healthy`
> 逐字段比对钉住，而不只是断言 outcome。

## Failure-Proof：5/5 捕获

| 探针 | 变异 | 捕获者 |
|---|---|---|
| ① | JDK 分支撤掉 skip 条件（无条件跳过） | `test_jdk_missing_branch_without_skip_blocks` |
| ② | JDT 闭包分支撤掉 skip 条件 | `env_unusable_without_skip_blocks` · `optional_does_not_imply_skip` · `skip_only_effective_when_env_unusable` · `both_env_branches_behave_identically` |
| ③ | develop 改为 `skip: true`（静默降级） | `test_develop_pins_skip_false` |
| ④ | Registry 把 `[--skip]` 变成强制 `--skip` | `test_skip_expands_only_when_options_says_so` |
| ⑤ | Runner 让 `not_participating` 仍 spawn 门禁 | `test_not_participating_is_preemptive_and_does_not_spawn` |

## 一处真实覆盖缺口

探针 ① 首次**未被捕获**。原因：`--skip` 守着**两个** env 分支，而空 HOME
模拟下 JDK 仍能从 `/usr/lib/jvm/*` 找到（`find_java` 最后一级探测），
于是实际命中的是 **JDT 闭包分支**，**JDK 分支从未被执行到**。

> **覆盖缺口与断言强度是两回事**：断言可以很强，但若它守护的分支从未执行，
> 它对缺陷就完全免疫。

已用 `--java <不存在的路径>` 确定性触发 JDK 分支（`find_java` 对显式路径
只做存在性判断），并新增 `TestBothEnvBranchesAreCovered`（3 项），其中
`test_both_env_branches_behave_identically` 保证两个分支语义一致 ——
否则行为会取决于「哪次探测先失败」。

## 两个无效探针（诚实记录）

1. **移除测试自身的断言**（`assertFalse(... spawn.calls ...)` 改成 `pass`）
   → 测试当然通过。**破坏测试自身不构成 Failure-Proof**，必须破坏
   **被测系统**（探针 ⑤ 改为让 Runner 真的 spawn，才有效）。
2. **锚点未命中**：闭包分支缩进是 12 空格而非 16，变异实际未施加，
   却因探针脚本无断言而报成「未捕获」——**把「变异没生效」误读成
   「测试没区分力」**。已改为施加前先断言锚点命中。

> 这与本轮早先 zsh 分词那次同族：**必须先证明「变异真的生效」，
> 才能对「测试是否有效」下结论。**

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **1053 OK**（1038 → 1053，+15） |
| `check.py` | PASS |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |
| `path-audit` | BROKEN (0) |
| **D2 / Runtime** | **未改动** |
| **Registry** | **未改动** |

## 状态

```text
A2 --skip 语义          ✅ 冻结（八条）+ 15 项钉住测试 + 5/5 Failure-Proof
B2-03 引号路径           ⬜ 下一项（独立处理）
N2 cwd/repo             ⬜ V2
D1 enum SSOT            ⬜ V2
Full Verification Debt  ⬜ accepted / deferred（需独立 full verification 设计）
D2 / Runtime            ⬜ 不再碰
```

> 本轮形成的重要原则：**一个已稳定的契约，不因为发现相邻问题就继续扩大
> 变更范围。** 当前 `V1 Runtime Stable + D2 Complete + Develop Adoption
> Complete + A2 Frozen` 是一个收口点。

---

# B2-03 只读审查：Git porcelain 路径解析（2026-09-30）

**本节未修改任何代码。** 目标：先确认是实现缺陷还是语义问题，再决定修复范围。

## ① 实际触发条件（实测，git 2.43.0，porcelain v1）

| 路径类型 | git 是否加引号 | `line[3:]` 直接可用 | `.strip('"')` 后是否正确 |
|---|---|---|---|
| 普通 ASCII | ❌ | ✅ | ✅ |
| **非 ASCII（中文）** | ❌ | ✅ | ✅ |
| **含空格** | ✅ | ❌ | ✅ |
| **含双引号** | ✅ | ❌ | ❌（`\"` 未还原） |
| **含反斜杠** | ✅ | ❌ | ❌（`\\` 未还原） |
| **含制表符** | ✅ | ❌ | ❌（`\t` 未还原） |

**关键事实**

1. **含空格路径确实被加引号** —— 故「含空格/特殊字符会被 git 整体加引号」
   这句注释（`checkstyle-gate.py`）是**正确的**。
2. **非 ASCII 路径在本环境不加引号**（`core.quotePath` 未生效为八进制转义）。
3. **`.strip('"')` 只能修好「空格」这一类**；双引号 / 反斜杠 / 制表符
   需要完整 C-style 反转义。
4. **`-z`（NUL 分隔）输出的是原始字节**，无引号无转义 —— 唯它能全修。

### 我自己的一次判断失误（记录）

首轮我从单次输出得出「**空格从不被加引号**」，并据此准备报告
`checkstyle-gate` 注释有误。受控实验（单文件仓，仅含空格路径）推翻了这个
结论：git 2.43.0 **确实**给空格路径加引号。

> **一次观察不构成规律。** 判定触发条件必须用受控实验，而不是从混杂输出里
> 归纳 —— 否则会把「我的样本」当成「git 的行为」。

## ② 四 Gate 实际丢失率（同一 worktree，6 个 .java 全部 modified）

| 文件 | format-check | jdt | comment-lint | checkstyle |
|---|---|---|---|---|
| `含中文.java` | ✅ | ✅ | ✅ | ✅ |
| `含 空格.java` | ✅ | ❌ | ✅ | ❌ |
| `含"引号.java` | ❌ | ❌ | ❌ | ❌ |
| `含""双引号.java` | ❌ | ❌ | ❌ | ❌ |
| `含\反斜杠.java` | ❌ | ❌ | ❌ | ❌ |
| `含<TAB>制表.java` | ❌ | ❌ | ❌ | ❌ |
| **返回数** | **2/6** | **1/6** | **2/6** | **1/6** |

> **6 个 .java 中 4 个被四者全部静默丢弃。**
> 且**丢弃是静默的** —— 无告警、无 diagnostics、无非零退出。
> 这意味着一个含特殊字符的源文件可以**完全逃过 develop 门禁**。

## ③ 全仓同类站点扫描（8 个 `--porcelain` 站点）

| 站点 | 解析方式 | 定级 |
|---|---|---|
| `format-check.py:509` | `ln[3:].strip().strip('"')` | **缺陷（同族）** |
| `format-jdt-gate.py:147` | `line[3:].strip()`，无剥引号 | **缺陷（同族）** |
| `comment-lint.py:487` | `entry.strip('"')` | **缺陷（同族）** |
| `checkstyle/checkstyle-gate.py:74` | `if p.startswith('"'): continue` | **缺陷（同族，显式排除）** |
| `checks/protected_paths.py:58` | `entry.strip('"')` | **缺陷（同族）**；但受保护路径均为 ASCII 固定路径，实际不触发 |
| `format-jdt-gate.py:201` | `git status --porcelain -- rel` 判 `??` 前缀 | 不受影响（只看状态位） |
| `format-baseline.py:90` | 仅 `if dirty:` 判非空 | 不受影响（不解析路径） |
| `extensions-init.py:244` | 仅 `if status:` 判非空 | 不受影响（不解析路径） |

**5 个站点属同一缺陷族**，且各自的「修法」互不相同（剥引号 / 不剥 /
显式跳过）—— 这正是缺陷未被发现的原因：**没有任何一处是「正确」的**。

## ④ Contract 是否已明确

**判定：属实现缺陷，可直接修；但修复机制触及 N3 的 rename 解析，须先冻结一点。**

| 要素 | 状态 |
|---|---|
| 「Git 合法路径必须被正确解析并纳入检查对象」 | ✅ 已明确，无需新裁定 |
| 与 N3 的关系 | ✅ **正交** —— N3 决定「哪些路径纳入」，B2-03 决定「如何把路径字符串解码」。解码是应用 N3 的**前提** |
| 空格 / 引号 / 反斜杠是否算「合法路径」 | ✅ 算（git 允许除 `/` 与 NUL 外的一切） |
| **需要冻结的一点** | ⚠️ 见下 |

### 唯一需要先冻结的语义点：`-z` 下的 rename 字段序

```text
porcelain v1:  R  "old" -> "new"        （一个字段，含箭头）
porcelain -z:  R  <new>\0<old>\0        （两个字段，无箭头）
```

实测：

```text
R  "src/Other\slash.java" -> "src/Moved\"Q.java"      # v1
R  src/Moved"Q.java \0 src/Other\slash.java \0          # -z
```

> **若只把 `--porcelain` 换成 `--porcelain -z` 而保留 `" -> "` 分割，**
> 旧路径字段会被当成状态行切片：`src/Quo"te.java`[3:] → `e.java` ——
> **引入一个比原缺陷更隐蔽的新缺陷。**

**冻结**：`-z` 下 rename 的**第一个字段是新路径**（纳入检查对象），
**紧随其后的字段是旧路径**（丢弃，且**不得**当作状态行处理）。
这与 N3「renamed 取新路径」完全一致 —— **语义不变，实现方式变**。

## ⑤ 修复范围建议（本轮不执行）

| 决定 | 内容 |
|---|---|
| 修复面 | 5 个同族站点中的 **4 个门禁站点** + `protected_paths.py` |
| 手法 | 统一改为 `git status --porcelain -uall -z` + NUL 字段解析 |
| 明确不做 | 不抽共享模块（避免跨 Gate 耦合）；不改 Registry / Interpreter / Runner / D2 / A2 / Result Contract |
| 必须覆盖 | 含引号 / 含空格 / 含反斜杠 / 含制表符 / 非 ASCII / 普通 路径 × (modified / untracked / staged / renamed / deleted) |
| Failure-Proof | 需**反向变异**：退回 v1 解析、改回 `.strip('"')`、保留 ` -> ` 分割、去掉 NUL 跳过逻辑 —— 每项都必须被捕获 |

## 状态

```text
B2-03 只读审查            ✅ 完成（本节）
Contract 判定              ✅ 实现缺陷；仅 rename 字段序需先冻结（已在上文冻结）
受影响站点                ✅ 5 个同族（4 门禁 + protected_paths）
实际丢失率                ✅ 4/6 .java 静默丢弃，且无任何告警
修复                      ⬜ 下一轮
```

**本轮未改动**：Result Contract · Registry · Interpreter · Runner · D2 ·
A2 `--skip` · Full Verification

---

# B2-03 实施：五站点统一改用 `-z` 原始字节（2026-09-30）

**Registry / Runtime / D2 / A2 / Result Contract 均未改动。**

## 修复手法

```text
git status --porcelain            git status --porcelain -z
        ↓                                      ↓
按行 splitlines                          按 NUL split
ln[3:] 得到 "src/含\\反斜杠.java"        fld[3:] 得到 src/含\反斜杠.java（原始字节）
        ↓                                      ↓
.endswith('.java') 为假 → 静默丢弃        真实路径 → 正确纳入
```

刻意**不**继续在引号剥离上打补丁：`.strip('"')` 只能还原「含空格」一类，
双引号 / 反斜杠 / 制表符仍带 C-style 转义。

| 站点 | 原处理 | 现处理 |
|---|---|---|
| `format-check.py` | `ln[3:].strip().strip('"')` + `" -> "` 分割 | `-z` + NUL 字段；`os.fsdecode` |
| `format-jdt-gate.py` | `line[3:].strip()`，无剥引号 | 同上 |
| `comment-lint.py` | `entry.strip('"')` | 同上 |
| `checkstyle/checkstyle-gate.py` | `startswith('"')` → `continue`（**显式排除整类**） | 同上 |
| `checks/protected_paths.py` | `entry.strip('"')` | 同上 + **新旧路径都记** |

三处需补 `import os`（`format-check` / `comment-lint` / `protected_paths`
此前都没有）—— 与 `checkstyle-gate` 在 N3 阶段暴露的同类问题一致。

### `protected_paths.py` 的语义差异

门禁只纳入**新路径**（N3 不变）；但保护路径判定**新旧都要** ——
旧路径被腾空也算改动。故它在消费 old field 时**取值而非丢弃**。

## 效果（同一 worktree，6 个 .java 全部 modified）

| | format-check | jdt | comment-lint | checkstyle |
|---|---|---|---|---|
| 修复前 | 2/6 | 1/6 | 2/6 | 1/6 |
| **修复后** | **6/6** | **6/6** | **6/6** | **6/6** |

## 核心命题已被证明

> **Git 合法路径的解码不会改变 N3 已冻结的 changed-scope 语义。**

`TestN3ContractUnchangedByDecodingFix` 覆盖：renamed 只纳入新路径（含特殊
字符）、deleted 排除、clean 为空、untracked/staged 纳入、四门禁在混合特殊
字符状态下**得到同一集合**。

## Failure-Proof

| 变异 | 捕获者 |
|---|---|
| jdt 退回 v1（去 `-z`） | `test_every_porcelain_call_uses_z` |
| format-check 退回 v1 + `.strip('"')` 补丁 | **10 项** |
| **假 `-z` 修复**（argv 留 `-z`，但按 `
` 解析） | **8 项** |
| 去掉 old-field 消费（**四站点逐一**） | `test_rename_old_path_field_is_not_parsed_as_entry` |
| protected_paths 丢弃 rename 旧路径 | `test_rename_records_both_old_and_new` |

### 「假 `-z` 修复」确实骗过了 argv 守卫

最危险的变异是：argv 里**保留** `-z`（因此 `test_every_porcelain_call_uses_z`
通过），但把 NUL 分隔换回换行 —— 表面修复、实际未修。

**8 项行为测试抓住了它。** 这正是「argv 形状检查」与「行为检查」必须并存
的原因：前者证明配置正确，后者证明行为正确。

## 两次被守卫掩盖的缺陷（本轮最重要的方法论收获）

### ① 作用域守卫掩盖了「漏消费 old field」

`i += 1` 被删除后，**最初什么测试都没失败**。原因：常规 `src/` 子目录布局下，
rename 旧路径被 `[3:]` 切片后的残片落在**仓库根**，被各门禁的作用域守卫
（`base in p.parents` / `rel.startswith('..')`）挡掉。

直到改用 **`src_dir == 仓库根`** 的扁平布局，残片才落在扫描范围内、
**真实存在**并被误纳入：

```text
R  New.java    -> 正确：纳入 New.java，丢弃紧随的 QOld.java
QOld.java      -> 漏消费：被当成状态行 [3:] -> 'd.java' -> 误纳入
```

> **守卫会掩盖缺陷。** 判断「漏消费字段」是否可观测，必须找一个守卫不生效的
> 布局；否则会得出「反正有 `exists()` 兜着」的错误结论。

### ② 我的诱饵文件名算错了，测试空转

首版用 `Old.java` 作旧路径，诱饵命名为 `d.java`。但 `Old.java`[3:] 是
**`.java`**（不是 `d.java`），而 `Path('.java').suffix` 为空 → 残片被排除 →
缺陷隐形 → 测试通过而缺陷仍在。

改为 `QOld.java` 后 `[3:]` 恰为 `d.java`，缺陷立刻显形（实测变异后得到
`['New.java', 'd.java']`）。

> **一个「通过」的测试可能是空转的。** 必须用变异证明它真的在守护什么 ——
> 而**变异也必须先证明自己生效**（本轮另有两次探针因锚点未命中被误报成
> 「测试无区分力」）。

## 我自己写错的守卫（两处）

1. `test_every_porcelain_call_uses_z` 首版在 `"--porcelain"` **字符串内**找
   `-z` —— 但 `-z` 是**独立列表元素**，永远找不到。改为用 AST 检查
   **所在的 argv 列表**。
2. `test_no_strip_quote_remains` 首版对**整个文件文本**做断言 —— 把我自己
   写的说明性注释（「为什么不用 `strip('"')`」）当成了残留代码。改为用
   `tokenize` + AST 剔除注释与 docstring，并加 `test_code_only_filter_actually_filters`
   守护该过滤器本身的有效性。

> **守卫必须先证明自己能看见目标。** 否则它会在正确代码上报错，
> 或在错误代码上沉默。

## 真实 Runner 回归（特殊字符 worktree）

```text
develop -> exit 0  decision pass
  format-check    executed  check/passed  {'FAIL': 0, 'WARN': 0}
  comment-lint    executed  check/passed  {'DELETE': 0, ...}
  format-jdt-c2   executed  check/warned  {'new_diff_files': 5, 'baseline_files': 0, 'changed': 6}
```

四门禁枚举均为 **6/6**（含全部特殊字符文件）。

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **1072 OK**（1053 → 1072，+19） |
| `check.py` | PASS |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |
| `path-audit` | BROKEN (0) |
| **Registry / Runtime / D2 / A2 / Result Contract** | **未改动** |

## 状态

```text
B2-03 实施           ✅ 五站点统一 -z，6/6 恢复
Failure-Proof         ✅ 5 类变异全部捕获（含四站点逐一）
N3 语义未受影响        ✅ 专项测试证明
真实 Runner 回归       ✅ exit 0
N2 cwd/repo          ⬜ V2
D1 enum SSOT         ⬜ V2
Full Verification    ⬜ accepted / deferred
```

**一处遗留判断（不擅自决定）**：五站点现在各自持有一段**形状相同**的 NUL 解析
代码。按裁定「不抽共享模块」执行，但这段解析规则已成为跨五站点必须保持一致的
**契约**。当前由 `TestNoLegacyPorcelainV1Remains`（AST 检查 argv 含 `-z`）
与 `TestNulFieldOrderIsLoadBearing`（行为检查）双重守护。若后续新增第六个
站点，应重新评估是否抽共享解析器 —— **届时的判据是「一致性风险是否已由测试
充分覆盖」，而不是「代码是否重复」。**

---

# V1 最终收口盘点（2026-09-30）

**结论：可以停止优化，进入使用。** 本轮**未发现现有契约被破坏**，
但发现并修复了**一处真实文档漂移**。

## 1. Contract 状态盘点 —— 13 条契约全部有机器守护

| 契约 | 守护测试 |
|---|---|
| Result Contract（单行 JSON + 合法 stage/outcome） | `test_n5_single_result` · `test_gate_runner` · 三门禁各自 |
| Runner Contract（execution_status / E1–E6 / policy） | `test_gate_runner` · `_faults` · `_cli` |
| Interpreter Contract（模板→argv 纯函数） | `test_gate_template` |
| Develop ↔ Runner Contract（Stage 6 只调一次 Runner） | `test_d2_6_integration` · `test_develop_gate_integration` |
| `--changed` scope Contract（N3） | `test_changed_file_contract` |
| A2 `--skip` Contract | `test_skip_semantics` |
| B2-03 路径解码 Contract | `test_path_decoding` |
| Capability Matrix / Registry Adoption | `test_capability_matrix` |
| Develop scope + 存量豁免留痕 | `test_capability_matrix` |
| NUL 字段序（`-z` rename 两字段） | `test_path_decoding` |
| porcelain 站点不得回退 v1 | `test_path_decoding` |
| N3 × B2-03 正交 | `test_path_decoding` |
| `protected_paths` 新旧路径都记 | `test_path_decoding` · `test_protected_paths` |

**无机器守护的契约：0。**

> 盘点工具自身也出过错：首版用「在文件内容里搜模块名」定位契约，
> 而模块名在**文件名**里，导致 3 条契约误报「无守护」。
> **审计工具的错误会伪装成审计结论** —— 必须与被审计对象一样对待。

## 2. Registry 最终反向审计（纯机械，无人工解释）

```text
✅ format-check     ['--changed', '--check-commit']
✅ comment-lint     ['--diff']
✅ format-jdt-c2    ['--batch', '--changed']
-  checkstyle-gate  disabled（不要求）
结论: 全部命中 adopted + verified
```

## 3. Gate changed-scope 最终一致性（纯机械）

`test_changed_file_contract` + `TestN3ContractUnchangedByDecodingFix`
**15 例 OK** —— 四 Gate 在同一 worktree 得到同一集合，语义未重新讨论。

## 4. 发现并修复：一处真实文档漂移

`reports/proposals/P79-CONTRACT-EVALUATOR-V1.md` 附七 §0 自称是
**「Registry 中实际存在的模板语法（穷举，非推测）」**且标注 `FROZEN`，
但其 cmd 文本已漂移两次：

| 位置 | 冻结时点 | 现行 | 性质 |
|---|---|---|---|
| 第 1 行 gate 名 | `format-check-a` | `format-check` | Result Contract 阶段改名 |
| 第 3 行 `cmd` | `--batch --json [--skip]` | `--batch --changed --json [--skip]` | 门禁语义裁定 B 后 Adoption |

**该文档此前无任何测试守护** —— 读者会把陈旧文本当现行规格。

**修复**：标注为冻结时点快照 + 指明现行事实来源 + 记录两处漂移。
**关键区分**：漂移的是 **cmd 文本**（本就该随裁定变化），而**词汇表**
（占位符 4 个 + 可选片段 2 个）是 **Interpreter Contract 的冻结内容**。

新增 `TestFrozenDocVocabularyMatchesInterpreter`（3 项）把词汇表钉住：

- **cmd 里的字面 flag（如 `--changed`）不属于模板词汇** —— Interpreter 不解析它。
  所以守词汇表既能发现真正的 Contract 漂移，**又不会因正常的能力 Adoption 误报**。

> 不区分「哪些会漂移、哪些不会」，就会要么放任漂移，要么被正常演进淹没。

### Failure-Proof 3/3

| 变异 | 捕获者 |
|---|---|
| Interpreter 新增占位符 `module` | `test_placeholders_match` |
| Interpreter 新增可选片段 `--turbo` | `test_optional_flags_match` |
| 删除文档快照警示框 | `test_doc_is_marked_as_snapshot_not_current` |

第三探针首版**无效**：只删了警示框的**第一行**，框体其余内容（含「唯一来源」）
仍在，于是测试通过 —— 看起来像「守卫无效」，实际是**变异没删干净**。

> 这已是本轮第三次同类失误（前两次：探针锚点未命中、zsh 分词）。
> **探针必须先证明自己生效，再对测试下结论。**

### 排查过但确认非漂移

`cli/tests/test_gate_template.py:21` 的 `TPL_JDT` 仍是旧 cmd ——
但它是**本地 fixture**（8 处用法全部是 `gt.evaluate(TPL_JDT, ...)`），
**没有任何一处与真实 Registry 比对**。Interpreter 的语法/求值测试用固定
fixture 反而更稳（不因 Registry 演进而失效），故**保留不改**。

## 5. Debt 清单重新分层

```text
V1 Gate debt
└── Full Verification                    Accepted / Deferred
                                        （不阻塞；需独立 full verification 设计）

V2
├── N2 cwd / repo context                当前无实际冲突
└── D1 enum SSOT                         cross-gate validation 已足够保护

独立 Gate defect
└── 后续新发现按独立缺陷处理，不再自动牵连 Runtime
```

> 分层的目的是**防止旧编号被重新打开**：`N*` 编号已闭合的不再因相邻问题
> 而复活；新问题走「独立 Gate defect」，不自动升级为 Runtime 变更。

## 6. 最终回答：V1 是否可以停止优化？

**可以。** 理由不是「暂时没发现问题」，而是已具备**防回归结构**：

```text
Contract → Capability Matrix → Registry → Runner → Real Execution → Failure-Proof
```

四层防线缺一不可，本轮逐层验证过其区分力：

| 层 | 本轮验证的区分力 |
|---|---|
| **文档 ↔ 代码绑定** | 词汇表守卫生效（3/3 变异） |
| **配置形状检查** | argv 检查（能验证 Interpreter 输入正确） |
| **行为测试** | 抓住「假 `-z` 修复」—— 形状对、行为错 |
| **Failure-Proof** | 5 类变异全捕获；并识别出 3 个无效探针 |

> 最能说明问题的是 B2-03：它暴露了**两类看似完备实则失效的守护** ——
> 作用域守卫掩盖「漏消费字段」（需换布局才显形）、诱饵命名错误导致测试空转。
> **这两类缺陷只能靠「让缺陷真正显形」发现，靠通读代码发现不了。**

## 7. 冻结的最终状态

```text
V1 Gate Runtime            Stable              ✅
Develop Integration        Complete            ✅
Gate Capability Model      Established          ✅
Registry Adoption          Verified            ✅
Changed Scope              Frozen (changed)     ✅
Skip Semantics             Frozen (A2)          ✅
Path Decoding              Fixed + Failure-Proof ✅
Contract ↔ Doc Binding     Guarded             ✅  ← 本轮新增

Remaining Debt
├── Full Verification      Accepted / Deferred
├── N2 cwd/repo context    V2
└── D1 enum SSOT           V2
```

## 门禁

| 门禁 | 结果 |
|---|---|
| 全量单测 | **1075 OK**（1072 → 1075，+3） |
| `check.py` | PASS |
| `workflow-command-audit` | 0 / 0 / 0 |
| `repo-lint` | 0 BLOCKER / 0 ERROR |

**Registry / Runtime / D2 / A2 `--skip` / Result Contract 本轮均未改动**
（唯一变更是文档快照标注 + 词汇表守卫测试）。

---

# ⛔ V1 FREEZE（2026-10-01）

> **本文件所在阶段已冻结。停止优化，进入真实使用阶段。**
> 后续**不得**因为「还有几个已知问题」重新打开 V1 Runtime / Develop Integration。

## 冻结状态

| 项目 | 状态 |
|---|---|
| Gate Runtime V1 | ✅ Frozen |
| Result Contract | ✅ Frozen |
| Capability Matrix | ✅ Verified |
| Registry Adoption | ✅ Verified |
| `--changed` scope | ✅ Frozen |
| `--skip` 语义（A2） | ✅ Frozen |
| B2-03 path decoding | ✅ Fixed + Failure-Proof |
| Task Card Governance | ✅ Established（impl-a/b/c） |
| Source Scope Contract | ✅ Implemented |
| Develop E2E | ✅ Real-chain verified |

## 已隔离（**不属于 V1，不得混入**）

```text
V1 Runtime                CLOSED

Independent Debt
└── Full Verification      accepted / deferred（需独立 full verification 设计）

V2
├── N2 cwd/repo context
└── D1 enum SSOT

Task Governance
├── 历史卡片人工归位（非自动迁移）
└── Code Work / 核验型清单项 的建模边界（impl-b 后续议题）
```

## 已验证的闭环

```text
Task Card → Code/External 双轴 → Eligibility → Branch Point → Context
          → Source Roots → Stage 6 → Registry → Runner × N → Gate Result
          → Develop Decision
```

## 冻结时确立的原则（后续不得违反）

1. **没有代码任务 ≠ 必须找一个任务跑 develop。**
   `undetermined` 比伪造 `eligible` 更诚实。
2. **baseline 对账是发现历史漂移的手段** —— 「任务写着未完成，代码实际已完成」
   是真实存在的（`IN ()` 缺陷与 `T-015` 均为实证）。
3. **source scope 必须来自 Context**，Stage 6 不猜；多模块**逐 root 执行**，
   不得为方便扩大 scope。
4. **`exit 0` 不是 E2E 的核心证明**，链路中的结构性事实才是
   （仓根误用 / scope 合并 / scope 收窄都会在 `exit 0` 下发生）。
5. **不为让 E2E「成功」而修改 Task Card、开启 `--skip` 或实施业务代码。**
6. **Registry 是能力采用结果，不是能力发现机制。**
7. **真实使用暴露的问题作为新问题立案**，不为「完整性」主动继续设计。

## 本阶段最有价值的成果

不是测试数量（1157），而是**一套防止 AI 把系统越改越复杂的机制**：
契约冻结 · 机器守护 · Failure-Proof · 基线对账 · 证据优先于直觉。

（本轮内多次实测：受控实验推翻了「空格不加引号」的直觉；探针锚点未命中被
误读成「测试无区分力」；`git checkout` 无法还原 untracked 文件导致测试语义
被翻转 —— 这些纠正全部来自「先测量再断言」。）

## 之后的正确用法

让真实研发需求走完整主链：

```text
prepare → spec → dev-setup → develop → review → release
```

并在真实使用中观察问题。
