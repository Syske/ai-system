# MVP-0 交付报告 — A1 / A2（D-1 授权实施）

- 日期: 2026-11-02
- 授权来源: 用户 D-1 裁定「将完成可判定（方案 A）立为 AIC MVP-0 并授权实施」
- 范围: **仅 A1 + A2**。B / C / D 未启动，未获授权。
- 基线 HEAD: `542a5bae1220053a9271772bb58fbb2314a1b0d8`
- 实施性质: 生产路径接线 + 判据扩展 + 数据补齐 + 测试与验收。**未新建状态存储、未引入第二个状态写面、未修改 P79 冻结契约。**

---

## 一、实施结果

| 批次 | 内容 | 结果 |
|---|---|---|
| **A1** | `machine_calls` 接入真实生产路径（经 `tools/gate-invoke.py`）· 封堵 `gate_set` 校验旁路 · 未注册 gate_set 不得返回虚假 pass · 已有合法调用不受影响 | **完成** |
| **A2** | 判据形态 1→3 · develop Phase 2/3/4 Criterion 补齐 · Criterion↔Evidence 映射 · 实际完成判定验证（含强制反例） | **完成（Phase 1 判据为已声明缺口，见 §六）** |

### A1 · 旁路封堵

**问题复现（实施前已实测两次）**：`gate-runner.py`（V1 冻结）对缺失/未注册 `gate_set` 走内部默认值；Registry 无该条目时迭代空集，产出 `{"decision":"pass","gates":[]}` + `exit 0`。而 `runtime-develop.md` 过去文档化的是**直调** `gate-runner.py`，因此一个拼错的 gate_set 会得到**静默假通过**。

**处置**：新增校验入口 `tools/gate-invoke.py`，spawn 之前经 `cli/services/machine_calls.invoke_gate_runner`（P102-P1）校验 `gate_set`；拒绝时**不启动 Runner**、不产出 Runner Result。`runtime-develop.md` 的文档化调用改为该入口。

**为什么不改 `gate-runner.py`**：Runner Contract V1（P79 附八）冻结，改动即越界。A1 改的是**调用方**，冻结工具 `git diff` 为零（见 §五）。

实测（真实请求，`gate_set=develop`，`src=projects/knowledge-api/knowledge-web/src`）：

```
decision: pass
  format-check     executed  check  not-applicable
  comment-lint     executed  check  passed   (parser: tree-sitter, mode: diff)
  format-jdt-c2    executed  check  not-applicable
exit=0
```

未注册/空/类型错误 `gate_set` 实测：`classification=rejected-pre-spawn`、`exit 2`、零 spawn、输出**无** `runner`/`decision`/`gates` 键（不可能被读作 Gate 结论）。

### A2 · 判据扩展与数据补齐

**三种判据形态**（由"逐字闭合集合"识别，模式沿用 V1 的 `KNOWN_CRITERION` 写法，仅基数从 1 增至 4 条文本 / 3 种形态）：

| 形态 | 回答的问题 | 失败证据 |
|---|---|---|
| `artifact-exists` | 声明的产物是否在其声明路径上 | `<kind>-missing` |
| `card-complete` | Task Card 的 Code Work 是否无待办 | `card-incomplete` / `card-undetermined` |
| `gate-set-clean` | Registry gate 集是否对该任务的源码根通过 | `gate-blocked` / `gate-not-executed` |
| `completion-evidence` | 上述三者**合取** —— 任务完成问题本身 | 首个失败腿的证据 |

**develop 四阶段 Criterion**：

| Phase | Criterion | 状态 |
|---|---|---|
| 1 Resolve Development Context | **无**（显式声明为已知缺口，见 §六） | 缺口 |
| 2 Planning | `Plan for <task> exists (...tasks/plans/<task>-plan.md)` | 新增 |
| 3 Invoke Implement Skill | `develop gate set passes for the task's source roots (...)` | 新增 |
| 4 Completion | 报告存在 **∧** 卡 Code Work 无待办 **∧** gate 集通过 | 由"仅报告存在"**扩宽为合取** |

Phase 4 的**行为语义变化**必须显式声明：V1 认为「Completion Report 存在 = 完成」；MVP-0 认为三者齐备才算完成。这正是 ISSUE-20261030-01 指出的可伪造形态（只有报告时，什么都没发生也能"完成"）。

---

## 二、实际修改文件

**新增（3）**

| 文件 | 作用 |
|---|---|
| `tools/gate-invoke.py` | Gate Runner 校验入口（A1 生产路径） |
| `cli/tests/test_gate_invoke.py` | A1 验收（12 例） |
| `cli/tests/test_completion_evidence.py` | A2 验收 + 强制反例（25 例） |

**修改（10）**

| 文件 | 改动 |
|---|---|
| `tools/contract-eval.py` | 判据注册表（1→4 条文本 / 3 形态）· 三腿判定 · `--src` 输入 · 卡分段独立实现（见 §六-2） |
| `workflows/develop.md` | Phase 2/3 新增 `pass_criterion`；Phase 4 由"报告存在"扩宽为三腿合取；Phase 1 无判据的显式说明 |
| `templates/runtime/runtime-develop.md` | Stage 6 文档化调用改为 `gate-invoke.py` + 旁路说明 |
| `cli/services/machine_calls.py` | `invoke_contract_eval(..., srcs=None)` 透传 `--src`（函数签名属 P102 明示非冻结面） |
| `cli/tests/test_contract_eval.py` | 适配新语义与注册表；新增 Phase 1 缺口断言、判据漂移断言 |
| `cli/tests/test_develop_gate_integration.py` | T2 改为断言校验入口；新增反向断言「模板中不得再有直调 Runner 命令行」 |
| `cli/tests/test_services.py` | `PROMPT_BUDGET` 9300→9600 且**把 develop 纳入钉住集合**（此前 develop 无体积约束） |
| `cli/tests/golden/prompts/develop.txt` | 基线更新（差异恰为 3 行 Criterion 单元格，人工审阅后 `--update`） |
| `tools/README.md` | 新增 `gate-invoke.py` 条目；`contract-eval.py` 条目更新为 3 形态 + Phase 4 合取 |
| `reports/README.md` | 本报告索引登记 |

---

## 三、Criterion ↔ Evidence 对照

| Criterion（前联逐字） | 形态 | 决定性 evidence | 判定 |
|---|---|---|---|
| `Completion Report for <task> exists (...)` *(V1 历史文本，仍注册)* | `artifact-exists` | `report-found` / `report-missing` | completed / not-satisfied |
| `Plan for <task> exists (...)` | `artifact-exists` | `plan-found` / `plan-missing` | completed / not-satisfied |
| `develop gate set passes for the task's source roots (...)` | `gate-set-clean` | `gate-passed` / `gate-blocked` / `gate-not-executed` | completed / not-satisfied / undetermined |
| `Completion evidence for <task> is complete: ...` | `completion-evidence` | `completion-evidence-found`（附 `card_scope`）/ 首个失败腿 | completed / not-satisfied / undetermined |

**Task Card 判定的证据强度分级**（写进 evidence 的 `card_scope`，审计可分辨）：

| 卡片形态 | 判定 | `card_scope` |
|---|---|---|
| 有轴标记、Code Work 有已勾条目且无待办 | completed | `code-work-axis` |
| 有轴标记、有 Code Work 待办 | not-satisfied | `code-work-axis` |
| 有轴标记、轴内一条条目都没有 | undetermined | — |
| 无轴标记、全卡无待办 | completed（**弱证据**） | `all-checkboxes` |
| 无轴标记、存在待办 | undetermined | — |

**未变更**：三态 verdict、audit JSONL 记录 schema（9 键，与历史 15 条记录逐键相同）、criterion SSOT（判据只来自 frontmatter，调用方无参数可注入 —— 有测试断言 `--criterion` 不被接受）、stdout 仍是"人读行、非机器协议"。

---

## 四、测试与反例证据

### 4.1 自动化

| 套件 | 数量 | 结果 |
|---|---|---|
| `cli/tests/test_gate_invoke.py`（A1） | 12 | **OK** |
| `cli/tests/test_completion_evidence.py`（A2 + 反例） | 25 | **OK** |
| `cli/tests/test_contract_eval.py`（V1 性质 + 新语义） | 41 | **OK** |
| 全量 repo 腿 | **1549** | **OK** |

**强制反例**（D-1 §4 点名要求）——`test_completion_evidence.py::CounterExampleTests`：

| 场景 | 断言 |
|---|---|
| Agent 声称完成，`completion-reports` 不存在 | `not-satisfied` / `report-missing`，**不是** completed |
| 任务卡未勾选 | `not-satisfied` / `card-incomplete`（`pending=1`） |
| 验证证据缺失（未提供源码根） | `undetermined` / `source-scope-unresolved` |
| 验证证据缺失（gate 阻段） | `not-satisfied` / `gate-blocked` |
| 验证证据缺失（gate 机器本身失败） | `undetermined` / `gate-not-executed` |
| 非法 gate_set | `undetermined` / `gate-not-executed`（永不 completed） |
| 三者同时缺失 | **永不 completed**（`test_claim_with_no_evidence_at_all_is_not_completed`） |
| 证据不一致（证据属别的任务） | `undetermined` / `task-card-missing` |

### 4.2 真实运行双向验证（D-1 与 ISSUE-20261030-01 共同要求）

在**真实 workspace / 真实任务卡 / 真实仓库源码**上执行（写入仅为 contract-eval 自身审计 JSONL）：

| # | 真实对象 | 期望 | 实测 | exit |
|---|---|---|---|---|
| 1 | `storage…/T-031` | 缺产物 → 被检出 | `[NOT-SATISFIED] report-missing` | 1 |
| 2 | `storage…/T-016` | 卡不可判 → 不得放行 | `[UNDETERMINED] card-undetermined` | 1 |
| 3 | `storage…/T-030`（无 `--src`） | 缺验证证据 → 不得放行 | `[UNDETERMINED] source-scope-unresolved` | 1 |
| 4 | `storage…/T-030` + 真实 `--src` | **有产物 → 放行** | `[PASSED] completion-evidence-found` | **0** |
| 5 | `storage…/T-030` Phase 2 | plan 正例 | `[PASSED] plan-found` | 0 |
| 6 | `storage…/T-016` Phase 2 | plan 反例 | `[NOT-SATISFIED] plan-missing` | 1 |
| 7 | `storage…/T-030` Phase 3 + 真实 `--src` | gate 正例 | `[PASSED] gate-passed` | 0 |

第 4 项的 gate 腿是**真实执行**：`format-check` not-applicable / `comment-lint` passed（tree-sitter，diff 模式）/ `format-jdt-c2` not-applicable → `decision: pass`。

---

## 五、P79 / P102 / P103 兼容性检查

| 契约面 | 检查方式 | 结果 |
|---|---|---|
| P79 冻结工具 | `git diff tools/gate-runner.py tools/gate-template.py tools/checks/phase_contract.py` | **零改动** |
| P79 Result/Execution/Runner/Interpreter 契约 | 上述零 diff + `test_gate_runner*.py` 全绿 | 未触碰 |
| P79 三态 verdict | `test_contract_eval` 的 `PREFIX`/verdict 断言 | 未变更 |
| P79 audit JSONL | 与历史 15 条记录**逐键比对**（9 键） | **schema 一致** |
| P79 判据 SSOT | `test_criterion_comes_from_the_workflow_not_the_caller` + `--criterion` 被拒 | 保持 |
| P102-P1 契约 | `cli/tests/test_machine_calls.py`（21 例） | **OK** |
| P102「不落盘」边界 | `test_gate_invoke::test_no_persistence` + 未建 `runs/` | 保持 |
| P102 函数签名非冻结面 | `invoke_contract_eval` 仅**追加**可选 `srcs`（默认 `None`，既有调用不变） | 兼容 |
| P103 通知契约 | `test_ai_notify.py` + `test_p103_notify_trigger.py` | **OK**（未触碰） |
| 不新增状态存储 | 无 `runs/`、无 task 表、无 status 字段写入 | 满足 |
| 无第二状态写面 | 唯一写方仍是 `contract-eval` 的 append-only JSONL | 满足 |

**综合**：P79/P102/P103 既有批准范围**未被扩大**；本次扩宽的是 `contract-eval` 的**已识别判据集合**（V1 明确把"其他 phase 的判据"排除在 V1 之外，本次由 D-1 显式授权），属授权范围内的能力扩展，不是冻结契约修改。

---

## 六、未解决问题（3 项，需用户裁定或后续批次）

### 1. develop Phase 1 无判据（已声明缺口，未臆造）

Phase 1「Resolve Development Context」是只读上下文加载 + 三道 STOP 门（plan gate / contradiction stop / investigation discipline），**不产出任何产物**，也没有可观测量。给它写判据只能编造一个交付物 —— 那正是本次要消除的失败模式。

处置：不加判据，在 `workflows/develop.md` 就地注明原因，测试 `test_phase_1_has_no_criterion_by_design` 钉住（Phase 1 判定为 `criterion-missing` → `undetermined`）。

**需裁定**：接受 Phase 1 为不可机判（推荐），还是要求构造一个可观测量（代价：需要改 workflow 契约，L3）。

### 2. Task Card 完成判定不得复用 `checks/task_card._axis_section`（已就地解决，但根因仍在）

实测发现：`_axis_section()` 把 Markdown 标题算作终止边界，而真实卡片的 Code Work 轴**内部**就用子标题分组（T-030 有 `### knowledge-api` / `### resource-manager`）。对「是否具备 develop 资格」这问题它是保守的；对**完成判定**却是**假通过**：子标题之后的未勾选条目会变得不可见。

处置：`contract-eval` 用自有的 `_card_axis_counts()`（子标题不终止），并写明分歧理由；`task_card.py` **未改**（冻结判定模型 + P96 基线）。测试 `CardBoundaryTests` 钉住该假通过路径。

**需裁定**：是否在后续批次统一 `task_card.py` 的边界口径（代价：影响 develop 资格判定与 P96 基线，属独立变更）。

### 3. 提示词体积 +236 字符（已披露）

develop 提示词 8904 → 9536（预算 9300 → 9600）。判据文本是 Phase Contract 的一部分，必须对 Agent 可见。同时把 develop **纳入**体积钉住集合（此前只有 release/prepare 被约束，develop 超限无声 —— 与 2026-10-26 prepare 超限无覆盖同一根因）。

**需裁定**：接受 9600（推荐），或在 P75 下重新议定预算口径。

### 附：真实数据暴露的结构性事实（供后续批次参考，本轮不处理）

- 180 张活卡中仅 **3** 张带 `Code Work 轴` 标记，**103** 张「全已勾选但无标记」→ 弱证据路径 `all-checkboxes` 是必需的（否则这 103 张永久无法放行）。本轮已实现并分级披露。
- `contract-eval` 审计 JSONL 在本次运行前只有 6 条（末条 2026-09-30）。本次新增 6 条 —— **这是该判定器第一次被在真实任务上连续使用**。

---

## 七、全部门禁结果

| 门禁 | 结果 |
|---|---|
| 全量单测（repo 腿） | **1549 / OK** |
| `check.py` | **PASS 0 error / 2 warning**（基线 2 warning：开放提案 + open action items） |
| `repo-lint.py` | BLOCKERS 0 / ERRORS 0 / **WARNINGS 185**（baseline 199，**new 0**；绝对值下降 14 = 新增代码注释均按中文规范书写） |
| `path-audit.py` | **0 broken** |
| `prompt-golden.py` | **6/6 一致** |
| `prompt-metrics.py` | **prefix_stable 16/16** |
| `quick-check.py` | verdict **OK**，findings 0 |
| 依赖图 | real cycles 0（未变） |

---

## 八、MVP-0 最终验收状态（本批次的权威验收记录）

**最终结论：已验收（2026-11-02，用户裁定）。**

本报告是 **MVP-0 A1+A2 批次的唯一验收记录**；下游阶段不另立验收文件，只在本节关联引用（避免重复 SSOT）。

| 验收对象 | 状态 |
|---|---|
| **A1** 判定链路接入 + 非法 `gate_set` 旁路封堵 | **已验收** |
| **A2** Criterion 补齐 + 完成判定（3 形态 / Phase 4 三腿合取） | **已验收** |
| 真实 develop 工作流验证 | **已验收（PASS WITH GAPS）** —— 核心判定链路通过，验证缺口保留 |
| **R1** 真实 context 预算守卫修复 | **已验收** |
| **R2** develop 提示词等义压缩 | **已验收** |
| MVP-0 **B / C / D** | **未启动**（未因本次验收推导为已授权） |
| **D-2** `run_id` 归属 | **未裁定** |

**最终预算与门禁（验收时实测）**：上限 **9600（未变）** · 最坏场景 **9507** · 最小余量 **93** · 全量测试 **1551 OK** · `check.py` **PASS 0 error / 2 warning** · Golden **6/6** · Prefix **16/16**。

### 8.1 证据链（可追溯）

| 阶段 | 记录 |
|---|---|
| A1 / A2 实施与验收 | **本报告** §一–§七 |
| 真实 develop 运行验证 | `maintenance/MAINTENANCE-2026-11-02-mvp0-develop-live-verify.md` · `logs/develop-live-verify-20261102-145344.md` |
| 提示词一致性核查与补强 | `maintenance/MAINTENANCE-2026-11-02-mvp0-prompt-consistency.md` · `logs/aic-mvp0-prompt-check-20261102-144015.md` |
| **R1** 预算守卫（测量口径） | `maintenance/MAINTENANCE-2026-11-02-mvp0-r1-budget-guard.md` · `logs/mvp0-r1-budget-guard-20261102-151158.md` |
| **R2** 等义压缩 + 定点核实 | `maintenance/MAINTENANCE-2026-11-02-mvp0-r2-compression.md`（含 §11 定点核实）· `logs/mvp0-r2-compression-20261102-152531.md` · `logs/mvp0-r2-spot-verify-20261102-153253.md` |
| 判定器审计记录（机器事实） | `<workspace>/metrics/by-machine/<machine-id>/contract-eval.jsonl`（A1/A2 验证期新增 18 条） |
| 实施期运行日志 | `logs/aic-mvp0-20261102-141450.md` |

### 8.2 授权验收条目对照（D-1 §4）

| 授权要求 | 证据 |
|---|---|
| 接入 `machine_calls` | `gate-invoke.py` → `machine_calls.invoke_gate_runner`，真实 gate 运行通过 |
| 封堵 gate_set 校验旁路 | 模板反向断言（无直调命令行）+ 未注册 gate_set 实测 exit 2、零 spawn |
| 未注册 gate_set 不能返回虚假 pass | `test_unknown_gate_set_never_passes` / `test_no_spawn_on_rejected_gate_set` / `test_rejection_is_not_a_runner_result` |
| 已有合法调用不受影响 | 真实 `develop` 请求与直调 Runner **逐字节一致**、exit 一致 |
| 三种 Criterion 形态 | 3 形态 4 条注册文本 + `test_three_shapes_are_the_authorized_set` |
| develop 四 phase Criterion 补齐 | Phase 2/3/4 已补；Phase 1 为已声明缺口（§六-1） |
| Criterion ↔ Evidence 明确映射 | §三 表 + `test_criterion_to_evidence_mapping_is_complete` |
| 实际完成判定 | 真实运行 7 项（§4.2），含正例放行与四类失败检出 |
| 强制反例 | 8 个反例场景（§4.1），全部永不 completed |

### 8.3 遗留风险（仍开放，5 项）

| # | 风险 | 状态 / 说明 | 出处 |
|---|---|---|---|
| 1 | **Runtime Template 机械加载证据不足** | P 层只有指针；只做到“指令被遵循”的行为证据，“文件被打开”无机械证据 | `mvp0-develop-live-verify` §1.1 |
| 2 | **Agent 仍可能绕过 `gate-invoke.py`** | 模板禁令是唯一拦截，非 OS 级强制 | 同上 §3；`mvp0-prompt-consistency` §6 |
| 3 | **真实编码链路及 `format-jdt-c2 --changed` 未验证** | 干净仓下该门为 `not-applicable`；Phase 3 编码动作未执行 | `mvp0-develop-live-verify` §0 / `mvp0-r2-compression` §8 |
| 4 | **病态长输入预算覆盖不足** | 基线取“实测最长 project id + 典型 Task/Issue id”；超长多行输入未覆盖，`prepare` 余量 239 最脆 | `mvp0-r1-budget-guard` §7 · `mvp0-r2-compression` §8 |
| 5 | **develop 最坏场景预算余量仅 93** | 下次向 Phase Contract 增补判据文本会再次贴顶（单点上限，未分级） | `mvp0-r2-compression` §8–§9 |

### 8.4 明确不关闭 / 不启动（用户裁定 2026-11-02）

| 项 | 状态 |
|---|---|
| **ISSUE-20261030-01**（develop 宣称完成但未执行 Phase 4） | **暂不关闭** —— 本轮证据已备，关闭时机由用户另行裁定 |
| **MAINT-10-29 R1 / S2**（Phase 4 接线 / `runtime-develop.md:280` 改道） | **暂不关闭** —— A1 已消解 S2 旁路、A2 已落地判据，但“生产 runtime 是否真的调用”仍需真实编码运行取证 |
| **MVP-0 B / C / D** | **未启动**（本轮授权不推导为已授权） |
| **D-2 `run_id` 归属** | **未裁定**（P102 范围扩展 vs 新提案，二选一未定） |
| §六 的 3 项未决（Phase 1 判据口径 / `task_card` 边界口径 / 提示词预算口径） | **保留待裁定**（建议并入季度回顾） |

本批次结束后，**未新立任何 P 提案或 ISSUE**，未新建状态机 / 状态存储 / 事件写入机制。
