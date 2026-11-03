# MVP-0 后续：develop 提示词一致性核查与最小补强

- 日期: 2026-11-02
- 状态: **已验收（2026-11-02，用户裁定）** —— 验收记录见 `maintenance/MAINTENANCE-2026-11-02-mvp0-a1a2-delivery.md` §八（本文件为其证据来源，不另立验收文件）
- 性质: 只读核查 → 最小补强（不重构 workflow，不新增 Criterion，不改 P79/P102/P103）
- 实读文件: `workflows/develop.md` · `templates/runtime/runtime-develop.md` · `tools/gate-invoke.py` · `tools/contract-eval.py` · `cli/services/machine_calls.py`
- 基线 HEAD: `542a5ba` + MVP-0 A1/A2 未提交改动

---

## 0. 一个必须先说清的结构事实

develop 的提示词是**骨架化**的（P75 / `prompt_builder._skeletonize_runtime`）：提示词里只有 Phase 标题、每个 Phase 的首行要求、带 `<!-- @keep -->` 的行，以及一行 `Full runtime template: <path>` 指针。**Stage 6 的 Gate 契约与 Phase 4 的判定细则不在提示词正文里**，Agent 依指针读模板。

因此本轮核查分成两层，结论也分层给出：

- **P 层（提示词正文，Agent 首屏可见）**
- **T 层（runtime 模板正文，经指针可达，Agent 执行时的操作文本）**

实测（`PromptBuilder().build("develop")`，9,536 字符）关键字的 P 层命中：

| 关键字 | 在提示词正文 |
|---|---|
| `contract-eval` | ✅ 命中（Phase 4 @keep 行） |
| `Full runtime template` | ✅ 命中（指针） |
| `gate-invoke` / `gate-runner` / `--src` / `rejected-pre-spawn` / `card_scope` / `[PASSED]` | ❌ 均不命中 → 只在 T 层 |

这不是缺陷，是既有骨架化设计；本轮**不重构**它。但它决定了一条残留风险（见 §6）。

---

## 1. 原提示词逐项核查表

### A. Gate 调用约束

| # | 要求 | T 层原文 | 判定 |
|---|---|---|---|
| A1 | 必须通过 `tools/gate-invoke.py` | Stage 6："invoke the **validated entry**" + 代码块 `python3 ai-system/tools/gate-invoke.py <request.json>` | **已表达** |
| A2 | 禁止直调 `tools/gate-runner.py` | "Do **not** call `tools/gate-runner.py` directly: an unregistered `gate_set` reaches the Runner's empty-set branch and yields `{"decision":"pass","gates":[]}` with exit 0 — a silent false pass"；另有测试反向断言模板中不存在 `python3 ai-system/tools/gate-runner.py` | **已表达** |
| A3 | 正确 gate_set 与源码根 | JSON 示例 `"gate_set": "develop"`；src 规则完整（单/多模块表、不得空串、不得仓根、不得猜模块、"fail explicitly — do not widen"） | **已表达** |
| A4 | `rejected-pre-spawn` = 未执行、非通过 | **未出现该词**。exit `2` 行只覆盖"gate machinery did not complete"，拒绝输出的 JSON **没有** `decision` 字段，而模板未说明这一形态 | **缺口** |
| A5 | 不得自行构造 Runner Result / decision | 有 "do not build a summary structure (`passed_gates` / `failed_gates` / `gate_summary`)"、"do not interpret any gate's exit code, finding count or text output" | **已表达（本轮顺带强化"不得自造 decision"）** |
| A6 | 入口表述自洽 | 上文 "The Runner is the **only** gate entry point for this stage"，与下文 "invoke the validated entry / do not call gate-runner.py" **互斥** | **歧义（必须修）** |

### B. Criterion Evaluation 调用

| # | 要求 | 现状 | 判定 |
|---|---|---|---|
| B1 | Phase 2 按 Criterion 判定 | Phase 2 章节只到"persist the plan to: …"，**无任何判据求值指令**；`plan-exists` 判据只存在于 `workflows/develop.md` 前联 | **缺口** |
| B2 | Phase 3 完成真实 Gate 验证 | Stage 6 完整（gate-invoke + 只消费 exit + 记录 per-gate `execution_status`） | **已表达** |
| B3 | Phase 4 必须调用 `contract-eval.py` | Phase 4 @keep 行 + 完整章节 | **已表达** |
| B4 | `--src` 必须对应实际源码根 | Phase 4 命令示例**无 `--src`**。A2 后 Phase 4 判据是含 gate 腿的合取 → 缺 `--src` 必得 `source-scope-unresolved` → `undetermined` → **Phase 4 永远无法完成** | **阻断性缺口** |
| B5 | 无法确定源码根时不得静默省略并宣称完成 | Phase 3 有"fail explicitly — do not widen"；Phase 4 **无对应约束**，也未说明省略 `--src` 的后果 | **缺口** |

### C. 三态结果处理

| # | 要求 | 现状 | 判定 |
|---|---|---|---|
| C1 | `[PASSED]` / `[NOT-SATISFIED]` / `[UNDETERMINED]` 的语义 | 语义侧已完备（exit 0 = completed；exit 1 → 读审计记录 `verdict` 区分 `not-satisfied` / `undetermined`），但**三个标签名从未出现**，Agent 只能从 stdout 见到而不被告知对应关系 | **缺口（标签↔verdict 未建立）** |
| C2 | 不得仅据 exit code 推断 verdict | "On `exit 1` the verdict comes from the machine record, never from parsing stdout" | **已表达** |
| C3 | 不得把 Gate 失败/参数校验失败/未执行当作通过 | exit `1` / `2` 行覆盖失败；**参数校验失败（rejected-pre-spawn）未点名** | **缺口（与 A4 同一处）** |
| C4 | 不得把 stdout 当机器协议 | "stdout is human-facing prose, not a machine protocol" | **已表达（保持 P79 §5.2）** |

### D. Evidence 约束

| # | 要求 | 现状 | 判定 |
|---|---|---|---|
| D1 | 不得伪造/推断 evidence | "never invent ids or paths"；"no recorded verdict = not run" | **已表达（本轮补"不得推断 evidence"）** |
| D2 | 不得把 Agent 自述当完成证据 | "run the P79 judgment — never self-assess"；"`undetermined` … **not a pass**" | **已表达** |
| D3 | 不得用其他任务产物当证据 | 有 record 字段匹配检查（`project/change/task/phase/workflow` 不匹配 → 按 `undetermined`） | **已表达（本轮补一句显式禁令）** |
| D4 | 必须尊重 `card_scope` | **未提及** | **缺口** |
| D5 | `all-checkboxes` 必须按弱证据披露、不得等同 `code-work-axis` | **未提及** | **缺口** |

### E. Phase 1 缺口

| # | 要求 | 现状 | 判定 |
|---|---|---|---|
| E1 | 不得要求为 Phase 1 臆造产物/判据 | Phase 1 章节 = 加载清单 + 三道 STOP 门（plan gate / contradiction stop / investigation discipline），**无任何判据或产物要求** | **已满足** |
| E2 | `criterion-missing` / `undetermined` 保留原语义 | Phase 1 若被求值 → `criterion-missing` → `undetermined`；Phase 4 的未判定簇未把"criterion 问题"误归为完成 | **已满足** |

### 另两处事实性缺陷（非 A–E 条目，但会误导 Agent）

| 缺陷 | 原文 | 问题 |
|---|---|---|
| F1 | `<workspace>/metrics/by-machine/<machine-id>/contract-eval.jsonl` | `<workspace>` 未定义；易被读成"项目 workspace"，实际是持有 `workspaces/` 的根目录 |
| F2 | "Known limitation of the **frozen V1 criterion**: it asserts the report **file exists**" | A2 后 Phase 4 已不是"仅断言报告存在"，此句**已过时**，会让 Agent 以为判据只查报告文件 |

---

## 2. 确认的缺口（共 7 处，归并为 6 个补丁）

| 缺口 | 严重度 | 后果（若不管） |
|---|---|---|
| B4 命令缺 `--src` | **阻断** | Agent 严格照做 → Phase 4 恒为 `undetermined` → 永远无法完成（真实运行已验证） |
| A6 入口表述互斥 | 高 | Agent 可能选旧入口（`gate-runner.py`），旁路复活 |
| A4 / C3 未点名 `rejected-pre-spawn` | 高 | 拒绝形态的 JSON 无 `decision`，Agent 可能误判为"通过了只是没输出" |
| D4 / D5 `card_scope` 未定义 | 中 | 弱证据被当作强证据报告，且审计无法区分 |
| C1 三标签未建立对应 | 中 | 语义靠推断；exit 1 的两种状态可能被混淆 |
| F2 过时描述 | 中 | Agent 对判据内容的认知错误 |
| B1 Phase 2 无判据求值 | 中 | 与目标"只能据 contract-eval 判定报告阶段完成"不一致 |
| F1 `<workspace>` 未定义 | 低 | 记录路径可能解析错 |

---

## 3. 实际修改内容与理由

**只改一个文件**：`templates/runtime/runtime-develop.md`（+74 / −17）。`workflows/develop.md`、`tools/gate-invoke.py`、`tools/contract-eval.py`、`cli/services/machine_calls.py` **零改动**（Criterion SSOT 与实现均未触碰）。

| # | 位置 | 改动 | 理由 |
|---|---|---|---|
| 1 | Stage 6 首句 | "through the Gate Runner. The Runner is the **only** gate entry point" → "through the **validated entry** (`tools/gate-invoke.py`). That entry is the **only** gate entry point … the Runner itself is never invoked directly" | 消除 A6 互斥；保留"gate 选择/命令构造/阻断策略都在 Registry + gate-runner"的原句 |
| 2 | Stage 6 exit 表后 | 新增一段：拒绝请求**从未到达 Runner**，stdout 为 `{"tool":"gate-runner","classification":"rejected-pre-spawn",...}`（**无** `decision`、**无** `gates`），exit `2`；含义是 *未执行*，非通过、也非 Gate 结论；按 `diagnostics.reason`（未知集合另有 `legal`）修好后重跑；**never invent a `decision` to move on** | 闭合 A4 / C3 / A5 |
| 3 | Phase 2 落盘后 | 新增：计划落盘后跑一次 Phase 2 判据求值，要求 `completed`（exit `0`）才进 Phase 3；给出命令；说明该判据只断言"计划文件在声明路径上"（质量由用户批准决定）；明确 `[NOT-SATISFIED]` = 路径不对需重落盘、`[UNDETERMINED]` = 不可判需上报停止；并说明 Phase 2 **无 `--src`**（判据不涉 gate） | 闭合 B1 |
| 4 | Phase 4 命令块 | 追加 `--src <source-root> [--src <source-root> ...]`；说明 `--src` 可重复、取与 Stage 6 相同的源码根、多模块逐模块传 | 闭合 **B4（阻断）** |
| 5 | Phase 4 命令块后 | 新增：Phase 4 判据是**含 gate 腿的合取**，省略 `--src` 不是"跳过一项检查"，而是让 verdict 变 `undetermined`（`source-scope-unresolved`）；源码根无法解析时**不得**丢掉 `--src` 再宣称完成 | 闭合 B5 |
| 6 | Phase 4 exit 表后 | 新增三行：`[PASSED]` = `completed`、`[NOT-SATISFIED]` = 判据未满足、`[UNDETERMINED]` = 不可判；仅作记录交叉核对，机器事实源仍是审计记录，**exit code 本身不决定 verdict**（`1` 同时覆盖两种非完成） | 闭合 C1（且不新增第二机器协议） |
| 7 | Phase 4 记录路径 | `<workspace>` → `<workspace-root>`，并注明 = 持有 `workspaces/` 的目录（即下方片段打印的值），**不是**项目 workspace | 闭合 F1 |
| 8 | Phase 4 `undetermined` 条目 | 扩写为"输入或源码根不可解析 / criterion 或卡片问题 / gate 机器未完成 / 记录写不进去" | 与 A2 新增证据类型对齐 |
| 9 | Phase 4 判据描述段 | "frozen V1 criterion: 仅断言报告文件存在" → "判据实为三腿合取（报告存在 ∧ 卡 Code Work 无待办 ∧ gate 集通过），**形态单一来源在 `tools/contract-eval.py → _CRITERIA`，逻辑不在此复述**"；新增 `card_scope` 两值语义（`code-work-axis` 强 / `all-checkboxes` 弱，须按弱证据披露、不得等同）；保留原有"报告可能是早前运行产生的"限制原文 | 闭合 F2 + D4 + D5；**不复制判定逻辑**（只指向 SSOT） |
| 10 | Phase 4 判据描述段末 | "Do not invent or infer evidence of any kind, and never offer another task's artifacts as this task's evidence." | 闭合 D1 / D3 的显式表述 |

**刻意不做**：不改 `workflows/develop.md`（Criterion SSOT 未动）；不新增/改变 Criterion；不动 Phase 1；不复制 `contract-eval` 的判定实现；不改 P79/P102/P103；不新增状态存储；不重构 workflow；不为本任务扩大提示词预算。

---

## 4. 修改前后预算对比

| 指标 | 修改前 | 修改后 | 变化 |
|---|---|---|---|
| develop 提示词长度 | 9,536 | **9,536** | **0** |
| 预算上限（`test_services.PROMPT_BUDGET`） | 9,600 | 9,600 | 未动 |
| 余量 | 64 | **64** | 0 |
| develop runtime 模板行数 | 505 | 555 | +50 |
| release / prepare 提示词 | 9,049 / 9,136 | 9,049 / 9,136 | 0 |

**为什么提示词长度零变化**：所有补丁都落在**非 `@keep` 区域**，属骨架化时被丢弃的正文；Agent 经 `Full runtime template: <path>` 指针读取。因此本任务**未消耗提示词预算**，也未触碰任何 `@keep` 行。

（这也说明：`golden/develop.txt` 无需更新，实测 `prompt-golden` 6/6 一致。）

---

## 5. 测试结果

| 项目 | 结果 |
|---|---|
| 全量单测（repo 腿） | **1549 / OK** |
| `test_develop_phase4_eval_wiring`（Phase 4 接线守卫） | **8 / OK** |
| `test_develop_gate_integration`（Stage 6 接入守卫，含反向断言"模板中不得再有直调 Runner 命令行"） | **27 / OK** |
| `test_services`（develop 预算钉住） | **OK**（9,536 < 9,600） |
| `prompt-golden` | **6/6 一致**（提示词未变） |
| `prompt-metrics` prefix stability | **16/16** |
| `check.py` | **PASS 0 error / 2 warning**（基线） |
| `repo-lint` | 0 BLOCKER / 0 ERROR / **185 warning（baseline 199，new 0）** |
| `path-audit` | **0 broken** |

**冲突检查**（本文档 §四要求）：

- 未新增审批门：补丁 3 的求值发生在**用户批准计划并落盘之后**，不产生新的确认往返。
- 未越 Stage 边界：Phase 2 求值失败 → 停（不进入 Phase 3），与既有 "Wait for confirmation" 语义一致。
- 未与 STOP 规则冲突：Phase 4 新增的"源码根不可解析 → 停"，与 Phase 1 的 `Contradiction Stop` / `Failure Handling` 同族（缺信息即停，不自行补全）。
- **UNDETERMINED 不会被当完成**：Phase 4 @keep 行（提示词层）已钉"missing evidence, or `undetermined` must never be reported as `completed`"；T 层新增三标签对应 + `undetermined` 条目扩写，双层一致。

---

## 6. 残留风险（1 项，需用户裁定）

**Phase 2 判据求值只有 T 层指令，没有 P 层（提示词正文）强化。**

- 事实：Phase 2 的骨架行只有标题 + "Output:"；新增的求值段落落在非 `@keep` 正文，Agent 需打开模板才看到。
- 对比：Phase 4 有 4 条 `@keep` 行直接在提示词里，因此约束强度明显高于 Phase 2。
- 若要给 Phase 2 加一条 `@keep` 行：约 +120 字符 → 提示词 9,656 > 9,600，**违反本任务"不为本任务扩大提示词预算"**，故未做。
- 可选处置（需裁定）：① 接受现状（Phase 2 判据靠模板纪律）；② 在预算内腾挪（压缩 `@keep` 文案约 120 字符）后加一行；③ 本季度回顾重议 P75 骨架化口径。

**另需说明**：A1 的旁路封堵仍是"文档化路径"层面 —— Agent 若能绕过 `gate-invoke.py` 直接执行 `gate-runner.py`，模板禁令是唯一拦截。这与 MVP-0 交付报告的 §六-3 风险同源，本轮未改变其性质。

---

## 7. 结论

- A–E 全部核查完毕：**14 项已表达/已满足，7 处缺口**。
- 其中 **1 处阻断性缺口**（Phase 4 缺 `--src` → 判定恒为 `undetermined`）已修复；其余 6 处为歧义/缺失的表述补强。
- 补丁全部为**最小语义补强**，未新增 Criterion、未复制判定逻辑、未改契约、未动 Phase 1、未消耗提示词预算。
- 全部门禁与 1549 例单测通过。

**等待审查。未启动 B/C/D；未关闭 ISSUE-20261030-01 或 MAINT-10-29 的 R1/S2。**
