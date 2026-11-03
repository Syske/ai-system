# R2 交付报告 — Develop Prompt 等义压缩

- 日期: 2026-11-02
- 状态: **已验收（2026-11-02，用户裁定）** —— 验收记录见 `maintenance/MAINTENANCE-2026-11-02-mvp0-a1a2-delivery.md` §八（本文件为其证据来源，不另立验收文件）
- 授权: 用户「R2：Develop Prompt 等义压缩实施授权」（R1 已验收）
- 目标: 解决 develop 在真实 context 下超 9,600 预算的问题
- 结果: **达成**。真实最坏场景 9,651 → **9,507**（减少 **144** 字符，要求 ≥120；上限 9,531）
- 变更文件: `workflows/develop.md`（正文）、`templates/runtime/runtime-develop.md`（1 行 @keep）、`cli/tests/golden/prompts/develop.txt`（基线随动）

---

## 1. 修改文件及 diff

### 1.1 `workflows/develop.md`（正文 4 处，**frontmatter 零改动**）

```diff
 ## Preconditions
 ...
-Precondition handling — do NOT improvise around a missing precondition:
-
-- Missing Dev Setup (workspace has no `contexts/`, or `.aic-state.yaml` shows no
-  dev-setup run): run the `dev-setup` workflow first (previous main-chain stage),
-  then continue `develop`. Never fabricate Project/Workspace Context and never
-  skip the stage, even when the request said "develop".
+Never improvise around a missing precondition. Missing Dev Setup (no `contexts/`,
+or no dev-setup run in `.aic-state.yaml`) → run `dev-setup` first (it is the
+previous main-chain stage), then continue. Never fabricate Project/Workspace
+Context; never skip the stage, even when the request said "develop".
 
 ## Inputs
 ...
 ## Context
-Load in this order, only what the task requires:
-
-- Task Card → Specification → Contracts → Applied Standards
-- Modules and tests related to the task
+Load in this order, only what the task requires: Task Card → Specification →
+Contracts → Applied Standards, then related modules and tests.
 
 ## Outputs
 ...
-  updated Workspace Context → `workspaces/<project-id>/contexts/`;
+  Workspace Context → `workspaces/<project-id>/contexts/`;
 
 ## Exit Criteria
 ...
-Change levels are defined in governance/AI_OPERATING_RULES.md (Change Control).
+Change levels: governance/AI_OPERATING_RULES.md (Change Control).
```

### 1.2 `templates/runtime/runtime-develop.md`（Phase 2 一行 @keep）

```diff
-Wait for confirmation. Present the confirmation request in the system language (config/menu.yaml → locale). The plan confirmation includes the method-granularity design summary: AI self-checks the plan against the P49 checklists (return-granularity / non-necessary entities) first, then presents. <!-- @keep -->
+Wait for confirmation. Request it in the system language (config/menu.yaml → locale), including the method-granularity design summary; self-check that summary against the P49 checklists (return granularity / non-necessary entities) before presenting. <!-- @keep -->
```

### 1.3 `cli/tests/golden/prompts/develop.txt`（基线随动，`--update` 前已人工审阅 diff）

`git diff --stat`：`12 insertions(+), 16 deletions(-)`。**其余 5 条 golden 重写后内容不变**（`git diff` 中只有 develop.txt）。

### 1.4 未改动

`tools/contract-eval.py`（Criterion SSOT 来源）· `tools/gate-invoke.py` · `cli/services/prompt_builder.py`（骨架化机制）· `cli/services/machine_calls.py` · `workflows/` 其他 15 份 · `templates/runtime/` 其他模板 · P79/P102/P103 相关全部文件 · develop frontmatter（`pass_criterion` 三条与 `_CRITERIA` 逐字一致，见 §6）。

---

## 2. 压缩前后最终**渲染**长度

（口径：`PromptBuilder().build("develop", context)`；非模板源文件字符数）

| 场景 | R1（压缩前） | R2（压缩后） | 减少 | 对 9,600 |
|---|---|---|---|---|
| 空 context | 9,536 | **9,392** | **144** | +208 |
| Project ID | 9,603 | **9,459** | **144** | +141 |
| Project ID + Task ID | 9,618 | **9,474** | **144** | +126 |
| **三项输入（最坏）** | **9,651** | **9,507** | **144** | **+93** |

**判定**：最坏真实场景 **9,507 ≤ 9,531** ✅；减少 **144 ≥ 120** ✅；全场景 **< 9,600** ✅。

---

## 3. 四种 develop context 的预算余量

| 场景 | 余量 |
|---|---|
| 空 context | **+208** |
| Project ID | **+141** |
| Project ID + Task ID | **+126** |
| 三项输入（最坏） | **+93** |

（R1 时最坏场景为 **−51**，即越界 51。）

---

## 4. 其他 workflow 的预算结果（R1 守卫，无回归）

| workflow | 场景 | R1 | R2 | 对 9,600 |
|---|---|---|---|---|
| release | 全部已声明输入 | 9,160 | **9,160**（未变） | +440 |
| prepare | 全部已声明输入 | 9,360* | **9,361** | +239 |
| code-review | 全部已声明输入 | 8,468 | **8,468**（未变） | +1,132 |

\* R1 探索脚本用的示例路径比测试常量短 1 字符（`workspaces/<p>/temp/req.md` 26 → 9,361；24 → 9,359）。**差值来自取样字符串，不是回归**；本轮未触碰这三个 workflow 的任何文件，`test_other_workflows_prompt_budget_real_contexts` 实测 **OK**。

---

## 5. 实际压缩字符数的计算依据

**不依据模板源文件字符数**。计算方式：

1. 逐条记录每次改动的 `len(old) − len(new)`；
2. 用 `PromptBuilder` 实测**渲染后**长度（4 场景各 1 次，压缩前后各一轮）；
3. 两者必须相等才算成立 —— 实测 **逐项吻合**：源 delta 合计 144 = 渲染 delta 144（4 个场景全部 144）。

原因（可验证的机制事实）：`workflow` 正文在去除 frontmatter 后**逐字进入提示词**，`@keep` 行也逐字进入骨架；本轮的 5 处改动全部位于这两类"逐字进入"的文本中，因此源 delta ≡ 渲染 delta。

| # | 位置 | 源 delta | 渲染 delta |
|---|---|---|---|
| 1 | `develop.md` · Preconditions 处置段 | 66 | 66 |
| 2 | `develop.md` · Context（列表并为一句） | 10 | 10 |
| 3 | `develop.md` · Exit Criteria 变更等级指针 | 14 | 14 |
| 4 | `develop.md` · Outputs Location 去赘词（"updated "） | 8 | 8 |
| 5 | `runtime-develop.md` · Phase 2 确认行（@keep） | 46 | 46 |
| | **合计** | **144** | **144（实测）** |

---

## 6. 关键约束逐项语义保持对照

### 6.1 §三 禁止压缩项（**9 项**约束；下表按 **11 行**取证 —— ① Criterion 与 ② Evidence 各拆 2 行，便于分别出证）

| # | 约束 | 层 | 证据（现存原文/断言） |
|---|---|---|---|
| ① | Criterion 判定逻辑及其唯一来源 | P | `Verdict semantics stay single-sourced in P79 Contract Evaluator V1…` ✅ |
| ① | Criterion 文本本身 | P/T | 三条 `pass_criterion` 与 `contract-eval._CRITERIA` **逐字一致**（脚本比对 3/3 True）；Phase Contract 表行未变（golden diff 无该区段） |
| ② | Evidence 要求 | P | `missing evidence, or \`undetermined\` must never be reported as \`completed\`` ✅ |
| ② | 证据可信度边界 | P | `no recorded verdict = not run` ✅ |
| ③ | `gate-invoke.py` 唯一入口 | P + T | P：`exactly as this Phase's full section specifies`；T：`Do **not** call tools/gate-runner.py directly`（折行归一后匹配）✅ |
| ④ | `rejected-pre-spawn` 语义 | T | 段落原文保留（"never reaches the Runner… **no** `decision`… exit `2`… *not executed*"）✅ |
| ⑤ | Phase 2 失败即停止 | T | `` `[NOT-SATISFIED]` means the plan is not at the declared path… `[UNDETERMINED]` … stop `` ✅ |
| ⑥ | Phase 4 三腿合取 | P + T | P：判据首句 `Completion evidence for <task> is complete`；T：三腿 + `_CRITERIA` 指向 ✅ |
| ⑦ | `--src` 必须完整传递 | T | `` `--src` is **repeatable** `` + 多模块逐根 + 不可省略后宣称完成 ✅ |
| ⑧ | `PASSED / NOT-SATISFIED / UNDETERMINED` 三态语义 | T | `` `[NOT-SATISFIED]` = criterion not met `` ✅（P 层从未含标签名，与本轮无关，非回归） |
| ⑨ | 不得推断 / 伪造 / 挪用其他任务证据 | T | `Do not invent or infer evidence of any kind, and never offer another task's artifacts…` ✅ |

### 6.2 本轮改动点的语义逐项对照

| 改动 | 压缩前包含 | 压缩后是否保留 | 删去的仅是 |
|---|---|---|---|
| Preconditions 处置段 | ①不得绕过缺失前提 ②检测口径（无 `contexts/` 或 无 dev-setup 记录）③先跑 dev-setup（且它是前一主链阶段）再继续 ④不得伪造 Project/Workspace Context ⑤即使请求写的是 "develop" 也不得跳阶段 | **5/5 全部保留** | 标题式标签 "Precondition handling —"、"workspace has no"、"shows no … run" 的冗词 |
| Context | ①按此顺序 ②只加载任务所需 ③顺序 Task Card→Spec→Contracts→Applied Standards ④相关模块与测试 | **4/4 全部保留**（顺序与箭头未变） | 列表换行结构（改为同句枚举） |
| Exit Criteria 指针 | 变更等级定义在 `governance/AI_OPERATING_RULES.md`（Change Control） | **保留**（路径与章节名未变） | "are defined in" → ":" |
| Outputs Location | 四类产物落位映射（code / Completion Report+Test results / Workspace Context / Task Card） | **4/4 全部保留，路径逐字未变** | 修饰词 "updated " —— 该词所在段整段是 `**Location**:` 路径映射，其余三项均为裸名词；更新义务另由 5 处明文承担（见 §11） |
| Phase 2 确认行 | ①等待确认 ②用系统语言（`config/menu.yaml → locale`）③确认含方法粒度设计摘要 ④先对 P49 清单自检再呈现 | **4/4 全部保留** | "Present the confirmation request"→"Request it"、"AI self-checks…then presents"→"self-check…before presenting" 的冗词 |

**未删除任何执行约束、Evidence 要求、错误处理或安全边界。**

---

## 7. Golden / Prefix / 全量测试 / check.py

| 门禁 | 结果 |
|---|---|
| 全量单测（repo 腿） | **1551 / OK**（R1 的 3 个红灯已转绿） |
| `test_develop_prompt_budget_real_contexts`（4 场景双钉之一） | **OK** |
| `test_other_workflows_prompt_budget_real_contexts` | **OK**（无回归） |
| `prompt-golden` | **6/6 一致**（`--update` 前已逐 hunk 人工审阅，差异仅 §1.1/1.2 的 5 处） |
| `prompt-metrics` prefix stability | **16/16** |
| `check.py` | **PASS 0 error / 2 warning**（回到基线；R1 的 1 error 已消除） |
| `repo-lint` | 0 BLOCKER / 0 ERROR / **185（baseline 199, new 0）** |
| `path-audit` | **0 broken** |
| `test_develop_phase4_eval_wiring` | OK（Phase 4 接线未动） |
| `test_develop_completion_delivery` | OK（判据在 Phase Contract 表逐字渲染未变） |
| `test_develop_gate_integration` | OK（Stage 6 未动） |
| `test_p103_notify_trigger` | OK（两节点与 base 纪律未动） |
| `language-gate`（本报告） | PASS |

**双钉**：R1 建立的真实 context 守卫保留并作为唯一预算判据（4 个 develop 场景 + 3 个其他 workflow）；本轮未新增/放宽任何断言。

---

## 8. 未解决风险

| # | 风险 | 说明 |
|---|---|---|
| 1 | 最坏场景余量仅 **+93** | 下一次向 Phase Contract 增补判据文本（每条 ~50–150 字符）会再次贴顶。结构原因：`PROMPT_BUDGET` 是**单点上限**，而 develop 的 Phase Contract 天然最重。分级预算属治理变更，未做。 |
| 2 | 潜在压缩空间已被扫清但受限 | 见 §9，剩余空间主要被"跨文件一致性"锁住，非本轮可动。 |
| 3 | 测量基线未覆盖病态长输入 | 取"实测最长真实 project id（55 字符）+ 典型 Task/Issue id"；超长 Change Request、多行输入会让其他 workflow 越界（prepare 余量 239，风险最高）。 |
| 4 | 本轮未验证真实 develop 编码链路 | 与 R1 相同的边界：Phase 3 编码动作未执行，`format-jdt-c2 --changed` 在真实改动面上仍未验证。 |
| 5 | MVP-0 保留风险仍开放 | Template 加载部分验证 / gate 入口非强制 / 编码链路未验；本轮未改变其性质。 |

---

## 9. 剩余压缩空间与阻碍（虽已达标，仍如实登记）

| 候选 | 可省（渲染） | 阻碍 |
|---|---|---|
| `## Phases` 样板句（2 行 → 1 行） | ~57 | 该句与 `governance/policies/phase-contract.md:216` **及其余 15 份 workflow 逐字相同**。只改 develop 会制造口径分歧；同步改则属"顺手重构其他 workflow"（§三 禁止） |
| `## Preconditions` 首条（与 bugfix 共用） | ~25 | 与 `workflows/bugfix.md` 共用同一句 |
| `Optional recap`（与 15 份 workflow 共用） | ~20 | 同上，共用文本 |
| `## Outputs` 条目文字 | ~40+ | 被 `checks/workflow.py::check_outputs_consistency` 机器比对（须与 runtime `# Outputs` 一致），改字面需同改两处且属"改写产物契约" |
| `## Inputs` 正文结构 | ~19 | 被 `check_frontmatter_consistency` → `parse_inputs(body)` 机器解析，改结构会直接失败 |
| Criterion 三条文本 | ~100+ | **明令禁止**（Criterion SSOT） |

**结论**：可安全动用的非共用、非机器解析、非判定逻辑文本，本轮已基本用尽（144 字符）；再往下要么动共用文本（跨 workflow 一致性），要么动机器解析契约，均超出本次授权。

---

## 10. 结论

R2 达成全部硬约束：

- 预算上限 **9,600 未改**。
- 最坏真实场景 **9,507 ≤ 9,531**。
- 渲染减少 **144 ≥ 120**（源 delta 与渲染 delta 逐项吻合，非按源文件估算）。
- 仅等义压缩：**5 处**改动，§三 禁止项 **9 项**（按 11 行取证）逐条实测仍在，被删内容仅标签/冗词/换行结构。
- 未动 Criterion SSOT（3/3 逐字一致）、P79/P102/P103、骨架化机制、其他 workflow、无关生产代码。
- Golden（6/6，逐 hunk 审阅）· Prefix（16/16）· 全量 1551 OK · `check.py` PASS。

**等待验收。未启动其他工作。**

---

## 11. 定点核实（验收前补充）：Outputs Location 删除 `updated` 的语义变化

### 问题

```diff
-  updated Workspace Context → `workspaces/<project-id>/contexts/`;
+  Workspace Context → `workspaces/<project-id>/contexts/`;
```

### 核实结论（等义，无需恢复）

**Q1 `updated` 是否仅为输出项描述性修饰词？** —— 是。它位于 `**Location**:` 段落内，该段落的唯一职责是路径映射；同段其余三项（`code` / `Completion Report + Test results` / `Task Card`）均为裸名词、无动词。段落本身从不承担“做什么”，只承担“写到哪里”。

**Q2 更新动作是否在其他有效指令中明确要求？** —— 是，**5 处**（删词后全部保留）：

| # | 层 | 位置 | 原文 |
|---|---|---|---|
| 1 | **P（已渲染进提示词，实测确认）** | `workflows/develop.md` · `## Outputs` | `- Updated Workspace Context` |
| 2 | T | `runtime-develop.md:40` · Runtime Responsibilities | `- Update Workspace` |
| 3 | T | `runtime-develop.md:462` · `# Outputs` | `- Updated Workspace Context` |
| 4 | T | `runtime-develop.md:466` · `# Outputs` Location（**本轮未改**） | `updated Workspace Context → \`workspaces/<project-id>/contexts/\`` |
| 5 | T | `runtime-develop.md:481` · Phase 4 `Verify` | `- Workspace Context updated` |

其中 #1 与改动行**同段相邻 3 行之内**，且实测已在渲染提示词中：#

```
## Outputs
- …
- Updated Task Card (…)
- Updated Workspace Context        ← 更新义务（P 层）
- Completion Report
- **Location**: code → …; …; Workspace Context → `workspaces/<project-id>/contexts/`; …
```

**Q3 是否可能被理解为“仅定位/读取”？** —— 不成立：读者要看错，必须同时忽略 #1（同段相邻的输出条目）与 #2–#5（T 层四处）。反过来，“updated”留在映射句里本身与相邻三项不同类，是原先的不一致。

### 附带观察（未修改）

`runtime-develop.md:466` 的同一句仍写作 `updated Workspace Context → …`，与 `workflows/develop.md` 现文形成**用词不对称**。`check_outputs_consistency` 只比对每条 bullet 的首行，故不影响门禁；且若同步删除，反而是**减少**一处义务表述。故**保持不变**（T 层保留更显式的措辞）。若后续要求两份文件逐字对齐，则应向上对齐（把 wf 的 `updated` 加回，代价 8 字符，最坏场景 9,515 仍 ≤ 9,531），不建议向下拉齐。
